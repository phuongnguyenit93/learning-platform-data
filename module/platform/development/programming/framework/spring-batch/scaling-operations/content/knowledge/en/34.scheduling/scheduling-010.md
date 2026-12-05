# Time-Based Worker Orchestration in Spring Batch

> **Chapter:** Scheduling
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume data workloads via multi-threaded steps, parallel steps, partitioning, and appropriate distributed models. This lesson focuses on launch schedules, when workers receive new work, resource limits, thread safety, retry/restart, and safe job operation when multiple processes coordinate.

When a job processes 30 million records across 20 workers, the question is not just **"what time does the job start?"** You must also decide **when workers are allowed to accept new work**, how many workers run at each hour, when to stop intake due to peak OLTP load, how to handle backlogs from missed periods, and how to stop two workers from executing the same partition after a timeout.

In Spring Batch, the **scheduler**, **`JobLauncher`**, **manager step**, **`PartitionHandler`**, **`JobRepository`**, and **remote workers** hold distinct responsibilities. Time-based worker orchestration is about designing those coordination boundaries—**not attaching `@Scheduled` to every worker and calling `JobLauncher.run(...)` indiscriminately**.

## Learning Objectives

After finishing this lesson, you will be able to:

1. Distinguish **`JobInstance` trigger schedules**, **partition/chunk dispatch schedules**, **worker capacity schedules**, and **output publication schedules**.
2. Design a coordinator with stable `JobParameters` that never launches duplicate logical jobs across multiple scheduler replicas or re-fired crons.
3. Choose among **local partitioning**, **remote partitioning**, **remote chunking**, and **custom durable work queues** based on hourly orchestration needs.
4. Understand that `gridSize`, partition count, worker concurrency, concurrent chunks, and database capacity are **distinct concepts**.
5. Enforce operating time windows, admission control, backpressure, autoscaling, and graceful shutdown without breaking job checkpoints.
6. Design claims, leases, and fencing for **custom work queues** when dynamic dispatch is required, distinguishing them from partitioning's `StepExecution` model.
7. Operate missed schedules, backfills, retries/restarts, ambiguous timeout states, and publish gates keyed by business date/snapshot.
8. Build metrics, logs, concurrency/fault-injection tests, and runbooks for multi-worker systems.

## 1. Real-World Scenario: Workers Cannot Run at Max Capacity All Day

A retail platform has:

- A daily transaction aggregation job processing ~**30 million records** from the previous day.
- **24 remote workers** able to run on independent pods.
- A business database that must prioritize online users from 08:00 to 22:00.
- An API provider enforcing a strict cluster-wide requests/s cap.
- A business requirement to finish before report publication at 07:00.
- Skewed partition sizes plus occasional worker crashes.

Initial orchestration timeline:

~~~text
00:30  Input snapshot is finalized.
01:00  Scheduler requests launching the manager job.
01:00  Manager splits partitions from an immutable manifest.
01:05  Workers claim work units within capacity limits.
04:00  Failed workers retry/restart per policy without altering inputs.
06:00  Reconcile outputs/quarantine and evaluate the publish gate.
07:00  Publish if eligible; otherwise alert and block publication.
08:00  Throttle or stop admitting new batch work to protect OLTP.
~~~

This is an **illustrative policy**, not built-in Spring Batch magic. Implementing it accurately requires orchestration, resource controls, durable state, and observability.

### What Happens with `@Scheduled` Alone?

~~~java
// Anti-pattern if deployed on every worker pod:
@Scheduled(cron = "0 0 1 * * *")
public void runEverything() {
    jobLauncher.run(importJob, new JobParameters());
}
~~~

If all 24 pods carry this bean, all 24 pods call the launcher at 01:00. Passing an empty `new JobParameters()` also fails to express business date/snapshot; after the first completion, the same `JobInstance` will not re-run on subsequent days as intended. If each pod adds an identifying timestamp to dodge that error, multiple `JobInstance`s process the same input and duplicate side effects.

**First principle:** Have **one logical manager launch per data period**, while scaling workers at **the dispatch/consumption and capacity layer**.

## 2. Four Schedule Types You Must Not Conflate

| Schedule or Policy | Unit Controlled | Example | Primary State Store |
| --- | --- | --- | --- |
| **Job trigger schedule** | One `JobInstance`/`JobExecution` | 01:00 daily | Scheduler/run registry + `JobRepository` |
| **Work dispatch/admission** | Partition/chunk/work unit granted | Stop dispatching work when DB saturates | Manager/handler/broker/queue |
| **Worker capacity schedule** | Active worker/consumer count | 24 replicas overnight, 4 daytime | Orchestrator/HPA/KEDA/worker pool |
| **Publication schedule/gate** | Released output revision | Publish only after reconciliation | Business manifest/run registry |

A scheduler may handle the first category well without providing the other three.

### Distinguishing Time Points and Controls

- **Cron schedule** defines *when to trigger*, not how long the job runs.
- **Time window** defines *when new work may be admitted*.
- **Concurrency limit** defines *at most how many units run concurrently*.
- **SLA deadline** defines *when results or alerts are due*.
- **Retry/backoff policy** defines *when to retry a failed unit*.
- **Restart policy** defines *when to create a new execution for the same `JobInstance`*.

Never try to replace all of those decisions with a single cron expression.

## 3. Coordinator, Manager, and Workers Diagram

~~~mermaid
flowchart TB
    SCH["External scheduler / cron"] --> CO["Launch coordinator<br/>business date, snapshot, policy"]
    CO --> JR[("JobRepository<br/>JobInstance/JobExecution")]
    CO --> JL["JobLauncher"]
    JL --> MAN["Manager JobExecution"]
    MAN --> PAR["Partitioner / chunk manager"]
    PAR --> ADM{"Admission & capacity<br/>within allowed window?"}
    ADM -- "Yes" --> MSG["TaskExecutor / broker"]
    ADM -- "No" --> HOLD["Hold/backpressure<br/>durable pending work"]
    MSG --> W1["Worker A"]
    MSG --> W2["Worker B"]
    MSG --> W3["Worker C"]
    W1 --> BD[("Business DB / storage")]
    W2 --> BD
    W3 --> BD
    W1 --> JR
    W2 --> JR
    W3 --> JR
    JR --> OBS["Monitoring / stop / restart"]
    BD --> REC["Reconciliation & publish gate"]
~~~

This diagram groups **logical responsibilities**; not every Spring Batch setup includes a built-in `AdmissionController` class. With remote partitioning, you adjust worker consumer concurrency, broker dispatch, and pool sizing; with custom work queues, admission happens directly at claim time.

### Source of Truth for Each Question

| Question | Authoritative Source |
| --- | --- |
| Which data period must run? | Business schedule/run registry + sealed input manifest |
| Has this job run or is it running? | `JobRepository` with identifying `JobParameters` |
| Which worker steps are `COMPLETED`/`FAILED`? | `StepExecution` and `ExecutionContext` |
| Did the request reach a worker? | Middleware delivery/ACK/correlation |
| Did the business side effect occur? | Authoritative business output/ledger/provider |
| Should new work be admitted right now? | Admission policy + capacity telemetry |
| May outputs be published? | Reconciliation and quality gate |

