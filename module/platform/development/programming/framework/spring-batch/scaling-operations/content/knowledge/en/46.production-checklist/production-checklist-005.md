# Restartability Verified Before Deploying Spring Batch to Production

A job processing millions of records can run for hours and fail after most of the data has already been written. Safe operations require that **the job can resume from a valid state after failure**, without dropping records, creating duplicate business effects, or forcing you to delete data to run again. This checklist focuses on how to **prove restartability through configuration, fault-injection testing, and reconciliation evidence**, especially when Spring Batch uses multi-threaded steps, parallel steps, partitioning, or distributed workers.

**Target outcome:** before enabling production schedules, development and operations teams can answer with evidence: which jobs are restartable, which parameters and data snapshot they use, where checkpoints live, whether writes are safe on re-execution, how sudden process deaths are handled, and whether post-restart output matches a single clean run.

## 1. Understand Exactly What Is Being Restarted

In Spring Batch, a **JobInstance** is identified by the job name and the set of **identifying JobParameters**. Each execution of the same instance creates a new **JobExecution**; each step has its own **StepExecution** with status, counters, and an **ExecutionContext** storing progress. **JobRepository** persists this metadata durably so the framework has a basis for resuming work.

Example of an invoice import job with identifying parameters:

~~~text
Job name              = importInvoices
identifying parameters:
  businessDate         = 2026-11-25
  inputSnapshotId      = invoices-20261125-v1

JobInstance #117
  JobExecution #501: FAILED
    validateInput: COMPLETED
    importInvoices: FAILED       (committed up to checkpoint)
    reconcile: not run yet

  JobExecution #508: COMPLETED   (restarted same JobInstance #117)
    validateInput: skipped because already COMPLETED
    importInvoices: resumed from valid checkpoint
    reconcile: executed and completed
~~~

Spring Batch normally skips steps that are already **COMPLETED** when restarting the same `JobInstance`; incomplete steps re-run according to configuration and saved state. This behavior **does not automatically guarantee business-level exactly-once semantics**: an external API call, email, message, or side effect executed before the checkpoint was committed can still be re-executed.

| Term | Meaning | Operational Practice |
|---|---|---|
| **Restart** | Run a subsequent `JobExecution` for the **same `JobInstance`**, using metadata to recover | Keep identifying parameters unchanged, verify status and checkpoint |
| **Retry** | Re-attempt a failed operation during processing, within a cap | Used for transient errors; idempotency still required |
| **Rerun** | Create a **new `JobInstance`** with new identifying parameters | Used for a new batch or intentional reprocessing; needs duplicate protection |
| **Replay** | Re-emit data/messages from the source | Safe only with bounded scope and idempotency or compensation |

Never increment **run.id** or change the processing date to "restart" an old instance: if the altered value is an identifying parameter, the framework treats it as a **new instance**, reading from the beginning and ignoring old checkpoints. Conversely, a **COMPLETED** instance cannot be launched via a normal restart. For instances in **STARTED**, **UNKNOWN**, or **ABANDONED**, verify status and follow the proper recovery procedure; never assume simply triggering restart will work.

## 2. Prerequisites to Prove Before Testing Restart

### 2.1. JobRepository and Metadata Survive Failures

`JobRepository` must use durable storage with backups, a schema matching your Spring Batch version, reliable connectivity, and retention that does not purge metadata while restarts may still be needed. A job can write business data successfully yet fail to recover if **BATCH_JOB_INSTANCE**, **BATCH_JOB_EXECUTION**, **BATCH_STEP_EXECUTION**, or execution contexts are lost.

- Confirm the restarting application connects to the **exact same `JobRepository`** as the failed run, even after pod, host, or worker replacement.
- Confirm metadata read/write permissions, transaction manager, datasource, connection pool, timeouts, and isolation settings handle concurrent load.
- Confirm **ExecutionContext** serialization compatibility between the running version and the version used for restart. Never arbitrarily rename classes, state keys, serializer formats, or schemas while incomplete instances exist.
- Maintain backup, retention, and restore verification policies for metadata; never delete failed executions just to make dashboards look "clean".

