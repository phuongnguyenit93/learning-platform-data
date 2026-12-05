# Job Scheduling Within a Batch Window

## 1. Context and Objectives

A system can process millions of records in a short time and still fail operationally if **a job starts at the wrong time**, **runs past its deadline**, **overlaps with the previous run**, or **reads incomplete input data**. In large-data systems, scheduling is part of performance and reliability design, not just setting a cron expression.

This lesson belongs to the **Scheduling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch through multi-threaded steps, parallel steps, partitioning, and distributed processing models, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and choosing architectures based on actual resources. The topic here is how to arrange **job schedules within a batch window** so those scaling mechanisms operate safely, on time, and recoverably.

By the end of this lesson, you should be able to:

- Define a batch window using start time, completion deadline, business date, data readiness, and resource limits.
- Distinguish the **schedule trigger** from `JobLauncher`, `JobRepository`, and job execution progress in Spring Batch.
- Design rules to prevent overlapping runs, handle missed schedules, and perform retry/restart and backfill without duplicate writes.
- Estimate the ability to complete within a batch window based on volume, throughput, preparation time, and buffer for failures.
- Choose `@Scheduled`, Quartz, Kubernetes CronJob, or an external orchestrator according to real deployment needs.

## 2. What Is a "Batch Window"?

A **batch window** is the time period permitted or expected for executing one or more batch jobs, typically when source data is ready and the online system is under low load. It may be determined by SLAs, data cutoff times, or operational policies.

For example, a system processing orders for day D-1:

| Milestone | Meaning |
| --- | --- |
| 00:30 | Data source confirms day D-1 is finalized |
| 01:00 | Window opens and reconciliation job is triggered |
| 04:30 | Latest start time under fallback policy, if the job is short enough |
| 05:00 | Batch completion deadline |
| 06:00 | Reports must be ready for downstream systems |

Two timestamps must be distinguished:

- **Start window**: the period during which a job may start if prerequisites are met.
- **Completion deadline**: the time by which outputs must be finished and verified. A job launched inside the window can still violate the SLA if it finishes after the deadline.

You can also enforce a **latest safe start**: the latest time at which expected execution time plus buffer still fits before the deadline. A heavy job should not be started at 04:59 just because it is "still inside the 01:00–05:00 window".

### 2.1. A Time Window Alone Is Not Enough

A solid operational schedule has at least five conditions:

1. **Time**: schedule in an explicit time zone, with clear start/end boundary handling.
2. **Data readiness**: the source is finalized, all partitions/files are present, or the appropriate signal/watermark has been emitted.
3. **Dependencies**: upstream has succeeded; downstream only starts when data is genuinely ready.
4. **Resources**: sufficient CPU, I/O, heap, database connections, and quotas remain to finish within SLA.
5. **Job state**: no conflicting run exists; policies for completed, failed, or running jobs are clearly defined.

Setting a cron at 01:00 **does not guarantee** that the source is finalized or that the job will finish before 05:00.

### 2.2. Illustration of a Batch Night

```mermaid
flowchart LR
    A["00:30<br/>D-1 data ready"] --> B["01:00<br/>Trigger + check conditions"]
    B --> C["01:10–03:30<br/>Chunk read / process / write"]
    C --> D["03:30–04:00<br/>Reconcile + publish output"]
    D --> E["05:00<br/>Batch deadline"]
    E --> F["06:00<br/>Downstream SLA"]
```

These milestones are **design examples** only. A job may finish faster or later depending on the data, and processing time must be measured on the real system.

## 3. What Is Spring Batch Responsible For?

Spring Batch is a **batch execution and state-management framework**, not a full-featured distributed scheduling service. When a job needs to run at 01:00 every day, the system must have a **scheduler or orchestrator** to issue the launch command.

