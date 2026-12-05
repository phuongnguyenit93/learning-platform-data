# JobOperator and Runtime Control in Spring Batch

> **Chapter:** Scheduling  
> **Goal:** Use `JobOperator` to launch, observe, request stops, restart, and mark batch jobs as abandoned in a **controlled** manner. Know how to distinguish `JobInstance` from `JobExecution`, understand runtime statuses, build safe scheduler/API orchestration layers for high-volume workloads, multiple threads, partitions, and remote workers; practice handling hung jobs, duplicate schedules, lost connections, and checkpoint-based recovery. This lesson uses **Spring Batch 5.2.x**, Java 17, and a JDBC JobRepository infrastructure.

## 1. Why Does a Batch System Need Runtime Control?

An ETL application processes 30 million rows every night. The scheduler issues a launch command at 02:15, some partitions run for hours, downstream APIs may temporarily overload, and operations teams need to answer:

- Which jobs are currently running? Which `JobExecution` and `StepExecution` instances are holding resources?
- Can we **request a stop** on a job before it overloads the DB?
- When a job is `FAILED` or `STOPPED`, how do we **restart from a checkpoint** instead of re-ingesting from scratch?
- Once a job is `COMPLETED`, how do we create a new run for the next day?
- If a worker JVM dies while metadata still shows `STARTED`, how can we safely recover?
- If the scheduler runs on three pods, how do we prevent launching the same day three times?
- How do we expose an operations API without letting users arbitrarily edit `BATCH_JOB_EXECUTION`?

`JobLauncher` fits programmatic job launches, but does not bundle all operational controls. `JobExplorer` is built for **reading** metadata. Spring Batch provides **`JobOperator`** to unify common operational actions: `start`, `restart`, `stop`, `abandon`, `startNextInstance`, and querying executions.

**Core idea:** `JobOperator` is the **control plane** of Spring Batch—not a distributed scheduler, not an instant thread-kill mechanism, and not a substitute for worker transactions, idempotency, or checkpoints.

## 2. Architecture: Scheduler Triggers, JobOperator Coordinates

```mermaid
flowchart TD
    CRON["Cron / Quartz / Airflow / Enterprise scheduler"] --> ADAPTER["Batch control service<br/>RBAC + audit + validation"]
    ADMIN["Operator / Admin API"] --> ADAPTER
    ADAPTER --> OP["JobOperator<br/>Spring Batch 5.2"]
    OP --> REG["JobRegistry<br/>look up Job definition"]
    OP --> LAUNCH["JobLauncher<br/>create JobExecution + execute"]
    OP --> EXP["JobExplorer<br/>read metadata"]
    OP --> REPO["JobRepository<br/>metadata + state"]
    LAUNCH --> JOB["Job / Step / Worker"]
    JOB --> REPO
    JOB --> DB[("Business DB / files / queues")]
    REPO --> META[("BATCH_JOB_INSTANCE<br/>BATCH_JOB_EXECUTION<br/>BATCH_STEP_EXECUTION<br/>ExecutionContext")]
    EXP --> META
```

In Spring Batch 5.2:

- **`JobOperator`:** Operational and lookup API. The standard implementation is `SimpleJobOperator`.
- **`JobRegistry`:** Looks up `Job` definitions by name, separate from execution tables. A job with metadata in the DB whose definition is no longer registered may **fail to restart**.
- **`JobLauncher`:** Creates/starts an execution; can use a synchronous or asynchronous executor.
- **`JobRepository`:** Stores `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, statuses/counters/checkpoints.
- **`JobExplorer`:** Reads domain metadata objects for monitoring without modifying snapshots.
- **Scheduler:** Decides *when* to issue requests; Spring Batch does not provide cron scheduling merely by registering `JobOperator`.

An HTTP request accepted by the API **does not mean** the job has finished processing. Likewise, `stop()` returning `true` only indicates **the stop signal was sent**, not that workers have already stopped.

## 3. Distinguishing Job, JobInstance, JobExecution, and StepExecution

This is the most critical foundation before invoking operational methods.

| Object | Meaning | Changes on Restart? |
| --- | --- | --- |
| **`Job`** | Processing workflow definition, e.g., `dailySettlementJob` | Code/config may change across deploys; compatibility must be managed |
| **`JobInstance`** | A logical unit of work, identified by **job name + identifying JobParameters** | **No**, when restarting the exact same logical job |
| **`JobExecution`** | A single execution attempt of a JobInstance | **Yes**; a valid restart creates a new `JobExecution ID` |
| **`StepExecution`** | A single execution of a step/partition | Can differ across runs or retries/restarts |
| **`ExecutionContext`** | Checkpoint/state used for job/step restart | Updated and reused by the framework across the lifecycle |

Example:

```text
Job name: dailySettlementJob
Identifying params:
    businessDate = 2026-11-25
    inputSnapshot = settlement-2026-11-25-v1

JobInstance ID 501
    JobExecution ID 9001 → STARTED → FAILED
    JobExecution ID 9002 → STARTED → STOPPED
    JobExecution ID 9003 → STARTED → COMPLETED

Next day or snapshot with a different identity:
JobInstance ID 502
    JobExecution ID 9004 → STARTED → COMPLETED
