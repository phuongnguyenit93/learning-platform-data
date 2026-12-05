# Partition Handler for Large File Operations in Spring Batch

> **Chapter:** TaskExecutorPartitionHandler  
> **Goal:** Split large-file workloads into independent partitions, use `TaskExecutorPartitionHandler` to run worker steps in the same JVM, control readers/writers, I/O, transactions, retry/restart behavior, and choose scaling strategies based on actual resources. Examples use **Java 17 and Spring Batch 5.2.x**.

## 1. The Problem: Multiple Large Files Need Ingestion in One Batch Job

A system receives hundreds of CSV files daily, each containing hundreds of thousands to millions of transaction records. The job must read the files, validate formatting, normalize data, and write into a database.

A sequential implementation creates a single step that reads file A completely, then file B, then file C. When files are independent and the target database has spare write capacity, sequential execution can make the total job duration far too long.

**Partitioning** lets the manager create multiple independent work units. Each partition has a `StepExecution` and an `ExecutionContext` containing instructions on what data to read. `TaskExecutorPartitionHandler` dispatches partitions to a **local** thread pool; each worker step opens its own reader, processes chunks, and writes results.

Example input set:

| Input File | Hypothetical Size | Partition | Output |
| --- | ---: | --- | --- |
| `invoice-2026-11-01.csv` | 750 MB | `file00000` | Valid rows written to DB |
| `invoice-2026-11-02.csv` | 620 MB | `file00001` | Valid rows written to DB |
| `invoice-2026-11-03.csv` | 980 MB | `file00002` | Valid rows written to DB |
| `invoice-2026-11-04.csv` | 400 MB | `file00003` | Valid rows written to DB |

These sizes are illustrative. Completion time is not strictly proportional to byte count: a file with many short lines, heavy per-row logic, or key collisions can consume far more resources.

**First design decision:** If files are independent and records do not need global ordering across files, **one file per partition** is the easiest starting point to reason about thread safety and restarts.

## 2. What Does TaskExecutorPartitionHandler Do and Not Do?

`TaskExecutorPartitionHandler` is a `PartitionHandler` for **local partitioning**. It takes a worker `Step` and a `TaskExecutor` to run multiple `StepExecution` instances on local threads, then waits and gathers the outcomes.

```mermaid
flowchart TD
    J["Job"] --> M["fileManagerStep: PartitionStep"]
    M --> P["FilePartitioner: create ExecutionContext per file"]
    P --> H["TaskExecutorPartitionHandler"]
    H --> T1["worker thread 1"]
    H --> T2["worker thread 2"]
    H --> T3["worker thread 3"]
    T1 --> S1["fileWorkerStep: file A<br/>dedicated StepExecution"]
    T2 --> S2["fileWorkerStep: file B<br/>dedicated StepExecution"]
    T3 --> S3["fileWorkerStep: file C<br/>dedicated StepExecution"]
    S1 --> D[("Target Database")]
    S2 --> D
    S3 --> D
    S1 --> R["Manager waits and aggregates statuses"]
    S2 --> R
    S3 --> R
    R --> V["Validation/publish step<br/>if manager succeeds"]
```

| Component | Responsibility | File-Processing Consideration |
| --- | --- | --- |
| `Partitioner` | Creates the partition list and `ExecutionContext` | Must split non-overlapping files/data slices with stable identifiers |
| `PartitionStep` | Manages splitter, partition executions, and overall outcome | Acts as the manager step in the job |
| `TaskExecutorPartitionHandler` | Dispatches the worker step via `TaskExecutor` | Does not discover files, split lines, or dispatch to other JVMs |
| Worker `Step` | Reads, processes, and writes data for **one partition** | Owns its own transactions, reader/writer, and checkpoints |
| `JobRepository` | Persists metadata, counters, and execution statuses | Must be durable for post-crash restarts |
| `TaskExecutor` | Caps concurrently executing threads | Must stay within CPU, disk, DB, and connection pool limits |

Within a single partition, the worker step processes **chunks** normally; across partitions, workers **can run concurrently**. These are two distinct organizational layers:

- **Partition** determines who owns which dataset slice.
- **Chunk** determines which batch of items shares one transaction inside a step.

Do not confuse `TaskExecutorPartitionHandler` with `FlowBuilder.split(executor)` (multiple business flows) or `StepBuilder.taskExecutor(executor)` (multi-threaded chunks within the **same** `StepExecution`).

