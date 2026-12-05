# File Partitioning in Spring Batch

## 1. What Problem Does File Partitioning Solve?

When a Spring Batch job needs to ingest hundreds of CSV, JSONL, or log files each day, processing one file after another sequentially stretches completion time even when CPU, disk, and target system resources remain underutilized. **File partitioning** splits the input set into independent units of work; each worker step reads a single file (or a group of files), processes it, and writes the results. Workers can run concurrently, while Spring Batch tracks each partition's status to support monitoring and restart.

For example, a system receives 12 files `customers-01.csv` through `customers-12.csv`, each with 200,000 records. With a four-thread pool, the manager creates 12 partitions and executes at most four partitions at the same time. Each worker opens only its assigned file; when it finishes, the executor picks up the remaining files.

This lesson belongs to **File scaling** in the `SPRING_BATCH_SCALING_OPERATIONS` module: scaling large-data processing with partitioning, measuring bottlenecks, controlling thread safety, handling retry/restart, and selecting an architecture suited to real-world resources.

Objectives:

- Explain how **file → `ExecutionContext` → worker `StepExecution`** mapping works.
- Configure local partitioning with `MultiResourcePartitioner`, `TaskExecutor`, and a `@StepScope` reader.
- Distinguish one worker processing one file from multiple workers sharing a single reader, as well as **many small files** from **one very large file**.
- Design immutable inputs, stable partition boundaries, idempotent writes, safe restarts, and monitoring.

> **Version note:** Java examples use the **Spring Batch 5.x** API with Spring Framework 6 and Java 17+. Spring Batch 6 introduces package/API changes, so check your target version's documentation before porting code.

## 2. Architecture: Each File Is One Unit of Work

In **local partitioning**, `managerStep` is a `PartitionStep` that coordinates workers within the same JVM. The `Partitioner` returns a `Map<String, ExecutionContext>`: keys are partition names, and values hold the input metadata needed to run a worker. `TaskExecutorPartitionHandler` uses a `TaskExecutor` to invoke the same `workerStep` definition with distinct `StepExecution` instances.

```mermaid
flowchart TD
    JOB["Job: importCustomerFiles"] --> MANAGER["managerStep: PartitionStep"]
    MANAGER --> PART["MultiResourcePartitioner"]
    PART --> C0["partition0 · fileName=customers-01.csv"]
    PART --> C1["partition1 · fileName=customers-02.csv"]
    PART --> CN["partitionN · fileName=customers-N.csv"]
    C0 --> HANDLER["TaskExecutorPartitionHandler"]
    C1 --> HANDLER
    CN --> HANDLER
    HANDLER --> POOL["ThreadPoolTaskExecutor · max 4 threads"]
    POOL --> W1["workerStep · StepExecution A"]
    POOL --> W2["workerStep · StepExecution B"]
    POOL --> W3["workerStep · StepExecution ..."]
    W1 --> READER["Reader @StepScope · isolated resource"]
    W2 --> READER
    W3 --> READER
    READER --> DB["Write to DB per chunk/transaction"]
    DB --> RESULT["Status and metrics per StepExecution"]
    RESULT --> MANAGER
```

The diagram groups the workers into a single reader box to represent **the same reader configuration**; at runtime, `@StepScope` supplies a **separate instance** for each `StepExecution`. Workers must not share read cursors or mutable buffers.

| Component | Responsibility | Key takeaway |
| --- | --- | --- |
| `Resource[]` | List of files selected for the job | Keep the list fixed for the same `JobInstance` to support restarts |
| `MultiResourcePartitioner` | Creates one `ExecutionContext` per `Resource` | **One file = one partition**; ignores the `gridSize` value |
| `managerStep` | Initializes and tracks worker executions | Does not directly read CSV rows |
| `TaskExecutorPartitionHandler` | Submits `workerStep` to the executor | Runs locally within the same JVM |
| `ThreadPoolTaskExecutor` | Bounds how many workers run concurrently | A thread pool of 4 ≠ creating only 4 partitions |
| `FlatFileItemReader` `@StepScope` | Reads only the file in the worker's context | Each worker has its own reader and restart state |
| `JdbcBatchItemWriter` | Writes data within chunk transactions | Must handle locking, duplicates, and idempotency |

Suppose the system ingests three files; `MultiResourcePartitioner` creates contexts similar to:

| Step execution | `stepExecutionContext['fileName']` |
| --- | --- |
| `fileWorkerStep:partition0` | `file:/data/input/customers-01.csv` |
| `fileWorkerStep:partition1` | `file:/data/input/customers-02.csv` |
| `fileWorkerStep:partition2` | `file:/data/input/customers-03.csv` |

