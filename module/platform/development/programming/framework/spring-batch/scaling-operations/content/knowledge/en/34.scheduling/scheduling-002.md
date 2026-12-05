# Preventing Overlapping `JobExecution` Runs in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Identify the exact **unit that must not overlap**: the same `JobInstance`, the same `Job` name, the same business data range, or the same resource group.
- Distinguish `Job`, `JobInstance`, `JobExecution`, and the role of **identifying `JobParameters`** in Spring Batch's duplicate-launch prevention.
- Configure `@Scheduled` schedules with stable business parameters so two schedulers do not simultaneously create two executions for one instance.
- Recognize when a distributed lock or centralized coordinator is required to prevent **two different `JobInstance`s** from running at the same time.
- Design safely for multi-instance deployments, failure restarts, missed schedules, backfill, and high-volume workloads.

## 1. The Problem: A New Schedule Arrives Before the Old Job Finishes

Suppose a system imports one million orders every night, scheduled at **01:00 Vietnam time**. Normally the job finishes in 25 minutes; today database slowness stretches the run to 26 hours. At 01:00 the next day, the scheduler fires another import trigger. If both runs update the same summary table, read the same queue, write the same output file, or contend for DB resources, data can suffer duplicate writes, out-of-order updates, or severe lock contention.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, tuning multi-threaded steps, parallel steps, partitioning, or remote processing only makes sense when you control how many **top-level jobs** contend for resources. A job that already uses multiple internal workers can overload the system further if the scheduler launches a second job alongside it.

Two requirements often lumped together as "no overlapping runs" must be separated:

1. **Do not run two `JobExecution`s belonging to the same `JobInstance` concurrently.** Spring Batch enforces this via `JobRepository`, provided the job name, identifying parameters, and metadata store are configured consistently.
2. **Do not run two `JobExecution`s of the same business job concurrently, even across different `JobInstance`s.** This requires a broader coordination policy or lock, because Spring Batch does not forbid this by default.

In addition, some systems only need to block concurrent writes to **the same data slice** (such as a business date), while allowing independent dates to run in parallel. Therefore, write down the invariant before choosing a solution.

| Business Requirement | Logical Lock to Protect | Solution Approach |
| --- | --- | --- |
| Do not re-import `2026-11-25` while that date is already importing | `(jobName, businessDate)` | Stable identifying parameters + `JobRepository` |
| Only **one** active `dailyImportJob` run allowed system-wide | `dailyImportJob` | Distributed scheduler/lock held across execution lifetime |
| Different dates may run concurrently, but never the same tenant and date | `(jobName, tenantId, businessDate)` | Lock by business key + matching partition/instance |
| Differently named jobs share an exclusive summary table | `aggregate-table` or resource key | Lock by resource, not only by job name |

## 2. Understanding `JobInstance` and `JobExecution`

A `Job` is the processing definition; a `JobInstance` is a **logical run** of that job; a `JobExecution` is **an execution attempt** for that instance (initial run or restart).

```mermaid
flowchart TD
    J["Job: dailyImportJob"] --> I1["JobInstance: businessDate=2026-11-24"]
    J --> I2["JobInstance: businessDate=2026-11-25"]
    I1 --> E11["JobExecution #101: FAILED"]
    I1 --> E12["JobExecution #102: COMPLETED (restart)"]
    I2 --> E21["JobExecution #103: STARTED"]
```

With the same job name and **the same set of identifying parameters**, Spring Batch treats them as the same `JobInstance`. If the instance is running, another execution request is rejected with `JobExecutionAlreadyRunningException` (or a corresponding transaction-contention error). If the instance has already completed, re-running with the same parameters normally throws `JobInstanceAlreadyCompleteException`. If the instance failed and the job allows restart, a new `JobExecution` can be created **for the same old instance** once the prior execution is no longer running.

Example:

