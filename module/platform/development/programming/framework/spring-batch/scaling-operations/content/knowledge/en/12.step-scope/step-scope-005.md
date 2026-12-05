# @StepScope for Partitioned Writers

## 1. Why Does Each Partition's Writer Need Its Own Scope?

In the **Step scope** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch for large data workloads while keeping thread safety, checkpointing, retry/restart, and performance under control. When splitting a step into multiple **partitions**, each partition typically handles a distinct subset of data: an ID range, transaction date, tenant, or shard. If all partitions share a single stateful writer and a single output destination, the program easily suffers collisions over buffers, file positions, checkpoints, or write locks.

The **`@StepScope`** annotation addresses this common need: it creates a **separate writer object for each `StepExecution`**, while retrieving the current partition's configuration from `stepExecutionContext` via *late binding*. For example, partition 0 writes `part-000.csv`, and partition 1 writes `part-001.csv`; the two writers have independent resources and write states.

After completing this lesson, you will be able to:

- Distinguish the scope of a `StepExecution` from the scope of a thread, job, or JVM.
- Use `@StepScope` and `@Value("#{stepExecutionContext['...']}")` to configure a writer per partition.
- Build a local partitioning example with per-partition file writers, dedicated readers, and chunk-level transactions.
- Understand why `ItemStream`/`open()`/`update()`/`close()` and the bean's return type affect restarts.
- Avoid bugs where multiple partitions write to one file, reuse stale state, rename partitions across runs, or overwrite data on restart.
- Know when additional thread-safety testing is needed, especially when running **multi-threaded chunks** inside a worker partition.

> **Core takeaway:** `@StepScope` means **one instance per `StepExecution`**, not "one instance per thread". Standard partitioning assigns a dedicated `StepExecution` to each partition, so a step-scoped writer is configured independently per partition. If that same `StepExecution` spawns multiple threads to process chunks, those threads can still share that execution's scoped writer.

## 2. Understanding StepScope and StepExecution Properly

Spring Batch distinguishes:

| Concept | Meaning | Relevance to the Writer |
| --- | --- | --- |
| `JobInstance` | A logical job identified by name and identifying job parameters | Distinguishes runs and selects stable output paths across restarts |
| `JobExecution` | A single execution attempt or restart of a `JobInstance` | Can contain multiple `StepExecution` instances |
| `StepExecution` | A single step execution, with its own name, status, counts, and context | **The unit `@StepScope` is bound to** |
| Step `ExecutionContext` | State/checkpoint data for a single `StepExecution` | Passes `outputFile`, `fromId`, `toId` to beans and stores restart metadata |
| `@StepScope` | Bean scope provided by Spring Batch and activated during a step | The real target object is instantiated/resolved while a `StepExecution` is running |

Suppose the manager splits data 1–1,000 into four ranges:

| Partition | Illustrative `StepExecution` Name | `fromId`–`toId` | `outputFile` |
| --- | --- | --- | --- |
| `partition0` | `exportWorker:partition0` | 1–250 | `/exports/run-42/part-000.csv` |
| `partition1` | `exportWorker:partition1` | 251–500 | `/exports/run-42/part-001.csv` |
| `partition2` | `exportWorker:partition2` | 501–750 | `/exports/run-42/part-002.csv` |
| `partition3` | `exportWorker:partition3` | 751–1,000 | `/exports/run-42/part-003.csv` |

```mermaid
flowchart TD
    J["JobExecution: exportInvoices"] --> M["StepExecution: managerStep"]
    M --> P0["StepExecution: exportWorker:partition0"]
    M --> P1["StepExecution: exportWorker:partition1"]
    M --> P2["StepExecution: exportWorker:partition2"]
    P0 --> W0["Step-scoped writer 0<br/>part-000.csv"]
    P1 --> W1["Step-scoped writer 1<br/>part-001.csv"]
    P2 --> W2["Step-scoped writer 2<br/>part-002.csv"]
```

Partition 3 is omitted from the diagram for clarity. The worker executions belong to the same `JobExecution` and are coordinated by the manager, yet **each execution has its own `ExecutionContext` and writer**. Four writers can write to four separate files concurrently, depending on the thread pool and storage system capacity.

### How Do Singleton and StepScope Differ?