**Never** assume outputs committed merely because the scheduler logged "triggered", the manager got a reply, or a pod turned `Ready`.

## 4. Choosing the Right Spring Batch Orchestration Model

### 4.1. Local Partitioning

The manager `PartitionStep` splits inputs into `ExecutionContext`s, and `TaskExecutorPartitionHandler` (or its builder) runs worker `StepExecution`s on a thread pool inside **the same JVM**.

- Fits when one host has sufficient CPU/RAM/I/O and multi-node scaling is unnecessary.
- Schedule at **the manager** and bound the worker pool.
- Never create separate `JobExecution`s per partition.
- Never assume `@StepScope` makes a stateful reader thread-safe inside **multi-threaded chunks**.

### 4.2. Remote Partitioning

The manager sends **partition execution requests** over middleware; workers run **worker steps** on remote JVMs/pods.

- Fits when each partition owns a clear input range, file, or object.
- Workers own separate `StepExecution`s and `ExecutionContext`s backed by a shared metadata repository per architecture.
- Consumer counts can scale by hour or backlog, yet changing worker counts never authorizes changing **partition mappings** within the same `JobInstance`.
- A timed-out worker may still be writing; check liveness, enforce leases/fencing where needed, and use idempotent writers.

### 4.3. Remote Chunking

Typically the manager **reads inputs**, splits chunk requests, sends them to workers for processing/writing, and collects replies.

- Hourly worker capacity adjusts consumer counts and outstanding request caps.
- Manager/reader load is separate; under-provisioned workers inflate **in-flight/backlog** counts.
- Broker requeues or lost ACKs can redeliver chunks.
- Workers never call `JobLauncher` per chunk.

### 4.4. Custom Durable Work Queue

When you need millions of fine-grained work units with priorities, leases, per-tenant scheduling, or dynamic rerouting, the application can use a queue table/transport with durable **claims**.

This is **a custom/complementary model**, not automatic Spring Batch remote partitioning. If you already use Spring Batch remote partitioning and `JobRepository` for worker `StepExecution`s, **never layer an independent scheduler/lease over the same partitions without one unified ownership model**.

| Need | Typically Suitable Approach |
| --- | --- |
| Few fixed partitions, balanced workload | Static partition plan + worker pool |
| Many files/objects of varying sizes | Partition by file with grouping and skew tracking |
| Chunks carry payloads; workers process/write independently | Remote chunking |
| Data splits cleanly by tenant/range and workers read directly | Remote partitioning |
| Many small tasks with custom business claims/leases/retries | Durable work queue/dispatcher with clear ownership |

## 5. Identifying `JobParameters`: Recurring Schedules Do Not Mean New Logical Work

Suppose a job runs once per day on yesterday's snapshot:

~~~text
jobName       = settlementImport
businessDate  = 2026-11-25
manifestId    = settlement-2026-11-25-v1
triggeredBy   = SCHEDULER
~~~

A `JobInstance` is defined by **job name + identifying `JobParameters`**; a `JobExecution` is one run/restart attempt of that instance.

~~~text
JobInstance 100:
  settlementImport + businessDate=2026-11-25
  + manifestId=settlement-2026-11-25-v1

  JobExecution 501 FAILED
  JobExecution 502 COMPLETED (restart of same JobInstance)
~~~

For the same logical period/snapshot:

- Recurring ticks, scheduler retries after network timeouts, or operator re-triggers **must not** mint a fresh identifying timestamp.
- `triggeredBy`/request correlation can be **non-identifying**.
- Snapshots/manifests must be **sealed**—never `LIST` and swap inputs across launches or restarts.
- Once `COMPLETED`, launching with identical identifying parameters is rejected via `JobInstanceAlreadyCompleteException`.
- While running, duplicate launches are rejected via `JobExecutionAlreadyRunningException`.
- A `FAILED`/`STOPPED` instance can restart if policy permits and state is valid.

### Anti-Pattern: Generating a UUID on Every Cron Tick

~~~java
new JobParametersBuilder()
    .addString("businessDate", businessDate, true)
    .addString("runId", UUID.randomUUID().toString(), true)
    .toJobParameters();
~~~

Every new identifying `runId` creates **a distinct `JobInstance`**, even for identical inputs. That works for intentionally independent ad-hoc jobs, but must never be used to **bypass restart states** for a scheduled data period.

## 6. Example: Scheduler Triggering the Manager Once

Spring Batch 5.x / Java 17 example running `@Scheduled` in a **dedicated coordinator service**, never duplicated across all worker pods.

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.JobParametersInvalidException;
import org.springframework.batch.core.repository.JobExecutionAlreadyRunningException;
import org.springframework.batch.core.repository.JobInstanceAlreadyCompleteException;
import org.springframework.batch.core.repository.JobRestartException;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class SettlementCoordinator {

    private static final Logger log =
            LoggerFactory.getLogger(SettlementCoordinator.class);
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    private final JobLauncher launcher;
    private final Job settlementImportJob;
    private final SealedManifestRegistry manifests;
    private final Clock clock;

    public SettlementCoordinator(
            JobLauncher launcher,
            @Qualifier("settlementImportJob") Job settlementImportJob,
            SealedManifestRegistry manifests,
            Clock clock) {
        this.launcher = launcher;
        this.settlementImportJob = settlementImportJob;
        this.manifests = manifests;
        this.clock = clock;
    }

    @Scheduled(cron = "0 0 1 * * *", zone = "Asia/Ho_Chi_Minh")
    public void requestDailyRun() {
        LocalDate day = LocalDate.now(clock.withZone(BUSINESS_ZONE))
                .minusDays(1);

        // Registry must guarantee the same businessDate resolves to the same
        // immutable manifest, or reject unsealed runs.
        String manifestId = manifests.requireSealed(day);

        JobParameters parameters = new JobParametersBuilder()
                .addString("businessDate", day.toString(), true)
                .addString("manifestId", manifestId, true)
                .addString("triggeredBy", "SCHEDULER", false)
                .toJobParameters();

        try {
            JobExecution execution =
                    launcher.run(settlementImportJob, parameters);

            log.info("event=job_launch_accepted "
                    + "jobExecutionId={} status={} businessDate={} "
                    + "manifestId={}",
                    execution.getId(), execution.getStatus(),
                    day, manifestId);
        } catch (JobExecutionAlreadyRunningException ex) {
            log.info("event=duplicate_trigger_active businessDate={}", day);
        } catch (JobInstanceAlreadyCompleteException ex) {
            log.info("event=duplicate_trigger_completed businessDate={}", day);
        } catch (JobRestartException | JobParametersInvalidException ex) {
            log.error("event=job_launch_rejected businessDate={}",
                    day, ex);
            // Route alert/ticket to operators per application policy.
        }
    }
}
~~~

`SealedManifestRegistry` is an application interface to implement, for example:

~~~java
import java.time.LocalDate;

public interface SealedManifestRegistry {
    String requireSealed(LocalDate businessDate);
}
~~~

Public top-level types in these snippets belong in separate Java files. Configure and inject `Clock` as a bean instead of relying on system clocks during tests. Enable the scheduler via `@EnableScheduling` and run it **only in the coordinator deployment** or under deliberate clustered scheduling/leader election.

