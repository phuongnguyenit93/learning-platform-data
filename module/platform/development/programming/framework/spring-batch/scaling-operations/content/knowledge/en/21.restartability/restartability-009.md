# Distinguishing Restart and Rerun

## 1. Why Must We Distinguish Them?

A Spring Batch job imports 20 million invoices across four partitions. After 50 minutes, three partitions complete while the fourth hits a database error. An operator clicks **Run** again. Will the system resume only the missing portion, or re-read all 20 million invoices from scratch?

The answer **does not depend on whether a button is labeled "Run," "Retry," or "Rerun,"**—it depends on **`JobInstance`**, **identifying `JobParameters`**, the previous run's status, and Spring Batch restart configuration.

- **Restart:** attempting to resume a **JobInstance that previously ran but did not finish successfully**, creating a **new JobExecution for that exact JobInstance**. The framework uses `StepExecution` history and `ExecutionContext` to decide which steps need to rerun, which completed steps are skipped, and where readers can restore checkpoints.
- **Rerun:** in this lesson, **intentionally reprocessing work under a new JobInstance**, typically via new identifying parameters. It does not inherit checkpoints from the old JobInstance by default, so steps execute per the new run's flow.
- **Retry:** retrying an operation/item/chunk within the same run per fault-tolerance policy; **not synonymous** with restarting a Job.
- **Replay/backfill/correction:** business terms for reprocessing data or fixing results; may be executed using a new JobInstance, though not an inherent technical status inside Spring Batch.

This topic belongs to the **Restartability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. When scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed workers, choosing wrongly between restart and rerun can cause **millions of duplicate records, repeated side effects, snapshot mismatches, or sudden load spikes**.

### Learning Objectives

After this lesson, you will be able to:

1. Identify `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` accurately.
2. Predict behavior when launching a job again with the **same** or **different identifying parameters**.
3. Know when Spring Batch permits restarts, rejects an already-completed job, or starts a new run.
4. Design readers/writers and partition identities so **restarts neither drop nor duplicate data**.
5. Distinguish how to re-operate jobs in multi-threaded, partitioned, and remote processing environments.
6. Build runbooks, tests, and choose between restart, rerun, and correction based on actual data state.

## 2. Four Critical Metadata Entities

### 2.1. JobInstance: A Logical Unit of Work with One Set of Identifying Parameters

Spring Batch identifies a `JobInstance` by **Job name plus identifying JobParameters**. For example:

```text
Job name: monthlyInvoiceImportJob
Identifying parameters:
  businessBatchId = billing-2026-11
  manifestId      = manifest-2026-11-v1

=> One JobInstance represents this exact batch of data.
```

**Non-identifying** parameters can supply operational options, yet **changing them does not create a new JobInstance**. To intentionally rerun under a new JobInstance, at least **one identifying parameter** or the job name must differ by design. Conversely, adding a `run.id` parameter merely to bypass an "already complete" error can reprocess all historical data unintentionally.

### 2.2. JobExecution: One Attempt to Execute a JobInstance

A single `JobInstance` can have multiple `JobExecution` runs when a prior run ended `FAILED` or `STOPPED` and is eligible for restart. Each JobExecution has its own `JOB_EXECUTION_ID`, start/end times, status, and errors.

```text
JobInstance #100: monthlyInvoiceImportJob + manifest-v1
|
+-- JobExecution #501 -> FAILED
|
+-- JobExecution #502 -> COMPLETED  (restart of #501)

JobInstance #101: monthlyInvoiceImportJob + manifest-v1 + reprocessId=2
|
+-- JobExecution #503 -> COMPLETED  (rerun as a new instance)
```

In this example, `#502` is not a new JobInstance. By contrast, `#503` is the first run of a **different JobInstance**, even if configured to read the same snapshot.

### 2.3. StepExecution: Status of Each Step Within Each Execution