```java
// Default bean is singleton: one object referenced by all partitions.
@Bean
FlatFileItemWriter<Invoice> sharedWriter() {
    // Configures a single fixed resource: very prone to contention.
}

// Step-scoped bean: a real target is created for each StepExecution.
@Bean
@StepScope
FlatFileItemWriter<Invoice> partitionWriter(
        @Value("#{stepExecutionContext['outputFile']}") String outputFile) {
    // Resource is resolved when the current partition executes.
}
```

With `@StepScope`, Spring injects a **scoped proxy** wherever the bean is injected. The proxy is registered at application startup; the target writer is created/looked up when an active `StepContext` exists. Therefore, `@Value("#{stepExecutionContext['outputFile']}")` is not resolved as a global property when the application context initializes.

Never call methods on a scoped proxy from a manually spawned thread outside a step context expecting it to access `stepExecutionContext`. On threads without a Spring Batch-registered context, you will receive an error like "Scope 'step' is not active". Let the framework coordinate step execution or use a supported context-propagation mechanism.

## 3. When Does a Writer Need @StepScope?

| Scenario | Should `@StepScope` be used on the writer? | Why |
| --- | --- | --- |
| Each partition exports its own CSV file | **Highly suitable** | File name, write position, and checkpoints differ |
| Each partition writes to its own shard, tenant, or table | **Suitable** | Resource/destination is chosen from context |
| Writer holds buffers, row counts, file position, or mutable state | **Usually required** in partitioning | Prevents sharing state across executions |
| Stateless `JdbcBatchItemWriter` writing to the same table | **May not be needed**, if the writer supports concurrent use | Each transaction still gets its own connection and execution state; check DB locking |
| Single-threaded step, fixed writer | Not required | Singleton can be simpler if safe |
| Multi-threaded step without partitioning | **Insufficient to guarantee thread safety** | Chunks can belong to **the same StepExecution** and share one writer |

**`@StepScope` does not automatically turn a non-thread-safe writer into a thread-safe one.** It separates state between `StepExecution` instances. Within a single execution, if multiple threads still invoke `write()`, you must audit the writer and its dependencies.

## 4. Passing Writer Configuration From Partitioner to StepScope

In partitioning, `Partitioner.partition(gridSize)` returns `Map<String, ExecutionContext>`:

- **Map key** identifies the partition name; it should remain stable across restarts.
- **Map value** carries partition-specific parameters like `fromId`, `toId`, and `outputFile`.
- The worker only needs to know its own context, rather than guessing file names from thread numbers or scheduler assignment order.

Example of a partition context:

```java
ExecutionContext partitionContext = new ExecutionContext();
partitionContext.putLong("fromId", 1);
partitionContext.putLong("toId", 250);
partitionContext.putString("outputFile", "/exports/run-42/part-000.csv");
```

In the writer bean:

```java
@Bean
@StepScope
FlatFileItemWriter<Invoice> partitionWriter(
        @Value("#{stepExecutionContext['outputFile']}") String outputFile) {
    // outputFile is the path dedicated to the current StepExecution.
}
```

If you configure `@Value("#{jobParameters['exportDir']}")` directly in the writer, every partition receives **the exact same job parameter**. That is why the `Partitioner` should add a dedicated file name into each context. You can use a job parameter as **the root directory for a run** and use the step context for **the partition's specific file path**.

### Choosing Stable Partition Keys and Paths

Avoid naming files with:

```java
Thread.currentThread().getName()
System.currentTimeMillis()
UUID.randomUUID()
```

These values can change on restart, when a thread pool assigns a partition to another thread, or when a worker moves to another machine. Derive names from stable partition keys/domain ID ranges and identifying job parameters. For production file-writing systems, enforce a policy of **one dedicated output directory per `JobInstance`** so a new job run never accidentally overwrites files from a previous job.

## 5. Spring Batch 5.x Example: One CSV Writer per Partition

The sample below uses the **Spring Batch 5.x** Java API. It exports `invoice_source(id, amount)` into CSV files by ID range. The example hardcodes the ID domain 1–1,000 for clarity; in production, compute ranges from stable data/snapshots and define non-overlapping split rules.

The application assumes `DataSource`, `JobRepository`, and `PlatformTransactionManager` are configured, and the export directory exists before running. The job accepts an identifying parameter `exportDir`, which is a path **dedicated to that job instance**; keep that parameter identical on restart. Use a path suited to the host machine and process write permissions.

