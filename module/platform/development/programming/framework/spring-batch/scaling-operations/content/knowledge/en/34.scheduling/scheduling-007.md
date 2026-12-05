# Restarting After the Run Window in Spring Batch

## Lesson Objectives

A Spring Batch job is triggered nightly at 01:00 by a scheduler and expected to finish before 04:00. At 03:50 a worker hits a database failure and `JobExecution` transitions to `FAILED`. The database recovers at 05:20—**after the original run window**. Should the job restart at 05:30? If so, **which business date** must it process, will it collide with the next period's schedule, and how should downstream systems be notified since the SLA was missed?

**Restarting after the run window** combines two mechanisms that are fundamentally **independent**:

1. **Spring Batch restart semantics:** resuming a failed or stopped `JobInstance` from `JobRepository` and `ExecutionContext`.
2. **Scheduling/business policy:** when launches are permitted, how far out-of-window recovery is allowed, whether there is a hard stop or only a delivery deadline, and whether consecutive periods may overlap.

Spring Batch may technically allow a restart even after the scheduler window closed. Conversely, the scheduler may still fire the next period's trigger while the prior period's job has not finished. **Application policy must bridge these two worlds** so the system never processes the wrong business date, duplicates side effects, or skips reconciliation.

This lesson belongs to the **Scheduling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for high-volume workloads with multi-threaded steps, parallel steps, partitioning, and distributed execution; measuring bottlenecks, maintaining thread safety, handling retry/restart, operating jobs, and selecting architectures based on real resources.

After this lesson, you will be able to:

- Distinguish trigger time, start window, execution deadline, business cutoff, SLA deadline, and recovery window.
- Understand `JobInstance`, `JobExecution`, identifying `JobParameters`, and checkpoints on restart.
- Choose among late restart, stop, fail, backfill, or manual approval.
- Avoid creating a new `JobInstance` when the goal is to restart a prior period.
- Use `JobOperator`/`JobLauncher` with policy gates and concurrent-launch prevention.
- Distinguish a scheduler misfire from a Spring Batch failed execution.
- Protect source snapshots, partition ranges, file outputs, and external side effects.
- Coordinate late restarts with the next period, worker capacity, downstream consumers, and SLAs.
- Design fault-injection tests, monitoring, and recovery runbooks.

## 1. Opening Example: Failing Right Before the Window Closes

Consider the `dailySettlementJob` pipeline:

~~~text
Business date           : 2026-11-25
Scheduler trigger       : 2026-11-26 01:00 Asia/Ho_Chi_Minh
Start window            : 01:00–04:00
Publish SLA             : 04:30
JobExecution #8100      : STARTED 01:02
Worker DB outage        : 03:48
JobExecution #8100      : FAILED 03:51
DB recovers             : 05:20
Operator inspects       : 05:30
~~~

Three distinct conclusions follow:

- **Technical:** if the job is restartable, checkpoints are valid, and the framework permits it, a new `JobExecution` can resume **the same `JobInstance`**.
- **Schedule:** the 01:00–04:00 window has closed. The scheduler does not automatically hold authority to launch at 05:30.
- **Business:** the 04:30 SLA is already breached. A late restart does not turn that output into "on time".

The real operational question is: **is restarting after the window safe, authorized, and still meaningful for data and downstream consumers?**

## 2. Six Milestones to Separate Explicitly

| Milestone | Meaning | When Restarting an Old Period |
| --- | --- | --- |
| `scheduledAt` | When the scheduler intended to fire the trigger | Preserve original audit timestamp |
| `startWindowOpen/Close` | Window during which **starting** is allowed | Do not silently shift |
| `executionDeadline` | Cutoff to stop or finish if a hard deadline exists | Obey policy |
| `businessDate` | Business data period | **Keep unchanged** |
| `sourceCutoff/sourceVersion` | Sealed source snapshot | **Keep unchanged** |
| `publishSlaAt` | Deadline by which results must reach downstream | Keep to record lateness |

Add `recoveryAllowedUntil` as the final cutoff until which **restarting the old period** is allowed without an exception approval.

### A Start Window Is Not Necessarily a Hard Stop

- **Start window:** forbids launching a new job outside this range; an already-started job may continue past close.
- **Execution window/hard stop:** prohibits work from continuing past a deadline; requires controlled stop/rollback handling.
- **SLA deadline:** passing this timestamp breaches the SLA, yet the job may still need to finish to keep data complete.
- **Recovery window:** a dedicated allowance for late restarts/backfills of prior periods.

Never use a single `endTime=04:00` field and infer all four policies from it simultaneously.

## 3. Timeline: Closing the Launch Window Does Not Halt Transactions

~~~mermaid
flowchart LR
    A["01:00 trigger"] --> B["01:02 running"]
    B --> C["03:51 failed"]
    C --> D["04:00 start window closes"]
    D --> E["04:30 SLA breached"]
    E --> F["05:20 dependency recovers"]
    F --> G{"05:30 late restart policy?"}
    G -->|Allowed| H["Restart same JobInstance"]
    G -->|Forbidden| I["Manual review/backfill"]
~~~

If the scheduler enforces only a **start window**, a `JobExecution` that entered `STARTED` before 04:00 can keep running past 04:00. If business rules impose a hard stop, send a controlled stop request; a cron expression **does not automatically roll back** in-flight chunks.

If the late restart finishes at 06:15, record reality as `completedLate=true`/SLA breached—never alter `publishSlaAt` to make dashboards look green.

## 4. `JobInstance`, `JobExecution`, and `ExecutionContext`

Spring Batch distinguishes:

- **`Job`:** definition of steps and flow.
- **`JobInstance`:** a logical processing unit identified by **`Job` name + identifying `JobParameters`**.
- **`JobExecution`:** one execution attempt of a `JobInstance`.
- **`StepExecution`:** execution metadata of a `Step` within an attempt.
- **`ExecutionContext`:** checkpoints, input offsets, and state for restart when supported by components.

~~~mermaid
flowchart TB
    J["Job: dailySettlementJob"] --> I["JobInstance: businessDate=2026-11-25, source=V17"]
    I --> E1["JobExecution #8100 FAILED"]
    I --> E2["JobExecution #8155 STARTED → COMPLETED"]
    E1 --> C1["Old StepExecutions / checkpoints"]
    E2 --> C2["Restarted StepExecutions"]
~~~

A valid restart creates a new `JobExecution` while keeping **the old `JobInstance`**, never mutating the failed business date into today's period. A `COMPLETED` `JobInstance` is normally non-restartable; reprocessing requires an intentional new version/parameter set and reconciliation.

### Dangerous Mistake

If operators routinely attach `run.id=System.currentTimeMillis()` as an **identifying `JobParameter`**, "re-running" creates a brand-new `JobInstance` and processes all input from the beginning instead of resuming checkpoints. For payments, append-only outputs, or event publishing, this opens a severe duplication window.

## 5. Identifying `JobParameters`: Keeping the Data Period Stable

Example contract:

~~~text
jobName=dailySettlementJob
businessDate=2026-11-25              [IDENTIFYING]
sourceGeneration=source-V17          [IDENTIFYING]
cutoffUtc=2026-11-25T17:00:00Z       [IDENTIFYING]
scheduledAtUtc=2026-11-25T18:00:00Z  [NON-IDENTIFYING]
dispatchRequestId=trigger-0100       [NON-IDENTIFYING]
~~~

When restarting at 05:30, do not change `businessDate`, `sourceGeneration`, or `cutoffUtc`. Non-identifying audit parameters must also be managed consistently; never let reads depend on `LocalDate.now()` during a restart.

Java 17, Spring Batch 5.x:

~~~java
import java.time.Instant;
import java.time.LocalDate;

import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

public final class SettlementParameters {

    private SettlementParameters() {}