| Component | Responsibility | Does Not Solve Automatically |
| --- | --- | --- |
| Scheduler: `@Scheduled`, Quartz, CronJob… | Determines when to fire a trigger | Does not automatically verify data correctness or writer safety |
| `JobLauncher` | Accepts `Job` and `JobParameters` to launch an execution | Does not design recurring schedules by itself |
| `JobRepository` | Persists `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext` | Does not replace a durable scheduler or business window rules |
| `Job` / `Step` | Orchestrates read, process, write, commit, and restart logic | Does not decide whether a cron schedule meets the SLA |
| Orchestrator / workflow coordinator | Manages dependencies, backfill, recovery, alerting | Does not automatically provide transactions for the job's resources |

A **JobInstance** is identified by the job name and **identifying job parameters**. For a daily schedule, using the business date (`businessDate`) as an identifying parameter separates day D-1's run from other days.

A **JobExecution** is a specific execution attempt of a JobInstance. A failed JobInstance can have an additional JobExecution on a valid restart; a `COMPLETED` JobInstance normally cannot be run again with the same set of identifying parameters. `JobRepository` helps control state and prevent invalid concurrent launches for the same JobInstance, but it does not replace cluster-wide coordination locks or policies preventing two *different* jobs from contending over the same data.

### Example: Distinguishing Schedule and Execution

- Schedule: "Every day at 01:00, process the previous business day."
- JobInstance: `dailySettlementJob + businessDate=2026-11-25`.
- Execution 1: starts at 01:00, fails due to a deadlock.
- Execution 2: relaunches the same JobInstance via restart after the root cause is resolved.
- Next day: creates a new JobInstance with `businessDate=2026-11-26`.

**Do not add `run.id` or a random identifying timestamp to every trigger** just to be able to re-run repeatedly; that creates a different JobInstance and weakens duplicate-run prevention by business date.

## 4. Choosing a Scheduling Trigger Model

### 4.1. `@Scheduled` in Spring Framework

Suitable for an always-on application with few jobs, simple schedules, and controlled scheduler instance count.

Pros: compact configuration, native Spring integration, easy to test. Limitations: triggers are managed by the application process; if the application is down at trigger time, standard `@Scheduled` **does not persist missed triggers for automatic replay**. When multiple replicas run this configuration, every replica can trigger the job.

### 4.2. Quartz with a Persistent Job Store

Suitable when durable trigger management, misfire policies, complex schedules, and proper clustered deployment are required. Quartz needs appropriate database/job store, locking, and recovery configuration; Quartz itself does not replace Spring Batch idempotent logic.

You must clearly define behavior when a trigger is missed: catch up once, skip, or run at the next scheduled time. Results differ depending on the Quartz policy; never assume every misfire will automatically be executed in full.

### 4.3. Kubernetes CronJob

Suitable when each batch run needs its own container/pod, with dedicated CPU/RAM limits and a lifecycle isolated from the online application.

Kubernetes CronJob uses a **five-field** cron expression (minute, hour, day-of-month, month, day-of-week), which differs from Spring `@Scheduled`'s six-field syntax. On supported Kubernetes versions, `spec.timeZone` sets the schedule time zone. `concurrencyPolicy: Forbid` prevents Jobs created by **the same CronJob** from overlapping according to controller policy; it does not synchronize with other CronJobs or manual runs. The controller can trigger late or have edge cases where it creates multiple runs, so batch jobs still require idempotency.

### 4.4. Workflow Orchestrator

Use Airflow, Argo Workflows, or an equivalent orchestrator when multiple interdependent jobs, multi-day backfill schedules, late-arriving data, and DAG-based monitoring are required. The orchestrator handles triggers and dependencies; Spring Batch continues to handle chunk processing, transactions, execution state, and restart.