**Never treat `job_launch_accepted` as `COMPLETED`** when `JobLauncher` is asynchronous. `TaskExecutorJobLauncher` can hand the job to an executor and return while status is `STARTING`/`STARTED`. Use `JobExplorer`, `JobOperator`, or orchestrator monitoring to observe terminal states.

### Synchronous vs. Asynchronous?

| Launcher | When Appropriate | Pitfall to Avoid |
| --- | --- | --- |
| **Synchronous** | Single Batch command/container running and exiting with outcome | Scheduler assuming success without checking status/exit code |
| **Asynchronous** | Web/API/coordinator responding quickly and polling execution | Declaring completion right after `run(...)` |

The `JobLauncher` executor is **not** the worker executor/consumer pool. Raising launcher threads only lets more `JobExecution`s start concurrently; it never speeds up an individual worker.

## 7. Two Scheduler Replicas: Never Use Check-Then-Run as a Distributed Lock

~~~mermaid
sequenceDiagram
    participant A as Scheduler A
    participant B as Scheduler B
    participant R as Shared JobRepository
    A->>R: findRunning... returns empty
    B->>R: findRunning... returns empty
    A->>R: run(job, same identifying params)
    B->>R: run(job, same identifying params)
    R-->>A: Proceeds per repository identity/status
    R-->>B: Already running / completed or matching error
~~~

`JobExplorer.findRunningJobExecutions(...)` only reads point-in-time data. Two replicas can both read "none running" and both launch. This is a **time-of-check-to-time-of-use (TOCTOU)** race.

### Guardrails to Combine

1. **Scheduler leader/cluster lock:** minimizes multiple coordinators firing the same trigger.
2. **Shared `JobRepository`:** protects `JobInstance` identity and execution lifecycles via framework transactions/schema.
3. **Stable identifying `JobParameters`:** ensures the same period/snapshot maps to one logical job instance.
4. **Business operation idempotency:** stops double effects when worker requests replay or executions fail.
5. **Run registry and policy:** governs backfills, multi-snapshot periods, approvals, and publication.

An expired lock TTL **does not prove** the prior manager or workers stopped. If a lease transfers to a new coordinator, separate **scheduling authority** from **business commit authority**; fencing and idempotency may still be needed at the destination.

## 8. Work Dispatch Schedules Should Not Rely Solely on Cron

Suppose the system lets batch workloads use up to 8 DB connections from 08:00 to 22:00, and 24 outside business hours. If the manager launches at 01:00 and is still running at 08:00, tomorrow's cron **does not control** whether new partitions should keep dispatching at 08:00.

### Admission Control

~~~text
schedule_allowed = inside work-intake window
resource_allowed = DB/API/broker capacity available
job_allowed      = JobInstance/snapshot valid, not stopped

dispatch_allowed = schedule_allowed AND
                   resource_allowed AND
                   job_allowed
~~~

This is an **application policy**, not a `StepBuilder.dispatchAllowed()` method. When any condition turns false:

- **Stop dispatching new work units** via hold/backpressure controls supported by your architecture.
- Keep work in **durable pending state** so nothing vanishes across process restarts.
- Allow in-flight work to commit or roll back at safe boundaries per policy.
- Never silently skip items just because "time ran out".

### Stopping New Intake vs. Stopping the Whole Job

| Action | Effect | Risk |
| --- | --- | --- |
| Lower consumer concurrency | Reduces newly processed requests/chunks | In-flight work still needs to finish |
| Pause dispatcher/queue claims | Preserves pending work durably | Manager may still await replies |
| `JobOperator.stop(executionId)` | Requests stop along Batch lifecycle | Cooperative; I/O-blocked workers may lag |
| Kill manager pod | Terminates manager process | Remote workers may keep running; status unclear |
| Scale worker replicas to 0 | Halts consumption capacity | Can strand outstanding replies; risks losing local-disk state |
| Set huge `skipLimit` | Not an orchestration strategy | Silently drops valid business data |

Never treat `JobOperator.stop` as a universal **non-destructive pause/resume API**: stop is a controlled termination request; resuming normally requires proper restart handling and satisfying restart constraints.

## 9. Designing Time Windows and SLAs in the Business Timezone

For overnight workloads, specify explicitly:

~~~text
businessTimezone = Asia/Ho_Chi_Minh
launchAt          = 01:00
admissionWindow   = 01:00 - 06:00
processingDeadline= 06:30
publishDeadline   = 07:00
maxActiveWorkers  = 24
~~~

**Four distinct milestones:**

- `launchAt`: when the job launch is requested.
- `admissionWindow`: interval allowing **new work** intake.
- `processingDeadline`: if pending/in-flight work remains, alert or enforce stop policies.
- `publishDeadline`: business deadline; **never** publish unreconciled data.

### `LocalDate` at Pod Runtime Can Be Wrong After Missed Schedules

A pod spun up for catch-up at 10:00 on the 27th may still need to process **`businessDate` 25**, not "yesterday relative to when the pod finally ran".

For backfills and misfires, schedule events should carry:

~~~text
scheduledBusinessDate
scheduledFireTime
triggerRequestId
sealedManifestId
~~~

These fields separate **the intended data period** from **the wall-clock time** the trigger arrived. `LocalDate.now()` only fits when `businessDate` strictly means "yesterday relative to launch time"—never for general backfills.

### DST

Timezones outside Vietnam can have missing or repeated `02:00` hours on DST transitions. Schedulers (Quartz, Kubernetes CronJob, Spring `@Scheduled`, external orchestrators) apply differing rules. Test schedules in the real business timezone rather than assuming local cron always fires once daily.

## 10. Partition Plans Stay Immutable While Capacity Scales

A frequent question: **does scaling workers from 24 down to 8 alter `gridSize` and partitions?**

Do not equate these concepts:

| Concept | Meaning |
| --- | --- |
| `gridSize` | Partition-step split/dispatch hint passed to handler/`Partitioner` |
| **Logical partition count** | Work units actually produced by `Partitioner` per implementation |
| **Worker concurrency** | Active worker `StepExecution`s / consumer tasks executing together |
| **Chunk size** | Items per worker chunk transaction |
| **`JobLauncher` pool** | Jobs able to launch/run concurrently on the launcher executor |
| **DB pool** | Connections available concurrently for SQL |

When restarting a `JobInstance`, **the `partitionName → source range/file/snapshot` mapping must stay identical**. You can adjust consumer counts/capacity per architecture and tested restartability, yet **never** remap `partition-0007` from file A to file B simply because fewer pods ran the next night.

### Local Partition Manager Example

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
Step settlementManagerStep(
        JobRepository jobRepository,
        Partitioner manifestPartitioner,
        Step settlementWorkerStep,
        TaskExecutor partitionTaskExecutor) {

    return new StepBuilder("settlementManagerStep", jobRepository)
            .partitioner(
                    settlementWorkerStep.getName(),
                    manifestPartitioner)
            .step(settlementWorkerStep)
            .gridSize(12)
            .taskExecutor(partitionTaskExecutor)
            .build();
}
~~~