Each executed step gets a `StepExecution` recording `STEP_NAME`, `STATUS`, `EXIT_CODE`, `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, and more. Step name is a **logical identifier**, not necessarily the Java method name or Spring bean name.

On restart, Spring Batch inspects step history **within the same JobInstance**. Steps already `COMPLETED` are typically **not executed again** by default; steps needing execution are restored according to framework rules and step configuration.

### 2.4. ExecutionContext: Checkpoint Data for Recovery

`ExecutionContext` is state persisted in `JobRepository` to support restarts, such as:

- Committed item read position.
- File/partition IDs and controlled offsets.
- `ItemStream` metadata needed to reopen readers/writers.
- Small progress values tied to the step.

Never place large raw payloads, passwords, access tokens, entire manifests, or non-serializable objects in `ExecutionContext`. **Having checkpoint metadata does not mean every external side effect is exactly-once**: DB transactions, brokers, HTTP APIs, and file outputs can span separate commit boundaries.

## 3. Comparison Table: Restart vs. Rerun

| Criterion | **Restart** | **Rerun** (New JobInstance) |
| --- | --- | --- |
| Goal | Complete unfinished work | Intentionally reprocess a batch or run a new batch |
| JobInstance | **Same** | **Different** |
| JobExecution | **Created anew** for old JobInstance | Creates first JobExecution of the new JobInstance |
| Identifying JobParameters | Keeps same JobInstance identity | Changes at least one identifying parameter or Job name |
| Step already `COMPLETED` in old instance | Normally does not rerun | Has no `COMPLETED` status from old instance to auto-skip |
| `FAILED` Step | Can rerun from valid checkpoint | Starts as fresh work per flow |
| Old `ExecutionContext` | Used by framework for restart where applicable | Not inherited from another instance |
| Source data | **Must be the exact old dataset** | May use same snapshot to reprocess, or a new snapshot as required |
| Primary risk | Bad checkpoint, post-commit side effects, code/reader drift | Duplicate writes or doubled effects from redoing work |
| Framework requirements | Job restartable, valid status and metadata | New JobInstance, valid parameters, no launch rule conflicts |
| Decision owner | Operator after fixing failure or restart mechanism | Business/operations wanting a separate processing run |

**Important:** "Rerun" is a business/operational term; **it is not a `BatchStatus` nor a single API button with uniform semantics across all apps**. Some UIs label `restart` as "rerun," while others append `run.id` and always create new JobInstances. Inspect **JobInstance ID and identifying parameters** rather than guessing from UI labels.

### 3.1. State Transition Diagram

```mermaid
flowchart TB
    J["JobInstance A: manifest-v1"] --> E1["JobExecution #1"]
    E1 --> F{"Terminal status?"}
    F -->|FAILED or STOPPED and restartable| R["Restart with same identifying parameters"]
    R --> E2["JobExecution #2 in JobInstance A"]
    F -->|COMPLETED| C["Do not restart same JobInstance A"]
    E2 --> C2["COMPLETED if processing succeeds"]
    C --> N["Intentional rerun: new identifying parameter"]
    C2 --> N
    N --> J2["JobInstance B"]
    J2 --> E3["JobExecution #3: executes flow from start"]
```

Not every status can be restarted. Active `STARTED`/`STARTING`, unfinished `STOPPING`, or `ABANDONED` runs are not cases for automatically resuming like a standard `FAILED` run.

## 4. Same-JobInstance Example: Failure Then Restart

An invoice-processing job has three steps:

```text
monthlyInvoiceImportJob
  1. captureSourceStep
  2. normalizeInvoicesStep
  3. publishSnapshotStep
```

Suppose the first run does:

| Step | JobExecution #501 Result | Affected Data |
| --- | --- | --- |
| `captureSourceStep` | COMPLETED | Input snapshot `manifest-v1` locked |
| `normalizeInvoicesStep` | FAILED | 800,000/1,000,000 records committed in prior chunks |
| `publishSnapshotStep` | Not run | Snapshot not yet published |
| **JobExecution #501** | **FAILED** | No final data published yet |

After fixing the root cause and restarting **the same JobInstance**:

| Step | JobExecution #502 | Why |
| --- | --- | --- |
| `captureSourceStep` | Normally does not re-execute | Already `COMPLETED` in prior run |
| `normalizeInvoicesStep` | Reruns/resumes with valid checkpoint state | Previously `FAILED` |
| `publishSnapshotStep` | Runs once normalization succeeds | Had not run previously |
| **JobExecution #502** | **COMPLETED** if whole job succeeds | Same JobInstance, different execution attempt |

**"Skipping a completed step" does not mean Spring Batch creates a new step with `BatchStatus.SKIPPED`.** Normally the framework simply does not re-execute that step; when analyzing history, inspect `StepExecution` records across **all JobExecutions of the JobInstance**.

### 4.1. Committed Chunks Are Not Rolled Back Job-Wide

If 800,000 records already committed across earlier chunks before normalization failed, **restarting does not undo those commits**, and the writer may reprocess some items around the failure point. You must have **unique business keys/idempotent writes**, proper transactions, and output reconciliation.

Likewise in parallel steps or partitioning, a `COMPLETED` branch is not rolled back when another branch ends `FAILED`. Never treat restart as a job-wide transaction.

## 5. New-JobInstance Example: Intentional Rerun

If `monthlyInvoiceImportJob`'s JobInstance already `COMPLETED` yet business requires **recomputing all invoices** after a tax rule change, that is a rerun/reprocess:

```text
JobInstance A:
  jobName=monthlyInvoiceImportJob
  businessBatchId=billing-2026-11
  manifestId=manifest-v1
  reprocessId=1
  -> COMPLETED

JobInstance B:
  jobName=monthlyInvoiceImportJob
  businessBatchId=billing-2026-11
  manifestId=manifest-v1
  reprocessId=2
  -> runs all eligible steps in B's flow