| Call | Identifying `JobParameters` | `JobInstance` | Can Overlap Occur? |
| --- | --- | --- | --- |
| A | `businessDate=2026-11-25` | Instance for day 25 | A starts |
| B, while A is running | `businessDate=2026-11-25` | **Same** instance as A | B is rejected if repository works properly |
| C, while A is running | `businessDate=2026-11-26` | Instance for day 26 | **Can run concurrently with A** |
| D, while A is running | `businessDate=2026-11-25, run.id=2` (both identifying) | Different instance from A | **Can run concurrently with A** |
| E, after A completes | `businessDate=2026-11-25` | Instance for day 25 | No new launch; instance is `COMPLETED` |

**Common trap:** adding `System.currentTimeMillis()`, `UUID`, a timestamp, or `run.id` **as an identifying parameter** on every scheduler trigger. Each request creates a new `JobInstance`, disabling **same-instance** duplicate prevention for runs that process the same data. `RunIdIncrementer` is useful when you intentionally want a new logical run; it is not an overlap-prevention mechanism.

If a `requestId` parameter is only for tracing, mark it **non-identifying**. However, all `JobParameter`s of a `JobInstance` must be interpreted consistently; do not alter values that affect read/write behavior across restarts.

### How Far Does `JobRepository` Protect You?

`JobRepository.createJobExecution(jobName, jobParameters)` is the execution creation and check point, coordinating transactions/metadata to block two concurrent executions of the same instance. Race protection depends on a **shared** repository, database constraints, and proper transaction isolation (the isolation level for *create* operations is part of `JobRepository` configuration).

Two deployments using **two separate `JobRepository` instances**, or separate in-memory/resourceless repositories, provide no cluster-wide synchronization. Safety also cannot be assumed with a custom repository that violates the transactional contract. In multi-replica deployments, use a single properly configured persistent repository and test race conditions against the real DB.

> "Querying whether an execution is running before calling `jobLauncher.run(...)`" does not replace the atomic check in `JobRepository`: two processes can both observe "none running" before both attempt to launch.

## 3. Three Layers of Overlap Control

```mermaid
flowchart TD
    A["Scheduler / API / manual run"] --> B{"Need job-wide or resource exclusivity?"}
    B -->|"Yes"| C["Centralized scheduler or distributed lock by resource key"]
    B -->|"No"| D["Build stable identifying parameters"]
    C --> D
    D --> E["JobLauncher → JobRepository"]
    E --> F{"Same JobInstance already running?"}
    F -->|"Yes"| G["Reject new launch"]
    F -->|"No"| H["Allow JobExecution if valid"]
    H --> I["Chunk / partition / remote worker"]
    I --> J["Commit, checkpoint, error handling, finish"]
```

- **Layer 1 – business identity:** define `businessDate`, `tenantId`, `windowId`, etc. properly so a scheduled run and a retry target the same logical job.
- **Layer 2 – repository and state:** use a persistent `JobRepository` so Spring Batch coordinates lifecycle, restarts, and detection of running executions for **the same instance**.
- **Layer 3 – scheduler/lock policy:** used when exclusivity is required **across different instances**, different job names, or shared resources; this is the system orchestration layer's responsibility.

Layer 3 **does not replace** Layer 2. When a scheduler or host crashes, a run may be re-triggered; Spring Batch still needs metadata and idempotent writers to recover data accurately.

## 4. Spring Batch 5.x Example: `@Scheduled` with Stable Business Date

Consider an application running `dailyImportJob` at 01:00 AM that always processes **the previous business day**. We use `businessDate` as an identifying parameter and **do not add a run ID that changes per invocation**.

Assume Spring Batch has configured a `Job` named `dailyImportJob` backed by a JDBC `JobRepository` shared across replicas. The example uses standard Spring Batch **5.x** APIs; for other versions, verify the exact packages/APIs for your release. `@EnableScheduling` can reside in a shared application configuration class.

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.JobParametersInvalidException;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.batch.core.repository.JobExecutionAlreadyRunningException;
import org.springframework.batch.core.repository.JobInstanceAlreadyCompleteException;
import org.springframework.batch.core.repository.JobRestartException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Configuration
@EnableScheduling
class BatchSchedulingConfiguration {
    @Bean
    Clock businessClock() {
        return Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
    }
}