This is a **local partitioning example** for Spring Batch 5.x, not remote messaging configuration. `manifestPartitioner` must build partitions from an immutable manifest, never a mutable directory listing across restarts. `partitionTaskExecutor` executes worker steps—it is **not** the launcher executor. A full application still needs the `Job`, worker step, beans, and transaction managers.

## 11. Capacity-Based Scheduling: Rate Limits and Backpressure

### Capacity Budget Example

Suppose the downstream API allows 300 requests/s and the DB tolerates ~12 concurrent batch transactions before lock waits spike:

~~~text
Worker pool max = 12 (initial benchmark target)
API rate limit  = 300 requests/s cluster-wide
DB pool budget  = empirically sized, preserving OLTP headroom
Chunk size      = 100 records, workload-dependent
~~~

You cannot multiply `12 workers × 100 items` and conclude you need 1,200 DB connections. Workers hold connections for varying intervals, external services have separate pools, and one worker may make multiple HTTP calls per item.

### Applying Backpressure in the Right Place

| Bottleneck | Signal | First Adjustment |
| --- | --- | --- |
| DB pool exhausted | Connection waits/timeouts | Reduce worker/chunk concurrency; shorten long transactions |
| DB lock contention | Lock waits, deadlocks, rollbacks | Partition by hot keys; lower concurrent writes |
| API returning 429 | Rising retries/latency | Cluster-wide token bucket/rate limit; bounded backoff |
| Large broker backlog | Queue depth/consumer lag | Check worker capacity, network, message size |
| Slow `JobRepository` | Prolonged step metadata updates | Avoid excessive tiny partitions; optimize metadata I/O |
| Object storage 503 | Request retries/latency | Cap parallel GET/PUT calls and back off |
| Worker CPU 100% | Processing latency | Scale CPU or add workers if downstream has headroom |

**Never add workers solely because queue depth is high** when the DB, API, or repository is already saturated. Adding concurrency during outages amplifies retry storms.

### Nested Retries

~~~text
Spring Batch item/chunk retry
    × HTTP SDK retry
    × broker redelivery
    × JobExecution restart

Real total attempts can far exceed
any single retryLimit setting in config.
~~~

Scheduled orchestration needs cross-layer **retry budgets**, timeouts, exponential backoff, and jitter—avoiding synchronized wakeups hammering downstream together.

## 12. Windowed Workers: When to Keep Running vs. When to Stop

At least two architectural patterns fit well:

### Architecture A: One `JobExecution` Finishes Inside One Window

~~~text
01:00 launch job
01:00..05:30 process all partitions
05:30 reconcile
06:00 publish
~~~

If past deadline, alert and execute a controlled stop/restart. Simple when most runs finish inside the window and do not pause across days.

### Architecture B: Durable Work Spanning Multiple Windows

~~~text
Day 1: claim/process part of the work queue
22:00: stop claiming new work; pending items remain persisted
Day 2: resume claiming eligible work
Once finished: reconcile and publish
~~~

Fits long backlogs with sealed inputs and a **durable work queue** using owners/leases. Decide explicitly between **one long `JobInstance`**, **multiple `JobInstance`s per batch slice**, or an **orchestrated workflow** spanning instances—never treat a `STOPPED` `StepExecution` as resuming transparently across days without proper restart mechanisms.

### What Belongs Outside Chunks?

Operating hours, tenant priorities, quotas, and autoscaling belong in **the coordinator, worker pool, or queue**—not inside `ItemProcessor` throwing "off-hours" exceptions per item to trigger skips/retries. "Outside time window" is not a per-record data error.

## 13. Durable Work Queue: An Option for Time-Based Orchestration

This section describes **a self-managed work-unit model** for dynamic task claiming—not a schema automatically created by Spring Batch.

### 13.1. Queue States

~~~text
PENDING -> CLAIMED -> DONE
             |
             +--> RETRYABLE -> PENDING
             +--> QUARANTINED (confirmed item error)
             +--> UNKNOWN (external effect needs reconciliation)
~~~

Minimum fields:

- `work_id`: unique logical work unit ID, unchanged across retries.
- `manifest_id`: source snapshot.
- `state`: processing state.
- `available_at`: earliest eligible claim time (retry delay/schedule).
- `lease_until`, `worker_id`: temporary ownership expiry.
- `claim_generation`: fencing token incremented on owner change.
- `attempt_count`: durably tracked attempts.
- `priority` and `tenant_id` for fairness.
- `updated_at`, `last_error_code` for operations.

### 13.2. Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE batch_work_queue (
    work_id            VARCHAR(160) PRIMARY KEY,
    manifest_id        VARCHAR(160) NOT NULL,
    tenant_id          VARCHAR(80) NOT NULL,
    partition_key      VARCHAR(160) NOT NULL,
    state              VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    priority           INTEGER NOT NULL DEFAULT 0,
    available_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    worker_id          VARCHAR(160),
    lease_until        TIMESTAMPTZ,
    claim_generation   BIGINT NOT NULL DEFAULT 0,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    last_error_code    VARCHAR(100),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_work_state CHECK (state IN (
        'PENDING', 'CLAIMED', 'RETRYABLE',
        'DONE', 'QUARANTINED', 'UNKNOWN'
    ))
);

CREATE INDEX idx_batch_queue_ready
    ON batch_work_queue
       (state, available_at, priority DESC, work_id);
~~~

**Never use `JobExecutionId` or `StepExecutionId` as `work_id`** if logical work units must survive restarts. Execution IDs change across restarts; business work IDs must remain stable and tied to the manifest.

### When Should You Not Build a Separate Queue?

If you already use **standard Spring Batch remote partitioning**, `JobRepository` manages worker `StepExecution`s and checkpoints. Add a separate `batch_work_queue` table only with **explicit ownership separation**: who creates work units, who marks `DONE`, and how it reconciles with `StepExecution`. Otherwise you end up with two conflicting definitions of "done" that break restarts.

## 14. Atomic Claims via `FOR UPDATE SKIP LOCKED`

PostgreSQL supports `FOR UPDATE SKIP LOCKED` so multiple consumers claim distinct rows from the same queue table. Example claiming up to `:batchSize` due work units:

~~~sql
-- PostgreSQL, executed inside a short claim transaction.
WITH picked AS (
    SELECT work_id
    FROM batch_work_queue
    WHERE state IN ('PENDING', 'RETRYABLE')
      AND available_at <= NOW()
    ORDER BY priority DESC, available_at, work_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batchSize
)
UPDATE batch_work_queue AS q
SET state = 'CLAIMED',
    worker_id = :workerId,
    lease_until = NOW() + INTERVAL '5 minutes',
    claim_generation = q.claim_generation + 1,
    attempt_count = q.attempt_count + 1,
    updated_at = NOW()
FROM picked
WHERE q.work_id = picked.work_id
RETURNING
    q.work_id, q.manifest_id, q.partition_key,
    q.claim_generation, q.lease_until;
~~~

This is **PostgreSQL-specific SQL**; `:batchSize`/`:workerId` are application-layer bind placeholders, not standalone SQL literals. A claim transaction should **commit quickly**, with the worker processing in subsequent appropriate transactions.

### Three Crucial Caveats