```

Both instances may read the same manifest, yet **must not blindly publish the same output twice**. Decide:

- Does the recalculation **replace** the prior batch's results or create a parallel version?
- Does the writer key on `businessBatchId + invoiceId`/version to prevent duplication?
- Do previously emitted events, emails, payments, or files need compensation or retraction?
- Are input snapshots, code versions, and historical lookup tables preserved?
- Who authorizes reruns and signs off on reconciliation before publishing?

If inputs changed, a new rerun can yield different results from JobInstance A even with unchanged job code; explicitly define the new work's snapshot/version.

### 5.1. Never Add `run.id` Arbitrarily to "Fix Restart Errors"

If `run.id` is marked **identifying** and incremented from 1 to 2, that creates a **new JobInstance**. Doing so can cause steps `COMPLETED` in the old instance to **rerun** and readers **not to restore old checkpoints**.

Using `RunIdIncrementer` or `startNextInstance(...)` is fine for creating a new JobInstance **when that is genuinely the goal**, not as a "resume from failure" command. Even on a restartable job, an incrementer incrementing identifying parameters always changes identity.

## 6. Identifying JobParameters: The Decisive Choice

### 6.1. Java Example Distinguishing Identity

Pattern using Spring Batch 5.x APIs:

```java
JobParameters firstParameters = new JobParametersBuilder()
        .addString("businessBatchId", "billing-2026-11", true)
        .addString("manifestId", "manifest-v1", true)
        .addLong("reprocessId", 1L, true)
        .addString("requestedBy", "scheduler", false)
        .toJobParameters();

// Same Job name + same identifying parameters: JobInstance A.
// Changing requestedBy (non-identifying) does not create a new JobInstance.

JobParameters rerunParameters = new JobParametersBuilder()
        .addString("businessBatchId", "billing-2026-11", true)
        .addString("manifestId", "manifest-v1", true)
        .addLong("reprocessId", 2L, true)
        .addString("requestedBy", "operator", false)
        .toJobParameters();

// reprocessId is identifying and differs: JobInstance B.
```

**Never put** passwords, access tokens, or PII into `JobParameters`: they are persisted in batch metadata and may appear in logs/dashboards. For large manifests, pass `manifestId` rather than millions of source records.

### 6.2. Illustrating Launch, Restart, and Rerun

```java
// Path 1: initial launch.
JobExecution first = jobLauncher.run(
        monthlyInvoiceImportJob, firstParameters);

// Suppose first ended FAILED/STOPPED and Job is restartable.
// Path 2: restart same JobInstance, creating a new JobExecution.
JobExecution restarted = jobLauncher.run(
        monthlyInvoiceImportJob, firstParameters);

// Or use JobOperator to restart a failed/stopped execution:
// long restartedExecutionId = jobOperator.restart(first.getId());

// Path 3: intentional rerun, a new JobInstance.
JobExecution rerun = jobLauncher.run(
        monthlyInvoiceImportJob, rerunParameters);
```

This snippet illustrates the sequence—**never call restart while `first` is still running**. `JobOperator.restart(executionId)` and operational APIs depend on Job status, repository/launcher configuration, and version. When restarting an instance, keep **business parameters and snapshots stable**; prefer Spring Batch's built-in restart mechanisms over minting new params.

**If the first run already `COMPLETED`**, calling `jobLauncher.run(job, firstParameters)` **is not a rerun**: Spring Batch normally rejects it with `JobInstanceAlreadyCompleteException`. To run again from scratch, define a new JobInstance with its own identity rather than hand-editing historical status.

### 6.3. Behavior Matrix by Parameters

| Previous Status | Launch Parameters | Typical Outcome |
| --- | --- | --- |
| JobInstance does not exist | New identifying | Creates new JobInstance and JobExecution |
| JobInstance A `FAILED` | **Same identifying** + restartable | Creates new JobExecution for A, recovers |
| JobInstance A `STOPPED` | **Same identifying** + restartable | Can restart per flow/step policy |
| JobInstance A `COMPLETED` | **Same identifying** | Normally rejected: `JobInstanceAlreadyCompleteException` |
| JobInstance A `STARTED` still active | **Same identifying** | Normally rejected: `JobExecutionAlreadyRunningException` |
| JobInstance A `FAILED` | **Different** identifying | Creates new JobInstance; **does not** resume A's checkpoints |
| JobInstance A `COMPLETED` | **Different** identifying | Creates new JobInstance to reprocess or run a new batch |
| Any JobInstance A | Only **non-identifying** parameter changes | Remains identity A; cannot be used to force a fresh rerun |

You may encounter `JobRestartException`, `JobParametersInvalidException`, `JobInstanceAlreadyCompleteException`, or `JobExecutionAlreadyRunningException` depending on the case. Never catch generic errors and automatically append an identifying `run.id` to retry: that can accidentally **turn a restart into a rerun**.

## 7. How Does Spring Batch Decide Which Steps Rerun?

Spring Batch looks at **the history of each step name within the same JobInstance**, its latest status, and step configuration. Key options that govern behavior:

### 7.1. `allowStartIfComplete(true)`

By default, a `COMPLETED` step does not rerun on restart. With `allowStartIfComplete(true)`, Spring Batch can **rerun the step even though it previously completed** whenever flow passes through it during restart.

```java
@Bean
Step refreshReferenceDataStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        Tasklet refreshTasklet) {

    return new StepBuilder("refreshReferenceDataStep", repository)
            .tasklet(refreshTasklet, transactionManager)
            .allowStartIfComplete(true)
            .build();
}
```

Enable this only when the step is genuinely **repeatable/idempotent** or business rules require refreshing cache/reference data on each JobExecution. If the step sends invoices, debits accounts, or publishes non-idempotent files, re-enabling it can be very dangerous.

### 7.2. `startLimit` and `preventRestart()`

`startLimit(n)` caps how many times a step may start **within the same JobInstance** under framework mechanics; it is not synonymous with chunk `retryLimit`. Setting too low a step limit can block restarts even after infrastructure issues are fixed.

`preventRestart()` on a Job explicitly disables restarting a started JobInstance. Weigh this carefully for large chunked/partitioned workloads: losing restartability can force full reruns, raising cost and risk.

```java
Job nonRestartableJob = new JobBuilder("nonRestartableJob", repository)
        .start(onlyStep)
        .preventRestart()
        .build();