## 3. One File per Partition: Why Is It Safer Than Sharing a Reader?

In a standard multi-threaded step, multiple chunks/threads share a cursor-based reader. That puts heavy demands on thread safety and checkpointing, especially when chunks commit out of read order.

When splitting by file:

- Partition A reads only file A; partition B reads only file B.
- Each partition gets its own **`StepExecution`** and `ExecutionContext`.
- The `@StepScope` reader bean is instantiated per `StepExecution`, so file state and cursors are never shared across partitions.
- Each worker runs its own chunks (unless the worker step also enables multi-threaded chunking), keeping chunk/checkpoint order **inside each partition** simple.
- When file C fails, already-`COMPLETED` partitions A and B can be skipped under default restart mechanics; reprocessing focuses only on unfinished slices.

```text
Manager: fileManagerStep
  fileWorkerStep:file00000 --> file A --> StepExecution #501
  fileWorkerStep:file00001 --> file B --> StepExecution #502
  fileWorkerStep:file00002 --> file C --> StepExecution #503
  fileWorkerStep:file00003 --> file D --> StepExecution #504
```

These IDs are illustrative. **`@StepScope` creates beans per `StepExecution`, not per thread**. In this design, each partition has its own `StepExecution`, achieving the desired reader isolation. If you also enable multi-threaded chunking **inside the worker step**, a step-scoped reader can still be accessed by multiple threads of **the same partition**.

## 4. Designing a Partitioner for a File List

A `Partitioner` returns `Map<String, ExecutionContext>`. Each entry holds a partition name and the metadata required for the worker to open the right resource. For large files, put only **paths, keys, checksums, or small offsets** in `ExecutionContext`; never load entire files into the manager's memory.

The Java example below scans a directory of CSV files. It suits bounded input sets. For restart-safe production runs, replace dynamic directory scanning with an **immutable input manifest** (explained in Section 8).

```java
package com.example.batch.files;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class CsvFilePartitioner implements Partitioner {

    // Explicit cap for the example to avoid enqueuing too many tasks.
    public static final int MAX_FILES = 128;

    private final Path directory;

    public CsvFilePartitioner(Path directory) {
        this.directory = directory.toAbsolutePath().normalize();
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        List<Path> files;
        try (Stream<Path> entries = Files.list(directory)) {
            files = entries
                    .filter(Files::isRegularFile)
                    .filter(path -> path.getFileName().toString()
                            .endsWith(".csv"))
                    .sorted(Comparator.comparing(
                            path -> path.getFileName().toString()))
                    .toList();
        } catch (IOException error) {
            throw new IllegalStateException(
                    "Cannot list CSV input files: " + directory, error);
        }

        if (files.isEmpty()) {
            throw new IllegalStateException("No CSV files in " + directory);
        }
        if (files.size() > MAX_FILES) {
            throw new IllegalStateException(
                    "Too many partitions for this bounded example: "
                            + files.size());
        }

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < files.size(); i++) {
            ExecutionContext context = new ExecutionContext();
            context.putString(
                    "filePath",
                    files.get(i).toAbsolutePath().normalize().toString());

            String partitionName = "file%05d".formatted(i);
            result.put(partitionName, context);
        }
        return result;
    }
}
```

**Meaning behind these design choices:**

1. `Files.list(...)` lists direct entries in the directory without reading file contents into RAM.
2. `sorted(...)` produces a deterministic order **as long as the file set does not change**. If a new file arrives between runs or restarts, index `file00003` could shift to a different file. Production systems must freeze the input list with a manifest.
3. `gridSize` is the count **suggested** by the manager to the partitioner. Here, the partitioner intentionally creates **one partition per file**, so the returned entry count can differ from `gridSize`. `gridSize=4` does not magically turn a 40-file directory into four partitions.
4. `MAX_FILES` is an illustrative safeguard matching the underlying queue/pool. If you must ingest tens of thousands of tiny files, group files into partition batches or use a different dispatch strategy instead of spawning huge numbers of tasks at once.
5. File paths are just worker input data; real systems must verify permissions, path validity, symlinks, formatting, and source immutability.

With a real manifest, you can store a JSON/CSV file listing paths (or object storage URIs), sizes, checksums, and snapshot versions, then pass an **immutable manifest ID** in `JobParameters`. On restart, reuse the same manifest and `partitionName → file` mapping.

## 5. Configuring the Worker Step: File Reader and JDBC Writer