```

The IDs are illustrative. When valid, `restart(9001)` creates a **new** execution for **the same `JobInstance 501`**, rather than mutating `JobExecution 9001` into "running again". Once `JobInstance 501` is `COMPLETED`, attempting to restart is normally rejected.

### Identifying JobParameters: Do Not Accidentally Create New Work

Passing `run.id=System.currentTimeMillis()` or a new UUID **on every attempt** turns the same input into a **new JobInstance**, causing the job to re-ingest all data from the start instead of restarting.

Conversely, using **the exact same identifying parameters for two different data days** causes the second run to be treated as a duplicate logical job.

**Recommendation:** For EOD schedules, use `businessDate` and an immutable `inputSnapshot` or manifest identifier as the business identity. Parameters like `requestedBy` or `traceId` should be non-identifying as long as they do not affect logical identity and policy rules agree.

## 4. Core JobOperator API Reference in Spring Batch 5.2

The `org.springframework.batch.core.launch.JobOperator` interface in Spring Batch **5.2.x** provides:

| API | Input | Output | Meaning |
| --- | --- | --- | --- |
| `start(String, Properties)` | Job name + parameters | `Long` execution ID | Starts a **new JobInstance** based on identifying parameters |
| `restart(long)` | Failed/stopped **JobExecution ID** | New `Long` execution ID | Restarts **the same JobInstance** if permitted |
| `stop(long)` | Running JobExecution ID | `boolean` | Sends a **stop request**, does not wait for full shutdown |
| `abandon(long)` | JobExecution ID verified not running | `JobExecution` | Marks `ABANDONED`; not an instant stop |
| `startNextInstance(String)` | Job name | `Long` execution ID | Creates a new instance via `JobParametersIncrementer` |
| `getJobNames()` | — | `Set<String>` | Registered jobs available for control |
| `getRunningExecutions(String)` | Job name | `Set<Long>` | IDs of executions currently marked running by the repository |
| `getJobInstances(String,int,int)` | Job name, offset, count | `List<Long>` | Paginated history of JobInstance IDs |
| `getExecutions(long)` | **JobInstance ID** | `List<Long>` | History of JobExecution IDs for an instance |
| `getParameters(long)` | JobExecution ID | `String` | Text representation of JobParameters |
| `getSummary(long)` | JobExecution ID | `String` | Human-readable summary of execution status |
| `getStepExecutionSummaries(long)` | JobExecution ID | `Map<Long,String>` | Summaries of step executions |

**Two ID types that are easy to confuse:** `getExecutions(instanceId)` takes a **JobInstance ID**, whereas `getSummary(executionId)`, `stop(executionId)`, and `restart(executionId)` take a **JobExecution ID**.

`getSummary`/`getParameters` return **human-readable display strings**, not a guaranteed stable JSON schema for machine parsing. To build structured APIs, use `JobExplorer` and map into dedicated DTOs.

### Distinguishing start, restart, and startNextInstance

| Operator Intent | Operation | Characteristics |
| --- | --- | --- |
| Run an unexecuted date/snapshot | `start(jobName, parameters)` | Creates a logical instance per identifying params |
| Recover a `FAILED` or `STOPPED` job | `restart(executionId)` | Preserves identity and checkpoints |
| Create a **new** sequential run | `startNextInstance(jobName)` | Requires an incrementer; **not** a restart |
| Gracefully stop a running execution | `stop(executionId)` | Reaching stopped state is asynchronous |
| Disallow recovery of a confirmed dead execution | `abandon(executionId)` | Consequential decision; requires audit/approval |

**Do not** use `startNextInstance` to "bypass" `JobInstanceAlreadyCompleteException` and reprocess the same data without evaluating business impact.

## 5. Runtime States: STARTED vs. STOPPING and STOPPED

A simplified lifecycle:

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> STARTED
    STARTED --> COMPLETED: all steps finish
    STARTED --> FAILED: unrecoverable error
    STARTED --> STOPPING: stop accepted
    STOPPING --> STOPPED: framework reaches stop point
    STARTING --> FAILED: launch / startup error
    STOPPED --> [*]: restartable if valid
    FAILED --> [*]: restartable if valid
    COMPLETED --> [*]: cannot restart same instance
```

Beyond the main states, `ABANDONED` and `UNKNOWN` require special care. This diagram shows common paths and **does not depict every state transition or error path** the framework may encounter.

| BatchStatus | Operational Interpretation | Typical Action |
| --- | --- | --- |
| `STARTING` | Execution created, startup beginning | Monitor launch |
| `STARTED` | Framework considers execution active | Monitor, may request stop |
| `STOPPING` | Stop requested, not yet confirmed stopped | Poll and wait for checkpoint/step completion |
| `STOPPED` | Gracefully stopped, metadata updated | Evaluate for restart |
| `FAILED` | Failed | Investigate, fix root cause, restart if safe |
| `COMPLETED` | Job completed workflow | Run business quality reconciliation before publish |
| `ABANDONED` | Intentionally abandoned execution | Do not normally restart this execution |
| `UNKNOWN` | Unclear/unreliable state | Reconcile; do not blindly restart |

**`ExitStatus` differs from `BatchStatus`.** A job may emit a custom exit code for a scheduler to inspect, but never assume every "OK" exit code equals `BatchStatus.COMPLETED` or that every StepExecution shares the JobExecution's status.

### State Finality

A database status is a **snapshot at read time**. It cannot prove the corresponding JVM process is still alive. If a worker is killed with `kill -9`, `JobRepository` may still show `STARTED` while the actual process is dead.

Do not rely on an unchanged `LAST_UPDATED` timestamp alone as decisive proof that "the worker is dead": a step might be executing a long custom tasklet or a hanging HTTP call that has not returned to a checkpoint. Combine process/lease/orchestrator evidence with business side effects.

## 6. Configuring JobOperator Infrastructure in Spring Batch 5.2

When using Spring Batch 5.2 with `@EnableBatchProcessing`, the base infrastructure can provide these beans:

```text
jobRepository
jobExplorer
jobRegistry
jobOperator
jobLauncher
stepScope / jobScope
```

A minimal configuration illustrating where job definitions live:

```java
package com.example.batch.scheduling;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableBatchProcessing
public class BatchJobsConfig {

    @Bean
    Job dailySettlementJob(
            JobRepository repository,
            Step settleInvoicesStep) {

        return new JobBuilder("dailySettlementJob", repository)
                .start(settleInvoicesStep)
                .build();
    }
}
```

The `settleInvoicesStep` bean is supplied by the application; it requires a `DataSource`, `PlatformTransactionManager`, JobRepository DB schema, and reader/processor/writer components. This is **not** a runnable project without those pieces.

**Spring Boot note:** If the application relies on Spring Boot's Batch auto-configuration, adding `@EnableBatchProcessing` arbitrarily can alter or cause Boot to back off part of its auto-configuration. Pick **one clear infrastructure setup** matching your project's Spring Boot/Spring Batch version instead of copying annotations onto every class.

### Role of JobRegistry

`JobOperator.start("dailySettlementJob", ...)` relies on the job name and `JobRegistry` to locate the `Job` bean. If metadata exists in the DB but the job definition was renamed or removed from the deployment, `restart(executionId)` may throw `NoSuchJobException`.

Starting in Spring Batch 5.2, `JobRegistrySmartInitializingSingleton` is recommended over the deprecated `JobRegistryBeanPostProcessor` for registering singleton jobs. Verify registration in multi-context applications; calling **`getJobNames()`** is a useful preflight check.

`JobRegistry` is a **definition** registry, not a distributed lock or source of truth for runtime status.

## 7. Example: JobOperator.start with Properties and Identifying Parameters

`JobOperator.start(String, Properties)` accepts parameters via `Properties`, which are converted into `JobParameters` by the configured converter. With Spring Batch 5.2's default converter, the typical format is:

```text
parameterName=value,fully.qualified.JavaType,identifying
```

Example: `businessDate=2026-11-25,java.time.LocalDate,true`.

Service launching a specific snapshot:

```java
package com.example.batch.scheduling;

import java.time.LocalDate;
import java.util.Properties;

import org.springframework.batch.core.launch.JobOperator;
import org.springframework.stereotype.Service;

@Service
public class SettlementLaunchService {

    private static final String JOB_NAME = "dailySettlementJob";
    private final JobOperator jobOperator;

    public SettlementLaunchService(JobOperator jobOperator) {
        this.jobOperator = jobOperator;
    }

    public long startForSnapshot(
            LocalDate businessDate,
            String immutableSnapshotId,
            String requester) throws Exception {

        if (businessDate == null
                || immutableSnapshotId == null
                || !immutableSnapshotId.matches("[a-zA-Z0-9._-]{1,120}")) {
            throw new IllegalArgumentException(
                    "Missing date or invalid snapshot ID");
        }

        Properties p = new Properties();
        p.setProperty("businessDate",
                businessDate + ",java.time.LocalDate,true");
        p.setProperty("inputSnapshot",
                immutableSnapshotId + ",java.lang.String,true");
        p.setProperty("requestedBy",
                requester + ",java.lang.String,false");

        // start creates a new JobInstance according to the identifying params.
        return jobOperator.start(JOB_NAME, p);
    }
}
```

**Important assumptions:**

1. `businessDate` and `inputSnapshot` are **identifying**. The same two values mean the same logical job; do not generate random timestamps to bypass duplicate checks.
2. `requestedBy` is non-identifying and must not be used to distinguish a new batch run. `requester` should be validated/normalized before placing it into `Properties`; this snippet is simplified and does not escape every converter delimiter.
3. `inputSnapshot` must exist and remain **immutable** across execution and restarts. Passing a synthetic ID while the underlying file changes over time breaks reproducibility.
4. Passing string parameters through `Properties` depends on converter semantics; verify exact formatting in your real infrastructure if a custom `JobParametersConverter` is registered.
5. `start(...)` may throw `NoSuchJobException`, `JobInstanceAlreadyExistsException`, `JobParametersInvalidException`, or other runtime/DB exceptions. Never catch `Exception` and unconditionally mint a new `run.id` to retry.
6. `start(...)` returns the **JobExecution ID** of the launched attempt; it is **not proof that the job is COMPLETED**. With a synchronous `JobLauncher`, the call may block until the job finishes; with an async launcher, it may return as soon as the execution is accepted.
7. Never store passwords, API tokens, or sensitive secrets in `JobParameters`: they are persisted in metadata and exposed when operators call `getParameters`.

**If using `JobLauncher` directly**, you can build type-safe parameters via `JobParametersBuilder.addLocalDate(..., true)` and `addString(...)`. With `JobOperator.start(...)`, the 5.2 interface takes `Properties`; the two **do not share the same signature**.

## 8. Scheduling by Business Date, Not Arbitrary Clock Time

Spring `@Scheduled` is one way to issue launch commands. For EOD jobs, a 02:15 schedule on day N typically processes **businessDate N−1**, using an agreed business timezone.

```java
package com.example.batch.scheduling;

import java.time.LocalDate;
import java.time.ZoneId;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class SettlementSchedule {

    private static final Logger log =
            LoggerFactory.getLogger(SettlementSchedule.class);

    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    private final SettlementLaunchService launcher;
    private final ImmutableManifestService manifestService;

    public SettlementSchedule(
            SettlementLaunchService launcher,
            ImmutableManifestService manifestService) {
        this.launcher = launcher;
        this.manifestService = manifestService;
    }

    @Scheduled(cron = "0 15 2 * * *", zone = "Asia/Ho_Chi_Minh")
    public void schedulePreviousBusinessDay() {
        LocalDate businessDate =
                LocalDate.now(BUSINESS_ZONE).minusDays(1);

        // Business service guarantees the snapshot is ready,
        // checksum/manifest is immutable, and it remains queryable across restarts.
        String snapshotId =
                manifestService.requirePublishedSnapshot(businessDate);

        try {
            long executionId = launcher.startForSnapshot(
                    businessDate, snapshotId, "nightly-scheduler");

            log.info("Scheduled dailySettlementJob businessDate={} " +
                            "snapshot={} executionId={}",
                    businessDate, snapshotId, executionId);
        } catch (Exception ex) {
            // Production: distinguish duplicates vs. infrastructure errors,
            // write audit logs and emit alerts; never silently swallow.
            log.error("Cannot launch dailySettlementJob for " +
                            "businessDate={} snapshot={}",
                    businessDate, snapshotId, ex);
            throw new IllegalStateException("Scheduled launch failed", ex);
        }
    }

    // Illustrative interface: implement with a real manifest service.
    public interface ImmutableManifestService {
        String requirePublishedSnapshot(LocalDate businessDate);
    }
}
```

This snippet requires `@EnableScheduling` in the corresponding application configuration if scheduling is not yet enabled; `ImmutableManifestService` is an illustrative contract. Furthermore:

- Spring's **6-field cron**: second, minute, hour, day-of-month, month, day-of-week.
- `zone="Asia/Ho_Chi_Minh"` ties trigger firing to the business timezone. Multi-region or DST-observing systems need explicit policies for clock-shift days; never assume all timezones lack DST.
- If deployed across three pods with the same `@Scheduled`, **all three pods can fire**. `@Scheduled` by itself **does not provide distributed leader election**.
- The scheduler needs a strategy to **catch up on missed periods** after downtime. In-memory cron does not guarantee automatic catch-up; consider persistent Quartz, an enterprise scheduler, or a schedule-control ledger table.
- `requirePublishedSnapshot` can fail when upstream data is not ready; define a bounded retry policy **at the scheduling/orchestration layer** without generating a different snapshot ID for the same day.
- With a synchronous `JobLauncher`, `start` can block the scheduler thread. For long jobs, configure an async launcher or have the scheduler dispatch to a separate coordinator/queue.

**Do not use timezone-less `LocalDate.now()` as the business date** if consistency is required across servers with differing default timezones.

## 9. Avoiding Scheduler Overlap and Multi-JVM Duplicate Triggers

There are two kinds of "duplicates":

1. **Same JobInstance**: Two schedulers both try to run `dailySettlementJob` with the same `businessDate` and `inputSnapshot`.
2. **Two different JobInstances contending for shared resources**: Day N's job is still running when day N+1's schedule fires; both write to the same tables/services.

For case 1, a shared JDBC `JobRepository` with proper unique constraints and transaction isolation stops races creating the same logical instance. However, **never** treat `getRunningExecutions(...)` followed by `start(...)` as an atomic distributed lock:

```text
Pod A: getRunningExecutions(job) → empty
Pod B: getRunningExecutions(job) → empty
Pod A: start(params N)
Pod B: start(params N) → race / already exists / DB error
```

**Safer pattern:**

- Use a single authoritative schedule source or **leader/distributed lock** when only one scheduler should issue triggers.
- Use **deterministic** identifying parameters per period and snapshot so `JobRepository` arbitrates duplicate logical instances.
- Handle duplicate-launch/constraint exceptions as race outcomes to inspect/log, rather than minting new parameters to "force a job to run".
- If the scheduler might lose an ACK after starting, look up the **JobInstance by business parameters**/metadata before re-issuing.
- Enforce **max in-flight jobs** and workflow queues if different JobInstances must not run concurrently.
- If multiple instances must run in parallel, ensure partitions/business keys do not overlap and DB pools plus downstream rate limits have capacity.