### 2.2. Identifying JobParameters and Immutable Inputs

A restart must process **the same logical dataset**, not "the latest data at restart time".

- For files: store a **snapshot ID**, immutable path, checksum, encoding, and schema version; never overwrite contents at the same path between executions.
- For databases: lock watermarks, key ranges, or snapshot versions via identifying parameters or a manifest table. Avoid queries depending on **NOW()**, continuously mutating status flags, or unstable pagination ordering.
- For APIs/queues: persist cursors, offsets, idempotency keys, or manifests per the source contract; arbitrarily recomputing bounds or offsets can drop or duplicate items.
- If business logic depends on code, config tables, or reference schemas, verify compatibility when restarting across deployments.

For example, choose **businessDate=2026-11-25** and **inputSnapshotId=invoices-20261125-v1** as identifying parameters. The physical file path may be a non-identifying parameter if immutable and stably mapped, provided its checksum/snapshot is verified before reopening the reader.

### 2.3. Readers Have Reliable Checkpoints

Stateful readers must properly implement **ItemStream.open(ExecutionContext)**, **ItemStream.update(ExecutionContext)**, and **ItemStream.close()** (when using `ItemStream`), with a unique state name within the step. Checkpoints must point to a **safely committed position**; **saveState(true)** is only useful when the reader actually manages state and runs under the standard lifecycle.

With a single-threaded file reader, the framework can persist read progress to resume at the right line after a rollback. With database readers, require a deterministic sort key, avoid offset paging on mutating datasets, and bound the read window. For custom readers, test failures mid-chunk—not just happy-path runs from start to finish.

**Note:** **saveState(false)** disables checkpoint persistence for that reader; it does not "fix" thread safety. Intentionally re-reading from the start is acceptable only when the entire write path and reconciliation tolerate full replay and tests prove it.

### 2.4. Writers and Side Effects Are Idempotent or Transactional

Chunk-oriented steps normally process and commit per chunk. When the reader, target data, and metadata share **compatible transaction boundaries**, commits and rollbacks can be coordinated. However, writes via **HTTP APIs, email, Kafka, object storage, or a different datasource** do not automatically share a transaction with `JobRepository`.

Dangerous scenario:

~~~text
1. Worker sends a payment request to an external service -> service processes it.
2. Worker crashes before saving checkpoint / acknowledging message.
3. Job restarts or broker redelivers -> payment request is sent again.
4. External service records two transactions if there is no idempotency key.
~~~

Select safeguards matching the business domain: unique constraints on **business keys**, idempotent **UPSERT** operations, stable **idempotency keys** across attempts, **outbox/inbox** tables, deduplication, or audited compensation workflows. Never promise "exactly once" merely because Spring Batch restart is enabled.

## 3. Example: Restartable Invoice File Import

Suppose we must import a CSV snapshot of 100,000 rows, each containing **invoice_id** and **amount**. The target table has a **UNIQUE(invoice_id)** constraint; every attempt of the same `JobInstance` reads the exact same checksum-verified snapshot.

