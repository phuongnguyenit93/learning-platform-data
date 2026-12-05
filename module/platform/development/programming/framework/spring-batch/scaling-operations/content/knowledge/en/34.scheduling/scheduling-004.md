# Launcher for Distributed Jobs in Spring Batch

> **Chapter:** Scheduling
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for high-volume data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing; measuring bottlenecks, guaranteeing thread safety, handling retry/restart, operating jobs, and choosing architectures based on real resources.

A job with 12 partitions does not mean launching 12 `JobExecution`s. In the standard design, **the scheduler triggers one manager job**, and the job's steps distribute work to multiple workers. If multiple application instances run the schedule concurrently, or `JobLauncher` is configured asynchronously while the application misinterprets the returned status, the system can create unintended runs, contend on `JobRepository`, and double-process data.

**A launcher for distributed jobs** is about designing the boundary from **schedule → run-eligibility decision → JobExecution creation → manager coordinating workers → monitoring → stop/restart**. Keep the launcher, scheduler, repository, and workers cleanly separated; do not try to solve everything with a single `@Scheduled` annotation or a larger thread pool.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct roles of `JobLauncher`, `TaskExecutorJobLauncher`, `JobRepository`, `JobOperator`, scheduler, manager step, and remote worker.
2. Design `JobParameters` with stable **identifying parameters** to recognize the right `JobInstance` and prevent duplicate launches for a data period.
3. Write code to launch jobs from `@Scheduled`/external triggers; distinguish **synchronous vs. asynchronous launchers** without treating `run(...)` returning as job completion.
4. Analyze what happens when **two scheduler replicas** fire simultaneously, and coordinate via scheduler/leader locks alongside `JobRepository` guardrails.
5. Choose among **local partitioning, remote partitioning, and remote chunking**; know which workers receive `StepExecution`/chunks and where the launcher is actually called.
6. Handle duplicate triggers, failed starts, stop/restart, unknown execution states, and committed-but-lost-reply outcomes while ensuring idempotency.
7. Set up metrics, logs, runbooks, and concurrency/fault-injection tests for distributed jobs.

## 1. Overall Architecture: The Scheduler Is Not the Worker

Suppose a job imports 6 million transactions every night. A scheduler submits a request to run `ordersImportJob` with parameters identifying the data period; the manager creates partitions, and workers process each range.

~~~mermaid
flowchart TB
    S["Scheduler: cron / Quartz / Kubernetes CronJob"] --> G["Launch coordinator<br/>validate trigger, business date"]
    G --> L["JobLauncher"]
    L --> R[("JobRepository<br/>JobInstance / JobExecution")]
    L --> J["Manager JobExecution"]
    J --> M["Partition manager step"]
    M --> Q["PartitionHandler / broker"]
    Q --> A["Worker partition-0000"]
    Q --> B["Worker partition-0001"]
    Q --> C["Worker partition-0002"]
    A --> D[("Business DB / external systems")]
    B --> D
    C --> D
    A --> R
    B --> R
    C --> R
    R --> O["JobExplorer / JobOperator / Monitoring"]
~~~

This diagram shows a **logical model**; not every system uses a broker. Local partitioning can use `TaskExecutorPartitionHandler` without middleware; remote partitioning usually exchanges requests and results over messaging.

### Who Is Responsible for What?

| Component | Responsibility | Should Not Do |
| --- | --- | --- |
| **Scheduler** | Decide when to run, timezone schedules, misfires/backfill | Manually edit metadata to force a job to succeed |
| **Launch coordinator** | Build stable `JobParameters`, validate inputs, record requests | Mint a new identifying UUID for every retry of the same period |
| **JobLauncher** | Call `JobRepository` to create/launch a `JobExecution` | Act as a broker distributing individual business items |
| **JobRepository** | Persist `JobInstance`, `JobExecution`, `StepExecution`, status, checkpoints | Guarantee all HTTP/email side effects are exactly-once |
| **Manager job/step** | Coordinate flow, partition plan, worker executions | Launch an unnecessary new `JobInstance` per partition |
| **Worker** | Read/process/write its assigned data slice | Freely spawn new `JobInstance`s for the same work |
| **JobExplorer** | Read metadata to inspect/query status | Serve as an atomic distributed lock via check-then-launch |
| **JobOperator** | Operational actions like stop/restart via supported APIs | Replace approvals, input snapshot management, and idempotency |

Key point: **`JobLauncher` is the entry point for a single job execution**, whereas parallelism is controlled downstream by steps, flows, partition handlers, executors, and brokers.

## 2. Job, JobInstance, and JobExecution: Three Distinct Identities

Suppose each day imports the previous day's data:

~~~text
jobName         = ordersImportJob
businessDate    = 2026-11-25
sourceVersion   = orders-2026-11-25-v1
~~~

In Spring Batch, a `JobInstance` is identified by **job name + the set of identifying JobParameters**.

~~~text
JobInstance #100
  identifying:
    businessDate  = 2026-11-25
    sourceVersion = orders-2026-11-25-v1

  JobExecution #501   FAILED
  JobExecution #502   COMPLETED (restart of the same JobInstance)
~~~

If the scheduler fires again with **the exact same identifying parameters**:

- If the corresponding execution is still running: the framework can throw `JobExecutionAlreadyRunningException`.
- If the instance is already complete: it can throw `JobInstanceAlreadyCompleteException`.
- If the previous run `FAILED` and the job is restartable: a new execution can be created for **the same JobInstance**, if policy permits.
- If the job/step is non-restartable or in an invalid state: `JobRestartException` or a related launch error may be thrown.

**Do not** treat every scheduler tick as a different `JobInstance`. Repeated triggers may be duplicate requests and should not automatically turn into fresh runs.

### Why Can a New `run.id` or Timestamp Be Dangerous?

~~~java
// Anti-pattern for an exactly-once-per-businessDate requirement:
new JobParametersBuilder()
        .addString("businessDate", businessDate, true)
        .addLong("run.id", System.currentTimeMillis(), true)
        .toJobParameters();
~~~

An **identifying** `run.id` that changes on every trigger causes Spring Batch to treat it as a **different JobInstance**, even for the exact same period input. This works for jobs intentionally meant to run repeatedly and independently, but it is **wrong** when the rule is "one logical import per day" and the target store cannot tolerate double execution.

### Identifying vs. Non-Identifying Parameters

