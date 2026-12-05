# Anti-pattern: Restarting by Creating a New `JobInstance` in Spring Batch

## 1. Scenario: A Failed Run Gets Turned Into a Brand-New Job

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data using multi-threaded steps, parallel steps, partitioning, and distributed models. When workloads run for hours with many committed chunks and completed partitions, **safe restartability** is part of the architectural design—not just an after-the-fact ops action.

A common anti-pattern is: a job fails, an operator or scheduler increments `run.id` or assigns a fresh timestamp, and then calls `JobLauncher` again. Because the new execution starts successfully, it gets treated as a "restart." In reality, changing **identifying `JobParameters`** makes Spring Batch create a **new `JobInstance`**: the system cannot reuse checkpoints or step history from the prior logical run.

Suppose a reconciliation job over 12 million transactions is split into 12 partitions. On the first run, 11 partitions reach `COMPLETED`, while the last partition ends `FAILED` after committing 300,000 transactions. An operator passes `run.id=2` to re-run. The consequences can be:

- All 12 partitions get dispatched again instead of processing only the missing remainder of the failed partition.
- Writers hit unique-key errors, or worse, create duplicate transactions/notifications in target systems lacking deduplication.
- `JobRepository` shows an old `FAILED` `JobInstance` alongside a new `COMPLETED` instance, making reconciliation for that single business request ambiguous.
- CPU, database connections, I/O, queues, and runtime spike; extra workers compete for resources against active jobs.
- The original root cause remains unaddressed. If it was a data-logic bug, launching a new instance just repeats the failure.

**Lesson goal:** recognize the anti-pattern, understand the exact distinction between a restart and a new run, choose a controlled recovery workflow, and prove retries neither drop nor duplicate data.

## 2. Foundations: `JobInstance`, `JobExecution`, and Checkpoints

Three commonly confused concepts:

| Concept | Identity / Lifecycle | Operational Meaning |
| --- | --- | --- |
| **`JobInstance`** | Identified by `jobName` and the set of **identifying `JobParameters`** | Represents one logical job, e.g., November 26 reconciliation for a specific dataset |
| **`JobExecution`** | One attempt to execute a `JobInstance` | One instance can have multiple executions across restarts |
| **`StepExecution` + `ExecutionContext`** | Step status metadata, commits, read position, and restart info when persisted properly | Lets a step resume from the appropriate checkpoint |

Visualizing this:

```mermaid
flowchart TB
    A["Job: reconciliationJob<br/>identifying: businessDate + sourceSnapshot"] --> B["JobInstance #42<br/>unique logical run"]
    B --> C["JobExecution #100<br/>FAILED"]
    B --> D["JobExecution #101<br/>COMPLETED after restart"]
    C --> E["StepExecution / ExecutionContext<br/>persisted checkpoints"]
    D --> E
    A --> F["JobInstance #43<br/>from new run.id"]
    F --> G["JobExecution #102<br/>starts a different logical run"]
```

A **proper restart** creates a new `JobExecution` for **the same `JobInstance`** when status and configuration permit. Completed steps can be skipped, and failed steps can resume from persisted state. **Running a new `JobInstance`** is a separate business request—even if it uses the same `Job` class and reads the exact same input file.

Example:

| Run | `jobName` | Identifying Parameters | Instance | Execution | Interpretation |
| --- | --- | --- | --- | --- | --- |
| First run | `reconciliationJob` | `date=2026-11-26`, `snapshot=s17` | `#42` | `#100` | Initial run, failed |
| Proper restart | `reconciliationJob` | `date=2026-11-26`, `snapshot=s17` | `#42` | `#101` | Continues prior logical job |
| Anti-pattern | `reconciliationJob` | `date=2026-11-26`, `snapshot=s17`, `run.id=2` | `#43` | `#102` | New job, separate checkpoint history |

Note: `JobParameters` carry a per-parameter **identifying** flag. Only identifying parameters determine `JobInstance` identity; non-identifying parameters can vary across executions, though that **does not mean** source data, configuration, and restart behavior can change arbitrarily.

## 3. Buggy Code Pattern: Incrementing `run.id` to Bypass Failed State

This example illustrates the anti-pattern—**do not deploy it**:

```java
// WRONG: Same business request yet always generates a new JobInstance identity.
JobParameters parameters = new JobParametersBuilder()
    .addString("businessDate", "2026-11-26", true)
    .addString("sourceSnapshot", "s17", true)
    .addLong("run.id", System.currentTimeMillis(), true)
    .toJobParameters();

jobLauncher.run(reconciliationJob, parameters);
```

Because `run.id` is identifying and changes on every call, every retry of the request becomes a different `JobInstance`. If a retry triggers due to a timeout, lost ACK, or worker restart, the system launches brand-new work.

A common variant:

```java
@Bean
Job reconciliationJob(JobRepository repository, Step processingStep) {
    return new JobBuilder("reconciliationJob", repository)
        .incrementer(new RunIdIncrementer())
        .start(processingStep)
        .build();
}
```

`RunIdIncrementer` **does not automatically make every `JobLauncher.run(...)` call a new job**. It is used when the caller explicitly requests the next parameter set, such as `JobOperator.startNextInstance(...)` in versions supporting that API. The anti-pattern lies in using **launch next instance** as a substitute for **restarting a failed execution**.

Symptoms in code and operations:

- Handling `JobInstanceAlreadyCompleteException`, `JobExecutionAlreadyRunningException`, or `JobRestartException` by bumping `run.id` and calling again.
- On failure, a scheduler bumps a timestamp or UUID inside identifying parameters without checking the logical request.
- Code catches any error from `JobLauncher.run` and always launches a new instance.
- Jobs for the same day show multiple distinct `JobInstance`s sharing the same source snapshot and target output set.
- Dashboards show multiple `COMPLETED` instances for one request while the original instance stays `FAILED`/`STARTED`.

**`JobRepository` alone provides no exactly-once guarantee.** Metadata coordinates restarts, but does not replace unique constraints, idempotency, and reconciliation on the target system.

## 4. Why Creating a New `JobInstance` Ignores Checkpoints

In a chunk-oriented step, Spring Batch persists progress at transaction boundaries into `StepExecution` and `ExecutionContext`. With `ItemStream`-capable readers/writers configured to save state, the framework can restore read positions, step state, and auxiliary context for the same `JobInstance`.

A new instance does not inherit the old instance's `StepExecution`s by default. Consequently, previously `COMPLETED` steps can rerun, readers can start back from the beginning, and partitioners can regenerate the entire partition list.

```mermaid
sequenceDiagram
    participant O as Operator / Scheduler
    participant B as Spring Batch
    participant R as JobRepository
    participant D as Target Database
    O->>B: Launch date=s17, run.id=1
    B->>R: JobInstance #42 / Execution #100
    B->>D: Commit chunks 1..300
    B->>R: Save checkpoint at chunk 300
    Note over B,R: Execution #100 FAILED
    O->>B: "Restart" with run.id=2
    B->>R: Create JobInstance #43, fresh context
    B->>D: Write chunks from the start
    D-->>B: Duplicates / repeated side effects
```

This is a *risk model*, not a claim that every writer always inserts duplicates: if the target has unique keys and proper UPSERTs, rows may avoid duplication. Even then, creating a new instance wastes resources, causes unexpected retries, or skews audits and execution counts.

### Understand Transaction Boundaries

Even with a **proper restart**, an item can still be re-read or re-written when:

1. The writer sent an external API side effect before the process crashed prior to saving the checkpoint.
2. Business data and Batch metadata use different transaction managers and do not commit atomically.
3. The reader does not save position or lacks deterministic ordering over stable source data.
4. A partition worker sent a reply that was lost due to manager connectivity issues, leaving the result unrecorded.

Thus a proper restart is necessary to leverage checkpoints, while **idempotency and data reconciliation** are additionally required for safe operations.

## 5. Correct Pattern: Preserve Identity and Restart the Same `JobInstance`

Design a stable business `requestId`: the same request always maps to the same logical run. For a daily snapshot reconciliation job:

```java
JobParameters parameters = new JobParametersBuilder()
    .addString("requestId", requestId, true)
    .addString("businessDate", businessDate, true)
    .addString("sourceSnapshot", sourceSnapshotId, true)
    .toJobParameters();

JobExecution execution = jobLauncher.run(reconciliationJob, parameters);
```

This illustrates **launching or re-running the same instance via identical identifying parameters**, not a full orchestration service. In practice, check status before calling and handle race/terminal exceptions. `requestId`, `businessDate`, and `sourceSnapshotId` must come from a durably stored request—never regenerated per retry.

For an already failed execution, a clearer mechanism is:

```java
// Verified that this execution belongs to the request under recovery, status is restartable,
// the previous owner is no longer running, and steps/readers/writers support restart.
Long newExecutionId = jobOperator.restart(failedExecutionId);
```

`JobOperator.restart(...)` instructs the framework to restart from **the prior execution**; exact APIs, return types, and exceptions can vary by Spring Batch version. Look up `failedExecutionId` via `JobExplorer`/metadata and validate permissions/ownership rather than accepting an arbitrary ID from callers.

Never call `JobOperator.startNextInstance(...)` when your intent is **recovering an old instance**: that method is for **the next instance**, usually paired with `JobParametersIncrementer`. Having a convenient launch API does not erase the logical-run boundary.

### Policy by Execution Status

| Spring Batch Status | Handling Strategy |
| --- | --- |
| `COMPLETED` | Return the prior result for the same request; launch a new run only when business intentionally creates a new logical request. |
| `FAILED` | Inspect root cause, checkpoints, restartability, and owner, then restart the same instance if valid. |
| `STOPPED` | Restartable when job/steps permit, after verifying the run actually halted. |
| `STARTING`, `STARTED`, `STOPPING` | Never launch a concurrent execution; check process/task liveness and resolve stale executions per runbook. |
| `UNKNOWN`, `ABANDONED` | Quarantine, investigate, and follow dedicated handling policy; never force blind restarts. |

A completed `JobInstance` normally rejects re-running with the same identifying parameters. Receiving `JobInstanceAlreadyCompleteException` is usually **proof that you should return the existing result**—not a reason to increment `run.id`.

## 6. Detailed Scenario: Restarting a Failed Partition

Suppose `reconciliationJob` for `requestId=rc-20261126`, snapshot `s17`, creates a 12-partition manifest:

| Partition | First Execution Status | Persisted Data |
| --- | --- | --- |
| `p-00` to `p-10` | `COMPLETED` | Complete within range, committed |
| `p-11` | `FAILED` | Partially committed, trailing chunk rolled back |

If you launch a new instance:

- Every partition may be treated as brand-new work; the 11 completed partitions can run again.
- Recomputing ranges from live source data may yield different bounds if the dataset grew.
- Already-written business keys can hit duplicates/conflicts; external side effects may fire again.
- Auditing "has the original job finished?" has no single clear answer.

When restarting the same instance under a restart-capable partitioning setup, Spring Batch consults `StepExecution` and `ExecutionContext` metadata to recognize completed partitions and decide what runs next. However, this is reliable only if **partition names, worker step names, partition set, snapshot, and context stay compatible**.

Persist an immutable partition manifest per logical run:

```yaml
# Application-managed manifest, not a built-in Spring Batch YAML format.
requestId: rc-20261126
sourceSnapshot: s17
partitionVersion: v1
partitions:
  - key: p-00
    fromId: 1
    toIdExclusive: 1000001
  - key: p-01
    fromId: 1000001
    toIdExclusive: 2000001
  # ... remaining partitions
  - key: p-11
    fromId: 11000001
    toIdExclusive: 12000001
```

On restart, `Partitioner` should read **the exact pinned manifest**. Never change `gridSize`, recompute `MAX(id)`, and generate fresh names/ranges for an old instance's partitions. With remote partitioning, manager and workers must agree on step identity/context; with multi-threaded steps, readers/writers must be thread-safe or properly isolated.

### Related Anti-pattern: "Rerunning One Partition" as a New Instance

Creating a new `JobInstance` filtered to `partition=p-11` makes sense **only when it is explicitly a separate repair job**, named, identified, and audited as a new processing request. Never call it a standard restart of the original logical job: the new run does not turn the old `JobInstance` `COMPLETED`, and may require data reconciliation/merging.

## 7. Impact in Remote Chunking and Remote Partitioning

When Spring Batch scales across processes, creating a new instance can also cause overlapping work ownership.

### Remote Partitioning

Manager A loses heartbeats from the old worker on partition `p-11`. Manager or scheduler hastily creates a new `JobInstance`. The old worker may **still be writing to the DB** despite losing manager connectivity. A new worker picks up the new instance's partition and writes to the exact same slice.

Risks:

- Two actors mutate the same business keys without coordination.
- Late replies from the old worker arrive after the new logical job is already underway.
- `StepExecution`s of both old and new instances record statuses without explaining target-side effects.
- Requeueing partitions without fencing creates split-brain.