| Option | Use When | Key Considerations |
| --- | --- | --- |
| `@Scheduled` | Single always-on app, few jobs, simple schedules | Missed triggers and multiple replicas must be handled separately |
| Persistent Quartz | Durable trigger state, misfire handling, cluster scheduling | Must operate Quartz store, misfire policy, and locking |
| Kubernetes CronJob | Short or medium jobs, spawning a pod per schedule | Startup time, pod resources, time zone, concurrency policy |
| Workflow orchestrator | Multiple related pipelines, complex dependencies/backfill | Synchronizing orchestrator state with Spring Batch |

There is no "best" tool for every project. Choose based on downtime trigger persistence needs, number of jobs, instance count, dependency complexity, and operational cost.

## 5. Example: Running a Job at 01:00 in Vietnam Time Zone

Suppose a Spring Boot 3.x / Spring Batch 5.x application has a `Job` bean named `dailySettlementJob`. The job must process data for **the previous business day**, and the allowed start window is from 01:00 to before 05:00 in `Asia/Ho_Chi_Minh`.

### 5.1. Preventing Automatic Job Execution at Application Startup

If the application self-schedules with `@Scheduled`, you typically need to disable Spring Boot's automatic startup launch of Job beans:

```yaml
spring:
  batch:
    job:
      enabled: false
```

The configuration above applies to **Spring Boot auto-run**, and does not disable `JobLauncher` or explicit programmatic launches.

### 5.2. Scheduler Configuration

```java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.core.JobExecutionException;
import org.springframework.batch.core.launch.JobLauncher;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

@Configuration
@EnableScheduling
public class DailySettlementSchedule {

    private static final Logger log =
            LoggerFactory.getLogger(DailySettlementSchedule.class);
    private static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    private static final LocalTime WINDOW_START = LocalTime.of(1, 0);
    private static final LocalTime WINDOW_END = LocalTime.of(5, 0);

    private final JobLauncher jobLauncher;
    private final Job dailySettlementJob;

    public DailySettlementSchedule(
            JobLauncher jobLauncher,
            @Qualifier("dailySettlementJob") Job dailySettlementJob) {
        this.jobLauncher = jobLauncher;
        this.dailySettlementJob = dailySettlementJob;
    }

    // Spring cron: second minute hour day-of-month month day-of-week
    @Scheduled(cron = "0 0 1 * * *", zone = "Asia/Ho_Chi_Minh")
    public void launchYesterday() {
        ZonedDateTime now = ZonedDateTime.now(ZONE);
        LocalTime time = now.toLocalTime();
        if (time.isBefore(WINDOW_START) || !time.isBefore(WINDOW_END)) {
            log.warn("Skip launch outside batch window: {}", now);
            return;
        }

        LocalDate businessDate = now.toLocalDate().minusDays(1);
        JobParameters params = new JobParametersBuilder()
                .addString("businessDate", businessDate.toString(), true)
                .toJobParameters();

        try {
            JobExecution execution = jobLauncher.run(dailySettlementJob, params);
            log.info("Triggered businessDate={}, executionId={}, status={}",
                    businessDate, execution.getId(), execution.getStatus());
        } catch (JobExecutionException ex) {
            log.error("Cannot start dailySettlementJob for {}", businessDate, ex);
            // Hook into alerting/recovery system here.
        }
    }
}
```

Explanation:

- `0 0 1 * * *` means 01:00 every day using **Spring's six-field syntax**. `zone` specifies the schedule's time zone.
- `businessDate` is an identifying parameter, creating one logical JobInstance per business date. The same job name and identifying parameter that is already `COMPLETED` will not be launched again as a normal new run.
- The window check is an auxiliary time guardrail. The trigger only fires once at 01:00, so if the application is down at that moment, this code **will not automatically catch up** when the application comes back at 02:00.
- `jobLauncher.run` may execute synchronously or asynchronously depending on launcher configuration. `execution.getStatus()` immediately on return is not necessarily the job's final status; you must observe `JobRepository` / listeners / monitoring systems.
- Catching `JobExecutionException` logs start failures, including an already-running execution, an already-completed instance, a non-restartable state, or invalid parameters. In a real system, classify these errors to either alert or intentionally skip.