@Component
class DailyImportScheduler {
    private static final Logger log =
            LoggerFactory.getLogger(DailyImportScheduler.class);

    private final JobLauncher jobLauncher;
    private final Job dailyImportJob;
    private final Clock businessClock;

    DailyImportScheduler(
            JobLauncher jobLauncher,
            @Qualifier("dailyImportJob") Job dailyImportJob,
            Clock businessClock) {
        this.jobLauncher = jobLauncher;
        this.dailyImportJob = dailyImportJob;
        this.businessClock = businessClock;
    }

    @Scheduled(cron = "0 0 1 * * *", zone = "Asia/Ho_Chi_Minh")
    public void launchYesterday() {
        // Example: running at 01:00 on the 26th loads the 25th.
        LocalDate businessDate = LocalDate.now(businessClock).minusDays(1);

        JobParameters params = new JobParametersBuilder()
                .addString("businessDate", businessDate.toString(), true)
                .toJobParameters();

        try {
            JobExecution execution = jobLauncher.run(dailyImportJob, params);
            log.info("dailyImportJob accepted: businessDate={}, executionId={}, status={}",
                    businessDate, execution.getId(), execution.getStatus());

        } catch (JobExecutionAlreadyRunningException e) {
            // Same JobInstance already has an active execution.
            log.info("Skip launch: {} is already running", businessDate);

        } catch (JobInstanceAlreadyCompleteException e) {
            // Same JobInstance already succeeded: do not create a duplicate.
            log.info("Skip launch: {} was already completed", businessDate);

        } catch (JobRestartException | JobParametersInvalidException e) {
            // Must alert/investigate: do not treat as success.
            throw new IllegalStateException(
                    "Cannot launch dailyImportJob for " + businessDate, e);
        }
    }
}
```

**What this example guarantees:** if two nodes both run the 01:00 schedule, both compute the same `businessDate`, use the same job name, same identifying parameters, and shared `JobRepository`, so the repository permits at most one active valid execution of **that `JobInstance`** at a time. This is stronger protection than an in-JVM `boolean running` flag.

**What this example does not guarantee:** if the job for the 25th runs past 01:00 on the 27th, the schedule on the 27th builds `businessDate=2026-11-26`, which is a different `JobInstance`. It **can still run concurrently** with the 25th's job. If the requirement is "at most one `dailyImportJob` active at any moment", you must use job-wide coordination/locking from Section 5.

### Synchronous vs. Asynchronous `JobLauncher`

Calling `jobLauncher.run(...)` may run **synchronously** or return while the execution is still running, depending on the `JobLauncher`/executor. If synchronous, the call returns only after the job finishes. If asynchronous, it can return almost immediately with status `STARTING` or `STARTED`.

Therefore, even if you use `@Scheduled(fixedDelay = ...)` or place a lock around `launchYesterday()`, **do not assume the lock is held for the entire job duration**. With an async `JobLauncher`, the scheduler method returns before chunks/partitions finish; the lock only covers *submitting the run request* and may be released prematurely.

If a lock must cover the entire job, use a coordination mechanism that binds the lock to **the real completion state of `JobExecution`**, or keep the job launch synchronous inside a lock with appropriate timeout/recovery handling. For lease-based distributed locks, renew the lease while the job runs and handle dead-owner or expired-lease scenarios.

### What About `@Scheduled` and the Default Thread Pool?

Spring `@Scheduled` defines **when a method is invoked**, not a distributed locking protocol. It can also be declared multiple times on the same method, and each replica runs its own scheduler. `fixedDelay` measures from when **the method returns**; if the method only submits an async job, it does not wait for actual processing to finish. Hence, never rely on `fixedDelay`, `synchronized`, `AtomicBoolean`, or a single-threaded scheduler as proof of cluster-wide overlap prevention.

## 5. When Any Two `JobInstance`s Must Not Run Concurrently

Suppose there are two instances:

```text
dailyImportJob(businessDate=2026-11-25) -> STARTED, running for 26 hours
dailyImportJob(businessDate=2026-11-26) -> new schedule is due
```

Spring Batch considers these **two distinct logical jobs**; even if they write to the same table, the repository has no reason to block day 26's instance. To allow only one active import, you need a policy for the second request: **skip**, **queue/wait**, **coalesce** (merge multiple triggers), or **reject for operator intervention**. Never assume "skip and forget" if the next day's data still must be imported.

### 5.1. Distributed Lock by `resource key`

A distributed lock can use key `dailyImportJob` or shared resource key `order-aggregate-table`. All launch paths (cron, API, manual run, backfill, and restart) must go through the same mechanism if a system-wide guarantee is needed.

Standard lifecycle:

1. Scheduler requests a lock with a deterministic key; **acquisition must be atomic** on shared infrastructure (e.g., JDBC/Redis/coordination service with suitable semantics).
2. If acquisition fails, apply the queue/skip policy and record the pending work request.
3. If acquired, launch the job and hold ownership **for the full actual lifetime** of the execution.
4. The owner renews the lease while the job runs; only when the execution finishes is the lock released using **the matching owner token**.
5. If the owner dies, reclaim the lock safely; verify and recover the old job's state appropriately before allowing a new worker to touch the same data.

Scheduling lock libraries (such as ShedLock backed by shared storage) can help, provided lock duration is configured for real job runtimes. **An expired lease does not mean the old worker has stopped writing.** For strict exclusivity, enforce *fencing* or ownership-version checks at the write target: an old worker that lost its lock must have its writes rejected even if the process is still alive. A stop/cancel protocol and data-state verification before takeover may also be required.

Running `SELECT ... WHERE status = 'STARTED'` followed by `INSERT lock` is unsafe without atomic constraints/transactions. Likewise, an in-memory map or `ReentrantLock` protects only one JVM, not two pods.

### 5.2. Using a Scheduler with Built-In Overlap Rules

| Tool | Helpful Mechanism | Limitations to Remember |
| --- | --- | --- |
| **Spring `@Scheduled`** | Lightweight, simple integration; suitable for issuing launch triggers | Not distributed/locked across replicas; schedule itself is unaware when async executions finish |
| **Quartz** | `@DisallowConcurrentExecution` blocks concurrent runs for **the same `JobDetail`/`JobKey`**; with clustered JDBC JobStore can coordinate multiple schedulers | Different `JobKey`s do not share a lock; if the Quartz job launches Batch asynchronously and returns, Quartz's lock ends early |
| **Kubernetes `CronJob`** | `concurrencyPolicy: Forbid` prevents two Kubernetes Jobs created by **the same CronJob** from running together | May skip due triggers; does not cover other CronJobs, manual API launches, or jobs run outside that CronJob |
| **Dedicated scheduler/queue** | Persists requests, caps concurrency, and catches up in order | Must define ack, retry, crash recovery, and single-owner guarantee per business key |
| **Custom DB/distributed lock** | Locks by job name or resource regardless of trigger source | Requires atomic acquire, lease/renewal, fencing, and monitoring; error-prone if rolled hastily |

For **Quartz**, the annotation below applies only to executions of **the same job key**, not across all `JobDetail`s sharing the class:

```java
import org.quartz.DisallowConcurrentExecution;
import org.quartz.Job;
import org.quartz.JobExecutionContext;
import org.quartz.JobExecutionException;