The paths in the table are illustrative. With `MultiResourcePartitioner`, the `fileName` value is the URL of the `Resource`; on Windows machines, the file URL follows the Windows drive format.

## 3. Complete Example: Ingesting Multiple CSVs into a Database

### 3.1. Data and Prerequisites

Each `customers-XX.csv` file has the structure:

```csv
id,fullName
1001,Nguyen Van A
1002,Tran Thi B
```

Target table for illustration:

```sql
CREATE TABLE customer_import (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);
```

Place files that are **completely written** into an input directory. Configure the pattern (OS-dependent):

```yaml
batch:
  input:
    pattern: "file:/data/input/customers-*.csv"
```

The example assumes the Spring Boot application already configures a `DataSource`, `JobRepository`, and `PlatformTransactionManager` along with the Spring Batch metadata schema. Plain SQL `INSERT` is only appropriate when IDs across files do not collide and the table does not already contain those IDs. The operations section below explains how to add upsert/idempotency for production.

### 3.2. Java Configuration for Spring Batch 5.x

```java
import java.io.IOException;
import java.net.MalformedURLException;
import java.util.Arrays;
import java.util.Comparator;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.MultiResourcePartitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.UrlResource;
import org.springframework.core.io.support.ResourcePatternResolver;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class FilePartitionJobConfig {

    public static final class Customer {
        private final long id;
        private final String fullName;

        public Customer(long id, String fullName) {
            this.id = id;
            this.fullName = fullName;
        }

        public long getId() {
            return id;
        }

        public String getFullName() {
            return fullName;
        }
    }

    @Bean
    public MultiResourcePartitioner filePartitioner(
            ResourcePatternResolver resolver,
            @Value("${batch.input.pattern}") String inputPattern) throws IOException {

        Resource[] files = resolver.getResources(inputPattern);
        if (files.length == 0) {
            throw new IllegalStateException("No input files: " + inputPattern);
        }

        // Deterministic order if the file set does not change.
        Arrays.sort(files, Comparator.comparing(Resource::getDescription));

        MultiResourcePartitioner partitioner = new MultiResourcePartitioner();
        partitioner.setResources(files);
        partitioner.setKeyName("fileName");
        return partitioner;
    }

    @Bean
    @StepScope
    public FlatFileItemReader<Customer> customerFileReader(
            @Value("#{stepExecutionContext['fileName']}") String fileUrl)
            throws MalformedURLException {

        return new FlatFileItemReaderBuilder<Customer>()
                .name("customerFileReader")
                .resource(new UrlResource(fileUrl))
                .encoding("UTF-8")
                .linesToSkip(1)
                .strict(true)
                .saveState(true)
                .delimited()
                .names("id", "fullName")
                .fieldSetMapper(fs -> new Customer(
                        fs.readLong("id"),
                        fs.readString("fullName")))
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<Customer> customerWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Customer>()
                .dataSource(dataSource)
                .sql("INSERT INTO customer_import(customer_id, full_name) "
                        + "VALUES (:id, :fullName)")
                .beanMapped()
                .build();
    }

    @Bean
    public Step fileWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<Customer> customerFileReader,
            JdbcBatchItemWriter<Customer> customerWriter) {

        return new StepBuilder("fileWorkerStep", jobRepository)
                .<Customer, Customer>chunk(500, transactionManager)
                .reader(customerFileReader)
                .writer(customerWriter)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor filePartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("file-partition-");
        return executor;
    }

    @Bean
    public Step fileManagerStep(
            JobRepository jobRepository,
            MultiResourcePartitioner filePartitioner,
            @Qualifier("fileWorkerStep") Step fileWorkerStep,
            @Qualifier("filePartitionExecutor")
            ThreadPoolTaskExecutor filePartitionExecutor) {

        return new StepBuilder("fileManagerStep", jobRepository)
                .partitioner("fileWorkerStep", filePartitioner)
                .step(fileWorkerStep)
                .gridSize(4)
                .taskExecutor(filePartitionExecutor)
                .build();
    }

    @Bean
    public Job importCustomerFiles(
            JobRepository jobRepository,
            @Qualifier("fileManagerStep") Step fileManagerStep) {

        return new JobBuilder("importCustomerFiles", jobRepository)
                .start(fileManagerStep)
                .build();
    }
}
```

### 3.3. Explaining the Key Wiring

