# Restarting Only Failed Partitions in Spring Batch

When processing tens of millions of records, a job can split data into multiple **partitions** and run them in parallel across multiple threads or machines. If three partitions have already finished but the fourth fails, restarting the entire dataset from scratch wastes resources and risks causing duplicate business effects. With **partitioning** and persistent metadata in **Spring Batch**, a **restart of the right JobInstance** can rerun only the incomplete partitions while preserving the results of partitions that are already `COMPLETED`.

This lesson belongs to the **Restartability** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The topic aligns with scaling large data workloads via partitioning and distribution while controlling thread safety, retry/restart, resource bottlenecks, and safe job operations. The focus here is **restarting only failed partitions**; recovering from checkpoints *inside* a partition is also explained to avoid confusing "rerunning a partition" with "reprocessing all data in that partition."

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, and `JobRepository` in partition restarts.
2. Distinguish between restarting an **existing JobInstance** and running a **new JobInstance**.
3. Describe how `StepExecutionSplitter` selects which partitions to rerun and how the manager aggregates status.
4. Design a `Partitioner` that generates stable partition names/data ranges, using checkpointable readers and idempotent writers.
5. Test a single-partition failure, restart the exact run, and verify that already-successful partitions are not executed again.
6. Handle tough operational scenarios: changed inputs, abrupt crashes, remote workers, lost metadata, `gridSize` changes, or deploying a new code version.

## 2. Real-World Scenario: One Failed Partition, Three Successful Partitions

The `invoiceImportJob` job takes a snapshot of four independent invoice files and divides them into four partitions:

| Logical Partition | Owned Data | JobExecution Run 1 Result |
| --- | --- | --- |
| `file-001` | `invoices-001.csv` | `COMPLETED` |
| `file-002` | `invoices-002.csv` | `COMPLETED` |
| `file-003` | `invoices-003.csv` | `FAILED` due to DB timeout |
| `file-004` | `invoices-004.csv` | `COMPLETED` |

The manager step cannot conclude that all partitions succeeded, so the job ends as `FAILED`. After resolving the timeout root cause, the operator **restarts the same JobInstance**:

| Logical Partition | JobExecution Run 2 | Why? |
| --- | --- | --- |
| `file-001` | Not rerun | Partition was previously `COMPLETED` |
| `file-002` | Not rerun | Partition was previously `COMPLETED` |
| `file-003` | Selected to rerun | Partition was not previously `COMPLETED` |
| `file-004` | Not rerun | Partition was previously `COMPLETED` |

After a successful restart, the manager aggregates information across **all four** partitions: the three completed in the first run and the one just recovered. Counting only `StepExecution` records newly created in run 2 will omit the work already completed earlier.

~~~mermaid
flowchart TD
    J["JobInstance invoiceImportJob<br/>snapshot=2026-11-25"]
    J --> E1["JobExecution #101<br/>FAILED"]
    E1 --> M1["invoiceManager"]
    M1 --> A1["invoiceWorker:file-001<br/>COMPLETED"]
    M1 --> B1["invoiceWorker:file-002<br/>COMPLETED"]
    M1 --> C1["invoiceWorker:file-003<br/>FAILED"]
    M1 --> D1["invoiceWorker:file-004<br/>COMPLETED"]
    J --> E2["JobExecution #102<br/>restart, same JobInstance"]
    E2 --> M2["invoiceManager"]
    M2 --> C2["invoiceWorker:file-003<br/>restart → COMPLETED"]
    A1 -.-> AG["Aggregate results after restart"]
    B1 -.-> AG
    D1 -.-> AG
    C2 --> AG
~~~

The diagram illustrates the **partitioned step** model; each partition is an independently managed `StepExecution`. Running only `file-003` again is normal behavior **provided** that restart configuration, metadata, and partition identities remain valid.

## 3. Prerequisite: Restarting the Exact JobInstance

Spring Batch distinguishes three entities:

| Concept | Meaning on Restart |
| --- | --- |
| `JobInstance` | Identity of a logical processing run, defined by job name and **identifying JobParameters** |
| `JobExecution` | A single attempt to run a JobInstance; restarting typically creates a **new JobExecution** for the old JobInstance |
| `StepExecution` | A single step run; in partitioning, each partition is represented by a step execution with a distinct name |

For example, suppose a job has an identifying parameter `snapshot=2026-11-25`. If the first run fails and you want to resume unfinished work next time, you must run **the same JobInstance**. If you arbitrarily increment `run.id` (when it is an identifying parameter) or change `snapshot`, Spring Batch treats it as a **different JobInstance**, with no prior `COMPLETED` history to skip.

~~~text
invoiceImportJob(snapshot=2026-11-25)
    JobInstance #47
        JobExecution #101 FAILED
        JobExecution #102 COMPLETED  <-- restart

invoiceImportJob(snapshot=2026-11-26)
    JobInstance #48
        JobExecution #103 ...        <-- new data batch, not a restart of #47
~~~

Typical conditions that must be satisfied:

- The job is restartable: `preventRestart()`/`restartable=false` is not enabled, and the JobInstance is not already `COMPLETED`.
- The previous run ended in a restartable status such as `FAILED` or `STOPPED`; statuses like `STARTED` left hanging after a crash must be **verified and recovered via operational procedures** before retrying.
- `JobRepository` still retains the JobExecution, StepExecution, and ExecutionContext history; metadata tables must not be deleted or truncated between runs.
- Worker step names, partition names, and data definitions remain stable across runs of the same JobInstance.
- Readers, writers, and side effects tolerate resume/retry; if a partition already partially committed, rerunning it must not corrupt results.

**Note:** If a workflow uses an `end()` transition causing the JobInstance to get `BatchStatus.COMPLETED` despite an error in a step, Spring Batch normally **will not allow restarting** that JobInstance. Job statuses and failure transitions must be designed properly from the start.

## 4. How Does Spring Batch Choose Which Partitions to Restart?

The core components of **partitioning**:

- `PartitionStep` (manager): coordinates splitting work and aggregating results.
- `Partitioner`: returns a `Map<String, ExecutionContext>`; each key is the **logical name of a partition**, and the context holds inputs such as a filename or ID range.
- `StepExecutionSplitter`, typically `SimpleStepExecutionSplitter`: creates or restores the partition `StepExecution` instances to run based on history in `JobRepository`.
- `PartitionHandler`: executes or distributes step executions (e.g., `TaskExecutorPartitionHandler` for local parallel execution or an appropriate transport for remote partitioning).
- `JobRepository`: persists status and checkpoints for jobs, steps, and partitions.

Conceptual processing flow:

~~~mermaid
flowchart TD
    A["Restart existing JobInstance"] --> B["Create new JobExecution"]
    B --> C["Manager partition step runs"]
    C --> D["StepExecutionSplitter reconciles<br/>partition names + JobRepository"]
    D --> E{"Completed previously?"}
    E -->|COMPLETED| F["Skip partition<br/>use stored status"]
    E -->|FAILED / STOPPED / incomplete| G["Restore state<br/>create StepExecution to run"]
    G --> H["PartitionHandler runs worker"]
    H --> I["Save metadata / checkpoint / status"]
    F --> J["Manager aggregates all partitions"]
    I --> J
~~~

By the contract of `StepExecutionSplitter.split(...)`, **`gridSize` is a hint** for partitioning on the initial run; **on restart**, the splitter must reconstruct the partitions from the prior failed run and return only the subset needing rerun, so the `gridSize` hint may be ignored.

Step execution names typically follow the pattern:

~~~text
<workerStepName>:<partitionKey>

invoiceWorker:file-001
invoiceWorker:file-002
invoiceWorker:file-003
invoiceWorker:file-004
~~~

In this example, `file-003` is the **key returned by the Partitioner**, while the full metadata name is prefixed by Spring Batch with the worker step name. Therefore, you must not rename `invoiceWorker` to `invoiceWorkerV2` or `file-003` to `part-3` between runs of the same JobInstance without a metadata migration plan.