1. `SKIP LOCKED` lowers contention during **claim**, does not guarantee strict FIFO, and can skip a row repeatedly while locked.
2. Once the claim transaction commits, the row is `CLAIMED`; a subsequent worker crash **strands** work unless lease recovery exists.
3. `claim_generation` prevents stale owners only if **every critical commit** or completion checks the fencing token; recording a token that writers ignore provides zero safety.

### Completing with Owner Generation Checks

~~~sql
UPDATE batch_work_queue
SET state = 'DONE',
    worker_id = NULL,
    lease_until = NULL,
    updated_at = NOW()
WHERE work_id = :workId
  AND state = 'CLAIMED'
  AND worker_id = :workerId
  AND claim_generation = :claimGeneration
  AND lease_until > NOW();
~~~

The application must verify **update count**:

- `1`: worker still held ownership at update time.
- `0`: lease expired, token/owner mismatched, or work already transitioned. **Never** overwrite to `DONE` blindly.

If business outputs and the queue live in the same database, update the business rows + `DONE` **in one appropriate transaction**, checking owner/fencing **before causing effects**. For external HTTP/API effects outside the DB, this `UPDATE` **cannot revoke** requests an old worker already sent. Use provider-side idempotency keys, durable intents/outboxes, and reconciliation.

### Lease Expiry Does Not Prove a Worker Died

Worker A holds a lease until 02:10 and pauses for GC until 02:12. Worker B reclaims the work, then A wakes up:

~~~text
02:09 Worker A: claim_generation = 7
02:10 A's lease expires
02:11 Worker B: claim_generation = 8
02:12 Worker A: resumes old work
~~~

If A does not check generation at the write boundary, both A and B emit side effects. **Stale owners** are an independent hazard from scheduler time windows.

## 15. Lease Renewal, Reclaim, and Uncertain Work Outcomes

### Heartbeat

Healthy workers renew leases while processing:

~~~sql
UPDATE batch_work_queue
SET lease_until = NOW() + INTERVAL '5 minutes',
    updated_at = NOW()
WHERE work_id = :workId
  AND state = 'CLAIMED'
  AND worker_id = :workerId
  AND claim_generation = :claimGeneration
  AND lease_until > NOW();
~~~

A heartbeat signals **active ownership**, not that all business rows committed. If update count is 0, the worker lost ownership and must halt new side effects per policy.

### Controlled Reclaim

A separate reaper/dispatcher can scan expired `CLAIMED` rows:

~~~sql
SELECT work_id, manifest_id, claim_generation
FROM batch_work_queue
WHERE state = 'CLAIMED'
  AND lease_until < NOW()
ORDER BY lease_until;
~~~

**Do not immediately reset every expired row to `PENDING`**:

- The work unit may have committed business output while the status reply dropped.
- The old worker may still be processing.
- A remote API may have executed while the client timed out.
- A `STOPPING` job may need draining instead of requeueing.

When outcomes are ambiguous, transition to **`UNKNOWN`** or a reconciliation workflow, querying by stable business operation ID before retrying. Purely idempotent work within the same DB transaction can be conditionally reclaimed, still bounded by attempt limits and backoff.

### Never Set Leases Too Short

If normal chunks take 3 minutes, a 30-second lease without proper heartbeats triggers false reclaims. Measure p95/p99 task durations, GC pauses, API latency, and network jitter; align lease windows, heartbeat intervals, timeouts, and recovery SLAs.

## 16. Orchestrating via Time-Based and Backlog-Based Worker Autoscaling

In Kubernetes, you can scale replicas of a **remote worker Deployment** by:

- Time of day (night vs. day);
- Broker queue depth or consumer lag;
- CPU/memory usage;
- API/backend capacity;
- Pending work and deadlines.

Example strategy:

~~~text
01:00-06:00:
  max worker replicas = 24
  scale by queue lag and DB health

06:00-08:00:
  stop dispatching non-urgent new tasks
  keep enough workers to drain in-flight requests

08:00-22:00:
  min workers = 2 (or 0 if architecture safely supports it)
  serve prioritized workloads only
~~~

Values are **policy examples**, not universal cluster sizes.

### Autoscaling Does Not Guarantee Correctness

| Capacity Transition | Risk | Safety Requirement |
| --- | --- | --- |
| 24 → 4 workers | 20 in-flight requests active | Graceful drain/ACK and termination grace period |
| 4 → 24 workers | DB/API lacks headroom | Rate limiters, connection pools, admission controls |
| Scale to zero | Manager still awaits chunk replies | Durable messaging, timeouts, and resume/monitoring |
| Pod restart | Local staging/cache lost | Immutable inputs and durable checkpoints |
| New worker picks up old worker's task | Duplicate execution | Claims/fencing and idempotent writers |
| Scaling up on high queue depth | Sequencer/DB may be the bottleneck | Scale the bottleneck, not blindly the backlog |

Never equate HPA/KEDA worker replica counts with `JobInstance`s or partition identities. Worker instances are **mutable execution capacity**; logical work stays fixed.

### About KEDA / Cron Scalers

KEDA integrates with metrics/queues or time-based cron scalers depending on scaler type and version. When using time-based scaling:

1. Verify timezone and controller version.
2. Ensure off-hours capacity can still drain in-flight work.
3. Define priority/urgent work rules if tasks cannot wait until the next shift.
4. Never rely on a cron scaler alone to prove capacity; watch backlog, latency, and DB health.
5. Test scale-down, pod termination, broker reconnects, and recovery in staging.

## 17. Kubernetes CronJob Should Only Launch the Right Manager

When using a short-lived manager container per period, a Kubernetes CronJob can fit:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: settlement-manager
spec:
  schedule: "0 1 * * *"
  timeZone: "Asia/Ho_Chi_Minh"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 1800
  jobTemplate:
    spec:
      backoffLimit: 1
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: manager
              image: example.registry/settlement-manager:1.0.0
              args:
                - "--app.batch.run-once=true"
                - "--spring.batch.job.enabled=false"
~~~

This is an **illustrative manifest**:

- `app.batch.run-once` is an **application-defined flag**; you need an `ApplicationRunner`/command runner that calls the launcher and checks terminal status.
- `spring.batch.job.enabled=false` disables Spring Boot's startup auto-launch where applicable; it does not run the job by itself.
- With an async launcher, the process **must not exit 0 right after submitting** if Kubernetes Job status must reflect actual Batch execution.
- `spec.timeZone` requires compatible Kubernetes/controller support.
- `concurrencyPolicy: Forbid` applies only to Jobs of **this single CronJob resource**, not manual triggers, other replicas, or remote workers.
- If a prior job runs long, `Forbid` can skip/miss the next schedule; maintain a backfill policy.

**Never create 24 separate CronJobs**, each launching the same manager job, just to get 24 workers. Use a remote worker Deployment/consumer pool coordinated by one manager.

## 18. Graceful Shutdown and Stopping Before Peak Hours

A blunt rule like "halt all workers at 06:00 immediately" risks lost replies or ambiguous commits.

### Safe Sequence