1. `filePartitioner` retrieves the file list from `ResourcePatternResolver`, sorts it for a deterministic order, and configures `MultiResourcePartitioner`. Each file becomes a partition with key `fileName`.
2. `fileManagerStep` specifies the delegate via `.partitioner("fileWorkerStep", ...)` and `.step(fileWorkerStep)`. The builder automatically creates a local handler using the chosen executor.
3. `customerFileReader` uses `@StepScope` and late binding: the expression `#{stepExecutionContext['fileName']}` returns the URL of the file belonging to the running partition. `UrlResource` opens that exact URL.
4. `fileWorkerStep` processes items in chunks of 500. Each chunk runs inside a transaction managed by `PlatformTransactionManager`; `JdbcBatchItemWriter` performs batch inserts into the database.
5. `filePartitionExecutor` caps concurrency at four workers. With 12 files, there are 12 `StepExecution` instances, and at most four workers execute simultaneously.

**Two numbers that are easily confused:** `gridSize(4)` does not split the file list into four parts when using `MultiResourcePartitioner`: that class **ignores `gridSize`** and creates one partition per resource. The thread pool configuration is what determines concurrency. If there are 500 very small files, creating 500 partitions can incur heavy metadata/initialization overhead; in that case, consider a custom `Partitioner` that bundles files into groups, with each partition using `MultiResourceItemReader` or a separate multi-file reading mechanism.

**Why not share a singleton reader?** `FlatFileItemReader` is a stateful reader (current file, items read count, restart position) and is not thread-safe. `@StepScope` creates a dedicated instance per worker, whereas `JdbcBatchItemWriter` is designed to be thread-safe after configuration and can be shared across concurrent transactions. Never place `@StepScope` directly on a `Step` bean.

### 3.4. When Explicit `TaskExecutorPartitionHandler` Configuration Is Needed

Using `.step(...).taskExecutor(...)` above works well when you only need local partitioning. When you need to instantiate the handler independently, replace the manager configuration with:

```java
@Bean
public TaskExecutorPartitionHandler filePartitionHandler(
        @Qualifier("fileWorkerStep") Step workerStep,
        @Qualifier("filePartitionExecutor") ThreadPoolTaskExecutor executor) {
    TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);
    handler.setTaskExecutor(executor);
    handler.setGridSize(4);
    return handler;
}

@Bean
public Step fileManagerStep(
        JobRepository jobRepository,
        MultiResourcePartitioner partitioner,
        TaskExecutorPartitionHandler handler) {
    return new StepBuilder("fileManagerStep", jobRepository)
            .partitioner("fileWorkerStep", partitioner)
            .partitionHandler(handler)
            .build();
}
```

The replacement snippet above requires importing `org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler` and must **only replace** the two corresponding beans in the main example—do not register two `fileManagerStep` beans simultaneously. Once an explicit handler is passed via `.partitionHandler(handler)`, the executor and delegate configuration must live on that handler itself.

## 4. Choosing a Partitioning Strategy by Workload Type

Not every file workload benefits from one file = one partition:

| Scenario | Recommended strategy | Notes |
| --- | --- | --- |
| 20–200 independent files of similar size | `MultiResourcePartitioner`, one file per worker execution | Easy to isolate state, retry, and monitor |
| Tens of thousands of very small files | Bundle multiple files into each partition, reading each group via `MultiResourceItemReader` | Reduces `StepExecution` count and metadata overhead |
| A single 100 GB CSV file | Pre-split into valid shard files, or build a record-boundary-aware partitioner | `MultiResourcePartitioner` does not split *one file* into multiple parts |
| A single `.gz` compressed file | Compress each shard independently, or decompress/split and process per shard | Cannot arbitrarily byte-seek inside standard gzip |
| Target output must be a single file | Each worker writes its own temp file, then merge once all workers finish | Never let multiple writers concurrently write to the same file |
| Data lives across nodes / exceeds one machine | Remote partitioning with distributed workers and shared storage | Requires operating a message broker, workers, storage, and idempotency |

`MultiResourceItemReader` **does not parallelize multiple files on its own**; it sequentially reads through a list of resources within a single step execution. When paired with a `Partitioner` that groups files, each worker can use its own `MultiResourceItemReader` for its assigned group. Conversely, a single `MultiResourceItemReader` in an ordinary step only reads files sequentially.

### One Large File: Why Is Byte-Range Splitting Harder Than File-Level Splitting?

To split a single file into `[startByte, endByte)` ranges, you must locate **true record boundaries**. In UTF-8 text, an arbitrary byte offset can land in the middle of a multi-byte character. In CSVs with quoted fields containing newlines, a newline character does not necessarily end a record. You also have to handle headers, BOMs, CRLF, malformed records, and checkpoint offsets.