@DisallowConcurrentExecution
public class DailyImportQuartzJob implements Job {
    @Override
    public void execute(JobExecutionContext context)
            throws JobExecutionException {
        // Return only when the work Quartz is protecting has truly finished.
        // If this only submits an async JobLauncher and returns,
        // Quartz's non-concurrency guarantee does NOT last until the Batch job ends.
    }
}
```

For **Kubernetes CronJob**, the key YAML configuration is:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-import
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
            - name: batch
              image: registry.example.com/order-batch:1.0.0
              command: ["java", "-jar", "/app/batch.jar"]
              args: ["--spring.profiles.active=batch-once"]
```

This example assumes profile `batch-once` **executes exactly one Spring Batch run and then exits the process**; this behavior must be implemented by the application. Avoid running a long-lived `@Scheduled` scheduler inside a one-shot CronJob container. Kubernetes applies `Forbid` at the level of Kubernetes Jobs spawned by **a single CronJob**: if the previous Job is still running, the new trigger may be skipped. It does not prove a business operation is written only once; Kubernetes documentation also notes that workloads must be idempotent because the controller cannot guarantee exact-once Job creation in all failure scenarios.

Never use `Replace` just to "free a slot" without a safe worker-shutdown procedure: deleting or replacing a Kubernetes Job does not guarantee rollback of DB transactions or external side effects.

