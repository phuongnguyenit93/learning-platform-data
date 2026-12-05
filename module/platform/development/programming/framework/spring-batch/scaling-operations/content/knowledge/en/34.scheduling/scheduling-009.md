# Priority Across Multiple Jobs

## 1. The Problem: Multiple Jobs Competing for a Finite System

In the **Scheduling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we study how to scale Spring Batch for high-volume data using *multi-threaded steps*, *parallel steps*, *partitioning*, and distributed processing architectures, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and choosing operations aligned with real resources.

A system may host dozens of different `Job`s: daily transaction settlement, payment report publishing, customer data sync, historical recomputation, and backfills. These jobs do not share the same urgency, yet they routinely compete for **CPU, memory, database connections, I/O, broker slots, and API quotas**.

Suppose three requests arrive at 01:00:

| Job | Business Need | Estimated Duration | Shared Resources |
| --- | --- | --- | --- |
| `settlementCloseJob` | Must finish before 02:00 to close books | 12 minutes | DB writes, reconciliation API |
| `customerSyncJob` | Needed before 08:00 | 25 minutes | DB reads, network |
| `historyBackfillJob` | No overnight deadline | 4 hours | Very heavy DB/CPU |

If the scheduler picks jobs strictly in arrival order, `historyBackfillJob` can occupy all worker slots and delay book closing by hours. If it blindly gives absolute priority to `settlementCloseJob`, backfills can suffer permanent *starvation*. If it launches all three unconstrained, the database can overload and all three miss their targets.

**Priority across multiple jobs** is the policy deciding **which job receives resources to launch first, how many jobs run concurrently, and how an already-running job's correctness is protected when priorities shift**.

> **Core idea:** Spring Batch manages `JobExecution` lifecycles and checkpoints; it **does not automatically become a system-wide scheduler with priority queues, fairness, quotas, and preemption** simply because jobs are declared in the same application. Admission and priority policies must be built at the scheduler/orchestrator layer or in a stateful durable coordinator.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Job`, `JobInstance`, `JobExecution`, schedule triggers, and **launch requests**.
2. Understand the differences among *queue-entry priority*, *dispatch priority*, *OS thread priority*, and *in-flight job resources*.
3. Design priority policies incorporating SLAs, deadlines, risk levels, tenants, and resource footprints.
4. Combine priority with concurrency caps, fairness, aging, backpressure, and per-pool resource quotas.
5. Build a **durable priority queue** with PostgreSQL, atomic claims, and protection against two schedulers claiming the same request.
6. Connect requests with `JobLauncher`, identifying `JobParameters`, and `JobRepository` in Spring Batch 5.x.
7. Handle crashes between claim, launch, recording `JobExecutionId`, and completion without spawning duplicate `JobInstance`s.
8. Understand why changing priority does not automatically pause or migrate a running job; preemption requires a safe protocol.
9. Test starvation, priority inversion, deadline misses, quota saturation, and distributed failover.
10. Measure queue wait, scheduling lag, useful throughput, resource contention, and recovery latency.

## 2. Distinguish Concepts Before Designing

| Concept | Definition | Example | Key Reminder |
| --- | --- | --- | --- |
| **Job definition** | Step graph + Spring Batch configuration | `settlementCloseJob` | One definition can have many instances |
| **`JobInstance`** | Logical unit of work: job name + identifying `JobParameters` | Close books for 2026-11-26 | Not per scheduler launch attempt |
| **`JobExecution`** | Single execution attempt of a `JobInstance` | First run failed, restart succeeded | Has its own execution ID and status |
| **Launch request** | Intent asking for a `JobInstance` to run | "Close books day X, priority 90" | Needs scheduler durable ID, claim, and status |
| **Trigger** | Time or event making a request eligible | Cron 01:00, input file ready | Does not mean resources are available |
| **Admission** | Decision to grant an execution slot | Allow at most two heavy jobs | May defer low-priority requests |
| **Dispatch** | Picking which eligible job starts next | Priority 90 before priority 30 | Does not enforce step completion order |
| **Preemption** | Reclaiming resources from a running job | Pause backfill for book closing | Never an automatic free/safe operation |
| **Backpressure** | Slowing intake when capacity is exhausted | Stop launching new backfills | Different from dropping messages or skipping data |

### 2.1. Job Priority Is Not Java Thread Priority

Calling `Thread.setPriority(10)` does not make a system an **SLA-aware scheduler**: JVMs and OSes interpret thread priorities differently, and databases/networks remain shared bottlenecks. A batch job can span dozens of step workers or remote processes, so "the job's thread" does not represent the job's total resource footprint either.

### 2.2. Launch Order Differs from Finish Order

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant A as Settlement Job
    participant B as Sync Job
    S->>A: Launch priority 90
    S->>B: Launch priority 40
    Note over A: 12 minutes, many partitions
    Note over B: 3 minutes, small dataset
    B-->>S: COMPLETED first
    A-->>S: COMPLETED later
```

If "Job A **must finish before** Job B" is a business requirement, model a **dependency/flow gate** rather than relying on priority scores. Priority primarily adjusts **chance to start**, not completion order once both run concurrently.

### 2.3. Priority Differs from Deadline-Driven Urgency

A job tagged `priority=100` with a deadline seven days away may be less urgent than a `priority=70` job due in 15 minutes. Separate:

- **Business class:** critical, standard, backfill.
- **Deadline:** target completion timestamp.
- **Work size / estimated remaining duration:** feasibility of meeting the deadline.
- **Resource demand:** CPU, DB connections, API quotas, memory.
- **Waiting time:** preventing starvation.

A policy may treat priority class as **a strict tier**, using deadline/aging/fairness inside each class—or use a capped composite score. No single formula fits every enterprise.

## 3. Scheduling Layers in a Spring Batch Architecture

```mermaid
flowchart TD
    SOURCE["Cron / event / manual API"] --> INBOX[("Durable launch requests")]
    INBOX --> POLICY["Priority + fairness + deadlines"]
    POLICY --> ADMIT{"Slots and quotas available?"}
    ADMIT -->|"No"| INBOX
    ADMIT -->|"Yes"| LAUNCH["JobLauncher"]
    LAUNCH --> REPO[("JobRepository")]
    LAUNCH --> JOBS["JobExecution A / B / C"]
    JOBS --> STEPS["Steps / partitions / chunks"]
    STEPS --> DB[("DB / API / broker")]
    JOBS --> METRICS["Execution + resource metrics"]
    METRICS --> POLICY
```

| Layer | Question It Answers | Do Not Confuse With |
| --- | --- | --- |
| Cron / external trigger | When is a run request created? | Does not guarantee an immediate execution slot |
| Durable request queue | Which requests are waiting? | Not `BATCH_JOB_EXECUTION` |
| Priority policy | Which *eligible* request goes next? | Does not replace `JobRepository` lifecycles |
| Admission/resource cap | Does enough quota exist to launch? | Does not prevent steps from exceeding DB quotas |
| `JobLauncher`/`JobRepository` | Creates/restarts `JobExecution` per `JobInstance` | Not a built-in distributed priority scheduler |
| Step/partition workers | Process data and checkpoints | `gridSize` is not global job priority |
| Completion/recovery | How did the job finish? | A late reply does not prove the job is still running or failed |

### 3.1. What Comes Built Into Spring Batch?

Spring Batch provides `JobLauncher` to run jobs, `JobRepository` to persist metadata, `JobExplorer` to read history/status, `JobOperator` for operational control, and the `JobInstance`/`JobExecution`/`StepExecution` model for restarts. Spring Framework provides `@Scheduled`; external integrations can use Quartz or another scheduler/orchestrator.

**However:** `@Scheduled(cron=...)` only dictates **when a method is called**. It does not create a durable priority queue, enforce tenant fairness, or know API quotas across all cluster workers. Quartz supports trigger priority, yet picking triggers on a schedule **does not govern** CPU/DB scheduling of already-running Spring Batch jobs.

### 3.2. Why Not Call `JobLauncher.run(...)` Directly in Every Callback?

```java
@Scheduled(cron = "0 0 1 * * *")
void launchEverythingNow() {
    jobLauncher.run(settlementJob, params);
    jobLauncher.run(syncJob, params);
    jobLauncher.run(backfillJob, params);
}
```

This is **problem-illustration code only**, not a complete configuration snippet with imports, exception handling, and parameters. With a synchronous `JobLauncher`, the first job blocks the other two. With an asynchronous launcher, all three start immediately and contend for resources. In neither case does **line order in code create a priority- and resource-aware scheduler**.

Instead of spawning executions and leaving them stuck in an unbounded executor queue, place an **admission gate before launch** backed by durable request storage.

## 4. Choosing an Explainable, Measurable Priority Policy

A policy can start with three classes:

| Class | Base Priority | SLA | Policy |
| --- | ---: | --- | --- |
| Critical | 90 | Book closing or hard-deadline obligations | Reserved capacity, deadline alerts |
| Standard | 50 | Regular intra-day data | Processed under quotas and fairness |
| Backfill | 10 | Non-urgent | Uses spare capacity without displacing critical jobs |

Values 90/50/10 are **examples** only. Persist class, owner/tenant, reason, and deadline so operators understand why one job ran ahead of another; never let arbitrary clients supply `priority=999999` to bypass quotas.

### 4.1. Policy Inputs

- **Eligibility:** `notBefore <= now`, inputs ready, dependencies complete, inside business window.
- **Business importance:** settlement ahead of analytics/backfills.
- **Deadline/slack:** remaining time minus estimated runtime.
- **Age:** how long it waited, preventing indefinite starvation of low-priority jobs.
- **Tenant/project quotas:** stopping one tenant from monopolizing worker slots.
- **Resource footprint:** one DB-heavy job cannot share unlimited capacity with another DB-heavy job.
- **Retries/history:** repeatedly failing jobs must not jump straight back to the head of the queue with instant retries.
- **Operational overrides:** audited hold/release/manual priority adjustments.

### 4.2. Priority Should Not Be a Single Unconstrained Number

Two jobs both have `priority=90`, yet one needs 2 DB connections and the other needs 40: the scheduler can **admit the eligible small job** while the large job waits for capacity. That is *backfilling* or *resource-aware admission*, not a priority violation, **provided the policy is stated upfront**.

Conversely, if strict high-priority ordering must always hold for a shared resource, leaving resources idle rather than admitting a smaller low-priority job is an intentional trade-off.

## 5. Starvation, Aging, and Fairness

**Starvation:** continuous arrivals of critical jobs prevent backfills from ever being dispatched. A strict `ORDER BY priority DESC` queue easily triggers this.

### 5.1. Aging: Gradually Boosting Score for Waiting Requests

One heuristic formula:

\[
P_{\text{effective}}
=\min\left(P_{\max},\ P_{\text{base}}+
\min\left(B_{\text{age}},\left\lfloor\frac{t_{\text{wait}}}{\tau}\right\rfloor\right)\right).
\]

Where:

- `P_base` is the priority assigned when creating the request.
- `t_wait` is elapsed wait time since the request became eligible.
- `τ` is the interval per +1 point, e.g., 5 minutes.
- `B_age` caps the aging bonus so an old request cannot grow unboundedly.
- `P_max` is the total priority ceiling.

Suppose backfill starts at base 10, gains 1 point every 5 minutes, and caps bonus at +20: after 100 minutes it reaches effective priority 30. If critical jobs always arrive at priority 90, **capped aging alone never lets backfill beat critical**; preventing starvation genuinely requires **reserved low-priority capacity, fair queueing, or an explicit maximum-wait policy**.

### 5.2. Fairness vs. Strict Priority