The worker is invoked with its partition's `ExecutionContext['filePath']`. `FlatFileItemReader` needs a separate instance per `StepExecution`; `@StepScope` binds the resource once the worker's context is active.

The example uses CSV files with header `invoiceId,amount`. PostgreSQL has the table:

```sql
CREATE TABLE invoice_import (
    invoice_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);
```

Reader, writer, and worker step beans:

```java
package com.example.batch.files;

import java.math.BigDecimal;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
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
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class InvoiceFileWorkerConfig {

    public record Invoice(long invoiceId, BigDecimal amount) {}

    @Bean
    @StepScope
    public FlatFileItemReader<Invoice> invoiceFileReader(
            @Value("#{stepExecutionContext['filePath']}") String filePath) {
        return new FlatFileItemReaderBuilder<Invoice>()
                .name("invoiceFileReader")
                .resource(new FileSystemResource(filePath))
                .linesToSkip(1)
                .delimited()
                .names("invoiceId", "amount")
                .fieldSetMapper(fs -> new Invoice(
                        fs.readLong("invoiceId"),
                        fs.readBigDecimal("amount")))
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<Invoice> invoiceJdbcWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Invoice>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO invoice_import (invoice_id, amount)
                    VALUES (:invoiceId, :amount)
                    ON CONFLICT (invoice_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("invoiceId", item.invoiceId())
                                .addValue("amount", item.amount()))
                .build();
    }

    @Bean
    public Step fileWorkerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceFileReader") FlatFileItemReader<Invoice> reader,
            @Qualifier("invoiceJdbcWriter") JdbcBatchItemWriter<Invoice> writer) {
        return new StepBuilder("fileWorkerStep", repository)
                .<Invoice, Invoice>chunk(500, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }
}
```

**Conditions for this example to work properly:**

- The application must configure `JobRepository`, `PlatformTransactionManager`, `DataSource`, CSV files, and a job invoking the manager step. This snippet provides the **worker** configuration, not a complete standalone application.
- `reader` is **step-scoped**. Each partition gets a reader instance with its own resource and checkpoint; never share a singleton `FlatFileItemReader` across all files.
- The worker step here does **not** declare `taskExecutor(...)`: each partition processes chunks sequentially while partitions run in parallel via the manager's handler.
- `JdbcBatchItemWriter` uses fixed SQL configuration and keeps no per-invocation shared mutable buffer. Concurrent inserts across workers can still contend on keys, indexes, and connections.
- `ON CONFLICT DO NOTHING` is only an appropriate deduplication strategy when `invoice_id` and its payload are **immutable**. If the same ID appears with a different amount, this example retains the first row, potentially masking data errors. Production systems need key-collision checks, versioning, and deliberate upsert policies.
- The transaction manager must manage the writer's connection so chunk rollbacks work as expected. This code does not make external side effects atomic.
- `FlatFileItemReader` stores state under the reader name in `ExecutionContext`; stable reader names and consistent reader counts ensure per-partition checkpoint/restart works cleanly. Input files must remain intact across restarts.

Placing input validation in a processor (if present) or a pre-check step makes distinguishing bad data from DB write failures much easier. Never configure skip-all exceptions merely to force a job to finish.

## 6. Configuring the Manager with TaskExecutorPartitionHandler

Once `Partitioner` and worker `Step` exist, the manager uses the handler to execute partitions on a thread pool.

```java
package com.example.batch.files;

import java.nio.file.Path;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class InvoiceFileManagerConfig {

    @Bean
    public Partitioner invoiceFilePartitioner(Environment environment) {
        String directory = environment.getRequiredProperty(
                "batch.input-directory");
        return new CsvFilePartitioner(Path.of(directory));
    }

    @Bean
    public ThreadPoolTaskExecutor filePartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        // Sample enforces a maximum of 128 partitions.
        executor.setQueueCapacity(128);
        executor.setThreadNamePrefix("file-partition-");
        return executor;
    }

    @Bean
    public TaskExecutorPartitionHandler filePartitionHandler(
            @Qualifier("fileWorkerStep") Step workerStep,
            @Qualifier("filePartitionExecutor") ThreadPoolTaskExecutor executor) {
        TaskExecutorPartitionHandler handler =
                new TaskExecutorPartitionHandler();
        handler.setStep(workerStep);
        handler.setTaskExecutor(executor);
        handler.setGridSize(4);
        return handler;
    }

    @Bean
    public Step fileManagerStep(
            JobRepository repository,
            @Qualifier("invoiceFilePartitioner") Partitioner partitioner,
            @Qualifier("filePartitionHandler")
                    TaskExecutorPartitionHandler handler) {
        return new StepBuilder("fileManagerStep", repository)
                .partitioner("fileWorkerStep", partitioner)
                .partitionHandler(handler)
                .build();
    }
}
```