```java
import java.math.BigDecimal;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.io.FileSystemResource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class InvoiceExportPartitionConfig {

    record Invoice(long id, BigDecimal amount) {}

    @Bean
    @StepScope
    Partitioner invoicePartitioner(
            @Value("#{jobParameters['exportDir']}") String exportDir) {

        return gridSize -> {
            long minId = 1L;
            long maxId = 1_000L;
            int partitionsRequested = Math.max(1, gridSize);
            long count = maxId - minId + 1;
            long rangeSize = (count + partitionsRequested - 1)
                           / partitionsRequested;

            Map<String, ExecutionContext> result =
                    new LinkedHashMap<>();
            int partitionIndex = 0;

            for (long from = minId; from <= maxId; from += rangeSize) {
                long to = Math.min(maxId, from + rangeSize - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", from);
                context.putLong("toId", to);
                context.putString(
                    "outputFile",
                    Path.of(exportDir,
                        "part-%03d.csv".formatted(partitionIndex))
                        .toString()
                );
                result.put("partition" + partitionIndex, context);
                partitionIndex++;
            }
            return result;
        };
    }

    @Bean
    @StepScope
    JdbcCursorItemReader<Invoice> partitionReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {

        return new JdbcCursorItemReaderBuilder<Invoice>()
            .name("invoicePartitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, amount
                FROM invoice_source
                WHERE id BETWEEN ? AND ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) ->
                new Invoice(
                    rs.getLong("id"),
                    rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }

    @Bean
    @StepScope
    FlatFileItemWriter<Invoice> partitionWriter(
            @Value("#{stepExecutionContext['outputFile']}")
                String outputFile) {

        return new FlatFileItemWriterBuilder<Invoice>()
            .name("invoicePartitionWriter")
            .resource(new FileSystemResource(Path.of(outputFile)))
            .encoding("UTF-8")
            .lineAggregator(row ->
                row.id() + "," + row.amount().toPlainString())
            .shouldDeleteIfExists(false)
            .saveState(true)
            .build();
    }

    @Bean
    Step exportWorker(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<Invoice> partitionReader,
            FlatFileItemWriter<Invoice> partitionWriter) {

        return new StepBuilder("exportWorker", jobRepository)
            .<Invoice, Invoice>chunk(100, transactionManager)
            .reader(partitionReader)
            .writer(partitionWriter)
            .build();
    }

    @Bean
    TaskExecutor exportPartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("invoice-export-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step exportManager(
            JobRepository jobRepository,
            Step exportWorker,
            Partitioner invoicePartitioner,
            @Qualifier("exportPartitionExecutor")
                TaskExecutor executor) {

        return new StepBuilder("exportManager", jobRepository)
            .partitioner("exportWorker", invoicePartitioner)
            .step(exportWorker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
    }

    @Bean
    Job exportInvoicesJob(
            JobRepository jobRepository,
            Step exportManager) {
        return new JobBuilder("exportInvoicesJob", jobRepository)
            .start(exportManager)
            .build();
    }
}
```

**Explanation of key points:**

1. `invoicePartitioner` uses `@StepScope` to read `jobParameters['exportDir']` when **the manager step** runs. It splits IDs into non-overlapping ranges and assigns a distinct `outputFile` per `ExecutionContext`.
2. `partitionReader` has its own scope, so each worker gets a cursor/read state for its own `fromId`/`toId`.
3. `partitionWriter` has its own scope, receives its partition's exact `outputFile`, and opens the corresponding file. Writers never operate on the same file.
4. The writer is declared to return **`FlatFileItemWriter<Invoice>`**, a type implementing `ItemStreamWriter`, so the writer's `open/update/close` lifecycle is recognized by the framework through the scoped proxy.
5. Each `exportWorker:partitionN` is a `StepExecution`; partitions have their own chunk transactions and metadata. There is still only one `Step` bean definition.
6. `gridSize(4)` requests splitting into four partitions; how many workers actually run concurrently depends on the executor, database pool, and real resources. With 1,000 contiguous IDs, the example creates four files.
7. `shouldDeleteIfExists(false)` expresses the intent **not to silently delete existing files** and mask path conflicts. On a fresh run, an old file outside a restart flow can raise an open-file error; allocate a new directory per job instance. On a valid restart, `ExecutionContext` state and the writer's recovery logic govern how it resumes.