| Policy | Benefit | Risk |
| --- | --- | --- |
| Strict priority | Critical almost always gets slots first | Starvation of backfills |
| Priority + aging | Long-waiting requests gain score | Must tune cap and age resets carefully |
| Weighted fair scheduling | Every class/tenant gets proportional share | Critical does not strictly preempt everything |
| Reserved slots | Guarantees minimum critical capacity | Slots can sit idle if borrowing is disallowed |
| Earliest deadline first | Fits well when duration estimates are reliable | Large jobs can slip; SLAs not automatically met |
| Hybrid priority + quota | Balances deadlines and fairness | More complex policy and monitoring |

### 5.3. Priority Inversion

A backfill launches during an idle period and consumes nearly all DB connections. Later a critical settlement arrives and stalls waiting on the DB pool, even though the scheduler gave settlement the "highest slot". This is **priority inversion on real resources**, not a queue sorting bug.

Mitigations include:

- Dedicated quotas for critical pools/operations.
- Capping backfill chunk/write concurrency.
- Dedicated API/DB connection pools with explicit sizing and fairness.
- Blocking admission of heavy jobs when doing so erodes critical headroom.
- When preemption is unavoidable, using **controlled boundary stops** rather than killing transactions arbitrarily.

## 6. Priority Cannot Replace Capacity Planning

Suppose there are 8 worker slots. One active job uses 8 partitions, each calling an API and writing to the DB. A newly arrived high-priority scheduler launch may face **0 effective capacity**.

Distinguish five limits:

1. **`JobExecution` slots:** how many jobs may be active.
2. **Worker `StepExecution` slots:** concurrent partitions/chunks executing.
3. **HTTP in-flight limit:** concurrent outbound API calls.
4. **DB concurrency/connection budget:** active transactions and lock contention.
5. **Broker outstanding work:** unresolved remote work.

One high-priority job occupying one job slot while spawning 100 remote partitions can consume more resources than ten small jobs. Budget against **real resource units**, not just active job counts.

### 6.1. Illustrative Quotas

```text
Cluster:
  maxActiveJobExecutions = 4
  DB-heavy worker slots  = 12
  CPU-heavy worker slots = 16
  riskAPI quota          = 200 req/s
  riskAPI inFlight       = 24

Reserved:
  settlement            = at least 2 DB-heavy worker slots
  standard              = at least 2 slots when eligible
  backfill              = opportunistic; cap 4 slots
```

Values must be measured and tuned. **Concurrent `JobExecution`s do not equal concurrent `StepExecution`s**; HTTP RPS does not equal in-flight calls. Across multiple JVMs, per-JVM local semaphores do not enforce a global cluster quota.

### 6.2. Admission-Layer Priority Has Limits

A controller can stop launching new backfills, yet **already-running** backfills keep running. Priority does not automatically alter `gridSize`, remote worker thread counts, or HTTP call rates. Applying priority to running work requires **resource-aware runtime control**: per-job/tenant rate limits, adaptive concurrency, cooperative pauses, or controlled lifecycle stop/restart.

## 7. Recommended Architecture: Durable Priority Queue Before `JobLauncher`

Instead of having every Cron/API callback invoke `JobLauncher` directly, introduce a durable **launch-request inbox**:

```mermaid
flowchart LR
    CRON["Cron / external event"] --> API["Idempotent enqueue API"]
    API --> Q[("PostgreSQL launch queue")]
    Q --> CLAIM["Priority dispatcher<br/>atomic claim"]
    CLAIM --> SLOT{"Admission slots<br/>+ resource quotas"}
    SLOT -->|"Insufficient"| Q
    SLOT -->|"Sufficient"| JL["Synchronous JobLauncher<br/>on bounded executor"]
    JL --> JR[("JobRepository")]
    JL --> WORK["Steps / partition workers"]
    WORK --> SINK[("Business DB / broker / API")]
    WORK --> AUDIT["Completion / reconciliation"]
    AUDIT --> Q
```

Components:

1. **Producer:** emits a request only when input preconditions pass, writing to the inbox under a logical business key.
2. **Queue:** stores priority, eligibility, tenant, snapshot, deadline, state, and claim metadata—never relying on single-instance RAM.
3. **Dispatcher:** selects **eligible** requests per policy; multiple instances use atomic claims so two never grab the same row.
4. **Admission controller:** verifies active job counts and resource quotas before launching.
5. **`JobLauncher`:** invokes Spring Batch with stable identifying parameters.
6. **`JobRepository`:** manages `JobInstance`/`JobExecution`/`StepExecution`; **not replaced** by the queue.
7. **Reconciler:** bridges Batch metadata and the queue, resolving ambiguous crash outcomes.
8. **Operations:** supports holds, reprioritization, latency/deadline visibility, and controlled retries.

### 7.1. Why Both a Queue and `JobRepository` Are Needed

`JobRepository` knows which executions were created and their statuses, but does not provide a **queue of pending jobs not yet permitted to run**, weighted fair scheduling, or per-tenant reservations. The queue stores *intent* and dispatch ownership; `JobRepository` stores *executions*.

Never try to put a `JobExecution` into a `QUEUED` state by hacking `BATCH_JOB_EXECUTION` statuses or `VERSION`. Those tables belong to Spring Batch's lifecycle. Model the queue in an application table like `batch_launch_request`.

### 7.2. Launch Request Lifecycle

```mermaid
stateDiagram-v2
    [*] --> READY: idempotent enqueue
    READY --> CLAIMED: atomic claim
    READY --> HELD: operator/input not ready
    HELD --> READY: approved release
    CLAIMED --> RUNNING: execution created and linked
    CLAIMED --> REVIEW: crash/launch outcome unknown
    CLAIMED --> READY: confirmed not launched + safe release
    RUNNING --> COMPLETED: JobExecution COMPLETED
    RUNNING --> FAILED: JobExecution FAILED
    RUNNING --> REVIEW: lost connection / uncertain state
    FAILED --> RETRY_WAIT: retry decision + backoff
    RETRY_WAIT --> READY: eligible for verified restart
    REVIEW --> RUNNING: linked running execution
    REVIEW --> COMPLETED: linked completed execution
    REVIEW --> READY: confirmed safe to launch
```

`READY`, `CLAIMED`, and `REVIEW` are **application queue states**, not Spring Batch `BatchStatus` enum values. `RUNNING` means the queue linked the corresponding execution; when metadata lags after a crash, transition to `REVIEW`.

**Never run `claim_until < now` and blindly reset `CLAIMED/RUNNING` back to `READY`.** The job may still be running in another JVM or may have finished business effects before reporting back. An expired claim is a signal **to reconcile**, not permission to re-run.

## 8. PostgreSQL Schema for Durable Launch Requests

PostgreSQL 15+ example (**application schema**, not `BATCH_*`):

```sql
CREATE TABLE batch_launch_request (
    request_id          UUID PRIMARY KEY,
    job_name            VARCHAR(120) NOT NULL,
    tenant_id           VARCHAR(80) NOT NULL,
    business_key        VARCHAR(160) NOT NULL,
    snapshot_version    VARCHAR(160) NOT NULL,
    input_fingerprint   CHAR(64) NOT NULL,

    priority            INTEGER NOT NULL
                        CHECK (priority BETWEEN 0 AND 100),
    requested_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    available_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deadline_at         TIMESTAMPTZ,
    estimated_seconds   INTEGER
                        CHECK (estimated_seconds IS NULL
                               OR estimated_seconds > 0),

    state               VARCHAR(24) NOT NULL DEFAULT 'READY'
                        CHECK (state IN (
                            'READY', 'CLAIMED', 'RUNNING',
                            'COMPLETED', 'FAILED', 'RETRY_WAIT',
                            'HELD', 'REVIEW'
                        )),
    claim_owner         VARCHAR(120),
    claim_token         UUID,
    claim_until         TIMESTAMPTZ,
    last_execution_id   BIGINT,
    launch_attempts     INTEGER NOT NULL DEFAULT 0,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_error_summary  TEXT,

    CONSTRAINT uq_launch_business_key
        UNIQUE (job_name, tenant_id,
                business_key, snapshot_version)
);

CREATE INDEX idx_launch_ready
    ON batch_launch_request(priority DESC, requested_at)
    WHERE state = 'READY';

CREATE INDEX idx_launch_claimed
    ON batch_launch_request(claim_until)
    WHERE state IN ('CLAIMED', 'RUNNING', 'REVIEW');
```

`estimated_seconds` and `deadline_at` are orchestration metadata and do not alter input snapshots or `JobInstance` identity. `input_fingerprint` detects two requests claiming the same logical identity with differing payloads. Keep PII/secrets out of `last_error_summary`; store full stack traces in access-controlled log stores.

### 8.1. Preventing Duplicate Enqueues

```sql
INSERT INTO batch_launch_request (
    request_id, job_name, tenant_id,
    business_key, snapshot_version,
    input_fingerprint, priority,
    requested_at, available_at, deadline_at
) VALUES (
    :requestId, :jobName, :tenantId,
    :businessKey, :snapshotVersion,
    :inputFingerprint, :priority,
    CURRENT_TIMESTAMP, :availableAt, :deadlineAt
)
ON CONFLICT (
    job_name, tenant_id, business_key, snapshot_version
)
DO NOTHING;
```

If `DO NOTHING` affects 0 rows, the application **must read the existing row and verify `input_fingerprint`, job type/params, and request permissions**. Matching keys with differing payloads must raise a **conflict**, never silently return "enqueued successfully". One logical request can arrive twice due to Cron overlap or API retries; queue deduplication prevents creating **multiple dispatch requests for the same logical work**.

**However:** queue deduplication does not replace unique business effect keys at `ItemWriter`. A crash after DB commit before queue completion update can still replay partial work on restart.

### 8.2. Should Priority Be an Identifying `JobParameter`?

Generally **no**: a report for day X boosted from priority 50 to 90 must still belong to the same `JobInstance`. Making priority identifying would spawn a brand-new `JobInstance` and replay inputs whenever someone reprioritizes.

Identifying parameters must represent *the logical unit of work*: tenant, business date/key, immutable snapshot/version, and operation type where applicable. Scheduling attributes like priority, queue wait, and dispatcher ID should be **non-identifying** or live solely in queue metadata.

## 9. PostgreSQL Atomic Claim: Preventing Multiple Schedulers from Picking the Same Request

In a cluster of 2–3 scheduler instances, a separate `SELECT top request` followed by `UPDATE state` suffers a race: both schedulers read the same row before either updates it.

### 9.1. Single Statement Using `FOR UPDATE SKIP LOCKED`

Example claiming one request with capped aging:

```sql
WITH selected AS (
    SELECT request_id
    FROM batch_launch_request
    WHERE state = 'READY'
      AND available_at <= CURRENT_TIMESTAMP
    ORDER BY
        LEAST(
            100,
            priority + LEAST(
                20,
                GREATEST(
                    0,
                    FLOOR(
                        EXTRACT(EPOCH FROM (
                            CURRENT_TIMESTAMP - requested_at
                        )) / 300
                    )::INTEGER
                )
            )
        ) DESC,
        deadline_at ASC NULLS LAST,
        requested_at ASC,
        request_id ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE batch_launch_request AS q
SET state = 'CLAIMED',
    claim_owner = :schedulerId,
    claim_token = :claimToken,
    claim_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds',
    launch_attempts = launch_attempts + 1,
    updated_at = CURRENT_TIMESTAMP
FROM selected
WHERE q.request_id = selected.request_id
RETURNING
    q.request_id, q.job_name, q.tenant_id,
    q.business_key, q.snapshot_version,
    q.priority, q.claim_token, q.input_fingerprint;
```

`FOR UPDATE SKIP LOCKED` lets competing scheduler transactions **skip rows currently locked by another transaction**. It is great for queue workers, with important caveats:

- **Does not guarantee absolute strict priority across every concurrent transaction:** a locked high-priority row may be skipped while another transaction claims a lower-priority row.
- `ORDER BY` computes aging dynamically; index `(priority, requested_at)` may not eliminate sorting—measure with `EXPLAIN` at realistic queue depths.
- The claim transaction must be **short**, committing before `JobLauncher.run(...)`; never hold row locks across job runtime.
- `claimToken` must be unique per claim. Every completion/release update must check the token so a stale dispatcher cannot overwrite a newer owner.
- `claim_until` only bounds claim ownership/recovery workflows; it never proves the job finished or the old owner died.

### 9.2. Eligibility Start Time Matters for Aging

In the SQL above, `requested_at` counts wait time from enqueue. If a request is enqueued today with `available_at` tomorrow, aging could give it maximum bonus the instant it becomes eligible. If policy requires aging **only once eligible**, add `eligible_since` or compute age from `GREATEST(requested_at, available_at)`. Document this choice explicitly in policy.

### 9.3. A Claim Is Not a Successful Launch

The actual sequence spans at least four boundaries:

```text
T1: PostgreSQL claim committed
T2: JobLauncher.run invoked
T3: JobRepository created/identified JobExecution
T4: queue row linked to JobExecutionId and final state
```

Crashes can occur in any gap. **No single JDBC transaction wraps T1–T4 plus the entire multi-hour job run.** Any expired `CLAIMED` request must be checked by the reconciler against `JobRepository` and identifying params before allowing re-dispatch.

## 10. State Transitions and Fencing by Claim Token

Suppose Scheduler A claims a request with token `T1`, then loses network connectivity. Scheduler B recovers the request only after valid reconciliation and takes token `T2`. If A comes back online, it **must never overwrite T2's state with T1's outcome**.

### 10.1. Conditional Update

```sql
-- Update outcome after a launch produced
-- a verified terminal JobExecution.
UPDATE batch_launch_request
SET state = :newState,
    last_execution_id = :jobExecutionId,
    claim_owner = NULL,
    claim_token = NULL,
    claim_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE request_id = :requestId
  AND claim_token = :claimToken
  AND state IN ('CLAIMED', 'RUNNING');
```

Assert affected row count equals 1. If 0, ownership or state changed; **never retry the `UPDATE` unconditionally** or assume the job did not complete. The reconciler must re-read the row and resolve the conflict.

### 10.2. When a Claim Expires

Never execute a query like:

```sql
-- WRONG if run automatically without reconciliation:
UPDATE batch_launch_request
SET state = 'READY'
WHERE claim_until < CURRENT_TIMESTAMP;
```

That could put a job **still running remote partitions** back into the queue and trigger a competing execution. Instead:

1. Transition/flag to `REVIEW` with claim generation and audit trail.
2. Query `JobExplorer`/`JobRepository` by exact job name + identifying params, checking `STARTED`, `STOPPING`, and `UNKNOWN` executions.
3. Inspect worker liveness/leases and pending broker replies for remote setups.
4. If already `COMPLETED`, finalize the queue row; never relaunch.
5. If `FAILED`/`STOPPED`, apply restart policies and deadlines.
6. If **no execution exists**, still evaluate the launch crash window. Release the claim only when confirmed safe using owner token/generation guards.
7. If inconclusive, keep in `REVIEW` and alert—never "blindly retry".

### 10.3. Queue Tokens Do Not Replace Business Fencing

CAS on `claim_token` protects **queue metadata**, not an old worker writing to a DB or HTTP API. For remote failover, enforce worker ownership/fencing at the side-effect boundary (or idempotency keys and protocols blocking concurrent non-idempotent writes).

## 11. Java 17 + Spring Batch 5.x: Dispatcher with Bounded Execution Slots

This section builds a **minimal scheduler service pattern** with explicit limitations so it is not mistaken for a complete production distributed scheduler:

- At most four concurrent `JobExecution`s per JVM via a dedicated executor.
- Atomic queue claims via SQL as in Section 9.
- `JobLauncher` runs **synchronously** inside each executor worker so the permit remains held until the job ends.
- Identifying `JobParameters` stay stable; priority is **non-identifying**.
- Ambiguous launch outcomes move to **`REVIEW`** instead of creating a new `JobInstance`.
- Global resource quotas, fairness, and cluster admission require the coordination layer in Sections 13–14.

### 11.1. Request Contract

```java
import java.util.UUID;

public record LaunchRequest(
    UUID requestId,
    String jobName,
    String tenantId,
    String businessKey,
    String snapshotVersion,
    int priority,
    UUID claimToken
) {}
```

`requestId` is the identity of **the queue request**. It does not need to be an identifying `JobParameter`, because a producer might resubmit the same business key with a different request ID; queue deduplication merges them into one logical work item.

### 11.2. Queue Store Interface

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.batch.core.BatchStatus;

public interface PriorityLaunchStore {
    Optional<LaunchRequest> claimNext(
        String schedulerId, UUID claimToken);

    // Release only if no JobExecution was created
    // and the claim token still belongs to the current owner.
    void releaseUnstartedClaim(LaunchRequest request);

    // Called after a synchronous JobLauncher returned.
    void recordTerminalExecution(
        LaunchRequest request,
        long jobExecutionId,
        BatchStatus batchStatus);

    // Never automatically retry when launch outcome is uncertain.
    void markForReconciliation(
        LaunchRequest request, String explanation);
}
```

In a real implementation, every transition requires `WHERE request_id=? AND claim_token=?`, asserts affected-row count, logs an audit entry, and applies bounded *DB transaction* retries on deadlocks. Never wrap `JobLauncher.run()` inside a transaction holding the queue row lock.

### 11.3. Explicitly Configured Synchronous `JobLauncher`

Spring Batch 5.x example:

```java
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.launch.support.TaskExecutorJobLauncher;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.SyncTaskExecutor;

@Bean("priorityJobLauncher")
JobLauncher priorityJobLauncher(JobRepository repository)
        throws Exception {
    TaskExecutorJobLauncher launcher = new TaskExecutorJobLauncher();
    launcher.setJobRepository(repository);
    launcher.setTaskExecutor(new SyncTaskExecutor());
    launcher.afterPropertiesSet();
    return launcher;
}
```

**Why does this matter?** `JobLauncher.run(...)` may run synchronously or return early depending on its `TaskExecutor`. With an async launcher, releasing the permit right after `run()` tricks the scheduler into thinking "the job finished" while it is still running, overflowing active execution limits. Using `SyncTaskExecutor` ensures `run()` returns only once the job flow completes on **the dispatcher's** worker thread.

### 11.4. Bounded Executor and Semaphore

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

import org.springframework.context.annotation.Bean;

@Bean(destroyMethod = "shutdown")
ExecutorService launchWorkerExecutor() {
    return Executors.newFixedThreadPool(4);
}

@Bean
Semaphore activeLaunchSlots() {
    return new Semaphore(4);
}
```

Although `newFixedThreadPool` uses an **unbounded internal queue**, the dispatcher below submits tasks only after acquiring one of the four semaphore permits. Therefore, running + queued tasks submitted by **this dispatcher** cannot exceed four. This does not stop **another caller** from submitting directly to the executor, and `Semaphore(4)` is JVM-local.

If hard executor rejection is needed, configure a `ThreadPoolExecutor` with a bounded queue and `AbortPolicy`, catch `RejectedExecutionException`, and release claims via CAS so requests are never dropped or left permanently claimed.

### 11.5. Job Whitelist and Parameters

```java
import java.util.Map;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

final class PriorityJobCatalog {
    private final Map<String, Job> allowedJobs;

    PriorityJobCatalog(Map<String, Job> allowedJobs) {
        this.allowedJobs = Map.copyOf(allowedJobs);
    }

    Job resolve(String jobName) {
        Job job = allowedJobs.get(jobName);
        if (job == null) {
            throw new IllegalArgumentException(
                "Job is not allowed: " + jobName);
        }
        return job;
    }

    JobParameters parameters(LaunchRequest request) {
        return new JobParametersBuilder()
            .addString("tenantId", request.tenantId(), true)
            .addString("businessKey", request.businessKey(), true)
            .addString(
                "snapshotVersion", request.snapshotVersion(), true)
            .addString(
                "requestId", request.requestId().toString(), false)
            .addLong(
                "launchPriority", (long) request.priority(), false)
            .toJobParameters();
    }
}
```

Here `tenantId`, `businessKey`, and `snapshotVersion` are **identifying**; `requestId` and `launchPriority` are **non-identifying**. If a job requires other identifying fields (business date, report type, operation version, etc.), add them per business contract. **Never add a random `run.id` or identifying timestamp just to bypass "already running" checks.**

`Map<String, Job>` is populated from allowed Spring `Job` beans; never accept arbitrary Java class names from requests or dynamically load user-supplied classes.

### 11.6. Dispatcher Holding the Slot Until Job Completion

```java
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class PriorityJobDispatcher {
    private final String schedulerId = UUID.randomUUID().toString();
    private final PriorityLaunchStore store;
    private final PriorityJobCatalog jobs;
    private final JobLauncher launcher;
    private final ExecutorService workers;
    private final Semaphore slots;

    public PriorityJobDispatcher(
            PriorityLaunchStore store,
            PriorityJobCatalog jobs,
            @Qualifier("priorityJobLauncher") JobLauncher launcher,
            ExecutorService launchWorkerExecutor,
            Semaphore activeLaunchSlots) {
        this.store = store;
        this.jobs = jobs;
        this.launcher = launcher;
        this.workers = launchWorkerExecutor;
        this.slots = activeLaunchSlots;
    }

    @Scheduled(fixedDelay = 1000)
    public void poll() {
        // Up to 4 requests per tick. Never block the scheduler
        // thread waiting for a slot while jobs are running.
        for (int i = 0; i < 4; i++) {
            if (!slots.tryAcquire()) {
                return;
            }

            Optional<LaunchRequest> selected;
            try {
                selected = store.claimNext(
                    schedulerId, UUID.randomUUID());
            } catch (RuntimeException databaseFailure) {
                slots.release();
                throw databaseFailure;
            }
            if (selected.isEmpty()) {
                slots.release();
                return;
            }

            LaunchRequest request = selected.get();
            try {
                workers.execute(() -> {
                    try {
                        executeRequest(request);
                    } finally {
                        slots.release();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                // Release claim only if never launched.
                try {
                    store.releaseUnstartedClaim(request);
                } finally {
                    slots.release();
                }
                throw rejected;
            }
        }
    }

    private void executeRequest(LaunchRequest request) {
        try {
            Job job = jobs.resolve(request.jobName());
            JobExecution execution = launcher.run(
                job, jobs.parameters(request));

            // Synchronous launcher has finished the job.
            store.recordTerminalExecution(
                request, execution.getId(), execution.getStatus());
        } catch (Exception launchOrMetadataFailure) {
            // Outcome may be uncertain (especially if DB/network failed
            // around execution creation). Never blindly auto-requeue.
            store.markForReconciliation(
                request,
                launchOrMetadataFailure.getClass().getSimpleName());
        }
    }
}
```

**`@EnableScheduling` must be enabled** in Spring configuration for `@Scheduled` to fire. `PriorityJobCatalog` and `PriorityLaunchStore` beans/implementations must also be registered. This code illustrates application-level orchestration and omits global admission, structured logging, queue write retries, leader failover, and shutdown draining.

Practical limitations to understand:

- If `store.recordTerminalExecution` fails, the job may already be `COMPLETED` while the queue still shows `CLAIMED`/`REVIEW`. The reconciler must check real metadata instead of relaunching.
- If `launcher.run` throws `JobExecutionAlreadyRunningException` or `JobInstanceAlreadyCompleteException`, **never** change `run.id` to rerun; inspect the `JobInstance`.
- If `launchWorkerExecutor` is shutting down, `RejectedExecutionException` before submission must **release the claim via CAS** or move the row to `REVIEW`. If `releaseUnstartedClaim` fails, operators need visibility into orphaned claims and the reconciler.
- Holding the semaphore throughout `launcher.run` **works only because the launcher is synchronous**. Switching to an async launcher requires tracking `JobExecution` lifecycle instead of releasing slots immediately.
- `BatchStatus.FAILED`/`STOPPED`/`UNKNOWN` must not automatically map back to `READY`. Store terminal statuses and apply separate retry policies—or `REVIEW` if ambiguous.
- A single poller instance does not cap **cluster-wide** job concurrency; three instances with four slots each can accept up to 12 jobs without a global capacity guard.

### 11.7. Why Not Run Synchronous Launches on the `@Scheduled` Thread?

If the `@Scheduled` thread calls `JobLauncher.run(...)` synchronously on a 4-hour job, all other polling ticks stall. The pattern above uses a separate worker executor to keep **scheduler ticks short** and a semaphore to bound active jobs. Equally, avoid spawning unbounded Java threads per trigger.

## 12. Store Implementation: Claim, Release, and Completion All Require CAS

To connect Java to PostgreSQL, the store can use `NamedParameterJdbcTemplate`. One `UPDATE ... FROM selected ... RETURNING` statement as in Section 9 claims a row, then maps it to `LaunchRequest`.

### 12.1. Spring JDBC Claim Sample

```java
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import org.springframework.batch.core.BatchStatus;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

final class JdbcPriorityLaunchStore implements PriorityLaunchStore {
    private final NamedParameterJdbcTemplate jdbc;

    JdbcPriorityLaunchStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<LaunchRequest> claimNext(
            String schedulerId, UUID token) {

        String sql = """
            WITH selected AS (
                SELECT request_id
                FROM batch_launch_request
                WHERE state = 'READY'
                  AND available_at <= CURRENT_TIMESTAMP
                ORDER BY priority DESC,
                         deadline_at ASC NULLS LAST,
                         requested_at ASC,
                         request_id ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE batch_launch_request q
            SET state = 'CLAIMED',
                claim_owner = :schedulerId,
                claim_token = :token,
                claim_until = CURRENT_TIMESTAMP
                              + INTERVAL '60 seconds',
                launch_attempts = launch_attempts + 1,
                updated_at = CURRENT_TIMESTAMP
            FROM selected
            WHERE q.request_id = selected.request_id
            RETURNING q.request_id, q.job_name, q.tenant_id,
                q.business_key, q.snapshot_version,
                q.priority, q.claim_token
            """;
        var params = new MapSqlParameterSource()
            .addValue("schedulerId", schedulerId)
            .addValue("token", token);

        List<LaunchRequest> claims = jdbc.query(sql, params,
            (rs, rowNum) -> new LaunchRequest(
                rs.getObject("request_id", UUID.class),
                rs.getString("job_name"),
                rs.getString("tenant_id"),
                rs.getString("business_key"),
                rs.getString("snapshot_version"),
                rs.getInt("priority"),
                rs.getObject("claim_token", UUID.class)));

        return claims.stream().findFirst();
    }

    private MapSqlParameterSource ownerParams(LaunchRequest request) {
        return new MapSqlParameterSource()
            .addValue("requestId", request.requestId())
            .addValue("token", request.claimToken());
    }

    @Override
    public void releaseUnstartedClaim(LaunchRequest request) {
        int affected = jdbc.update("""
            UPDATE batch_launch_request
            SET state = 'READY',
                claim_owner = NULL,
                claim_token = NULL,
                claim_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE request_id = :requestId
              AND claim_token = :token
              AND state = 'CLAIMED'
            """, ownerParams(request));
        if (affected != 1) {
            throw new IllegalStateException(
                "Claim changed; cannot release safely");
        }
    }

    @Override
    public void recordTerminalExecution(
            LaunchRequest request,
            long jobExecutionId,
            BatchStatus status) {

        String queueState = switch (status) {
            case COMPLETED -> "COMPLETED";
            case FAILED, STOPPED, ABANDONED -> "FAILED";
            default -> "REVIEW";
        };

        var params = ownerParams(request)
            .addValue("state", queueState)
            .addValue("jobExecutionId", jobExecutionId);
        int affected = jdbc.update("""
            UPDATE batch_launch_request
            SET state = :state,
                last_execution_id = :jobExecutionId,
                claim_owner = NULL,
                claim_token = NULL,
                claim_until = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE request_id = :requestId
              AND claim_token = :token
              AND state IN ('CLAIMED', 'RUNNING')
            """, params);
        if (affected != 1) {
            throw new IllegalStateException(
                "Claim changed; requires JobRepository reconciliation");
        }
    }

    @Override
    public void markForReconciliation(
            LaunchRequest request, String explanation) {
        var params = ownerParams(request)
            .addValue("summary", explanation);
        int affected = jdbc.update("""
            UPDATE batch_launch_request
            SET state = 'REVIEW',
                last_error_summary = :summary,
                updated_at = CURRENT_TIMESTAMP
            WHERE request_id = :requestId
              AND claim_token = :token
              AND state IN ('CLAIMED', 'RUNNING')
            """, params);
        if (affected != 1) {
            throw new IllegalStateException(
                "Claim changed before reconciliation mark");
        }
    }
}
```

This class illustrates **claims and core CAS transitions** of the interface. It is not a full production implementation because it omits **the reconciler, audit trail, transaction retry policy, global quotas, polling metrics, Spring `@Bean` wiring, permission checks, and startup recovery**. For `STOPPED`, the sample maps queue state to `FAILED` so a separate policy decides restarts; that is **queue state** and does not alter `BatchStatus.STOPPED` in the repository. Always run a business quality gate before treating queue `COMPLETED` as ready to publish.

**Intentional difference:** This claim query uses simple **strict base priority** for readability; Section 9 gives the full aging SQL. Pick **one single policy** in production rather than letting one scheduler use aging while another uses base priority.

### 12.2. Releasing Claims Safely

```sql
UPDATE batch_launch_request
SET state = 'READY',
    claim_owner = NULL,
    claim_token = NULL,
    claim_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE request_id = :requestId
  AND state = 'CLAIMED'
  AND claim_token = :claimToken;
```

Call only when **certain `JobLauncher.run` was never invoked** (e.g., executor rejected before submission). If the job already started, resetting to `READY` can trigger duplicate dispatches. Check affected row count and audit.

### 12.3. Completing the Queue Row Based on `JobExecution` Status

```sql
UPDATE batch_launch_request
SET state = :terminalQueueState,
    last_execution_id = :jobExecutionId,
    claim_owner = NULL,
    claim_token = NULL,
    claim_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE request_id = :requestId
  AND state = 'CLAIMED'
  AND claim_token = :claimToken;
```

`terminalQueueState` can be `COMPLETED` or `FAILED` after explicitly mapping `BatchStatus`. `BatchStatus.COMPLETED` means the job completed at the Batch layer; **the business quality gate may still block publication**, so never use queue `COMPLETED` to skip reconciliation. `BatchStatus.UNKNOWN` or inconsistent metadata must route to `REVIEW`.

### 12.4. Queue/Repository Coordination Cannot Be One Long Transaction

When `JobLauncher` uses JDBC `JobRepository` and the queue shares the same DB, **never hold a queue transaction open for the entire job duration**. A job runs many step/chunk transactions and can last hours; holding a row lock for hours creates severe bottlenecks. Instead use:

- A short transaction to claim.
- Framework-managed `JobRepository` transactions.
- A token-scoped terminal update once the job ends.
- A reconciler to bridge gaps between the two states.

## 13. Multi-Resource Admission: Selecting Jobs by Real Resources

A scheduler capping concurrent jobs at four will not protect the database if one job spawns 32 remote partitions while another runs one step. Define **resource pools** and expected/hard consumption limits:

```text
Capacity pool:
    total active jobs        = 4
    DB-heavy worker permits  = 12
    API in-flight permits    = 24
    CPU stage worker permits = 16

Requested resources:
  settlementCloseJob:    job=1, DB=4, API=2, CPU=2
  customerSyncJob:       job=1, DB=2, API=6, CPU=2
  historyBackfillJob:    job=1, DB=8, API=0, CPU=8
```

If settlement and backfill are active, the DB budget has already allocated 12 permits; another `customerSyncJob` needing 2 DB permits should not launch immediately under a hard cap. That is **resource-aware admission**, rather than relying blindly on `priority DESC`.

### 13.1. Soft Estimates vs. Hard Bounds

| Value | Role | Enforced? |
| --- | --- | --- |
| `estimatedSeconds` | Predicts deadline/slack | Does not guarantee real duration |
| `estimatedDbConnections` | Helps pick jobs fitting quotas | Mere estimate unless workers enforce caps |
| `maxActivePartitions` | Ceiling on job parallelism | Must be enforced at `PartitionHandler`/worker pool |
| `globalHttpRate` | Cluster-wide quota | Requires a shared rate limiter |
| `activeJobSlots` | Active job count | Does not directly measure CPU/DB load |
| `reservedCriticalSlots` | Capacity reservation | Requires explicit borrowing/preemption policy |

**Never treat estimated resource units as hard quotas.** If `historyBackfillJob` declares DB=8 while workers actually open 40 connections, the scheduler will still exhaust the DB. Enforce caps in thread/partition pools, JDBC pools, API gateways, or a distributed permit store.

### 13.2. Combining Job Priority with Multi-Dimensional Fit

Ordering steps:

1. Gather `READY` requests meeting time, dependency, and input snapshot preconditions.
2. Compute effective priority, aging, and deadline risk.
3. Check tenant/class quotas, active reservations, and **each resource dimension**.
4. If the top candidate does not "fit", scan a bounded number of subsequent candidates while preserving fairness—never let a large job be skipped thousands of times unrecorded.
5. Claim/admit with a transactional/leased resource reservation, then launch.
6. On completion or safe cancellation, release reservations using CAS/tokens.

**Critical race:** If Scheduler A checks "4 DB permits left" while Scheduler B simultaneously sees "4 left" and both launch 4-permit jobs, the system **overbooks**. Quotas and reservations must update atomically in a shared store; local semaphores are insufficient.

### 13.3. Reservation Records as a Dedicated Source of Truth

A `resource_reservation` table can track:

```text
reservationId
launchRequestId
resourcePool ("DB_HEAVY", "HTTP_RISK", ...)
amount
ownerToken / epoch
leaseUntil
state (RESERVED, ACTIVE, RELEASED, REVIEW)
```

When controllers support borrowing or quota adjustments, reservations need **generations and audits**. If an owner crashes, reclaim permits only after confirming old resource work is no longer consuming capacity improperly. For external processes, lease expiration does not prove a worker stopped; hard protection may require fencing at the sink.

## 14. Does Priority Apply to Already-Running Jobs?

Suppose a priority-10 backfill is 50% complete and holding 8 DB-heavy worker permits. A priority-90 settlement arrives. Three strategic choices exist:

### 14.1. Non-Preemptive Scheduling

**Do not stop the running backfill.** Simply stop launching new backfills and wait for slots/resources to free up. This is the **simplest and safest choice for restarts**, well suited when jobs are short or critical headroom is reserved.

Trade-off: settlement may wait behind a very long partition if backfills consumed all capacity. Requires capacity planning and SLA alerting.

### 14.2. Cooperative Throttling

Let the backfill continue while lowering its **HTTP permits, DB writer concurrency, or new partition admissions**, freeing headroom for settlement.

Example:

```text
Before settlement request:
    backfill DB active cap = 8
    settlement DB cap      = 0

After settlement becomes eligible:
    backfill admission cap = 4 (drain, do not kill chunks)
    settlement reserved    = 4
```

This only works if workers and managers actually support dynamic admission. Changing `gridSize` on an active `JobInstance` is **not** a built-in way to migrate partitions or safely shrink concurrency; build architecture-appropriate limiters and partition-dispatch controls.