    public static JobParameters forBusinessRun(
            LocalDate businessDate,
            String sourceGeneration,
            Instant cutoff,
            Instant scheduledAt) {

        return new JobParametersBuilder()
                .addString(
                    "businessDate",
                    businessDate.toString(), true)
                .addString(
                    "sourceGeneration",
                    sourceGeneration, true)
                .addString(
                    "cutoffUtc", cutoff.toString(), true)
                .addString(
                    "scheduledAtUtc",
                    scheduledAt.toString(), false)
                .toJobParameters();
    }
}
~~~

**Design rule:** two executions that must share checkpoints and business outputs for one run must share the exact same identifying parameters. If the source snapshot or transform contract changes, create a new run revision with lineage instead of mutating data underneath an old `JobInstance`.

## 6. Retry, Restart, Re-Run, and Backfill Are Four Different Actions

| Concept | Meaning | Do Not Confuse With |
| --- | --- | --- |
| **Chunk retry** | Retrying a failing transaction/chunk | Does not change business period |
| **Job restart** | New `JobExecution` within **the same `JobInstance`** | Do not mint a wall-clock `run.id` |
| **Re-run** | Intentional reprocessing under defined rules | May require a new revision/output |
| **Backfill** | Catching up one or more overdue business periods | Not automatically a checkpoint resume |
| **Scheduler retry** | Scheduler re-attempting trigger dispatch | Prior job may already have launched |
| **Message redelivery** | Broker redelivering an unACKed request | Previous worker may already have committed |
| **Recovery workflow** | Inspecting/repairing state after failure | Does not always mean calling restart |

If an operator invokes `startNextInstance` or generates random `JobParameters` instead of `restart`, that may start **the next instance** rather than recovering the old period.

## 7. `BatchStatus` and Recovery Decisions

| BatchStatus | Typical Action Required |
| --- | --- |
| `COMPLETED` | Do not restart normally; reprocessing needs a new revision/contract |
| `FAILED` | Check restartability, source/checkpoints, and window policy |
| `STOPPED` | Restartable if job/steps and business policy permit |
| `STARTING`/`STARTED` | May still be running or metadata stale; verify worker ownership |
| `STOPPING` | Wait for stop completion or reconcile |
| `ABANDONED` | Never treat as auto-restartable by default; follow dedicated runbook |
| `UNKNOWN` | Exact commit/state unknown; reconcile before acting |

**Never conclude a process is dead just from a manager timeout or stale `JobRepository` timestamp.** A remote-partitioning worker may still be running and committing. Restarting while old work is still active can leave two workers writing the same business key.

### Restartable at Two Levels

1. **Framework:** Does Spring Batch allow restart (status, `preventRestart`, step config, metadata)?
2. **Business policy:** Do data, schedule, downstream, approvals, and ownership allow a **late restart**?

Dispatch only when both pass.

## 8. Decision Matrix When Past the Window

| Scenario | Approach | Notes |
| --- | --- | --- |
| Before close, deadline remains | Restart/retry per budget | Must keep the same `JobInstance` |
| Past window, within recovery allowance | Audited late restart | Record SLA lateness |
| Past recovery deadline | Manual review/backfill | Never shift `businessDate` |
| Old period already published | Do not overwrite | Correction version / compensating run |
| Next period about to start | Serialize/queue or run in parallel if independent | Account for DB/worker capacity |
| Original source version lost | Never resume against new input | Fail recovery; schedule new reprocess |
| Metadata `STARTED` but worker unreachable | Reconcile status and ownership | Prevent duplicate executions |
| Broker/DB currently in outage | Backoff/hold; avoid restart storms | Wait for healthy dependencies |
| Regulatory hard stop | Stop/quarantine; request approval | Never "borrow" extra hours silently |
| Only publish SLA breached | May still complete late | Downstream consumes controlled late correction |

Thresholds are business/operational decisions, **never inferred automatically from Cron**.

## 9. Immutable Source Snapshots During Late Restarts

A common bug:

~~~text
JobExecution #8100:
  reads file V1 and checkpoints record 800000

05:00 upstream overwrites the same path with V2

JobExecution #8155 restarts:
  reads from record 800001 of V2

Output = prefix of V1 + suffix of V2
~~~

Numeric offset checkpoints can still appear "valid" while the output **no longer comes from one consistent source dataset**.

Requirements:

- Pin source object generation/version or an immutable URI when creating the `JobInstance`.
- Persist verifiable checksums, schemas, transform versions, and cutoffs for restart checks.
- For database readers, enforce consistent business snapshots, cutoffs, or version predicates.
- Keep partition ranges, names, and source identities deterministic across attempts.
- If snapshot V1 is gone, **never** swap in V2 and pretend it is a restart; run a new reprocess/backfill revision.
- For file writers, verify partial outputs, file offsets, and `ItemStream` semantics before appending.

**A checkpoint is only valid when its input is reproducible.**

## 10. Timezones, Business Calendars, and DST

Never derive `businessDate` from a worker's `LocalDate.now()` after a restart. For a Vietnam schedule:

~~~text
businessDate   = 2026-11-25
scheduledLocal = 2026-11-26 01:00 Asia/Ho_Chi_Minh
scheduledUtc   = 2026-11-25T18:00:00Z
sourceCutoff   = 2026-11-25T17:00:00Z
~~~

Store technical instants as `Instant`/UTC and policy timezones as `ZoneId`. `businessDate` is a business domain value, not an incidental clock reading.

In DST-observing regions, local wall-clock hours can be skipped or repeated; a `01:30` cron can behave differently depending on scheduler and date. Test DST transition days, market holidays, and bank calendars, separating **scheduled occurrence** from `businessDate`.

## 11. Scheduler Misfire Is Not `JobExecution FAILED`

~~~text
A. Scheduler down 01:00–02:00:
   01:00 trigger was missed (misfire).
   No JobExecution may exist yet.

B. Trigger fired and JobExecution #8100 FAILED:
   Requires Job restart, not just firing a misfire trigger.

C. Scheduler calls JobLauncher, response times out:
   JobExecution may already be STARTED.
   Must query JobRepository before calling again.
~~~

**Misfire:** scheduler missed a planned trigger. **Failed execution:** batch launched and failed. **Uncertain dispatch:** unclear whether the launcher received the request.

Before compensating for a trigger, ask: *does a `JobInstance` already exist for this business period, and if so, what are its real status and ownership?*

## 12. Kubernetes CronJob, Quartz, and Spring `@Scheduled`

| Tool | Owns | Does Not Do Automatically |
| --- | --- | --- |
| **Spring `@Scheduled`** | Invoking an in-process method on schedule | Durable distributed locks, Batch checkpoints |
| **Quartz** | Triggers/misfires and durable job store when configured | Does not replace `JobRepository` semantics |
| **Kubernetes CronJob** | Spawning Kubernetes Jobs per Cron | Does not auto-restart an old `JobInstance` |
| **Enterprise scheduler** | Dependencies, calendars, approvals, SLAs | Does not understand `ExecutionContext` |
| **Spring Batch `JobRepository`** | Persisting execution metadata/checkpoints | No built-in business recovery window |

With Kubernetes CronJob:

- `concurrencyPolicy` (`Allow`, `Forbid`, `Replace`) governs Kubernetes Jobs owned by that CronJob, not Spring Batch executions launched by other paths.
- `startingDeadlineSeconds` bounds how late a **missed schedule** may start—not the restart deadline of a `FAILED` `JobExecution`.
- `timeZone` (where supported) governs Cron interpretation, not `businessDate` parameters.
- `Replace` can terminate an old Job to start a new period—dangerous if worker `StepExecution`s are mid-processing or uncheckpointed.
- Kubernetes Job `backoffLimit` and Spring Batch job/chunk retries operate at completely different layers.

**Never rely solely on `Forbid` or a scheduler leader lock to prove two instances are not writing business outputs**: manual launches and lingering remote workers can still exist.