Therefore, prefer **pre-splitting the file along valid record boundaries** into shards with checksums/manifests, then running one file = one partition. Only build a byte-range reader when you are certain the format supports random access and you have a record-boundary indexer. For JSON arrays or monolithic gzip files, use another streaming/sharding approach rather than mechanical byte slicing.

## 5. Thread Safety, I/O, and Performance Tuning

Partitioning scales well when files are independent, but throughput remains bounded by hardware and downstream resources:

- **Threads:** A four-thread pool allows at most four `StepExecution` instances to run concurrently; remaining partitions wait in the executor queue. That does not mean each worker gets a dedicated CPU core.
- **Readers:** Each worker gets its own file handle and state via `@StepScope`. Avoid sharing mutable parsers, `StringBuilder` instances, buffers, or counters across partitions without synchronization.
- **Writers and DB:** `JdbcBatchItemWriter` is safe to share after initialization, but concurrent SQL statements still contend for the connection pool, WAL, indexes, and locks. Do not raise the thread count far beyond what the connection pool can stably serve.
- **Disk / network:** Reading multiple files concurrently can help on high-bandwidth object storage, but can increase seeks or saturate IOPS on spinning disks or shared filesystems.
- **Skewed file sizes:** If 11 files are small and 1 file is huge, workers sit idle while the last large file finishes. Split the large file into shards or schedule large files first to reduce the tail latency.
- **Chunk size:** `chunk(500)` is a starting point for measurement. Larger chunks reduce transaction/round-trip overhead but increase memory usage and the amount of work replayed when a transaction fails.

An intuitive formula for completion time is:

```text
Total duration ≈ initialization/coordination time
               + duration of the slowest worker on the schedule
               + DB, disk, or network contention time
```

Never assume four workers are always four times faster than one worker. Measure throughput (records/s, MB/s), per-partition duration, connection wait time, CPU, IO wait, read latency, write latency, and transaction rollbacks on the same dataset.

A practical benchmarking workflow: run with `corePoolSize` set to 1, 2, 4, then 8 while holding the input snapshot, schema/indexes, and chunk size constant. After each run, compare **total job wall-clock time** and p95 partition duration, and check for saturation in the DB and filesystem. Stop adding threads when aggregate throughput stops improving or contention errors increase.

## 6. Restart, Retry, and File Consistency

### 6.1. The File List Must Remain Stable Within a `JobInstance`

Spring Batch stores metadata for each worker `StepExecution` in `JobRepository`. When restarting **the same `JobInstance`**, completed partitions can be skipped while incomplete partitions are re-run from their saved state. However, this is reliable only when **partition names and the files mapped to those names do not change**.

Example initial list:

```text
partition0 -> customers-01.csv   COMPLETED
partition1 -> customers-02.csv   FAILED
partition2 -> customers-03.csv   COMPLETED
```

If someone adds `customers-00.csv` to the directory before a restart and the app rescans, index-based naming shifts the entire mapping. `partition0` would now point to the new file while old metadata already marks it `COMPLETED`. That is a dangerous design bug: new data can be silently skipped or old data processed twice.

**Operational rules:**

1. Accept only finalized files and lock the input set via a fixed **manifest/snapshot**, such as one tied to `batchId`/`JobParameters`; store the list of paths, sizes, and checksums or versions/ETags where applicable.
2. Keep file contents, locations, and file-to-partition assignments unchanged across all restarts of the same `JobInstance`. If the list changes, start a new job instance after clearly scoping what data still needs processing.
3. Never automatically delete or move source files as soon as one worker succeeds if other workers might still need a restart. Archive or clean up only in a post-processing step or separate workflow after the entire job succeeds.
4. Ensure input files are not still being appended to while workers read them; download to a staging file, verify the checksum, and atomically rename into the ready directory.

The Java example in section 3 sorts the scanned list, but **sorting alone does not protect restarts** if the underlying file set changes. In production, pass a fixed file list from a manifest instead of re-globbing on every run.

### 6.2. Checkpoints and Written Data

`FlatFileItemReader` is configured with `saveState(true)`, so each worker persists its read progress into the step's `ExecutionContext`. In a chunk-oriented step, reader state and transactions are checkpointed at commit boundaries. On restart, a worker can resume from the last committed position (provided the file is unchanged and metadata is consistent).

Worker A's transaction does not span worker B. If A commits and B fails, there is no automatic global rollback of A's transactions. Your database writer must handle job re-runs, duplicate rows across files, or cases where a transaction committed but the final status was not recorded as expected.