Input property configuration (example):

```yaml
batch:
  input-directory: "/data/import/invoices"
```

You need a job that starts `fileManagerStep`, such as the following snippet inside a `Job` bean (with `repository` and `fileManagerStep` injected):

```java
return new JobBuilder("invoiceFileImportJob", repository)
        .start(fileManagerStep)
        .build();
```

**Execution sequence:** `PartitionStep` asks the splitter to create `StepExecution` instances from the partitioner's map; the handler submits them to the executor; the worker step processes each file; the handler waits for results and the manager aggregates the final status. By default, if a critical partition fails, the manager step/job is not considered successfully completed.

### Is Grid Size the Thread Count or File Count?

No. These are three separate quantities:

| Parameter | What It Controls | In This Example |
| --- | --- | --- |
| `gridSize` | Size hint passed to `Partitioner.partition(int)` | 4, though the partitioner returns one entry per file |
| Actual partitions | Number of `ExecutionContext` entries created | Equals file count, capped at 128 |
| Executor pool | Number of worker step invocations that can run concurrently | Up to 4 local threads |

Setting `gridSize=16` does not split a 20 GB file into 16 slices automatically. Nor does it raise concurrency to 16 if the pool only has four workers.

The queue in `ThreadPoolTaskExecutor` holds tasks **not yet running**. An undersized queue can throw `TaskRejectedException` when the manager submits many partitions at once; an oversized queue adds overhead and can mask sustained overload. Partition count, pool/queue sizing, and dispatch strategy must be designed together.

## 7. What If There Is Only One Massive File?

A single 200 GB file will not become multiple partitions just by using `TaskExecutorPartitionHandler`. You must **explicitly design how to split** the work.

### Approach 1: Pre-Split into Multiple Independent Files

This is usually the easiest approach to implement reliably:

1. Snapshot the source file by version/checksum.
2. Split the file into shards with stable names, ensuring each shard contains complete CSV records.
3. Generate a manifest listing `shardPath`, size, checksum, and order (if required by business rules).
4. Use **one shard per partition** with the same reader configuration shown above.
5. Publish results only after all partitions and final validation succeed.

If CSV fields contain **newlines inside double quotes**, you cannot split naively on newline characters. Use a record-boundary-aware CSV parser. Standard gzip files also do not allow arbitrary-offset seeking during decompression; pre-split/decompress first or use a splittable format supported by your infrastructure.

### Approach 2: Byte/Record Ranges (Only When the Format Allows)

For simple line-oriented formats without multi-line records, you can build partitions using `startByte/endByte`:

```text
File:  [0........................................................end]
P0:    [0..................b1)
P1:                       [b1..................b2)
P2:                                           [b2.................end)
```

When reading, you must:

- Find **complete record boundaries** around offsets so lines are never cut mid-record.
- Never split a multi-byte UTF-8 character, BOM, or escape sequence.
- Explicitly define which partition owns records sitting on boundaries to avoid duplicates or drops.
- Use a reader that genuinely supports byte/record seeking—**do not** assume `FlatFileItemReader` automatically seeks to `startByte`.
- Persist offsets, version/checksum, and checkpoints so restarts resume the right partition.

**Warning about the "skip N lines" approach:** If every partition opens the file from byte 0 and skips `N` lines, total discarded reads can grow dramatically. That pattern can run slower than sequential reading despite multiple threads, aside from CSV quoting and newline edge cases.

### Approach 3: Split by Business Key in an Indexed Store

If data already resides in an indexed database or object store, a `Partitioner` splitting by ID range, hash, or date can outperform file splitting. Workers then use `JdbcPagingItemReader` or an appropriate partition-aware reader. Choose the split strategy based on **data addressability**, not file size alone.

## 8. Restart: Freeze Inputs and Partition Names

Spring Batch stores metadata per `JobInstance`, `JobExecution`, and individual `StepExecution`. When restarting the same `JobInstance`, already-`COMPLETED` partitions are normally skipped by default while incomplete ones resume from saved status/checkpoints.