## 13. State Machine Coordinating Late Restarts

An application can maintain its own **business-run ledger** for coordination, though the ledger never replaces `JobRepository`:

~~~mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> RUNNING: Start window + launch PASS
    RUNNING --> SUCCEEDED: Job COMPLETED + output gate PASS
    RUNNING --> FAILED: Step/Job failure
    FAILED --> RECOVERY_ELIGIBLE: Policy, snapshot, ownership PASS
    FAILED --> MANUAL_REVIEW: Past deadline or uncertain state
    RECOVERY_ELIGIBLE --> RESTARTING: Durable claim + audit
    RESTARTING --> RUNNING: New JobExecution
    MANUAL_REVIEW --> RECOVERY_ELIGIBLE: Approved
    FAILED --> EXPIRED: Recovery forbidden
    SUCCEEDED --> [*]
    EXPIRED --> [*]
~~~

This is an **application-proposed state machine**, not a Spring Batch enum. Ledger states must be reconcilable with `JobRepository`.

Transition to `RECOVERY_ELIGIBLE` only when:

- The exact `JobInstance` and identifying parameters of the old period are located.
- The framework allows restart (status/restartability).
- No old `JobExecution`/worker is still running or in `UNKNOWN` ownership.
- `businessDate`, source snapshot, cutoff, and transform version are unchanged.
- The recovery window is open or an authorized approval exists.
- Outputs have not already been published in a way that replay would overwrite.
- DB, broker, and worker capacity can handle recovery without a retry storm.
- Overlap/dependencies with the next period are controlled.
- `requestedAt`, `reason`, `approvedBy`, and original deadline are recorded.

**Never write `RESTARTING` to the ledger and assume the restart launched.** The process can crash between updating the ledger and creating `JobExecution`; recovery dispatchers must verify real repository state.

## 14. `JobOperator.restart`: Resuming a Failed Execution

Spring Batch provides `JobOperator` to restart an existing execution ID. Spring Batch 5.x example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.stereotype.Service;

@Service
public final class ApprovedRestartService {

    private static final Logger log =
            LoggerFactory.getLogger(ApprovedRestartService.class);

    private final JobOperator operator;

    public ApprovedRestartService(JobOperator operator) {
        this.operator = operator;
    }

    public long restartApproved(
            long failedExecutionId, String approvalId)
            throws Exception {

        // Assumes policy, snapshot, JobRepository,
        // ownership, and durable claim are already verified.
        long newExecutionId =
                operator.restart(failedExecutionId);

        log.info(
            "event=late_restart_submitted oldId={} newId={} approval={}",
            failedExecutionId, newExecutionId, approvalId);

        return newExecutionId;
    }
}
~~~

**Limitations:** this snippet lacks real policy gates, authorization, distributed locking, and downstream checks. `JobOperator.restart` can reject executions that are `COMPLETED`, running, non-restartable, or unregistered; classify exceptions per your API version. The returned ID **does not prove the job `COMPLETED`**; monitor `JobRepository`.

If the call times out, **do not immediately call it again**. A new execution may have been created while the response dropped; query `JobRepository` by `JobInstance` first.

**Never substitute `startNextInstance` for `JobOperator.restart` just to avoid exceptions**: `startNextInstance` creates/advances to a next `JobInstance` via an incrementer, potentially processing a different data period.

## 15. `JobLauncher` with Original `JobParameters`

`JobLauncher.run(job, parameters)` takes the job and parameters; Spring Batch resolves the `JobInstance` from job name + identifying parameters.

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.launch.JobLauncher;

public final class ExplicitLaunchService {
    private final JobLauncher launcher;
    private final Job job;

    public ExplicitLaunchService(
            JobLauncher launcher, Job job) {
        this.launcher = launcher;
        this.job = job;
    }

    public JobExecution launch(JobParameters originalParameters)
            throws Exception {
        return launcher.run(job, originalParameters);
    }
}
~~~

This is a technical wrapper, **not a safe public restart endpoint**. You still need policy checks, ownership, `JobRepository` checks, authorization, and durable auditing.

If a rerun attaches an identifying `run.id=now`, it can create a new `JobInstance` and reprocess from the start. If the original `JobInstance` is already `COMPLETED`, Spring Batch normally blocks re-launching it. Never alter params ad hoc to force execution without a reprocessing contract.

## 16. Step Restartability, Completion, and Start Limits

Key factors to distinguish:

- `JobBuilder.preventRestart()` forbids restarting a `JobInstance`.
- Already-`COMPLETED` steps are normally skipped on restart by default; `allowStartIfComplete(true)` changes this.
- `startLimit` caps how many times a step may start per framework rules—distinct from the business recovery deadline.
- Reader/writer `ItemStream.open/update/close` must persist accurate checkpoints.
- Side-effecting tasklets must be idempotent if re-execution is possible.
- `JobRepository` metadata and business writes across two `DataSource`s are not atomic by default.

~~~text
extract     COMPLETED
transform   COMPLETED
publish     FAILED

Restart same instance:
  extract, transform follow Step completion policy
  publish resumes per Step/restart semantics
~~~

Never flip on `allowStartIfComplete(true)` "just in case" if a completed step already transferred funds, sent notifications, or emitted immutable outputs. If old staged outputs were lost, use an audited reprocess/revision policy rather than toggling flags arbitrarily.

## 17. Java Policy Gate for Recovery Windows

Policy decisions must use **fixed timestamps of the business run**, never recalculating from today's date:

~~~java
import java.time.Instant;
import java.util.Objects;

public final class LateRestartPolicy {

    public enum Decision {
        ALLOW,
        REQUIRE_APPROVAL,
        REJECT_PUBLISHED,
        REJECT_SOURCE_CHANGED,
        REJECT_OWNERSHIP_UNKNOWN
    }

    public record Context(
            Instant recoveryAllowedUntil,
            boolean sourceSnapshotMatches,
            boolean ownershipResolved,
            boolean outputAlreadyPublished,
            boolean lateApprovalGranted) {}

    public static Decision evaluate(
            Instant now, Context c) {
        Objects.requireNonNull(now);
        Objects.requireNonNull(c);
        Objects.requireNonNull(c.recoveryAllowedUntil());

        if (c.outputAlreadyPublished()) {
            return Decision.REJECT_PUBLISHED;
        }
        if (!c.sourceSnapshotMatches()) {
            return Decision.REJECT_SOURCE_CHANGED;
        }
        if (!c.ownershipResolved()) {
            return Decision.REJECT_OWNERSHIP_UNKNOWN;
        }
        if (now.isAfter(c.recoveryAllowedUntil())
                && !c.lateApprovalGranted()) {
            return Decision.REQUIRE_APPROVAL;
        }
        return Decision.ALLOW;
    }
}
~~~

**This is purely a domain decision**; it does not query/lock `JobRepository`, inspect `BatchStatus`, or enforce hard regulatory stops. `ALLOW` does not authorize dispatch until **a durable ownership claim** and framework preconditions pass.

In particular, `recoveryAllowedUntil` must be calculated from that period's schedule and persisted as an `Instant`. If every retry recalculates it from `LocalDate.now()`, the recovery window drifts endlessly.

## 18. Durable Ownership: Two Controllers Must Not Restart Together

~~~text
05:30 scheduler-recovery sees JobExecution FAILED
05:30 operator-dashboard also sees FAILED
05:30 both submit restart(oldExecutionId)
~~~

While the framework protects `JobInstance` state, network timeouts, stale metadata, and external side effects remain. Add run-level coordination keyed by `(jobName,businessDate,sourceVersion)`:

- Unique/conditional state transition `FAILED → RESTARTING`.
- Owner lease/claim and fencing generation when multiple controllers exist.
- Persist old execution ID, approval, reason, and original deadline.
- After dispatch, save the new execution ID and monitor it.
- On dispatch timeout, query `JobRepository` before retrying.
- Never treat an expired lease as proof that an old remote worker stopped.