### One businessDate Is Not Enough When the Input Snapshot Changes

If day N's data is corrected **after** a prior run `COMPLETED`, decide deliberately:

- Keep the old snapshot and never re-run the same business date;
- create a **version/correction** with an explicit identity;
- or build a dedicated adjustment/correction job.

Do not add a random `run.id` just to re-import an old date. That can duplicate outputs in target systems.

## 10. stop(executionId) Is a Stop Request, Not a Kill

`JobOperator.stop(long executionId)` sends a stop request to an execution considered running. Per the Spring Batch 5.2 Javadoc, **`true` only means the signal was successfully sent**, not that the job has stopped.

```mermaid
sequenceDiagram
    participant O as Operator / Admin
    participant J as JobOperator
    participant R as JobRepository
    participant W as Running Job/Step
    O->>J: stop(jobExecutionId)
    J->>R: Write STOPPING signal
    J-->>O: true (stop requested)
    Note over O,W: Job may still be processing a chunk / external call
    W->>R: Framework checks signal at safe points
    W->>W: Commit / rollback as appropriate
    W->>R: Persist STOPPED if stopped cleanly
    O->>R: Poll status
    R-->>O: STOPPING → STOPPED
```

### Stop Is Cooperative

Spring Batch cannot safely force arbitrary business code to halt instantaneously, especially when a worker is:

- Waiting on a long JDBC query or network timeout.
- Executing a long custom `Tasklet.execute` without returning control to the framework.
- Writing a large file or calling an external API without cancellation support.
- Running a remote worker that does not read the manager's stop signal.
- Inside a transaction that cannot be aborted arbitrarily without corrupting data.

The framework typically reacts when reaching lifecycle/chunk checkpoints. Thus `STOPPING` can take time. Never call `Thread.stop()` or kill a container simply because `stop()` returned `true` while `STOPPED` has not yet appeared.

### Operational Example

```java
import org.springframework.batch.core.launch.JobOperator;

boolean accepted = jobOperator.stop(9001L);
if (!accepted) {
    throw new IllegalStateException(
            "Stop request was not accepted for execution 9001");
}

// Then poll JobExplorer / getSummary to wait for STOPPED.
// Do not mark the stop as complete solely from boolean accepted.
```

Once `STOPPED`, restart only after reconciling data/side effects and checkpoints. A controlled stop **does not** roll back chunks committed earlier.

## 11. Polling Status with JobExplorer Instead of Parsing Strings

`JobOperator.getSummary(id)` returns a `String`, handy for CLIs and simple dashboards:

```java
String summary = jobOperator.getSummary(9001L);
Map<Long, String> steps =
        jobOperator.getStepExecutionSummaries(9001L);
```

However, HTTP APIs serving clients should return strongly typed DTOs. `JobExplorer` exposes `JobExecution` domain objects:

```java
package com.example.batch.scheduling;

import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Service;

@Service
public class ExecutionStatusService {

    private final JobExplorer jobExplorer;

    public ExecutionStatusService(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public record ExecutionStatus(
            long executionId,
            long instanceId,
            String jobName,
            BatchStatus status,
            String exitCode,
            String exitDescription) {
    }

    public ExecutionStatus get(long executionId) {
        JobExecution e = jobExplorer.getJobExecution(executionId);

        if (e == null) {
            throw new IllegalArgumentException(
                    "Unknown jobExecutionId: " + executionId);
        }

        return new ExecutionStatus(
                e.getId(),
                e.getJobInstance().getId(),
                e.getJobInstance().getJobName(),
                e.getStatus(),
                e.getExitStatus().getExitCode(),
                e.getExitStatus().getExitDescription());
    }
}
```

`ExecutionStatus` is a **point-in-time snapshot**, not a real-time push stream. When exposing over REST:

- Do not return raw `exitDescription` if stack traces may contain tokens or PII.
- Standardize error mapping (`404` when ID does not exist, `409` for invalid state transitions).
- Enforce authorization by job/tenant/environment.
- Tune polling intervals so dashboards do not overload `JobRepository`.
- Never allow clients to mutate or write back a `JobExecution` read via `JobExplorer`.

### How to Poll Properly While Stopping

```text
POST /ops/batch/executions/9001/stop → 202 Accepted
GET  /ops/batch/executions/9001      → STOPPING
GET  /ops/batch/executions/9001      → STOPPING
GET  /ops/batch/executions/9001      → STOPPED
```

If stuck in `STOPPING`, raise an alert and inspect the worker; do not reflexively "clear status" or force `STOPPED`.

## 12. Restart: Creating a New JobExecution for the Same JobInstance

When an execution is `FAILED` or `STOPPED` and configuration allows restarts:

```java
long previousExecutionId = 9001L;

// Spring Batch creates a new JobExecution ID for the same JobInstance.
long newExecutionId =
        jobOperator.restart(previousExecutionId);
```

Typically:

- **JobInstance ID stays unchanged**, and identifying JobParameters stay unchanged.
- **JobExecution ID changes**.
- Already-completed steps can be skipped per flow/restart semantics; incomplete steps resume from their saved checkpoint.
- `ItemStream`/`ExecutionContext` must be designed to restore reader position accurately.
- Chunks/partitions committed before failure **are not rolled back by restart**.
- If the job is `COMPLETED`, calling restart is not the path to start a new run and may be rejected.
- If the job is marked non-restartable or metadata/job definition is incompatible, `JobRestartException` or another error may occur.

### Same JobInstance Does Not Mean Same Dataset If the Source Is Mutable

Counter-example: JobParameters only include `businessDate=2026-11-25`, while the reader opens `/latest/invoices.csv`. After a failure, a partner replaces that file. Restarting reads different data under the same logical instance, invalidating checkpoints.

Proper design requires an immutable `inputSnapshot`/checksum/manifest and stable partition keys.

### Do Not Use Restart to "Sweep Away" Business Errors

Before restarting, verify:

1. Is the root cause resolved (DB outage, schema migration, missing file)?
2. Are there unconfirmed external side effects outside the DB transaction?
3. Are reader checkpoints still valid against the snapshot?
4. Is the writer idempotent across replays after rollback or lost replies?
5. Is the new job definition compatible with old metadata/`ExecutionContext`?
6. Have all old workers definitely stopped?

**Restarting at the wrong moment** can leave two workers processing the same partition, or re-send already-executed payments or notifications.

## 13. startNextInstance and RunIdIncrementer: Completely Different from Restart

`JobOperator.startNextInstance(jobName)` uses the `JobParametersIncrementer` attached to the `Job` to build parameters for a **new JobInstance**.

Example:

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.launch.support.RunIdIncrementer;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;

@Bean
Job demoIncrementedJob(
        JobRepository repository, Step demoStep) {

    return new JobBuilder("demoIncrementedJob", repository)
            .incrementer(new RunIdIncrementer())
            .start(demoStep)
            .build();
}
```

Then:

```java
long firstOrNextExecutionId =
        jobOperator.startNextInstance("demoIncrementedJob");