For files, the easiest way to introduce bugs is **changing the `partitionName → filePath` mapping between runs**.

Initial example:

```text
file00000 -> a.csv
file00001 -> c.csv
file00002 -> d.csv
```

If `b.csv` arrives before a restart and the partitioner re-lists and re-sorts:

```text
file00000 -> a.csv
file00001 -> b.csv   // previously c.csv
file00002 -> c.csv   // previously d.csv
file00003 -> d.csv
```

A previously `COMPLETED` partition named `file00001` **does not mean** `b.csv` was processed. Therefore, **merely sorting a directory listing is not enough**.

**Production designs should:**

1. Build an **immutable** input manifest before starting the job, listing files/shards, version, and checksums.
2. Pass the manifest ID as an identifying parameter of the `JobInstance`.
3. On restart, load that exact manifest and **preserve partition names and mappings**.
4. Ensure source files are not modified, overwritten, or deleted until restarts finish; consider object storage versioning.
5. Verify checksums/sizes before resuming; if source inputs changed, fail explicitly rather than continuing with stale checkpoints.
6. Make outputs idempotent and reconcile committed rows.
7. Test restarts while workers are mid-flight, after several chunks commit, and after abrupt process kills.

Never set `saveState(false)` on a reader as a "fix" for checkpoint errors unless you have explicitly verified that restarting from scratch **and** reprocessing duplicate records is safe.

### How Does One Partition Failure Affect the Whole Job?

Suppose four partitions run concurrently:

- A committed everything and is `COMPLETED`.
- B failed due to a malformed CSV line at row 10,000.
- C is running and may have committed several chunks.
- D finishes after B reports its failure.

Transactions committed by A and D **do not automatically roll back** because B failed. The manager awaits/evaluates all partition results and marks the job failed according to state transition rules. On restart, workers do not blindly re-ingest completed files. Skip/retry policies inside workers must be deliberate, never blindly swallowing unlimited source errors.

## 9. Thread Safety, Transactions, and File I/O

### Why Is Partitioning Safer Than a Single Shared Reader?

In this example, each worker step opens its own `@StepScope` reader, eliminating read-cursor contention. Still, shared resources remain:

| Shared Resource | Risk | Mitigation |
| --- | --- | --- |
| Same input directory | Files still being uploaded or partially written | Use staging + atomic rename or publish manifest after uploads finish |
| Same disk/NFS/object storage | I/O bandwidth saturation, throttling | Bound worker count; place files near workers or cache appropriately |
| Shared JDBC writer config | DB locks, unique key conflicts | Unique keys, short transactions, key separation, and duplicate policies |
| Reader/processor with singleton mutable fields | Races, cursor/state cross-contamination | `@StepScope`, immutable config, eliminate shared mutable state |
| Transaction/connection pool | Connection exhaustion with many concurrent partitions | Size pool properly and reserve capacity for metadata and other jobs |
| `ExecutionContext` | Corrupted restart state if sharing keys | Persist checkpoints strictly inside each `StepExecution`; no static maps |
| Log context/MDC | Worker logs tagged with another partition's ID | Set/clear MDC per worker thread using its actual `stepExecutionId` |
| Shared target file | Interleaved writes, corrupted output | Write dedicated per-partition output files and merge afterward |

**Thread-bound transactions:** Each worker step uses the transaction manager on **the chunk-executing thread**. Once a chunk commits, a failure in another chunk does not roll it back. JDBC transactions do not wrap file writes outside the database or HTTP/API calls.

## 10. When the Output Is Also Large Files: One Output File per Partition

A safe pattern looks like:

```mermaid
flowchart LR
    P1["Partition A"] --> O1["part-000.csv.tmp"]
    P2["Partition B"] --> O2["part-001.csv.tmp"]
    P3["Partition C"] --> O3["part-002.csv.tmp"]
    O1 --> V["Validation: count/checksum"]
    O2 --> V
    O3 --> V
    V -->|"All COMPLETED"| M["Stream merge / publish manifest"]
    M --> F["final.csv or published shard set"]
```

**Avoid** having multiple `FlatFileItemWriter` instances open and append to **the same output file**. Threads can interleave bytes, overwrite offsets, and corrupt data; wrapping every write in a global lock turns writing into a bottleneck.

With `@StepScope`, you can bind each output path from the partition context:

```java
@Bean
@StepScope
FlatFileItemWriter<Invoice> partitionWriter(
        @Value("#{stepExecutionContext['outputPath']}") String outputPath) {
    return new FlatFileItemWriterBuilder<Invoice>()
            .name("partitionInvoiceWriter")
            .resource(new FileSystemResource(outputPath))
            .lineAggregator(invoice ->
                    invoice.invoiceId() + "," + invoice.amount())
            .build();
}
```

The `Partitioner` **must** generate a unique, immutable `outputPath` per partition. In the main configuration example, workers write via JDBC; the file writer snippet above is an **alternative**, not meant to run simultaneously with the JDBC writer without explicit design.

Notes:

- File writers maintain state/checkpoints; do not delete or overwrite temporary files needed for restart carelessly.
- Spring Batch manages transactions/chunks for item stream writers, yet filesystems do not provide JDBC-like atomicity. Crashes or external operations can still leave partial temp files behind.
- Add a **validation** step after all partitions succeed: total record count, checksums, source version, and skip thresholds.
- Merge large files via streaming; never call `Files.readAllBytes(...)` and assemble in RAM.
- Publish via rename or manifest according to filesystem/object-store capabilities; **atomic rename** guarantees vary across filesystems and storage backends—understand the exact semantics.
- If final output order matters, merge **by manifest and business key**, never by partition completion order.

With object storage, keeping outputs as a **shard set with a manifest** is often far more efficient than materializing one giant merged file.

## 11. Retry, Skip, and Handling File Errors

Do not lump every exception into skippable errors. Many file I/O errors indicate a **corrupted or unreadable resource**, very different from a single malformed row.

| Error | Recommended Handling | Reason |
| --- | --- | --- |
| Single unparseable CSV line where reader can advance | Bounded skip + quarantine | Acceptable to isolate one bad row if business rules allow |
| Invalid business data | Quota-bounded process skip or fail | Preserves data quality |
| File missing or permission denied | Fail partition | No safe way to proceed |
| File checksum changed mid-job or on restart | Fail; require stable snapshot | Checkpoints are no longer trustworthy |
| Transient network storage error | Bounded retry if reader/writer supports recovery | Prevents infinite retries and log storms |
| Database deadlock during write | Finite retry with backoff and idempotency | Transient transactional conflict |
| Disk full on output filesystem | Fail and alert infrastructure | Skipping items cannot free disk space |
| Whole-file schema/encoding error | Fail/quarantine entire file | Not a single isolated record issue |

Chunk fault-tolerance configuration (abbreviated Java example) applies only when exceptions can be recovered safely:

```java
.faultTolerant()
.skip(FlatFileParseException.class)
.skipLimit(20)
.retry(TransientDataAccessException.class)
.retryLimit(3)
```

`skipLimit(20)` caps total read/process/write skips **per `StepExecution`**, meaning **per partition** in this model. If business rules enforce a **job-wide quota of 20 bad records**, add a **post-manager aggregation check step**, because 10 partitions with a 20-skip limit each could drop up to 200 items.

Never hide file errors by catching `Exception` inside a reader and returning `null`: `null` signals **end of input**, silently truncating the rest of the file while the job reports `COMPLETED`.

## 12. Tuning Grid Size and I/O for Large Files

Job duration can be viewed through three cost components:

```text
T_job ≈ T_partitioning + T_wait_for_slowest_partition
                       + T_validation/publish
                       + T_coordination/overhead

Throughput = successfully written records / elapsed wall time
Speedup    = sequential duration / partitioned duration
```

This is a qualitative relationship; when files are uneven, idle workers still wait on one massive partition. If the DB is already saturated, adding threads can reduce throughput.

**Hypothetical** dataset results on the same input:

| Worker Threads | Partitions | Duration | Records/s | Observation |
| ---: | ---: | ---: | ---: | --- |
| 1 | 16 | 120 min | 10,000 | Sequential baseline |
| 2 | 16 | 67 min | 17,910 | Speedup while I/O has headroom |
| 4 | 16 | 39 min | 30,769 | Clear improvement |
| 8 | 16 | 43 min | 27,907 | Storage or DB contention |

These numbers are not benchmarks. Measure:

1. **Partition skew:** byte size, record count, slowest partition duration, and total worker idle time.
2. **Read/write throughput:** disk IOPS, network filesystem bandwidth, object-store latency, SQL latency.
3. **Pools:** active workers, queue depth, pending JDBC connections, DB locks/deadlocks.
4. **Transactions:** chunk duration, commit/rollback/skip counts, retry time.
5. **Memory:** `chunkSize × workerCount × itemSize` (approximate, excluding buffers and metadata).
6. **Recovery:** restart duration, replayed items, post-failure accuracy.

