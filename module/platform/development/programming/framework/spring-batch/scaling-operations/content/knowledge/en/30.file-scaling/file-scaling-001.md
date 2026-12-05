# Directory Partitioning in Spring Batch

## 1. When Should You Partition Data by Directory?

Suppose every night a system receives tens of thousands of CSV files organized by region or partner. A single Spring Batch step reading every file sequentially would take hours, even when the machine still has unused CPU and I/O resources. **Directory partitioning** is a way to create independent `StepExecution` instances, where each `StepExecution` processes one directory or a group of directories, and then run multiple workers concurrently.

This lesson belongs to **File scaling** in the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large data workloads by analyzing bottlenecks, choosing an appropriate partitioning model, ensuring thread safety, handling retry/restart, and operating according to real-world resources.

After this lesson, you will know how to:

- Identify when to partition by directory instead of by file, record line, or processing step.
- Implement a `Partitioner` that creates an `ExecutionContext` per directory and configure local partitioning.
- Use `@StepScope` and `MultiResourceItemReader` to isolate each partition's reader.
- Design an immutable input set, checkpointing, idempotency, and restart handling when a directory fails.
- Measure performance, reduce load skew, and scale out to remote partitioning when needed.

## 2. Data Model and Partition Boundaries

Example directory structure of a **finalized import batch**:

```text
/data/import/run-20261126-01/
├── north/
│   ├── orders-001.csv
│   └── orders-002.csv
├── central/
│   ├── orders-001.csv
│   └── orders-002.csv
└── south/
    ├── orders-001.csv
    └── orders-002.csv
```

Each file has the header `order_id,amount` and order data rows. One partition reads the files **sequentially within its directory**; the partitions for `north`, `central`, and `south` can run **in parallel**. Data across directories must be independent, or the writer must handle concurrent writes from multiple partitions.

```mermaid
flowchart TD
    J[Job: importOrders] --> M[Manager Step: partitionDirectories]
    M --> P[DirectoryPartitioner]
    P --> C1["partition0: inputDir=north"]
    P --> C2["partition1: inputDir=central"]
    P --> C3["partition2: inputDir=south"]
    C1 --> W1[Worker Step 1]
    C2 --> W2[Worker Step 2]
    C3 --> W3[Worker Step 3]
    W1 --> R1[MultiResourceItemReader]
    W2 --> R2[MultiResourceItemReader]
    W3 --> R3[MultiResourceItemReader]
    R1 --> DB[(Target Data Store)]
    R2 --> DB
    R3 --> DB
```

In this model:

- **Manager step** uses a `Partitioner` to determine the work units, then delegates coordination of workers to a `PartitionHandler`.
- **Worker step** is a unified step configuration, but each execution receives its own `ExecutionContext` containing the directory path to read.
- **JobRepository** stores metadata for each `StepExecution` and checkpoint state to support recovery.
- **TaskExecutor** only determines the number of workers running concurrently within the **same JVM**. To use multiple machines, you must design **remote partitioning** with suitable messaging/orchestration infrastructure.

Do not confuse `gridSize` with the number of directories: the `partition(int gridSize)` parameter provides a **hint** for how finely to split the work. The `Partitioner` itself defines how many contexts it returns; the example below returns one context for **each directory**, so three directories produce three partitions even if `gridSize` is 4 or 8.

### Comparing Partitioning Boundaries

| Strategy | Best suited when | Risks / trade-offs |
|---|---|---|
| One partition/directory | Each directory contains many small files, and business logic groups by partner/region | One very large directory can dominate total job runtime |
| One partition/file | Files are independent and relatively uniform in size | Many small files create many `StepExecution` rows and metadata overhead |
| One partition/directory group | There are tens of thousands of very small directories | Must produce a stable group list across restarts |
| One partition/byte or line range | A few very large individual files | Must handle record boundaries, encoding, headers, and multi-line formats |

Spring Batch's built-in `MultiResourcePartitioner` creates **one partition per Resource**, which is usually appropriate when each file is a unit of work. It **does not automatically turn a directory into a partition** and may ignore `gridSize`. To make one worker responsible for an entire directory, use a custom `Partitioner` as shown below.