```

Characteristics:

- `RunIdIncrementer` typically adds/increments `run.id` to produce distinct parameters.
- `startNextInstance` can still launch a **new JobInstance** even if the previous run `FAILED`; it is **not** recovery from an old checkpoint.
- For data keyed by business date, an arbitrary incrementer can reprocess the exact same input from the beginning—a major risk for non-idempotent writers.
- Creating distinct instances **does not** prevent those instances from running concurrently or contending on the DB.
- If multiple schedulers call `startNextInstance` concurrently, races on the next parameter set can occur; use leader/coordination and handle exceptions.

**Rule of thumb:** `restart` recovers **old work**; `startNextInstance` creates **new logical work**. If you need to "re-run day N with corrected data", define identity and a correction policy clearly before acting.

## 14. abandon: Abandoning an Execution Is Not Stopping a Worker

`JobOperator.abandon(jobExecutionId)` marks a `JobExecution` as `ABANDONED`. This operation carries serious operational consequences:

- Used when an execution is **no longer running**, and the organization decides not to restart it normally.
- Per the 5.2 Javadoc, calling `abandon` on an execution still **running** may throw `JobExecutionAlreadyRunningException`.
- `ABANDONED` is **not** the normal outcome of `stop`. It represents giving up on recovery, not successful termination.
- Do not treat `ABANDONED` like `FAILED`: `FAILED` can be restarted if the job permits; abandoned is not a valid restart target under the framework contract.
- `StepExecution` also has an abandoned state with special semantics in restart flows; never edit step status directly.

### Why Is Abandon Dangerous?

An operator sees a job `STARTED` two hours ago and assumes the process died. They manually alter metadata and call `abandon` while a worker on another host **is still writing data**. Consequences include:

- Metadata no longer reflects real progress.
- The old worker continues causing side effects after the control plane marked the execution abandoned.
- A new run generates duplicates or business-key conflicts.
- Operations loses context needed for recovery/reconciliation.

**Only call `abandon` after proving the execution is no longer running**, checking side effects, and following an authorized runbook. Never put an "abandon all STARTED jobs" button on a dashboard.

## 15. Job Stuck in STARTED After kill -9 or Node Loss: How to Handle

A particularly hazardous scenario:

```text
02:15 JobExecution 9001 STARTED
03:05 Worker JVM receives kill -9 or node dies
03:10 DB metadata still shows STARTED
03:15 Scheduler attempts restart
      → JobRepository still considers the JobInstance running
```

**The `STATUS` column alone never proves a worker is alive.** Core `JobRepository` is not a distributed process supervisor and does not infer "process died → execution FAILED".

Incident handling procedure:

1. **Verify process/lease:** Inspect pods/VMs/processes, orchestrator events, hostname/worker ID, rollout history, queue consumer sessions, and application-level heartbeats.
2. **Prevent split-brain:** Ensure the old worker cannot unexpectedly resume while a new job starts; use leases/fencing/ownership for remote workers.
3. **Reconcile side effects:** Inspect business DB, outbox, output files, message ACKs, DLQs, and transactions committed near the crash timestamp.
4. **Inspect checkpoints:** Read `JobExplorer`, `ExecutionContext`, `StepExecution` counters, and partition states.
5. **Decide recovery path:** If checkpoints are valid and restartable, transition metadata to a **restartable** state via a **supported/controlled** recovery procedure. If unrecoverable or intentionally skipped, consider `ABANDONED` per runbook.
6. **Record audit trail:** Who confirmed the worker died? With what evidence? How was business data reconciled?
7. **Test in staging:** Reproduce the same failure window and worker topology before applying emergency procedures.

### Spring Batch 5.2 JobOperator Limitations

`JobOperator` in **Spring Batch 5.2** provides `stop` and `abandon`, but **does not offer a `recover(JobExecution)` API as in newer versions**. `stop` is cooperative and cannot force a dead process to handle signals. `abandon` enforces a "not running" check and is not a command to turn any `STARTED` execution into `FAILED`.

Therefore **never promise "just call JobOperator.stop/restart to recover a stuck STARTED job"**. For crash-stuck metadata, follow a version-appropriate recovery runbook with proper permissions, backups, and state verification—never update `BATCH_JOB_EXECUTION.STATUS`/`VERSION` with ad-hoc SQL. Note that recovery APIs changed in Spring Batch 6; do not copy newer signatures back into a 5.2 project.

## 16. Runtime Control with Multi-Threaded Steps

In a multi-threaded step, multiple chunks of the same `StepExecution` run on a `TaskExecutor`. If an operator requests stop:

- Not all worker threads stop instantaneously.
- Chunks committed prior to the stop signal remain in the business DB.
- In-flight chunks may complete or roll back before the framework reacts.
- `StepExecution` remains step-level metadata; there is no separate `StepExecution` per thread.
- Shared reader/processor/writer beans must be thread-safe; `stop()` does not fix concurrency bugs.
- On restart, some items may be re-read depending on checkpoint and chunk commit ordering. Writers should be idempotent, especially when reader state cannot track out-of-order processing.

```mermaid
flowchart LR
    O["JobOperator.stop(executionId)"] --> R[("JobRepository<br/>STOPPING")]
    R -. "signal" .-> S["Multi-threaded Step"]
    S --> A["chunk A<br/>committed"]
    S --> B["chunk B<br/>in progress"]
    S --> C["chunk C<br/>queued in executor"]
    B --> D["Framework reaches checkpoint"]
    D --> F["STOPPED if stopped cleanly"]
```

Enforce **timeouts and executor observability**: queue depth, active threads, DB pool wait, chunk duration, and worker health. A `stop()` issued while a writer is blocked on a 5-minute HTTP timeout will not finish immediately.

## 17. Parallel Steps, Local Partitioning, and Remote Partitioning

### Parallel Steps

A job has multiple flows running in parallel. `JobOperator.stop(jobExecutionId)` targets **the job execution**, yet flows may operate in independent transactions. Overall status stabilizes only after the framework finishes/records each flow according to policy.

### Local Partitioning

Each partition owns its own `StepExecution` and commits independently. When the manager receives stop:

- Some partitions may already be `COMPLETED`.
- Active partitions must reach their worker stop/checkpoint boundaries.
- Restart requires stable partition names and input ranges/manifests.
- Never treat `stop()` as rolling back all partitions.

### Remote Partitioning

Manager and workers run in separate JVMs. `JobOperator` inspects the metadata repository; it **cannot control remote OS processes or kill remote workers**.

When manager/worker timeouts happen:

1. Verify whether old workers are still alive.
2. Prevent two workers from processing the same `StepExecution`/business range simultaneously.
3. Verify dispatcher/broker leases, fencing, deduplication, and transaction boundaries.
4. Only then move the job/partition into lifecycle-compliant recovery/restart.

Metadata `OptimisticLockingFailureException` often signals two updaters contending on the same `StepExecution`; never "fix" it by manually bumping `VERSION` or looping restarts.

## 18. Remote Chunking: Stop and Restart Do Not Prevent Duplicate Messages

Remote chunking involves a manager sending `ChunkRequest`s and workers processing and returning `ChunkResponse`s over middleware.

```mermaid
sequenceDiagram
    participant O as JobOperator
    participant M as Manager
    participant Q as Broker
    participant W as Remote Worker
    participant D as Business DB
    O->>M: Request STOP
    M->>Q: In-flight chunks may remain
    Q->>W: ChunkRequest #42
    W->>D: Write business data
    D-->>W: COMMIT
    Note over W: Reply lost before ACK
    Q->>W: Redelivery if transport permits
    W->>D: Idempotent replay
    D-->>W: No-op / verify same event
    Note over M: Stop/restart must reconcile<br/>in-flight replies and checkpoints
