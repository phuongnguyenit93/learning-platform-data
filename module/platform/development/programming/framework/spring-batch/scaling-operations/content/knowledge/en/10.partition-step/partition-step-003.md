# Partition worker step name in Spring Batch

In Spring Batch, a `PartitionStep` can split a single unit of work into multiple independent `StepExecution` instances to run in parallel. **The worker step name** is the link between the execution configuration and the partition records in `JobRepository`. Naming it properly helps identify which slice of data is running, locate failed partitions, recover jobs, and track performance as workloads scale.

This lesson focuses on **how to define, configure, and use the partition worker step name** in the `SPRING_BATCH_SCALING_OPERATIONS` module, using local partitioning examples on Spring Batch 5.x. The partition identification principles also apply when moving to remote partitioning; messaging transport configuration in distributed runs depends on the chosen technology.

## 1. Distinguishing configuration names from per-execution names

A job using partitioning often involves concepts that are easy to confuse:

| Concept | Role | Example |
| --- | --- | --- |
| `Job` name | Job identifier in configuration | `invoicePartitionJob` |
| Manager `Step` name | Step that creates and coordinates partitions | `invoiceManager` |
| Worker `Step` name | Name of the step containing the processing logic reused across partitions | `invoiceWorker` |
| Partition key | Unique key of a slice of work returned by `Partitioner` | `p0`, `p1`, `p2` |
| Worker `StepExecution` name | Name of a single worker execution on a specific partition | `invoiceWorker:p0` |
| Thread name / worker machine | Infrastructure detail executing the work; may vary across executions | `partition-pool-1` |

**Important rule:** with the standard `SimpleStepExecutionSplitter`, the `StepExecution` name of a partition has the form:

```text
<workerStepName>:<partitionKey>
```

For example, when configuring the worker name as `invoiceWorker` and the `Partitioner` returns three keys `p0`, `p1`, `p2`, the metadata will contain three names:

```text
invoiceWorker:p0
invoiceWorker:p1
invoiceWorker:p2
```

In this naming:

- `invoiceWorker` is the **base name** of the worker step, configured via `new StepBuilder("invoiceWorker", jobRepository)` and referenced in `partitioner("invoiceWorker", partitioner)`.
- `p0` is the **partition key**, i.e., the `String` key in the `Map<String, ExecutionContext>` returned by `Partitioner.partition(gridSize)`.
- `invoiceWorker:p0` is the **full `StepExecution` name**, written to `BATCH_STEP_EXECUTION.STEP_NAME` for operations and restarts.

One configured `Step` can be executed multiple times, each time with its own `ExecutionContext`; therefore, `invoiceWorker:p0` should not be called the name of a separate worker bean. The `invoiceWorker` bean may still be a single `Step` object; partitions are distinguished by their `StepExecution` and context.

## 2. Where is the name generated?

`Partitioner` returns a mapping between **partition keys** and **input data**. `SimpleStepExecutionSplitter` uses the configured worker name to create `StepExecution` instances with full names. `PartitionHandler` receives these `StepExecution` instances and distributes them to workers; results are aggregated back to the manager.

```mermaid
flowchart TD
    J["Job: invoicePartitionJob"] --> M["Manager Step: invoiceManager"]
    M --> P["Partitioner: creates p0, p1, p2"]
    P --> S["SimpleStepExecutionSplitter"]
    S --> A["StepExecution: invoiceWorker:p0"]
    S --> B["StepExecution: invoiceWorker:p1"]
    S --> C["StepExecution: invoiceWorker:p2"]
    A --> W["Step Logic: invoiceWorker"]
    B --> W
    C --> W
    W --> R["JobRepository: per-partition status"]
```

`Partitioner` **does not need** to prepend `invoiceWorker:` to the key itself. If it returns `"invoiceWorker:p0"` while the base name is already `invoiceWorker`, the resulting name will be duplicated as `invoiceWorker:invoiceWorker:p0`.

In this example, `p0`, `p1`, and `p2` are three keys within a single work split; they do not map rigidly to three threads or three machines. The thread pool determines execution resources, whereas the partition key determines the **logical identity** of the work.

## 3. Complete illustrative Java configuration

Suppose the `invoices` table has `id` and `processed` columns:

```sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
```