The `PRIMARY KEY` `INSERT` example intentionally exposes duplicates. In a real system, choose one clear policy: upsert by business key, write to staging keyed by `(batchId, fileId, rowId)` and merge, or reject duplicates with a reconciliation report. Upsert syntax depends on the database engine, so do not assume one SQL dialect fits all databases.

### 6.3. Retry and Selective Error Skipping

- Transient network/DB errors such as timeouts can be configured with `faultTolerant().retry(...)` using an appropriate retry limit and backoff; clearly distinguish recoverable errors from data errors.
- Malformed CSV rows, missing columns, bad encoding, or duplicate IDs are business/data errors; use `skip(...)` only when you have an error-logging policy, a skip limit, and a remediation plan.
- For actions outside the DB transaction (file uploads, notifications, API calls), the framework does not guarantee end-to-end exactly-once semantics. Use idempotency keys, the outbox pattern, or reconciliation.
- Never share a single output file across unisolated `FlatFileItemWriter` instances. If file output is required, write per-partition temporary files and merge them after all workers finish.

## 7. Job Verification and Troubleshooting

### 7.1. Functional Verification

Prepare three fixed input files (each with a header and unique IDs), run the job, and verify:

1. Metadata records `fileManagerStep` and workers `fileWorkerStep:partition0`, `fileWorkerStep:partition1`, and `fileWorkerStep:partition2`.
2. Each worker opens exactly one file; total `READ_COUNT` equals the number of data rows across all three files excluding the three header rows; `WRITE_COUNT` equals the number of successfully written records.
3. The row count in `customer_import` matches the total number of unique valid IDs, with no missing or duplicated rows.
4. Run with 1 and 4 threads; the output data must be identical. Expect reduced runtime only when target resources permit.
5. Simulate a transient DB failure in a **test environment** while one partition is writing, observe the failed job, restore the DB service, and restart the same `JobInstance` with unchanged inputs. Verify `COMPLETED` partitions are preserved and the failed partition recovers according to the restart policy.

Reference metadata query (standard Spring Batch 5.x schema):

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

To identify **which file belongs to which partition**, inspect the corresponding `StepExecutionContext` or emit logs tagged with step name, filename, and `jobExecutionId`; avoid logging full PII from CSV rows.

### 7.2. Common Errors

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| No partitions created | Glob pattern matches no files, wrong path or read permissions | Fail fast when files are missing; verify path, URI, permissions, and runtime environment |
| Every worker reads the same file | Singleton reader or resource bound globally | Use `@StepScope` and `#{stepExecutionContext['fileName']}` |
| 20 files exist but only four workers run at once | Thread pool is capped at four threads | Expected behavior, not a `gridSize` bug |
| `gridSize(4)` set but 20 partitions created | `MultiResourcePartitioner` ignores `gridSize` | Use a custom partitioner to group files if partition count is too high |
| Restart reads the wrong file or misses files | Input list or ordering changed | Freeze a manifest and bind partitions stably to files |
| Duplicate reads or duplicate key errors | Overlapping data across files, re-runs, or non-idempotent writes | Apply unique keys/upsert/staging and reconciliation |
| Parallel run is actually slower | DB connection pool, indexes, locks, or disk saturated | Measure bottlenecks, lower threads, or tune chunk/pool size |
| One large file keeps running after other workers finish | Skewed file sizes | Split into valid shards, balance sizes, schedule large files first |
| CSV with embedded newlines parses incorrectly | Tokenizer/record separator does not support input structure | Use a parser supporting multiline/quoted CSV and test real formats |

## 8. Choosing an Architecture by Scale Level

For workloads with many independent files and moderate volume, local partitioning is the simplest choice: one JVM, one `JobRepository`, one thread pool, and a filesystem accessible to workers. As file count grows, measure I/O and DB first, bundle small files, cleanly shard large files, and manage a manifest. Move to **remote partitioning** only when a single machine lacks CPU, memory, or I/O capacity, or when load isolation is required; in that case, ensure all workers see the exact same input version and perform idempotent writes.

A reliable file-scaling design must answer four questions simultaneously: **which file does each worker read, is that file immutable during execution and restart, can writes be safely repeated, and where is the actual bottleneck?** Answering these four questions clearly lets you use partitioning to increase throughput while keeping data and job history consistent.

### References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 API — MultiResourcePartitioner](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html).
- [Spring Batch 5.2 Reference — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Batch 5.2 Reference — FlatFileItemReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-reader.html).
- [Spring Batch 5.2 API — JdbcBatchItemWriter](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/item/database/JdbcBatchItemWriter.html).