~~~sql
-- PostgreSQL example: business key prevents creating two invoices with the same ID.
CREATE TABLE invoice_import (
    invoice_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

-- With the same data snapshot, repeated writes do not insert duplicate rows.
INSERT INTO invoice_import (invoice_id, amount)
VALUES (:invoice_id, :amount)
ON CONFLICT (invoice_id) DO NOTHING;
~~~

In real models, add a batch/tenant identifier if **invoice_id** is only unique within a scope; also detect same-key conflicts with differing contents rather than silently ignoring them. **ON CONFLICT** here is PostgreSQL syntax, not portable SQL across every RDBMS.

A Spring Batch 5 builder-style configuration illustrating a checkpointed reader and an idempotent writer:

~~~java
@Configuration
class InvoiceImportConfiguration {

    record InvoiceLine(long invoiceId, BigDecimal amount) {}

    @Bean
    @StepScope
    FlatFileItemReader<InvoiceLine> invoiceReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {
        return new FlatFileItemReaderBuilder<InvoiceLine>()
                .name("invoiceFileReader") // Stable state key in ExecutionContext
                .resource(new FileSystemResource(inputFile))
                .linesToSkip(1)
                .delimited()
                .names("invoice_id", "amount")
                .fieldSetMapper(fields -> new InvoiceLine(
                        fields.readLong("invoice_id"),
                        fields.readBigDecimal("amount")))
                .saveState(true)
                .build();
    }

    @Bean
    JdbcBatchItemWriter<InvoiceLine> invoiceWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<InvoiceLine>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO invoice_import (invoice_id, amount)
                    VALUES (:invoice_id, :amount)
                    ON CONFLICT (invoice_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(row -> new MapSqlParameterSource()
                        .addValue("invoice_id", row.invoiceId())
                        .addValue("amount", row.amount()))
                .build();
    }

    @Bean
    Step importStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<InvoiceLine> invoiceReader,
            JdbcBatchItemWriter<InvoiceLine> invoiceWriter) {
        return new StepBuilder("importStep", jobRepository)
                .<InvoiceLine, InvoiceLine>chunk(200, transactionManager)
                .reader(invoiceReader)
                .writer(invoiceWriter)
                .build();
    }

    @Bean
    Job importInvoices(JobRepository jobRepository, Step importStep) {
        return new JobBuilder("importInvoices", jobRepository)
                .start(importStep)
                .build();
    }
}
~~~

Java imports are omitted to focus on the mechanism. The reader above is **stateful and meant for a single-threaded step**. Do not attach a `TaskExecutor` to share this reader across multiple threads without solving thread safety and checkpointing. For high volume, the usual solution is partitioning into independent files/ranges so each worker gets its own reader and state, then re-measuring throughput and accuracy.

Before starting the job, include a validation step verifying that **inputFile points to the right snapshot**, the checksum matches the manifest, and data has not been swapped. This example only shows offset persistence and duplicate-row prevention; it does not cover input validation, bad-record handling, file permissions, or end-of-job reconciliation.

## 4. How Does Restartability Change When Scaling?

| Model | Restart Risks | Mandatory Verification |
|---|---|---|
| **Single step, single thread** | Corrupt checkpoint, mutating source data, duplicate writes | Inject failure mid-chunk; reconcile post-restart output with baseline |
| **Multi-threaded step** | Unsafe shared reader/writer/state; commit order differs from read order | Verify thread safety, isolated state, or idempotent replay; do not trust a single shared offset |
| **Parallel steps** | Already-COMPLETED step re-runs due to config or cross-step side effects | Verify flow dependencies, keys, and write scopes; verify completed steps are skipped on restart |
| **Local partitioning** | Overlapping/broken ranges, partition names changing between executions | Keep partition keys, bounds, and step names stable; recover failed partitions individually |
| **Remote partitioning** | Worker dies, stale results arrive, manager misreads state | Consistent shared metadata; idempotent workers; trigger restart only after confirming old worker stopped writing |
| **Remote chunking / messaging** | Message processed but ACK lost, message redelivered | Deduplicate by business key / message ID; test redelivery, timeouts, duplicate replies, and out-of-order arrivals |

**Partitioning:** each partition needs clear boundaries (e.g., **id 1 to 10,000**, **10,001 to 20,000**), its own **ExecutionContext**, and a stable partition name so the framework recognizes completed worker step executions. If data is re-partitioned on restart, merely changing **gridSize** or the range-splitting algorithm can mismatch metadata, creating overlaps or missed ranges. Changing the number of workers **processing fixed partitions** is distinct from re-splitting partitions.

**Remote chunking:** trace the full path of requests, responses, ACKs, and consumer transactions. Assume messages can be replayed or replies can arrive late, and prove via tests that final output stays exact.

**Multi-threaded step:** a stateful singleton reader is not automatically safe under concurrent calls. Even with synchronization, out-of-order chunk commits can prevent a monotonic checkpoint from representing all completed work. More reliable options are partitioning the source with independent checkpoints or designing explicit replay and deduplication; always re-measure throughput after adding safety controls.

## 5. Mandatory Fault-Injection Test Matrix