```

**A non-restartable job can still run as a new JobInstance** if identifying parameters differ and the job is valid; this is not a license to blindly rerun when the old instance's state is unclear.

### 7.3. `.end()`, `.fail()`, and `.stopAndRestart(...)`

When configuring flow transitions, distinguish Job outcomes:

| Transition Config | Meaning | Operational Consequence |
| --- | --- | --- |
| Step fails without faking success | Job usually ends `FAILED` | Restartable if conditions are met |
| `.on("FAILED").fail()` | Ends Job in failed state | Preserves restartability as designed |
| `.on("FAILED").end()` | Ends flow/Job via **completed transition** | Job may end `COMPLETED` and **refuse restarts** for same JobInstance |
| `stopAndRestart(...)` | Intentionally stops at a wait point | Can restart from the defined branch/step |

`on("FAILED")` matches **`ExitStatus` exit code**, not `BatchStatus` directly. Specifically, **`.on("FAILED").end()` is not a way to "mark failed for restart."** The trailing `.end().build()` on a normal builder is unrelated to an error transition's `end()`.

## 8. ExecutionContext and Checkpoints: What Actually Resumes?

In chunk steps, `ItemStream`-capable readers/writers persist state via `open`, `update`, and `close`. Checkpoints are typically updated at chunk commit boundaries.

Example:

```text
Chunk size = 100
Step normalizeInvoicesStep:

chunks 1..80: COMMIT OK (8,000 items)
chunk 81:     error, transaction rolled back
JobExecution #501: FAILED

Restart same JobInstance:
- Framework uses persisted ExecutionContext of prior StepExecution.
- Reader can resume from checkpoint after chunk 80.
- Some boundary items may be re-read/reprocessed depending on reader,
  transaction manager, and external side effects.
```

**Never conclude:** "exactly 8,000 items were processed so restart will definitely never touch items 1–8,000 again." If the writer calls an HTTP API or emits messages before transaction/metadata confirmation, side effects may have already occurred without the framework knowing. Idempotency keys based on **business entity + operation/version** prevent duplication—never rely solely on `JobExecutionId` (since it changes on restart).

### 8.1. Each Reader Has Its Own Restart Requirements

| Reader Type | What Must Stay Stable |
| --- | --- |
| `FlatFileItemReader` | File/content, encoding, headers, line mapping, reader name |
| `MultiResourceItemReader` | Resource list, resource ordering, individual file versions |
| `JdbcCursorItemReader` | Dataset and row order unchanged beyond checkpoint assumptions |
| `JdbcPagingItemReader` | Unique sort keys, input snapshot, paging state |
| Object storage reader | Key + version/generation and offset/record boundaries |
| CDC/broker adapter | Offset/correlation, committed boundary, and replay handling |

A stateful reader (`saveState(true)`) still requires an **immutable source dataset or a compatible recovery strategy**. Never expect `ExecutionContext` to fix a live source table where INSERT/UPDATE/DELETE shifts row ordering.

### 8.2. Renaming Readers/Writers Can Break Checkpoints

Some `ItemStream`s use the reader/writer **name** to key state in `ExecutionContext`. If code refactoring renames `reader.name(...)` or step names while a JobInstance needs restarting, prior state may fail to restore properly.

Therefore, **never bundle identifier refactors or processing-logic changes into an emergency restart**. Keep serializers/context keys compatible and test failure → deploy → restart against equivalent metadata.

## 9. Partitioning: Does Restart Finish Missing Slices or Rerun All Partitions?

Partitioning spawns multiple `StepExecution`s named after the worker step and partition ID. Example:

```text
JobInstance A: importJob(manifestId=M-001)

partitionWorkerStep:partition-0000  COMPLETED
partitionWorkerStep:partition-0001  COMPLETED
partitionWorkerStep:partition-0002  FAILED
partitionWorkerStep:partition-0003  COMPLETED

Restart A:
  partition-0000, 0001, 0003 normally do not rerun
  partition-0002 recovers per checkpoint/StepExecution policy

Rerun JobInstance B (manifestId=M-001, reprocessId=2):
  does not automatically inherit A's StepExecutions
  partitions are created/executed per B's Job flow