### 14.3. Controlled Stop and Restart

When resources must be reclaimed quickly, operators can request stopping an execution (e.g., via `JobOperator.stop(jobExecutionId)`) **if policy and version support it**. Note:

- Stopping is normally **cooperative**, not instant. A chunk blocked on HTTP or a disconnected remote worker may not respond right away.
- Reassign the slot only once execution/worker state is clear.
- When restarting, reuse **the same `JobInstance`** and identifying params, verifying checkpoints and input snapshots.
- Ensure readers/writers provide proper `ItemStream`/idempotency semantics.
- Never update `BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` to `STOPPED` with ad-hoc SQL just to clear a slot on a dashboard.
- If non-DB side effects already occurred, enforce idempotency/outbox reconciliation before replaying.

### 14.4. Hard Preemption Is High-Risk

Killing a JVM or Kubernetes pod does not guarantee:

- Chunk transactions rolled back cleanly.
- Remote workers stopped writing to the business DB.
- Messages were ACKed or unACKed consistently.
- `JobRepository` did not remain stuck in `STARTED` after process loss.
- Output files were closed or published cleanly.

Without proven fencing and recovery protocols, **never treat killing processes as the default priority scheduling mechanism**.

### 14.5. Priority Inversion Under Step/Partition Parallelism

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant B as Backfill workers
    participant D as Shared database
    participant C as Critical settlement
    S->>B: Launch backfill during idle window
    B->>D: 12 DB-heavy partitions
    S->>C: Critical request arrives
    C->>D: Waits for connection/lock
    Note over C,D: High priority, yet resources are occupied
    S->>B: Lower admission, drain and reserve
    B-->>D: Active chunks commit / release resources
    D-->>C: Settlement gains capacity
```

This diagram illustrates resource coordination. In real deployments, lowering `backfill admission` must be enforced inside workers, managers, or gateways; the scheduler queue cannot reach into already-issued JDBC connections.

## 15. Dependency Scheduling: Priority Never Overrides Business Order

A pipeline may chain jobs:

```text
ingestPaymentsJob
       |
       v
validatePaymentsJob
       |
       v
settlementCloseJob
       |
       v
publishSettlementJob
```

If `publishSettlementJob` has priority 100 while `settlementCloseJob` is not `COMPLETED`, **never launch publish**. Priority operates strictly within **eligible** requests whose dependencies are met.

### 15.1. Using a Durable Dependency Gate

A request is eligible only when:

1. Input snapshots/manifests are sealed and verified.
2. Upstream `JobInstance`s for the matching business date/version reached the required status.
3. Business quality gates passed—not merely `BatchStatus.COMPLETED` if skips or quarantines occurred.
4. No execution with the same logical identity is currently active.
5. No operator hold, cancellation, or compliance block is active.

Tracking `upstreamJobCompleted=true` only in RAM loses dependency state on scheduler crashes. Persist event/manifest states durably and run a reconciler.

### 15.2. Dependencies vs. Multi-Step Jobs

For a simple pipeline where stages share restart boundaries, steps can live inside **one Spring Batch `Job`** using sequential `Step`s, `split`s, or conditional transitions.

Split into **multiple `Job`s** when cadence, ownership, SLAs, sealed intermediate outputs, independent reruns, or separate resource pools justify it. When splitting, use **durable dependency orchestration**.

### 15.3. Combining Deadlines with the Critical Path

A priority-90 job has a 02:00 deadline, depends on an upstream job estimated at 45 minutes remaining, and it is already 01:30. Boosting only the final job's priority **cannot make upstream finish instantly**. The scheduler must evaluate **the critical path**, emit early alerts, and prioritize upstream jobs/capacity along the dependency chain.

Never treat `deadline_at` as a certainty: estimates fluctuate with partition skew, I/O variance, backpressure, and downstream outages.

## 16. Multiple Trigger Sources: Cron, Events, and Manual Runs

| Trigger | How Request Is Created | Risk |
| --- | --- | --- |
| Fixed Cron | 01:00 daily | Overlap if prior period runs long |
| File/object arrival | When input manifest finalizes | Partial uploads / duplicate events |
| API/manual | Operator requests execution | Double-clicks or priority abuse |
| Upstream completion | Job A finishes and quality gate passes | Duplicate completion events |
| Scheduler recovery | Reconciles requests with unclear outcomes | Wrong retry on same `JobInstance` |

### 16.1. Cron Only Emits Intent

Example using Spring scheduling:

```java
import java.time.LocalDate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
final class SettlementRequestProducer {
    private final LaunchRequestService requests;

    SettlementRequestProducer(LaunchRequestService requests) {
        this.requests = requests;
    }

    @Scheduled(
        cron = "0 0 1 * * *",
        zone = "Asia/Ho_Chi_Minh")
    public void enqueueDailySettlement() {
        LocalDate businessDate = businessCalendarDate();
        requests.enqueueIfAbsent(
            "settlementCloseJob",
            "default-tenant",
            businessDate.toString(),
            "snapshot-" + businessDate,
            90);
    }

    private LocalDate businessCalendarDate() {
        // Must be resolved from the application's business calendar/closing window,
        // never blindly calling LocalDate.now().
        throw new UnsupportedOperationException(
            "Inject business calendar service");
    }
}
```

`LaunchRequestService` is an application service implementing the unique key, input validation, and enqueue transaction from Section 8. `businessCalendarDate()` is intentionally left as an **unimplemented integration point**, because businesses close for **yesterday**, previous business days, or complex timezone/cutoff rules. Do not copy this snippet assuming it already resolves your business date.

If multiple scheduler instances run `@Scheduled`, all may enqueue; **database unique constraints + payload checks** must guard against duplicates. Never assume `@Scheduled` acts as distributed leader election.

### 16.2. Never Add Random Identifying `run.id` to Dodge Overlap

If `2026-11-26` already `COMPLETED`, a duplicate Cron tick **must not** create a new instance via `run.id=timestamp`. If a deliberate rerun is needed after data fixes, issue a **new `snapshotVersion`/`operationVersion`** or an explicit correction `Job` with clear business semantics. Queue unique keys and `JobRepository` must stay consistent with that model.

### 16.3. Holds, Deadlines, and Time Windows

If settlement may only run after `inputReadyAt=01:15`, the request can be created at 01:00 with `available_at=01:15` and a dependency gate. Once the SLA expires, never silently delete the request; mark **deadline missed**, alert operators, and apply a continue-late or quarantine policy per business rules.

## 17. Retries, Restarts, and Scheduler Retry Budgets

Jobs fail due to bad data, DB deadlocks, HTTP 503s, broker timeouts, process crashes, or deployments. The scheduler must not treat every failure as "retry immediately".

### 17.1. Three Distinct Types of Retry

| Retry | Unit | Managed By | What Must Stay Stable |
| --- | --- | --- | --- |
| **Item/chunk retry** | Read/process/write in one step | Spring Batch fault tolerance | Business item key, transaction boundary |
| **Broker redelivery** | Message/`ChunkRequest`/`StepExecutionRequest` | Broker/consumer protocol | Correlation, ACK, business effect identity |
| **Scheduler job retry/restart** | Whole `JobInstance`/`JobExecution` | Orchestrator + `JobLauncher`/`JobOperator` | Identifying params, snapshot, recovery state |

If an HTTP client retries 3 times, Spring Batch retries 3 times, and the scheduler restarts the job 4 times, physical HTTP calls amplify dramatically—before even counting broker redeliveries. With remote chunking, replaying one chunk can resend hundreds of items.

**Set cross-layer retry budgets**: max attempts, elapsed time, jittered backoff, API quotas, per-resource retries, and escalation order. For permanent validation errors, keep the queue in `FAILED`/`HELD` for input repair instead of auto-launching 100 times.

### 17.2. Restart Decision Table

| Actual State | Orchestration Decision |
| --- | --- |
| `JobInstance` has no execution yet | Launch if request is `READY` and quota allows |
| Execution `COMPLETED` | Mark queue complete; do not restart same identifying params |
| Execution `FAILED` | Check restartability, input snapshot, backoff, retry budget |
| Execution `STOPPED` | Restartable per lifecycle/policy after confirmed stop |
| Execution `STARTED`/`STARTING`/`STOPPING` | Never launch a rival run; verify liveness and repository |
| Execution `UNKNOWN` | Quarantine/`REVIEW`; never assume it rolled back |
| Repository metadata unreadable | Do not guess status; pause launches and reconcile |
| Queue `CLAIMED` with no visible execution | Inspect T1–T3 crash window and owner token before releasing |
| Job `COMPLETED` but business publish failed | Investigate/retry publish quality gate; do not replay whole job |

### 17.3. Scheduler-Specific Retry Backoff

Example:

```text
Job: customerSyncJob
max scheduler retries: 3 restarts after initial failure
retry delay: 5m, 15m, 45m with jitter
deadline: 08:00 local business time
retryable causes: downstream transient outage
not retryable: invalid schema, permission, business conflict
action on exhaustion: FAILED + alert + operator review
```

A `retry_wait` period must not occupy a `JobExecution` slot while sleeping. Persist `available_at` for the next retry and release **the admission slot** once terminal execution state is verified. If the job is still running and the scheduler merely lost the reply, **never release or requeue blindly**.

### 17.4. Retrying the Same `JobInstance`

`JobInstance` = job name + **identifying `JobParameters`**. On legitimate restarts, keep the tenant/`businessKey`/`snapshotVersion` identifying that logical job. Avoid:

```java
new JobParametersBuilder()
    .addLong("run.id", System.currentTimeMillis()) // identifying by default
    .toJobParameters();