Example SQL (**application schema, not a Spring Batch table**):

~~~sql
UPDATE business_run
SET scheduler_state = 'RESTARTING',
    recovery_owner = :controllerId,
    recovery_generation = recovery_generation + 1,
    restart_requested_at = now()
WHERE job_name = :jobName
  AND business_date = :businessDate
  AND source_version = :sourceVersion
  AND scheduler_state = 'FAILED'
RETURNING recovery_generation;
~~~

Only a successful row update grants the policy claim. Still, a **dual-system gap** exists between the `business_run` ledger and `JobRepository`; controllers must reconcile after crashes.

Never hold a DB row lock across a multi-hour job. Use durable state/leases with fencing, short transactions, and verification of actual worker ownership.

## 19. Window Closed Yet Remote Worker Remains `STARTED`

Example:

~~~text
03:58 manager dispatches partition P7
04:01 manager loses broker connection
04:02 manager times out waiting for reply
04:05 worker is still COMMITTING DB chunk P7
04:06 operator considers restarting the job
~~~

A manager timeout **does not prove the worker stopped**. Never assign the same partition to another worker while duplicate execution is possible.

Before restarting:

1. Check `JobRepository` status and `StepExecution`s.
2. Identify the worker instance, heartbeat/progress, and whether it may still be alive.
3. Inspect broker request/ACK/reply state and DB transaction/commit state.
4. Reconcile checkpoints, idempotency ledgers, and business outputs.
5. Allow retry/redispatch only once the old worker has stopped or proper fencing is active.
6. If metadata is stale `STARTED`/`UNKNOWN`, follow a repair runbook—never edit `BATCH_*` tables arbitrarily.

A `STARTED` `JobExecution` in the repository does not guarantee the process is alive; **a timeout does not guarantee it is dead either**.

## 20. Multi-Threaded Steps During Late Restarts

With multi-threaded chunk processing:

- Multiple chunks run inside one `StepExecution`, and commit order can vary.
- Readers/`ItemStream`s may not be thread-safe; `@StepScope` is per `StepExecution`, not per chunk thread.
- At the deadline, some chunks may still be in flight.
- Processors/writers can be re-invoked after retries or rollbacks.
- Step counters across multiple executions do not equal unique business records.
- A saturated JDBC pool can turn extra threads into a worse retry storm.

Safe late restarts require protecting **business operation identity** and proving input/checkpoint stability. If DB hot-row contention caused the slowdown, adding concurrency after the window can make the job **even slower**.

## 21. Local and Remote Partitioning on Restart

A `Partitioner` should produce **deterministic partition names and ranges**:

~~~text
partition-0000 → [0, 250000)
partition-0001 → [250000, 500000)
partition-0002 → [500000, 750000)
partition-0003 → [750000, 1000000)
~~~

Across restarts of the same `JobInstance`:

- Never change source generation or cutoff.
- Never repartition inputs in a way that invalidates checkpoints.
- Completed partitions follow framework completion semantics.
- Failed partitions retain clear recovery state without running on two workers simultaneously.
- Worker `ExecutionContext` retains range bounds and source identity.
- Per-partition outputs maintain idempotency and manifests.

~~~mermaid
flowchart TB
    M["Manager: businessDate D"] --> W0["P0 COMPLETED"]
    M --> W1["P1 FAILED"]
    M --> W2["P2 COMPLETED"]
    W1 --> R["Late restart failed work"]
    W0 --> O["Output / staging for D"]
    W2 --> O
    R --> O
    O --> G{"Global reconcile"}
    G -->|PASS| P["Publish D as late"]
~~~

Which exact `StepExecution`s re-run depends on Spring Batch, `PartitionHandler`, `StepExecutionSplitter`, and topology; test against your exact version.

**Remote partitioning:** replies lost after commit require idempotency + ownership, not just `JobOperator`. Workers may move to different JVMs on restart, yet logical partition identities must stay constant.

## 22. Remote Chunking: The Same Event Can Be Redelivered

~~~text
Manager sends chunk C42
Worker writes business DB and COMMITS
Reply C42 LOST
Manager times out
Late restart may send the same event to another worker
~~~

If a writer executes `balance = balance + delta` twice, balances double. Use stable business event IDs, unique ledgers/inboxes, and proper transactions; never use a chunk correlation ID as the domain idempotency key if a business event can move into a different chunk.

Separate **request order, worker processing order, and DB commit order**; FIFO brokers do not guarantee sequential business updates across concurrent workers.

## 23. DB Commit Right as the Window Closes

~~~text
03:59:59 writer UPDATE
04:00:00 start window closes
04:00:02 business DB COMMIT
04:00:03 JobRepository checkpoint
~~~

If the policy only restricts **new starts**, this is valid. If a hard execution deadline applies, enforce graceful stop early enough to drain chunks rather than killing the JVM at 04:00 sharp.

When the business DB and `JobRepository` use separate resource managers, metadata checkpoints **do not automatically commit atomically** with side effects. If a worker crashes between those two commits, restart can replay already-written items. Idempotency and reconciliation are mandatory.

**Never claim a chunk rolled back just because a worker died before logging completion.** The business commit may already have succeeded.

## 24. File Outputs: Resume or Create a New Output Attempt?

Writes to filesystems or object storage do not roll back automatically with Spring Batch chunk transactions. On a late restart:

- Staging files may contain bytes written past the last checkpoint.
- Workers may die before flush/close or upload completion.
- `FlatFileItemWriter`/`ItemStream` provides restart semantics that must be tested on your real filesystem.
- Two attempts of one partition may leave two files; never merge both blindly.
- Final files already consumed downstream must never be silently mutated.

~~~text
staging/
  settlement-2026-11-25/
    partition-0007/
      attempt-01/data.csv  # PARTIAL
      attempt-02/data.csv  # VALIDATED
~~~

**The finalizer selects exactly one validated attempt** per logical partition after verifying hashes, logical record counts, business-key diffs, and source snapshot. If output was already published, late corrections must produce a new version/manifest instead of overwriting the old path.

Never publish a partial file just to appear less late. Late but accurate output—flagged `late=true` with downstream correction acceptance—is better than corrupt early output.

## 25. Outbox and Non-Database Side Effects

A step that both updates a DB and sends to Kafka/RabbitMQ has a dual-write gap:

~~~text
Business DB COMMIT succeeds
Worker dies before broker publish
Scheduler triggers late restart
Unclear whether event was published
~~~

A **Transactional Outbox** stores the business change and event intent in one DB transaction, and a publisher emits post-commit. However, the publisher may still resend if the broker accepted the message while the ACK or `SENT` update was lost.

Requirements:

- Stable business event IDs preserved across restarts, never derived from `now()`.
- Consumer inbox/idempotency so external effects are never applied twice.
- Events tagged with exact `businessDate`/`sourceVersion`.
- Distinguish `JobExecution COMPLETED` from "all events published" when the publisher is asynchronous.
- Reconcile API/payment/email side effects since DB rollbacks cannot undo them.
- Enforce proper barriers/deadlines if downstream requires all events published before considering a period complete.

**Never enable `allowStartIfComplete(true)` just to resend a lost broker reply.** Reconcile and repair at the exact layer that failed.

## 26. When the Next Period Has Already Started

If period D is late when period D+1 becomes scheduled:

| Strategy | Use When | Risk |
| --- | --- | --- |
| Serialize D then D+1 | D+1 depends on D's closing balance | Backlog / D+1 SLA miss |
| Parallel D and D+1 | Data/outputs isolated, DB has capacity | Lock contention, ordering issues |
| Backfill queue | Multiple overdue business periods | Fairness, priority, retention |
| Correction/revision | Period D already published or source changed | Downstream must support versioning |
| Policy expire/skip | Contract explicitly permits skipping | Requires audit/compensation |