| Parameter | Suggested Role | Notes |
| --- | --- | --- |
| `businessDate` | Identifying | A specific data period |
| `sourceVersion` | Identifying **if** one snapshot is a distinct unit of work | Must stay fixed across start/restart |
| `tenantGroup` | Identifying when isolating jobs per tenant group | Needs clear namespacing |
| `triggeredBy` | Non-identifying | SCHEDULER / OPERATOR / API |
| `requestId` | Usually non-identifying | For correlation, avoiding accidental new `JobInstance`s |
| `requestedAt` | Non-identifying if used for auditing | Does not alter business input semantics |
| `attemptId` | Should not be identifying for the same logical run | Attempts are already modeled by `JobExecution` |

**Note on mutable inputs:** If you include `sourceVersion` in identifying parameters but generate a new snapshot version on every trigger, you can accidentally launch **two JobInstances for the same businessDate**. You need a **business-layer mechanism to seal/register one snapshot per period** or an explicit policy allowing multiple versions.

## 3. Synchronous vs. Asynchronous Launchers

In Spring Batch 5.x, `TaskExecutorJobLauncher` is configured with a `JobRepository` and a `TaskExecutor`. The executor determines whether job execution runs immediately on the calling thread or is handed off to another thread.

| Run Mode | Behavior of `run(job, params)` | What Scheduler/API Must Understand |
| --- | --- | --- |
| **Synchronous** (e.g., `SyncTaskExecutor`) | Calling thread blocks until job reaches completion/termination | May return a terminal `JobExecution`, yet still check status/exit code |
| **Asynchronous** (thread pool) | Call may return as soon as the job is **registered/dispatched**, before completion | Never immediately return HTTP "completed"; monitor `JobRepository` |
| **Scheduling rejected** | Executor may reject or dispatch may fail | Must inspect whether a `JobExecution` was created/unstarted and avoid duplicates |

### Illustrative Asynchronous Launcher Configuration

~~~java
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.launch.support.TaskExecutorJobLauncher;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
ThreadPoolTaskExecutor jobLaunchExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(20);
    executor.setThreadNamePrefix("job-launch-");
    executor.initialize();
    return executor;
}

@Bean
JobLauncher asynchronousJobLauncher(
        JobRepository jobRepository,
        ThreadPoolTaskExecutor jobLaunchExecutor) throws Exception {

    TaskExecutorJobLauncher launcher = new TaskExecutorJobLauncher();
    launcher.setJobRepository(jobRepository);
    launcher.setTaskExecutor(jobLaunchExecutor);
    launcher.afterPropertiesSet();
    return launcher;
}
~~~

This is a **Spring Batch 5.x sample**, not a mandate to replace the default launcher bean in every project. Spring Boot can auto-configure a `JobLauncher`; if you define an additional launcher bean, use `@Qualifier` or distinct naming to avoid ambiguous injection. When combining `@EnableBatchProcessing` with Spring Boot, understand how auto-configuration changes; never stack two launcher configurations unintentionally.

**Important:** `JobLauncher`'s executor only decides **which thread starts the job**. It does not create 8 partition workers or make an `ItemReader` thread-safe. Concurrency for managers, partition handlers, and brokers requires separate configuration and capacity planning.

### When to Choose a Synchronous Launcher

- The batch job runs in a dedicated command/container where the process **waits for the result** and exits with an appropriate exit code.
- An external scheduler (such as Kubernetes CronJob) needs the container exit status to reflect job success or failure.
- Operations prefers a simple flow with low concurrent job count and a process lifetime matching the job.

### When to Choose an Asynchronous Launcher

- An API receives a launch request and responds quickly with an **execution ID**, while clients track progress via another endpoint.
- Scheduler threads must not be blocked for hours.
- Monitoring/restart, launch-queue bounds, graceful shutdown, and executor rejection handling are in place.

**Do not** pick async just to "scale data": processing speed for 6 million items depends on partitioning, readers/writers, DB/CPU/brokers—not on `run(...)` returning early.

## 4. Example: `@Scheduled` Triggering a Manager Job

A Spring service can use `@Scheduled` to trigger a job daily at 01:00 in the business timezone. In this example, `businessDate` is **yesterday**, purely to illustrate a reconciliation period.

### 4.1. Enabling the Scheduler and Preventing Unintended Auto-Run

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class SchedulingConfiguration {
}
~~~

With Spring Boot configurations that auto-launch `Job` beans on startup, typically configure:

~~~yaml
spring:
  batch:
    job:
      enabled: false
~~~

This setting is **for when jobs should only start via explicit scheduler/API triggers**; verify your Spring Boot version and actual bootstrap setup. Avoid accidentally running the job on startup and then again via cron for the same period.

### 4.2. Building Parameters with Stable Identity

~~~java
import java.time.LocalDate;
import java.time.ZoneId;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.repository.JobExecutionAlreadyRunningException;
import org.springframework.batch.core.repository.JobInstanceAlreadyCompleteException;
import org.springframework.batch.core.repository.JobRestartException;
import org.springframework.batch.core.JobParametersInvalidException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class DailyImportSchedule {

    private static final Logger log =
            LoggerFactory.getLogger(DailyImportSchedule.class);

    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    private final JobLauncher launcher;
    private final Job ordersImportJob;
    private final SealedSnapshotResolver snapshots;

    public DailyImportSchedule(
            JobLauncher launcher,
            @Qualifier("ordersImportJob") Job ordersImportJob,
            SealedSnapshotResolver snapshots) {
        this.launcher = launcher;
        this.ordersImportJob = ordersImportJob;
        this.snapshots = snapshots;
    }

    @Scheduled(cron = "0 0 1 * * *", zone = "Asia/Ho_Chi_Minh")
    public void submitPreviousBusinessDate() {
        LocalDate businessDate =
                LocalDate.now(BUSINESS_ZONE).minusDays(1);
        String sourceVersion =
                snapshots.requireSealedVersion(businessDate);

        JobParameters parameters = new JobParametersBuilder()
                .addString("businessDate",
                        businessDate.toString(), true)
                .addString("sourceVersion", sourceVersion, true)
                .addString("triggeredBy", "SCHEDULER", false)
                .toJobParameters();

        try {
            JobExecution execution =
                    launcher.run(ordersImportJob, parameters);

            log.info("event=job_launch_submitted "
                    + "jobExecutionId={} status={} businessDate={} "
                    + "sourceVersion={}",
                    execution.getId(), execution.getStatus(),
                    businessDate, sourceVersion);
        } catch (JobExecutionAlreadyRunningException e) {
            log.info("event=job_launch_duplicate_running "
                    + "businessDate={}", businessDate);
        } catch (JobInstanceAlreadyCompleteException e) {
            log.info("event=job_launch_already_complete "
                    + "businessDate={}", businessDate);
        } catch (JobRestartException
                 | JobParametersInvalidException e) {
            log.error("event=job_launch_rejected "
                    + "businessDate={} reason={}",
                    businessDate, e.getClass().getSimpleName(), e);
            // Emit alert/ticket in a real production system.
        }
    }
}
~~~