**Tune one parameter at a time:** scale workers 1 → 2 → 4 first while holding input and chunk size constant; then test chunk sizes. For huge numbers of tiny files, per-partition overhead dominates: group multiple files into each partition with a multi-resource reader. For one giant file, shard/range along valid record boundaries instead of merely raising `gridSize`.

## 13. Observability, Logging, and Result Verification

Each partition has an independent `StepExecution`. Logs should include `jobExecutionId`, `stepExecutionId`, `stepName`, partition name, file ID, and worker thread.

Example:

```text
INFO  [file-partition-1] stepExecutionId=501 partition=file00000 file=invoice-a.csv - started
INFO  [file-partition-2] stepExecutionId=502 partition=file00001 file=invoice-b.csv - started
WARN  [file-partition-2] stepExecutionId=502 readSkipCount=1 - malformed record
INFO  [file-partition-1] stepExecutionId=501 read=800000 write=800000 status=COMPLETED
INFO  [file-partition-2] stepExecutionId=502 read=600000 write=599999 status=COMPLETED
```

Log lines and counts are illustrative. Never log every row of multi-million-line files or write sensitive customer PII into logs.

| Observable Signal | Purpose |
| --- | --- |
| `StepExecution.readCount/writeCount` | Items successfully read/written per partition per Batch semantics |
| `readSkipCount/processSkipCount/writeSkipCount` | Track categories of skipped data |
| `commitCount/rollbackCount` | Spot write failures, expensive retries, or oversized transactions |
| `startTime/endTime/exitStatus` | Identify slow or failed partitions |
| File size/checksum/record count in manifest | Detect mutated sources or missing inputs |
| Connection pool, disk/network throughput | Separate I/O bottlenecks from CPU limits |
| Output count/unique key reconciliation | Verify end-to-end correctness, especially after restarts |

**Do not put `stepExecutionId` or individual file paths into Prometheus metric labels**, because cardinality grows with every job and file. Keep sanitized IDs and paths in structured logs/traces; use low-cardinality metric tags like job, step, status, and error category.

### Identifying Bottlenecks from Measurements

- One partition takes 80% of total runtime while other workers sit idle: **data skew**—split that file further.
- Every worker blocks reading NFS: storage I/O is the bottleneck.
- High `DB pool pending`, rising lock waits, underutilized CPU: database/write contention.
- Too many tiny partitions, dense start/end logs, and constant queueing: scheduling/metadata overhead exceeds useful processing.
- High `rollbackCount`: inspect early validation, transaction sizes, timeouts, and retry limits.

## 14. Common Errors and How to Resolve Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Set `gridSize=8` yet only 1 partition runs | Partitioner returned one entry for one file | Split file into shards; build range or input-group partitioner |
| Raising pool size does not speed up job | Disk/NFS/DB saturated or data skew | Measure I/O, connection pool, and file-size skew |
| Two partitions accidentally read the same file | Wrong `ExecutionContext` mapping, hardcoded reader path | Use `@StepScope` and bind `filePath` per partition |
| Missing/duplicate data after restart | Files changed, partition mapping shifted, invalid checkpoints | Immutable manifest, versioning/checksums, idempotent business keys |
| Corrupted output file | Multiple writers appending to one path | One output file per partition; merge/publish after success |
| One malformed file fails the entire job | Reader cannot skip error or skip limit too low | Separate record errors from file errors; define quotas and quarantine |
| Many files trigger executor task rejections | Queue too small for submitted partitions | Cap partition count, batch files, align dispatch/pool sizing |
| Job `COMPLETED` yet missing source files | Partitioner scanned directory dynamically at runtime | Freeze a manifest and validate input file/record totals |
| Duplicate DB writes after restart | Non-idempotent writer | Unique keys, conditional upserts, source/target reconciliation |
| StepScoped reader still hits race conditions | Multi-threaded chunk enabled inside worker step | Keep worker step sequential or verify reader thread safety |
| Monolithic compressed file cannot be split | Gzip does not support seeking to arbitrary byte offsets | Pre-split/use splittable format or proper decompression pipeline |

## 15. Practice Exercises