## 6. Race Condition: Why `findRunning...` Then `run()` Is Not Enough

This tempting pattern **does not guarantee atomicity**:

```java
// Anti-pattern illustration: do not use as an overlap lock.
if (jobExplorer.findRunningJobExecutions("dailyImportJob").isEmpty()) {
    jobLauncher.run(dailyImportJob, params);
}
```

Two replicas can call `findRunningJobExecutions(...)` simultaneously and both see an empty result:

```mermaid
sequenceDiagram
    participant A as Replica A
    participant B as Replica B
    participant R as Shared JobRepository
    A->>R: findRunningJobExecutions(name)
    B->>R: findRunningJobExecutions(name)
    R-->>A: Empty
    R-->>B: Empty
    A->>R: run(businessDate=25)
    B->>R: run(businessDate=26)
    R-->>A: Accepted
    R-->>B: Accepted (different instance)
```

Even if both replicas use the same `businessDate` and the repository rejects one launch via same-`JobInstance` protection, **the preceding query was still not a lock**. If the business dates differ, both executions can still be accepted.

`JobExplorer.findRunningJobExecutions(jobName)` is useful for **observability, alerting, and operations**, but "check-then-act" does not establish a non-overlap invariant. To lock the entire job, you need an **atomic execution-grant operation** on a shared key.

## 7. Handling Delayed, Skipped, and Backfill Schedules

Preventing overlap only solves **concurrency**. The business still has to decide what happens to unexecuted days.

For example, day 25 is still running when day 26 becomes due and is blocked by `Forbid`:

| Policy | Behavior When Day 26 Trigger Arrives During Day 25 Run | Appropriate When |
| --- | --- | --- |
| **Skip** | Drop this trigger, emit alert | Data is periodically recomputed and skipping one cycle is acceptable |
| **Queue** | Persist `businessDate=26` in a durable queue, run when a slot opens | Every day must be processed completely and logically once |
| **Coalesce** | Merge multiple triggers into one cumulative recomputation request | Job recomputes aggregates where output does not depend on separate windows |
| **Reject + alert** | Do not run, alert, and require operator decision | High-risk workloads where automatic catch-up is disallowed |

With a **queue**, the unique key can be `(jobName, businessDate)`; the system writes the request to a DB/broker and transitions `PENDING → CLAIMED → RUNNING → COMPLETED/FAILED` atomically. When a worker dies, claim expiration and retry rules are needed; when handed off to Spring Batch, continue using stable identifying `JobParameters` to align checkpoints and restarts.

Do not blindly compute `LocalDate.now().minusDays(1)` inside a worker processing a **delayed** request. If day 26's run is delayed until day 28, the job must preserve `businessDate=25` or `26` from the original request (depending on schedule semantics), rather than recalculating from the current date. Set explicit `timeZone`, handle DST shifts where applicable, and bind source cutoffs/snapshots so catch-up reads the right dataset.