Solutions must start with **owners, leases, and fencing**. An expired lease alone is insufficient if the old worker can keep writing; verify the old worker is excluded from writing or enforce a fencing token checked by the target in each transaction.

```mermaid
flowchart TD
    A["Partition failed / heartbeat lost"] --> B{"Can old owner still write?"}
    B -->|Yes or unknown| C["Hold recovery request<br/>drain, wait, or fence owner"]
    C --> B
    B -->|Excluded| D["Reconcile output + checkpoints"]
    D --> E{"JobExecution restartable?"}
    E -->|Yes| F["Restart same JobInstance<br/>keep manifest/parameters"]
    E -->|No; data repair needed| G["New repair job with distinct scope/audit"]
    F --> H["Verify zero gaps/duplicates"]
    G --> H
```

### Remote Chunking

In remote chunking, a worker can write a chunk successfully while its reply/ACK is lost. A scheduler creating a new instance and resending the entire dataset sharply increases duplicate side effects. A durable broker guarantees message persistence/delivery per config—**it does not automatically prove target-data exactly-once**.

Use durable correlation IDs, stable idempotency keys per logical item/chunk, protocol-aligned ACKs, and late-reply reconciliation. When upgrading the manager between failure and restart, keep compatibility with older messages/`ExecutionContext`s before reassigning.

## 8. Idempotency: Securing the Write Boundary

A restart of the same instance can still replay an interrupted chunk; writers must tolerate replays per business policy.

Example constrained target table:

```sql
-- Illustrative schema; adapt column names/types to your application.
CREATE TABLE reconciliation_result (
    request_id       VARCHAR(100) NOT NULL,
    transaction_id   BIGINT NOT NULL,
    result_value     DECIMAL(18, 2) NOT NULL,
    processed_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (request_id, transaction_id)
);
```

On databases supporting UPSERT, the writer can apply:

```sql
-- Illustrative PostgreSQL syntax; valid only when re-writing the same
-- logical request must produce the same business outcome.
INSERT INTO reconciliation_result (
    request_id, transaction_id, result_value, processed_at
) VALUES (
    :request_id, :transaction_id, :result_value, CURRENT_TIMESTAMP
)
ON CONFLICT (request_id, transaction_id)
DO UPDATE SET result_value = EXCLUDED.result_value;
```

If results for the same request **must never change**, detect discrepancies or use `DO NOTHING` with reconciliation rather than silently overwriting values. For money transfers, invoice issuance, emails, payments, or integrations lacking a shared transaction, use business keys, idempotent endpoints, outbox/inbox tables, or proper compensation flows.

**Never use a new `JobExecutionId` as the sole deduplication key** when the goal is preventing duplicate processing of a business transaction across restarts: every restart gets a different `JobExecutionId`. Likewise, never use an incrementing `run.id` as the dedup key for one logical request, because that destroys duplicate detection itself.

For auditing, store `requestId`, `jobInstanceId`, `jobExecutionId`, `attemptId`, and output version in distinct roles rather than conflating logical job identity with attempt identity.

## 9. When Is Creating a New `JobInstance` Actually Right?

Creating a new instance is not always wrong. It is **right** for a genuinely new business request or an intentional rerun with a distinct output contract.

| Intent | Appropriate Identity | Strategy |
| --- | --- | --- |
| Old job `FAILED`; want to finish remaining work | **Same** identifying params, same `JobInstance` | Restart after checking status, checkpoints, and owner |
| Caller timed out, yet job actually `COMPLETED` | Same `requestId`; return stored result | Do not launch another run |
| Run reconciliation for **a different date** | New business date/snapshot as identifying | New `JobInstance` |
| Rerun a date with **intentionally updated source data** | New `sourceVersion` or `requestId` per business contract | New run with prior-output reconciliation and output versioning |
| Fix calculation formula for part of a `COMPLETED` run | New `repairId`, scope, and logic version | Separate repair job; do not disguise as a restart |
| Unrestartable corrupted data requiring full rerun | New run only after compensation/cleanup or safe output versioning | Controlled rerun, never auto-triggered blindly on exception |

Put differently, whenever creating a new instance, the system must answer: **which business request is this, which output is the source of truth, how is old output handled, and who/what authorized re-execution?**

### Watch Out for Non-Identifying `JobParameters`

