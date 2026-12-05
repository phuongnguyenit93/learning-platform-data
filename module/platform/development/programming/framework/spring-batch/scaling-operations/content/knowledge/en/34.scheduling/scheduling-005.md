# Waiting for Resource Readiness Before Running: Safe Scheduling Design for Spring Batch

An import job is scheduled to start at 01:00, yet at 01:00 the input file is only 80% uploaded, the database reports connection exhaustion, and the partner API is returning HTTP `429`. If the scheduler blindly calls `JobLauncher.run(...)` on a fixed clock, the job may fail before processing the first item, and retries will overload external systems even further. On the other hand, waiting in an infinite `while (!ready) Thread.sleep(...)` loop can stall the batch right past its SLA window without anyone noticing.

**Waiting for resource readiness before running** is a *readiness gate* or *admission control* mechanism: the scheduler permits a logical business run to start only when mandatory preconditions are satisfied, sufficient resource budget exists, and no duplicate execution owns the work. Waiting must be **bounded, observable, backoff-driven, and recoverable across scheduler restarts**.

This lesson belongs to the **Scheduling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for high-volume data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing while ensuring thread safety, retry/restart, and operation within real CPU, database, broker, and API limits. Examples reflect Spring Batch 5.x / Spring Boot 3.x concepts; any library, broker, or orchestrator specifics must be verified against your target version.

> **Goal:** A business run is *admitted* only when eligible; when not ready, the scheduler neither drops data, creates endless `JobExecution`s, nor mints a new `run.id` to dodge duplicates. Past the deadline, the job must enter an explicit waiting/escalated state so operators can act.

## 1. Why Trigger Time Does Not Equal "Permission to Run"

A cron expression only states **when to wake up the scheduler**; it does not prove dependencies are ready. In a batch data platform, a processing window may depend on:

- Input files fully uploaded with a valid manifest and checksum.
- Source tables having a sealed snapshot/watermark so pagination will not shift mid-run.
- Source/target databases ready for **reads/writes under the job's real credentials**.
- Connection pools having capacity for the post-launch workload.
- External HTTP APIs healthy, within quota, and without an open circuit breaker.
- Broker exchanges, topics, and consumer groups configured with sufficient capacity.
- Upstream batch jobs having actually produced and finalized data, not merely logged "request sent".
- No other `JobExecution` currently owning the same business run.
- Enough time remaining before the deadline to meet the SLA.

**Ready to launch ≠ guaranteed to succeed.** A gate only lowers the risk of launching at the wrong moment. Dependencies can still fail seconds after the check; workers still need timeouts, backpressure, idempotency, and retry/restart.

## 2. Distinguishing Readiness, Liveness, Capacity, and Completeness

| Check Type | Question | Good Example | Trap to Avoid |
| --- | --- | --- | --- |
| **Liveness** | Is the process/service alive? | HTTP health returns 200, container running | Being alive does not mean it can process workload |
| **Readiness** | Are required serving paths currently working? | Query with real credentials, business endpoint responds | TCP ping does not prove permissions, schema, or capacity |
| **Capacity** | Is there headroom for one more job? | DB connection budget, low pool pending, API quota left | A single 0-pending snapshot does not guarantee capacity for 24 workers |
| **Data completeness** | Is input complete and immutable? | `FINALIZED` manifest, checksum, expected count | File existence does not mean upload finished |
| **Ownership** | Exclusive right to run this business identity? | Atomic reservation + `JobRepository` check | A local boolean per pod does not block duplicates |
| **Business deadline** | Is waiting further still SLA-compliant? | ETA at safe throughput is under remaining time | Waiting all day and still reporting "temporarily pending" |

A well-designed gate does not merely return a Boolean `ready/not ready`. It returns a **reason code**, check timestamp, freshness of the check, and next action.

Example logical response:

```json
{
  "businessRunKey": "inventory-import/2026-11-26",
  "ready": false,
  "checkedAt": "2026-11-26T01:05:00Z",
  "reasons": [
    {"code": "INPUT_NOT_FINALIZED", "retryable": true},
    {"code": "SOURCE_DB_CAPACITY_LOW", "retryable": true}
  ],
  "nextCheckAt": "2026-11-26T01:07:00Z",
  "deadlineAt": "2026-11-26T02:00:00Z"
}
```

This is an **orchestrator-defined schema**, not a built-in Spring Batch object.

## 3. Three Timestamps to Measure Separately

When a run scheduled for 01:00 starts processing at 01:20:

1. **Scheduled time:** 01:00 — the business-intended start time.
2. **Admission/start time:** 01:20 — dependencies could accept load and the job launched.
3. **Finish time:** 02:05 — `JobExecution` ended and outputs were reconciled.

**Waiting latency** from scheduled to launch is ~20 minutes. **Processing latency** from launch to completion is 45 minutes. **End-to-end time** is 65 minutes. If the SLA requires completion by 02:00, the job breaches SLA **even though internal processing speed never changed**.

\[
T_{\mathrm{endToEnd}} =
T_{\mathrm{waitForReady}} + T_{\mathrm{execution}} + T_{\mathrm{validation}}
\]

This is an operational decomposition; if phases overlap or jobs run asynchronously, define exact boundaries to avoid double-counting time.

**Do not treat `JobExecution.START_TIME` as when the scheduler began waiting**: the repository tracks a created/launched job's lifecycle and has no visibility into prior scheduler `WAITING` decisions.

## 4. Where Does the Readiness Gate Fit in the Architecture?

```mermaid
flowchart LR
    S["Cron / external scheduler"] --> D["Durable business-run registry"]
    D --> G{"Readiness + capacity gate"}
    G -->|"Not ready"| W["WAITING: nextCheckAt / reason"]
    W --> D
    G -->|"Ready + ownership"| A["Atomic admission reservation"]
    A --> L["JobLauncher / JobOperator"]
    L --> JR[("JDBC JobRepository")]
    L --> X["Reader / Processor / Writer"]
    X --> API["DB / HTTP / Broker / Files"]
    X --> JR
    JR --> OBS["Metrics + JobExplorer"]
    OBS --> D
```

Responsibilities:

- **Scheduler** detects due business runs without necessarily calling `JobLauncher` directly.
- **Run registry/coordinator** persists `WAITING`, reason, deadline, reservation, and execution links across restarts.
- **Readiness probes** inspect dependencies via lightweight queries with bounded deadlines.
- **Admission** ensures at most one coordinator earns the right to launch a given run key.
- **`JobRepository`** manages Spring Batch lifecycle, restart metadata, and `JobInstance` deduplication by identifying parameters.
- **Workers** still handle runtime errors; the gate does not guarantee dependencies stay healthy.

You can use orchestrators like Airflow, Control-M, or Kubernetes Jobs for registry/scheduling; if building a custom scheduler, you take on full responsibility for durability, concurrency, and auditing.

## 5. Define the Readiness Contract Before Writing Code

For every resource, specify:

| Case | Concrete "Ready" Condition | On Failure |
| --- | --- | --- |
| Source PostgreSQL | Valid login/permissions, snapshot manifest READY, small query responds | `WAITING`, record `SOURCE_DB_UNAVAILABLE` or `SNAPSHOT_MISSING` |
| Target database | Connection budget available, matching schema/version, non-destructive health check | `WAITING`, or `BLOCKED` if misconfigured |
| External API | Authenticated endpoint responds, latency/429 within quota contract | `WAITING`, honor `Retry-After`, never send business mutations as probes |
| SFTP | Directory/manifest finalized, valid checksum | `WAITING`, never open partially uploaded files |
| Broker | Topic/queue/binding exists, producer/consumer path healthy, lag manageable | `WAITING` or `DEGRADED` |
| Upstream job | Output manifest/watermark sealed, producer met business contract | `WAITING`, do not check `STARTED`/`COMPLETED` status without output verification |
| Metadata DB | `JobRepository` DB has schema, credentials, and launch/checkpoint capacity | `BLOCKED` or `WAITING` depending on error |
| Downstream capacity | Connections/permits/quotas available for minimum concurrency | `DEFER` or run at reduced concurrency if architecture allows |

A **Boolean probe** easily masks failure causes: a missing file is a business delay, whereas a connection timeout is an infrastructure fault. Record **error class, retryability, timestamp, and evidence** to drive backoff and escalation.

## 6. Database Readiness: More Than `SELECT 1`

`SELECT 1` is a cheap connectivity check, but it does not prove source tables are populated or that the job's DB user has read permissions on the right data.

A sound two-layer strategy:

1. **Infrastructure readiness:** Connection succeeds and a lightweight query completes within timeout.
2. **Data readiness:** The dataset/snapshot manifest is `FINALIZED` for the business date with expected record count and checksum/version.

Example **application-defined business table** (not one of the `BATCH_*` tables):

```sql
SELECT
    snapshot_version,
    expected_count,
    checksum_sha256,
    finalized_at
FROM import_manifest
WHERE business_date = :businessDate
  AND state = 'FINALIZED';
```

Verify the snapshot remains **immutable** throughout the job, not merely that the manifest row updated. If the pipeline reads object-storage files, the manifest should also pin exact version IDs and file checksums.

**Never execute an `UPDATE` every polling minute to "test if the DB is writable"**. If write permissions must be checked, use an operationally approved readiness endpoint or a strictly isolated, bounded test—never mutate real business tables arbitrarily.

**If a probe query takes 30 seconds due to pool exhaustion**, the probe must time out quickly and avoid tying up scheduler/executor threads. A failing probe must never turn into long-lived lock-holding transactions.

## 7. API and Quota Readiness: `200 OK` Is Not Enough

A `/health` endpoint returning 200 only proves `/health` returned 200. It does not tell you whether `POST /settlements` will succeed with batch credentials, whether rate-limit quota remains, or whether the payload schema version matches.

Check:

- DNS, TLS, and authentication along the exact route and credentials used at runtime.
- A readiness endpoint designed by upstream to be **side-effect-free**.
- Service degradation indicators, remaining quota/rate budget, and circuit-breaker state.
- Recent window p95/p99 latency or 429/503 error rate.
- Bulkhead availability, pending HTTP pool connections, and cluster-wide active calls.
- `Retry-After` timestamp if upstream requested a pause.

**Never send real `POST` mutations as readiness probes**, because polling every minute can create unintended data. If upstream provides no health/quota API, evaluate recent traffic SLIs plus a lightweight connection-path check rather than assuming absolute readiness.

A gate can report `API_UNKNOWN` when unable to probe. For APIs with critical side effects, **fail closed** and escalate; for optional enrichment upstreams, policy may permit a degraded mode if the business contract allows it.

## 8. Broker Readiness: TCP Connect Does Not Guarantee Message Processing

Broker readiness means more than an open socket:

- Topic, exchange, queue, and bindings exist with expected names/versions and publish/consume permissions.
- Consumer groups/channels are active with valid concurrency.
- Durable retention or DLQs are properly configured.
- Broker lag, unacked messages, and oldest-message age remain within budget.
- Reply routes and correlation paths work when remote chunking/partitioning expects replies.
- No broker outage is causing the manager to send requests that workers never receive.
- Message serializers and schema versions match between manager and workers.

With Kafka, `AdminClient` can confirm metadata/topics/partitions within a bounded timeout, but does not prove consumer business logic is healthy. With RabbitMQ, the management API and queue stats show backlog/unacked counts, but cannot guarantee downstream writers are committing.

**Never rely on a single "broker ping" to claim end-to-end readiness.** For reply-based jobs, verify compatible request/reply topology and monitor reply timeouts.

## 9. File Readiness: Sentinels, Manifests, Checksums, and Atomic Publish

Simply calling `Files.exists(path)` is dangerous while a producer is streaming a multi-gigabyte file: the file exists from the very first second, yet remains incomplete.

A safer protocol:

1. Producer uploads to a temporary name or unpublished object key.
2. Producer closes the stream completely and confirms flush/storage durability per platform semantics.
3. Producer generates a manifest containing version, expected size/count, checksum, and business date.
4. Producer publishes the manifest or atomically renames/marks `FINALIZED` as supported by the storage layer.
5. Consumer reads **only the version sealed by the manifest**, never scanning the whole directory.
6. Restarts reuse the exact same version/checksum without switching sources mid-flight.

```text
incoming/2026-11-26/items.csv.uploading
incoming/2026-11-26/items.csv
incoming/2026-11-26/manifest.json  (FINALIZED)
```

If object storage lacks atomic rename semantics, rely on **the final published manifest object** and immutable version IDs; never assume POSIX filesystem semantics apply to S3/GCS/Blob storage.

**TOCTOU hazard:** The gate sees the manifest `READY` at 01:03, yet the producer overwrites the file before the worker reads at 01:05. Enforce immutable file versions/ETags/checksums and have workers **re-verify** what they read rather than trusting a fleeting check.

## 10. Multiple Dependencies: AND, OR, Quorum, and Degraded Modes

For a job requiring all three sources A, B, and C, the basic expression is:

\[
\mathrm{READY}=
A_{\mathrm{ready}}\land
B_{\mathrm{ready}}\land
C_{\mathrm{ready}}\land
\mathrm{capacityOK}\land
\mathrm{ownershipOK}
\]

Never relax `AND` into `OR` just to start earlier unless the business contract explicitly allows partial-source runs.

Common patterns:

| Pattern | When Appropriate | Must Specify Explicitly |
| --- | --- | --- |
| **All mandatory** (AND) | Reconciliation requiring complete inputs | Exact version/cutoff across all sources |
| **Any replica** (OR) | Two replicas with equivalent data and consistency | Replication lag, data correctness |
| **Quorum** | Distributed stores with quorum semantics | Never invent quorum across non-equivalent file sources |
| **Partial/degraded** | Preliminary reports or optional enrichment | Output carries partial-data flag and follow-up backfill |
| **Stage-based** | Step A can run while Step B waits on another source | Clear restart and partial-output boundaries |