## 3. Execution Sequence of a Job

1. **Finalize input:** the producer finishes writing files, creates a manifest, or marks the import batch as ready. Never let workers read files that are still being written.
2. **List directories:** the manager receives the root directory of a run, filters valid subdirectories, and sorts them deterministically.
3. **Create partitions:** each unique partition name is attached to an `ExecutionContext`, for example `inputDir=/data/import/run-20261126-01/north`.
4. **Run workers:** `TaskExecutorPartitionHandler` dispatches `StepExecution` instances to a thread pool; each worker initializes a reader scoped to its directory path.
5. **Read/write in chunks:** each worker sequentially reads CSV files in its directory, writes target data inside transactions, and updates checkpoints after commit.
6. **Aggregate:** the manager collects worker statuses; the job succeeds only when all required partitions complete according to the job policy.
7. **Persist results and archive:** move inputs to archive or delete them only after reconciliation succeeds and no process needs to restart.

**Distinguish the two kinds of parallelism:** externally, multiple workers process different directories; internally within one worker, `MultiResourceItemReader` reads the files of that directory sequentially. You do not need to add a `taskExecutor` to the worker step itself if the requirement is only directory-level parallelism.

## 4. Creating DirectoryPartitioner

The Java example below illustrates **Spring Batch 6.x** (the `ExecutionContext` package is `org.springframework.batch.infrastructure.item`). In Spring Batch 5.x, the imports and some builder signatures differ; verify the exact API of your project version before applying it.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import org.springframework.batch.core.partition.Partitioner;
import org.springframework.batch.infrastructure.item.ExecutionContext;

public final class DirectoryPartitioner implements Partitioner {
    private final Path inputRoot;