```

### 9.1. Partition Identity Must Be Immutable Across Restarts

A `Partitioner` normally returns `Map<String, ExecutionContext>`, where keys are partition names. Spring Batch combines worker step and partition name into the `StepExecution` identifier. If on the first run `partition-0002` belonged to tenant A, yet on restart the partitioner rescans data and assigns `partition-0002` to tenant B, checkpoints can attach to **the wrong data**.

**Must remain immutable:**

- List of partition names and mapping of name → input/range/tenant/file.
- `manifestId`, snapshot/object version, logical upper/lower bounds.
- Worker step name and reader keys required for checkpoints.
- Compatible transaction, ordering, and idempotency rules.

`gridSize` is a **hint**, not a guarantee of fixed partition counts. If you tune concurrency, never alter logical partition mappings within the same JobInstance because of it. Note that `MultiResourcePartitioner` ignores `gridSize` altogether: it creates one partition per resource.

### 9.2. Multi-Threaded Step vs. Partitioning

A multi-threaded step typically has **one StepExecution** with multiple concurrent task/chunk threads inside it. Depending on version and reader state, ordering/restart behavior can be trickier; never assume each thread gets its own checkpoint.

Partitioning creates separate worker StepExecutions per partition, making partial restarts cleaner. Still, if a worker partition uses multi-threaded chunks internally, thread safety and checkpoint correctness **must still be tested at the worker level**.

### 9.3. Remote Partitioning and Remote Chunking

In distributed processing:

- A worker can die after writing to the DB before the manager receives the reply.
- The broker can redeliver a partition/chunk.
- The manager or coordinator may not yet know the real outcome of side effects.
- Retries/restarts can re-dispatch partially executed work.

**Restart does not turn messaging into end-to-end exactly-once.** You need correlation, idempotent writers, bounded timeouts/retries, consistent JobRepository, and target data reconciliation. Never fabricate fake success replies or edit `BATCH_*` metadata to bypass errors.

A **fresh rerun** of a distributed job can re-dispatch **all** partitions/chunks from scratch; manage broker load, external API rate limits, and input versions.

## 10. Why Can Reruns Cause Duplicates and Side Effects?

Suppose `notifyCustomerStep` sends 50,000 emails and the job finishes. An operator triggers a rerun with a new `run.id` "just to be safe." A new JobInstance **has no knowledge** that the prior JobInstance already sent emails; the step can send **another 50,000 emails**.

Common side-effect risks:

| Side Effect | Rerun Risk | Protection |
| --- | --- | --- |
| DB `INSERT` | Duplicate key or duplicate rows | Unique constraints, UPSERT with proper business key |
| Cumulative `UPDATE` of totals | Doubles totals | Replace with deterministic value computation, version-aware conditional writes |
| HTTP payment/capture | Double-charges | Stable API idempotency key, ledger, and reconciliation |
| Sending email/SMS | Duplicate notifications | Notification deduplication/outbox per business event |
| Kafka/RabbitMQ publish | Consumer sees duplicate events | Outbox/consumer deduplication, business event ID |
| Generating output files | Overwrites/duplicate appends | Temp paths + atomic versioned publish/rename |
| Dashboard report export | Publishes partial snapshot or regresses version | Staging + publish marker per business batch/version |

**Never rely on `JobExecutionId` as the sole idempotency key** for business side effects: restarts create new `JobExecutionId`s. Depending on goals, use `businessBatchId + entityId + operation` or `sourceVersion` stable across both restarts and intentional reruns.

### 10.1. Rerun to Recompute vs. Rerun to Re-Emit Side Effects

A job can be structured into:

```text
1. captureSnapshotStep          -> immutable
2. calculateInvoiceStep         -> computes repeatable staging data
3. reconcileStep                -> validates correctness
4. publishVersionStep           -> flips snapshot pointer
5. notifyCustomerStep           -> deduplicated side effects
```

When recalculation is needed due to an algorithm bug, you can run a **new JobInstance computing a new staging version**, then publish and emit notifications only per business policy. Never assume every step may re-execute with live side effects in production.

## 11. Restart or Rerun When Inputs Have Changed?

A core question is **whether the prior run's data batch still exists and remains re-readable?**

| Situation | Initial Preference | Rationale |
| --- | --- | --- |
| Job `FAILED` from transient DB error; old input snapshot intact | **Restart** | Preserves progress, avoids reprocessing completed work |
| Partition 7 failed on bad data; logic fixed with compatible schema/checkpoints | **Restart after testing** | Input set and partition identities unchanged |
| Source file overwritten; old version gone | **Never restart blindly** | Checkpoints may point into new data |
| Job `COMPLETED` but needs full recalculation under new rules | **Rerun new JobInstance** | Recalculation has its own scope/version |
| Job `COMPLETED`, new data arrived | **New JobInstance for new batch** | Do not touch completed JobInstance |
| Late-arriving events for an already-published period | **Correction/backfill** with own ID | Requires version-aware sink and data adjustments |
| Job `FAILED` with non-idempotent side effects of unknown commit state | **Investigate/reconcile first** | Both restart and rerun risk repeating effects |
| Job marked `COMPLETED` via wrong `.on("FAILED").end()` | **Fix flow and create recovery plan** | Cannot restart like a normal `FAILED` instance |
| Step name, reader name, or context serialization changed | **Test migration first** | Risks breaking restart state linkage |
| Job has `preventRestart()` | **Redesign recovery or controlled rerun** | Never blindly mint new `run.id` |

### 11.1. Backfill Is Not Restart

**Backfill** processes a missing historical slice, such as three days of late data discovered after a monthly job completed. It is a new unit of work, typically with identifying parameters like `backfillId`, `dateFrom`, `dateTo`, and a fixed manifest.

If old data is already published, backfill must decide whether to overwrite, emit correction events, or create a new version. Never delete `BATCH_JOB_INSTANCE`/`BATCH_STEP_EXECUTION` rows to "unlock" a completed instance.

### 11.2. Rerun Whole Source or Just One Step?

Spring Batch manages restarts via flow and step status, yet **there is no general rule that rerunning just one Step inside a completed JobInstance is business-safe**. You can build a dedicated correction job, `JobStep`, or a reprocess flow with an explicit contract. When doing so, manage inputs, transactions, outputs, and dependencies of any skipped steps.

## 12. Querying JobRepository to Know What You Are Doing

Before clicking restart/rerun, operators should identify:

- Job name, `JobInstanceId`, and **identifying JobParameters**.
- `JobExecutionId` of the latest execution, `BatchStatus`/`ExitStatus`.
- Which steps are `COMPLETED`, `FAILED`, `STOPPED`, or unstarted.
- Whether relevant `ExecutionContext`/checkpoints were persisted.
- Committed target data and any uncertain side effects.

With the default JDBC schema, this query lists StepExecutions across **all runs** of a single JobInstance (adjust prefixes/schema/dialect if customized):

```sql
SELECT
    ji.JOB_INSTANCE_ID,
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS AS JOB_STATUS,
    je.EXIT_CODE AS JOB_EXIT_CODE,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS STEP_STATUS,
    se.EXIT_CODE AS STEP_EXIT_CODE,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