```

Using this snippet to "restart" a failed job creates **a new `JobInstance`**, potentially re-reading and re-writing all inputs. For a fresh business rerun, model an explicit **new snapshot or operation version**, idempotency/outbox, and audit trail.

### 17.5. Never Edit Spring Batch Metadata to Force Launches

Never run:

```sql
-- ANTI-PATTERN: never edit Batch metadata tables to bypass lifecycle
UPDATE BATCH_JOB_EXECUTION
SET STATUS = 'FAILED'
WHERE STATUS = 'STARTED';
```

After a process crash, metadata may remain `STARTED` though the JVM died. Follow a **verified safe recovery procedure**: check owners, processes, remote workers, transaction/output states, and use version-appropriate APIs/lifecycle steps instead of arbitrarily mutating `STATUS` or `VERSION`.

## 18. Scheduling Jobs Using Remote Partitioning or Remote Chunking

Queue-level job priority alone does not resolve resource contention inside **worker processes**.

### 18.1. Remote Partitioning

A manager `PartitionStep` dispatches `StepExecutionRequest`s for remote workers to run partitions. When a low-priority job launches 100 partitions:

- Hundreds of `READY` partition requests may sit on the broker.
- A newly launched critical job may wait behind long partitions in the shared worker pool.
- `JobRepository` tracks worker `StepExecution`s and restarts.
- Queue job priority **does not set broker priority on `StepExecutionRequest`s** or preempt active workers.

To enforce resource fairness, consider:

1. Dedicated worker pools/channels per service class if cost-justified.
2. Weighted admission/queue caps on partitions per job.
3. Bounded `TaskExecutorPartitionHandler` or pool-aware remote handler capacity.
4. Reserved worker slots for critical classes, letting backfills use spare slots.
5. Partition fencing/claims if Owner A and B could overlap after timeouts.

### 18.2. Remote Chunking

The manager holds the reader and sends `ChunkRequest`s over middleware; workers process and return `ChunkResponse`s. If a backfill manager floods the broker with chunks:

```text
Backfill manager publishes 10,000 chunks
Broker queue has 9,500 pending
Settlement job arrives, priority 90
Settlement chunks share the same worker queue
=> may wait behind thousands of old chunks
```

This is **head-of-line blocking**. Prioritizing settlement's launch alone is not enough. You need:

- Caps on **outstanding chunks** per job.
- Bounded broker prefetch and consumer concurrency.
- Per-class queues or fair worker dispatchers aligned with business SLAs.
- Preventing managers from reading/sending infinitely ahead of worker capacity.
- Preserving correlation/ACK/reply protocols and per-effect idempotency.

### 18.3. Is Broker Message Priority Enough?

Some brokers support message priority or separate routing, yet:

- Queue priority **cannot preempt** messages already prefetched or executing on consumers.
- Multiple consumers can commit and reply out of dispatch order.
- Broker priority knows nothing about dependencies, tenant quotas, `JobInstance`s, checkpoints, or SLAs.
- Retries and redeliveries can alter message properties depending on adapters/policies.
- If a broker queue lacks true priority support while code assumes it does, tests fail or starvation persists.

Treat broker priority as **an auxiliary optimization**; enforce scheduler-level resource budgets and end-to-end business guarantees.

### 18.4. Managing Surviving Workers After a Manager Crash

The manager JVM may crash while remote workers are still committing. When the scheduler sees the manager never reported completion:

1. Never assume workers stopped.
2. Inspect `JobRepository` and worker processes, leases, and correlations.
3. Prevent new `JobInstance`s from misconfigured scheduler retries.
4. Before assigning a new owner, enforce fencing, idempotency, and proper stop/recovery.
5. Do not count late replies as double completions.
6. Release quotas only once ownership and active work are confirmed clear.

**A "freed job slot" in the queue does not mean downstream traffic stopped.** When remote workers run independently, quotas must account for active remote work and lease/fencing state.

## 19. Choosing the Right Orchestrator: Custom vs. Off-the-Shelf Scheduler

| Model | Good When | What You Still Must Define |
| --- | --- | --- |
| Spring `@Scheduled` + `JobLauncher` | Few jobs, simple schedules, single JVM | Idempotency/overlap, priority, resource budgets |
| Custom durable queue + dispatcher | Custom business priority/fairness and fine-grained control | HA, reconciliation, metrics, ownership |
| Quartz Scheduler | Cron, persistent triggers, misfire policies, clustering | Job-level business quotas, Batch lifecycle, preemption |
| Kubernetes CronJob / external workflow | Containerized execution, process schedules/limits | Business `JobInstance` identity, restarts, priority/fairness |
| Airflow/Argo/enterprise orchestrator | Complex DAGs across teams/pipelines | Resource enforcement, idempotent effects, version compatibility |
| Central capacity/admission gateway | Multiple JVMs/jobs sharing downstream quotas | Ownership, failure modes, rate vs. concurrency |

**Do not conflate terms:** Quartz *trigger priority* influences which trigger fires first when thread pools are tight, but does not turn Spring Batch partitions into preemptible workloads. Kubernetes Pod priority/preemption neither replaces Spring Batch checkpoints nor guarantees DB side-effect correctness upon pod eviction.

### 19.1. When Is a Complex Priority Scheduler Unnecessary?

With two independent jobs each taking a few minutes, ample DB/API headroom, and tolerance for waiting, `@Scheduled` with overlap guards and monitoring may suffice. Building a distributed queue, leader election, leases, and reconciliation carries significant engineering cost.

Upgrade only when **evidence demands it**: job collisions, SLA misses, starvation, resource contention, tenant fairness/audit requirements, or multi-scheduler failover.

### 19.2. Never Let Two Orchestration Layers Both "Own" Launches

If Airflow, Quartz, and a custom dispatcher all try restarting a `JobInstance` on timeouts, you get:

- Two launch attempts with identical identifying params, one rejected by the repository.
- One orchestrator mutating `run.id` to bypass rejection, creating a duplicate `JobInstance`.
- One layer believing the job `FAILED` while another sees `RUNNING`.
- One stopping the job while the other immediately relaunches it.

Design **a single source of truth for launch/restart requests and ownership**, letting other layers emit signals or query status. Document ownership boundaries in runbooks.

## 20. Monitoring: Did Priority Actually Improve SLAs?

Assigning priority scores is not enough; verify how the scheduler **changed wait times and final outcomes**.

### 20.1. Core Metrics

| Metric | Units / Labels | Meaning |
| --- | --- | --- |
| `launch_requests_total` | `jobClass`/`tenantTier`/`result` | Enqueued, duplicate, and invalid requests |
| `launch_queue_depth` | `class`/`state` | How many requests are waiting |
| `launch_queue_age_seconds` | P50/P95/P99 | Are jobs waiting too long? |
| `launch_dispatch_delay_seconds` | requested → claim/launch | Launch SLA |
| `launch_attempts_total` | `jobClass`/`reason` | Retry/dispatcher attempts |
| `active_job_executions` | `jobClass`/`tenantTier` | Active jobs |
| `active_worker_partitions` | Job pool | Actual active partitions |
| `resource_permits_used` | DB/API/CPU pool | Is headroom preserved for critical? |
| `priority_inversion_seconds` | resource/class | Critical blocked by low-priority work |
| `starvation_alerts_total` | `class` | Requests exceeding max-wait |
| `deadline_miss_total` | `jobClass` | Missed SLAs |
| `job_duration_seconds` | P50/P95/P99 | Real per-job runtime |
| `job_queue_reconciliation_total` | `outcome` | Queue rows reconciled after crashes |
| `job_restart_attempts_total` | `job`/`reason` | Detecting retry storms |
| `broker_oldest_message_age` | worker pool | Is priority launch masked by broker backlog? |
| `db_pool_pending_connections` | pool | DB bottleneck |
| `useful_business_effects_total` | operation | Genuine committed work, excluding redeliveries |

**Note:** `jobClass` and `tenantTier` are bounded-cardinality labels; never put `requestId`, `JobExecutionId`, or `businessKey` into Prometheus labels. Put granular IDs into structured logs, traces, or audit tables.

### 20.2. Queue Wait Differs from Job Execution Duration

```text
requested_at = 01:00
available_at = 01:15  (dependency/input)
claimed_at   = 01:17
started_at   = 01:18
completed_at = 01:32

Time since request:      32 minutes
Eligible queue wait:      2 minutes
Claim-to-start lag:       1 minute
Job execution duration:  14 minutes
```

Do not blame the scheduler for "delaying the job 32 minutes" when the first 15 minutes were spent waiting on business inputs. Dashboards must separate:

- **Not-ready time** before `available_at` or dependency gates.
- **Eligible queue wait** caused by scheduling/admission.
- **Dispatch lag** from claim to actual `JobExecution`.
- **Execution time** spanning steps and partitions.
- **Publish/reconciliation time** when SLAs measure data availability.

### 20.3. SQL to Inspect Queue Backlog

```sql
SELECT
    state,
    CASE
        WHEN priority >= 80 THEN 'critical'
        WHEN priority >= 40 THEN 'standard'
        ELSE 'backfill'
    END AS priority_class,
    COUNT(*) AS request_count,
    MIN(requested_at) AS oldest_request,
    MAX(EXTRACT(EPOCH FROM (
        CURRENT_TIMESTAMP - requested_at
    ))) AS oldest_age_seconds
FROM batch_launch_request
GROUP BY state, priority_class
ORDER BY state, priority_class;
```

This queries the application queue table from Section 8. `oldest_age_seconds` measures age since enqueue, **not necessarily** eligible wait time; when `available_at` is in the future, compute eligible age separately.

### 20.4. Top Eligible Requests by Priority

```sql
SELECT
    request_id,
    job_name,
    tenant_id,
    business_key,
    priority,
    requested_at,
    available_at,
    deadline_at,
    CURRENT_TIMESTAMP - available_at AS eligible_age
FROM batch_launch_request
WHERE state = 'READY'
  AND available_at <= CURRENT_TIMESTAMP
ORDER BY
    priority DESC,
    deadline_at ASC NULLS LAST,
    requested_at ASC,
    request_id ASC
LIMIT 50;
```

This query uses **base priority**. If production uses aging or weighted fair share, dashboards should display **the exact effective policy** rather than an SQL order that diverges from the real dispatcher.

### 20.5. Finding Claims Needing Reconciliation

```sql
SELECT
    request_id,
    job_name,
    state,
    claim_owner,
    claim_token,
    claim_until,
    last_execution_id,
    launch_attempts
FROM batch_launch_request
WHERE state IN ('CLAIMED', 'RUNNING', 'REVIEW')
  AND (
      claim_until < CURRENT_TIMESTAMP
      OR state = 'REVIEW'
  )
ORDER BY claim_until ASC NULLS LAST;
```

This query returns a **suspect list**. Never blindly run `UPDATE state='READY'` across all results because remote `JobExecution`s may still be active.

### 20.6. Cross-Checking `JobRepository`

```sql
SELECT
    je.JOB_EXECUTION_ID,
    ji.JOB_NAME,
    je.STATUS,
    je.CREATE_TIME,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED,
    je.EXIT_CODE
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_NAME IN (
    'settlementCloseJob',
    'customerSyncJob',
    'historyBackfillJob'
)
ORDER BY je.CREATE_TIME DESC;
```

To map **one exact launch request** to its `JobInstance`, use `JobExplorer`/repository APIs with identifying `JobParameters`; joining solely on `JOB_NAME` mixes multiple business dates and snapshots.

**Note:** `BATCH_JOB_EXECUTION` is not a general priority queue table. It has no `priority`, `claimToken`, or application resource-quota columns. Never shoehorn business scheduling into `BATCH_*` tables by adding or altering columns outside framework conventions.

### 20.7. Querying `StepExecution` to Measure Partitioning Cost

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

The manager `StepExecution` in partitioning can aggregate worker counters; do not sum manager and workers together to infer unique items. High-priority jobs with rising worker `ROLLBACK_COUNT` due to DB contention indicate the scheduler **over-admitted** rather than helping the SLA.

## 21. Testing Priority Rules Before Wiring `JobLauncher`

Test the **pure policy** independently of brokers, `JobRepository`, and databases. The goal is deterministic, explainable ordering that never varies across scheduler JVMs or locales.

### 21.1. Java 17: Deterministic Comparator

A minimal model for policy tests:

```java
import java.time.Instant;
import java.util.Comparator;
import java.util.UUID;

record EligibleLaunch(
    UUID requestId,
    int priority,
    Instant requestedAt,
    Instant deadlineAt
) {}

final class LaunchOrder {
    static final Comparator<EligibleLaunch> BASE_PRIORITY =
        Comparator.comparingInt(EligibleLaunch::priority).reversed()
            .thenComparing(
                EligibleLaunch::deadlineAt,
                Comparator.nullsLast(Comparator.naturalOrder()))
            .thenComparing(EligibleLaunch::requestedAt)
            .thenComparing(EligibleLaunch::requestId);
}
```

This comparator mirrors `priority DESC, deadline_at ASC NULLS LAST, requested_at ASC, request_id ASC` from Section 12's SQL. It omits aging and quotas; with aging, pass **a fixed decision timestamp `now`** into the effective-priority calculation so tests stay deterministic rather than calling `Instant.now()` per candidate.

### 21.2. JUnit 5: Higher Priority and Tie-Breakers

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class LaunchOrderTest {
    @Test
    void priorityWinsWithinEligibleRequests() {
        Instant now = Instant.parse("2026-11-26T01:00:00Z");
        EligibleLaunch low = new EligibleLaunch(
            UUID.fromString("00000000-0000-0000-0000-000000000001"),
            10, now.minusSeconds(3600), null);
        EligibleLaunch high = new EligibleLaunch(
            UUID.fromString("00000000-0000-0000-0000-000000000002"),
            90, now, now.plusSeconds(900));

        List<EligibleLaunch> sorted = new java.util.ArrayList<>(
            List.of(low, high));
        sorted.sort(LaunchOrder.BASE_PRIORITY);

        assertEquals(high.requestId(), sorted.get(0).requestId());
    }

    @Test
    void deadlineWinsWhenBasePriorityTies() {
        Instant now = Instant.parse("2026-11-26T01:00:00Z");
        EligibleLaunch later = new EligibleLaunch(
            UUID.fromString("00000000-0000-0000-0000-000000000003"),
            50, now, now.plusSeconds(3600));
        EligibleLaunch sooner = new EligibleLaunch(
            UUID.fromString("00000000-0000-0000-0000-000000000004"),
            50, now, now.plusSeconds(600));

        List<EligibleLaunch> sorted = new java.util.ArrayList<>(
            List.of(later, sooner));
        sorted.sort(LaunchOrder.BASE_PRIORITY);

        assertEquals(sooner.requestId(), sorted.get(0).requestId());
    }
}
```