This example is **a startup schedule** and is not enough on its own to guarantee ready signals, distributed locks, hard deadlines, or recovery of missed triggers. When implementing, inject a `Clock` to test time boundaries without relying on the system clock.

## 6. Turning the Batch Window into a Verifiable Policy

Instead of only writing "runs from 01:00 to 05:00", define explicit decision rules.

| Condition | Example | Action |
| --- | --- | --- |
| Too early | 00:55 | Do not launch |
| On time but data missing | 01:00, upstream not finalized | Wait for signal; recheck per policy |
| Data ready and time remains | 01:15, job not run yet | Launch if no duplicate/overlap |
| Execution already running | 01:30, same `businessDate` | Do not launch another; monitor existing execution |
| Already completed | 02:00, status `COMPLETED` | Do not reprocess that day |
| Previously failed | 02:15, `FAILED` | Diagnose failure, restart with same parameters when safe |
| Past latest safe start | 04:40, job estimated at 90 minutes | Do not launch blindly; alert and trigger exception procedure |
| Past deadline | After 05:00, job still running | Alert SLA breach, apply stop/continue policy per business rules |

**Distinguish two kinds of windows:**

- **Allowed start window**: checked before calling `JobLauncher`.
- **Allowed resource-occupancy window**: requires progress checks, alerting, and graceful stopping if a deadline exists. A simple `if (now < end)` check at launch time does not cap total job runtime.

If stopping at 05:00 is mandatory, the job must be designed to stop safely, monitor `JobExecution`, and use an appropriate stop mechanism (such as `JobOperator.stop(executionId)` via operational tooling). Standard stop is **cooperative** and does not guarantee immediate interruption of all I/O operations; committed chunks remain committed. Do not use process kill as a business rollback mechanism.

### Windows Crossing Midnight

For a 22:00–02:00 window, the condition differs from 01:00–05:00:

```java
static boolean isWithinWindow(LocalTime t, LocalTime start, LocalTime end) {
    if (start.equals(end)) {
        return false; // convention: empty window; define differently if 24h is needed
    }
    if (start.isBefore(end)) {
        return !t.isBefore(start) && t.isBefore(end);
    }
    return !t.isBefore(start) || t.isBefore(end);
}
```

The **start boundary is inclusive, and the end boundary is exclusive**. When crossing midnight, define `businessDate` according to the batch session starting at 22:00 (or the business cutoff), rather than mechanically taking the current server date.

## 7. Preventing Overlapping Job Runs

Overlapping runs happen when day D's schedule starts before day D-1's job finishes, or when multiple replicas fire triggers simultaneously.

### 7.1. Three Different Levels of Overlap

| Case | Why Is It Dangerous? | Mitigation |
| --- | --- | --- |
| Two triggers for **the same JobInstance** | Two executions modify the same dataset simultaneously | Use consistent identifying parameters; respect `JobRepository` concurrency checks |
| Two JobInstances for **different dates** accessing shared resources | DB locks, race conditions, corrupted snapshot data | Skip/queue/serialize policy, partition/key isolation, resource limits |
| Two scheduler replicas firing together | Sends duplicate launch requests, metadata contention, extra load | Single leader/scheduler owner, distributed lock, Quartz cluster, or single orchestrator |

`JobRepository` provides state tracking and certain launch constraints for **the same JobInstance**, but it is not a general-purpose anti-overlap mechanism across two different business dates or differently named jobs. Database unique constraints and idempotent writers are still needed to protect data correctness.

### 7.2. Common Overlap Policies

- **Skip:** Drop the new trigger if the job is currently running; only valid if skipping that period is acceptable or a clear catch-up mechanism exists.
- **Queue:** Enqueue pending business dates and execute them sequentially. Requires a durable queue and a backlog limit.
- **Coalesce:** Merge multiple triggers into a single run when business logic permits, such as recomputing a full snapshot instead of running individual deltas.
- **Parallel with isolation:** Run concurrently if data and business locks are isolated, readers/writers are safe, and the DB has sufficient capacity.