LEFT JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_INSTANCE_ID = :job_instance_id
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

Notes:

- Inspecting `BATCH_STEP_EXECUTION` of only the restarted JobExecution **may be insufficient** to see prior completed steps; inspect the entire JobInstance.
- `STATUS` and `EXIT_CODE` serve different roles: `BatchStatus` reflects lifecycle, `ExitStatus` drives flow transitions.
- For `BATCH_JOB_EXECUTION_PARAMS` and `BATCH_STEP_EXECUTION_CONTEXT`, schemas/columns can vary across versions; prefer supported `JobExplorer`/`JobRepository` APIs when possible rather than editing raw metadata via SQL.
- Which parameters are identifying must be verified against actual metadata/running version; **matching a few displayed values does not prove two launches share the same JobInstance**.

### 12.1. Never Hand-Edit `BATCH_*` Tables to Force a Restart

Actions like:

```text
UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED' ...
DELETE FROM BATCH_STEP_EXECUTION WHERE ...
DELETE FROM BATCH_JOB_INSTANCE WHERE ...
```

**Are not safe recovery procedures.** They can break invariants and relationships among executions, checkpoints, and job/step states, causing duplicate side effects or loss of auditability. Perform controlled metadata interventions only via Spring Batch-supported tools/procedures after understanding every risk; never treat a SQL status update as equivalent to an official restart.

## 13. Decision Runbook: Restart vs. Rerun

### Step 1 — Define the Business Goal

Does the requester want to **complete a failed batch**, **recompute a completed batch**, or **process a new data batch**? Record `businessBatchId`, snapshot/manifest, and output version.

### Step 2 — Inspect Metadata

Check `JobInstance`, `JobExecution`s, step/partition statuses, and exceptions. Confirm whether the job genuinely reached `FAILED`/`STOPPED` or is still `STARTED`/`STOPPING`.

### Step 3 — Reconcile Side Effects

Check DB sinks, output files, brokers, API calls, notifications, or payments already executed. If commit state is unknown, **do not restart or rerun yet**.

### Step 4 — Verify Inputs and Checkpoints

Are file versions, snapshots, reader ordering, schemas, and partition mappings intact? Is post-deploy code compatible with `ExecutionContext` state?

### Step 5 — Choose the Action

- **Restart:** instance incomplete, metadata/checkpoints and inputs remain valid, side effects are idempotent or reconciled.
- **Intentional rerun:** need full reprocessing under a new JobInstance/version with duplicate/publish controls.
- **Correction/backfill:** need to fix an old batch's output or ingest late data via a dedicated business flow.
- **Quarantine for investigation:** uncertain commits, mutated snapshots, or severe financial/data risk.

### Step 6 — Run Under Controlled Load

Do not launch dozens of new JobInstances simultaneously just because prior JobExecutions failed. Respect thread pool limits, DB connections, API quotas, broker backlogs, and scheduler admission control.

### Step 7 — Verify Results

Reconcile unique input counts, unique output counts, monetary/business totals, skip/filter counts, publish versions, and IDs of every side effect. Record `JobInstanceId`/`JobExecutionId` alongside the recovery decision.

### Step 8 — Prevent Recurrence

Add regression tests for **failure → restart**, **completed → rerun**, post-commit crashes, file version drift, and alerts for stuck JobExecutions; update runbooks and naming/JobParameters policies.

## 14. Integration Testing Both Paths Clearly