`priorityWins...` only proves **policy ordering**; it does not prove the real scheduler avoids overbooking or that Spring Batch finishes before deadlines.

### 21.3. Testing Aging

Seed 100 requests: 5 critical, 50 standard, 45 backfill, with continuous critical arrivals over hours. Verify:

- Effective priority obeys its designed cap.
- Backfills get scheduled within the expected `maxWait`.
- If the aging cap prevents backfills from overtaking critical jobs, tests verify **reserved share / fairness policies** rather than assuming aging prevents starvation by itself.
- Priority overrides are audited and never change identifying `JobParameters`.
- The comparator remains deterministic via the UUID tie-breaker when priority, deadline, and `requestedAt` tie.

### 21.4. Testing Resource Fit

Suppose the DB pool has 12 units and active backfill holds 8. Settlement needs 4 units and standard needs 6:

```text
available = 4 DB permits
settlement priority=90 requires=4 -> ADMIT
standard   priority=50 requires=6 -> WAIT
```

Once settlement takes 4 units, standard cannot exceed quota due to queue age. When the job completes, reservations release by token/generation and recover via reconciler on controller crashes.

A **concurrent resource test** must pit two schedulers against the shared quota store simultaneously to catch overbooking; single-threaded tests never prove atomicity.

## 22. Fault Injection: Testing the Scheduler in a Distributed System

A priority policy can pass unit tests and still fail under **process crashes, network partitions, broker redeliveries, lock contention, or multi-JVM schedulers**.

### 22.1. Minimum Matrix

| Test | Scenario Setup | Invariant to Enforce |
| --- | --- | --- |
| S01 | Three eligible jobs with differing priorities | Dispatcher selects per documented policy |
| S02 | Two jobs tie on priority, differ on deadline | Deterministic tie-breaker |
| S03 | Backfill waits continuously under steady critical load | Fairness / max-wait policy engages |
| S04 | Two schedulers claim the same row | Only one token/owner wins claim |
| S05 | Dispatcher crashes **after claim, before launch** | Request not lost; reconciled then safely released |
| S06 | Crash **after `JobExecution` created, before queue update** | Finds execution by identifying params; no duplicate launch |
| S07 | Job `COMMITTED`/`COMPLETED`, completion event lost | Queue reconciles from repository; no full-job replay |
| S08 | Executor rejects after claim | Token-scoped release or `REVIEW`, never stuck forever |
| S09 | Job execution stopped by operator | Stop verified; restarts same `JobInstance` |
| S10 | Backfill holds all DB permits when critical arrives | Reservation/headroom or controlled throttling |
| S11 | Same job enqueued by two Cron instances | Unique queue key + fingerprint guard |
| S12 | Retry request with same key, different payload | Conflict raised; no silent overwrite |
| S13 | Low-priority job runs 4 hours | High priority does not arbitrarily kill remote workers |
| S14 | Top job lacks resource units, smaller queued job fits | Backfilling/fairness policy applied accurately |
| S15 | Global reservation coordinator loses network | Safe fallback; zero quota overbooking |
| S16 | Worker A's lease expires while still writing DB | Fencing / side-effect guard rejects stale owner |
| S17 | Remote chunk replies arrive late/out of order | Manager uses correlation; reply order ≠ priority completion |
| S18 | Cron triggers delayed by downtime | Misfire/recovery avoids startup "launch storm" |
| S19 | Business deadline passes while queue is still `READY` | Deadline miss reported; request not dropped |
| S20 | Job dependency incomplete despite priority 100 | Dependency gate blocks launch |
| S21 | Two jobs with identical identifying params from different paths | Repository/queue prevents competing executions |
| S22 | Worker crashes after business commit, before broker ACK | Item idempotency prevents duplicate business effects |
| S23 | Thousands of `READY` rows with aging `ORDER BY` | Queue claim latency/index/sort meets SLO |
| S24 | Policy switched from strict priority to weighted fairness | Policy version/audit guarantees rollback and explainability |

### 22.2. S04: Testing Atomic Claims on Real PostgreSQL

Do not mock `SKIP LOCKED` with H2/in-memory DBs and assume production PostgreSQL concurrency is safe. Use a real PostgreSQL test database and two concurrent transactions:

```text
Given:
  one eligible READY row, request R

Scheduler A:
  BEGIN
  claim SQL with owner=A token=T1
  hold transaction at test barrier before COMMIT

Scheduler B:
  BEGIN
  run claim SQL with owner=B token=T2
  FOR UPDATE SKIP LOCKED skips row R
  receives empty result or claims another row
  COMMIT

Scheduler A:
  COMMIT

Assert:
  row R state=CLAIMED
  owner=A, claimToken=T1
  exactly one claim for R
```

Then repeat with reversed commit order. If B picks up a lower-priority row, that is valid `SKIP LOCKED` semantics; **never claim strict highest priority holds across locked rows**.

### 22.3. S05/S06: Hardest Boundaries Are Claim and Launch

```mermaid
sequenceDiagram
    participant D as Dispatcher
    participant Q as Queue DB
    participant L as JobLauncher
    participant R as JobRepository
    D->>Q: Claim request R, token T1
    Q-->>D: CLAIMED committed
    Note over D,L: Crash window A: before run()
    D->>L: run(job, identifying params)
    L->>R: Create/find JobInstance and JobExecution
    Note over L,R: Crash window B: repository has execution
    L-->>D: JobExecution result
    D->>Q: Set COMPLETED/FAILED + executionId (CAS T1)
    Note over D,Q: Crash window C: before queue result write
```

**Test A:** kill dispatcher right after claim. Reconciler re-enqueues only after confirming zero execution exists, old token lost authority, and reservations released cleanly.

**Test B:** kill dispatcher after `JobRepository` created the execution, before the queue saved `lastExecutionId`. On recovery, reconciler finds `JobInstance` via **identifying params** without minting a new `JobInstance` via `run.id`.

**Test C:** job finishes while queue stays `CLAIMED`. Reconciler marks queue completed once repository and quality gates pass—never relaunching "because completion wasn't received".

### 22.4. Testing Job Restart After Step Failure

```text
JobInstance: settlementCloseJob
  tenantId=tenant-A
  businessKey=2026-11-26
  snapshotVersion=S1

Execution 101: FAILED after 7 committed chunks
Scheduler policy: retry after 10 minutes
Execution 102: restart SAME JobInstance
Expected:
  checkpoint compatible with same input snapshot
  no duplicate business side effects
  only one active execution of same JobInstance
  no new identifying random run.id
```

Tests must also verify `StepExecution` metadata, remote worker ownership, and valid outputs after restart. If `Execution 101` stays `STARTED` after a kill, never force restart via uncontrolled SQL metadata edits.

### 22.5. Testing Scheduler Load / Priority Inversion

Simulated inputs:

```text
01:00: 100 backfill requests priority=10
01:01:   4 standard requests priority=50
01:02:   2 settlement requests priority=90

Capacity:
  active jobs = 4
  DB permits  = 12

Backfill:
  each job uses 4 DB permits, runs 30 minutes

Settlement:
  each job needs 4 DB permits, deadline 01:20
```

If three backfills already hold all 12 DB permits when settlement arrives, even if settlement tops the queue, it **cannot immediately access the DB**. Tests must prove reserved headroom or cooperative throttling/stopping gives SLAs a viable chance. If workloads are non-preemptible and lack headroom, report **SLA at risk** instead of promising priority 90 always saves the day.

### 22.6. Testing Starvation Under Endless Critical Load

Run a simulation where critical arrival rate exceeds available capacity for hours. Pure strict priority may prevent backfills from **ever being dispatched**. If the product guarantees `backfill starts within 12 hours`, test **weighted fair or reserved capacity**—not merely an aging cap sitting below every critical score.

### 22.7. Testing with a Real Broker and Remote JVMs

A critical job uses remote partitioning or remote chunking:

- Worker A commits first, yet its reply drops.
- Broker redelivers the request to Worker B.
- Manager times out and the scheduler thinks the critical job failed.
- If the scheduler launches a new job unconditionally, owner/checkpoint conflicts occur.

Acceptance criteria: zero duplicate business effects, zero unfenced dual owners, queue/repository reconciled, accurate final status. Tests must exercise **real broker redelivery**, not just mocking a handler called twice.

## 23. Operations Runbook for Multi-Job Priority

### 23.1. When a Critical Job Risks Missing Its Deadline

1. Identify the job's **critical path**: unready dependency, queue admission, worker execution, API/DB latency, or publishing.
2. Check `deadline_at`, eligible queue wait, estimated remaining runtime, and whether input snapshots are ready.
3. Inspect resource reservations: which DB/HTTP slots are held by low-priority work?
4. If reserved capacity exists, confirm it is genuinely enforced at workers/partitions/gateways.
5. If priority must change, use an audited API/operator override; **never alter identifying `JobParameters`**.
6. Avoid launching a second critical job "just to be safe" for the same business key.

### 23.2. When Reclaiming Resources from a Backfill

7. Stop dispatching **new backfills** from the queue.
8. Lower backfill admission/concurrency per protocol, letting in-flight chunks finish.
9. If an execution must stop, use `JobOperator`/valid lifecycle controls, poll status, and verify remote workers.
10. Never arbitrarily kill workers without knowing whether business effects committed.
11. Never free resource reservations before real quotas are reclaimed; enforce fencing, timeouts, and reconciliation.

### 23.3. When a Scheduler Crashes or Restarts

12. Pause automatic redispatch on ambiguous `CLAIMED`/`RUNNING`/`REVIEW` rows.
13. Query `JobExplorer`, `JobRepository`, and identifying params to locate real executions.
14. Cross-check process liveness, pending broker replies, and remote ownership.
15. For `COMPLETED` jobs, update the queue via token/epoch after quality gates.
16. For `FAILED`/`STOPPED` jobs, apply retry budgets and backoff on the same `JobInstance`.
17. For `UNKNOWN` outcomes, keep in `REVIEW` without spawning a new `JobInstance`.
18. Reopen dispatch gradually per resource class, monitoring queue age and DB/API saturation.

### 23.4. When Low-Priority Jobs Experience Starvation

19. Check whether class quotas and aging caps genuinely allocate capacity to low-priority work.
20. Inspect whether high-priority requests are being duplicated or hitting retry storms, creating phantom load.
21. Consider reserved minimum shares, weighted fair queues, or off-peak backfill windows.
22. Never "fix" starvation by letting backfills bypass dependencies or exceed global quotas.

### 23.5. When Active Jobs Rise Yet Throughput Drops

23. Cross-check job slots against active worker partitions, DB pool waits, transaction durations, and HTTP 429/503s.
24. Reduce admission or concurrency on saturated resource pools instead of raising thread pools.
25. Check whether a high-priority job opened too many partitions and starved peers.
26. Measure **useful committed records/s**, not launched job counts or delivered message counts.
27. Record rule versions/overrides and compare before/after baselines to justify decisions.