For example, suppose processing D-1 takes 6 hours while the daily window is only 4 hours. Dropping day D's trigger without recording the backlog will lose an entire business day. This is an orchestration bug, not merely a performance issue.

## 8. Retry, Restart, Missed Schedules, and Backfill

### 8.1. In-Step Retry vs. Scheduler Retry

**In-step retry:** For transient errors (such as a DB deadlock), Spring Batch can retry an item or chunk via fault-tolerance configuration. This relates to transactions, retry policies, and component idempotency.

**Retry/restart from the scheduler:** The scheduler decides whether to retry launching after a failed run or failed launch. If you want to **restart the same JobInstance**, reuse the same identifying job parameters and respect the state in `JobRepository`.

Do not generate a new identifying timestamp just to "retry", as that can re-read and re-write all data as a brand-new JobInstance.

### 8.2. Missed Schedules During System Downtime

Suppose an application using `@Scheduled` is down from 00:50 to 02:20 and the schedule is 01:00. After startup:

- The 01:00 trigger has passed; `@Scheduled` does not automatically make up for it.
- There must be a **reconciliation** mechanism: periodically comparing business dates that should be processed against actual metadata/outputs.
- If still inside the window and eligible, perform controlled catch-up; if past limits, alert or schedule backfill per policy.
- With a durable scheduler like Quartz, configure misfire policies and verify the impact when multiple triggers pile up after downtime.

A small coordination table can record `business_date`, `readiness`, `desired_state`, `last_execution_id`, and deadline timestamp. That table serves observability/coordination; `JobRepository` still manages Spring Batch execution state.

### 8.3. Multi-Day Backfill

When data for days D-5 through D-1 must be re-ingested:

1. Identify missing/incorrect business dates, dependency order, and expected volume.
2. Pick off-peak hours or periods with available capacity; do not let backfill starve the main batch schedule.
3. Attach explicit identifying `businessDate` parameters to each run and check whether the JobInstance is already completed.
4. If you need to **recompute a `COMPLETED` day**, design a versioned/isolated-output reprocessing mode or an explicit correction job; avoid ad-hoc `run.id` generation that overwrites data uncontrolled.
5. Reconcile counts, business keys, checksums, and downstream signals after backfill.

**Restart scenario:** The D-1 job commits 50 chunks and fails on chunk 51. Relaunching with the same identifying parameters can resume from a valid state, provided reader/checkpoints are accurate and the writer is idempotent. If the writer calls external APIs or sends messages outside the DB transaction, side effects may already have occurred even if the chunk rolled back; use an outbox/idempotency key and reconciliation.

## 9. Scheduling by Dependencies and Data State

Avoid fixed-time chaining like "Job A at 01:00, Job B at 02:00" if Job A can run longer than expected. Job B could read incomplete data or an unpublished snapshot.

**State-driven approach:** Job B starts only after Job A succeeds **and** its output passes reconciliation.

```mermaid
flowchart TD
    S["Batch window opens"] --> R{"Is upstream data ready?"}
    R -- "No" --> W["Wait / recheck / alert"]
    W --> R
    R -- "Yes" --> A["Job A: ingest + normalize"]
    A --> QA{"Job A COMPLETED and reconciliation PASS?"}
    QA -- "No" --> H["Halt downstream, handle incident"]
    QA -- "Yes" --> B["Job B: aggregate reports"]
    B --> P["Publish output and update downstream readiness"]
```

For a compact pipeline, Spring Batch flows can be used; for complex DAGs or cross-application pipelines, use an orchestrator. Whichever option you choose, `COMPLETED` must be interpreted alongside business requirements: if the job permits skipping failed items, technical completion may still fall short of output quality requirements.