Prepare a **fixed data snapshot** with N valid records, K records rejected under known rules, and an expected output checksum. Run a baseline to `COMPLETED`, capturing counts, monetary totals, business key lists, and step/partition counts. Run each scenario below with **its own test `JobInstance`**, while keeping identifying parameters identical across all restarts inside that scenario.

| Fault Scenario | Expected Observation | PASS Criterion |
|---|---|---|
| Throw exception **before chunk commit** | Failing chunk rolls back; restart re-reads uncommitted items | No missing/duplicate data; state resumes from prior committed checkpoint |
| Failure **after several committed chunks** | Earlier chunks remain intact; only remaining work executes | Final output matches baseline, zero duplicate side effects |
| **Controlled stop**, then restart | Execution transitions to `STOPPED` with valid state saved | Restarts cleanly, completed steps skipped as designed |
| **SIGKILL / OOM / host loss** | Metadata may remain `STARTED`, worker/broker may still hold work | Procedure detects orphaned execution, confirms worker stopped, recovers metadata per runbook, and restarts cleanly |
| **Timeout after external service succeeds** | Request may be re-sent | Idempotency key or inbox/outbox prevents second side effect |
| Worker for **one partition** fails | Successful partitions are preserved; failed partition recovers | Exactly one logical result per source key; partition bounds unchanged |
| **Redelivery** of same message | Consumer may process twice | Business record/state reflects only one effective application |
| Restart after **code/schema deploy** | Reader, serializer, or query may be incompatible | Compatibility, drain, or migration strategy exists; no lost state |
| Re-launch **COMPLETED** instance | Framework blocks re-running the same `JobInstance` | No forced duplicate run created by altering `run.id` |
| **Two operators** trigger restart simultaneously | Operational race condition | Only one valid execution proceeds; locks/RBAC/monitoring prevent overlap |

In real crash tests, **do not expect Spring Batch to automatically turn `STARTED` into `FAILED`** after a JVM kill: repository status may remain stale. Have a verified recovery procedure for your exact deployed version. Never manually edit **BATCH_*** tables to bypass restart guards without verifying worker status and following an approved, backed-up, audited procedure.

### How to Execute a Sample Test Cycle

1. Create a 10,000-invoice snapshot, source checksum, and business-key manifest; record job name and identifying parameters. Launch the job with chunk size 200.
2. Wait for at least a few chunks to commit, then inject a failure at a defined point; record **JobExecution ID**, **StepExecution ID**, commit count, read/write counts, logs, and trace IDs.
3. Confirm the execution failed or stopped as expected; if simulating a kill, run the orphaned-execution reconciliation procedure before restarting.
4. Trigger a **restart of the same `JobInstance`**, keeping identifying parameters and snapshot unchanged; record the new `JobExecution ID` and which steps executed vs. skipped.
5. Reconcile output against the baseline: unique key count, total amount, key set, checksums if available, external side-effect counts, and partition statuses.
6. Repeat at pre-commit and post-commit boundaries, after external API side effects, and on individual workers. Re-test after scaling worker count **without changing the partition manifest**.

## 6. Evidence and Reconciliation Queries

Never judge restartability solely by **ExitStatus=COMPLETED**. A completed execution can still leave duplicate rows, missing records, or repeated external API calls.

~~~sql
-- PostgreSQL example; run only against an isolated test dataset.
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT invoice_id) AS unique_invoices,
    COALESCE(SUM(amount), 0) AS total_amount
FROM invoice_import;

-- Track full execution history for a single JobInstance.
SELECT
    j.JOB_INSTANCE_ID,
    e.JOB_EXECUTION_ID,
    e.STATUS AS job_status,
    s.STEP_NAME,
    s.STATUS AS step_status,
    s.READ_COUNT,
    s.WRITE_COUNT,
    s.COMMIT_COUNT,
    s.ROLLBACK_COUNT
FROM BATCH_JOB_INSTANCE j
JOIN BATCH_JOB_EXECUTION e ON e.JOB_INSTANCE_ID = j.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION s ON s.JOB_EXECUTION_ID = e.JOB_EXECUTION_ID
WHERE j.JOB_INSTANCE_ID = :job_instance_id
ORDER BY e.JOB_EXECUTION_ID, s.STEP_EXECUTION_ID;
~~~