**Runbook objective:** Restore SLAs **without creating duplicate `JobInstance`s, losing data, violating Batch metadata lifecycles, or triggering retry storms**.

## 24. Common Misconceptions and Implementation Bugs

| Misconception | Why It Is Wrong | Proper Design |
| --- | --- | --- |
| "Spring Batch auto-prioritizes `priority=100` jobs." | No built-in global priority scheduler | Separate durable queue and admission policy |
| "Cron 01:00 means the job must start at 01:00." | Trigger ≠ available resources | Track eligible wait, quotas, and deadlines |
| "`@Scheduled` only runs on one node." | Multiple JVMs all trigger | Idempotent enqueue + distributed claim |
| "`JobLauncher.run` is always synchronous." | Launcher may use an async executor | Explicit launcher config and status tracking |
| "Releasing the semaphore right after `run` is safe." | Async launcher may still be running | Hold until terminal execution or use sync launcher |
| "`JobRepository` is a durable priority queue." | Persists execution lifecycles, not requested priority | Application queue table + reconciler |
| "`JobExecutionId` is business identity." | Restarts generate new execution IDs | Job name + identifying params |
| "Changing priority requires a new identifying param." | Creates a distinct `JobInstance` | Keep priority non-identifying / queue-only |
| "`run.id=now()` restarts `FAILED` jobs." | Creates a new `JobInstance`, risking duplicate replays | Restart with identical identifying params |
| "Higher-priority jobs always finish first." | Launch order ≠ finish order | Dependencies + SLA-aware capacity |
| "Increasing `gridSize` lets critical jobs cut in line." | Partition hint is not global job priority | Worker admission and resource reservations |
| "Job count = 4 keeps the DB safe." | One job can open dozens of partitions | Multi-resource quota enforcement |
| "Local `Semaphore(4)` means 4 cluster-wide jobs." | Multiple schedulers add up | Global reservations and leases |
| "`SELECT` then `UPDATE` is a safe claim." | Two schedulers can read the same row | Atomic CAS / `SKIP LOCKED` claim |
| "`SKIP LOCKED` always preserves strict highest priority." | Locked high-priority rows get skipped | Document queue semantics and test |
| "Expired claim TTL proves the job died." | Remote workers/executions may still run | `REVIEW` + `JobRepository` reconciliation |
| "Higher priority can preempt any chunk." | Forced cancel can corrupt transactions | Cooperative stop, drain, fencing |
| "Lost ACK means the worker didn't commit." | Commit and ACK sit on different boundaries | Business idempotency + correlation |
| "A small aging cap always prevents starvation." | High critical load can still take every slot | Fair shares, reserved capacity, max-wait |
| "Tight deadline guarantees on-time finish." | Duration estimates, dependencies, and downstream vary | Slack and critical-path alerts |
| "Broker priority solves end-to-end SLAs." | Prefetch, redelivery, and worker states differ | Queue + worker + resource scheduling |
| "`COMPLETED` means complete, published output." | Filters, skips, or separate publish steps exist | Reconciliation / quality gates |
| "CI only needs priority comparator tests." | Misses PostgreSQL races, crashes, and recovery | Integration + fault-injection tests |
| "Edit `BATCH_JOB_EXECUTION.STATUS` to free a slot." | Breaks lifecycles and optimistic locking | Supported API/protocol recovery |
| "Every failed job should restart immediately." | Retry storms, poison inputs, quota exhaustion | Error taxonomy, backoff, max attempts |

## 25. Capstone Lab: Priority Scheduling for 5 Jobs

**Context:** A large data platform runs five Spring Batch jobs:

| Job | Priority | SLA | Max Parallelism | Resource Class |
| --- | ---: | --- | --- | --- |
| `settlementCloseJob` | 95 | Publish before 02:00 | 4 partitions | DB+API |
| `fraudScreeningJob` | 85 | Finish within 45 min | 8 partitions | API-heavy |
| `customerSyncJob` | 55 | Finish before 08:00 | 6 partitions | DB+network |
| `analyticsSnapshotJob` | 35 | Finish within the day | 8 partitions | DB+CPU |
| `historyBackfillJob` | 10 | Best effort | 16 partitions | DB+CPU |

Total capacity: 4 active job slots, 12 DB-heavy worker permits, 20 in-flight API requests, and 200 API requests/s. Two scheduler JVMs run concurrently for HA; remote workers can outlive manager crashes.

### Part A — Define Identity, Priority, and SLAs

1. Define identifying `JobParameters` per job: tenant, business date/key, immutable snapshot/operation version.
2. Define **queue-only or non-identifying** fields: priority, `createdAt`, deadline, `schedulerId`, `requestId`.
3. Create critical/standard/backfill classes and restrict who may raise priorities.
4. Distinguish `available_at` from `deadline_at` along with input/dependency eligibility.
5. Define max-wait/fairness for backfills; explain why a 20-point aging cap alone is insufficient when critical stays at 95.
6. Calculate expected resource reservations across all five jobs; specify which hard caps are enforced at workers/APIs.

### Part B — Durable Queue and Dispatcher

7. Create `batch_launch_request` with the unique constraint from Section 8.
8. Implement an idempotent enqueue API: two calls with the same logical business key create only one request.
9. Test the same key with a different `input_fingerprint`; verify a conflict error is raised.
10. Implement claims using `FOR UPDATE SKIP LOCKED` and token CAS; test contention on real PostgreSQL.
11. Configure a synchronous `JobLauncher` on a dedicated executor capped at 4 active jobs in a single-JVM test.
12. Add a global admission/lease registry across 2 JVMs for a hard cluster cap of 4—never use two independent local semaphores and claim the global cap is 4.
13. Resolve jobs from a whitelist; never let API callers supply arbitrary Java class names.
14. Create executions with stable identifying params and record terminal metadata back to the queue.

### Part C — Dependencies, Fairness, and Resource Fit

15. Add a dependency so `analyticsSnapshotJob` starts only after `customerSyncJob` produces a valid snapshot.
16. Enqueue priority-95 settlement while backfill holds 8 DB permits; test headroom/throttling policies.
17. Enqueue 100 backfills alongside continuous critical arrivals; measure max queue wait and fairness.
18. Test resource fit: a priority-50 large job cannot fit DB permits while a smaller priority-35 job runs if backfilling is allowed.
19. Add deadline/slack alerts when projected finish passes deadline; never confuse alerts with passing SLAs.
20. Throttle remote-chunk producers when broker queues back up instead of just bumping priority once backlogs grow.

### Part D — Fault Injection and Recovery

21. Have 2 scheduler JVMs claim the same row; assert only one claim token wins.
22. Kill the scheduler after claim before `JobLauncher.run`; let the reconciler verify and safely release.
23. Kill the scheduler after repository execution creation before queue update; locate the `JobInstance` by identifying params.
24. Fail a job after three committed chunks; restart the same `JobInstance` and verify business rows have zero missing or duplicate records.
25. Drop manager replies while remote workers still run; ensure no duplicate work launches.
26. Test cooperative operator stop of a backfill when a critical job arrives; inspect DB transactions, checkpoints, and worker liveness.
27. Fail the terminal queue update after job `COMPLETED`; reconciler must update the queue without re-running the job.
28. Inject a 20-minute 503 API outage; test retry budgets, deadline alerts, circuit breakers, and backpressure.
29. Simulate a network partition between scheduler and quota coordinator; verify global hard caps and fallbacks.
30. Inject duplicate Cron ticks and delayed triggers after an outage; verify deduplication, misfire policy, and zero startup launch storms.

### Part E — Operations Reporting

31. Plot `requested → eligible → claim → start → end → publish` timelines per job.
32. On one dashboard, display `queue age`, `active jobs`, `worker partitions`, `DB pending`, `HTTP 429/503`, `useful commits/s`, and deadline misses.
33. Compare strict priority, priority+aging, and weighted fair scheduling under identical workloads.
34. Categorize why each delayed job waited: dependency, missing input, quota, priority, hold, or recovery.
35. Write runbooks for scheduler failover, unknown outcomes, critical SLA misses, and low-priority starvation.
36. Select the right policy based on **SLAs, fairness, resource saturation, and business correctness**, not merely launched job count.

### Self-Check Questions

1. How do `JobDefinition`, `JobInstance`, `JobExecution`, and `LaunchRequest` differ?
2. Why is `@Scheduled` not equivalent to a durable priority scheduler?
3. Does priority guarantee a higher-priority job finishes before a lower-priority job?
4. When Job A depends on Job B, can A's high priority bypass the dependency?
5. Why should priority live in queue metadata or as a non-identifying parameter?
6. What risk does adding a random `run.id` on restart introduce?
7. What do strict priority and weighted fairness trade off?
8. Why does capped aging not automatically eliminate starvation?
9. What is priority inversion on DB connections?
10. When do you need multi-resource admission instead of only capping active job count?
11. Why do local `Semaphore(4)` guards across three JVMs not enforce a global cap of 4?
12. What does `FOR UPDATE SKIP LOCKED` protect, and when does it not preserve strict priority?
13. Why must the claim transaction commit before calling `JobLauncher.run`?
14. Why require a claim token in completion updates?
15. Does an expired claim TTL prove the job is dead?
16. After a crash between repository execution creation and queue update, what must the reconciler do?
17. Why must you know whether the launcher is sync or async when holding an execution permit?
18. If remote workers survive a manager crash, is auto-reassigning safe?
19. Do queue `COMPLETED` and job `COMPLETED` automatically prove business output is valid?
20. In remote chunking, how can broker FIFO/prefetch mask job priority?
21. How does preemption differ from cooperative throttling?
22. Why is `JobOperator.stop` not an instant JVM kill?
23. Do `STOPPED`, `FAILED`, and `UNKNOWN` share the same retry policy?
24. Why should you never edit `BATCH_JOB_EXECUTION.STATUS` directly for a crashed job?
25. How does eligible wait differ from total request age?
26. Which workload conditions must remain fixed to compare priority policies fairly?
27. Which signals prove a job received priority **on real resources**, not just in the queue?
28. When a deadline passes, should unrun requests be automatically deleted?
29. Why can scheduler-layer retries amplify chunk/broker retries?
30. When should you choose Quartz or an external orchestrator instead of building a custom durable queue?

## 26. References

- [Spring Batch 5.2 — Job](https://docs.spring.io/spring-batch/reference/5.2/job.html).
- [Spring Batch 5.2 — Configuring JobLauncher](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-launcher.html).
- [Spring Batch 5.2 — Configuring JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — JobParameters / JobInstance](https://docs.spring.io/spring-batch/reference/5.2/domain.html).
- [Spring Batch 5.2 — JobOperator and Monitoring](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html).
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html).
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).
- [Quartz Scheduler — Configuration and Trigger Priority](https://www.quartz-scheduler.org/documentation/).
- [PostgreSQL — SELECT / Locking Clause / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html).
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html).
- [Micrometer — Metrics Concepts](https://docs.micrometer.io/micrometer/reference/).

**Key Takeaway:** Priority across multiple Spring Batch jobs is far more than sorting a list by the biggest number. Separate **launch requests**, **`JobInstance`**, **`JobExecution`**, and **real resources**; use a durable queue + atomic claims across multiple schedulers, keep identifying parameters stable, and combine priority with dependencies, deadlines, fairness, and resource reservations. Running jobs **cannot be safely preempted simply because an urgent job arrives**: use reserved headroom, cooperative throttling, or controlled stop/restart. On scheduler crashes, reconcile the queue against `JobRepository` and remote workers before re-dispatching. The right outcome is **achievable SLAs, zero uncontrolled starvation, respected quotas, and complete, duplicate-free business effects**—not merely launching high-priority jobs earlier.