### 4.1. "Only Failed Partitions" Does Not Mean Processing Only Failed Records

A partition might process 10,000 lines in chunks of 200 records, commit 8,000 lines, and then fail. On restart:

1. **The partition is selected to rerun** because its `BatchStatus` is not `COMPLETED`.
2. If the `ItemReader`/`ItemStream` properly saved its checkpoint in `ExecutionContext` and the input has not changed, the reader can resume from the **committed checkpoint** rather than the very first line.
3. The chunk in progress when the crash occurred can typically be replayed because it was not committed; the writer must have suitable semantics to handle replay.
4. If the reader does not save state, cannot restore its checkpoint, or the input changed, the partition may re-read from the start, misprocess data, or require manual recovery.

**Two distinct recovery layers:** Spring Batch selects **which partitions to run** based on step metadata; inside a partition, the checkpoint determines **where reading resumes**.

## 5. Partition Names and Input Data Must Be Stable

This is the single most critical requirement for a custom partitioner.

### 5.1. Partitioning by File

With a snapshot containing three immutable files:

| Partition Key | Initially Assigned `ExecutionContext` |
| --- | --- |
| `file-001` | `inputFile=/data/snapshots/2026-11-25/invoices-001.csv` |
| `file-002` | `inputFile=/data/snapshots/2026-11-25/invoices-002.csv` |
| `file-003` | `inputFile=/data/snapshots/2026-11-25/invoices-003.csv` |

Keys must be derived from the **stable logical identity** of the file, not from the incidental order of `File.listFiles()` or sequence numbers tied to `gridSize`. The input snapshot should stay immutable for the lifetime of the JobInstance.

Incorrect example:

~~~java
// Unsuitable if file list/order changes before restart.
int i = 0;
for (File file : inputDirectory.listFiles()) {
    partitions.put("partition" + i++, contextFor(file));
}
~~~

If on day one `partition1` pointed to `A.csv` but on the next run the same key points to `B.csv`, name-based skipping can accidentally skip new work or apply an old checkpoint to different data.

Safe design: write a fixed snapshot/manifest, derive partition names from stable IDs of each data slice, and keep input contents immutable. New files arriving after a job failure should belong to a new JobInstance or be handled via an intentional supplementary workflow.

### 5.2. Partitioning by ID Range

If dividing into ranges `[1..100000]`, `[100001..200000]`, etc., avoid recalculating boundaries from `MAX(id)` at restart time when data is continuously arriving. For example:

~~~text
partition-0001 -> minId=1       maxId=100000
partition-0002 -> minId=100001  maxId=200000
partition-0003 -> minId=200001  maxId=300000
~~~

Ranges must be determined from a snapshot or data cutoff fixed during the initial run. The reader query must constrain strictly to the assigned range, have stable ordering, and enforce a consistent policy for records modified during processing.

### 5.3. `PartitionNameProvider` to Optimize Restarts

Spring Batch provides the optional `PartitionNameProvider` interface. If a `Partitioner` implements this interface, on restart the splitter can call `getPartitionNames(int gridSize)` to fetch **names** instead of forcing the partitioner to recompute expensive `ExecutionContext` maps; the contexts of existing partitions are restored from metadata.

~~~java
// Interface sketch; the returned names must match the keys of partition(...).
public Collection<String> getPartitionNames(int gridSize) {
    return List.of("file-001", "file-002", "file-003");
}
~~~

Do not use this interface as a way to generate different names on restart. The list of keys must match the partitioner already used; this is a way to optimize name lookup, **not a way to repartition** already-executed data.

## 6. Java Example: Restartable Local Partitioning