~~~mermaid
flowchart TD
    T["Admission window closes"] --> A["Stop accepting new work"]
    A --> D["Drain in-flight chunks/partitions"]
    D --> C{"Finished within grace period?"}
    C -- "Yes" --> S["Record status/ACK/checkpoint per contract"]
    C -- "No" --> U["Classify UNKNOWN/STOPPING<br/>verify worker/broker/business output"]
    S --> W["Scale down worker capacity"]
    U --> R["Reconcile + controlled stop/restart"]
    W --> M["Monitor pending work for next shift"]
~~~

### Worker Mid-Transaction

If a worker finishes a chunk before stopping, checkpoints and outputs stay consistent. If killed mid-chunk, uncommitted DB transactions roll back, yet **external HTTP/Kafka side effects that already fired** do not roll back with the DB.

Therefore:

- Size deadlines/wait windows larger than a reasonable single work-unit duration.
- Configure HTTP/DB/network timeouts to avoid hung threads.
- Stop dispatching new requests at broker/coordinator layers before scaling down.
- Let workers finish and ACK safely; if forced to stop, follow a recovery path.
- Never equate pod `Terminated` with `StepExecution.STOPPED`.

### `JobOperator.stop`

`JobOperator.stop(executionId)` issues a Spring Batch stop request; it is typically **cooperative** and does not guarantee instant interruption of all remote processes. With remote partitioning, verify actual adapter/transport stop propagation—workers can keep running even after losing manager contact.

## 19. Missed Schedules, Backfills, and Period Ordering

Suppose the coordinator is down for two days:

~~~text
Should have run:
  2026-11-24
  2026-11-25

On 2026-11-26 the coordinator recovers.
~~~

Do not just run `businessDate = yesterday` and abandon the 24th. Maintain a **durable run registry**:

| Business Date | Manifest | Run State | Action |
| --- | --- | --- | --- |
| 2026-11-24 | `m-24-v1` | `PENDING` | Backfill when capacity permits |
| 2026-11-25 | `m-25-v1` | `FAILED` | Evaluate restarting the right `JobInstance` |
| 2026-11-26 | Unsealed | `WAITING_INPUT` | Wait for finalized snapshot |

### Coalesce or Run Each Period?

- If each day produces **independent reports**, backfill periods sequentially or concurrently without conflicts.
- If a later period **depends on the prior period's output**, enforce a dependency gate—never publish the 25th before the 24th is verified.
- If the workload allows recomputing from a fresh snapshot, you may coalesce under an explicit policy, clearly documenting **which periods were superseded**.

A basic scheduler misfire policy **knows nothing about business dependencies**. The workflow/run registry layer must enforce them.

### One Logical Input Must Not Mutate During Backfill

When backfilling a `businessDate`, use its period-sealed `manifestId` rather than `LIST`ing "prefix day 24" after upstream added or edited files. To process an updated snapshot, issue a new version under explicit policy and reconcile prior results.

## 20. Stop, Restart, and Ambiguous Failures Across Multiple Workers

### `JobExecution`-Level State Machine

~~~text
Launch request
   -> STARTING / STARTED
   -> COMPLETED
   -> FAILED / STOPPED
   -> (if restartable) new execution on same JobInstance
~~~

Exact statuses and transitions depend on Spring Batch lifecycles and real faults; `UNKNOWN` here is **an application-level operational state** used when external outcomes remain unverified—not `BatchStatus.UNKNOWN` treated automatically as a retry queue. Never mutate `JobRepository` metadata to turn a stuck execution into completed.

### A Worker Timeout Does Not Prove the Worker Failed to Commit

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    M->>B: Dispatch partition P-7
    B->>W: Deliver P-7
    W->>D: Write output, COMMIT
    W--xM: Reply lost / slow worker network
    M->>M: Timeout/uncertain
    Note over M: Do not assume P-7 is failed/dirty yet
    M->>D: Reconcile business operation keys
    M->>M: Decide restart/resume from evidence
~~~

Brokers differ in ACK/redelivery behavior. Some redeliver automatically, while others require operator retries; never assume an adapter automatically heals every timeout.

### Proper Restart

1. Verify `JobInstance` + identifying parameters match the exact snapshot.
2. Check which `StepExecution`s are `COMPLETED`, `FAILED`, `STOPPED`, or ambiguous.
3. Check old worker processes/leases/claims and resolve stale owners.
4. Reconcile committed business effects and message/HTTP outcomes.
5. Restart the same `JobInstance` when valid, preserving partition mappings and checkpoints.
6. Ensure writers are idempotent in case partial work replays.
7. Never mint a new identifying `run.id` to "dodge" an active worker.

## 21. Protecting Business Side Effects from Schedule/Retry Duplicates

**Preventing duplicate launches does not automatically prevent duplicate business effects.** Even with one valid `JobInstance`, crashes, restarts, or broker redeliveries can send the same item to a writer multiple times.

### Four Identity Layers

~~~text
Logical job:
  (jobName, businessDate, manifestId)

Logical partition:
  (JobInstance identity, managerStep, partitionName)

Transport request:
  (chunk/partition correlationId, delivery/attemptId)

Business operation:
  (tenantId, operationId)
~~~

Each layer serves a distinct purpose; `StepExecutionId` and `deliveryId` change across attempts and **must not be used** as the business operation ID.

### Example Unique Operation Ledger