Adjust query syntax, bind-parameter format, and schema names for your database and schema version. Counters in **one `StepExecution`** describe only that attempt; across restarts, examine the **entire execution history** and reconcile business data rather than inferring final record counts from a single `read_count` or summing `write_count`. When a writer uses **ON CONFLICT DO NOTHING**, the number of items passed to the writer by Spring Batch does not necessarily equal the number of new SQL rows inserted.

Test records must retain at minimum: Spring Batch/Boot versions and app commit, input snapshot/hash, identifying parameters, chunk/worker/partition config, fault scenarios tested, pre/post-restart `JobExecution` IDs, status/checkpoint details, reconciliation figures, and sign-off from business/operations owners.

### Production Monitoring Metrics for Restarts

- **Lag and progress**: time since last checkpoint, committed items/chunks, running/failed partitions, deviation from baseline throughput.
- **Stability**: restarts per `JobInstance`, rollback/retry/skip errors, `JobRepository` deadlocks or timeouts, worker heartbeat loss.
- **Integrity**: duplicate business keys, missing keys, aggregate discrepancies, message redeliveries, API calls reusing idempotency keys.
- **Operational thresholds**: max duration an execution stays `STARTED` without heartbeat, max permitted recovery attempts, alert triggers, or escalation to manual intervention.

## 7. Runbook When a Production Job Is Interrupted

~~~mermaid
flowchart TD
    A[Detect interrupted job] --> B[Collect JobInstance and JobExecution IDs]
    B --> C{Any workers or messages in-flight?}
    C -->|Yes| D[Stop or isolate stale work, verify side effects]
    C -->|No| E[Inspect JobRepository and checkpoints]
    D --> E
    E --> F{Input snapshot and code still compatible?}
    F -->|No| G[Escalate: restore snapshot or plan migration]
    F -->|Yes| H{Does status allow restart?}
    H -->|No| I[Recover metadata per approved procedure]
    H -->|Yes| J[Restart same JobInstance]
    I --> J
    J --> K[Monitor steps, partitions, retries, and side effects]
    K --> L[Reconcile business results and store evidence]
~~~

Before restarting, an operator must check in order: **(1)** data scope and identifying parameters, **(2)** current execution/step status, **(3)** whether old workers have stopped writing, **(4)** whether metadata and checkpoints are intact, **(5)** whether code/schema/inputs remain compatible, and **(6)** whether the writer and external APIs protect against retries.

When metadata allows restarting, trigger it via **JobOperator** or your integrated batch orchestrator; for example, in versions supporting it, **JobOperator.restart(failedExecutionId)** creates a new execution for the existing instance. Never launch a new job with arbitrary identifying parameters just to bypass a failure. If **UNKNOWN**, **ABANDONED**, orphaned executions, or workers of unknown state appear, run the approved recovery procedure first.

After restart, monitor through terminal completion, then reconcile data and side effects independently of framework status. If discrepancies appear, route the instance into incident response rather than repeatedly restarting on luck.

## 8. Production Sign-Off Checklist

Mark **Passed** only when verifiable evidence, test cases, or operational runbooks are attached to each item.