### Late-Arriving Data Sources

An event stream source might continue emitting D-1 events after 00:30. You need a **watermark/late arrival** policy or finalized snapshot data to define when inputs are considered "complete".

Possible options include:

- Waiting for a "source final" signal or a file-count/checksum manifest.
- Running a preliminary pass followed by a correction job for late data.
- Enforcing a cutoff and deferring late arrivals to the next period, if business rules allow.

Missing input data cannot be fixed by increasing thread or partition counts.

## 10. Capacity Planning to Finish Inside the Batch Window

A feasible schedule must be grounded in measured throughput, not just theoretical division.

Initial estimation:

```text
processing_time_seconds ≈ total_items / sustained_throughput_items_per_second

required_window ≈ startup + source_readiness_wait
                  + processing_time + validation/publish + safety_margin
```

**Example:** A job must process 2.4 million items, with measured sustained throughput around 500 items/second:

- Ideal processing time: `2,400,000 / 500 = 4,800 seconds = 80 minutes`.
- Startup/source finalization/reconciliation and publishing: reserve 20 minutes total.
- Expected duration: about 100 minutes.
- A 01:00–05:00 window has 240 minutes, leaving around 140 minutes for variance and incidents.

This is an arithmetic example, not a performance guarantee. For real workloads, use measurements close to **p95/p99** or peak scenarios, while accounting for retries, DB contention, and competing jobs.

If the same workload grows to 6 million items at unchanged throughput, processing alone takes `6,000,000 / 500 = 12,000 seconds = 200 minutes`. Adding 20 minutes of overhead and buffer leaves the 240-minute window with almost no headroom. You must re-measure, optimize queries/batch writes, tune chunk size, or introduce parallel steps/partitioning if data can be safely split.

### 10.1. Shared Concurrency Budget Across the Window

Do not count only the workers of a single step. When multiple jobs run concurrently, consider **aggregate pressure** on shared resources:

| Resource | What to Measure | Action When Hitting Limits |
| --- | --- | --- |
| CPU | Utilization and processor time | Optimize processing; avoid excessive threads causing context switching |
| Heap/GC | Peak heap, allocation rate, GC pauses | Adjust chunk size, workers, queues, buffers |
| JDBC connection pool | Active/waiting connections, timeouts | Reduce concurrent jobs, size pool to DB capacity |
| DB locks/I/O | Lock waits, deadlocks, query/write latency | Stagger schedules, partition key ranges, optimize indexes |
| Broker/API quota | Rate limits, timeouts, queue depth | Cap request concurrency, retry with backoff |
| Network/storage | Throughput, IOPS, read/write saturation | Reduce overlap between I/O-heavy jobs |

For example, if two concurrent jobs use 6 and 4 DB-bound workers, an 8-connection pool can cause long connection waits. Metadata, monitoring, and other tasks also use connections; do not assume the pool must be exactly 10, as real connection usage depends on resource access patterns.

### 10.2. Increasing Concurrency Does Not Fix Every SLA Breach

Multi-threaded steps require thread-safe readers/processors/writers; partitioning separates data ranges and checkpoints; remote workers scale across JVMs but add coordination and network overhead. When scheduling a partitioned job, factor in **grid size**, worker count, active chunks, and DB load.

If the bottleneck is a sequential reader, DB locks, a rate-limited API, or late upstream data, adding 20 workers can make **the job slower**, stretch the window, and increase retries.

## 11. Time Zones, Business Calendars, and DST

Business-date scheduling must follow one unambiguous convention:

- **Scheduler timezone:** e.g., `Asia/Ho_Chi_Minh`, used in cron expressions and window checks.
- **Business timezone:** the time zone defining day D-1, cutoffs, and reporting data; it can differ from the scheduler timezone for multi-region organizations.
- **Stored timestamps:** prefer instants/UTC for technical timestamps, with offsets or zones when displayed for operations.
- **Window boundary:** consistently treat start as inclusive and end as exclusive.