Independent daily analytics reports can run concurrently; jobs computing cumulative balances may **strictly require sequential execution**.

### Cluster-Wide Resource Budget

Concurrent periods compete for DB connections/locks, `JobRepository` writes, worker threads, broker throughput, and filesystem I/O. Adding workers to a late run during DB hot-row contention can slow down the new period too.

## 27. Estimating Recovery Time

Suppose 3 million logical records remain and the cluster can sustain 2,000 **unique committed items/s** while running alongside the new period:

\[
T_\mathrm{remaining}
\approx \frac{3{,}000{,}000}{2{,}000}
=1{,}500\ \mathrm{s}
=25\ \mathrm{minutes}
\]

This excludes startup, retries, tail partitions, checkpoints, and publication.

| Worker Plan | Useful Throughput | Time 3M/R | Assessment |
| --- | ---: | ---: | --- |
| 2 workers | 1,200/s | 41.7 min | Low contention, slow |
| 4 workers | 2,000/s | 25 min | Potentially balanced |
| 8 workers, DB lock-bound | 2,200/s | 22.7 min | Small marginal gain |
| 12 workers, retry storm | 1,500/s | 33.3 min | More workers run slower |

Numbers are **illustrative**, not Spring Batch benchmarks. If `now + estimatedRemaining + validationAndPublish` exceeds the recovery deadline, require approval/escalation instead of secretly moving the deadline.

**Useful throughput** counts valid committed business effects, excluding rolled-back or redelivered attempts.

## 28. Multi-Layer Retry Budgets and Restart Storms

A single fault can be retried by:

- Spring Batch item/chunk retry.
- Step/job restart.
- Scheduler misfire/launch retry.
- Kubernetes Job pod retries.
- Broker message redelivery.
- Outbox publisher retries.
- Manual operator restarts.

If every layer retries immediately and indefinitely, a newly recovered DB or broker can be hit with many times normal load.

### Recommended Policy

1. Separate transient errors (deadlocks, network) from permanent errors (schema mismatch, invalid input).
2. Bound chunk retries, roll back cleanly, and apply backoff + jitter.
3. Cap job restarts under a **business period retry budget**, never infinite loops.
4. On scheduler timeout, query `JobRepository` before re-dispatching.
5. Make message redelivery idempotent.
6. During DB/broker outages, pause intake instead of mass-restarting pods.
7. Alert and audit on retry exhaustion; never skip mandatory records just to reach `COMPLETED`.
8. An approval does not erase prior failure/retry history.
9. Bound manager outstanding work and worker executor queues.

Approving a late restart **does not automatically relax all deadlines or retry limits**.

## 29. Hard Deadlines and Graceful Stop

If business rules prohibit writes past 04:00, the scheduler must issue a **stop request**. `JobOperator.stop(executionId)` asks Spring Batch to stop along its lifecycle; it does not immediately interrupt an active DB transaction.

Requirements:

- Send stop early enough based on transaction/chunk latency.
- Track `STOPPING → STOPPED` and all worker `StepExecution`s.
- With remote partitioning, enforce stop/ownership policies in worker JVMs.
- Set Kubernetes termination grace periods above p99 chunk/rollback duration.
- Verify business commits around the cutoff before restarting.
- Never kill the JVM at 04:00 sharp and assume every chunk rolled back.

**Start window, execution hard stop, and recovery window can differ.** A job `STOPPED` at 04:00 may still restart at 05:30 if policy permits, or move to a correction workflow if the business ledger already closed.

Clock skew across nodes can shift deadlines/leases. Persist fixed `Instant`s, synchronize clocks properly, and use authoritative DB time for admission when needed.

## 30. Downstream Dependencies When Output Arrives Late

~~~mermaid
flowchart LR
    A["Ingest D"] --> B["Settlement D"]
    B --> C["Statement D"]
    C --> E["Partner delivery"]
    B --> F["Risk model D+1"]
~~~

When settlement D arrives late:

- Downstream may still be waiting for the readiness marker.
- It may have timed out and reported data unavailable.
- It may have run using stale/default data.
- It may have published a preliminary version requiring correction.
- Day D+1 may already have consumed an incomplete D closing state.

An immutable output manifest should contain:

~~~text
businessDate          = D
sourceGeneration      = V17
transformVersion      = v5
originalSlaAt         = 04:30
actualPublishedAt     = 06:12
late                  = true
publicationRevision   = 1
reconciliation        = PASS
~~~

Downstream consumers must handle versioning/correction semantics properly. Never mark delivery "on time" simply because the late restart reached `COMPLETED`. Partners with hard cutoffs may require manual compensation rather than automatically sending a late file.

## 31. SLA, SLO, and Recovery Metrics

Three perspectives:

| Perspective | Question |
| --- | --- |
| Correctness | Are results accurate, complete, and duplicate-free after restart? |
| Lateness | How late was publication compared to the original SLA? |
| Recovery | How long from failure/detection to restored/`COMPLETED`? |

Example:

~~~text
SLA original    : 04:30
Failure         : 03:51
Detected        : 03:55
Restart         : 05:30
Published       : 06:12

Lateness        : 102 minutes
Detection lag   : 4 minutes
Failure→Restart : 99 minutes
Post-restart    : 42 minutes
~~~

Numbers are illustrative. Define the MTTR end state carefully: job `COMPLETED` differs from downstream published. If a `JobExecution` is `COMPLETED` while reconciliation is `FAIL`, the incident **is not closed**.

Set alerts when approaching the recovery deadline, when D+1 is blocked by D, and when a late publication requires partner reconciliation.

## 32. At-Least-Once Scheduler Dispatch and `JobRepository` Sync

A trigger may be resent due to a network timeout:

~~~text
Scheduler calls JobLauncher for businessDate D
JobRepository creates JobExecution #8100
Response back to scheduler is lost
Scheduler retries launching period D
~~~

With accurate identifying parameters, Spring Batch detects running or completed instances. Always **handle the exception by re-querying state** rather than attaching a random `run.id` to force a new `JobInstance`.

Across multiple scheduler nodes:

- Use durable admission claims or distributed scheduler election.
- Ensure only one controller owns the restart decision for a business run.
- Upon `JobExecutionAlreadyRunningException` or similar errors, inspect `JobRepository` and worker status.
- Never alter identifying parameters to bypass duplicate guards.
- Never edit `BATCH_*` metadata directly without reconciliation.
- Monitor `JobRepository` DB pool and metadata load from worker partitions.

**At-least-once dispatch + stable run identity + durable reconciliation** is far more reliable than assuming a scheduler delivers exactly once over an infallible network.

## 33. Backfill When the Old Period Cannot Be Restarted

Choose a backfill/reprocess revision when:

1. The original source snapshot is gone.
2. Transform/schema changes are incompatible with saved checkpoints.
3. The `JobInstance` `COMPLETED` yet published bad output.
4. The business period closed its books and only accepts adjustments.
5. The recovery window expired and requires manual approval.
6. Checkpoints can no longer prove processing state.
7. Downstream requires a correction revision rather than overwriting.

~~~text
businessDate        = 2026-11-25
originalRun         = settlement-2026-11-25-rev1
reprocessRevision   = rev2
sourceGeneration    = V18-corrected
transformVersion    = v6
publicationMode     = correction
~~~

This is an **intentional new `JobInstance`**, not a restart of the same instance. Record lineage from the new revision back to the original run and clarify consumer idempotency. For cumulative balances, backfilling D may require recomputing subsequent periods sequentially rather than running all days in parallel.

## 34. Evidence Required Before Approving a Late Restart