| Verification Item | Minimum Evidence | Passed When |
|---|---|---|
| **[ ] Instance identity** | List of identifying `JobParameters` and batch/snapshot ID naming rules | Restarts preserve the instance; reruns follow a separate procedure |
| **[ ] Input reproducibility** | Manifests, checksums, watermarks, and input-freezing rules | Two executions read the exact same logical dataset |
| **[ ] Metadata durability** | Pod/host loss test, `JobRepository` backup/restore, retention policy | Metadata and `ExecutionContext` remain accessible |
| **[ ] Checkpoint correctness** | Pre/post-commit failure tests, pre/post-restart logs and states | Committed regions are neither skipped nor misprocessed |
| **[ ] Step lifecycle** | `JobExecution`/`StepExecution` history from restart tests | `COMPLETED` steps are skipped; failed steps resume cleanly |
| **[ ] Reader safety** | Review of `ItemStream`, state keys, sort/range, and thread safety | No unsafe state sharing across threads |
| **[ ] Writer idempotency** | Unique constraints, upsert/dedup or outbox, duplicate-request tests | Re-execution produces no second business effect |
| **[ ] Partition stability** | Partition key/range manifest and worker failure tests | Partition identities stay unchanged on restart |
| **[ ] Distributed recovery** | Worker crash, message redelivery, timeout, and late-reply tests | Old and new workers cannot overlap writes uncontrolled |
| **[ ] Deploy compatibility** | Cross-release restart test or drain/migrate procedure | Serializers, schemas, and code remain compatible |
| **[ ] Stale execution recovery** | Runbook for orphaned `STARTED` executions, owner, audit trail | Safe recovery possible after abrupt crashes |
| **[ ] Data reconciliation** | SQL/checksum/totals/unique business keys vs. baseline | Zero missing/duplicate/corrupted values or side effects |
| **[ ] Observability** | Dashboards, alerts, trace IDs, Execution IDs, and SLA alerts | Stuck executions and data drift are detected early |
| **[ ] Operator drill** | Restart drill log, recovery duration, and outcomes | On-call follows runbook accurately within agreed RTO/RPO |

**Release blockers:** no successful crash-and-restart test; source data can mutate without a snapshot/watermark; writer creates uncontrolled duplicate side effects; reader is unsafe under higher concurrency; no procedure exists for orphaned `STARTED` executions; or post-restart business reconciliation is missing.

## 9. Common Misconceptions

**"The job uses `JobRepository`, so it is guaranteed restartable."** The repository stores metadata, but does not guarantee immutable inputs, accurate reader recovery, or non-duplicating external side effects. End-to-end testing is mandatory.

**"We have retry configured, so we don't need restart."** Retry handles errors inside an active execution. Process crashes, host loss, or controlled stops require recovering the `JobInstance` afterward.

**"Just increment `run.id` and run again."** If `run.id` is an identifying parameter, that creates a brand-new `JobInstance` and ignores old checkpoints, potentially replaying the entire input.

**"Every step will automatically restart from the beginning."** In a normal restart, `COMPLETED` steps are skipped. **allowStartIfComplete(true)** changes this behavior and requires an explicit reason; **startLimit** can cap step attempts. At the job level, settings disabling restarts such as **preventRestart()** must also be checked.

**"Setting `saveState(false)` solves parallelism."** That disables reader checkpoints; it is acceptable only when full replay is intentionally designed with business keys and complete reconciliation.

**"Step `COMPLETED` means business exactly-once."** The framework may have finished chunk processing while external APIs or messages follow at-least-once semantics. Verify using business keys and idempotency keys.

## 10. Self-Check Practice Exercise

Choose an actual long-running or partitioned job. Build a three-column table—**failure point – expected checkpoint – proof of zero duplicates/data loss**—for at least four moments: pre-commit, post-commit, worker disconnect, and pre-message-ACK. Test with a fixed snapshot, capture two `JobExecution` runs under the same `JobInstance`, and reconcile the business-key set against the baseline.

Answer these questions yourself before checking off the checklist item:

1. If a worker is killed right after an external API accepts a request, what prevents a retry from triggering a second business effect?
2. If a deployment alters a reader or serializer while failed executions still exist, how do you verify old `ExecutionContext` entries remain readable?
3. If worker count scales from 4 to 8, which partition keys/ranges must remain fixed so restarts neither drop nor duplicate data?
4. If `JobRepository` shows **STARTED** with no live process remaining, what must the operator verify before recovery?
5. Which metrics prove output correctness even when **read_count** and **write_count** differ across executions?

**Lesson completion standard:** the learner can explain the differences among restart/retry/rerun, describe the checkpoint mechanism of `JobRepository` and `ItemStream`, execute a controlled crash test, restart the exact instance, and provide business evidence of zero missing or duplicate data under the chosen scaling architecture. Only when these criteria are met is **"Restartability verified"** on the production checklist truly confirmed.