The following example illustrates **Spring Batch 5.2.x**. It has one manager step, one worker step, and three fixed input files. `invoiceWriter` is a business writer that must be provided separately; this writer must execute transactionally and idempotently (see Section 7). The example focuses on partition configuration and reader checkpointing.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class InvoicePartitionConfig {

    @Bean
    public Partitioner invoicePartitioner() {
        // Fixed snapshot. In production, load the manifest per JobInstance.
        Map<String, String> files = new LinkedHashMap<>();
        files.put("file-001", "/data/snapshots/2026-11-25/invoices-001.csv");
        files.put("file-002", "/data/snapshots/2026-11-25/invoices-002.csv");
        files.put("file-003", "/data/snapshots/2026-11-25/invoices-003.csv");

        return gridSize -> {
            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            files.forEach((partitionName, inputFile) -> {
                ExecutionContext context = new ExecutionContext();
                context.putString("inputFile", inputFile);
                partitions.put(partitionName, context);
            });
            return partitions;
        };
    }

    @Bean
    @StepScope
    public FlatFileItemReader<String> invoiceReader(
            @Value("#{stepExecutionContext['inputFile']}") String inputFile) {
        return new FlatFileItemReaderBuilder<String>()
                .name("invoiceReader")
                .resource(new FileSystemResource(inputFile))
                .lineMapper((line, lineNumber) -> line)
                .saveState(true) // save read position in ExecutionContext
                .build();
    }

    @Bean
    public Step invoiceWorker(JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<String> invoiceReader,
            @Qualifier("invoiceWriter") ItemWriter<String> invoiceWriter) {
        return new StepBuilder("invoiceWorker", jobRepository)
                .<String, String>chunk(200, transactionManager)
                .reader(invoiceReader)
                .writer(invoiceWriter)
                // Do not enable allowStartIfComplete(true) if completed partitions should be skipped.
                .build();
    }

    @Bean
    public TaskExecutor partitionTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(3);
        executor.setMaxPoolSize(3);
        executor.setQueueCapacity(3);
        executor.setThreadNamePrefix("invoice-partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step invoiceManager(JobRepository jobRepository,
            Partitioner invoicePartitioner,
            @Qualifier("invoiceWorker") Step invoiceWorker,
            @Qualifier("partitionTaskExecutor") TaskExecutor executor) {
        return new StepBuilder("invoiceManager", jobRepository)
                .partitioner("invoiceWorker", invoicePartitioner)
                .step(invoiceWorker)
                .gridSize(3)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    public Job invoiceImportJob(JobRepository jobRepository,
            @Qualifier("invoiceManager") Step invoiceManager) {
        return new JobBuilder("invoiceImportJob", jobRepository)
                .start(invoiceManager)
                .build();
    }
}
~~~

**Requirements to run this example in practice:** the project needs Spring Batch, a transaction manager, a JobRepository, bootstrap configuration, existing input files, and an `@Qualifier("invoiceWriter")` bean performing real writes. You must declare the application class and dependencies matching your project version. This is a skeleton configuration, not a standalone executable app.

Points to understand:

- `invoicePartitioner` uses the exact same keys `file-001`/`file-002`/`file-003` across every run of the JobInstance. `gridSize` is ignored in this illustrative partitioner because the file count is fixed.
- `@StepScope` creates a separate reader per **StepExecution/partition**, avoiding sharing read positions across worker threads; SpEL pulls the right `inputFile` from the partition's context.
- `saveState(true)` lets the reader store checkpoints in metadata via `ItemStream`. The reader must have a stable name and the job repository must persist the context.
- `ThreadPoolTaskExecutor` caps concurrency here at three threads; raising concurrency requires checking DB pool size, I/O, locks, and writer thread safety.
- `invoiceManager` and `invoiceWorker` have fixed step names. Do not set `allowStartIfComplete(true)` on the worker if the requirement is to restart only incomplete partitions.
- `TaskExecutorPartitionHandler` runs local threads; for remote partitioning, use an appropriate `PartitionHandler` to distribute StepExecutions, though the restart partition-selection semantics still rely on metadata.

### 6.1. Triggering the Restart on the Right Execution

After confirming the previous JobExecution is restartable, use `JobOperator`:

~~~java
// Spring Batch 5.2.x, inside an operational service with JobOperator injected.
long previousExecutionId = 101L; // FAILED/STOPPED JobExecution
long restartedExecutionId = jobOperator.restart(previousExecutionId);

// new JobExecution ID, same JobInstance as previousExecutionId.
~~~

`JobOperator.restart(long)` takes a **JobExecution ID**, not a partition name, and has no "run file-003" parameter. The framework relies on metadata to automatically choose which partitions to run. An alternative is relaunching the same job name with the same **identifying parameters** via `JobLauncher` when the previous JobInstance is in a restartable state. Do not pass a new `run.id` parameter or use `startNextInstance` if the goal is to recover the previous run.

**Do not manually run `invoiceWorker:file-003` alone by creating a different JobInstance:** doing so bypasses manager/partition metadata relationships and easily breaks aggregation or checkpoint consistency.

## 7. Data Safety: Checkpoints, Transactions, and Idempotency

Being able to skip `COMPLETED` partitions is **not enough** to guarantee accurate output. A failed partition may have already partially committed data. Common scenarios:

| Failure Point in Partition | What Is Persisted? | On Restart |
| --- | --- | --- |
| Before chunk commit | DB transaction rolls back, checkpoint has not advanced | The uncommitted chunk may be reprocessed |
| After chunk commit but before the next chunk | Old chunk data and checkpoint saved (if coordinated properly) | Resumes reading from committed checkpoint |
| External API call outside transaction followed by failure | External side effect may have already occurred | May be called again; requires idempotency key/outbox |
| DB write and checkpoint update outside same transaction boundary | Data and cursor risk drifting out of sync | Needs transaction redesign or replay-safe handling |
| Source file modified after failure | Offset may point to a different record | Keep input snapshot immutable or recover manually |

Each `ExecutionContext` update is meaningful only when the writer and transactions adhere to proper semantics. `saveState(true)` does not magically turn every reader/writer into exactly-once: REST API calls or updates to external systems still need their own guarantees.

### 7.1. Idempotent SQL Write Example

Suppose each invoice has a unique `invoice_id`, so a rerun can safely write **the exact same result**:

~~~sql
CREATE TABLE invoice_totals (
    invoice_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- PostgreSQL: assign a deterministic result instead of accumulating.
INSERT INTO invoice_totals (invoice_id, amount)
VALUES (:invoice_id, :amount)
ON CONFLICT (invoice_id) DO UPDATE
SET amount = EXCLUDED.amount,
    processed_at = now();
~~~

Conversely, `UPDATE balance = balance + :amount` will double-count if an item is processed a second time. For non-repeatable side effects (charging payments, sending emails, calling partner APIs), you need durable idempotency keys on the target side, transaction/outbox patterns, or reconciliation mechanisms.

An idempotent writer keeps the system safer when an uncommitted chunk is replayed, metadata is recovered, or a remote worker fails before its completion status is recorded.

### 7.2. Each Partition Has Its Own Checkpoint

`FlatFileItemReader` is stateful. If multiple partitions share **the same mutable reader instance** or StepScope proxying does not behave as expected, cursors can overwrite one another across threads. `@StepScope` solves per-StepExecution instantiation; you still need to inspect writers/processors and any shared state.

In a distributed environment, workers must not rely on local files existing only on a single node if a partition can be retried on another node. Files must be accessible from shared storage or downloaded via a checksummed manifest. Input data should be immutable, versioned, and re-readable after an incident.

## 8. Situations Where "Restart Only Failed Partitions" Breaks

| Situation | Symptom | Resolution |
| --- | --- | --- |
| Running the job with a new identifying `run.id` | All partitions run as a fresh batch | Restart the existing JobInstance/JobExecution |
| Loss of `BATCH_STEP_EXECUTION` or `BATCH_STEP_EXECUTION_CONTEXT` | Completed partitions are not recognized or checkpoints are missing | Protect/back up JobRepository; never purge metadata while jobs may still need restart |
| Partitioner changes keys based on file order | Partitions skipped incorrectly or given wrong input | Pin the manifest, names, and partition mapping |
| Renaming worker step during version upgrade | Does not match old `StepExecution` | Preserve identity across restarts; plan migrations carefully |
| Enabling `allowStartIfComplete(true)` on worker | Already-completed partitions may rerun | Keep default `false` unless rerunning is required |
| Setting `startLimit(1)` | Failed partition may be rejected on the next attempt | Configure limit to match restart policy |
| Job marked `COMPLETED` via flow `end()` | JobInstance cannot be restarted | Use `fail()`/`stop()` transitions matching business rules |
| Hard crash leaving metadata in `STARTED`/`UNKNOWN` | Cannot safely restart immediately | Confirm workers stopped, reconcile output, recover metadata via valid procedures |
| Source data altered after failure | Checkpoint no longer points to the right item | Keep input snapshot immutable |
| Remote retry with non-idempotent writer | Duplicate writes despite matching partition name | Design replay-safe outputs and side effects |

### 8.1. What Specific Effect Does `allowStartIfComplete` Have?

By default, a `COMPLETED` step is skipped on restart. Setting `allowStartIfComplete(true)` on the worker step **permits** the splitter to select already-completed partitions to rerun. This is an intentional setting for certain steps that must re-execute; it overrides the "failed partitions only" policy.

If the **manager step** already `COMPLETED` in a prior run but a subsequent step failed, restarting the job normally skips the entire manager step. Do not conclude "partitioning does not restart" in this case: the partitioned step simply succeeded already and does not need to rerun.

### 8.2. `gridSize` Is Not a Tool for Fixing Failed Partitions

Suppose the initial run used `gridSize=16` and some partitions failed. Changing it to `gridSize=8` on restart **does not mean** Spring Batch merges into 8 partitions or recalculates data boundaries: the splitter may ignore the grid size hint while restoring the previous partition set.

If you need to adjust sharding to optimize performance, apply it to a **new JobInstance** on a new snapshot, or follow an explicit migration procedure. Never change the partition count to "reset" a restart failure.

## 9. Local Partitioning vs. Remote Partitioning: Similarities and Differences

| Criterion | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Worker execution | Multiple threads in the same process | Workers across multiple JVMs/containers/nodes |
| Partition identification | Worker step name + partition key | Same principle |
| Source of truth for restart | `JobRepository` | `JobRepository`, accessible or consistently integrated by workers/manager |
| Failure recovery | Thread/step fails, local manager tracks it | In addition to step errors: broker, network, worker crashes, late replies |
| Input | Can read from shared local disk on the same host | Needs file/object storage/database accessible across nodes |
| Idempotency | Needed for retries/checkpoints | Even more critical because completion status may not sync instantaneously |

Spring Batch provides partition metadata to support restarts independently of local or remote execution, yet custom transports must still honor the `PartitionHandler` contract and update status consistently. In remote partitioning, "the worker finished writing" and "the manager knows the worker finished" are **two separate events**. If a response is lost or status is misreported, reconcile metadata and output before replaying.

Do not claim "only failed partitions" implies system-wide exactly-once semantics. The framework avoids intentionally rerunning completed partitions; business effects still require transactions and idempotency.

## 10. Inspecting Metadata to Decide on a Restart

Spring Batch persists metadata in tables typically including:

- `BATCH_JOB_INSTANCE`: JobInstance identity.
- `BATCH_JOB_EXECUTION`: status of each job run.
- `BATCH_STEP_EXECUTION`: `STEP_NAME`, `STATUS`, `READ_COUNT`, `WRITE_COUNT`, timestamps, and failure info for manager/workers.
- `BATCH_STEP_EXECUTION_CONTEXT`: checkpoint/state per StepExecution.

Illustrative **read-only** query against the default metadata schema:

~~~sql
SELECT
    ji.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS AS job_status,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS step_status,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
    ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION se
    ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_NAME = :jobName
  AND ji.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.JOB_EXECUTION_ID, se.STEP_NAME;
~~~

When inspecting `invoiceWorker:file-003`, you must look across **the entire JobExecution history of the same JobInstance**: a partition may have a `FAILED` StepExecution in the first run and a `COMPLETED` StepExecution in the next. Aggregating within a single JobExecution alone will omit partitions completed in earlier runs.

Never directly edit `BATCH_*` tables as a shortcut to "mark done" after an error. If status is inconsistent, analyze the root cause, verify no worker is still running, reconcile side effects, and perform a controlled recovery procedure.

### 10.1. Metrics to Monitor

| Metric | Question It Helps Answer |
| --- | --- |
| Count of `COMPLETED`/`FAILED`/`STOPPED` partitions | How much work remains to recover? |
| Last commit/checkpoint time of a partition | Which portion of data may need reprocessing? |
| Read/write/skip/retry counts per partition | Which partition has anomalies or data errors? |
| Per-partition duration, p95/p99 | Is skew or an oversized shard slowing the entire job? |
| DB pool, lock waits, CPU, memory, I/O | Will restarting multiple partitions overload the target? |
| Broker queue backlog and live worker count | Are any remote partitions lost or replying late? |

When restarting only one partition, total job time can drop sharply compared to rerunning every partition; however, do not assume runtime scales linearly with partition count, because the failed partition might be the largest shard or the bottleneck might lie in DB/I/O.

## 11. Hands-On Testing: Proving Only Failed Partitions Rerun

Set up three immutable files corresponding to `file-001`, `file-002`, and `file-003`, each with verifiable invoice counts and totals. Log `jobExecutionId`, `stepExecutionId`, and `stepName` for each partition.

**Primary scenario:**

1. Run the job with a fixed identifying parameter, e.g., `snapshot=2026-11-25`.
2. Intentionally trigger a transient failure on `file-002` **after at least one chunk has committed**. Let `file-001` and `file-003` complete.
3. Verify that `invoiceManager`/job is `FAILED` and check each worker's metadata: two `COMPLETED`, one `FAILED`.
4. Fix the failure cause while keeping the input, partition names, and identifying JobParameters unchanged.
5. Call `JobOperator.restart(failedExecutionId)`; observe the new JobExecution belonging to the old JobInstance.
6. Verify that in the new run, only the **worker StepExecution needing recovery** appears (in this scenario: `invoiceWorker:file-002`). The two previously `COMPLETED` partitions show zero increase in business execution count.
7. Reconcile the final output totals, `file-002`'s checkpoint, and confirm no duplicate invoices exist.

Expected counts when tallying **worker step execution attempts**:

| Partition | Run 1 | Restart Run 2 | Total Executions |
| --- | --- | --- | --- |
| `file-001` | 1 time, succeeded | 0 | 1 |
| `file-002` | 1 time, failed | 1 time, succeeded | 2 |
| `file-003` | 1 time, succeeded | 0 | 1 |

The value "2" for `file-002` means **two partition execution attempts**, not that every item was written twice. Checkpointing allows resuming from the uncommitted portion.

**Additional tests to include:**

| Scenario | Expected Outcome / What to Verify |
| --- | --- |
| Restarting when job is already `COMPLETED` | Does not perform a normal restart; throws expected exception |
| Changing identifying `run.id` | Creates a new JobInstance; proves it differs from restart |
| Changing `gridSize` on restart | Do not expect existing partitions to be re-split |
| Changing order of files returned by filesystem | Keys/manifest still preserve stable mapping |
| Worker crash right before and right after commit | Accurate output, valid checkpoint, safe retry |
| Remote worker loses connection after writing to DB | No duplicate side effects during recovery |
| Intentionally enabling `allowStartIfComplete(true)` | Verifies non-default rerun policy |
| Input modified between two attempts | Detects snapshot immutability violation and halts recovery |

For integration tests, use a persistent `JobRepository` and real verifiable output data. A test that merely mocks a `Partitioner` returning a few keys without restarting across two `JobExecution` runs does not prove this requirement.

## 12. Operational Checklist Before Hitting Restart

- **Identify the exact JobInstance:** verify the job name, identifying parameters, and most recent failed JobExecution.
- **Prevent unintended concurrent runs:** confirm no old execution/worker is still actively processing the partition.
- **Reconcile metadata:** which partition names are `COMPLETED`, `FAILED`, `STOPPED`, or in an unknown state?
- **Protect inputs:** manifest, files, ID ranges, and data versions match the previous run.
- **Check checkpoints:** do readers/writers persist `ExecutionContext` properly, and do transactions maintain consistency?
- **Control side effects:** DB upserts, unique keys, outbox, and API idempotency align with business rules.
- **Ensure sufficient resources:** worker concurrency, DB pool, network, I/O, and timeouts are properly sized.
- **Monitor after restart:** only partitions needing recovery spawn new step executions, the job finishes, and final data is reconciled.

If any partition-identification condition or checkpoint is no longer trustworthy, do not "force a run" by changing `run.id` or editing metadata tables. Design a separate, reconciled **reprocess** batch instead of treating it as a safe restart.

## 13. Common Misconceptions

| Statement | Assessment |
| --- | --- |
| "If one partition fails, all partitions must rerun." | **False** with properly configured partitioning restart: `COMPLETED` partitions are preserved. |
| "Change `run.id` for a quick restart." | **False** if it is an identifying parameter: that starts a new JobInstance. |
| "Changing `gridSize` will re-split failed partitions on restart." | **False**: the splitter can restore old partition identities and ignore the new hint. |
| "Partition names are only for logging display." | **False**: names are logical keys used to match `StepExecution` records in metadata. |
| "Restarting a partition always means reading from the first record again." | **Not necessarily**: a reader with a valid checkpoint can resume from the committed chunk. |
| "There are no duplicate-write bugs if Spring Batch skips completed partitions." | **False**: the failed partition may have partially committed, and out-of-transaction side effects can still repeat. |
| "`allowStartIfComplete(true)` makes restarts safer." | **Not by default**: it can rerun completed partitions, contradicting this lesson's goal. |
| "Remote partitioning guarantees exactly-once across all external systems." | **False**: you must account for transaction boundaries, metadata, transport, and idempotency. |

## 14. Self-Assessment Questions

1. A job has five partitions: four `COMPLETED` and one `FAILED`. When restarting the right JobInstance, which worker step will run again? How does the manager aggregate read/write counts?
2. Why can adding an identifying parameter `run.id=2` cause the job to reprocess all files?
3. A `Partitioner` assigns the key `partition0` to a different file after the directory listing order changes. What can go wrong?
4. A partition committed 800/1,000 lines before failing. What conditions are required for restart to read only the remaining portion?
5. When should `PartitionNameProvider` be used? Does this interface allow changing partition identities?
6. A remote worker already wrote data, yet the manager has not received the result. Why should you not immediately conclude the worker never ran?
7. Distinguish between raising worker concurrency, changing `gridSize`, and creating a new JobInstance when tuning operational architecture.

**Self-check hints:** (1) Only incomplete partitions rerun under default policy; manager results include previously completed partitions. (2) The JobInstance changes. (3) Metadata and checkpoints get bound to the wrong data. (4) Immutable input, durable ItemStream checkpoints, safe transactions and writers. (5) Optimizes name lookup, requires identical keys. (6) Performing a side effect and reporting completion are two separate events. (7) Concurrency adjusts execution capacity, `gridSize` is a partition-splitting hint, and a new JobInstance is a separate processing batch.

## References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partition mechanisms, manager/worker, restarts, and `PartitionNameProvider`.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): current version documentation; verify API differences if upgrading from Spring Batch 5.x.
- [Spring Batch 5.2 API — `SimpleStepExecutionSplitter`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): using `JobRepository` and history to determine partitions to run, and `gridSize` on restart.
- [Spring Batch 5.2 Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): `startLimit` and `allowStartIfComplete`.
- [Spring Batch API — `JobOperator`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): `restart(executionId)` and required statuses.

**Core takeaway:** "Restarting only failed partitions" is the coordination of the **same JobInstance**, **persistent metadata**, **stable partition names**, **a splitter selecting only runnable StepExecutions**, and **checkpoints/idempotency**. When these conditions hold, large data jobs can recover quickly without wasting resources rerunning completed partitions or corrupting business outcomes.