`SealedSnapshotResolver` is an application interface **left unimplemented in the snippet**, for example:

~~~java
public interface SealedSnapshotResolver {
    String requireSealedVersion(LocalDate businessDate);
}
~~~

Its purpose is to retrieve **one finalized input version**, reused across duplicate triggers or job restarts. In Java, place public top-level types in their own files. The example uses `LocalDate.now(...)` for readability; production code should inject a `Clock` to test date rollovers/DST, holidays, and backfill.

**Do not swallow all errors:** Duplicate-launch exceptions can be treated as **idempotent triggers** when job and parameters match; configuration, validator, or `JobRepository` errors require incident alerting. Runtime exceptions or scheduler outages also require alerting, bounded trigger retries, and repository reconciliation.

### A Common Misconception

In the code above, logging `job_launch_submitted` **does not mean the job is COMPLETED** when using an async launcher. It only records the `JobExecution` ID and initial status at return time. You must read terminal status from `JobRepository` or a dedicated callback/monitor to confirm completion.

## 5. Two Scheduler Replicas: Check-Then-Launch Is Not Enough

Suppose the application runs three replicas, each with `@Scheduled`:

~~~mermaid
sequenceDiagram
    participant A as Scheduler pod A
    participant B as Scheduler pod B
    participant R as Shared JobRepository
    A->>R: Read: no active execution seen
    B->>R: Read: no active execution seen
    A->>R: JobLauncher.run(job, same parameters)
    B->>R: JobLauncher.run(job, same parameters)
    R-->>A: One request proceeds per repository policy
    R-->>B: Other request is blocked / gets duplicate or related state error
~~~

Two replicas can **both read "not running"** before either writes metadata. Thus:

~~~java
// Anti-pattern: TOCTOU race (time-of-check to time-of-use).
if (jobExplorer.findRunningJobExecutions("ordersImportJob").isEmpty()) {
    jobLauncher.run(ordersImportJob, parameters);
}
~~~

`JobExplorer` is only a status query, **not an atomic claim operation**. Use it for dashboards or secondary guardrails, never by itself as a distributed lock.

### Which Guardrails Should Work Together?

| Layer | Purpose | Limitation |
| --- | --- | --- |
| Scheduler cluster lock / leader election | Reduces duplicate triggers; designates one schedule coordinator | Must handle lease expiry, failover, and manual triggers |
| Shared `JobRepository` + proper identifying parameters | Protects `JobInstance`/`JobExecution` identity and state within the DB/framework | Does not deduplicate side effects in external DBs/APIs |
| Business run registry with per-period unique key | Seals one source snapshot and launch/backfill authority | Requires atomic claims and state transitions |
| Worker business idempotency | Prevents duplicate writes on replay or dual-manager errors | Must live at the exact site of the side effect |
| Monitoring/reconciliation | Detects stuck launches, failed jobs, and unknown effects | Does not replace transactions or idempotency |

**Principle:** Prevent duplicate triggers at the scheduler to save resources, use the repository to protect Batch identity, and use business idempotency for final correctness. Never expect one layer to replace all others.

### Common Scheduler Choices

- A **dedicated single scheduler instance**, with scheduling disabled on worker replicas.
- **Quartz clustering** if Quartz is already adopted with a properly configured shared JobStore.
- **Leader election/distributed lock** with appropriate TTL, fencing, and health checks.
- **Kubernetes CronJob** spawning scheduled Jobs/Pods with `concurrencyPolicy` such as `Forbid` or `Replace` as needed.
- External orchestration (Airflow, enterprise scheduler, Argo Workflows, etc.) invoking an API or command launcher.

`concurrencyPolicy: Forbid` on **one Kubernetes CronJob** prevents active Jobs **of that same CronJob resource** from overlapping under controller semantics; it does not block manual commands, two distinct CronJob resources, or an external scheduler triggering the same logical job. Identifying parameters and `JobRepository` are still essential.

## 6. Example: Kubernetes CronJob Triggering a Manager

If you want **a dedicated Batch process per schedule**, a CronJob can spawn a container running a synchronous launcher instead of running `@Scheduled` across three long-lived web replicas.

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: orders-import-manager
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
              image: registry.example.com/orders-batch:1.0.0
              args:
                - "--spring.batch.job.enabled=false"
                - "--app.batch.run-once=true"
              env:
                - name: JOB_REPOSITORY_URL
                  valueFrom:
                    secretKeyRef:
                      name: orders-batch-db
                      key: jdbc-url
~~~

**This is an illustrative deployment**; the image, entrypoint, custom `app.batch.run-once` flag, and secrets must be implemented by your application. Setting `spring.batch.job.enabled=false` does not launch a job by itself: you need a custom `ApplicationRunner`/command handler for `app.batch.run-once=true` that invokes `JobLauncher` synchronously and exits with a **process exit code reflecting `BatchStatus`/`ExitStatus`**. If the process exits `0` right after enqueuing an async launcher, CronJob may report success before the manager job finishes.

### Points That Must Not Be Overlooked

1. Support for `spec.timeZone` depends on your Kubernetes/controller version; verify on the real cluster.
2. `Forbid` prevents overlap within the same CronJob, but can **miss scheduled runs** when a prior run overruns. Define a backfill/misfire policy.
3. `Replace` can terminate the old pod before cleanup completes; stopping is **container-level**, and remote workers or transactions may not stop immediately.
4. `backoffLimit` and pod retries can re-run the launcher process; identical identifying parameters must prevent accidental duplicate `JobInstance`s.
5. Source snapshots and `businessDate` must be computed/registered by **business period**, not blindly from the wall-clock date when the final retry pod starts.
6. The shared metadata database must be reachable and sized for manager/worker load.

Never copy this manifest into production without a complete launcher/monitor app, RBAC, secret management, resource limits, termination grace period, probes, retry/backfill, and retention policies.

## 7. Asynchronous JobLauncher: The Returned Status Is Only the Starting Point

An example API:

~~~text
POST /batch/orders-import
{
  "businessDate": "2026-11-25",
  "sourceVersion": "orders-2026-11-25-v1"
}
~~~

After validating/authorizing the trigger and calling `JobLauncher.run(...)`, the API can respond:

~~~json
{
  "jobExecutionId": 502,
  "accepted": true,
  "currentStatus": "STARTING",
  "businessDate": "2026-11-25"
}
~~~

This is an **application-defined API contract**, not a built-in Spring Batch REST endpoint. Returning "accepted" means **the request was recorded/handed to the launcher**, **not** that workers have committed all outputs.

### How to Monitor Afterward

~~~text
Client / scheduler
    |
    +-- 202 Accepted, jobExecutionId=502
    |
    +-- GET /batch/job-executions/502
          |
          +-- STARTING/STARTED/STOPPING (non-terminal)
          +-- COMPLETED / FAILED / STOPPED / ABANDONED (requires interpretation)
~~~

The `GET` endpoint in the diagram is also an **application API**. Internally it can use `JobExplorer`/metadata or corresponding operational APIs to read `JobExecution`, `StepExecution`, and timestamps.

### A Non-Terminal Status Is Not an Error

Do not write:

~~~java
JobExecution execution = launcher.run(job, params);
if (execution.getStatus() != BatchStatus.COMPLETED) {
    throw new IllegalStateException("Job failed!");
}
~~~

With an async launcher, `getStatus()` right after `run(...)` may be `STARTING`/`STARTED`. Wait via a monitoring mechanism with sensible timeouts, callbacks/events, or an orchestrator. **Do not busy-loop** querying the DB every few milliseconds; use polling intervals/backoff to avoid overloading `JobRepository`.

### Alerts for Executor Rejection and Orphaned Executions

If the launcher queue fills up or the process is killed right after writing metadata, executions can remain non-terminal. You must:

- Monitor executor queue depth and rejections.
- Maintain a runbook to verify whether a `JobExecution` is genuinely still running via processes/pods/heartbeats and `JobRepository`.
- Never call `run(...)` with a new identifying UUID to "bypass" an unknown prior execution.
- Recover via **supported** stop/restart/metadata maintenance procedures after confirming old workers stopped and side effects are reconciled.

## 8. Launch One Manager Job, Not One Job per Partition

### 8.1. Local Partitioning

In local partitioning, a manager step splits work via a `Partitioner` and uses `TaskExecutorPartitionHandler` to run worker steps on threads inside the same JVM.

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.core.task.TaskExecutor;