This is an educational example focused on `@StepScope` and writer paths. It omits directory creation, global locking across concurrent jobs exporting to the same location, final file publishing, snapshot read policies, and failover tests. For Spring Batch 6.x, check the exact version's Javadoc/builder API rather than assuming 5.x code is 100% compatible.

## 6. A Subtle Bug: Declaring a Return Type That Hides ItemStream

`FlatFileItemWriter` does not only implement `ItemWriter`: it also needs the `ItemStream` lifecycle to open the resource, update checkpoints, and close the file. Therefore, **the `@Bean` method's return type must be specific enough for the framework to detect `ItemStream` through the scoped proxy**.

Error-prone example:

```java
@Bean
@StepScope
ItemWriter<Invoice> partitionWriter(
        @Value("#{stepExecutionContext['outputFile']}") String path) {
    return new FlatFileItemWriterBuilder<Invoice>()
        .name("writer")
        .resource(new FileSystemResource(path))
        .lineAggregator(item -> item.id() + "," + item.amount())
        .build();
}
```

Even though the target object supports `ItemStream`, exposing only the `ItemWriter` type on the bean can prevent the proxy/lifecycle from being detected as expected. For writers needing checkpoints, declare:

```java
@Bean
@StepScope
FlatFileItemWriter<Invoice> partitionWriter(...) {
    // ...
}
```

or an appropriate interface type that includes `ItemStream` if suitable for the implementation. In cases where you create a decorator wrapping an `ItemStream` delegate writer, design an adapter implementing the full contract and register the stream with the step using the proper API; wrapping `write()` alone is not enough.

**`@StepScope` does not replace `.saveState(true)` or implementing `ItemStream.update()`.** Scope manages object lifecycle; checkpointing manages resumability.

## 7. Why Can Separate Writers per Partition Still Corrupt Data?

### 7.1. Two Partitions Pointing to the Same Path

Two separate writer instances pointing to the same `/exports/output.csv` still contend over **the same physical resource**. `@StepScope` does not automatically namespace files or enforce OS-level locks.

**Better approach:** give each partition a stable file name, or a distinct bucket/key in object storage. If business requirements demand one final file, write independent parts first, verify success, and then **merge** in a defined order, publishing the result only when complete.

### 7.2. Writer and Reader in One Step With Multiple Sub-threads

Suppose one partition has a single `StepExecution` and is additionally configured with a `TaskExecutor` inside the worker step to run multiple chunks concurrently:

```text
Partition 2 / StepExecution A
    Worker thread X -> partitionWriter of A
    Worker thread Y -> partitionWriter of A
    Worker thread Z -> partitionWriter of A
```

All three threads still belong to the same execution and can share **the same step-scoped writer**. If the writer contains non-thread-safe state, race conditions return. Avoid combining intra-worker parallelism with a shared `FlatFileItemWriter` unless explicitly designed for thread safety and checkpointing; it is usually much easier to reason about when **each partition executes chunks sequentially**, while multiple partitions run concurrently.

### 7.3. Source Data Mutating After Partitioning

If each partition reads via `BETWEEN fromId AND toId` while the source table receives inserts, updates, or deletes mid-run, the actual items read can differ from when partitions were created. StepScope does not solve snapshot consistency. Consider:

- Freezing a watermark or data version via identifying job parameters.
- Using snapshot/read consistency appropriate to your database engine.
- Locking partition boundaries and predicates on restart.
- Verifying exported business key sets before accepting results.

## 8. Checkpoints and Restarts for Partitioned File Writers

When each partition has its own `StepExecution`, it gets its own `ExecutionContext` and counters in `JobRepository`. A stateful writer can persist checkpoints when the framework calls `update()` aligned with commits. On restart, the framework uses persisted metadata and state to determine what needs to resume, depending on reader/writer restartability.

```mermaid
sequenceDiagram
    participant P as Worker partition2
    participant W as Dedicated FlatFileItemWriter
    participant F as part-002.csv
    participant JR as JobRepository
    P->>W: open(ExecutionContext)
    loop Each chunk executed
        P->>W: write(chunk)
        W->>F: write data (per buffering/transaction)
        P->>W: update(ExecutionContext)
        P->>JR: save checkpoint and metadata transactionally
    end
    P->>W: close()
    Note over P,JR: On failure, use persisted state on restart
```