We want to process records with `id` from `1` to `12` using three partitions. Each partition owns a distinct, non-overlapping `id` range. The code below uses Spring Batch 5.x, Spring Framework, and `JdbcTemplate`; the application needs `DataSource`, `JobRepository`, and `PlatformTransactionManager` already configured.

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class InvoicePartitionJobConfig {

    @Bean
    public Partitioner invoicePartitioner() {
        return gridSize -> {
            long firstId = 1L;
            long lastId = 12L;
            long total = lastId - firstId + 1;
            int partitions = (int) Math.min(total, Math.max(1, gridSize));
            long size = (total + partitions - 1) / partitions;

            Map<String, ExecutionContext> result = new LinkedHashMap<>();
            for (int i = 0; i < partitions; i++) {
                long fromId = firstId + i * size;
                long toId = Math.min(lastId, fromId + size - 1);
                if (fromId > lastId) {
                    break;
                }

                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", fromId);
                context.putLong("toId", toId);
                result.put("p" + i, context); // Stable keys: p0, p1, p2
            }
            return result;
        };
    }

    @Bean
    public Step invoiceWorker(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcTemplate jdbcTemplate) {
        return new StepBuilder("invoiceWorker", jobRepository)
                .tasklet((contribution, chunkContext) -> {
                    ExecutionContext context = contribution
                            .getStepExecution().getExecutionContext();
                    long fromId = context.getLong("fromId");
                    long toId = context.getLong("toId");

                    jdbcTemplate.update(
                            "UPDATE invoices SET processed = TRUE " +
                            "WHERE id >= ? AND id <= ? AND processed = FALSE",
                            fromId, toId);
                    return RepeatStatus.FINISHED;
                }, transactionManager)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(3);
        executor.setMaxPoolSize(3);
        executor.setQueueCapacity(3);
        executor.setThreadNamePrefix("partition-pool-");
        return executor; // Spring manages executor initialization and destruction
    }

    @Bean
    public Step invoiceManager(
            JobRepository jobRepository,
            @Qualifier("invoicePartitioner") Partitioner partitioner,
            @Qualifier("invoiceWorker") Step worker,
            @Qualifier("partitionExecutor") TaskExecutor executor) {
        return new StepBuilder("invoiceManager", jobRepository)
                .partitioner("invoiceWorker", partitioner)
                .step(worker)
                .gridSize(3)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    public Job invoicePartitionJob(
            JobRepository jobRepository,
            @Qualifier("invoiceManager") Step manager) {
        return new JobBuilder("invoicePartitionJob", jobRepository)
                .start(manager)
                .build();
    }
}
```

Compare the two identifier lines in the configuration:

```java
new StepBuilder("invoiceWorker", jobRepository) // Step name running business logic
    // ...

new StepBuilder("invoiceManager", jobRepository)
    .partitioner("invoiceWorker", partitioner)  // Base name used to create StepExecution
    .step(worker);                             // Worker execution logic
```

Both `"invoiceWorker"` values should match and should be managed with a shared constant in large systems to avoid typos. The `@Bean` method name aids dependency injection management, but the **actual `Step` name** here is set directly in `StepBuilder`.

With `gridSize(3)` and the `Partitioner` above, three partitions are created as follows:

| Partition key | `ExecutionContext` | `StepExecution.getStepName()` |
| --- | --- | --- |
| `p0` | `fromId=1`, `toId=4` | `invoiceWorker:p0` |
| `p1` | `fromId=5`, `toId=8` | `invoiceWorker:p1` |
| `p2` | `fromId=9`, `toId=12` | `invoiceWorker:p2` |

The `UPDATE` with `processed = FALSE` makes the example easy to rerun and avoids updating already-marked records. In real applications, you must evaluate idempotency across all side effects yourself, especially when writing files, sending messages, or calling external APIs. `gridSize` is a hint for the number of partitions; actual concurrent threads still depend on `TaskExecutor` and resource limits.

## 4. Inspecting the worker partition name at runtime

Inside worker logic or a listener, read the execution name from `StepExecution`:

```java
String executionName = contribution.getStepExecution().getStepName();
// Example: invoiceWorker:p1

long executionId = contribution.getStepExecution().getId();
// Identifier of the StepExecution record, distinct from executionName
```

The `StepExecution` name is also stored in the metadata table. You can inspect a job run with a query:

```sql
SELECT STEP_EXECUTION_ID, STEP_NAME, STATUS, START_TIME, END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

Sample output:

```text
STEP_NAME          STATUS
-----------------  ---------
invoiceManager     COMPLETED
invoiceWorker:p0   COMPLETED
invoiceWorker:p1   COMPLETED
invoiceWorker:p2   COMPLETED
```

`BATCH_STEP_EXECUTION` stores one row per `StepExecution`. Metrics such as `READ_COUNT` and `WRITE_COUNT` are more meaningful in chunk-oriented steps; the `Tasklet` executing direct SQL above does not automatically produce item read/write counts. If you need statistics on SQL rows changed, record the return value of `JdbcTemplate.update(...)` via logs or a dedicated metric.

When logging, include `jobExecutionId`, `stepExecutionId`, `stepName`, and data range details (`fromId`, `toId`) together. Do not rely solely on thread names to identify a partition, because the executor can reuse threads across multiple partitions.

## 5. Why do stable names determine restartability?

`JobRepository` persists each partition's state, including its `StepExecution` name and `ExecutionContext`. When restarting **the same `JobInstance`** after a failure, the partitioning mechanism matches against stored metadata to determine which work needs to re-run.

Example first run:

| Step execution | Status |
| --- | --- |
| `invoiceWorker:p0` | `COMPLETED` |
| `invoiceWorker:p1` | `FAILED` |
| `invoiceWorker:p2` | `COMPLETED` |

When restarting with default configuration, completed partitions are typically skipped, while `invoiceWorker:p1` is re-executed from its previously saved state. For this to work, **the base worker name and partition keys must be stable**.

Changes to avoid between two executions of the same `JobInstance`:

- Renaming the worker from `invoiceWorker` to `processInvoiceStep` alters the full names of all partitions.
- Changing keys from `p1` to `part-1` or appending random timestamps/UUIDs prevents old partitions from being recognized reliably.
- Changing the mapping of `p0`, `p1`, ... to different data ranges without controlling the input snapshot; a partition could process the wrong slice of data on rerun.
- Changing the partition structure during restart without accounting for already-persisted metadata and `ExecutionContext`.

`SimpleStepExecutionSplitter` contains restart-handling logic and may reuse the stored grid configuration instead of a newly passed `gridSize`. Therefore, **changing `gridSize` is not a reliable way to re-split work for a restarting `JobInstance`**. If you need to re-partition the entire dataset with a new layout, design a new run with appropriate identifying `JobParameters`, while guarding against duplicate processing.

Some `Partitioner` implementations can implement `PartitionNameProvider` to return the list of partition names on restart without recomputing every `ExecutionContext`. When used, the list of names returned by the provider **must match** the keys previously created by `Partitioner.partition(...)`.

## 6. Naming conventions for large workloads

Good names make logs easier to read, simplify SQL analysis, and prevent confusion across workers. A practical operational convention:

```text
<domain>Worker:<partitionKey>
```

Examples:

| Scenario | Worker step name | Partition key | Metadata name |
| --- | --- | --- | --- |
| Processing orders by region | `orderImportWorker` | `region-NORTH` | `orderImportWorker:region-NORTH` |
| Batch reading files | `customerFileWorker` | `file-0007` | `customerFileWorker:file-0007` |
| Updating data by ID range | `invoiceWorker` | `p02` | `invoiceWorker:p02` |

Practical guidelines:

1. **Choose clear, stable business names.** You can use `Manager` and `Worker` suffixes to distinguish roles; avoid generic names like `step1`.
2. **Each partition key must be unique** within the result of a single `partition(...)` call. Prefer simple, readable, deterministic keys.
3. **Fix the meaning of keys.** If `file-0007` represents a file, file listing order must be controlled; when needed, use a more stable file identifier than a list index.
4. **Avoid collisions within a job.** Two managers sharing a worker name and the same set of partition keys can produce identical `StepExecution` names; scope worker names appropriately.
5. **Keep names concise.** Check the `STEP_NAME` column length in your deployed Spring Batch schema (many standard schemas use `VARCHAR(100)`); do not put sensitive data in names because names frequently appear in metadata tables and logs.
6. **Do not encode machine or thread into partition names.** A partition may run on a different thread or machine after retry or restart.

A name is a **logical identity**, not a substitute for data partitioning mechanics. To be safe under concurrent execution, each partition must receive an independent input range or have an explicit duplicate-handling strategy.

## 7. Do names differ between local and remote partitioning?

Conceptually, **no**: the manager still creates `StepExecution` instances from the worker name and partition key, and each worker processes the data slice from its corresponding `ExecutionContext`. The difference lies in the `PartitionHandler` and execution infrastructure.

| Criterion | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Where workers run | Threads inside the same application/JVM | Separate worker processes or machines |
| Dispatch | `TaskExecutorPartitionHandler` or equivalent | Message broker/middleware between manager and workers |
| `StepExecution` name | `invoiceWorker:p0` | `invoiceWorker:p0` (same convention) |
| What must stay aligned | Worker name in builder and the referenced `Step` | Worker name, routing, and context retrieval between manager/workers |
| Monitoring | Thread pool, DB connection pool, partition status | Plus broker, queues, worker availability, timeouts, and duplicate delivery |

In remote partitioning, never equate a partition name with a consumer ID or hostname. A worker can crash and a message can be redelivered; the logical name must stay constant to trace a partition across the job lifecycle. You must control idempotency and `JobRepository` updates when designing distributed environments.

## 8. Diagnosing common errors

| Symptom | Cause to check | Mitigation |
| --- | --- | --- |
| Metadata shows `invoiceWorker:invoiceWorker:p0` | `Partitioner` prepended the worker name to the key itself | Return only key `p0`; let the splitter compose the full name |
| Completed partitions not found on restart | Worker name or partition key changed | Restore naming rules and inspect metadata of the old `JobInstance` |
| Two partitions process overlapping data | `ExecutionContext` entries have overlapping ranges | Verify `fromId/toId` or file lists before increasing concurrency |
| Many partitions exist, yet execution is sequential | `TaskExecutor` lacks workers, pool limits, or resource bottlenecks | Measure durations; inspect executor, JDBC pool, locks, and I/O |
| Logs show the same thread name for multiple partitions | Thread pool reuses threads | Correlate using `stepExecutionId` and `stepName` |
| Metadata save error due to name length | Total length of worker name + `:` + key exceeds schema limit | Shorten names and verify DDL |
| Unusual behavior on job restart after deploy | Worker name or partition splitting logic changed for the same `JobInstance` | Inspect execution/context history; revise restart strategy or run a new job instance |

When a job appears slow, first measure per-partition throughput, data volume skew, CPU, I/O, DB connection count, and lock contention. Having many `StepExecution` names does not mean the system is truly running in parallel or faster; names merely aid analysis and operations.

## 9. Self-check

**Question 1.** A worker step is named `archiveWorker`. The `Partitioner` returns a `Map` with keys `jan` and `feb`. What are the two `StepExecution` names?

**Answer:** `archiveWorker:jan` and `archiveWorker:feb`.

**Question 2.** On restart, should you generate a new `p-<randomUUID>` key for each partition?

**Answer:** No. Partition names must be reproducibly deterministic to match saved execution state. A UUID is only suitable if it is a fixed identifier saved and reused across restarts.

**Question 3.** Does `gridSize(8)` guarantee exactly 8 threads run concurrently?

**Answer:** No. `gridSize` hints the number of partitions; actual concurrency is determined by `Partitioner`, `PartitionHandler`, `TaskExecutor`, and resource limits.

**Question 4.** Why should `new StepBuilder("invoiceWorker", ...)` match `.partitioner("invoiceWorker", ...)`?

**Answer:** The first builder sets the worker logic step's name, while the second supplies the base name for the splitter to construct `StepExecution` names. Keeping them consistent makes metadata, restarts, logs, and remote worker configs easy to correlate.

## 10. References

- [Spring Batch 5.2 — Scaling and Parallel Processing, Partitioning section](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): roles of `Partitioner`, `ExecutionContext`, `PartitionHandler`, and restarts.
- [Spring Batch 5.2 API — SimpleStepExecutionSplitter](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): `workerStepName:partitionKey` naming rule and partition identification responsibility.
- [Spring Batch 5.2 API — PartitionStepBuilder](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html): `partitioner(workerStepName, ...)`, `step(...)`, `gridSize(...)`, and `taskExecutor(...)` methods.
- [Spring Batch 5.2 API — Partitioner](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/partition/support/Partitioner.html): requirements for partition keys and `ExecutionContext`.

**Key takeaway:** `StepBuilder` defines the worker's base name, `Partitioner` defines each slice's key, and `SimpleStepExecutionSplitter` combines them into the `StepExecution` name persisted in metadata. Short, clear, and stable names make partitioning reliably observable and restartable as you scale from multiple threads to multiple machines.