Vietnam does not currently observe daylight saving time (DST), but other time zones can **skip an hour or repeat an hour** on DST transition days. A cron scheduled during a non-existent hour may not fire; a repeated hour can produce two distinct instants with the same local hour and minute. Simulate transition days for the actual target time zones and rely on `businessDate`/idempotency to prevent duplicates.

Do not call `LocalDate.now()` on the server to determine the business date if the server runs in UTC while the schedule runs in another time zone. Use `ZonedDateTime.now(ZoneId.of(...))` or an injected `Clock`, and test across date boundaries.

## 12. Operations: Observability, Alerting, and Runbooks

### 12.1. Per-Cycle Batch Metrics

| Group | Recommended Metrics/Alerts |
| --- | --- |
| Trigger | Expected vs. actual trigger, missed runs, launch delay |
| Ready | Upstream ready time, missing source count, data wait duration |
| Execution | JobInstance/Execution ID, status, start/end time, restart count |
| SLA | Deadline, predicted finish, minutes remaining before breach |
| Data | Read/write/filter/skip counts, record reconciliation, checksums |
| Transaction | Commit/rollback counts, retries, skips, exception types |
| Performance | Throughput, p95/p99 chunk duration, CPU/heap, connection wait, DB locks |
| Backfill | Missing business dates, queue age, backlog, resource usage |

Maintain **two independent alert types**: (1) job was not triggered on time, and (2) job was triggered but is running too long or failed. Relying only on `FAILED` status in `JobRepository` misses the case where **no JobExecution exists at all** because the scheduler was down.

### 12.2. Runbook When a Job Is Late

1. Check timestamps, business date, readiness, and latest execution; determine whether the job never triggered or triggered and is still running.
2. Check dependencies and capacity: connection waits, DB locks, CPU, GC, queues, worker availability.
3. Determine status (`STARTED`, `FAILED`, `STOPPED`, or `COMPLETED`) and committed chunks.
4. If restarting, use the **same identifying parameters** when appropriate, verifying reader checkpoints and writer idempotency.
5. If an SLA breach is imminent, decide whether to continue, stop safely, backfill, or publish partial data per business policy.
6. Reconcile data after recovery; update downstream readiness and record root cause to improve capacity or scheduling.

**Never resolve an incident simply by re-running the job with a new timestamp.** That approach can create a different JobInstance and overwrite or duplicate already-committed data.

## 13. Case Study: End-of-Day Statement Pipeline

A system must aggregate 8 million transactions from multiple sources and export statements before 06:00. Data sources finalize at 00:45, and the batch window is 01:00–05:00. The job has three phases: read/normalize, aggregate, validate and publish.

**Trial design:**

1. Scheduler triggers at 01:00 `Asia/Ho_Chi_Minh`, but only launches once the source manifest is ready and no run exists for that business date.
2. Job takes identifying parameter `businessDate`, applied consistently across reader, writer, output filenames, and reconciliation metadata.
3. Benchmark sequentially first, then increase concurrency via partitioning by transaction range or data source if keys split safely. Choose partition count based on workload, DB pool, and SLA—not "more is always better".
4. Write outputs to a per-day/session staging area, verify counts/checksums, and publish outputs only after validation passes.
5. On mid-run failure, relaunch with the same parameters using restart capability; published outputs or external APIs must have duplicate-publish protection.
6. Alert at 03:30 if projected completion is past 05:00; if still unfinished at the deadline, keep output status explicit and invoke the exception procedure.

Suppose the job takes 3 hours 10 minutes on average data. The remaining 50 minutes of the 4-hour window may not be enough on peak days. Inspect p95/p99 durations, maximum expected volume, upstream delay variance, and retry overhead to determine whether headroom is sufficient or architectural changes are required.

## 14. Common Design Mistakes