| Test Case | Expected Outcome |
| --- | --- |
| Launch with unseen parameters | Creates new JobInstance and first JobExecution |
| Step 1 COMPLETED, Step 2 FAILED, then restart | Step 1 typically skips; Step 2 resumes or reprocesses validly |
| Relaunch same identifying parameters after COMPLETED | Rejected (typically `JobInstanceAlreadyCompleteException`) |
| Change only non-identifying parameter after COMPLETED | **Still** creates no new JobInstance |
| Change identifying `reprocessId` | New JobInstance; steps run per new flow |
| Step with `allowStartIfComplete(true)` | That step can rerun when restart traverses it |
| Job with `preventRestart()`, first run FAILED | Restart rejected per configuration |
| `.on("FAILED").end()` marks Job COMPLETED | Caught as unrestartable like a failed job |
| Restart with modified manifest | Preflight detects fingerprint/version mismatch |
| Restart when partitioner changes mapping | Guard blocks attaching checkpoint to wrong tenant/file |
| Worker crash after writer commit before reply | Idempotent sink produces no duplicates on replay |
| Rerun same business batch with new version | Publishes right version without duplicate notifications/payments |
| Concurrent JobExecutions for same identity | Repository/launcher rejects duplicate active launch |
| New JobInstances scanning the same source | Admission/dedup prevents unintended double processing |

Use a **persistent `JobRepository`** in integration tests (never wiping the schema between failure and restart) with databases/sources/sinks matching deployment. For remote partitioning/chunking, add broker/worker crash and redelivery tests.

**Never test restart by initializing an empty metadata database and launching a second time**: doing so discards the JobInstance, StepExecutions, and checkpoints you need to verify.

## 15. Benchmark: Why Can Restart Be Faster Than Rerun?

Suppose a job has 10 partitions processing 100 million records. Eight partitions finish while two fail. These are **hypothetical figures**:

| Recovery Option | Volume Likely Reprocessed | Benefit | Risk |
| --- | --- | --- | --- |
| Restart same JobInstance | Two failed partitions from valid checkpoints/logic | Avoids redoing completed work | Inputs/partition mappings must stay stable |
| Rerun new JobInstance | Potentially all 10 partitions | Produces a clean versioned output | Heavy CPU/DB cost, easy to duplicate side effects |
| Backfill a data range | Only the targeted range | Fixes missing slice | Must prove range coverage and zero overlap |
| Rebuild staging snapshot then rerun | Rebuilds source and all partitions | Recovers when old input is untrustworthy | Longer runtime; requires reconciliation and version cutover |

**Never promise** restart always processes exactly 20% of data. A failed partition may re-read multiple chunks depending on checkpoints, reader state, transactions, and source guarantees. Especially with `allowStartIfComplete(true)` or custom flow transitions, completed steps may still rerun.

### 15.1. Metrics to Measure

- Restarts per `JobInstance` and time from failure to completion.
- Count of completed steps/partitions **not re-executed**.
- Actual reads/writes in the restarted JobExecution compared against unique output records.
- `FAILED` vs. `COMPLETED` runtime, throughput, and recovery time objective (RTO).
- DB connections, locks, deadlocks, task queues, and CPU/GC during reruns.
- Blocked replay duplicates, failed idempotency checks, and side effects needing compensation.
- Time spent verifying snapshots/manifests/reader state before restarting.

## 16. Real-World Scenario: Importing Invoices Across Multiple Workers

A financial platform imports **36 million invoices** via remote partitioning across multiple pods, split by month and tenant. The `manager` builds 24 partitions from an immutable manifest. Workers finish 20 partitions; four fail during a DB failover.

### Wrong Approach: "Rerun Just to Be Safe"

Operator increments `run.id` and spawns a new JobInstance with 24 partitions:

- All 20 already-completed partitions are read and written again.
- Many side effects may repeat if writers are not idempotent.
- All 24 partitions hammer the newly recovered DB, risking more lock timeouts.
- Old JobInstance metadata remains `FAILED`, complicating audits.
- If inputs changed, the two JobInstances can diverge and publish the wrong version.

### Better Approach: Controlled Restart

1. Restore the database and confirm the old JobExecution reached `FAILED`/`STOPPED`.
2. Verify manifest, partition `StepExecution` names, and input versions remain intact.
3. Reconcile destination data by `invoiceId + sourceVersion`, especially chunks mid-failover.
4. Call `JobOperator.restart(failedJobExecutionId)` or equivalent restart mechanism for the same JobInstance.
5. Monitor failed partitions re-executing while completed partitions skip by default.
6. If worker side effects committed yet replies were lost, rely on reconciliation/idempotency rather than synthesizing success replies.
7. Publish results only after all partitions succeed and invoice totals reconcile.
8. Close the incident recording both JobExecution IDs under the single JobInstance and audit results.

**When is rerun still right?** When full recalculation is needed due to changed business logic or a flawed initial snapshot, create a **new JobInstance with its own manifest/version/correction ID**—never overwrite old data or assume a rerun automatically retracts published effects.

## 17. Common Misconceptions