**Note:** Standard filesystems do not participate in the `JobRepository` JDBC transaction. If the process crashes after flushing data to a file but before committing the checkpoint (or vice versa), you must rely on the writer's restart behavior and real failover tests. Do not infer strict exactly-once guarantees solely from `saveState(true)`.

### Concrete Failure Scenario

Suppose partitions 0, 1, and 3 reached `COMPLETED`, while partition 2 `FAILED` midway through ID range 501–750. Upon restarting **the same `JobInstance`**:

1. Spring Batch looks up partition metadata; with appropriate default configuration, completed partitions usually do not need to re-run.
2. The failed partition is scheduled to re-run under its stable name `partition2`, with the same `outputFile` and range.
3. New step-scoped reader and writer instances are created for the new run's `StepExecution`; prior checkpoint state can be used to resume.
4. Verify that `part-002.csv` did not lose committed portions, duplicate records, or retain corrupt/partial lines.

**Never recompute partition mappings arbitrarily on restart.** If `partition2` was previously 501–750 and becomes 401–600 after restart, the old checkpoint no longer matches the new range. Partition names and slice data must remain stable for the same `JobInstance`.

### Output File and Publishing Policies

A reliable file-export system typically separates two states:

- **Working output** per partition: temporary files or internal prefixes, tied to the JobInstance and partition, used for processing and restarts.
- **Published output**: exposed to downstream consumers only after all partitions finish and a merge/validation step succeeds.

Merely having four files in a directory **does not** prove the job completed: a `FAILED` partition's file may contain only partial data. Before publishing, verify `StepExecution` statuses and reconcile counts/business keys across every slice.

## 9. Local Partitioning vs. Remote Partitioning: Does StepScope Change Meaning?

**The meaning of `@StepScope` stays the same:** the writer is managed per `StepExecution`. What changes is where execution happens and how resources are accessed:

| Topic | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Where workers run | Typically in the same JVM as the manager, via `TaskExecutor` | Separate JVM/machine via messaging |
| Writer scope | Per worker `StepExecution` | Per worker `StepExecution` in the remote process |
| Receiving `ExecutionContext` | Manager splits and hands off to worker executions | Metadata/requests transmit partition details to workers |
| File paths | Usually visible on the same filesystem | Local node paths are **not shared paths by default** |
| Write target | Can use a shared local folder if filenames are isolated | Requires shared storage/object storage or file transfer |
| Thread safety | No state shared between partitions if writer is properly scoped | Each worker gets its own target, yet shared resources must still be checked |
| Restart | JobRepository and per-partition checkpoints | Also requires reliable messaging, worker reconnection, and output re-accessibility |

For example, two workers on two machines both writing `C:\exports\part-000.csv` have identical path strings yet write to **two different disks**. The manager cannot automatically see both files to merge them. Conversely, using a shared folder where partitions accidentally pick the same file causes cross-machine race conditions even with separate writer beans.

## 10. Measuring Performance: StepScope Solves Thread Safety, Not Speed

Creating dedicated writers eliminates contention on **mutable JVM state**, yet throughput remains bounded by shared storage, connection pools, or I/O.

| Metric | What to Measure | Signal Requiring Action |
| --- | --- | --- |
| Duration per partition | Elapsed time from `StepExecution` start to end | Abnormally slow partition, skewed data distribution |
| Read/write counts | `READ_COUNT`, `WRITE_COUNT` per partition | Missing, duplicate, filtered/skipped, or rolled-back items |
| I/O throughput | File write MB/s or items/s, flush latency | Disk/object storage saturation |
| Commit duration | Chunk/transaction latency | Slow commits despite dedicated writers |
| Queue/executor | Active threads, backlog, and task wait times | Increasing partitions without increasing actual concurrency |
| Database connections | Pool active/pending, query latency | Readers holding too many open cursors/connections |
| Memory | Heap, writer buffers, chunk size | Too many concurrent writers/chunks alive |
| Restart | Count of re-run partitions, duplicate/missing IDs | Unstable context/output files |

Suppose each partition writes at 15 MB/s while the storage disk maxes out at 40 MB/s. Running four partitions does not guarantee 60 MB/s; writing to the same disk caps aggregate speed near 40 MB/s or lower due to contention. Measure actual throughput with 1, 2, and 4 workers and representative chunk sizes.