```

In this diagram, ACK/response order is conceptual; exact JMS/AMQP behavior depends on configuration.

**Limitations to remember:**

- `stop()` does not purge already-dispatched messages or halt the broker immediately.
- A worker may commit to the DB before the manager receives the reply, so restart/redelivery can reprocess the same items.
- `JobOperator` does not replace request correlation, reply timeouts, DLQs, redelivery backoff, or idempotency.
- Business unique keys/processed markers must rely on **stable event IDs**, not on `JobExecution ID` or `chunkSequence` that can change across restarts.
- If remote workers manage their own transactions, do not assume they share a transaction with the manager/`JobRepository`.
- If reliable stopping is required, implement cooperative shutdown/drain/cancellation in middleware and workers, not merely a status update at the manager.

**Exactly-once output does not appear automatically just because `JobOperator` supports stop and restart.**

## 19. Synchronous vs. Asynchronous JobLauncher: Impact on Operational APIs

`JobOperator` delegates execution startup to `JobLauncher`. In Spring Batch 5.2, `TaskExecutorJobLauncher` can use an appropriate `TaskExecutor` to launch jobs.

| Launcher Mode | Relative Behavior | Suitable For |
| --- | --- | --- |
| Synchronous | Caller waits until the job finishes | Small CLIs, tests, or short tasks |
| Asynchronous | Caller receives execution ID early; job runs on executor | HTTP control APIs or non-blocking schedulers |
| Remote orchestration | Caller delegates execution to another service/worker | Multi-JVM clusters needing transport/health/correlation |

**A controlled configuration skeleton** (only use if intentionally owning the `jobLauncher` bean instead of Boot/Spring Batch auto-configuration):

```java
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.launch.support.TaskExecutorJobLauncher;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class AsyncBatchLaunchConfig {

    @Bean
    ThreadPoolTaskExecutor batchLaunchExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("batch-job-launch-");
        return executor;
    }

    @Bean(name = "jobLauncher")
    JobLauncher jobLauncher(
            JobRepository repository,
            ThreadPoolTaskExecutor batchLaunchExecutor) throws Exception {

        TaskExecutorJobLauncher launcher =
                new TaskExecutorJobLauncher();
        launcher.setJobRepository(repository);
        launcher.setTaskExecutor(batchLaunchExecutor);
        launcher.afterPropertiesSet();
        return launcher;
    }
}
```

**Real-world configuration warnings:**

- Define `jobLauncher` manually only when you understand how `JobOperator` is wired; if the operator still references another launcher, adding this bean may **fail to make the API async**.
- Spring Boot and `@EnableBatchProcessing` may auto-create launchers; avoid duplicate beans and inspect auto-configuration conditions.
- `ThreadPoolTaskExecutor` has bounded queues and concurrency; define queue-full/rejection policies. Never implicitly run an unbounded executor in production.
- Returning an execution ID from `start(...)` **does not mean the job finished**; UIs must poll and handle terminal states.
- An HTTP endpoint returning `202 Accepted` should return the ID and status URL rather than holding the connection until the batch completes.
- An executor accepting a task **is not** a durability guarantee across multi-node deployments; `JobRepository` metadata, queues/schedulers, and restart/recovery must be engineered separately.

## 20. Building a Safe Admin API with RBAC and Audit

A job control endpoint holds high privilege: it can halt financial processing, launch new `JobInstance`s, or alter data via restarts. Never expose `JobOperator` directly to arbitrary callers.

Example REST endpoint **that only requests a stop**, without letting clients modify metadata directly:

```java
package com.example.batch.scheduling;

import java.util.Map;

import org.springframework.batch.core.launch.JobOperator;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/internal/batch")
public class BatchStopController {

    private final JobOperator operator;

    public BatchStopController(JobOperator operator) {
        this.operator = operator;
    }