## 8. Crashes, Stale `JobExecution`, Restarts, and Dangling Locks

Different overlap mechanisms fail in different ways during crashes:

| Scenario | Observable Symptom | Remediation |
| --- | --- | --- |
| App crashes mid-`STARTED` | `JobExecution` in repository may remain `STARTED` because final status was never written | Inspect real process/pod/worker, ensure no writes are still active, then run metadata recovery procedure |
| Lock lease expires while worker still runs | A new owner may acquire the lock before the old owner stops | Lease renewal, fencing, safe cancel/stop mechanism |
| Scheduler dies after async launch | Job may keep running while scheduler no longer holds the lock | Bind lock state to job lifecycle and coordinator reconciliation |
| Job is `COMPLETED`, duplicate trigger with same params | Repository reports instance already completed | Log `SKIPPED_ALREADY_COMPLETED`; do not change `run.id` to force re-execution |
| Job is `FAILED` and next call uses same params | Can create a restart execution on the same instance if restartable | Checkpoints, reader/writer state, retry limits, and root cause |
| CronJob `Forbid` skips trigger | No new batch execution exists for the skipped business window | Maintain backlog/reconciliation and execute controlled catch-up |

Never flip `STARTED → FAILED` merely because "it has been running too long" without confirming the worker is truly dead. A remote partition or stale thread could still be writing when metadata is modified, racing with a new execution. Also never delete rows directly from `BATCH_JOB_EXECUTION` or `BATCH_JOB_INSTANCE` to "unlock": that can break checkpoint relationships, restarts, and audit history.

When a running job must be stopped, prefer `JobOperator` or operational tools supporting graceful stop, confirm all workers have ceased writing, and then handle state and restart per your Spring Batch version's docs. Stopping may not be instantaneous while application code has not yet yielded control back to the framework.

### Is a Retry a New Execution or a New Instance?

- **Chunk retry** is an in-step fault-tolerance policy, usually within the same running `JobExecution`.
- **Restart after failure** creates a new `JobExecution` for **the same `JobInstance`**, if restartable, leveraging checkpoints.
- **Starting a new instance** with different identifying parameters is a separate logical job; it does not automatically inherit read state from the old instance.

Choosing the wrong restart mode easily turns a transient error into full-dataset duplicate processing. Writers must be idempotent or backed by business duplicate-prevention constraints, especially with remote partitioning/chunking or external non-DB systems with at-least-once semantics.

## 9. Non-Overlapping Does Not Mean Faster Processing

Blocking overlap protects resources, yet it builds a backlog if the daily job routinely takes longer than a day. Measure and fix the root cause of slowness:

| Metric | Question to Answer |
| --- | --- |
| `job_duration` by p50/p95/p99 | How often does the job risk exceeding its schedule window? |
| `running_job_executions` by key | Is the single-execution-per-job/resource invariant ever violated? |
| `scheduled_vs_started_delay` | How long do triggers wait for an execution slot? |
| `pending_business_windows` | How many days/tenants were missed and await catch-up? |
| `lock_acquire_failures`, `lease_renew_failures` | Is synchronization under contention or losing ownership? |
| Chunk throughput and commit/rollback counts | Is the bottleneck in reader, processor, writer, or retries? |
| DB connection wait/lock wait/deadlock | Does intra-job parallelism exceed DB capacity? |

A job partitioned across eight workers, each holding its own cursor and transaction, may require more than eight connections across business and metadata DBs. If the scheduler launches two more `JobInstance`s, concurrent load multiplies and can make the jobs **slower**, trigger deadlocks, or hit timeouts. Measure CPU, I/O, network, pools, and chunk size before raising `gridSize` or replica count.

When data windows are independent, running multiple `JobInstance`s concurrently can be a better choice **if** readers, writers, the DB, and business requirements permit. Treat "no overlap" as a reasoned constraint; do not apply a mechanical global lock that lowers throughput without improving correctness.