**`gridSize` is not a guaranteed concurrent thread count.** `Partitioner` determines how many partitions are created, while the executor/partition handler and available resources determine how many run simultaneously. If the reader or storage is the bottleneck, adding more step-scoped writers will not fix it.

## 11. Common Errors and How to Diagnose Them

| Error | Possible Cause | Fix |
| --- | --- | --- |
| `Scope 'step' is not active` | Accessing proxy before/outside a StepExecution context | Resolve the bean only while the step is running; do not call directly at startup |
| `outputFile` is null/missing | `Partitioner` omitted the key; SpEL syntax typo | Check `stepExecutionContext['outputFile']` and each partition's context |
| Multiple partitions write to the same file | `outputFile` lacks the partition key or uses a singleton resource | Generate a distinct, stable resource per partition |
| File written yet checkpoint is wrong | Writer `ItemStream` not managed or state not saved | Return a bean type exposing `ItemStream`, enable state, and test restarts |
| Restart creates a differently named file | Using timestamp/thread name/random or changing partition mapping | Use stable keys and identifying job parameters |
| `FileAlreadyExistsException` / writer fails to open file | New job run reuses an old path, or incompatible delete/append policy | Allocate a dedicated directory per JobInstance; check `shouldDeleteIfExists`/restart |
| Remote worker finishes writing but manager cannot see file | Path is on the worker's local filesystem | Use shared storage or push artifacts to a central location |
| Duplicate writes after retry | Non-idempotent side effects or checkpoint out of sync with commit | Transactions, unique keys, staging, and reconciliation |
| Adding partitions slows throughput down | I/O/DB saturated, undersized pool, or excessive overhead | Measure, then reduce concurrency/adjust chunk size appropriately |

## 12. Hands-on Exercise and Self-Check

**Scenario:** A job exports 8 million invoices into daily CSV files. Each partition reads one day's data and produces one file. The job runs on four workers, requires restarting only failed days, and must never publish incomplete files.

Tasks:

1. Design a `Partitioner` returning `dateFrom`, `dateTo`, and `outputFile` for each day. Choose a fixed partition key, e.g., `2026-11-01`.
2. Write a `@StepScope FlatFileItemWriter<Invoice>` reading `outputFile` from `stepExecutionContext`; use a writer supporting `ItemStream` and persist state appropriately.
3. Run 4 partitions and verify the four worker `StepExecution` instances have distinct contexts, independent write paths, and no duplicate business keys.
4. Intentionally fail one partition mid-write; inspect `BATCH_STEP_EXECUTION`, checkpoints, and remaining temporary files.
5. Restart the same `JobInstance`; verify partition names and output paths remain unchanged, and already-succeeded data is not improperly rewritten.
6. Run the merge/publish step only when all partitions are `COMPLETED`; compare the total unique invoice count against the source.
7. Try increasing workers from 4 to 8; measure throughput and I/O pressure before concluding whether performance improved.

**Self-Check Questions:**

1. Why is `@StepScope` on a writer helpful for partitioning yet insufficient if one `StepExecution` also spawns multiple chunk threads?
2. When should you use `stepExecutionContext['outputFile']` instead of `jobParameters['exportDir']`?
3. Why can declaring `@Bean ItemWriter<T>` cause trouble for a `FlatFileItemWriter` that needs `ItemStream`?
4. On restart, why should you avoid using a fresh timestamp or thread name in a partition's file name?
5. If each writer has its own instance yet writes to the same object-storage key, what can happen?
6. In remote partitioning, why doesn't a worker's local file path automatically appear on the manager?

## 13. References

- [Spring Batch Reference — Step Scope and Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html).
- [Spring Batch Reference — Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html#partitioning).
- [Spring Batch Reference — Flat File ItemWriter](https://docs.spring.io/spring-batch/reference/readers-and-writers/flat-files/file-item-writer.html).
- [Spring Batch API — StepScope](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/scope/StepScope.html).
- [Spring Batch API — FlatFileItemWriterBuilder](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/item/file/builder/FlatFileItemWriterBuilder.html).

**Remember:** Use `@StepScope` for partitioned writers whenever **each `StepExecution` needs a writer configured from its own context**, especially for stateful writers or per-partition file/path output resources. Keep partition keys and paths stable, preserve the `ItemStream` lifecycle, and test restarts. Scope separates instances; final correctness still depends on transactions, checkpoints, thread safety within each execution, and storage resource limits.