Do not use an overly narrow identifying parameter set like just `businessDate` when a single day actually has multiple independent sources or regions. Conversely, do not turn technical attributes like timestamps, pod IDs, attempt IDs, or manager versions into identifying parameters. The identifying set must capture the **immutable logical run**; operational metadata belongs in an audit/ledger table. Swapping `sourceUri` in non-identifying parameters to point at a different input on restart can corrupt checkpoints even while `JobInstance` stays the same.

## 10. Designing Launchers and Schedulers to Avoid the Anti-pattern

A production launcher should maintain a durable **request ledger** with a unique constraint on `requestId`, storing identifying parameters and linking to `JobInstance`/`JobExecution`. When the same request arrives again due to HTTP retries, schedulers, or brokers:

1. Look up the accepted request. If missing, insert a new record and lock in identifying parameters and source snapshot.
2. Query the latest execution status from `JobExplorer`/`JobRepository` (plus ownership in distributed setups).
3. If actively running validly, return current status—**do not launch another instance**.
4. If `COMPLETED`, return the original result; if `FAILED`/`STOPPED`, evaluate restart policy, checkpoints, and side effects.
5. If stale or unclear, route to a locked/leased recovery queue with alerting and reconciliation.
6. Create a new logical run only on a distinctly identified new business request.

Pseudocode:

```text
onRequest(requestId):
    request = ledger.findOrCreateAtomically(requestId, immutableParameters)
    execution = repository.findLatestExecution(request.jobInstanceIdentity)

    if execution == COMPLETED:
        return priorResult(requestId)
    if execution is actively owned:
        return currentStatus(requestId)
    if execution == FAILED or execution == STOPPED:
        assertRestartPolicyAndDataSafety()
        withDurableRecoveryClaim(requestId):
            restartSameJobInstance()
        return acceptedRecovery()
    if execution is STARTED/STOPPING but owner missing:
        quarantineAndReconcileStaleExecution()
        return recoveryPending()
    return manualReview()
```

These calls are **application pseudocode**, not built-in Spring Batch methods named `findOrCreateAtomically` or `restartSameJobInstance`. Coordinate races across launcher replicas, validate state against `JobRepository`, and back claims with real unique constraints.

Never ACK an incoming request/message while state sits only in RAM. Once accepted, persist durably with a reconciler to recover if the process dies right after launch or before replying.

## 11. Stuck `STARTED` State: Never Use a New Instance as a Workaround

A killed pod can leave `JobExecution` stuck in `STARTED` or `STOPPING` even though the OS process is gone. Calling restart immediately may be rejected because the repository thinks the execution is still active. A common workaround is passing a different `run.id`—and that is the most dangerous case.

Remediation runbook:

- Confirm `JobInstance`, execution ID, repository status, trailing logs, last-updated timestamp, and checkpoint position.
- Cross-check pod, JVM, broker, worker/partition owner, lease, and target system state; a missing heartbeat does **not** guarantee the worker stopped writing.
- Block duplicate admission or dispatches; ensure the old owner is stopped/fenced before recovery.
- Compare committed output against checkpoints; account for side effects outside the Batch metadata transaction.
- Execute **stale-execution recovery** using framework-appropriate, organization-approved tools/runbooks with auditing—never treat raw SQL updates as routine operations.
- Once status is valid and ownership is exclusive, restart the exact same `JobInstance` when the framework allows.

`JobOperator.stop(executionId)` is a **cooperative stop request**, not an automatic remote process kill. `JobOperator.restart(executionId)` must not be called while an execution is genuinely still running. `UNKNOWN`/`ABANDONED` states require dedicated procedures rather than arbitrarily flipping them to `FAILED`.

## 12. Detecting the Anti-pattern in Metadata and Dashboards

Observable signals:

| Symptom | Question to Investigate |
| --- | --- |
| Multiple `JobInstance`s for the same date/snapshot differing only by `run.id` | Is next-instance launch being abused as "retry"? |
| New instance reruns every already-completed partition | Were partition names/contexts lost or was the instance changed? |
| `writeCount` climbs while target record count stays flat | Is the writer hitting conflicts or UPSERTing the same rows repeatedly? |
| Duplicate external API side effects or outbound messages rise after restart | Was an idempotency key accidentally tied to `run.id`/execution ID? |
| Old instance stays `FAILED` forever while new instance ends `COMPLETED` | Who confirms logical request completion and how is the old instance closed out? |
| DB pool/queue lag spikes right after a failure | Are multiple instances processing the same dataset simultaneously? |
| New `JobInstance` carries a different source snapshot for the same `requestId` | Did the request's source data drift between retries? |