@Bean
Step ordersManagerStep(
        JobRepository jobRepository,
        Partitioner ordersPartitioner,
        Step ordersWorkerStep,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("ordersManagerStep", jobRepository)
            .partitioner(ordersWorkerStep.getName(), ordersPartitioner)
            .step(ordersWorkerStep)
            .gridSize(8)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

This snippet illustrates **Spring Batch 5.x** and requires real `ordersPartitioner`/`ordersWorkerStep`/`partitionExecutor` beans. There is only **one manager JobExecution** for that launch; the manager step orchestrates multiple worker `StepExecution`s.

### Why Not Reuse the Launcher Pool as the Partition Pool?

~~~text
TaskExecutorJobLauncher pool  -> how many JobExecutions can start concurrently
TaskExecutorPartitionHandler  -> how many worker StepExecutions run in one manager job
Multi-threaded step executor -> how many chunk tasks run in one StepExecution
Broker consumer concurrency  -> how many remote messages are processed concurrently
~~~

These four concurrency levels can be independent. Failing to distinguish them can lead to raising all four pools simultaneously, exhausting DB connections, the `JobRepository` pool, and downstream APIs.

### 8.2. Remote Partitioning

In remote partitioning, the manager dispatches **worker step execution requests** over middleware; remote workers in separate processes execute the worker step and update/reply per the integration setup.

~~~mermaid
sequenceDiagram
    participant S as Scheduler
    participant L as Manager JobLauncher
    participant R as JobRepository
    participant M as Manager PartitionStep
    participant Q as Broker/Middleware
    participant W as Remote Worker
    S->>L: Trigger ordersImportJob(businessDate)
    L->>R: Create JobExecution
    L->>M: Execute manager step
    M->>R: Create/lookup worker StepExecutions
    M->>Q: Dispatch worker request
    Q->>W: Deliver partition request
    W->>R: Read/update worker execution metadata
    W->>W: Reader / Processor / Writer
    W->>R: Write checkpoint and status
    W-->>Q: Reply/notification per adapter
    Q-->>M: Correlated result
~~~

**Do not** turn workers into programs calling `JobLauncher.run(ordersImportJob, ...)` for each partition. Workers are normally coordinated by remote partitioning integration using their own **`StepExecution` identity** and `ExecutionContext`; the framework/adapter drives worker step execution. Invoking a fresh `JobLauncher` inside a worker breaks the unified manager job/metadata model and can spawn redundant `JobInstance`s.

**Version/adapter dependency:** Exact request/reply details, persistence, headers, timeouts, and how the manager collects results vary across Spring Batch Integration, Spring Integration, Kafka, and AMQP. Never assume a single fixed message layout without checking your exact library and middleware versions.

### 8.3. Remote Chunking

In remote chunking, the manager typically reads inputs/splits **chunk requests** and sends them to workers; workers process/write chunks and send **replies**.

| Model | Manager Responsibilities | Worker Receives | Launch Point |
| --- | --- | --- | --- |
| Local partitioning | Splits partitions, manages worker steps inside JVM | `StepExecution` per range/file | Launcher runs manager job |
| Remote partitioning | Splits partitions and dispatches worker step requests | Worker `StepExecution`/`ExecutionContext` | Launcher runs manager job |
| Remote chunking | Reads/chunks items, sends requests, tracks replies | Chunk items to process/write | Launcher runs manager job |

With remote chunking, never confuse `ChunkRequest` with `JobParameters` or create a `JobExecution` per chunk. Workers receiving chunks must also never generate a new identifying timestamp to "keep the job running".

## 9. JobRepository Must Be the Unified Metadata Source

For safe distributed orchestration, managers and workers must see **the same `JobInstance`/`JobExecution`/`StepExecution` history** according to the deployed architecture.

### Key Requirements

- The metadata database is persistent, with schema matching your Spring Batch version and transaction manager.
- Components that must share state point to **the exact same logical repository**—not an isolated H2 in-memory DB per pod.
- Identifying `JobParameters` are stable and normalized: timezone, tenant/source version, data types, parameter names.
- Job names and step names are not arbitrarily renamed while restartable `JobInstance`s remain.
- Partition key → input range/file/snapshot mappings stay deterministic across restarts.
- The repository database has enough connection/I/O capacity when many workers update checkpoints simultaneously.
- Secrets, metadata write privileges, and backup/restore procedures are properly secured.

### JobRepository Isolation Does Not Replace Writer Isolation

Spring Batch uses transaction isolation when **creating `JobInstance`/`JobExecution`** to coordinate concurrent launches. This setting is separate from the isolation of **chunk transactions** reading/writing business data; `SERIALIZABLE` on metadata creation does not make business queries serializable or guard external non-DB side effects.

If the repository and business database reside on **two different datasources**, checkpoints and business commits are **not automatically atomic**. If business data commits while metadata fails to record it, restart can replay items. Business idempotency/unique keys and reconciliation are mandatory.

### Do Not Use `JobExplorer` as a Distributed Mutex

`JobExplorer` reads metadata for visibility. A call to `findRunningJobExecutions(...)` is a **point-in-time snapshot**; between "check" and "launch", another pod may start the job.

Batch's final guardrail remains `JobRepository`'s atomic execution-creation transaction with consistent identity. If the system needs a **stricter policy** (one job per tenant/period across multiple trigger tools), add a business run registry with atomic claims.

## 10. Handling Two Concurrent Triggers for the Same Period

Suppose Pod A and Pod B simultaneously call `launcher.run(job, sameParams)`.

### Expected Behavior

1. Both pass the same job name and **same identifying parameters**.
2. The repository arbitrates creation/continuation via DB constraints, transactions, and instance state.
3. One request is accepted; the other receives an **already running/complete/restart-related** error—exact behavior depends on timing and state.
4. The coordinator logs `duplicate_trigger`, correlates the existing execution, and never invents a new identifying timestamp.
5. Operators can still inspect which job actually ran via the repository.

### Uncertainty at Network Boundaries

A remote client calls the launcher/management API and the request times out. The client **does not know** whether the manager created the execution. Retrying with the same identifying parameters lets the repository recognize an existing instance; generating a new key risks running the same period's data twice.

When request idempotency is needed at **the API layer before the launcher**, add:

~~~text
requestId (stable per logical launch request)
        |
        v
request registry (unique requestId -> jobInstance/execution)
        |
        v
JobLauncher.run(job, stable identifying parameters)
~~~

The request registry needs transactions, unique constraints, and a state machine—not just an in-memory cache. Still, **`requestId` does not have to be the `JobInstance` identity**: two distinct request IDs both requesting period `2026-11-25` should still map to **the same logical job instance** per contract.

## 11. Retrying a Launch vs. Retrying a Chunk

| Action | What Is Re-Executed | Controlled By |
| --- | --- | --- |
| Retry API launch after timeout | Job launch request | Coordinator/repository |
| `JobLauncher.run(job, sameParams)` after failure | May create a new `JobExecution` on the old `JobInstance` if restartable | Spring Batch `JobRepository` |
| `JobOperator.restart(executionId)` | Restarts the failed/stopped execution by ID per policy | `JobOperator`/`JobRepository` |
| Retry an item/chunk | Item/chunk transaction and business operations | Fault-tolerant step |
| Remote broker redelivery | Worker partition request or chunk request | Middleware/worker |

Do not treat a step's `retryLimit(3)` as the scheduler's launch retry count. Never use `RunIdIncrementer` to "restart" the same logical work when period/snapshot semantics must stay intact.

### When Should Auto-Restart Be Allowed?

- The failure is transient, input data is **sealed**, and checkpoints/idempotency are in place.
- Operators have defined an explicit retry policy covering attempt count, backoff, window, and allowed exception types.
- Old workers are verified to no longer produce side effects outside transactions.
- The `FAILED`/`STOPPED` execution is restartable per framework rules.

For payments, ledger postings, or timed-out external APIs, **never blindly auto-restart** before reconciling `UNKNOWN` states. A fresh launch does not automatically undo or deduplicate side effects that already occurred.

## 12. Stopping and Restarting Distributed Jobs

`JobOperator` provides stop/restart operational actions via Spring Batch's API; `JobExplorer` can inspect status and metadata.

### Safe Stop Flow

~~~mermaid
flowchart TD
    O["Operator requests stop"] --> P["JobOperator.stop(executionId)"]
    P --> M["Manager/JobRepository records STOPPING request"]
    M --> W["Workers check stop signal along lifecycle"]
    W --> C["Commit/rollback at safe boundary"]
    C --> S["STOPPED once system confirms"]
    S --> R{"Allowed to restart?"}
    R -- "Yes" --> N["Restart same JobInstance"]
    R -- "No" --> X["Investigate + reconcile first"]
~~~

This is the **target behavior**, not a guarantee that `stop` halts every thread or process immediately. Spring Batch stopping is **cooperative**: a worker blocked on I/O, a disconnected remote worker, or a crashing container may delay state transitions.

### Risks of "Restarting" by Killing Pods

Killing the manager pod does **not** guarantee:

- Remote workers have stopped.
- External transactions rolled back.
- `JobRepository` flushed a terminal status.
- The broker will not redeliver old requests.
- Input snapshots, partition mappings, or business deduplication remain valid.

In distributed systems, verify `JobExecution`/`StepExecution`, worker/broker state, and business side effects. If metadata is stuck `STARTED` after a hard crash, never edit `BATCH_*` tables ad hoc; follow a version-supported runbook/tooling and audit before restarting.

### Restarting the Same JobInstance

~~~text
JobInstance:
  ordersImportJob + businessDate=2026-11-25
  + sourceVersion=orders-2026-11-25-v1

Execution #501: FAILED
Execution #502: COMPLETED after restart

partition-0000: already COMPLETED in #501 -> may stay completed
partition-0001: FAILED in #501 -> must rerun from checkpoint
partition-0002: COMPLETED in #501 -> no need to redo
~~~

This is the **expected outcome when partitioning/restart is properly configured**, not an absolute guarantee for arbitrary custom splitters or changing input plans. Keep logical partition name → input range/file mappings stable.

## 13. Designing Idempotency When Remote Workers Redeliver

A launcher only establishes **`JobInstance` identity**. It cannot prevent duplicate business operations when:

- A chunk transaction commits, but the manager loses the reply.
- The broker redelivers the same request.
- An old remote worker keeps running after timeout while the manager starts a new worker.
- The job restarts and the reader re-reads items from the last checkpoint.
- Two partitions overlap due to a buggy partitioner.

### Three Identity Levels Typically Required

~~~text
JobInstance identity:
  (jobName, identifying JobParameters)

Logical partition identity:
  (JobInstance identity, managerStepName, partitionName, sourceVersion)

Business operation identity:
  (tenantId, operationId)
~~~

**Never use `StepExecutionId` as a business operation ID**: execution IDs change on restart, whereas a financial posting or ledger write represents **the same operation**.

### Example: Preventing Duplicate Writes at the Destination

~~~sql
-- PostgreSQL: unique business key independent of JobExecutionId.
CREATE TABLE imported_order (
    tenant_id       VARCHAR(80)  NOT NULL,
    operation_id    VARCHAR(160) NOT NULL,
    source_version  VARCHAR(160) NOT NULL,
    order_id        VARCHAR(160) NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

When a worker retries or restarts, the writer must emit **the same operation ID**. If the key already exists, verify payload/semantic equivalence and treat it as a valid replay; if payloads differ, raise a conflict/quarantine rather than blindly running `ON CONFLICT DO NOTHING` for all errors.

**For HTTP/broker side effects:** A DB unique key on the worker **is not enough** to protect external APIs if a request was sent before transaction rollback. Use provider-side idempotency keys, transactional outbox/inbox tables, durable operation intents, and reconciliation by design.

## 14. Scheduler Backfill, Missed Runs, and Cross-Day Overlap

A job takes 5 hours while scheduled every 4 hours. Without an overlap policy, **two `JobInstance`s for different periods** can run concurrently, contending on DB/CPU and producing out-of-order updates.

### Three Distinct Policies

| Policy | Meaning | Additional Decisions Needed |
| --- | --- | --- |
| **Skip when active** | Drop new trigger if job is running | Will the skipped period be backfilled or permanently skipped? |
| **Queue/coalesce** | Record pending run and execute sequentially | Durable queue, business-date ordering, backlog cap |
| **Allow overlap** | Permit multiple days/periods to run concurrently | Snapshots, isolation, resource quotas, cross-period business conflicts |

A scheduler lock that only blocks **duplicate launches of the same schedule** does not necessarily stop yesterday's running `JobInstance` from overlapping with today's new `JobInstance`. If inputs or destination resources depend on ordering, you need a **business run coordinator**.

### Backfill Must Be Explicit

Instead of shifting the system clock or generating an identifying UUID:

~~~text
Request backfill:
  jobName=ordersImportJob
  businessDate=2026-11-20
  sourceVersion=orders-2026-11-20-v1
  triggeredBy=OPERATOR (non-identifying)
~~~

If day 20's instance is already `COMPLETED` and you need to process **corrected data**, establish an explicit policy for reprocessing/new snapshots and business idempotency—never simply call `JobLauncher.run` with a different timestamp to bypass `COMPLETED`.

### Timezone, DST, and Business Calendars

The scheduler may run in a specific timezone while log timestamps use UTC; `businessDate` must be fixed in the **business timezone**. In our Vietnam example, `Asia/Ho_Chi_Minh` currently has no DST transitions, but multi-country architectures face skipped or repeated hours during DST changes.

Separate `scheduledFireTime` from `businessDate`, with clear rules to determine the **canonical data date** for late or missed triggers. When backfilling historical schedules, never infer `businessDate` from a late pod's `LocalDate.now()` without explicit rules.

## 15. Coordinating Multiple Manager Jobs and Shared Resources

Sometimes a scheduler runs multiple independent jobs/flows: `importOrdersJob`, `enrichCustomersJob`, and `publishReportJob`. They may share the business database and downstream APIs.

### Resource Budget

~~~text
Active manager jobs
  × partition workers per manager
  × chunk threads per worker
  × DB connections and external requests per worker

→ aggregate load can exceed DB pool, broker, or API quotas.
~~~

This formula illustrates **concurrency multiplication risk**, not exact connection math. Readers may hold dedicated cursor connections, `JobRepository` may have its own datasource, and workers may maintain separate HTTP pools.

### Controlling Concurrency from Launcher Down to Workers

1. Cap **active `JobExecution`s** across periods and jobs.
2. Size `gridSize` and worker concurrency from real benchmarks.
3. Cap chunk threads if worker steps are multi-threaded.
4. Set pool sizes, timeouts, backpressure, and rate limits aligned with downstream capacity.
5. Keep metadata repository capacity healthy; do not use it as a queue for all business messages.
6. Monitor latency, retries/rollbacks, queue lag, and business throughput.

**Never enlarge the `TaskExecutorJobLauncher` pool to fix a DB bottleneck.** The launcher pool only lets more `JobExecution`s start concurrently; if the database is already saturated, throughput may drop.

## 16. Logs, Metrics, and Tracing Across Manager and Workers

A launch request should establish a clear trace path:

~~~text
scheduler trigger
  -> jobName + businessDate + sourceVersion
  -> JobInstanceId + JobExecutionId
  -> managerStep/partitionName
  -> worker StepExecutionId
  -> message correlationId (if remote)
  -> business operation ID
~~~

| Event | Useful Fields | When Recorded |
| --- | --- | --- |
| `job_launch_requested` | jobName, businessDate, sourceVersion, triggerSource | On trigger receipt |
| `job_launch_accepted` | JobExecutionId, JobInstanceId, status | After repository accepts |
| `job_launch_duplicate` | identifying parameters, existing execution if identified | Trigger blocked/coalesced |
| `job_started` | JobExecutionId, start time | Job actually starts |
| `partition_dispatched` | partitionName, worker step, correlationId | Manager dispatches work |
| `partition_finished` | StepExecutionId, status, read/write/skip/rollback counters | Worker completes |
| `job_finished` | JobExecutionId, BatchStatus, ExitStatus, duration | Job reaches terminal state |
| `job_restart_requested` | prior execution ID, reason, operator | Before restart |
| `external_effect_unknown` | business operation key, reason code | Requires reconciliation |

**A `job_launch_accepted` log does not mean `job_finished(COMPLETED)`.** If the manager crashes, the finish event may never be logged; inspect `JobRepository` and process/worker/broker telemetry to verify real state.

### Recommended Metrics

- Job launches requested/accepted/duplicate/rejected by job.
- Running/failed/completed `JobExecution`s and job duration.
- Active partitions, partition skew, worker queue/consumer lag.
- Step read/write/skip/rollback counts and chunk commit rate.
- `JobRepository` connection pool usage and create/update latency.
- Scheduler drift/misfire/backfill queue depth.
- Expected business inputs, unique outputs, pending/unknown items, and reconciliation mismatches.

Do not put unbounded `JobExecutionId`, source IDs, or `partitionName`s into long-term metric labels due to high cardinality. Put granular identities into structured logs/audit records with appropriate retention and access controls.

## 17. Health, Readiness, and Graceful Shutdown

### Manager Readiness

A scheduler pod receiving a trigger while `JobRepository` is unreachable may fail before creating an execution. Implement health/readiness checks and bounded trigger retries—**never** work around outages by minting new identifying IDs on each attempt.

### Worker Readiness

Remote workers should accept work only when connected to the metadata repository, broker, and business DB required by the architecture. If a dependency drops mid-run, apply timeouts/backoff, roll back safely, and record `FAILED`/`UNKNOWN` as appropriate.

### Graceful Shutdown

During scale-down or rolling deployments:

1. Stop accepting **new triggers/work**.
2. Pause dispatch via the appropriate scheduler/leader mechanism.
3. Let in-flight chunks commit or roll back at safe boundaries.
4. Wait for/report worker completion and update metadata where possible.
5. If grace period expires, flag the risk of an in-flight execution so operators reconcile before restarting.

Killing containers or losing broker replies does not imply transactions or HTTP effects rolled back. Spring Batch stop is cooperative; verify that all remote workers actually stopped.

## 18. Testing Launchers and Distributed Schedules

### 18.1. Unit Testing Identifying JobParameters

Extract `JobParameters` construction into a pure function that can be tested independently:

~~~java
import java.time.LocalDate;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

public final class ImportJobParametersFactory {

    public JobParameters forDay(
            LocalDate businessDate, String sealedSourceVersion,
            String triggeredBy) {

        return new JobParametersBuilder()
                .addString("businessDate",
                        businessDate.toString(), true)
                .addString("sourceVersion",
                        sealedSourceVersion, true)
                .addString("triggeredBy", triggeredBy, false)
                .toJobParameters();
    }
}
~~~

Tests should assert that `SCHEDULER` and `OPERATOR` triggers for **the same date/snapshot** produce **identical identifying values**, even though `triggeredBy` differs. Do not merely assert full `JobParameters.equals(...)` if non-identifying fields differ; verify the **identity Spring Batch actually uses** per identifying parameter semantics.

### 18.2. Integration Test: Duplicate Launch of the Same JobInstance

Against a real database `JobRepository`:

1. Create a test job whose step blocks on a latch so the first execution **stays active**.
2. Have two threads or processes call `JobLauncher.run(job, same identifying parameters)` nearly simultaneously.
3. Assert the repository **never holds two valid active executions for the same `JobInstance`** per configured framework contract.
4. Verify the other request receives a rejection/duplicate or corresponding status without mutating parameters to force execution.
5. Release the latch, verify final metadata, and confirm no duplicate business output was written.

The test must use a DB and transaction manager matching production; tests using only an in-memory Map or a singleton `synchronized` block **do not prove** multi-pod safety.

### 18.3. Testing the Async Launcher

~~~text
Given:
  Job has a step waiting on a test signal.
When:
  Async launcher receives run(job, params).
Then:
  run(...) returns a JobExecution with an assigned ID.
  JobExecution immediately on return is not necessarily COMPLETED.
  After releasing the signal, monitoring observes terminal status.
~~~

Test executor rejection/queue full, early process shutdown, and non-terminal executions remaining in `JobRepository`. Do not assert `STARTING` on every async run, as thread-pool scheduling timing varies.

### 18.4. Testing Synchronous Launcher + Process Exit

A CronJob runner must map:

- `BatchStatus.COMPLETED` and passing business exit gate → process exit code 0.
- `FAILED` / failed publish gate → non-zero process exit code.
- `STOPPED` or unconfirmed state → must not report success.
- `JobLauncher` exception before execution → log/alert and non-zero exit code.

Tests must wait until the job is **truly terminal**, not merely until `run(...)` returns on an async launcher.

### 18.5. Testing Restarts and JobParameters

| Scenario | Expectation |
| --- | --- |
| First launch for date/snapshot | Creates valid `JobInstance`/`JobExecution` |
| Duplicate trigger while instance runs | Does not spawn duplicate logical work |
| Duplicate trigger after `COMPLETED` | Does not rerun as a new `JobInstance` outside policy |
| `FAILED` execution with approved restart | New execution belongs to **the same `JobInstance`** |
| Historical backfill | Uses exact historical `businessDate`/`sourceVersion` |
| Snapshot changes for same `businessDate` | Blocked or creates a versioned run per explicit policy |
| New `JobExecutionId` after restart | Partition names and business operation keys remain stable |
| Worker partition already `COMPLETED` | Does not rerun when restart policy preserves completed work |
| Manager reply timeout | Never assumes worker did not commit |
| Manager pod killed | Runbook detects unfinished workers/metadata |
| Old worker stays active after failover | Claim/fencing/idempotency prevent duplicate effects |
| Remote broker redelivery | Request correlation and business output stay safe |
| `JobRepository` outage | Does not create off-repository `JobInstance` via unsafe workarounds |
| DB pool shortage / partner 429 | Backpressure and alerts, never blindly enlarging launch pool |

### 18.6. Testing Partition Concurrency and Datasets

With 4–8 partitions over a fixed input manifest:

- Verify partition ranges/files/tenants **never overlap** unintentionally.
- Verify the union of partition inputs matches the source snapshot.
- Confirm workers maintain separate `StepExecution` and `ExecutionContext` entries.
- Fail one worker, restart, and verify logical partition names/input versions are preserved.
- Verify business outputs are not duplicated on chunk/request replay.
- Once terminal, reconcile read/write/skip counts along with **unique business keys**, not counters alone.

## 19. Runbook: Job Triggered Twice or Incomplete

1. **Identify the business period:** job name, `businessDate`, `sourceVersion`, tenant group, and identifying parameters.
2. **Query `JobRepository`:** How many `JobInstance`s exist for this logical work? What statuses do their `JobExecution`s hold?
3. **Trace trigger sources:** Which `@Scheduled` pod, CronJob, Quartz trigger, API call, or manual launch submitted requests?
4. **Distinguish duplicate from restart:** Did triggers share identifying parameters, or was a fresh `run.id`/timestamp generated?
5. **Inspect manager:** Did `JobExecution` actually start, and which partition plan was dispatched?
6. **Inspect workers:** `StepExecution` statuses, heartbeats, in-flight tasks, broker redeliveries, and reply correlation.
7. **Assess side effects:** Business ledger/unique operation keys, output snapshots, transactions, and any external APIs in `UNKNOWN` state.
8. **Halt further dispatch if needed:** Suppress duplicate scheduler triggers, keep input seal intact; avoid uncontrolled worker kills.
9. **Fix dependencies:** `JobRepository`, broker, DB pool, downstream APIs, config versions, and schemas.
10. **Recover properly:** Stop/restart via supported APIs/tools after verifying old state—never mint an identifying UUID to dodge errors.
11. **Reconcile before publishing:** Every source key has a valid outcome, no double effects, and no lost/ignored quarantine records.
12. **Prevent recurrence:** Fix scheduler leader/concurrency policy and add tests for simultaneous launches, restarts, async rejections, redelivery, and backfill.

### Things You Must Never Do

- Have each worker call `JobLauncher.run(...)` with its own identifying timestamp to "mark a partition".
- Use `JobExplorer.findRunningJobExecutions(...)` as the sole distributed lock.
- Treat an async launcher return as `COMPLETED`.
- Increase the launch executor pool to compensate for database lock contention.
- Open a new `JobInstance` after a timeout without checking prior request metadata.
- Manually update `BATCH_JOB_EXECUTION` to `COMPLETED` to make dashboards look green.
- Re-send payments or ledger entries under a new operation ID on restart.

## 20. Choosing an Architecture by Context

| Context | Typical Suitable Launch Pattern | Notes |
| --- | --- | --- |
| Small standalone batch in one container | External scheduler + synchronous launcher | Process exit code reflects terminal job state |
| Web/API accepting launch requests | Async launcher + execution ID + monitor | Authorization, rate limits, no premature success |
| Multiple app replicas with schedules | Single scheduler leader or clustered scheduling | Repository and idempotency still required |
| Local partitions in one JVM | Single manager `JobExecution` + local partition handler | Partition executor ≠ launcher executor |
| Workers across multiple pods/JVMs | Single manager launch + remote partitioning/messaging | Shared metadata, correlation, worker liveness |
| Manager reads/chunks, workers process remotely | Single manager launch + remote chunking | Broker redelivery and per-item idempotency |
| Periods supporting backfill | Stable `businessDate`/`sourceVersion` + run registry | Never use random identifying run IDs for replay |
| External effects may be uncertain | Durable intent/outbox/reconciliation | Stop/restart only with evidence-backed outcomes |

### Quick Selection Rule

**One logical input snapshot → one `JobInstance`.** The scheduler may emit multiple triggers, the job may have multiple `JobExecution`s across restarts, and the manager may orchestrate many worker `StepExecution`s. **Never confuse these three identity levels.**

## 21. Case Study Exercise

A system processes 12 million records nightly using Spring Batch remote partitioning. Three application pods all enable `@Scheduled(cron="0 0 1 * * *")`, with `JobLauncher` backed by an async thread pool. Each launch adds `run.id=System.currentTimeMillis()` as an **identifying parameter**. The manager splits 16 partitions, and workers write to a different database from `JobRepository` while publishing Kafka events directly inside the writer.

At 01:00:

- All three pods fire triggers for the same `businessDate`.
- The scheduler sees `JobLauncher.run(...)` return quickly and logs "Import completed".
- Multiple `JobInstance`s process the exact same source snapshot simultaneously.
- A manager dies after workers committed data but before receiving replies.
- An operator restarts using a new `run.id`; the target database ends up with duplicate rows and downstream receives duplicate events.

**Questions:**

1. Why could multiple `JobInstance`s be created even though the data is for the same period?
2. Why does `JobLauncher.run(...)` returning quickly not prove the job completed?
3. How should identifying `JobParameters` and source snapshot registration be designed?
4. How should the three pods coordinate scheduling? Why is simply adding `if (no active jobs)` insufficient?
5. What metadata must the manager and remote workers share?
6. After the manager crashes, can you assume workers did not commit? Why or why not?
7. How must the writer/Kafka path be changed to prevent duplicate effects?
8. When restarting the period properly, which `JobInstance`/`JobExecution` should you operate on?
9. Which alerts and tests would you add to catch these failures before production?

**Answer guidance:** Every identifying timestamp creates a new `JobInstance`, preventing the repository from recognizing the same logical input. Use `businessDate` and a sealed `sourceVersion` as stable identity, and use cluster/leader scheduling to curb duplicate triggers while keeping `JobRepository` and business idempotency. An async launcher only confirms execution creation/dispatch; monitor terminal status. The manager creates worker `StepExecution`/`ExecutionContext`s rather than calling `JobLauncher` per worker. Timeouts/lost replies can occur after commit; enforce unique business operation keys, outbox/inbox or provider idempotency, and reconcile before restarting. Restart the same `JobInstance` per policy without minting a new run ID. Test multi-replica launches, async states, executor rejection, partition redelivery, manager crashes, broker duplicates, and business reconciliation.

## References

- [Spring Batch Reference — Running a Job](https://docs.spring.io/spring-batch/reference/job/running.html): `JobLauncher`, `JobParameters`, and running jobs.
- [Spring Batch Reference — Job Parameters](https://docs.spring.io/spring-batch/reference/job/running.html#jobparameters): identifying parameters and `JobInstance`.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): repository and transactions when creating executions.
- [Spring Batch Reference — JobOperator](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): related operational/metadata capabilities.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote processing.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking, remote partitioning, and middleware.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, completed steps, and restart.
- [Spring Batch API — TaskExecutorJobLauncher](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/support/TaskExecutorJobLauncher.html): launcher with executor.
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Scheduled`, cron, and `TaskExecutor`.
- [Kubernetes Documentation — CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): timezone, `concurrencyPolicy`, missed schedules, and job retries.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction scopes and commit boundaries.

> **Key Takeaway:** **The scheduler triggers the logical job; `JobLauncher` creates the `JobExecution`; the manager step coordinates workers.** A `JobInstance` must have **stable identifying parameters per period/snapshot**, an async launcher only reports **launch accepted**, and multiple replicas must coordinate triggers without bypassing `JobRepository` guardrails. For distributed workloads, restarts and broker redelivery can still replay items: rely on **accurate checkpoints, business idempotency, reconciliation, and full observability** instead of minting new `JobInstance`s to dodge errors.