## 10. Verification Exercise for Overlap Prevention

To validate a configuration in staging, use a test job with a step long enough for two schedulers to trigger simultaneously and trace every execution. Never rely on a single JVM's "skip" log to declare a cluster safe.

1. **Same params, two launchers:** launch the same `jobName` and `businessDate` concurrently from two processes sharing the JDBC `JobRepository`. Verify at most one execution of the instance runs; the other is properly rejected.
2. **Add identifying `run.id`:** repeat with two different `run.id` values. Observe that two `JobInstance`s can run concurrently; note explicitly that Layer 2 alone does not block this.
3. **Job-wide lock:** configure a distributed scheduler/lock keyed by `jobName`; trigger two different business dates. Verify the second run is queued or skipped according to policy, even across two nodes.
4. **Async launcher:** deliberately have `jobLauncher.run()` return before the job finishes. Verify whether the lock stays held throughout the `JobExecution` or is released when the scheduler method returns.
5. **Crash and lease:** kill a worker after committing a few chunks. Inspect repository state, owner/lease, protections preventing the old worker from writing further, and restart results. Never run this test against production data.
6. **Missed schedule:** keep Job A running past the next trigger time. Verify request B appears in the backlog and is caught up with its original business date, if required by business rules.
7. **Load test:** compare one job with multiple partitions against two concurrent jobs. Record p95 job duration, DB connection wait, lock wait, throughput, and duplicate/missing record counts.

Final acceptance criteria must include both **concurrency verification** (never two valid owners simultaneously) and **data verification** (no required business window is lost, and final results remain accurate across retry/restart).

## 11. Choosing a Solution by Operational Environment

| Environment / Goal | Practical Choice |
| --- | --- |
| Single app running cron; same business date must never run twice | Immutable identifying parameters + JDBC JobRepository |
| Multiple replicas with identical `@Scheduled`; only prevent duplicates for **same business date** | Shared JobRepository, consistent naming/params, real race testing |
| Multiple replicas; allow only one active `dailyImportJob` across all dates | Distributed lock/coordinator keyed by `dailyImportJob`; held until execution completion, with recovery |
| Quartz cluster; same JobKey must run sequentially | Clustered JDBC JobStore + `@DisallowConcurrentExecution` with full-lifecycle synchronous invocation |
| One-shot Kubernetes CronJob | `concurrencyPolicy: Forbid` plus idempotent/backfill design; remember scope is per CronJob |
| Multi-tenant; no overlap per tenant, parallel across tenants | Lock by `(jobName, tenantId)`, per-tenant queue/backpressure |
| Remote partitioning with many workers | Protect top-level job and partition lifecycle; lock coordination does not replace worker retry/idempotency |

## References

- [Spring Batch – JobRepository API (5.2.x)](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/repository/JobRepository.html): execution creation contract and exceptions when an instance is running or already completed.
- [Spring Batch – Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): persistence and isolation when creating a JobExecution.
- [Spring Batch – Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): JobParametersIncrementer, creating new instances, and operating metadata.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): using `@Scheduled`, `fixedDelay`, cron, timezone, and independent triggers.
- [Quartz – `@DisallowConcurrentExecution`](https://www.quartz-scheduler.org/api/2.3.0/org/quartz/DisallowConcurrentExecution.html): concurrency prevention by JobKey.
- [Kubernetes – CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/): `concurrencyPolicy: Forbid`, delayed schedules, and CronJob controller limitations.

## Key Takeaway

**Spring Batch prevents two `JobExecution`s from running concurrently for the same `JobInstance`, but does not by default prevent two different `JobInstance`s from running at the same time.** To protect a business window, use stable identifying parameters and a shared `JobRepository`; to protect an entire job or shared resource, use a scheduler or distributed lock held until the execution genuinely completes. Combine concurrency constraints with queueing/backfill plans, restarts, idempotent writers, and resource monitoring to scale large workloads without losing data.