| Category | What to Inspect |
| --- | --- |
| Run identity | `JobName`, `JobInstanceId`, `businessDate`, `sourceVersion` |
| Execution | Old `JobExecutionId`, `BatchStatus`, failed `Step` |
| Timing | `ScheduledAt`, `windowClose`, `originalSlaAt`, `recoveryAllowedUntil` |
| Ownership | Active worker executions, broker state, job manager |
| Checkpoint | Reader offsets, partition ranges, `ItemStream` state |
| Business effects | DB ledger, external API requests, outbox events |
| Output | File manifest, staging attempts, publication marker |
| Capacity | Active periods, worker/DB budgets, remaining throughput |
| Authorization | Requester, reason, approver, approval expiry |
| Recovery action | Restart same instance, revision, quarantine, cancel |

Auto-restarting a `FAILED` job can be permitted when the error is transient, the recovery window is open, the source is valid, ownership is clear, nothing was published, and the retry budget remains. For `UNKNOWN` status, source drift, hard stops, external payments, or published outputs, require manual review per risk policy.

**Approvals must rest on reviewable evidence**, not a blind "force restart" button and generic warning.

## 35. Structured Logs and Auditing for Late Restarts

Example request log:

~~~text
event=late_restart_requested
jobName=dailySettlementJob
jobInstanceId=7021
oldExecutionId=8100
businessDate=2026-11-25
sourceVersion=V17
scheduledAt=2026-11-25T18:00:00Z
originalSlaAt=2026-11-25T21:30:00Z
requestedAt=2026-11-25T22:30:00Z
policyDecision=ALLOW
approvalId=A-9201
requestId=retry-724
~~~

After dispatch:

~~~text
event=late_restart_submitted
oldExecutionId=8100
newExecutionId=8155
jobInstanceId=7021
recoveryGeneration=2
~~~

Logs should capture the original business period, source snapshot, old/new execution IDs, recovery owner/generation, reason, deadline, and output reconciliation. Timestamps and timezones depend on the specific schedule; values above are illustrative.

**Never use `JobExecutionId` as a business idempotency key**, since it changes on restart. Keep PII, tokens, and raw payloads out of debug logs.

## 36. Metrics for Schedules, Recovery, and SLA Lateness

| Suggested Metric | Meaning |
| --- | --- |
| `batch_scheduled_runs_total` | Expected scheduled periods |
| `batch_scheduler_misfires_total` | Missed triggers |
| `batch_launch_uncertain_total` | Dispatch timeouts |
| `batch_late_restart_requested_total` | Late restart requests |
| `batch_late_restart_allowed_total` | Policy passes |
| `batch_late_restart_rejected_total` | Policy rejections |
| `batch_recovery_wait_seconds` | Elapsed time from failure to restart |
| `batch_recovery_execution_seconds` | Restart to completion |
| `batch_publish_lateness_seconds` | Lateness against original SLA |
| `batch_active_business_periods` | Currently active periods |
| `batch_oldest_incomplete_period_age` | Age of oldest incomplete period |
| `batch_worker_active_partitions` | Active worker partitions |
| `batch_checkpoint_staleness_seconds` | Time since last checkpoint |
| `batch_reconciliation_failure_total` | Outputs failing validation |

Names are **suggestions**, not built-in Spring Batch metrics. Keep label cardinality bounded (`job`, `step`, `outcome`, `errorCategory`). Put exact `jobExecutionId`, `partitionName`, and `requestId` in logs rather than default Prometheus labels.

**Oldest incomplete business period** is especially valuable: all pods may report `READY` while the pipeline is still stuck on a period overdue by days.

## 37. Unit Testing Window Policies

For `LateRestartPolicy` in Section 17, JUnit 5 tests should verify time boundaries and risk guards:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class LateRestartPolicyTest {

    @Test
    void requiresApprovalAfterDeadline() {
        Instant deadline =
                Instant.parse("2026-11-25T21:00:00Z");

        var context = new LateRestartPolicy.Context(
                deadline, true, true, false, false);

        assertEquals(
                LateRestartPolicy.Decision.ALLOW,
                LateRestartPolicy.evaluate(deadline, context));

        assertEquals(
                LateRestartPolicy.Decision.REQUIRE_APPROVAL,
                LateRestartPolicy.evaluate(
                        deadline.plusSeconds(1), context));
    }

    @Test
    void publishedRunMustNotBeRestarted() {
        var context = new LateRestartPolicy.Context(
                Instant.parse("2026-11-25T23:00:00Z"),
                true, true, true, true);

        assertEquals(
                LateRestartPolicy.Decision.REJECT_PUBLISHED,
                LateRestartPolicy.evaluate(
                        Instant.parse("2026-11-25T22:00:00Z"),
                        context));
    }
}
~~~

This tests **the pure policy function**, not distributed locks or `JobRepository` behavior.

Add cases for: `now == deadline`, expired approval, source mismatch even when approved, `UNKNOWN` ownership while time remains, already-published output, DST transitions, two concurrent requests, and clock skew.

## 38. Spring Batch Integration Test: Same `JobInstance`

Test against a real `JobRepository`:

1. Seed input V17 and identifying parameters for `businessDate` D.
2. Run the job with a Step/Writer injected to fail after several chunks commit.
3. Assert the first `JobExecution` is `FAILED` and record the `JobInstance` ID.
4. Clear the fault and call `JobOperator.restart(oldExecutionId)`.
5. Assert the new execution belongs to **the same `JobInstance` ID**.
6. Assert completed steps do not re-run outside contract.
7. Assert checkpoints/restarts behave properly with zero duplicate business records.
8. Assert output/global reconciliation passes before publication.
9. Assert SLA lateness is recorded against the unchanged original deadline.
10. Assert changing source version between attempts causes the policy gate to fail.

Mocking `JobOperator` **does not prove** restarts work. Two jobs sharing `businessDate` with different identifying `run.id` values **do not** prove same-instance restart either.

## 39. Fault Injection with Distributed Workers

| Failure Window | What to Verify |
| --- | --- |
| Scheduler down at trigger | Misfire policy works without creating wrong instances |
| Launcher response lost | Re-query without minting a random `run.id` |
| DB crash before chunk commit | Clean rollback/retry |
| DB crash after business commit, before checkpoint | Idempotency on replay |
| Broker reply lost | No blind redispatch while old worker runs |
| Worker killed while step `RUNNING` | Ownership recovery and checkpoint integrity |
| `JobRepository` outage | Metadata vs. business DB reconciliation |
| Source overwritten | Snapshot mismatch fails cleanly |
| Two controllers restart together | Single durable claim wins |
| Recovery deadline expires | Escalates/manual review; no auto-launch |
| D+1 running | Overlap/serialization policy enforced |
| Outbox ACK unknown | Consumer deduplication |
| Partial file output | Do not publish; pick validated attempt |
| Commit marker written, response lost | Idempotent publish recovery |
| DST transition | Deterministic meaning per scheduled occurrence |
| Rolling deploy changes schema | Clear compatibility/reprocess policy |
| Hard stop mid-long-chunk | Stop/recovery honors transaction policy |

Tests must cross-check **`JobRepository`, broker/worker state, and business data**, not merely HTTP health or console logs.

## 40. Invariant Checklist for Late Restart Correctness

Any period D must maintain:

- Consistent business identity across attempts.
- Immutable source snapshot/cutoff on restart.
- Non-overlapping execution and partition ownership.
- Idempotent committed business operations.
- Single selected and validated output attempt/manifest.
- No re-emission of already-executed external side effects.
- Explicit versioning for downstream corrections/publications.
- Original SLA preserved to measure lateness accurately.
- Worker, concurrency, and DB budgets respected.
- Audited, time-bounded approvals and exceptions.
- Bounded retries that halt during dependency outages.
- Zero ad-hoc direct SQL metadata edits lacking a runbook.

**On-time scheduling does not prove accurate data, and accurate data does not erase an SLA breach.** Both must be measured independently.