A readiness check should emit **per-resource reasons**, not just a single concatenated message string. This enables actionable metrics and playbooks.

## 11. Business Run State Machine: `WAITING` Is Not Spring Batch `STARTED`

Pre-`JobLauncher` waiting states should live in a **dedicated run registry/orchestrator**:

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> WAITING: Dependencies not ready
    WAITING --> WAITING: Poll / reschedule
    PLANNED --> RESERVED: Ready + admission won
    WAITING --> RESERVED: Ready + admission won
    RESERVED --> LAUNCHING: Launch intent recorded
    LAUNCHING --> RUNNING: JobExecution created
    RUNNING --> COMPLETED: Job + output verified
    RUNNING --> RECOVERY: FAILED / uncertain
    LAUNCHING --> RECOVERY: Launch status uncertain
    RECOVERY --> WAITING: Safe retry after reconcile
    WAITING --> ESCALATED: Past deadline / permanent blocker
    RECOVERY --> ESCALATED: Unknown outcome
    COMPLETED --> [*]
    ESCALATED --> [*]
```

`WAITING`, `RESERVED`, `LAUNCHING`, and `RECOVERY` here are **custom orchestration states**, **not new `BatchStatus` values supported by Spring Batch**. Never mutate `BATCH_JOB_EXECUTION.STATUS` to `WAITING` expecting the framework to understand it.

**Why is durable state required?** The scheduler can restart while a job is `WAITING` or right after calling `JobLauncher` before saving the execution ID. A persistent state table recovers decisions, preserves audit trails, and prevents "every pod waiting and launching together".

## 12. Delayed Readiness Checks: Avoid Busy-Loop Polling

A tight polling loop:

```java
// ANTI-PATTERN: busy wait, pins a thread, no deadline, no audit trail.
while (!dependenciesReady()) {
    Thread.sleep(100);
}
jobLauncher.run(job, parameters);
```

Problems:

- Pins a scheduler thread for a long time, starving other runs.
- Polling every 100 ms hammers DBs, APIs, and brokers while upstream is still unready.
- No deadline, escalation, or durable state across restarts.
- Across 20 pods, creates a **thundering herd** against dependencies.
- If invoked inside a transaction, holds DB connections and locks while sleeping.
- Does not prevent duplicate launches when multiple schedulers observe `READY` simultaneously.

**Better:** Store `nextCheckAt` and retry count in the registry. The scheduler polls runs that are due; when unready, it updates `nextCheckAt` with backoff and yields control. If reliable events/webhooks exist, use events as fast wakeups while keeping periodic reconciliation in case events are dropped.

## 13. Backoff, Jitter, and Waiting Deadlines

An illustrative polling policy:

\[
d_n=\min(d_{\max},d_0 2^n)
\]

Add/subtract bounded jitter while never overshooting the business deadline. For example:

| Failed Check Count | Nominal Delay | Action |
| --- | --- | --- |
| 0 | 30 seconds | Quick recheck when a resource just missed readiness |
| 1 | 60 seconds | Monitor upstream |
| 2 | 120 seconds | Increase backoff |
| 3 | 240 seconds | Reduce polling pressure |
| 4+ | Max 5 minutes | Continue monitoring; escalate as deadline approaches |

Do not use one identical cadence for every failure mode:

- Unfinalized input files can poll every 1–2 minutes or wait for an event.
- HTTP 429 APIs should honor `Retry-After` when provided.
- Wrong database credentials are a **configuration/permanent error**: do not poll 10 times a second all day.
- Pool saturation may require lowering concurrency before probing again.
- A job already `RUNNING` does not need the scheduler to "retry launching" every minute.

**Deadline:** A run waiting past `latestStartAt` should move to `ESCALATED` or follow an alternative business fallback. Do not auto-launch at 11:00 when inputs are only valid for a 01:00–03:00 window.

## 14. Java: `@Scheduled` Only Wakes the Coordinator, Never Waits Inside

Spring Boot 3 / Spring Batch 5 example. A `BatchLaunchCoordinator` owns state, locking, and readiness, while the scheduler executes a short check and returns:

```java
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class InventoryImportSchedule {

    private final BatchLaunchCoordinator coordinator;

    public InventoryImportSchedule(BatchLaunchCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Scheduled(cron = "0 */2 * * * *", zone = "UTC")
    public void checkDueRun() {
        // Example: business day already closed in UTC.
        LocalDate businessDate = LocalDate.now(ZoneOffset.UTC)
                .minusDays(1);

        coordinator.considerRun("inventoryImport", businessDate);
    }
}
```

For Spring `@Scheduled` to run, `@EnableScheduling` or the corresponding scheduling configuration must be active. In multi-pod deployments, this method **may execute on every pod**; the coordinator must enforce **cluster-safe admission** instead of relying on local `synchronized` blocks or a `boolean jobRunning` field.

**Note:** "Yesterday in UTC" is only an illustrative assumption. Real business calendars, cutoffs, holidays, local timezones, backfills, and missed schedules must resolve the exact business date from the registry rather than always calling `now().minusDays(1)`.

When the scheduler manages launches, verify Spring Boot batch auto-run settings and typically set `spring.batch.job.enabled=false` so jobs do not accidentally run at application startup.

## 15. Java: Readiness Probe and Coordinator Contracts

A compact contract separating read-only probing from launch decisions:

```java
import java.time.LocalDate;
import java.time.Instant;
import java.util.List;

public record ReadinessReport(
        boolean ready,
        Instant checkedAt,
        List<String> reasonCodes) {
}

public interface DependencyReadiness {
    ReadinessReport check(LocalDate businessDate);
}

public interface BatchLaunchCoordinator {
    // Check due run; when not ready, durably reschedule.
    // When ready, atomically reserve + launch/reconcile.
    void considerRun(String jobName, LocalDate businessDate);
}
```

Production systems should add `snapshotVersion`, deadline, environment, tenant, ready-evidence validity, and triage category. `reasonCodes` should be a bounded vocabulary such as `INPUT_NOT_FINALIZED`, `SOURCE_DB_UNAVAILABLE`, `API_QUOTA_LOW`, `BROKER_NOT_READY`, `METADATA_POOL_BUSY`, `ALREADY_RUNNING`, and `PERMANENT_CONFIG_ERROR`.

**Crucial rule:** Probes must have **bounded timeouts and zero side effects**. Never wrap HTTP checks, broker checks, and `JobLauncher` inside a single long `@Transactional` method. Holding resources while waiting only worsens overload.

## 16. Java: Calling `JobLauncher` with Stable Identity

A launch helper in the coordinator, called **only after winning an admission reservation**:

```java
import java.time.LocalDate;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;

public final class GuardedJobStarter {
    private final JobLauncher launcher;
    private final Job job;

    public GuardedJobStarter(JobLauncher launcher, Job job) {
        this.launcher = launcher;
        this.job = job;
    }

    public JobExecution launchAfterReservation(LocalDate businessDate)
            throws Exception {

        JobParameters parameters = new JobParametersBuilder()
                // Identifies the business run; never swap for arbitrary run.id.
                .addString("businessDate",
                        businessDate.toString(), true)
                .toJobParameters();

        return launcher.run(job, parameters);
    }
}
```

**This sample intentionally does not acquire reservations itself.** Preconditions are that the coordinator already verified readiness, holds exclusive launch ownership, and can reconcile crash states. Evaluate `JobExecutionAlreadyRunningException`, `JobInstanceAlreadyCompleteException`, `JobRestartException`, and metadata DB errors explicitly; **never generate a fresh identifying parameter to dodge errors**.

`JobLauncher.run(...)` may execute synchronously or return while the job is still running depending on `TaskExecutorJobLauncher` configuration. Never equate "method returned" with `COMPLETED`; monitor `JobExecution` via the repository and reconcile outputs.

If snapshot version **defines business identity**, keep it immutable in parameters/registry across restarts. If it is only an execution-specific diagnostic, avoid turning it into an uncontrolled identifying parameter.

## 17. Distributed Admission: Reserving a Business Run Atomically in the DB

Multiple pods can check readiness and all see `READY`. To block duplicate launches, store the run key in a registry with a **unique constraint** and use atomic compare-and-set/leases.

Illustrative scheduler table (not a Spring Batch table):

```sql
CREATE TABLE batch_launch_gate (
    run_key VARCHAR(180) PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    owner_id VARCHAR(120),
    generation BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ,
    job_execution_id BIGINT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

When a new business run is discovered:

```sql
INSERT INTO batch_launch_gate (run_key, state)
VALUES (:runKey, 'WAITING')
ON CONFLICT (run_key) DO NOTHING;
```

Once prerequisites are ready, a coordinator **can** attempt reservation:

```sql
UPDATE batch_launch_gate
SET state = 'RESERVED',
    owner_id = :ownerId,
    generation = generation + 1,
    lease_until = NOW() + INTERVAL '2 minutes',
    updated_at = NOW()
WHERE run_key = :runKey
  AND state IN ('WAITING', 'RETRY_PENDING')
  AND (lease_until IS NULL OR lease_until < NOW())
RETURNING run_key, generation;
```

A row returned by `RETURNING` proves **this coordinator won the reservation** in that SQL transaction; zero rows means do not launch. However, this is only **part** of orchestration:

- `generation` acts as a compare-and-set/fencing token in the registry; subsequent state transitions must match the current owner/generation.
- Never assume lease expiration means the job stopped. It may already have launched and still be running in `JobRepository`.
- If the coordinator dies **after calling `JobLauncher` but before persisting `job_execution_id`**, state can be stuck in `LAUNCHING`; query `JobExplorer` by identity to reconcile before granting ownership again.
- If the registry DB and `JobRepository` execute in two separate transactions, reservation and `createJobExecution` are not jointly atomic.
- If business writers risk duplicate side effects, enforce fencing/idempotency **on the write path**, not solely in scheduler locks.
- Implement owner heartbeats/lease renewal and expiration cleanly so a run never stays stuck in `RESERVED` forever.

Do not copy these SQL statements into a production leader-election system without complete state transitions, optimistic CAS, reconciliation, and fault-injection tests.

## 18. Failure Windows Between Reserve and Launch

A reservation in an external registry does not make `JobLauncher` calls atomic with the scheduler. Explicitly handle these **failure windows**:

| Failure Point | Registry May Hold | JobRepository May Hold | Proper Recovery |
| --- | --- | --- | --- |
| Before reserve | `WAITING` | No `JobExecution` | Poll again, reserve when ready |
| After reserve, before `JobLauncher` | `RESERVED` | No execution | Reconcile, allow re-reserve after confirming old owner expired |
| While `JobLauncher.run` creates metadata | `LAUNCHING` or `RESERVED` | May already have created `JobExecution` | Query `JobExplorer` by identity; never guess launch status from timeouts |
| After `JobLauncher` returns, before saving execution ID | `LAUNCHING` | Execution exists | Link existing execution; never mint a new `run.id` |
| While job is `RUNNING` | `RUNNING` or stale registry | `STARTED`/`STARTING` | Do not relaunch; monitor lifecycle + workers |
| Job `COMPLETED`, registry unupdated | `RUNNING`/`LAUNCHING` | `COMPLETED` | Reconcile status and outputs before closing run |
| Job `FAILED` after side effects | `RECOVERY`/`FAILED` | `FAILED` | Verify restartability + idempotent replay |

An easily missed detail: **lease expiry does not imply `JobExecution` stopped running**. When a coordinator lease expires, another pod may be authorized to *inspect and coordinate*, never to blindly fire a duplicate job causing duplicate side effects.

If two pods call `JobLauncher.run` with **identical identifying parameters**, JDBC `JobRepository` uses lifecycle checks, transaction isolation, and schema constraints to arbitrate. Still, it **cannot replace** distributed ownership outside `JobRepository`—for instance, two `JobInstance`s accidentally using different parameters while reading the same business date.

## 19. Reconciliation After a Coordinator Crash

A recovery coordinator routine should:

1. Find registry rows stuck past expiry in `RESERVED`/`LAUNCHING`/`RUNNING`.
2. Look up the exact `JobInstance` by job name and **identifying `JobParameters`** in `JobExplorer`/`JobRepository`.
3. List all existing `JobExecution`s, statuses, and event timestamps.
4. Check whether any old worker/remote partition is still active and producing side effects.
5. If a `JobExecution` is running, link the registry row to it and resume monitoring—**never launch a new one**.
6. If `FAILED`/`STOPPED`, verify restartability, checkpoints, business outputs, and current resource readiness before deciding to restart.
7. If `COMPLETED`, verify expected outputs and mark the logical business run complete.
8. If no execution exists, re-reserve/launch only after verifying no launch is in flight and ownership is valid.
9. If outcome is uncertain, hold in `RECOVERY`/`ESCALATED` rather than "guessing" from stale heartbeats.

**Idempotency keys for business writes must persist across all `JobExecution`s**, typically keyed by business date + record ID/version. Never use `JobExecution` ID as the unique key for side effects that must survive restarts.

## 20. Kubernetes CronJob Does Not Replace Business Readiness

A Kubernetes CronJob can spawn a Job pod on schedule:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: inventory-import-scheduler
spec:
  schedule: "0 1 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 1800
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: coordinator
              image: example.invalid/batch-coordinator:1.0
              command: ["java"]
              args:
                - "-jar"
                - "/app/app.jar"
                - "--spring.batch.job.enabled=false"
                - "--batch.launch.mode=coordinator"
```

**Important notes:**

- `--batch.launch.mode=coordinator` is a **custom configuration**: application code must translate it into the appropriate reconcile/gate/launch flow. Without that code, the container will not invoke `JobLauncher`.
- `concurrencyPolicy: Forbid` only prevents overlap among Jobs created by **this specific CronJob**; it does not stop a `JobInstance` from being launched by another CronJob, a manual pod, or another scheduler app.
- `startingDeadlineSeconds` bounds how late the controller may catch up a missed schedule—**not** the business-run deadline in your registry.
- Pods/jobs may be retried or redeployed; keep run identity deterministic rather than deriving a new `run.id` from pod UID.
- If the coordinator checks once and exits when unready, a **daily** cron will not recheck later that day. You need durable polling/rescheduling or a dedicated controller.
- Pod `readinessProbe`/`livenessProbe` in K8s is completely different from **dataset and quota readiness** to admit a batch run. Never use container HTTP health as proof that a manifest is `FINALIZED`.

For Kubernetes CronJobs, CPU/memory requests and limits also matter: insufficient resources can throttle or OOM coordinators/workers, yet adding pod resources does not raise database or API quotas.

## 21. Event-Driven Scheduling vs. Polling: How to Combine Them

You can trigger a readiness evaluation upon events like `INPUT_FINALIZED`, `UPSTREAM_JOB_COMPLETED`, or `BROKER_RECOVERED` instead of waiting for the next poll cycle.

| Strategy | Benefit | Risk |
| --- | --- | --- |
| Poll every 2 minutes | Simple to operate, self-heals if events drop | Extra load, up to ~1 poll-interval delay |
| Event-driven | Starts promptly when resources become ready | Lost, duplicate, or out-of-order events |
| Event + periodic reconciliation | Fast reaction plus catch-up for missed events | Needs registry/identity and deduplication |
| Dependency-DAG scheduler | Clear visualization of dependencies and reruns | Does not replace side-effect safety |
| External orchestrator | Dashboards, backfill, retries, lineage | Must align semantics between orchestrator and `JobRepository` |

A robust pattern is **events wake up readiness checks**, while **the database registry remains the durable source of state**. A `FILE_READY` event may arrive twice; both triggers must resolve to the exact same run key and pass through atomic admission.

Never let an event consumer block inside a readiness check for tens of minutes holding a broker message unacked. Persist the intent, ACK per contract, and let scheduler workers evaluate with bounded deadlines.

## 22. Upstream Batch Dependencies and DAGs Must Verify Real Data

If Job B depends on Job A, checking only that Job A has a `COMPLETED` `JobExecution` can still miss critical facts:

- A completed, yet asynchronous output file upload/publish has not finished.
- A completed for a different business date than B expects.
- A completed with skips/filters unacceptable to business rules.
- A completed with an output schema/version incompatible with B.
- A completed in a different environment or tenant.

A stronger contract:

```text
producerJob = loadDailyOrders
businessDate = 2026-11-26
datasetVersion = orders-v17
state = FINALIZED
expectedRows = 7_200_000
checksum = sha256(...)
schemaVersion = 4
completedAt = ...
```

DAG coordination requires **dataset identity + completeness + version**. Job B's scheduler checks the manifest and deadline, not solely A's job status. With multiple producers, enforce a unified snapshot cutoff so dates are never mixed.

**Run-specific identity:** `businessDate` should be an identifying parameter or stable business run key. An input version change may warrant **an approved new business run** or correction process—never silently create a second `JobInstance` for the same date to dodge restart rules.

## 23. Capacity Readiness: Idle Connections Are Not Always Enough

If you are about to spin up 20 workers, each with an 8-connection JDBC pool, the theoretical ceiling is 160 connections. The database instance may cap total connections at 180 while also serving dashboards, online apps, and admin sessions.

\[
P_{\mathrm{cluster,max}}=
\sum_i\mathrm{replicas}_i
\times\mathrm{poolMax}_i
\]

Before admission, account for:

- Aggregate connection budgets across source DB, target DB, and `JobRepository` (which may share one physical server).
- HTTP pool connections, in-flight calls, and requests/s quotas **across the entire API key**.
- Broker consumer capacity, unacked messages, backlog, and reply paths.
- Currently active partitions/threads and committed throughput.
- HPA/rolling deployments temporarily inflating replica counts.
- Remaining SLA time and tolerable system load.

**Do not demand every pool be completely idle.** A healthy database always has active connections. You simply need enough headroom for **the proposed additional concurrency**, plus throttling/rejection when thresholds are crossed.

If a job can finish within SLA using 4 workers instead of 20, the coordinator can select an **allowed concurrency profile** per policy. If 20 workers are strictly required while only 4 slots exist, stay `WAITING`/`ESCALATED` instead of launching into deadlocks and pool exhaustion.

## 24. TOCTOU: Resources Can Fail Right After the Gate Returns READY

TOCTOU (*time of check to time of use*) means:

1. 01:10:00 the gate checks PostgreSQL and sees it ready.
2. 01:10:01 `JobLauncher` creates `JobExecution`.
3. 01:10:03 database fails over or API returns 503.
4. 01:10:04 workers start reading/writing and hit errors.

The gate **cannot guarantee resources stay healthy for the whole job**. Therefore you still need:

- Properly scoped reader/writer retries, rollbacks, and bounded deadlines.
- Idempotent external POSTs or reconciliation after commit/timeout ambiguity.
- Connection pools, bulkheads, and rate limiters enforced at real call time.
- Re-checking input snapshot/file version when opening the reader.
- Optionally a short **preflight step** verifying conditions post-launch, noting it is already a `StepExecution` subject to fail/restart—not pre-launch `WAITING`.
- Never holding a long DB transaction/lock just to "reserve resources" across the whole batch run.
- For exclusive dependencies (one consumer per dataset), enforce **resource leases/fencing on the read/write path**, not merely a Boolean readiness check.

An availability probe **never replaces business isolation**. Design steps to fail safely even when every preflight check turns green.

## 25. When Should the Scheduler Wait vs. Let the Job FAIL?

| Scenario | Typically Appropriate Path | Why |
| --- | --- | --- |
| Input manifest missing, producer still within SLA | **`WAITING` outside `JobRepository`** | Avoids cluttering metadata with pointless `FAILED` `JobExecution`s |
| Brief HTTP 429 with `Retry-After` | `WAITING` with updated `nextCheckAt` | Sheds load and prevents retry storms |
| Wrong DB credentials, missing schema | `BLOCKED`/`ESCALATED` | Configuration errors do not self-heal by waiting |
| Insufficient capacity for 20 workers, enough for 4 | Pick lower concurrency if policy permits | Uses available headroom without breaching quotas |
| Past `latestStartAt`, deadline unreachable | `ESCALATED` | Requires SLA/window decision instead of waiting forever |
| Resource fails **after job already started** | Bounded retry or controlled `FAIL` | Runtime failure; checkpoints/restarts must stay consistent |
| Input version changes while reader is running | `FAIL`/quarantine and reconcile | Never mix two snapshots |
| Same `JobInstance` already `RUNNING` | Do not launch; monitor | Prevents duplicate business work |
| Job `FAILED` after partial output | Restart same `JobInstance` when safe | Preserves checkpoints and idempotency |

If every launch deferral must be audited, log to **your run registry/audit table** rather than creating a `FAILED` `JobExecution` on every poll unless the business workflow intentionally models each poll as a real run.

## 26. Scheduling Retry vs. Item Retry

**Scheduler retry** re-evaluates eligibility to admit a job. It must never perform business side effects.

**Job restart** creates a new `JobExecution` for the same `JobInstance` per Spring Batch lifecycle, resuming from checkpoints when configured appropriately.

**Item retry** occurs inside a chunk step via `.faultTolerant().retry(...).retryLimit(...)`, governed by framework read/process/write semantics.

| Scope | What Is Retried | Risk If Confused |
| --- | --- | --- |
| Readiness poll | Querying manifest, quota, DB readiness | Polling too aggressively or waiting forever |
| Launch/admission | Creating `JobExecution` for a logical run | Duplicate launchers and wrong `JobInstance` identity |
| Step restart | Re-running incomplete work from checkpoints | Side effects may already have committed before checkpoint |
| Item retry | Transient read/process/write operation | Retry storms, duplicate POSTs |
| Broker redelivery | Chunk/partition message | At-least-once delivery, lost reply after commit |

A connection failure in a **readiness probe** only reschedules the gate. It **does not require** creating a `JobExecution` just to fail and restart. Conversely, once a job is running and the DB dies, the scheduler cannot safely "wipe old state and start over".

## 27. Multi-Threaded Steps, Parallel Steps, and Distributed Workers

Each scaling model imposes distinct resource pressures:

| Model | Readiness Needed For | Must Not Forget |
| --- | --- | --- |
| Single chunk step | Source/target resources, sufficient transactions/connections | Chunk commits, checkpoints, and restarts |
| Multi-threaded step | Active chunk concurrency, reader/writer thread safety, pool budget | Single `StepExecution`, shared mutable state risks |
| Parallel steps | Combined demand of concurrent flows | Flow A and B may contend on the same DB/API |
| Local partitioning | Active partitions and executor queue | `gridSize` does not always equal concurrency |
| Remote partitioning | Worker replicas, shared `JobRepository`, broker, external quotas | Per-JVM pools multiply into cluster-wide load |
| Remote chunking | Manager reader, worker capacity, broker request/reply | In-flight chunks/redelivery and output idempotency |

With remote partitioning specifically: if the launch gate sees 8 healthy workers yet HPA scales to 20 afterward, **quotas can exceed budget**. Enforce cluster/worker-level rate limiters and admission guards, not only pre-`JobLauncher` checks.

With remote chunking: a ready broker does not prove workers have enough capacity; evaluate pending/in-flight chunks, manager dispatch rate, and downstream writers. The manager itself may be the read bottleneck, where adding more workers simply creates idle consumers.

**Never launch two parallel business runs sharing an upstream resource just because each passed the gate individually.** Admission must account for **total resources already reserved by active runs**.

## 28. Deadlines, SLAs, and Deciding "Do Not Launch"

Suppose a job must process `N` items before `deadlineAt`. When the gate opens, `T_remaining` seconds remain for launch, processing, retries, and validation.

\[
R_{\mathrm{required}}=
\frac{N_{\mathrm{remaining}}}{T_{\mathrm{remaining}}}
\]

If measured safe committed throughput is `R_safe`, the preliminary feasibility condition is:

\[
R_{\mathrm{safe}}\times T_{\mathrm{remaining}}
\ge N_{\mathrm{remaining}}
\]

**Never substitute `readCount` for committed business output** when rollbacks, filters, or external side effects exist. Never assume ideal CPU throughput if API quotas or DB write throughput are lower.

Deciding "do not launch" is operationally right when the job can no longer finish inside its window and launching creates risk: move to `ESCALATED` with reason `INSUFFICIENT_SLA_HEADROOM` and give owners options to extend the window, approve scope reduction, or raise capacity/quotas.

**Never wait indefinitely:** Every logical run needs `latestStartAt`, `deadlineAt`, an escalation owner, and an overdue-run policy.

## 29. Observability: Readiness Waits Must Appear on Dashboards

A scheduling/resource-gate dashboard should include:

| Metric / Property | Type | Purpose |
| --- | --- | --- |
| `batch.launch.pending.runs` | Gauge by job type | How many business runs are currently `WAITING` |
| `batch.launch.wait.duration` | Timer/histogram | Scheduled-to-admitted delay P50/P95/P99 |
| `batch.launch.ready.probe.duration` | Timer by resource type | Which probes are slow or timing out |
| `batch.launch.ready.failures` | Counter by reason code | Why runs could not start |
| `batch.launch.attempts` | Counter | Coordinator launch attempts |
| `batch.launch.reservation.conflicts` | Counter | How many pods contended for the same run |
| `batch.launch.deadline.missed` | Counter | Runs exceeding `latestStartAt`/`deadline` |
| `batch.job.active.executions` | Gauge | Truly active job executions |
| DB/Hikari pending + HTTP 429 | Infrastructure metrics | Whether capacity gates blocked runs appropriately |
| `committed items/s` | Business metric | Post-launch throughput sufficiency |

These are **illustrative application-designed metric names**, not built-in Spring Batch series.

Restrict tags to `job_type`, `resource_type`, `reason_code`, and `outcome`. **Never put business dates/run IDs, raw URLs, tokens, or exception messages into metric labels**, which causes high cardinality and data leaks; use structured logs and traces/correlation for individual runs.

### Structured Log When Not Ready

```json
{
  "event": "BATCH_LAUNCH_DEFERRED",
  "jobType": "inventoryImport",
  "businessRunKey": "inventory-import/2026-11-26",
  "reason": "INPUT_NOT_FINALIZED",
  "checkedAt": "2026-11-26T01:05:00Z",
  "nextCheckAt": "2026-11-26T01:07:00Z",
  "deadlineAt": "2026-11-26T03:00:00Z"
}
```

Logs include `businessRunKey` for troubleshooting, whereas metric labels should not carry per-run values.

## 30. SQL for Operations: Inspecting Waiting Runs and Corresponding Executions

For the illustrative registry in Section 17, read-only query:

```sql
SELECT
    run_key,
    state,
    owner_id,
    generation,
    lease_until,
    job_execution_id,
    updated_at
FROM batch_launch_gate
WHERE state IN ('WAITING','RESERVED','LAUNCHING','RECOVERY')
ORDER BY updated_at ASC
LIMIT 100;
```

If stuck in `RESERVED`/`LAUNCHING`, inspect `JobRepository` first. Never flip state back to `WAITING` merely because `lease_until` passed—a launch may already exist.

Query `JobExecution`s by job name:

```sql
SELECT
    ji.JOB_NAME,
    ji.JOB_INSTANCE_ID,
    ji.JOB_KEY,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_INSTANCE AS ji
JOIN BATCH_JOB_EXECUTION AS je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = :jobName
ORDER BY je.JOB_EXECUTION_ID DESC
LIMIT 50;
```

These queries **do not display full `JobParameters`**; to match a specific business identity, join parameter tables per your schema/version or query `JobExplorer` with identifying parameters instead of inferring from job name alone.

If the metadata DB is unreachable, never conclude the job never launched. Restore DB access before deciding next steps.

## 31. Required Testing: Beyond the READY Happy Path

To verify the readiness gate works properly, test the state machine, concurrency, and failure windows:

| Scenario | Test Setup | Pass Criteria |
| --- | --- | --- |
| File not `FINALIZED` | File exists but manifest missing | Does not launch, clear reason recorded |
| Transient source DB fault | Probe query times out | `WAITING`/backoff, does not block scheduler indefinitely |
| Bad credentials/schema | Auth failure or missing table | `BLOCKED`/`ESCALATED`, no tight retry loop |
| HTTP 429 + `Retry-After` | Stub returns transient 429 | Properly deferred, no business POSTs sent |
| Broker up but bad reply route | Broker TCP healthy, broken queue binding | Remote chunking does not launch |
| Resources become ready sequentially | Snapshot ready, API ready 5 min later | Launches once all mandatory checks pass |
| Two scheduler pods | Two threads/pods evaluate `READY` together | Exactly one valid reservation/launch |
| Crash after reserve | Kill coordinator before `JobLauncher` | Recovery preserves run, eventual launch succeeds safely |
| Crash after `JobLauncher` | Kill before registry saves `executionId` | Reconciles via `JobExplorer`, never mints new `run.id` |
| Lease expires while `RUNNING` | Force registry lease expiration | Does not relaunch same business run |
| Job `COMPLETED`, stale registry | Fail registry update | Reconciles and closes run cleanly |
| Input changes after readiness | Producer swaps object version | Reader fails/stops cleanly without mixing snapshots |
| Pool saturation post-launch | DB pending, HTTP 503 | Worker retries/restarts safely |
| Remaining deadline insufficient | `T_required` exceeds window | `ESCALATED`, does not launch into overload |
| Rolling deploy 4 → 12 pods | Concurrency rises during polling | Upstream budgets stay respected |
| Outage followed by duplicate events | Emit multiple `READY` events | Deduplicated by identity, no duplicate launches |

Test against production-equivalent PostgreSQL/brokers, using latches/barriers for concurrency races and fault-injection hooks for mid-state crashes. Never induce artificial outages or lock contention in production to test.

**Also reconcile business outputs** after retry/restart: `COMPLETED` metadata is insufficient if writers have external side effects or non-compliant skips.

## 32. Case Study: Waiting for Data Avoids Bad Launches Yet Breaches SLA

A job enriching **7,200,000 items** is scheduled at **01:00** with a **03:00** deadline. It requires finalized daily data, a source PostgreSQL DB, a Partner HTTP API, and a broker for remote chunking.

**Illustrative timeline:**

| Resource | When Ready? | Evidence |
| --- | --- | --- |
| Metadata DB | 01:00 | Repository schema/connections healthy |
| Source PostgreSQL | 01:03 | Connected, snapshot/version confirmed |
| Input manifest | 01:22 | `FINALIZED`, expected 7.2M, checksum valid |
| Broker request/reply | 01:08 | Queues/bindings, consumers, reply route healthy |
| Partner API | 01:32 | 503/429 stopped rising, quota recovered |
| Readiness admission | 01:34 | All mandatory checks pass and reservation won |

From 01:34 to 03:00, **86 minutes** (5,160 seconds) remain. Minimum required business throughput:

\[
R_{\mathrm{required}}=
\frac{7.200.000}{5.160}
\approx1.395,35\text{ items/s}
\]

However, the API contract caps throughput at **1,400 requests/s**, each item takes one request, and transient failure probability is 5% per attempt (assumed independent), max 3 attempts. Expected attempts per item:

\[
E[\mathrm{attempts}]=1+0,05+0,05^2=1,0525
\]

Maximum business throughput under quota:

\[
R_{\mathrm{business,max}}\approx
\frac{1.400}{1,0525}
\approx1.330,17\text{ items/s}
\]

Ideal payload duration:

\[
T_{\mathrm{payload}}\gtrsim
\frac{7.200.000}{1.330,17}
\approx5.413\text{ s}
\approx90,2\text{ minutes}
\]

That **already exceeds the 86 minutes remaining**, even ignoring startup, checkpoints, queueing, and validation. **The gate must flag an infeasible SLA risk** rather than spinning up more workers or raising `retryLimit` when API quota is the bottleneck.

### Operations Team Decisions

1. Keep the run in `WAITING`/`ESCALATED` with reason `INSUFFICIENT_SLA_HEADROOM` and alert owners.
2. Request a controlled quota increase (e.g., +15%) or reduce requests per item via a bulk endpoint or version-safe cache.
3. If quota rises to 1,610 requests/s, ideal throughput is roughly `1,610 / 1.0525 ≈ 1,529.7 items/s`, requiring ~**78.4 minutes** for payload—leaving ~7.6 minutes of headroom, which still requires load testing.
4. If capacity cannot be raised, propose a later deadline or approved scope reduction; never silently drop items.
5. Once approved, launch with the exact business identity, cap remote consumers/rate, and reconcile all 7.2 million expected keys.

**Lesson:** Waiting until resources are ready is necessary but **not sufficient**; you must also verify that starting then can still satisfy the SLA and produce accurate data.

## 33. Runbook When a Job Is "Due But Has Not Started"

**Step 1 — Identify the logical run.** Record job name, identifying `JobParameters`, business date, `latestStartAt`, and `deadlineAt`. Never create a new `run.id`.

**Step 2 — Inspect the registry.** Check `WAITING`/`RESERVED`/`LAUNCHING`/`RECOVERY` state, owner, lease, `lastChecked`, `nextCheckAt`, and reason code.

**Step 3 — Verify dependencies.** Manifest/snapshot, DB query/pool, API quota/429, broker request/reply, upstream job output.

**Step 4 — Check run eligibility.** Is any `JobExecution` with the same identity `STARTED`/`STOPPING`, or is an old worker still active? If unclear, reconcile first.

**Step 5 — Inspect polling/backoff.** Are probes timing out, is `nextCheckAt` in the future, were events dropped or duplicated? If the scheduler died, is durable resume working?

**Step 6 — Check resource capacity.** Compute cluster-wide demand: replicas × pool/concurrency, DB headroom, broker backlog, HPA/canary deployments.

**Step 7 — Evaluate SLA.** Use benchmarked committed throughput and remaining window. If infeasible, escalate with clear options.

**Step 8 — Decide.** Keep `WAITING`, mark `BLOCKED` on permanent errors, `ESCALATED` past deadline, or reserve/launch validly.

**Step 9 — Monitor post-launch.** `JobExecution` status, `StepExecution`s, worker concurrency, retries, resource metrics, in-flight broker messages, and data correctness.

**Step 10 — Close the run.** Only when metadata lifecycle is terminal and business outputs are reconciled; record audit timeline, wait reasons, and SLA outcome.

**Never delete `BATCH_*` rows or edit `STATUS`/`VERSION`** to unblock the scheduler. When registry state and `JobRepository` diverge, perform evidence-backed reconciliation rather than overwriting either side with ad-hoc SQL.

## 34. Common Anti-Patterns

1. **Equating a cron trigger with dependency readiness**, launching while files are still uploading.
2. **Checking only `Files.exists()`** and reading unfinalized data.
3. **Pinging DB with `SELECT 1`** and concluding schema, business snapshot, and quota are fine.
4. **Using `/health` 200** as proof an API can handle millions of POSTs.
5. **Waiting with infinite `while`/`sleep`** on a scheduler thread or inside a transaction.
6. **Polling every 100 ms across pods**, causing a thundering herd on the database.
7. **Not persisting `WAITING` state durably**, losing runs on scheduler restarts.
8. **Creating a `FAILED` `JobExecution` whenever resources aren't ready**, polluting metadata.
9. **Using local `synchronized` per pod** and mistaking it for a distributed lock.
10. **Lease expired → launching immediately**, while old workers/jobs are still writing.
11. **Generating a new `run.id` after `JobExecutionAlreadyRunningException`**, duplicating business runs.
12. **Assuming `JobLauncher.run` returning means `COMPLETED`**, even when async.
13. **Holding a DB transaction open during HTTP readiness probes**, extending lock/connection hold times.
14. **Sending real HTTP POSTs as probes**, causing side effects from health checks.
15. **Confusing Kubernetes `readinessProbe` with batch data readiness**.
16. **Assuming `concurrencyPolicy: Forbid` protects across all CronJobs/pods**—wrong scope.
17. **Checking readiness once at 01:00**, without rescheduling for late-arriving inputs.
18. **Missing `latestStartAt`/deadline**, letting yesterday's job run the next afternoon on stale data.
19. **Ignoring clocks/timezones/DST**, computing the wrong business date.
20. **Adding workers when API quota is the bottleneck**, amplifying 429s and retry storms.
21. **Ignoring cluster-wide max pool size**, autoscaling past DB budgets.
22. **Checking only upstream `JobExecution` `COMPLETED`**, without verifying data manifests.
23. **Skipping source version re-verification when opening the reader**, hitting TOCTOU bugs.
24. **Manually editing `StepExecution` status when the scheduler looks stale**, breaking restarts.
25. **Confusing scheduler retries with item retries**, replaying non-idempotent side effects.
26. **Optimizing startup latency alone**, forgetting committed throughput and job SLAs.
27. **Never load-testing crashes between reservation and launch**, leaving orphaned runs.
28. **Putting raw run IDs into metric labels**, creating high-cardinality monitoring blowups.

## 35. Production Readiness Checklist

- [ ] Every scheduled run has a stable business identity and identifying `JobParameters`.
- [ ] Data contract exists for files/snapshots/manifests, versions, checksums, and expected rows.
- [ ] Readiness checks defined for source DB, target DB, metadata DB, external APIs, and brokers.
- [ ] Clear separation among liveness, readiness, capacity, and data completeness.
- [ ] All probes are read-only, bounded by timeouts, and side-effect-free.
- [ ] `WAITING`/`nextCheckAt`/reason/deadline persisted durably outside `JobRepository`.
- [ ] Backoff/jitter implemented without busy loops or long waiting transactions.
- [ ] `latestStartAt`, SLA deadline, and escalation configured when time runs out.
- [ ] Multi-pod scheduling enforces atomic admission/ownership/fencing and reconciliation.
- [ ] Expired reservations never blindly authorize duplicate launches.
- [ ] Coordinator crashes after `JobLauncher` are resolved via `JobExplorer` identity lookups.
- [ ] Never increment `run.id` to bypass `AlreadyRunning`/`AlreadyComplete`.
- [ ] Team understands sync/async `JobLauncher` semantics and monitors execution lifecycles.
- [ ] Spring Boot auto-run disabled/configured when the scheduler orchestrates jobs.
- [ ] For Kubernetes, `concurrencyPolicy` scope (per CronJob) is well understood.
- [ ] Event-driven triggers paired with periodic reconciliation for dropped events.
- [ ] Cluster-wide DB pool/HTTP quota guardrails cover HPA and rolling deployments.
- [ ] Parallel steps, partitioning, and remote chunking factor into total resource demand.
- [ ] Workers revalidate immutable input versions and tolerate resource outages after `READY`.
- [ ] Writers are idempotent or reconciled when remote writes commit before lost replies.
- [ ] Metrics track waiting durations, failure reasons, reservation conflicts, and missed SLAs.
- [ ] Structured logs include run keys/correlation without high-cardinality metric labels.
- [ ] Tested two-pod races, timeouts, broker outages, API 429s, snapshot drift, and crash windows.
- [ ] Tested job restarts with the same `JobInstance` verifying complete, duplicate-free business outputs.
- [ ] Runbooks and escalation owners exist for unready or overdue runs.
- [ ] Never `UPDATE` `BATCH_*` tables to bypass lifecycle or clear metadata on waiting runs.

## 36. References

- [Spring Batch Reference — Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, identifying `JobParameters`, and `JobExecution`.
- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): JDBC repository, transactions, and launch semantics.
- [Spring Batch Reference — Configuring a JobLauncher](https://docs.spring.io/spring-batch/reference/job/configuring-launcher.html): `JobLauncher`, task executors, and sync/async behavior.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and remote chunking.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Job/Step observability and metrics.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_*` tables and execution metadata.
- [Spring Batch 5.2 API — JobExplorer](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/explore/JobExplorer.html): read-only lookup for execution reconciliation.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): restart/stop lifecycle.
- [Spring Framework — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Scheduled`, cron, `TaskScheduler`, and executors.
- [Spring Boot — Batch](https://docs.spring.io/spring-boot/reference/io/spring-batch.html): job auto-run, runner configuration, and bootstrap.
- [Kubernetes — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): `concurrencyPolicy`, schedule, missed starts, and lifecycle.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): locks, concurrent reservations, and transactions.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): sessions, DB headroom, and transaction pressure.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): why larger pools do not always help.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency histograms and low-cardinality metrics.

> **Key Takeaway:** **Waiting for resource readiness before running** must be a scheduling workflow with **durable state, bounded checks, distributed admission, and explicit deadlines**, not a thread-blocking `sleep` loop. Validate **input completeness, database/API/broker readiness, cluster-wide capacity, and `JobInstance` ownership** before launch, while keeping worker retries/restarts because resources can fail right after `READY`. Never spawn new `JobInstance`s to dodge duplicates, never confuse pod health with business readiness, and never wait indefinitely past the SLA. A job only truly succeeds when it **launches on time, reads valid data, checkpoints consistently, and sustains committed throughput within the batch window**.