**Mistake 1: Cron fired on time, so the batch must be healthy.** Cron only emits triggers; data quality, deadlines, dependencies, and execution status require separate checks.

**Mistake 2: Adding `run.id` to every retry.** Each trigger can become a new JobInstance, defeating day-based restart expectations and increasing duplicate-write risk.

**Mistake 3: Two replicas both run `@Scheduled` without coordination.** Each replica fires on its own; you need a single scheduler owner or cluster locking plus idempotent writers.

**Mistake 4: Scheduling Job B at 02:00 because "Job A usually takes 40 minutes".** On peak days Job A might take 2 hours. Job B must depend on Job A's completion status and output reconciliation.

**Mistake 5: Killing the process if the job is still running at 05:00.** Committed chunks remain persisted; external non-DB side effects may also exist. Controlled shutdown and a restart plan are far more reliable.

**Mistake 6: Measuring single-job throughput and scaling linearly across concurrent jobs.** Jobs sharing DB, CPU, disk, and network contend with each other, yielding lower actual throughput than the theoretical sum.

**Mistake 7: Forgetting missed schedules.** Simple `@Scheduled` does not guarantee replay of triggers missed during downtime. Observability and a catch-up/backfill policy are essential.

## 15. Production Readiness Checklist

- [ ] Defined schedule time zone, business date, cutoff, start window, latest safe start, deadline, and downstream SLA.
- [ ] Upstream readiness signal in place instead of relying purely on wall-clock time.
- [ ] Job parameters uniquely identify a business period; duplicate, restart, and reprocessing policies documented.
- [ ] Behavior defined for scheduler downtime, missed triggers, and multi-replica operation.
- [ ] Overlap policy defined: skip, queue, serialize, or parallel with isolated data.
- [ ] Benchmarked at peak data volume; sufficient time buffer and capacity for retries, validation, and publishing.
- [ ] Reader, processor, writer, checkpoints, and side effects are safe under concurrency and restart.
- [ ] Dashboards and alerts detect **untriggered** jobs, slow runs, failures, rising rollbacks, and data discrepancies.
- [ ] Runbooks exist for failed/stopped/restart, missed runs, backfill, SLA breaches, and post-recovery reconciliation.

## 16. Self-Check Questions

1. Why is `@Scheduled(cron = "0 0 1 * * *")` alone insufficient to guarantee that 06:00 report data is accurate and complete?
2. If the application is down from 00:50 to 02:00, what happens to a `@Scheduled` trigger at 01:00, and what is the proper recovery approach?
3. Why is using `businessDate` as an identifying JobParameter better than adding an identifying timestamp to every launch?
4. Two jobs run for different dates but write to a shared table. Does `JobRepository` guarantee they will not contend with each other?
5. A job takes 150 minutes to process, yet only 60 minutes remain before the deadline. What policy should govern the decision instead of launching unconditionally?
6. When should you migrate from an in-app scheduler to Quartz, Kubernetes CronJob, or a workflow orchestrator?

**Hint for Question 4:** Spring Batch manages execution state for a single JobInstance, whereas two business dates are usually two distinct JobInstances. To prevent race conditions and DB overload, you need an overlap policy, business-level locking, idempotent writes, and a system-wide capacity budget.

## 17. Key Takeaways

- **Scheduling** decides *when to run*; **Spring Batch** manages *how a job processes, commits, persists state, and restarts*.
- A batch window requires start time, deadline, readiness, dependencies, capacity, and slow-run policies.
- `businessDate` identifies a business period; avoid inadvertently creating new JobInstances during retries or restarts.
- Multi-replica scheduling, missed triggers, and overlapping runs must be handled at the orchestration layer alongside idempotency and `JobRepository` state.
- Throughput, thread/partition counts, and chunk size must be measured under **realistic full-window load**, not just isolated single-job benchmarks.
- A job reporting `COMPLETED` and a job meeting **SLA/output quality** are two separate conditions that must both be verified.