Example **read-only** query to inspect execution history (exact schema/columns depend on Spring Batch version and DB):

```sql
SELECT ji.JOB_INSTANCE_ID,
       ji.JOB_NAME,
       ji.JOB_KEY,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.EXIT_CODE,
       je.START_TIME,
       je.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = :job_name
ORDER BY ji.JOB_INSTANCE_ID DESC, je.JOB_EXECUTION_ID DESC;
```

`JOB_KEY` reveals distinct instances without showing which parameter changed; inspect identifying parameters via official APIs or version-appropriate metadata tables. Joining with the request ledger exposes logical business requests accidentally split into multiple instances.

Track metrics: accepted non-terminal requests, `JobInstance` count per logical request group, `JobExecution`s by `BatchStatus`, restart attempts, unexpectedly reprocessed `COMPLETED` partitions, duplicate-key conflicts, chunk rollbacks, throughput, DB connections, and queue lag. Keep `requestId` out of high-cardinality metric labels; keep details in logs, traces, and audit stores.

## 13. Testing to Prevent Regressions

Realistic tests must exercise **failing after a checkpoint exists**. Run all tests against a pinned input snapshot and business-keyed outputs to detect gaps or duplicates.

| Test | How to Execute | Passing Criteria |
| --- | --- | --- |
| Duplicate retry request | Submit the same `requestId` concurrently from two launchers | Single logical `JobInstance`; never two concurrent writing executions |
| Mid-chunk crash | Kill worker after several commits | Restarts same instance; complete output, zero duplicate side effects |
| 11 partitions done, 1 failed | Restart failed execution | 11 completed partitions do not rerun needlessly; failed partition resumes safely |
| Lost reply after commit | Drop broker reply then trigger retry | Duplicate reply/request does not duplicate outputs |
| Job `COMPLETED`, client timed out | Resubmit identical request | Returns cached/prior result; zero new `run.id` generated |
| Pod killed, metadata `STARTED` | Simulate ungraceful worker crash | Never bypasses via new `JobInstance`; recovery reconciles/fences |
| Source data mutates | Append rows after checkpoint | Restart uses pinned snapshot/manifest without mixing in new rows |
| Two workers contend for partition | Simulate expired lease while old worker still writes DB | Fencing blocks overlap; zero double writes |
| Writer HTTP times out after processing | Replay item | Stable idempotency key; side effect applied once per policy |
| Intentional reprocess | Create repair request with new output version | Properly isolated new `JobInstance`, clear audit/compensation, not confused with restart |
| High load under failures | Multiple jobs/partitions retrying simultaneously | Retry budget, DB pool, and worker concurrency stay bounded |

**Key invariants to assert automatically:**

1. One logical `requestId` maps to at most one `JobInstance` during **restarts**, excluding explicitly declared reprocess/repair runs.
2. Restarts increment **`JobExecution`**, never `JobInstance` for the same logical run.
3. The partition set and source snapshot of a logical run stay immutable across restarts.
4. Never allow two owners write permission on the same partition simultaneously.
5. Target data completes the exact expected business-key set with zero unapproved gaps or duplicate side effects.
6. Every accepted request reaches either a terminal outcome or a traceable recovery state—never forgotten in memory.

A high-value CI test deliberately fails a run after a checkpoint and invokes **the exact production retry path**. Assert `jobInstanceId` stays unchanged, `jobExecutionId` increments, outputs match exactly, and zero duplicate side effects occur. Tests checking only that the final job ends `COMPLETED` can miss this anti-pattern completely.

## 14. Runbook: Cleaning Up After Multiple `JobInstance`s Were Created

When you discover a scheduler spawned multiple instances for one logical request, prioritize **preserving data and stopping overlapping writes**:

1. **Scope:** inspect the request ledger, `JobRepository`, source snapshot, target output keys, involved instances/executions, and active worker owners.
2. **Stop new spawns:** pause auto-incrementing `run.id`/retry launches and lock admission per logical request; never delete metadata to hide the bug.
3. **Control workers:** identify processes, in-flight chunks, partitions, and leases; drain/fence unauthorized writers.
4. **Reconcile side effects:** diff source vs. target by business key; log duplicates, gaps, external effects, and ambiguous transactions.
5. **Choose the source of truth:** designate the authoritative `JobInstance`, execution to recover, or repair run responsible for completion; record the operational decision.
6. **Recover:** if the original instance is restartable, run standard recovery; if non-transactional external data was affected, run deduplication/compensation/repair per business policy.
7. **Verify:** run scoped checksums/counts, confirm zero duplicate owners, terminal statuses, and complete audit trails.
8. **Prevent recurrence:** fix the launcher, pin identifying parameters, and add tests and alerts. Re-enable auto-retry only after validating the fix.

Never arbitrarily delete `BATCH_*` rows for extra `JobInstance`s to "clean up"—that can break history links or cause uncontrolled reruns. For irreversible side effects like payments or emails, run dedicated reconciliation and compensation; a `COMPLETED` `JobExecution` cannot undo them.

## 15. Misconceptions to Remember

| False Claim | Why It Is Wrong | More Accurate Truth |
| --- | --- | --- |
| "Incrementing `run.id` is a restart." | A new identifying parameter creates a different `JobInstance` | Restart with the exact same identifying parameters or failed execution ID |
| "Once the new job finishes, the old job is fine." | The old job's metadata and checkpoints remain separate | Reconcile the logical request and every instance's status |
| "Re-running the same input file auto-skips old records." | A fresh reader starts at row 0; writers do not dedup by default | Combine checkpoints + idempotency + fixed snapshots |
| "Having `JobRepository` makes external side effects exactly-once." | Local DB transactions do not span HTTP/brokers/payments | Use idempotency/outbox and target verification |
| "To rerun a `COMPLETED` job, just change the timestamp." | Can generate unintended duplicate outputs | Launch a new business run/repair with explicit contract and audit |
| "Metadata says `STARTED`, so create another instance." | The old process may still be alive or metadata is stale | Fence and run stale-execution recovery before restarting |
| "Changing `gridSize` does not affect restarts." | If partitioner recomputes names/ranges, items can drop or duplicate | Pin the manifest/partition names for existing logical runs |
| "A new `JobExecutionId` proves safe reprocessing." | A new execution is normal on restart; `JobInstance` must stay identical | Verify instance identity, checkpoints, and outputs |

## 16. Design and Operations Checklist

- [ ] Define logical `requestId`, identifying `JobParameters`, and explicit criteria for starting a **new run**.
- [ ] Ensure retrying a request never generates a fresh identifying timestamp, UUID, or `run.id`.
- [ ] Enforce a unique constraint/request ledger so two launchers never accept the same logical request concurrently.
- [ ] Keep `JobRepository` durable with tooling to inspect execution status, checkpoints, and partitions.
- [ ] Trigger restarts on **the exact same `JobInstance`**, and only when status and ownership allow.
- [ ] Never use `startNextInstance` or `RunIdIncrementer` as a failure recovery path.
- [ ] Verify readers/writers support restart, handle `ExecutionContext` properly, and read from a pinned snapshot/watermark.
- [ ] Keep multi-threaded steps/partitioners thread-safe with immutable partition names and manifests across restarts.
- [ ] Enforce fencing/leases/ownership and clear ACK/reply/dedup protocols on remote workers.
- [ ] Enforce writer idempotency for both databases and external systems outside the Batch metadata transaction.
- [ ] Maintain runbooks for stale `STARTED`/`STOPPING`, `UNKNOWN`, crashes, and rollbacks without arbitrary SQL metadata edits.
- [ ] Test post-commit crashes, lost replies, duplicate requests, failed partitions, and intentional new runs.
- [ ] After recovery, reconcile outputs, verify zero duplicate business keys, and persist complete audit trails.

## 17. Conclusion

**Restarting by creating a new `JobInstance` is an anti-pattern** whenever the true intent is resuming a failed logical job. It blurs the boundary between a **business run** and an **execution attempt**, prevents reusing prior checkpoints, can re-execute entire steps or partitions, and triggers duplicate side effects in distributed systems.

In Spring Batch, preserve identifying parameters, verify `JobExecution` state, use the framework's restart mechanism on the same `JobInstance`, protect partition ownership, and build idempotent writers. Create a new `JobInstance` only for a genuinely new business request or an explicitly scoped, reconciled, and audited repair/reprocess run. That discipline is the foundation for running large workloads with reliable retries and restarts while keeping data and resources under control.