    public DirectoryPartitioner(Path inputRoot) {
        this.inputRoot = inputRoot.toAbsolutePath().normalize();
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (!Files.isDirectory(inputRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalArgumentException("Invalid input root: " + inputRoot);
        }

        List<Path> directories;
        try (Stream<Path> paths = Files.list(inputRoot)) {
            directories = paths
                .filter(p -> Files.isDirectory(p, LinkOption.NOFOLLOW_LINKS))
                .sorted(Comparator.comparing(p -> p.getFileName().toString()))
                .toList();
        } catch (IOException e) {
            throw new IllegalStateException("Cannot list " + inputRoot, e);
        }

        if (directories.isEmpty()) {
            throw new IllegalStateException("No input directories: " + inputRoot);
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < directories.size(); i++) {
            ExecutionContext context = new ExecutionContext();
            context.putString("inputDir", directories.get(i).toString());
            result.put("partition" + i, context);
        }
        return result;
    }
}
```

Key points:

- `Files.list(inputRoot)` only retrieves **direct subdirectories**, without arbitrarily traversing deeper. If you need a multi-level tree, you must clearly define which level is the partition unit and how to prevent duplicates.
- The directory list is **sorted before naming partitions**. When the input is immutable, the same `partition0` will point to the same directory on restart.
- `ExecutionContext` holds only a **String path**. Do not put `Path`, streams, `Resource[]`, or heavy objects into the persisted context of `JobRepository`; the context must serialize safely.
- The example intentionally throws an error if the root is empty. Systems required to treat a run with no data as successful must explicitly specify that behavior.
- `gridSize` is not used to slice the list; limiting **concurrent threads** is handled by the `TaskExecutor` and the handler.

**Limitation of this example:** names `partition0`, `partition1` are stable **only when the directory list does not change**. In production, lock the list before running and keep it unchanged across restarts. With centrally managed directory IDs, you can name partitions using those IDs instead of indices for traceability; IDs must be unique within the same step.

## 5. Using StepScope to Read the Right Directory

Each partition needs its own reader. `MultiResourceItemReader` reads multiple `Resource` objects sequentially within **one step** and delegates to `FlatFileItemReader`; it does not spawn parallel workers by itself.

Example item class:

```java
import java.math.BigDecimal;

public record OrderRow(long orderId, BigDecimal amount) {}
```

Example reader for CSV files with header `order_id,amount`:

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.infrastructure.item.file.FlatFileItemReader;
import org.springframework.batch.infrastructure.item.file.MultiResourceItemReader;
import org.springframework.batch.infrastructure.item.file.builder.MultiResourceItemReaderBuilder;
import org.springframework.batch.infrastructure.item.file.mapping.DefaultLineMapper;
import org.springframework.batch.infrastructure.item.file.transform.DelimitedLineTokenizer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;

@Bean
@StepScope
MultiResourceItemReader<OrderRow> directoryReader(
        @Value("#{stepExecutionContext['inputDir']}") String inputDir)
        throws Exception {

    Path directory = Path.of(inputDir);
    List<Path> files;
    try (Stream<Path> paths = Files.list(directory)) {
        files = paths
            .filter(p -> Files.isRegularFile(p, LinkOption.NOFOLLOW_LINKS))
            .filter(p -> p.getFileName().toString().endsWith(".csv"))
            .sorted()
            .toList();
    }
    if (files.isEmpty()) {
        throw new IllegalStateException("No CSV files: " + directory);
    }

    DelimitedLineTokenizer tokenizer = new DelimitedLineTokenizer();
    tokenizer.setNames("order_id", "amount");

    DefaultLineMapper<OrderRow> mapper = new DefaultLineMapper<>();
    mapper.setLineTokenizer(tokenizer);
    mapper.setFieldSetMapper(fields -> new OrderRow(
            fields.readLong("order_id"),
            fields.readBigDecimal("amount")));
    mapper.afterPropertiesSet();

    FlatFileItemReader<OrderRow> delegate = new FlatFileItemReader<>();
    delegate.setName("ordersCsvDelegate");
    delegate.setLinesToSkip(1);
    delegate.setLineMapper(mapper);
    delegate.setStrict(true);

    Resource[] resources = files.stream()
        .map(FileSystemResource::new)
        .toArray(Resource[]::new);

    return new MultiResourceItemReaderBuilder<OrderRow>()
        .name("directoryReader")
        .resources(resources)
        .delegate(delegate)
        .saveState(true)
        .build();
}
```

For each `StepExecution`, Spring instantiates the `@StepScope` bean and resolves `stepExecutionContext['inputDir']` for the active partition. This gives each worker an isolated reader with its own state and avoids sharing the same `FlatFileItemReader` instance across threads.

Note three points:

1. `Files.list` lists files **directly inside the directory**, without processing subdirectories. If inputs span multiple levels, you need clear rules determining which partition owns which files.
2. `MultiResourceItemReader` requires an **unchanged Resource order** on restart. By default, the reader sorts Resources by filename; pre-sorting simply makes the input predictable. Adding new files or renaming files between runs can cause checkpoints to point to the wrong position.
3. This is a simplified CSV example: you must add charset configuration, empty-file policies, quoting rules, error columns, schema versioning, and checksum/size checks according to your actual data specification.

In production systems, replace direct directory listing with an **immutable manifest** storing the file list of each directory along with size/hash/version. Workers read from the run's manifest to guarantee no files are missed or newly introduced after a restart.

## 6. Configuring the Worker Step and Manager Step

The Spring Batch 6.x example below uses a separately configured writer to persist records to a database. `ordersWriter` must be implemented with proper transaction and business-key locking; the snippet focuses on the **partitioning architecture**:

```java
import org.springframework.batch.core.partition.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.batch.infrastructure.item.file.MultiResourceItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
@StepScope
Partitioner directoryPartitioner(
        @Value("#{jobParameters['inputRoot']}") String inputRoot) {
    return new DirectoryPartitioner(Path.of(inputRoot));
}

@Bean
ThreadPoolTaskExecutor directoryTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(64);
    executor.setThreadNamePrefix("directory-batch-");
    executor.initialize();
    return executor;
}

@Bean
Step directoryWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        MultiResourceItemReader<OrderRow> directoryReader,
        @Qualifier("ordersWriter") ItemWriter<OrderRow> writer) {
    return new StepBuilder("directoryWorkerStep", jobRepository)
        .<OrderRow, OrderRow>chunk(100)
        .transactionManager(transactionManager)
        .reader(directoryReader)
        .writer(writer)
        .build();
}

@Bean
Step partitionDirectories(
        JobRepository jobRepository,
        Partitioner directoryPartitioner,
        @Qualifier("directoryWorkerStep") Step workerStep,
        @Qualifier("directoryTaskExecutor") TaskExecutor executor) {
    return new StepBuilder("partitionDirectories", jobRepository)
        .partitioner("directoryWorkerStep", directoryPartitioner)
        .step(workerStep)
        .gridSize(4)
        .taskExecutor(executor)
        .build();
}
```

The `@Bean` definitions above belong to a `@Configuration` class with the corresponding Java/Spring imports and are assembled into a Job provided by the application. `OrderRow`, `ordersWriter`, and the Job launcher are domain components of the example, not built-in APIs. `inputRoot` should be an **identifying job parameter** pointing to the finalized snapshot directory; restarts must reuse the same `JobInstance` and corresponding identifying job parameter set.

**Why are there two steps?** `partitionDirectories` only splits and coordinates; `directoryWorkerStep` performs the chunk transactions. Each partition creates a distinct `StepExecution`, even though they share the worker step configuration. With a 4-thread pool and three directories, at most three workers run concurrently in this example.

### Implications for Thread Safety

- Stateful readers are declared with `@StepScope`; each partition gets its own reader.
- Singleton processors/writers can be invoked from **multiple worker threads**. If they hold mutable state, buffers, or shared output streams, you must isolate them by scope or guarantee thread safety.
- If each worker writes output files, assign distinct paths per partition and use a safe file publishing mechanism; strictly avoid multiple workers appending to the same file without explicit synchronization.
- When writing to a DB, the number of concurrent transactions is bounded by connection pool size, locks, indexes, and the target system's commit capacity. Size the pool adequately, but do not increase it indefinitely.

## 7. Restart and Data Integrity

Partitioning shines when there are many directories and only a few fail. Suppose `north` and `central` complete, while `south` fails halfway through its second file:

```text
directoryWorkerStep:partition0 (north)   COMPLETED
directoryWorkerStep:partition1 (central) COMPLETED
directoryWorkerStep:partition2 (south)   FAILED

Restart same JobInstance:
  partition0 -> stays COMPLETED
  partition1 -> stays COMPLETED
  partition2 -> re-runs / recovers from checkpoint
```

Spring Batch stores partition status and checkpoints in `JobRepository`; when restarting the same `JobInstance`, already completed partitions are normally skipped, while failed/incomplete partitions are re-executed. However, **exact-record** recovery depends on `ItemStream` configuration and an unchanged file set.

| Issue | Why is it dangerous? | Solution |
|---|---|---|
| Adding a new directory to root | The order of `partition0, partition1...` may shift | Freeze the directory manifest; preserve partition names and input root |
| Adding a file to an active directory | `MultiResourceItemReader` file positions may shift on restart | Freeze the file manifest; prevent producers from modifying inputs |
| Replacing contents of a same-named file | Checkpoint still points to the old offset, but records have changed | Make inputs immutable; verify checksum/size and version |
| Worker fails after DB write before metadata update | Re-running may insert duplicate records | Idempotent writer, unique key, appropriate transactions |
| Target writer does not support rollback | Chunk rollback does not undo external side effects | Outbox/idempotency key, reconciliation and compensation mechanisms |
| Archiving files before the job finishes | Restart cannot find resources at the old path | Archive only after job completion and reconciliation |

**ExecutionContext is not a store for large manifests.** A partition context should hold small fields such as `inputDir`, `manifestUri`, `manifestVersion`, or `partitionId`; the manifest itself can reside in a separate store with versioning and checksums. Only persist values compatible with the `JobRepository` serializer.

**Separate input snapshots from output results:** never let `Files.list` pick up the same directory where a writer is creating files. If ingestion and output generation occur within the same directory tree, enforce clear naming patterns or directory levels so workers never re-read their own outputs.

## 8. Retry, Skip, and Handling Corrupt Files

A partition may contain many files. If `orders-002.csv` is malformed, the error policy should match the severity:

- **Transient errors:** temporary DB outage, unresponsive object storage, or downstream quota exhaustion; retry with backoff and a retry limit.
- **Single-record errors:** skip with a skip limit and persist to an error table if business rules allow; record the filename, line number, and partition ID for reconciliation.
- **Single-file errors:** do not silently skip an entire file when the reader fails; if file-level quarantine is desired, use a dedicated validation step or an independent per-file handling policy.
- **Environment errors:** missing input, revoked permissions, or altered manifest; fail fast and investigate rather than retrying indefinitely.

Do not assume Spring Batch automatically rolls back side effects from external APIs. Worker step transactions primarily protect transactional resources such as databases. If a writer calls a payment service or sends notifications, use an explicit idempotency key.

### Preventing Duplicates with a Business Key

Example target table:

```sql
CREATE TABLE imported_order (
    import_run_id VARCHAR(64) NOT NULL,
    source_order_id BIGINT NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (import_run_id, source_order_id)
);
```

The writer can perform an `UPSERT` keyed by `(import_run_id, source_order_id)` or an equivalent business rule. Do not use `partition0` as part of a record's unique key: a partition is an orchestration unit that may change if you switch from directory partitioning to file partitioning.

## 9. Load Skew and Performance Tuning

Three directories have different sizes: `north` has 10,000 records, `central` has 800,000, and `south` has 20,000. Even with four threads, the job is dominated by the `central` partition. This is **data skew**, a common work-splitting design pitfall in file scaling.

Approximate metrics:

```text
effective concurrency <= min(
    number of runnable partitions,
    number of worker threads,
    system DB / I/O / network capacity
)

throughput = committed records / measured elapsed time
```

| Parameter | Increasing it may help | Must also check |
|---|---|---|
| Worker thread count | Process more independent directories concurrently | Disk contention, DB pool, locks, context switching |
| Chunk size | Fewer transactions/commits | Memory usage, larger rollbacks, lock duration |
| Partition count | Better work distribution across workers | `StepExecution` overhead, logs/metrics, metadata load |
| Files per directory | Convenient business grouping | Load skew, file open/close overhead, sequential reader |
| DB connection count | Reduce connection wait under many writers | DB may saturate CPU/disk/indexes/locks |

**How to reduce skew:**

1. Inventory files by size or estimated line count during a preparation step.
2. If one directory is very large, split it further by **file** or finalized file groups. A directory partition does not have to remain the permanent unit of splitting.
3. If there are thousands of very small directories, bundle multiple directories into **one partition** with roughly equal total bytes/records.
4. Never merge two data groups that have cross-group ordering or transactional constraints without designing proper synchronization.
5. Benchmark 1, 2, 4, and 8 workers on realistic data, measuring both total job duration and DB/I/O utilization rather than CPU alone.

### Recommended Operational Metrics

| Layer | Metrics |
|---|---|
| Overall job | Start/end time, records/sec, COMPLETED/FAILED partition count, restart count |
| Per partition | Directory ID, file count, bytes, records, duration, active file, retry/skip count |
| Reader | Read rate, open file count, filesystem/object storage latency, parse errors |
| Writer | Commit duration, write rate, DB connection wait, lock wait, deadlocks, blocked duplicates |
| System | CPU, RAM, GC, disk throughput/IOPS, network, thread count, and executor queue depth |

A long executor queue is not proof that you should add more threads. If the DB is already at its commit limit, adding workers only causes threads to wait longer and increases resource contention.

## 10. Operating Safely Across Multiple Machines

The example above uses **local partitioning**: the manager and workers run as threads in the same process/JVM. With 10 TB of data where one machine lacks capacity, you can move to **remote partitioning**, where worker steps execute across multiple instances. `DirectoryPartitioner` still creates execution contexts per directory, but a `PartitionHandler`/integration flow is needed to dispatch coordination over middleware.

Across multiple machines, the `/data/import/...` path must be **consistently visible** from every worker. Options include:

- A shared filesystem mounted at the exact same path, with controlled locking and throughput.
- Object storage; `ExecutionContext` stores a URI/prefix or manifest ID, and workers download/stream `Resource` objects via an appropriate adapter.
- A work-item distribution service over API, handling authentication, retries, and timeouts.

A local path on the manager machine does not automatically exist on worker machines. Do not simply scale up Pods and expect the manager's `FileSystemResource` to be accessible on every node.

Establish an input handoff workflow: producers write to a staging area, verify checksums, publish the manifest, and only then transition the batch status to **ready**. Only after the job succeeds is the batch transitioned to **processed/archived**. This prevents workers from reading incomplete files and reduces the risk of file list discrepancies across restarts.

## 11. Common Mistakes and How to Spot Them

| Symptom | Likely cause | How to verify |
|---|---|---|
| Only one partition runs despite 8 threads | Only one directory exists; `Partitioner` returned one context | Log partition count and inspect directory listing |
| Increasing threads does not speed up the job | One directory holds most of the workload, or target DB is bottlenecked | Compare per-partition durations and DB metrics |
| Duplicate or missed records after restart | File list changed, checkpoints not saved, or writer lacks idempotency | Compare manifest/hashes, `ExecutionContext`, and commit history |
| Reader fails under multiple workers | Sharing a stateful reader instead of using `@StepScope` | Check bean scope and call stack |
| Workers corrupt or overwrite output files | Multiple partitions write to the same output path | Use partition-specific output paths and merge in a later step |
| Works locally, fails to find files remotely | Remote worker hosts lack the mount or valid URI | Verify access from the actual worker host/container |
| Too many tiny `StepExecution` records | Overly granular per-file or per-directory partitioning | Group units from the manifest and control overhead |
| Job completes but record count is short | Files modified, incorrect filter, or overly broad skip policy | Reconcile manifest, total records/bytes, skip logs, and target row counts |

## 12. Verifiable Hands-On Exercise

Create a `run-test-001` directory containing four subdirectories; each subdirectory contains three CSVs with the same schema but different row counts (for example: 2,000, 5,000, 50,000, and 8,000 rows). Use a writer that inserts into a database with a unique key on run ID and order ID.

1. Run with 1 worker; record duration, throughput, CPU/DB utilization, and record count per directory.
2. Re-run on a **new test JobInstance/dataset** with 2 and then 4 workers; compare total runtime and the slowest partition's runtime.
3. Simulate a DB write failure in the 50,000-row directory and verify that `COMPLETED` partitions are not re-executed when restarting the same `JobInstance`.
4. Test input mutation **in a test environment only** (add a CSV before restarting), observe the ordering hazard, and fix it using an immutable manifest.
5. Test duplicate writes with the same key and verify that the unique key/`UPSERT` protects the output; reconcile total committed rows against the input list.
6. Split the 50,000-row directory into two partitions by file or file group and check whether total runtime improves.

A passing result must prove that: no directory is processed twice due to overlapping partitions, total valid records match the input snapshot, restarts do not duplicate data, and concurrency is chosen based on actual throughput and resource limits.

## 13. Architecture Selection Guidelines

**Choose directory partitioning** when folders form a natural business boundary, the input list can be frozen, readers/processors/writers operate independently across folders, and the workload is large enough to justify orchestration overhead.

If there are only a few small files, a single sequential `MultiResourceItemReader` may be simpler and fast enough. If each file is already an independent unit of roughly uniform size, `MultiResourcePartitioner` reduces custom code. If data lives in a few massive files, splitting by folder will not resolve skew; consider splitting by file or record range. When multiple hosts and suitable shared storage are available, remote partitioning lets you scale beyond a single JVM, at the cost of additional infrastructure, observability, and recovery requirements.

The core principle of **file scaling** is choosing **stable, non-overlapping partition boundaries**, keeping inputs immutable throughout a `JobInstance`, isolating stateful readers, and measuring bottlenecks before increasing parallelism.

## References

- [Spring Batch Reference — Scaling and Parallel Processing (Partitioning)](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch Reference — Multi-File Input](https://docs.spring.io/spring-batch/reference/6.0/readers-and-writers/multi-file-input.html).
- [Spring Batch API — Partitioner](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/Partitioner.html).
- [Spring Batch API — MultiResourcePartitioner](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html).
- [Spring Batch API — MultiResourceItemReader](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/infrastructure/item/file/MultiResourceItemReader.html).