**Exercise 1 — Split files into partitions.** Create four CSV files of 1,000 rows each with distinct `invoiceId` values. Use `CsvFilePartitioner` and `TaskExecutorPartitionHandler` with a 2-thread pool. Observe four `StepExecution` rows with two partitions running concurrently.

**Exercise 2 — Measure throughput.** Using 100,000 rows, run pools of 1, 2, and 4 threads sequentially. Track elapsed time, written rows, CPU, disk throughput, and pending DB connections. Conclude the optimal concurrency from measured data.

**Exercise 3 — Test manifest immutability.** Fail one partition, then drop a new file into the input folder. Observe how partition name mappings shift when re-scanning. Fix the design using an immutable manifest and restart the same `JobInstance` in a test environment.

**Exercise 4 — Verify restartability.** Inject a DB failure mid-file after a few committed chunks. Restart, inspect partition metadata, and reconcile source vs. target `invoiceId` sets. Prove zero drops or duplicates.

**Exercise 5 — Per-partition output files.** Swap the JDBC writer for a step-scoped `FlatFileItemWriter` using a dedicated `outputPath` per partition. Once all partitions succeed, stream-merge the files and verify checksums/line counts; never point workers at one shared output path.

**Exercise 6 — A single 20 GB file.** Explain why "`gridSize=8` while keeping `FlatFileItemReader` untouched" produces only one partition. Propose a record-aligned sharding approach, rules for multi-line CSV handling, and manifest-based resume design.

### Pre-Operations Checklist

- [ ] Partitions split data non-overlappingly using stable IDs.
- [ ] Inputs are snapshotted/frozen across the job and restarts.
- [ ] Each partition has its own stateful reader/`ExecutionContext`; writers tolerate retries.
- [ ] Executor pool is bounded by CPU, I/O, DB pool, and partition count.
- [ ] Tested file errors, DB failures, worker crashes, and restarts against real metadata.
- [ ] Per-partition output files use distinct paths and publish only when the entire job qualifies.
- [ ] Validated total records, checksums, duplicate/missing keys, and job-wide skip quotas.
- [ ] Logs include `StepExecution` ID; dashboards track throughput, rollbacks, and DB/storage waits.
- [ ] Deliberate choice made between local partitioning and distributed workers.

## 16. When Should You Move Beyond TaskExecutorPartitionHandler?

Local partitioning is a relatively simple scaling step while a single JVM has sufficient resources. However, when demand outgrows a single machine:

| Architecture | When to Choose |
| --- | --- |
| Local `TaskExecutorPartitionHandler` | Multiple independent files/shards; CPU/I/O/DB scale within one JVM |
| Parallel flows (`split`) | Distinct **business** branches running concurrently, not hundreds of files with identical logic |
| Multi-threaded step | Independent chunks where readers/writers are already concurrency-safe |
| Local partitioning with file grouping | Huge numbers of tiny files requiring lower metadata and scheduling overhead |
| Remote partitioning | Multiple machines/workers must read files/shards directly; storage is accessible across workers |
| Remote chunking | Manager holds the reader and streams chunks to remote processor/writer workers |

`TaskExecutorPartitionHandler` only invokes `Step.execute(...)` on local threads; it **does not create remote workers automatically**. If you use a `Step` proxy for remote calls, you must manage request/reply, timeouts, state synchronization, and idempotency yourself. For typical remote partitioning, evaluate Spring Batch Integration components such as `MessageChannelPartitionHandler` before building a custom protocol.

## 17. Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — TaskExecutorPartitionHandler API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html)
- [Spring Batch 5.2 — StepBuilder / PartitionStep configuration](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/StepBuilder.html)
- [Spring Batch 5.2 — FlatFileItemReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-reader.html)
- [Spring Batch 5.2 — ItemStream and Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html)
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)

> **Version scope:** Examples use Spring Batch **5.2.x** with `TaskExecutorPartitionHandler`, `StepBuilder.chunk(size, transactionManager)`, and `@StepScope`. When upgrading to Spring Batch 6, check package names and builder APIs for your exact version; never mix imports across major versions in the same project. Byte-offset file splitting and object-storage publishing are design patterns, not built-in features of `FlatFileItemReader`.

**Key takeaway:** For large file operations, `TaskExecutorPartitionHandler` works well when **data is split into independent partitions** and each partition keeps its own reader, state, and checkpoints. One file per partition is an easy-to-verify starting point; one massive file must be sharded/ranged along record boundaries. Correctness depends on immutable manifests, transactions, idempotency, restarts, and the real capacity of storage and the database.