    @PreAuthorize("hasAuthority('BATCH_STOP')")
    @PostMapping("/executions/{executionId}/stop")
    public ResponseEntity<Map<String, Object>> requestStop(
            @PathVariable long executionId) throws Exception {

        boolean accepted = operator.stop(executionId);

        return ResponseEntity.accepted().body(Map.of(
                "executionId", executionId,
                "stopRequested", accepted,
                "message", "Poll execution status; not yet STOPPED"));
    }
}
```

This pattern requires Spring Web + Spring Security, `@EnableMethodSecurity`, and real working authentication/authorization configuration. Production readiness also requires:

1. **RBAC scoped by environment/job/tenant:** `BATCH_STOP` is a baseline authority and does not replace object-level checks.
2. **Audit logging:** Record actor, timestamp, reason, execution ID, job name, previous status, request correlation, and outcome.
3. **Idempotent command handling:** Back-to-back stop calls can throw `JobExecutionNotRunningException`; map states cleanly rather than looping blindly.
4. **CSRF/transport protection:** TLS, internal network isolation, tokens, and CSRF protection depending on auth mechanism and browser exposure.
5. **Rate limiting:** Prevent rapid bursts of start/stop/restart from causing metadata contention.
6. **Separation of duties:** `abandon` permission typically requires stricter approval than `stop` or read-only status views.
7. **Safe responses:** Never expose stack traces, connection strings, or secrets from `JobParameters`/`ExitStatus`.
8. **Never use GET for state-changing commands:** Start/stop/restart require command semantics (typically `POST`) and auditing.

An `abandon` endpoint should enforce a workflow verifying process death, reconciliation, and approval; **never** let clients call it based solely on a "stale" checkbox.

## 21. Common Runtime Control Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `NoSuchJobException` on start | Job name missing from `JobRegistry`/this deployment | Check `getJobNames()`, job registration/config |
| Metadata has job, but restart fails | Job definition renamed or removed | Restore compatible version/config before restarting |
| Starting same day is rejected | Identifying parameters match an existing instance | Determine whether to no-op, restart, or run a correction job |
| Every pod's scheduler submits a request | `@Scheduled` running on multiple instances | Leader/distributed lock + deterministic parameters |
| `startNextInstance` creates duplicate output | Incrementer creates new logical instance for same input | Never use to bypass restart; use business identity |
| `stop()` returns true, job stays STARTED/STOPPING | Cooperative stop, worker is blocked | Poll, inspect threads/DB, check timeouts and in-flight work |
| `restart` rejected as COMPLETE | Same JobInstance already completed | Create a new period with proper identity if business needs it |
| `restart` rejected as already running | Metadata `STARTED` or old worker still active | Verify processes and follow recovery runbook |
| `abandon` throws JobExecutionAlreadyRunningException | Execution still considered running | Do not force; verify state/ownership |
| Job stays STARTED after kill -9 | Repository unaware process died | Controlled recovery runbook; no blind SQL status edits |
| Dashboard misses jobs | Connected to wrong datasource/schema/table prefix | Verify `JobExplorer`/`JobRepository` share the same DB |
| `getSummary` parsing breaks after upgrade | Treating human-readable string as machine API | Use `JobExplorer` and typed DTOs |
| Async API job assumed completed by client | `202 Accepted` misinterpreted as final success | Poll terminal status + run quality gate |
| Restarted job reads a different file | Reader points to "latest" instead of snapshot | Immutable manifest, checksum, and input identity |
| Remote worker keeps writing after stop | Manager stop does not immediately cancel workers | Drain/lease/fencing/idempotency |
| `OptimisticLockingFailureException` when scaling | Two updaters/workers contend on `StepExecution` | Fix ownership; never manually bump `VERSION` |
| Job `COMPLETED` but output rows missing | Uncontrolled skips/retries or missing quality gate | Reconcile business rows, skip quotas, checksums |
| Slow metadata DB with many polling dashboards | Excessive polling or undersized connection pool | Tune poll intervals, caching/sampling, indexes, pool sizing |
| Job skipped on missed schedule day | Cron scheduler does not catch up missed triggers | Persistent scheduler + backfill controller |

## 22. Operations, SLOs, and System Observability

`JobOperator` works best alongside structured logs and metrics, not as a replacement for observability.

### Recommended Log Fields

```text
timestamp=2026-11-26T02:15:00+07:00
event=BATCH_START_REQUESTED
jobName=dailySettlementJob
businessDate=2026-11-25
inputSnapshot=settlement-2026-11-25-v1
jobInstanceId=501
jobExecutionId=9004
requestedBy=nightly-scheduler
result=ACCEPTED
```

Another example:

```text
event=BATCH_STOP_REQUESTED
jobExecutionId=9004
reason=downstream-overloaded
actor=oncall
statusBefore=STARTED
stopSignalAccepted=true
finalStatus=NOT_YET_CONFIRMED
```

Never log access tokens, passwords, raw account numbers, or sensitive payloads. In multi-tenant setups, enforce authorization before allowing operators to view `JobParameters`.

### Metrics to Monitor

| Metric | Purpose |
| --- | --- |
| `batch_job_active` per job | How many jobs are genuinely running |
| `batch_job_duration_seconds` | Runtime distribution (p50/p95/p99) |
| `batch_job_terminal_total` by status | Rates of COMPLETED/FAILED/STOPPED |
| `batch_job_stop_request_total` | Count of stop requests |
| `batch_job_stopping_duration_seconds` | How long stopping takes |
| `batch_job_restart_total` | Recovery frequency |
| `batch_step_skipped_total`, `rollbackCount` | Skipped records / rollback cost |
| `batch_partition_active`/failed | Worker/partition distribution |
| `db_pool_pending`, `db_lock_wait_seconds` | DB/metadata bottlenecks |
| `broker_redelivery_total`, `dlq_depth` | Remote chunking recovery health |
| `schedule_missed_period_total` | Scheduled periods unrun or incomplete |
| `business_reconciliation_mismatch_total` | Source-to-target output discrepancies |

**Never place high-cardinality IDs such as `jobExecutionId`, `stepExecutionId`, business event IDs, or `inputSnapshot` IDs in Prometheus metric labels.** Those belong in structured logs/traces; keep metric labels bounded to job name, step name, status, exception family, and environment.

### Critical Alerts

- Job `STARTED` longer than SLO while `LAST_UPDATED` stalls: *alert for investigation*, do not auto-kill.
- `STOPPING` stuck too long: inspect custom tasklets, HTTP timeouts, worker health.
- Consecutive `FAILED` runs across days or simultaneous failures across multiple partitions.
- Rising duplicate launch/restart attempts after scaling schedulers.
- A scheduled period has no `JobInstance` or lacks a business quality gate result.
- Job is `COMPLETED` yet reconciled row counts mismatch.

## 23. Runbook: Choosing the Right Action per Incident

| Scenario | Do | Do Not |
| --- | --- | --- |
| Need to stop running job to protect DB | `stop(id)`, poll STOPPING/STOPPED, inspect checkpoints | Immediate `kill -9` |
| Job `FAILED` due to resolved network/DB outage | Reconcile side effects, then `restart(failedExecutionId)` | `startNextInstance` to bypass metadata |
| Job `STOPPED` with immutable input | Restart same `JobInstance` once old workers stopped | Generate random `run.id` |
| Job `COMPLETED` and new data period arrives | `start(...)` with new `businessDate`/snapshot | Restart the completed instance |
| Need to reprocess same data to fix a bug | Design correction/reprocess with clear business identity | Create new `JobInstance` without output checks |
| Duplicate schedule firing on two pods | Fix leader/dedup, use identifying params | Rely solely on pre-checking `getRunningExecutions` |
| Stale `STARTED` after crash | Confirm dead process, audit, controlled recovery, reconcile | Arbitrarily hack `VERSION`/`STATUS` via SQL |
| Remote worker still in-flight when manager stops | Drain/ownership/fencing and idempotency | Assume `stop=true` halted every worker |
| Lost payment API response | Idempotency key + lookup/reconcile | Retry POST with a new ID |
| Execution confirmed dead and no longer want restart | Consider `abandon` with runbook/approval | Call `abandon` while still running |
| `UNKNOWN` metadata after DB incident | Back up, reconcile, investigate infrastructure | Manually set `COMPLETED` |
| Dashboard needs typed status | `JobExplorer` + DTO, bounded polling | Parse `getSummary` as a brittle protocol |

### Pre-Restart Checklist

1. Locate **JobInstance ID**, **JobExecution ID**, identifying parameters, and snapshot.
2. Verify old workers have stopped and no duplicate remote execution exists.
3. Confirm the failure root cause is fixed.
4. Read `StepExecution`/`ExecutionContext`; verify input manifest/checksum.
5. Inspect business outputs, committed side effects, outbox/DLQ, and potential duplicates.
6. Confirm the writer is idempotent with no uncontrolled payment/email side effects.
7. Invoke `JobOperator.restart(executionId)` on the eligible restartable execution.
8. Monitor the **new** execution ID through to terminal status.
9. Run quality gates and data reconciliation—do not stop at checking `COMPLETED`.
10. Record audit trail of the decision and operational lessons learned.

## 24. Hands-On Labs and Fault Injection

**Lab A — List and inspect.** Create two `Job` beans and inject `JobOperator`. Call `getJobNames()`, `getJobInstances(name, 0, 10)`, `getExecutions(instanceId)`, and `getSummary(executionId)`. Distinguish instance IDs from execution IDs and verify empty-state behavior.

**Lab B — Proper identity.** Run `dailySettlementJob` with fixed `businessDate` + `inputSnapshot`. Attempt a second `start` with identical identifying parameters and observe duplicate rejection; do not change `run.id`. Then run a new date with a new snapshot.

**Lab C — Restart.** Force a step to fail in a controlled way after a few chunks commit. Call `restart(failedExecutionId)`. Confirm `JobInstance ID` stays the same, `JobExecution ID` is new, and outputs contain no duplicates.

**Lab D — Cooperative stop.** Build a chunk step reading 1,000 items with a slow writer; call `stop(executionId)` mid-run. Record when the operator returns `true`, when status moves `STOPPING`/`STOPPED`, and how many chunks committed.

**Lab E — Blocked custom tasklet.** Create a tasklet performing a long-timeout HTTP call. Issue `stop` and measure response lag. Fix the tasklet with proper timeouts and stop checkpoints without using `Thread.stop()`.

**Lab F — Distinguishing startNextInstance.** Add `RunIdIncrementer` to a demo job. Compare `restart(failedId)` vs. `startNextInstance("demoIncrementedJob")` regarding `JobInstance ID`, `run.id`, and reprocessed data.

**Lab G — Multi-node scheduler.** Have two test schedulers try starting the same `businessDate/snapshot` in two JVMs sharing a JDBC `JobRepository`. Verify two `JobInstance`s with identical identifying params are never created; log the actual exception/response.

**Lab H — Overlapping periods.** Let day N run past day N+1's trigger time. Check for overlapping DB reads/writes; enforce max-concurrent jobs or a distributed lock per business rules.

**Lab I — Crash and stale STARTED.** Kill a worker process mid-step in a test environment. Observe how `JobRepository` can retain `STARTED`; build a runbook proving worker death and reconciling side effects. **Never run direct metadata SQL edits on production during exercises.**

**Lab J — Partitioning.** Create four partitions and stop the job mid-way. Record each partition's `StepExecution` status, restart, and verify only incomplete partitions re-run against the exact input snapshot.

**Lab K — Remote chunking.** Simulate a worker committing to the DB and crashing before reply/ACK; redeliver the message per broker policy. Verify writer idempotency and confirm `JobOperator` does not discard in-flight messages on its own.

**Lab L — API control.** Build status and stop endpoints with Spring Security RBAC. Verify users without `BATCH_STOP` receive `403`; stop returns `202 Accepted`, and clients must poll status to confirm the job stopped.

**Lab M — Unregistered JobRegistry entry.** Remove or rename a `Job` bean while retaining test metadata. Call `restart(id)` to observe the missing job definition error; resolve via compatible deployment/config.

**Lab N — Async launcher.** Run a 20-second job with synchronous vs. asynchronous launchers, measuring HTTP response latency, queue depth, status polling, and behavior when the executor rejects tasks.

**Lab O — Quality gate.** Run a job completing with rising `skipCount`. Reconcile total source rows, output rows, and quarantine counts; block publishing on SLA failure even when `BatchStatus.COMPLETED`.

### Pre-Production Checklist

- [ ] Clear understanding of `JobInstance` vs. `JobExecution` and identifying parameters.
- [ ] `JobOperator` shares the exact same DB/schema/`JobRegistry` as the target workers.
- [ ] Scheduler ownership/leader election or idempotent triggering in place for multi-pod deployments.
- [ ] Business date, timezone, manifest, and input snapshot defined consistently.
- [ ] Understand that `start`, `restart`, `startNextInstance`, `stop`, and `abandon` are not interchangeable.
- [ ] `stop()` only requests a stop; callers poll until terminal state.
- [ ] `abandon` is never used to kill processes; governed by runbook and approval.
- [ ] Crash-stale `STARTED` recovery path aligns with Spring Batch **5.2**.
- [ ] Workers/readers/writers guarantee thread safety, checkpoints, and idempotency.
- [ ] Remote workers, broker ACKs/replies, and partition ownership handled explicitly.
- [ ] Admin APIs enforce RBAC, auditing, rate limiting, and explicit status endpoints.
- [ ] Alerts configured for stuck `STARTING`/`STARTED`/`STOPPING` and missed schedules.
- [ ] Tested duplicate schedulers, retry/restart, kill/recover, and quality gates.

## 25. Official References

- [Spring Batch 5.2 — Advanced Meta-Data Usage: JobExplorer and JobOperator](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html)
- [Spring Batch 5.2.6 — JobOperator Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/launch/JobOperator.html)
- [Spring Batch 5.2.6 — SimpleJobOperator Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/launch/support/SimpleJobOperator.html)
- [Spring Batch 5.2 — Java Configuration](https://docs.spring.io/spring-batch/reference/5.2/job/java-config.html)
- [Spring Batch 5.2 — Running a Job](https://docs.spring.io/spring-batch/reference/5.2/job/running.html)
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration.html)
- [Spring Batch 5.2 — JobParametersBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/JobParametersBuilder.html)
- [Spring Framework — Annotation-based Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — TaskExecutor and ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-task-executor)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Batch 6 — JobOperator API for upgrade comparison](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/launch/JobOperator.html)

> **Version scope:** This lesson targets **Spring Batch 5.2.x** with `org.springframework.batch.core.launch.JobOperator`, `SimpleJobOperator`, and methods based on `long executionId` / `Properties`. Spring Batch 6 introduces significant API/lifecycle changes and additional recovery options: **do not copy `recover(...)` APIs or newer signatures into a 5.2 project**. The scheduler, REST, and launcher snippets are illustrative configuration fragments that must be integrated with your Spring Boot, database, job registry, security, and transaction manager setup. Do not assume a single `JobOperator` call equates to cluster-wide worker orchestration outside Spring Batch.

**Key Takeaway:** `JobOperator` provides the **runtime control** API for Spring Batch, but correctness depends on **JobInstance identity, JobExecution status, checkpoints, transactions, job registry, and idempotency**. `stop()` is a **cooperative** stop request, `restart()` creates a new execution for **the same instance**, `startNextInstance()` creates a **new instance**, and `abandon()` is a consequential abandonment decision. In multi-scheduler/multi-worker systems, combine access coordination, auditing, observability, evidence-based recovery, and post-action data reconciliation.