| Statement | Reality |
| --- | --- |
| "Rerun and restart are just two names for the same thing." | Restart keeps the JobInstance; intentional rerun creates a new JobInstance. |
| "Clicking Run again makes Spring Batch run from scratch." | Depends on identifying params and JobInstance status. |
| "Every JobExecution is a new JobInstance." | One JobInstance can have multiple JobExecutions across restarts. |
| "Changing `requestedBy` is a new rerun." | If non-identifying, it does not change JobInstance. |
| "Incrementing `run.id` is a safe restart." | If identifying, it creates a new JobInstance and loses old checkpoints. |
| "A `COMPLETED` JobInstance can restart with the same params." | Normally rejected with `JobInstanceAlreadyCompleteException`. |
| "A `COMPLETED` Step always reruns on restart." | Not by default; `allowStartIfComplete(true)` is the exception. |
| "`preventRestart()` means this job can never launch with new params." | No; it blocks restarting an already-started instance, not valid new instances. |
| "Restart rolls back all committed chunks." | There is no job-wide transaction undoing prior commits. |
| "`ExecutionContext` guarantees exactly-once for HTTP/APIs." | No; external side effects require idempotency/reconciliation. |
| "Renaming a step is a harmless refactor for restarts." | Step names are part of state identity; renaming can break checkpoint linkage. |
| "A Partitioner can regroup slices on restart." | It must not; partition → data mapping must stay immutable. |
| "A completed rerun cleans up the old `FAILED` JobInstance." | No; history of separate instances remains. |
| "Rerunning with same JobParameters and new code auto-fixes old data." | Depends on status, checkpoints, input compatibility, and business rules. |
| "DLQ/message replay means restarting the Job." | Message redelivery is transport-level and can happen inside a single JobExecution. |

## 18. Self-Check Questions

**Q1.** Job `monthlyInvoiceImportJob` with `manifestId=M-001` and identifying `run.id=1` ended `FAILED`. Operator changes `run.id=2` and launches. Is this a restart or a rerun?

*Suggested answer:* A new JobInstance (rerun as defined in this lesson); it **does not** resume the old instance's checkpoints.

**Q2.** A JobInstance is already `COMPLETED`. Operator changes only a `requestedBy` parameter with `identifying=false`. Will it run again from scratch?

*Suggested answer:* No. Identifying params are unchanged so it resolves to the same completed JobInstance and is typically rejected.

**Q3.** Step A `COMPLETED`, Step B `FAILED`. After restart, does A run again by default?

*Suggested answer:* Normally no. However, it can rerun if `allowStartIfComplete(true)` or flow policy requires it.

**Q4.** A worker sent a successful payment request yet crashed before checkpointing. Can restart call it again?

*Suggested answer:* Yes. Transactions/`JobRepository` do not verify exactly-once for out-of-DB APIs; idempotency keys and reconciliation are required.

**Q5.** A `Partitioner` returns `partition-0001`, yet on restart it points from file A to file B. What is the risk?

*Suggested answer:* Old `StepExecution`/`ExecutionContext` attaches to the wrong input, causing lost or duplicate data. Pin manifests and partition mappings.

**Q6.** Old JobInstance `COMPLETED`, and business later discovers late data for the same period. What should you do?

*Suggested answer:* Create a correction/backfill with a new scope and identity, applying idempotency/version-aware sinks; never delete old metadata to fake a restart.

## 19. Pre-Operation Checklist

- [ ] Goal clearly identified: resume incomplete work, full rerun, new batch, or correction/backfill.
- [ ] Verified `JobInstanceId`, `JobExecutionId`, Job name, and all identifying JobParameters.
- [ ] Old JobInstance status fits the chosen action; no active JobExecution remains.
- [ ] Valid snapshot/manifest and input version exist for reuse on restart.
- [ ] Step names, partition IDs, reader/writer state keys, and ExecutionContext remain compatible.
- [ ] Understand `allowStartIfComplete`, `startLimit`, `preventRestart()`, and flow transitions.
- [ ] Committed chunks and external side effects reconciled before retrying/reprocessing.
- [ ] Writer is idempotent by business key; aware of UPSERT/unique constraint limits.
- [ ] New reruns carry identifying reprocess/version IDs and clear publish/rollback policies.
- [ ] Never mindlessly change `run.id` just to evade completed/failed errors.
- [ ] Never manually edit/delete `BATCH_*` metadata to force statuses.
- [ ] For partitioning/remote setups, input mappings and correlation stay valid after worker crashes/redeploys.
- [ ] Admission control prevents many new JobInstances from overloading CPU, DB, brokers/APIs.
- [ ] Tested failure → restart, completed → rerun, and post-commit crashes.
- [ ] Reconciled unique outputs, business totals, and side effects prior to publishing data.
- [ ] Full audit recorded: requester, goal, source version, `JobInstanceId`/`JobExecutionId`.

## References

- [Spring Batch Reference — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, and `JobParameters`.
- [Spring Batch Reference — Configuring and Running a Job](https://docs.spring.io/spring-batch/reference/job/configuring-job.html): JobInstance identity, restartability, and Job configuration.
- [Spring Batch Reference — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): `JobOperator`, `JobExplorer`, and operational controls.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `allowStartIfComplete`, `startLimit`, and restart semantics.
- [Spring Batch Reference — Controlling Step Flow](https://docs.spring.io/spring-batch/reference/step/controlling-flow.html): `end()`, `fail()`, `stopAndRestart(...)`, and exit status.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, remote scaling, and metadata/restarts.
- [Spring Batch Reference — Database Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and context tables.
- [Spring Batch API — JobParametersBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/JobParametersBuilder.html): identifying parameters and building `JobParameters`.

**Remember:** **restart = a new JobExecution within the same JobInstance**, leveraging step/checkpoint history to finish incomplete work; **rerun = an intentional new JobInstance**, normally executing the flow from the beginning. Both can repeat side effects if writers are not idempotent. Always verify identifying parameters, metadata status, and **business snapshots** before deciding to resume, reprocess, or run a correction.