~~~sql
CREATE TABLE settlement_operation (
    tenant_id      VARCHAR(80) NOT NULL,
    operation_id   VARCHAR(160) NOT NULL,
    payload_hash   VARCHAR(128) NOT NULL,
    status         VARCHAR(30) NOT NULL,
    result_ref     VARCHAR(160),
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

On replay, the writer:

- Sees existing key + matching payload → no-op / read confirmed result.
- Sees existing key + different payload → **conflict** requiring investigation.
- Sees incomplete operation → retry per state machine/transaction.
- Sees external provider timeout → keep `UNKNOWN` until provider confirms.

Across DB transactions and event publishing, consider a **transactional outbox**. An outbox makes publishing durable yet still at-least-once, so consumers still require deduplication/idempotency.

## 22. Fairness: Workers Should Not Starve Other Tenants

If one tenant submits 10 million high-priority work units, a queue using only `ORDER BY priority DESC` can **starve** all other tenants indefinitely.

### Policies to Consider

- **Per-tenant quotas:** cap active tasks/requests per tenant.
- **Weighted fair scheduling:** allocate capacity by weight with a minimum share for smaller tenants.
- **Aging priority:** boost priority of long-waiting work per policy.
- **Deadline-aware:** prioritize work near SLA while respecting dependencies.
- **Resource classes:** separate pools for I/O-heavy vs. CPU-heavy tasks.
- **Hot-key routing:** serialize operations targeting the same aggregate onto a single lane.

These policies live in **custom orchestration/queue layers**, not in `gridSize`. With static range/file partitioning, fairness comes from **partition sizing and worker placement** rather than dynamic claim queues.

### When Is Work Stealing Appropriate?

Work stealing reduces stragglers when independent tasks can safely change owners. Never "steal" work from a worker still committing:

- Claims require leases/fencing or single-valid-owner guarantees.
- Side effects require business idempotency.
- Input/operation identities must stay stable.
- Long transactions or complex stateful reader checkpoints are typically **unsuitable** for arbitrary task stealing.

## 23. Observability: Tracking Both Schedules and Workers

### Structured Event Names

~~~text
schedule_trigger_received
job_launch_accepted
job_launch_duplicate
partition_dispatched
worker_claimed
worker_heartbeat
worker_lease_expired
worker_completed
job_stop_requested
job_restarted
schedule_missed
backfill_enqueued
publish_blocked
~~~

Example event:

~~~json
{
  "event": "worker_lease_expired",
  "jobName": "settlementImport",
  "jobInstanceId": 100,
  "jobExecutionId": 502,
  "businessDate": "2026-11-25",
  "manifestId": "settlement-2026-11-25-v1",
  "partitionName": "file-0007",
  "workerId": "worker-pod-04",
  "claimGeneration": 7,
  "errorCode": "LEASE_TIMEOUT"
}
~~~

This is an **application log schema**, not native Spring Batch output. Propagate `partitionName`, `manifestId`, and worker/correlation IDs through `ExecutionContext` or message headers and bind them to worker MDC/structured loggers.

### Metrics and Alerts

| Metric | Meaning |
| --- | --- |
| `scheduled_runs_expected_total` | Expected data periods due for processing |
| `scheduled_runs_missed_total` | Missed schedules lacking a valid run |
| `job_launch_duplicate_total` | Duplicate triggers (not necessarily an incident) |
| `active_job_executions` | Active running job executions |
| `active_worker_executions` | Workers actively processing |
| `pending_work_units` | Unclaimed/undispatched work backlog |
| `oldest_pending_age_seconds` | Backlog SLA age |
| `worker_lease_expired_total` | Workers losing ownership via lease expiry |
| `worker_retry_exhausted_total` | Attempts exceeding retry budget |
| `step_rollback_total` | Indicator of DB/transaction issues |
| `broker_queue_depth` / `reply_latency` | Remote transport bottlenecks |
| `db_connection_pool_wait_seconds` | DB capacity constraints |
| `business_output_mismatch_total` | Missing/duplicate records vs. manifest |
| `publish_gate_blocked_total` | Publication blocked due to failing data checks |

**Never use individual `workId`, `StepExecutionId`, or source record IDs as metric labels** when cardinality is high. Put granular details in logs/audits and keep metrics aggregated.

### Questions an Operations Dashboard Should Answer

1. How many business periods are due today, how many triggered, and how many did not?
2. Which jobs are running, failed, or stuck in non-terminal states?
3. For each job, how many partitions are expected, running, completed, or failed?
4. What is current worker capacity, and are we inside or outside the admission window?
5. Is the bottleneck in the DB, broker, API, CPU, or worker count?
6. Are there expired leases, exhausted retries, or duplicate claims/outputs?
7. Which periods risk missing deadlines or failed the publish gate?

## 24. Testing Concurrency and Time-Based Faults

Unit testing that a scheduler ticks on time is insufficient. Test against real repositories, DBs, brokers, and worker processes when distributed.

### 24.1. Testing `JobParameters` and Period Identity

For the same `businessDate` and `manifestId`:

- Two scheduled triggers emit identical **identifying** `JobParameters`.
- `triggeredBy=SCHEDULER`/`OPERATOR` stays non-identifying for metadata.
- Retriggering the same snapshot never mints an identifying `run.id`.
- A `businessDate` lacking a sealed manifest fails to launch.
- When backfilling missed schedules, `businessDate` reflects **the requested period**, not blindly the pod's yesterday.

### 24.2. Testing Two Coordinators Launching the Same Job

1. Use a production-like database `JobRepository`.
2. Have two threads/processes call `JobLauncher.run(job, sameParams)` concurrently.
3. Hold the first `JobExecution` open with a latch.
4. Assert **never two active valid executions for the same `JobInstance`** per framework configuration.
5. Assert the second request gets a duplicate/restart-related rejection instead of creating a new `JobInstance`.
6. Release and verify zero duplicate business side effects.

A single-JVM `synchronized` singleton test **does not prove** safety across two scheduler pods.

### 24.3. Testing Time Windows and Deadlines with `Clock`

~~~java
import java.time.Clock;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class AdmissionWindow {

    private final Clock clock;
    private final ZoneId zone;
    private final LocalTime from;
    private final LocalTime until;

    public AdmissionWindow(
            Clock clock, ZoneId zone,
            LocalTime from, LocalTime until) {
        this.clock = clock;
        this.zone = zone;
        this.from = from;
        this.until = until;
    }

    // Simple example assuming a window within a single calendar day.
    public boolean allowNewWork() {
        LocalTime now = ZonedDateTime.now(clock.withZone(zone))
                .toLocalTime();
        return !now.isBefore(from) && now.isBefore(until);
    }
}
~~~

This **illustrative pure logic** is ideal for testing with `Clock.fixed(...)` across boundaries 00:59/01:00/05:59/06:00. For **overnight windows** (such as 22:00–06:00), this predicate **does not apply**—implement and test wrap-around logic. Also test timezones/DST in multi-region setups.

**Never call `allowNewWork()` inside `ItemProcessor` to throw and skip off-hours items.** Place it in the admission/dispatcher layer or proper work-intake boundary.

### 24.4. Testing Atomic Claims and Fencing

Two worker connections claiming from the work queue concurrently:

- A `work_id` has **at most one valid owner/generation** upon claim.
- Worker A loses its lease and Worker B reclaims a newer generation; A cannot complete with its stale token.
- Heartbeats from the old owner after generation changes return update count = 0.
- Worker crash immediately after claim commit follows lease recovery policy.
- If business output committed before ACK/queue update, replay produces zero duplicate effects.
- Claim transaction rollback leaves the row cleanly `PENDING`.

Run tests on a real DBMS under real concurrency; in-memory mocks do not prove `SKIP LOCKED` or lock semantics.

### 24.5. Testing Worker Autoscaling and Draining

~~~text
Given: 12 workers, 50 pending partitions, 8 in-flight.
When : policy scales capacity down to 3.
Then :
  - zero pending partitions lost;
  - in-flight units commit or roll back within timeout/grace period;
  - zero duplicate business effects after redelivery;
  - manager never marks unconfirmed requests COMPLETED;
  - after scaling back up, new workers resume from durable state.
~~~

Test killing/pausing workers, broker disconnects, DB outages, and scaling mid-commit to exercise crash windows.

### 24.6. Fault-Injection Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Two cron triggers for same period | Same `JobInstance` identity; business work runs once |
| Async launcher returns early | Coordinator never logs `COMPLETED` before terminal status |
| `JobRepository` outage | Launch fails/alerts; never mints a different run ID to bypass |
| Cron misses one day | Run registry detects gap and backfills |
| DST clock shift day | Never skips or duplicates periods outside policy |
| Job outlasts admission window | New work paused; in-flight work managed safely |
| Scale workers 20 → 4 | Zero lost outstanding requests |
| Worker crashes after claim | Lease recovery and idempotency hold |
| Stale worker runs past lease expiry | Fencing token blocks invalid `DONE`; external effects idempotent |
| Manager loses reply after worker commits | Reconciles before redelivery/restart |
| Worker rolls back a chunk | Never reports business output as committed |
| Source manifest mutates on restart | Conflict detected; never silently swaps inputs |
| Repeatedly requeued work unit | Durable retry budget and `available_at` backoff |
| Broker 429 / rising backlog | Backpressure and lag tracking, not blindly adding workers |
| Downstream API rate limit | Cluster-wide rate cap and bounded retries |
| Heavy partition skew | Stragglers monitored; partition map unchanged on restart |
| Publish deadline arrives with work pending | Blocks publish; alerts missing data |
| Multi-tenant job | Fairness/quotas prevent small-tenant starvation |

### 24.7. Verifying Business Outcomes

After any fault injection, assert more than `BatchStatus`:

- Set of source business keys in the sealed manifest.
- Set of **unique** confirmed outputs/operations.
- Set of filtered, quarantined, pending, or unknown items per contract.
- Zero missing mandatory source keys and zero duplicate external operations.
- `StepExecution` statuses and checkpoints match committed outputs.
- Snapshots failing the quality gate are never published.

## 25. Runbook When Schedules and Workers Drift Out of Sync

An operator receives an alert: "Job started at 01:00; at 07:00, 200 partitions remain and some pods scaled to 0."

1. **Pin down identity:** job name, identifying `JobParameters`, `businessDate`, sealed `manifestId`.
2. **Check scheduler:** any missed/duplicate triggers, leader failovers, or CronJob overlaps?
3. **Query `JobRepository`:** which `JobInstance`/`JobExecution` actually ran; which `StepExecution`s are `COMPLETED`/`FAILED`/`STARTED`/`STOPPED`?
4. **Measure backlog:** expected partitions/chunks, pending, in-flight, retrying, unknown.
5. **Inspect admission:** are we outside the window or gated due to degraded DB/API?
6. **Inspect worker capacity:** real replica counts, readiness, broker connectivity, executor queues, scale-down events.
7. **Verify old workers:** did recently terminated pods finish business commits? Did leases/fencing transfer ownership?
8. **Isolate bottlenecks:** DB pool, lock waits, broker lag, object storage, API 429s, CPU, or file skew.
9. **Avoid bad fixes:** never raise `skipLimit` to discard backlog; never spawn a new `JobInstance` via a different run ID.
10. **Restore dependencies/capacity:** reopen work admission gradually, tuning rate limits and pools to headroom.
11. **Proper stop/restart:** when needed, use supported lifecycle APIs and verify old workers, metadata, and checkpoints.
12. **Reconcile:** unique business operations, output/checksums, quarantine, pending/unknown items, and retry side effects.
13. **Decide publication:** publish only once quality gates and deadline policies are evaluated; report real lateness if delayed.
14. **Postmortem:** add regression tests for cron misses, concurrency, scale-down, lease expiry, and lost replies.

### Anti-Patterns to Avoid

- Enabling `@Scheduled` on every remote worker calling `JobLauncher.run(...)` with distinct timestamps.
- Altering partition-key → input-range mappings across restarts to match new pod counts.
- Treating `gridSize=24` as a guarantee of 24 active workers.
- Treating an empty broker queue as confirmation of all external side effects.
- Terminating worker pods at cutoff without draining outstanding work.
- Treating lease expiry as proof the old worker stopped running.
- Using `JobExplorer.findRunning...` alone as a distributed mutex.
- Editing statuses directly in `BATCH_*` tables to unblock launchers.
- Re-submitting payments under a new operation ID after a lost reply.
- Publishing files/reports before reconciling incomplete partitions.

## 26. Case Study Exercise

A platform processes **18 million transactions** nightly. The Spring Batch manager uses remote partitioning with 40 partitions and up to 20 worker pods, triggered at 00:30. From 06:00 to 22:00 batch load must throttle down, and each tenant has its own quota.

The initial design has these flaws:

- All 3 manager replicas enable `@Scheduled` and add identifying `run.id=System.currentTimeMillis()`.
- The system sets `gridSize=40` expecting 40 concurrent workers despite a 20-pod cluster cap.
- KEDA scales workers to 0 at 06:00 sharp while some partitions still have unreturned replies.
- A reaper sees expired leases and immediately assigns partitions to new workers while old workers are still executing.
- Writers update balances in the DB and call a payment API using a newly generated idempotency key on every retry.
- One period was missed due to scheduler downtime, and the operator simply ran `businessDate=yesterday`.
- Reports are published whenever the manager reports `COMPLETED`, even if provider operations remain `UNKNOWN`.

**Questions:**

1. Why can three `JobInstance`s be created for the exact same `businessDate`?
2. Distinguish `gridSize`, partition count, and worker concurrency in this scenario.
3. At 06:00, in what order should you close admission, drain, and stop/restart?
4. Does an expired lease prove the old worker stopped? What tokens/guards are needed?
5. How do you prevent double payments across timeouts and replays?
6. Which `businessDate`/manifest must be used to backfill the missed schedule?
7. How do you stop large tenants' queues from starving small tenants?
8. Which sources prove a worker committed: broker reply, `StepExecution`, or business ledger?
9. When is report publication allowed?
10. Which concurrency/fault-injection tests and metrics would you add before production?

**Answer guidance:** Leader election or clustered orchestration cuts duplicate triggers; identifying parameters use stable `businessDate` and sealed manifests so `JobRepository` recognizes one `JobInstance`. The manager splits 40 logical partitions, dispatching within the 20-worker capacity and admission window. When closing the window, halt new intake and drain active work; check ownership/leases before retrying, using fencing + stable business operation IDs and provider idempotency. Never mint new payment keys after timeouts; keep `UNKNOWN` until reconciled. A run registry tracks missed periods for backfill. Fair scheduling/quotas govern per-tenant intake. The publish gate must verify manifests, outcomes, and external effects—not merely manager status.

## References

- [Spring Batch Reference — Running a Job](https://docs.spring.io/spring-batch/reference/job/running.html): `JobLauncher`, `JobParameters`, `JobInstance`, and `JobExecution`.
- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata, transactions, and concurrent launches.
- [Spring Batch Reference — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, and operations.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and parallel workers.
- [Spring Batch Reference — Remote Partitioning / Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): message-driven manager/worker models.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, restarts, and `ItemStream`.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): statuses, counters, and `StepExecution`.
- [Spring Framework Reference — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Scheduled`, cron, executors, and schedulers.
- [Kubernetes Documentation — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): `concurrencyPolicy`, timezones, and missed schedules.
- [Kubernetes Documentation — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): shutdown and termination.
- [KEDA Documentation — Scalers](https://keda.sh/docs/latest/scalers/): event/metric-driven scaling and cron scalers.
- [PostgreSQL Documentation — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED`.
- [PostgreSQL Documentation — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locking and transaction boundaries.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): commits, rollbacks, and external resource boundaries.

> **Key Takeaway:** **A schedule triggering the manager is not a license for every worker to spawn its own `JobInstance`.** Use stable identifying parameters and sealed input manifests so the manager/partition handler coordinates worker executions properly, while adjusting worker capacity and admission by schedule, backlog, quotas, and real headroom. Whenever workers stop or reassign work, preserve checkpoints, ownership/fencing, and business idempotency; on timeouts or uncertain side effects, **reconcile before restarting or publishing**. Scaling pod counts without guarding these boundaries only multiplies the risk of lost or duplicated data.