## 41. Case Study: 24 Million Events in a 3-Hour Window

A financial firm runs `dailySettlementJob` to normalize **24,000,000 events** for business date D. The job uses remote partitioning, multiple worker JVMs, and PostgreSQL, publishing reports under an immutable manifest.

Schedule:

~~~text
Business period         : D = 2026-11-25
Start window            : 2026-11-26 01:00–04:00 (Asia/Ho_Chi_Minh)
Publish SLA             : 2026-11-26 04:30
Recovery allowed until  : 2026-11-26 07:00
Source snapshot         : settlement-D-V17
Partition count         : 24
Worker JVMs             : 8
~~~

Ideal throughput required to finish in three hours:

\[
R_{\mathrm{required}}
=\frac{24{,}000{,}000}{3\times3600}
\approx 2{,}222\ \mathrm{events/s}
\]

This is an **ideal lower bound** excluding startup, retries, tail partitions, reconciliation, and publishing. The system needs headroom.

### Incident

~~~text
01:00  Scheduler dispatches businessDate D
01:03  JobExecution #8100 STARTED
03:50  18M events committed, 6M remaining
03:51  Shared DB outage causes a worker partition to FAIL
03:57  Manager marks JobExecution FAILED
04:00  Start window closes
04:30  Publish SLA breached
05:20  Database recovers
05:30  Operator review and policy gate PASS
05:32  JobOperator.restart(#8100) → JobExecution #8155
~~~

**Pre-restart checks:** 18M committed events have business idempotency; partition ranges and `JobRepository` checkpoints align; all old workers stopped; snapshot V17 intact; no final manifest `COMMITTED`; recovery time precedes `recoveryAllowedUntil`.

### Estimating the Remaining Work

Assuming 6 million uncommitted events and realistic useful restart throughput of 2,500 events/s:

\[
T_{\mathrm{remaining}}
=\frac{6{,}000{,}000}{2{,}500}
=2{,}400\ \mathrm{s}=40\ \mathrm{minutes}
\]

If the restart starts at 05:32, processing finishes around 06:12. Allowing 13 minutes for validation and 5 minutes for publishing, output commits around **06:30**—**2 hours late** against the 04:30 SLA.

This is an **illustrative model**, not a guarantee. Tail partitions, lock waits, retry overhead, and queue lag can stretch duration further.

### Why Restart Anyway?

Business policy permits recovery until 07:00 and downstream honors a late-correction contract. Instead of re-running all 24 million events as a new instance, resume via tested checkpoint/step restart behavior. Downstream receives a manifest with `businessDate=D`, `late=true`, `actualPublishedAt=06:30`, and `reconciliation=PASS`.

### What If Snapshot V17 Were Gone?

The operator must not "resume" using source V18 merely because the path matches. Switch to a **manual reprocess revision** with immutable V18, fresh reconciliation, and separate approval.

### What If Period D+1 Needs D's Closing Balance?

Never let D+1 consume an incomplete D closing balance. Either serialize by period or emit downstream corrections/replays under a verified contract—never run an order-dependent job concurrently just because idle workers are available.

### Illustrative Benchmark Table

| Option | Useful Post-Restart Throughput | 6M/R | Business Impact |
| --- | ---: | ---: | --- |
| 2 workers | 1,400/s | 71.4 min | Low DB locking, dangerously close to recovery deadline |
| 4 workers | 2,100/s | 47.6 min | Moderate headroom |
| 8 workers | 2,500/s | 40.0 min | Matches scenario assumptions |
| 12 workers, DB hot row | 2,300/s | 43.5 min | Negative scaling from contention |
| New `JobInstance` re-running 24M | Higher attempts | Not comparable via 6M/R | Risks duplicate business effects |

Numbers are purely **illustrative**. Decisions must rest on useful throughput and data correctness, not raw invocation counts.

### Incident Closure Criteria

- New `JobExecution` `COMPLETED` on the right `JobInstance`.
- Reconciliation shows zero missing or duplicate business events.
- Output checksum/manifest passes.
- Downstream accepted late delivery for the right business date and revision.
- The 120-minute SLA breach is logged and escalated.
- DB outage root cause, recovery timeline, and preventive actions documented.

**Case study takeaway:** a late restart can rescue data accuracy and fulfill business obligations, yet **never turns a late period into an on-time one**.

## 42. Runbook for Restarting After the Run Window

When receiving a `FAILED` alert after `windowClose`, execute step-by-step instead of hitting retry immediately.

**Step 1 — Lock down identity.** Record job name, `JobInstanceId`, old `JobExecutionId`, identifying params, `businessDate`, source snapshot/cutoff, and original schedule.

**Step 2 — Distinguish trigger vs. execution.** Was it a scheduler misfire that never launched, a `FAILED`/`STOPPED` `JobExecution`, or an `UNKNOWN` dispatch? Never treat all three identically.

**Step 3 — Verify real state.** Inspect `JobRepository` status, active `StepExecution`s, remote workers, broker pending/ACK/reply state, and DB commits. Never equate a timeout with a stopped worker.

**Step 4 — Check policy.** Has the start window closed? Is there a hard stop? Is `recoveryAllowedUntil` still valid? Is SLA breached? Which approvals are required?

**Step 5 — Verify source and checkpoints.** Immutable source generation, partition ranges, `ExecutionContext`, reader offsets, step completion, and transform compatibility.

**Step 6 — Assess side effects.** Business DB/outbox/consumer inbox, external APIs, files/staging/output manifests. If output was already published, switch to the correction/reprocess policy.

**Step 7 — Check capacity.** Is D+1 running? Inspect DB pools/lock waits, worker concurrency, remaining ETA, and publication lag.

**Step 8 — Claim and dispatch.** Acquire durable run-level claim, audit approval, and call `JobOperator.restart(oldExecutionId)` once per workflow; on `UNKNOWN` response, re-query.

**Step 9 — Monitor recovery.** New execution ID, step status/progress, rollbacks/retries, resource pressure, deadline, and downstream dependencies.

**Step 10 — Reconcile.** Business keys/amounts, `JobRepository`, outbox, output files/hashes/manifests, and duplicate side effects—not merely `JobExecution` `COMPLETED`.

**Step 11 — Publish and notify.** Emit late output with exact `businessDate` and correction version; notify SLA breach and downstream handling.

**Step 12 — Close incident with evidence.** Store timeline, root cause, approvals, final artifact identity, reproduction/fault tests, and follow-up improvements.

### Actions to Avoid

- Adding `run.id=now` so the launcher accepts the request.
- Changing `businessDate` to the restart date.
- Reading "latest" input instead of the sealed source snapshot.
- Scaling workers indefinitely when DB lock-bound.
- Re-enabling a `COMPLETED` step without idempotency.
- Directly editing `BATCH_*` metadata to flip `STARTED` to `FAILED`.
- Marking a late publication as within SLA.
- Sending output files while reconciliation is `FAIL`.
- Restarting twice after the first request timed out without querying `JobRepository`.

## 43. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Once the start window closes, Spring Batch forbids restarts." | Framework restarts and scheduling policies are separate systems. |
| "Window closing at 04:00 rolls back all transactions at 04:00." | Only happens if the app implements a hard-stop protocol, never automatically. |
| "Job `COMPLETED` at 06:00 means the 04:30 SLA was met." | The original SLA was already breached. |
| "A scheduler misfire equals `JobExecution FAILED`." | A misfire may have created no execution at all. |
| "CronJob `startingDeadlineSeconds` limits `JobOperator` restart." | It governs delayed CronJob starts, not Batch recovery. |
| "`concurrencyPolicy: Forbid` is a distributed lock for all Batch instances." | Scoped only to Jobs of that single Kubernetes CronJob. |
| "`Replace` kills the old job without correctness risk." | Workers/chunks may still commit or leave metadata stale. |
| "Adding `run.id` restarts cleanly." | Usually creates a different `JobInstance`. |
| "Swapping source V1 for V2 and resuming offsets works." | Produces mixed-snapshot output. |
| "`FAILED` always means no side effects committed." | Earlier chunks may already have committed. |
| "`STARTED` after timeout proves the worker is alive." | Metadata may simply be stale. |
| "`STARTED` after timeout proves the worker is dead." | The worker may still be running; reconcile first. |
| "`JobRepository` alone gives distributed leases for all workers." | Topology-appropriate ownership/recovery is still needed. |
| "`allowStartIfComplete` is safe for every Step." | Can trigger external side effects twice. |
| "Raising concurrency catches up faster." | DB contention/locks can rise and lower throughput. |
| "Message ACK and DB commit share one transaction." | Not atomic by default. |
| "No need to inspect output files after restart." | File writes do not roll back like JDBC transactions. |
| "`JobExecution COMPLETED` means all outbox events published." | Async publishers may still have a backlog. |
| "Approving a late restart resets the deadline." | Approval authorizes recovery, not erasing an SLA breach. |
| "Backfill is restarting the old `JobInstance`." | Usually a new reprocess/run revision with lineage. |

## 44. Production Deployment Checklist

- [ ] Start window, execution hard stop, business cutoff, SLA, and recovery deadline clearly defined.
- [ ] Original scheduled occurrence saved as an `Instant` with `ZoneId`/business calendar.
- [ ] `businessDate` never derived from the current clock during restarts.
- [ ] Identifying `JobParameters` preserve exact period and source snapshot.
- [ ] Immutable source identity/manifest and transform version enforced.
- [ ] `JobInstance` and `JobExecution` checked prior to dispatch.
- [ ] Scheduler misfires, `UNKNOWN` launches, and Batch `FAILED` handled distinctly.
- [ ] Never force a new `JobInstance` via random identifying `run.id`.
- [ ] Verified `preventRestart`, `allowStartIfComplete`, `startLimit`, and `ItemStream` state.
- [ ] Durable policy gate, approval, claims, and recovery generation/fencing implemented where needed.
- [ ] Two concurrent controllers cannot create overlapping active writers.
- [ ] Old remote workers/partitions verified stopped or safely fenced.
- [ ] Source snapshot/cutoff and partition ranges stay stable across attempts.
- [ ] Chunk writes and idempotent business effects tested across rollbacks and crashes.
- [ ] Remote chunking duplicate requests do not duplicate domain events.
- [ ] File writers use attempt paths and global reconciliation before publishing.
- [ ] Outbox and external API effects have idempotency and reconciliation.
- [ ] Recovery ETA includes validation and publication, not processing alone.
- [ ] Clear dependency/concurrency policy between periods D and D+1.
- [ ] DB/worker/broker capacity budgets calculated cluster-wide.
- [ ] Multi-layer retries have budgets/backoff/jitter to prevent restart storms.
- [ ] Hard-stop/termination policy tested with long chunks.
- [ ] Alerts configured ahead of recovery deadlines and on growing period backlogs.
- [ ] SLA lateness tracked against original deadlines without cosmetic edits.
- [ ] Late outputs include `businessDate`, `sourceVersion`, revision, and immutable manifest.
- [ ] Operator dashboard displays evidence and approvals before restart.
- [ ] Runbooks and audits record old/new execution IDs, requester, and outcome.
- [ ] Unit tests cover window/timezone boundaries and overlap rules.
- [ ] Integration tests verify restarting **the same `JobInstance`** via `JobRepository`.
- [ ] Fault injection tested before/after DB commit, broker reply, file close, and publish.
- [ ] Never equate `JobExecution COMPLETED` with end-to-end downstream correctness.
- [ ] A run closes only once business reconciliation and publication pass.

## 45. Self-Check Questions

**1. The start window closes at 04:00; a job that `STARTED` at 03:55 is still running at 04:10. Is that automatically wrong?**

No. If 04:00 is only a **start window**, the job may continue. If a hard execution deadline exists, an explicit stop policy is required.

**2. A job `FAILED` at 03:51 and the operator restarts it at 05:30. Which `businessDate` should it use?**

The original business date of the failed `JobInstance`, never recalculated from the 05:30 clock.

**3. Why is `JobOperator.restart` different from `JobLauncher` with a new `run.id`?**

`restart` resumes an existing `JobInstance` by execution ID; a random identifying `run.id` creates a brand-new `JobInstance` and processes from scratch.

**4. A new `JobExecution` shares the same `JobInstanceId` as the old execution. What does that prove?**

It shows the framework treated them as the same logical `JobInstance`. It does not by itself prove data or external side effects are accurate; reconciliation is still required.

**5. The scheduler was down at 01:00 and zero `JobExecution`s exist. Is this a failed job or a misfire?**

It is a missed schedule trigger / misfire under scheduler semantics, not a Spring Batch job failure.

**6. Why does a startup response timeout not prove the launcher failed?**

`JobRepository` may already have created the execution while the network response dropped. Re-query before retrying.

**7. Should a `STARTED` `JobExecution` be auto-restarted after a manager timeout?**

Not automatically. Old workers may still be running or have committed; reconcile ownership and state first.

**8. Why must the source file version not change on restart?**

Checkpoint offsets and partitions were computed over the old snapshot. Changing sources mid-flight produces hybrid mixed-version output.

**9. When should you backfill instead of restarting?**

When source/transform compatibility broke, the old period already published, checkpoints are corrupted, or business policy requires a correction revision.

**10. If the publish step `COMPLETED` in the old execution, should you enable `allowStartIfComplete` to resend?**

Not by default. That can create duplicate side effects; inspect publication ledgers/outboxes and revision contracts first.

**11. Why can a late-running job slow down the next period?**

Both periods contend for DB connections, locks, worker threads, queues, and downstream quotas; some periods also have sequential dependencies.

**12. A worker committed to the DB, then the broker reply was lost. What risk does restart carry?**

The business event may be reprocessed, causing duplicates unless stable event IDs, ledgers/inboxes, or idempotent writers are used.

**13. Can you report SLA PASS if the job finishes at 06:12 against a 04:30 deadline?**

No. The job may be data-correct yet 102 minutes late; record both metrics independently.

**14. Does Kubernetes CronJob `Forbid` replace a business run lock?**

No. It only restricts Kubernetes Jobs inside that CronJob, not manual or remote Batch launches.

**15. Does a worker reporting liveness UP prove its `StepExecution` is progressing?**

No. The worker may be alive yet stuck on a DB lock; inspect step progress, checkpoints, broker metrics, and DB metrics.

**16. When can late restarts be automated relatively safely?**

When the failure is transient, input/version are immutable, the job is restartable, ownership is clear, nothing was published, retry budget remains, resources suffice, and policy allows it.

**17. Why does approving a late restart not erase an SLA breach?**

Approval authorizes post-window data recovery; it does not alter the original contractual deadline.

**18. What defines closing an incident successfully?**

The same `JobInstance` recovered cleanly, business data has zero missing/duplicate records, outputs/side effects are reconciled, downstream received the right revision, and lateness is clearly reported.

---

**Key Takeaway:** **Restarting after the run window is a business recovery policy decision, not an automatic side effect of Cron.** Spring Batch lets a `JobInstance` resume under a new `JobExecution` when state and checkpoints align; the scheduler must distinguish missed triggers from failed executions. On a late restart, preserve **`businessDate`, identifying parameters, and immutable source snapshots**, verify worker ownership, prevent duplicate side effects, coordinate with the next period, budget capacity, and publish only after reconciliation. Outputs can still be accurate despite missing an SLA: preserve the original deadline, report lateness honestly, and recover with full auditing instead of minting new `JobInstance`s or shifting schedules to hide issues.
