# File or Directory Partitioning

**File/directory partitioning** is a strategy that uses storage-level data boundaries to assign work to Spring Batch workers. Instead of splitting a database table by ID range, the manager can create one partition per finalized CSV, JSON Lines, or XML file; or one partition per file group, directory, data date, or bucket. Each worker receives an **`ExecutionContext`** containing the work slice identifier and runs its own **`StepExecution`** to read, process, and write data for that slice.

This lesson belongs to the **Partitioner** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, while measuring bottlenecks, ensuring thread safety, handling retries/restarts, operating jobs, and choosing resource-aligned architectures. Here, the goal is to design file/directory partitions **whose correctness and crash recovery can be verified**, and then evaluate performance based on real file distributions.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **one file per partition**, **one directory per partition**, and **multiple files per partition**.
2. Understand the roles of `Partitioner.partition(gridSize)`, `ExecutionContext`, `PartitionHandler`, and `@StepScope` in local/remote partitioning.
3. Build an immutable input list (**manifest**) so each file belongs to only one slice of work and partition names do not change on restart.
4. Implement a `Partitioner` for a set of CSV files with Spring Batch 5.x, along with sample reader, processor, and writer.
5. Guard against half-written files, modified/deleted files, duplicate filenames, symlinks, and unsafe paths.
6. Handle data skew: a single huge file, hundreds of thousands of tiny files, or directories with uneven workloads.
7. Test for zero missing/duplicate records, idempotency, mid-chunk failures, retries/restarts, and scalability across CPU, disk, network, and DB.

**Running scenario:** every night the system exports 800 transaction CSV files organized under directories like `2026-11-26/region-a/sales-001.csv`. A sequential step takes hours; the team wants to start with four workers in the same JVM, with an option to move to remote partitioning later. The result must ensure every valid record is processed *business-wise* exactly once, even when a worker has to re-run.

## 2. How Does File/Directory Partitioning Differ from Primary-Key Range Partitioning?

In ID-range partitioning, `Partitioner` defines `[fromInclusive, toExclusive)` and the worker uses an SQL query with a primary-key predicate. In file/directory partitioning, the **source identifier** is usually a path, object key, manifest entry, or pre-finalized resource group. Workers use `FlatFileItemReader`, `MultiResourceItemReader`, or a format-specific reader.

| Strategy | Unit of Assignment | Pros | Limitations |
| --- | --- | --- | --- |
| One file / partition | One finalized file | Simple, easy to log and restart per file | Too many partitions if there are hundreds of thousands of tiny files; one huge file still uses only one worker |
| One directory / partition | Files in a directory or prefix | Fits partitioning by tenant/date/region | Directories can vary wildly in file count and size |
| Multiple files / partition | Stably grouped list of files | Reduces metadata overhead, better load balancing | Must freeze both the list and read order inside each group |
| Slice of a file / partition | Byte/record range inside a file | Utilizes multiple workers for an enormous file | Hard to guarantee record boundaries, multi-line CSVs, encoding, and checkpoints |

**Do not assume "one file = one thread".** `Partitioner` creates **`StepExecution`s**, whereas the actual number of concurrent workers depends on `PartitionHandler`, `TaskExecutor`, thread-pool bounds, and system resources.

~~~mermaid
flowchart TD
    J["JobExecution"] --> M["Manager Step"]
    M --> P["Partitioner"]
    P --> A["partition0: sales-001.csv"]
    P --> B["partition1: sales-002.csv"]
    P --> C["partition2: sales-003.csv"]
    A --> W1["Worker StepExecution 0"]
    B --> W2["Worker StepExecution 1"]
    C --> W3["Worker StepExecution 2"]
    W1 --> D[("Business database")]
    W2 --> D
    W3 --> D
~~~

Local partitioning runs workers in the **same JVM**; remote partitioning orchestrates workers over middleware. Both can use file-based assignment, except in the remote model **file paths must resolve on the remote worker host** or be replaced by object URIs and an appropriate fetch mechanism.

## 3. The Golden Rule: Inputs Must Be Finalized

If on every run/restart the manager calls `Files.list(...)` on a directory where new files are still arriving, the partition list can shift:

~~~text
At T0: [a.csv, c.csv]
partition0 -> a.csv
partition1 -> c.csv

At T1: another process adds b.csv
New list: [a.csv, b.csv, c.csv]
partition0 -> a.csv
partition1 -> b.csv   <-- same partition name, different source
partition2 -> c.csv
~~~

If `partition1` from the first run was already `COMPLETED` and gets matched against a different file after restart, the system risks **skipping b.csv** or reading c.csv twice. Therefore, partition names and their mappings to datasets must remain **stable across all `JobExecution`s of the same `JobInstance`**.

A safe file ingestion workflow typically looks like this:

1. Producer writes `sales-001.csv.tmp`, finishes content, and closes/flushes per storage durability guarantees.
2. Producer publishes the finalized file using an atomic rename/move **if supported by the filesystem**, or emits an immutable object version with a completion marker.
3. A preprocessing step determines the exact **set of files belonging to the batch**, builds an **immutable manifest**, sorts it, and checks for duplicates.
4. Persist the manifest durably; pass `manifestId` or digest plus snapshot identifiers in `JobParameters`/metadata.
5. The manager reads that exact manifest to split partitions. Workers read only their assigned file/version; they never "discover" newly arrived files mid-run.

A **manifest** can be a UTF-8 text file, database table, object manifest, or metadata snapshot. Example of a simple manifest file:

~~~text
2026-11-26/region-a/sales-001.csv
2026-11-26/region-a/sales-002.csv
2026-11-26/region-b/sales-003.csv
~~~

Each line is a **relative path** under the pinned root directory. The manifest in the example must preserve its exact content and order across the entire job/restart lifecycle; real systems should also record **file ID, size, checksum/hash, or storage version** to detect a source file being replaced under the same name. Checking only `lastModified` or size is usually insufficient to prove unchanged content.

### Work Identifiers That Must Stay Stable

- **`JobInstance`:** identified by Spring Batch via job name plus identifying `JobParameters`.
- **Partition:** has a stable name like `partition0`, `partition1`; keeps an immutable mapping to a file or file group.
- **File ID:** logical file identifier within the batch. The path may be part of the ID, though with object stores also account for bucket, key, and version.
- **Record ID:** business record identifier inside the file; needed when retrying or replaying a chunk.

If a file keeps the same name yet has valid new contents, treat it as a **different batch/version**; never overwrite an old manifest and restart the same `JobInstance`.

## 4. Designing ExecutionContext for Workers

`ExecutionContext` is how Spring Batch delivers partitioning info to a worker step. With **one file / partition**, you only need a few small, serializable values:

~~~yaml
partitionName: partition0
stepExecutionContext:
  fileId: file-00000
  inputPath: /batch/input/2026-11-26/region-a/sales-001.csv
~~~

This is an **illustrative** representation, not a YAML structure emitted by Spring Batch itself. In Java code, `Partitioner` returns `Map<String, ExecutionContext>`; `partitionName` is the map key, while `fileId` and `inputPath` are keys inside `ExecutionContext`.

When using a group of files, there are two options:

1. Store only `groupId` and `manifestId`; the worker reads the group's file list from a durable manifest. This is usually best when groups contain many files.
2. Store the list of filenames in `ExecutionContext` when the list is **small, stable, and compatible with `JobRepository` serialization**. Avoid stuffing tens of thousands of paths or non-serializable objects into metadata.

`ExecutionContext` is not a place to store entire file contents. Large metadata inflates serialization, commits, `JobRepository` queries, and complicates restarts.

## 5. Implementing a Partitioner That Reads an Immutable Manifest

The example below uses **Java 17+ and Spring Batch 5.x**, with inputs on a shared filesystem in a local partitioning application. The manifest has one relative path per line. All files must exist at partitioning time.

Implementation principles:

- Preserve the **exact line order of the manifest** so partition names stay stable.
- Skip blank lines and `#` comment lines; the manifest format must be published prior to execution.
- Normalize and verify real paths so nothing escapes the source root directory.
- Detect a file listed twice, even if two paths resolve to the same physical file.
- Create one `ExecutionContext` per entry with `fileId` and `inputPath`.
- Fail clearly when the manifest has no files; an empty-batch workflow can take a dedicated no-op branch.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class ManifestFilePartitioner implements Partitioner {
    private final Path inputRoot;
    private final Path manifestPath;

    public ManifestFilePartitioner(Path inputRoot, Path manifestPath) {
        this.inputRoot = inputRoot;
        this.manifestPath = manifestPath;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        try {
            Path root = inputRoot.toRealPath();
            if (!Files.isDirectory(root)) {
                throw new IllegalArgumentException("Input root is not a directory");
            }

            List<String> entries =
                    Files.readAllLines(manifestPath, StandardCharsets.UTF_8);
            Map<String, ExecutionContext> result = new LinkedHashMap<>();
            Set<Path> seenFiles = new HashSet<>();

            for (String line : entries) {
                String entry = line.trim();
                if (entry.isEmpty() || entry.startsWith("#")) {
                    continue;
                }

                Path relative = Path.of(entry);
                if (relative.isAbsolute()) {
                    throw new IllegalArgumentException(
                            "Manifest path must be relative: " + entry);
                }

                Path candidate = root.resolve(relative).normalize();
                if (!candidate.startsWith(root)) {
                    throw new IllegalArgumentException(
                            "Path escapes input root: " + entry);
                }

                // toRealPath() follows symlinks; reject escape via symlinks.
                Path file = candidate.toRealPath();
                if (!file.startsWith(root) || !Files.isRegularFile(file)) {
                    throw new IllegalArgumentException(
                            "Invalid input file: " + entry);
                }
                if (!seenFiles.add(file)) {
                    throw new IllegalArgumentException(
                            "Duplicate input file: " + entry);
                }

                int index = result.size();
                String fileId = String.format(
                        Locale.ROOT, "file-%05d", index);
                ExecutionContext context = new ExecutionContext();
                context.putString("fileId", fileId);
                context.putString("inputPath", file.toString());
                result.put("partition" + index, context);
            }

            if (result.isEmpty()) {
                throw new IllegalStateException("Manifest contains no files");
            }
            return result;
        } catch (IOException ex) {
            throw new IllegalStateException(
                    "Cannot load input manifest or files", ex);
        }
    }
}
~~~

`gridSize` in this implementation is **validated but not used to cap file count**: one file produces one partition even if `gridSize=4`. This is a deliberate choice for the one-file-per-partition example. The actual number of concurrent workers is bounded by the executor/handler. For very large file counts, do not keep this approach as-is; Section 9 covers grouping files.

This class illustrates a **manifest finalized by a trusted upstream system**. In production, also verify read permissions, allowed file types, size/digest, entry count limits, runtime symlink tampering, and storage snapshot guarantees. Calling `toRealPath()` validates the path at partition time; it **does not lock file contents** until the worker reads. Prevent other processes from modifying files or the manifest while the job is running.

### Why Not Scan the Directory Directly in partition()?

~~~java
// Short example, but error-prone on restart if the directory is mutating:
try (Stream<Path> paths = Files.list(inputRoot)) {
    List<Path> files = paths.filter(Files::isRegularFile).toList();
    // Relying on directory listing order is not guaranteed to be stable.
}
~~~

Even with `.sorted()`, a file added, deleted, or renamed before a restart can shift partition indices. Create a **fixed manifest before starting the job** and reuse that manifest for every recovery attempt of the same `JobInstance`.

## 6. Reader and Worker Step: One File per Partition

A worker receives the path from `stepExecutionContext['inputPath']`. `@StepScope` creates a reader with isolated state per **`StepExecution`**, which is especially important for `FlatFileItemReader` since it tracks line position and checkpoints.

Suppose the CSV file has a header:

~~~csv
orderId,grossTotal
O-1001,120.00
O-1002,99.50
O-1003,450.75
~~~

Input/output record declarations and reader:

~~~java
record SaleInput(String orderId, BigDecimal grossTotal) {}
record SaleResult(String orderId, BigDecimal netTotal) {}

@Bean
@StepScope
FlatFileItemReader<SaleInput> saleFileReader(
        @Value("#{stepExecutionContext['inputPath']}") String inputPath) {

    return new FlatFileItemReaderBuilder<SaleInput>()
            .name("saleFileReader")
            .resource(new FileSystemResource(inputPath))
            .strict(true)
            .linesToSkip(1)
            .saveState(true)
            .delimited()
            .names("orderId", "grossTotal")
            .fieldSetMapper(fields -> new SaleInput(
                    fields.readString("orderId"),
                    fields.readBigDecimal("grossTotal")))
            .build();
}

@Bean
ItemProcessor<SaleInput, SaleResult> saleProcessor() {
    return sale -> {
        if (sale.orderId().isBlank()
                || sale.grossTotal() == null
                || sale.grossTotal().signum() < 0) {
            throw new IllegalArgumentException("Invalid sale input");
        }
        return new SaleResult(
                sale.orderId(),
                sale.grossTotal().setScale(2, RoundingMode.HALF_UP));
    };
}
~~~

In the example, `strict(true)` detects missing files when the reader opens. `linesToSkip(1)` skips the single header line. `saveState(true)` lets the reader persist recovery position via Spring Batch's mechanism, **provided file contents and line addressing do not change**. Having `saveState(true)` alone does not mean the source data has been frozen.

`@StepScope` means **one reader instance per `StepExecution`**, not per thread or per item. In local partitioning, partitions have separate `StepExecution`s. Do not enable an additional `taskExecutor` on the **worker step** with a stateful reader without separately verifying multi-threaded step and restart behavior for that reader.

### Idempotent Writer for Records with a Business Key

Suppose `orderId` is unique **within a single file**, and `fileId` is stable per the manifest. We define the output key `(batch_key, file_id, order_id)` so an item can be re-written on retry/restart without inserting duplicate rows.

~~~sql
CREATE TABLE normalized_sale (
    batch_key   VARCHAR(80) NOT NULL,
    file_id     VARCHAR(80) NOT NULL,
    order_id    VARCHAR(120) NOT NULL,
    net_total   NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (batch_key, file_id, order_id)
);
~~~

~~~java
@Bean
@StepScope
JdbcBatchItemWriter<SaleResult> saleWriter(
        DataSource dataSource,
        @Value("#{jobParameters['batchKey']}") String batchKey,
        @Value("#{stepExecutionContext['fileId']}") String fileId) {

    return new JdbcBatchItemWriterBuilder<SaleResult>()
            .dataSource(dataSource)
            .sql("""
                 INSERT INTO normalized_sale
                     (batch_key, file_id, order_id, net_total)
                 VALUES (:batchKey, :fileId, :orderId, :netTotal)
                 ON CONFLICT (batch_key, file_id, order_id)
                 DO UPDATE SET net_total = EXCLUDED.net_total
                 """)
            .itemSqlParameterSourceProvider(item ->
                    new MapSqlParameterSource()
                            .addValue("batchKey", batchKey)
                            .addValue("fileId", fileId)
                            .addValue("orderId", item.orderId())
                            .addValue("netTotal", item.netTotal()))
            .build();
}
~~~

If a file can contain two distinct records with the same `orderId`, distinguish them with a **stable record ID / line ID**, or route duplicates to an error-detection flow. If multiple files can carry the same logical order and business rules expect one combined result, define the business key at the **batch-wide** scope instead of including `fileId` in the primary key.

UPSERT keeps row writes **from inflating row counts on replay**, yet can overwrite an older value if source data or rules change. To guarantee data integrity, enforce snapshots and version/checksum policies; external non-DB side effects such as sending emails or calling APIs still need separate idempotency or an outbox.

## 7. Wiring Partitioner to Manager and Worker Steps

Spring Batch 5.x, Spring Boot 3.x / Java 17+ local partitioning example:

~~~java
@Bean
@StepScope
Partitioner saleFilePartitioner(
        @Value("#{jobParameters['inputRoot']}") String inputRoot,
        @Value("#{jobParameters['manifestPath']}") String manifestPath) {

    return new ManifestFilePartitioner(
            Path.of(inputRoot),
            Path.of(manifestPath));
}

@Bean
Step saleWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("saleFileReader") ItemReader<SaleInput> reader,
        @Qualifier("saleProcessor") ItemProcessor<SaleInput, SaleResult> processor,
        @Qualifier("saleWriter") ItemWriter<SaleResult> writer) {

    return new StepBuilder("saleWorkerStep", jobRepository)
            .<SaleInput, SaleResult>chunk(200, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}

@Bean
ThreadPoolTaskExecutor salePartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("sale-partition-");
    executor.initialize();
    return executor;
}

@Bean
Step saleManagerStep(
        JobRepository jobRepository,
        @Qualifier("saleWorkerStep") Step workerStep,
        @Qualifier("saleFilePartitioner") Partitioner partitioner,
        @Qualifier("salePartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("saleManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}

@Bean
Job saleImportJob(JobRepository jobRepository,
                  @Qualifier("saleManagerStep") Step managerStep) {
    return new JobBuilder("saleImportJob", jobRepository)
            .start(managerStep)
            .build();
}
~~~

In this example:

- `saleManagerStep` spawns worker `StepExecution`s from the manifest.
- Each worker uses its own `FlatFileItemReader`, reading in chunks of 200 items and writing results inside step-managed transactions.
- `gridSize(4)` does **not** cap the partition count in `ManifestFilePartitioner`; if the manifest lists 800 files, roughly **800 worker `StepExecution`s** will be scheduled through the four-thread executor in the local model.
- `batchKey`, `manifestPath`, and `inputRoot` must be present in `JobParameters` and managed consistently for restarts.
- Imports, datasource configuration, transaction manager, and exception policies are omitted; this is a learning skeleton to wire into your application's Spring Batch infrastructure.

With 800 files, creating 800 `StepExecution`s is usually acceptable. With 500,000 tiny files, the same approach can make `JobRepository` and orchestration costlier than the actual payload; group files as shown in the next section.

## 8. Directory Partitioning: One StepExecution for Multiple Files

Suppose the source layout is:

~~~text
/data/inbound/
  2026-11-26/
    region-a/
      sales-001.csv
      sales-002.csv
    region-b/
      sales-003.csv
      sales-004.csv
    region-c/
      sales-005.csv
~~~

Three partitions can be created:

| Partition | Assigned Sources | Worker Execution |
| --- | --- | --- |
| `region-a` | `sales-001.csv`, `sales-002.csv` | Sequentially reads both files in region A's `StepExecution` |
| `region-b` | `sales-003.csv`, `sales-004.csv` | Sequentially reads both files in region B's `StepExecution` |
| `region-c` | `sales-005.csv` | Reads one file in region C's `StepExecution` |

A worker can use **`MultiResourceItemReader`** with a `FlatFileItemReader` delegate to traverse multiple files. Keep both the **file list and traversal order fixed** across restarts.

~~~mermaid
flowchart LR
    P["Directory Partitioner"] --> G1["group A / region-a"]
    P --> G2["group B / region-b"]
    P --> G3["group C / region-c"]
    G1 --> R1["MultiResourceItemReader A"]
    G2 --> R2["MultiResourceItemReader B"]
    G3 --> R3["MultiResourceItemReader C"]
    R1 --> D[("Output")]
    R2 --> D
    R3 --> D
~~~

### How Does MultiResourceItemReader Work?

This reader wraps a **delegate** capable of reading a single resource, such as `FlatFileItemReader`. Upon finishing one file, it advances to the next entry in the `Resource[]` array. Given an immutable resource list, explicit ordering, and proper `ItemStream` handling, metadata can persist both the current file index and the item position within that file.

Example of building a reader for a small group of files, assuming `loadFrozenGroupResources(groupId)` returns the **exact same resource list in the exact same order** after restart:

~~~java
@Bean
@StepScope
MultiResourceItemReader<SaleInput> groupedSalesReader(
        @Value("#{stepExecutionContext['groupId']}") String groupId,
        FrozenManifestService manifestService) {

    Resource[] resources = manifestService
            .loadFrozenGroupResources(groupId);

    FlatFileItemReader<SaleInput> delegate =
            new FlatFileItemReaderBuilder<SaleInput>()
                    .name("groupedSaleDelegate")
                    .strict(true)
                    .linesToSkip(1)
                    .delimited()
                    .names("orderId", "grossTotal")
                    .fieldSetMapper(fields -> new SaleInput(
                            fields.readString("orderId"),
                            fields.readBigDecimal("grossTotal")))
                    .build();

    return new MultiResourceItemReaderBuilder<SaleInput>()
            .name("groupedSalesReader")
            .resources(resources)
            .delegate(delegate)
            .saveState(true)
            .build();
}
~~~

`FrozenManifestService` is an **illustrative interface/service that must be implemented** for the application's manifest store; this snippet shows reader assembly rather than a runnable project without that service defined. If a library reader sorts resources using a comparator, use a deterministic comparator and ensure the list does not change. When files share basenames across directories, compare by **full relative path / full key** to avoid nondeterministic ordering.

**Directory partitioning only makes sense when directory boundaries are meaningful and reasonably balanced.** If one directory holds 200 GB and another holds 3 KB, creating two partitions still leaves one giant worker dragging out the whole job. When data is skewed, form **balanced file groups** independent of physical directory layout.

## 9. Many Small Files: Grouping by Count or Total Size

One file per partition generates heavy metadata and reader open/close overhead when there are hundreds of thousands of tiny files. You can build `G` groups from an immutable manifest, each containing multiple files under a fixed `groupId`.

### Option A — Group by File Count

With 10,000 similarly sized files and a target of 100 groups, sort files by a stable identifier and assign roughly 100 files per group. This is easy to implement, but **unbalanced** if there are 1 KB files alongside 5 GB files.

### Option B — Group by Total Bytes

An approximate greedy strategy:

1. Finalize the manifest with `fileId`, location, and **size** for each file.
2. Sort files in descending order of size; break ties deterministically using `fileId`.
3. Assign each file in turn to the group with the smallest accumulated byte total.
4. Persist the **chosen group assignments** in a durable manifest/snapshot. `Partitioner` only returns `groupId`.
5. The worker looks up the exact file list for its group, preserving an immutable order across restarts.

Greedy byte balancing does not guarantee balanced runtime: compressed files, files with many malformed lines, heavy API calls, and differing formats can make 1 GB take vastly different times. If historical data exists, measure **processing time per item or cost per format** to refine estimates.

| Scenario | Splitting Unit to Consider | Reason |
| --- | --- | --- |
| 30 large files, fairly uniform sizes | One file / partition | Minimal metadata, easy per-file retries |
| 100,000 files of a few KB each | Groups of 50–500 files / partition based on measurements | Cuts file open/close and `StepExecution` overhead |
| Directories correspond to tenants, even load | One directory / partition | Clear business and audit boundaries |
| One tenant holds 90% of volume | Split the heavy tenant into multiple groups | Prevents a single worker from becoming the critical path |
| Single massive file | Consider intra-file splitting or staging | One file / partition yields no parallelism for that file |

**Do not pick files-per-group using a single hardcoded magic number.** Measure file open time, parsing cost, commits, metadata, and per-partition skew. Overly large groups force restarts to redo too much work if checkpoints are unreliable; overly small groups strain orchestration.

## 10. One Massive File: When Should You Split Inside a File?

A 500 GB CSV file creates only **one** partition under a one-file-per-worker strategy. Even if you expand the thread pool from 4 to 32, the step processing that file still usually runs with a single sequential reader.

Options:

- If the source supports independent record splitting, create a **chunk manifest** of bounded record/index ranges and assign partitions by those ranges.
- For line-delimited files without multi-line records, you can compute **byte offsets** of line boundaries, while accounting for UTF-8, BOM, CRLF, malformed records, and resume ordering.
- For CSVs with **quoted fields containing newlines**, you cannot split arbitrarily by byte or newline character; you need a format-aware parser, an indexing pass over records, or pre-splitting into multiple files.
- For standard gzip streams, sequential decompression generally prevents random seeking to compressed byte offsets; use a splittable format or pre-process/split files.
- If data lives in object storage, range requests may be usable when format and codec allow; fetching a byte range **does not guarantee** clean record boundaries.

In many cases, **pre-splitting a huge file into immutable shards** and running one-file-per-partition is simpler and easier to restart than building a custom byte-offset reader. Weigh staging cost, extra I/O, and disk space.

## 11. Thread Safety and Resources for File Workers

In local partitioning, worker `StepExecution`s are independent yet still share the JVM, executor, DB pool, CPU, caches, and often the same storage device.

| Component | Implementation Principle | Risk |
| --- | --- | --- |
| `FlatFileItemReader` | Instantiated per `StepExecution` via `@StepScope` | Sharing cursor/state causes missed reads or checkpoint errors |
| `MultiResourceItemReader` | Immutable resource list, stable order, per-worker delegate | Files appearing/disappearing misalign resume position |
| `ItemProcessor` | Stateless or thread-safe dependencies | Mutable singleton services cause races even with isolated readers |
| `ItemWriter` | Transactional; uniqueness/idempotency by business key | Duplicate writes on retries and cross-file conflicts |
| `JobRepository` | Durable metadata, adequately sized connection pool, `StepExecution` monitoring | Many partitions overload metadata updates/commits |
| Filesystem / object store | Read-only snapshot, proper rate limits and throughput | Mutated files; IOPS/network saturation |

**A large thread pool does not automatically raise throughput.** Four workers reading from the same spinning disk can increase seek/IOPS contention; 32 workers pulling from an object store can hit throttling or exhaust HTTP connections. Measure MB/sec, files/sec, parsing CPU, DB wait time, and cache effects.

When using remote partitioning, do not send a local path like `C:\batch\input\file.csv` to a Linux worker and assume it can read it. Manager and worker need a shared addressing contract: a consistent shared mount, network filesystem, object key/version, or a dedicated staging/download step. The worker must read the **exact content identified by the manifest**, even if local paths differ.

## 12. Retry, Rollback, and Restart by File or Group

Spring Batch persists `JobExecution`, `StepExecution`, and `ExecutionContext` in `JobRepository`. A completed partition can be skipped on a restart of the same `JobInstance` per step rules; a failed partition resumes or re-runs based on state and the reader's checkpoint mechanism.

### Three Common Sources of Duplicates or Omissions

1. **Source file changed between runs:** the checkpoint recorded a line number, yet rows were inserted or deleted; resuming from the old position no longer points to the right record.
2. **Partition name changed meaning:** the file list was regenerated from a live directory listing, so `partition3` now points to a different file.
3. **Side effects outside transactions:** the processor sends emails or the writer calls an external API, and then the chunk rolls back; on retry, non-DB side effects can repeat.

Protect against these with:

- **Immutable manifests/groups:** restarts use the exact same file list, order, and versions.
- **Stateful readers backed by durability:** stable `ItemStream` names and immutable source data.
- **Idempotent writers:** unique keys by `batchKey` and logical record ID; properly designed upserts or deduplication.
- **Stable identifying `JobParameters`:** restart the exact `JobInstance`; changing identifying parameters launches a different `JobInstance`.
- **Reconciliation:** source vs. target, record counts per file/group, and actual data values; never rely solely on `BatchStatus.COMPLETED`.

### Example of Failure After Some Chunks Committed

Suppose `sales-002.csv` has 5,000 records with chunk size 200:

~~~text
Worker partition1:
  chunk 1..10: 2,000 records committed
  chunk 11: DB write error, transaction rolled back
  StepExecution: FAILED

Restart with the same JobInstance:
  Re-reads the exact finalized file using the appropriate checkpoint
  Resumes or replays the required portion according to state
  Writer enforces unique key, creating no duplicate output
  Finishes file -> StepExecution COMPLETED
~~~

This is the ideal flow; how many items are re-read depends on the reader, checkpoint granularity, how Spring Batch recovers transactions, and whether inputs are immutable. Never assume restarts always resume at the exact "line 2,001" without verifying your implementation and metadata.

### Distinguishing Retry vs. Skip

**Retry** is for recoverable errors such as transient DB connection drops; **skip** is for malformed items under an approved data policy. A file with many malformed CSV lines can push the skip count high: log the reason along with file/line coordinates. Never use `skip(Exception.class)` unconditionally, or you risk silently skipping missing-file or schema errors and falsely marking the job successful.

If an entire file is corrupted, policy options include:

- Mark the partition **`FAILED`** so the source can be fixed and restarted from a valid snapshot.
- Move the file to quarantine, record the error status, and continue **only if business rules permit**, with reporting of skipped files and an independent reconciliation workflow.

Never delete or move a file that another worker may still be using before its work lifecycle is resolved.

## 13. Edge Cases to Design Upfront

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Directory contains no files | `Partitioner` returns an empty map; job has no work or exits unexpectedly | Define an explicit empty-batch policy and test it |
| File still being written | Worker reads truncated file, parser fails, source changes on restart | Use temporary names + completion marker + manifest after finalizing |
| File replaced with new content under same name | Resumes from old line number into new data | Store version/checksum, immutable snapshots |
| Same file appears twice in manifest | Two workers process identical input | Deduplicate by canonical file identity; reject duplicate manifests |
| Same basename in two directories | File ID or partition name gets overwritten | Use relative/full key identifiers, never basename alone |
| Symlink or `../` escapes source root | Reads files outside batch scope | Normalize/verify real paths, restrict symlinks, least-privilege permissions |
| Too many small files | Excessive time spent creating `StepExecution`s and opening files | Group files into reasonably sized partitions |
| One massive file | Only one worker stays busy | Pre-shard or use a boundary-safe record-splitting reader |
| Slow or throttled storage | More threads lower throughput | Measure I/O, cap concurrency, controlled caching/staging |
| Partition restarts after new code deploy | Parser/manifest/rule formats changed | Version inputs and parsers/rules; verify compatibility |

**Path safety and file immutability are two separate requirements.** Even if `Path.toRealPath()` is valid at partition time, another writer or symlink swap can still alter what gets read later. Operational contracts must protect the entire snapshot lifecycle.

## 14. Unit Testing Partitioner and Manifest

For `ManifestFilePartitioner`, unit tests do not need to boot `JobRepository`. Verify that every file is assigned exactly once, order is deterministic, invalid inputs are rejected, and `gridSize` behaves as specified.

~~~java
@TempDir
Path temp;

@Test
void assignsEveryManifestFileExactlyOnce() throws Exception {
    Path input = Files.createDirectory(temp.resolve("input"));
    Files.writeString(input.resolve("a.csv"), "header\nA,10\n");
    Files.writeString(input.resolve("b.csv"), "header\nB,20\n");
    Path manifest = temp.resolve("manifest.txt");
    Files.writeString(manifest, "a.csv\nb.csv\n");

    Map<String, ExecutionContext> parts =
            new ManifestFilePartitioner(input, manifest).partition(2);

    assertEquals(List.of("partition0", "partition1"),
            new ArrayList<>(parts.keySet()));
    assertEquals("file-00000",
            parts.get("partition0").getString("fileId"));
    assertEquals("file-00001",
            parts.get("partition1").getString("fileId"));
    assertEquals(input.resolve("a.csv").toRealPath().toString(),
            parts.get("partition0").getString("inputPath"));
    assertEquals(input.resolve("b.csv").toRealPath().toString(),
            parts.get("partition1").getString("inputPath"));
}

@Test
void rejectsDuplicateInputFile() throws Exception {
    Path input = Files.createDirectory(temp.resolve("input"));
    Files.writeString(input.resolve("a.csv"), "header\nA,10\n");
    Path manifest = temp.resolve("manifest.txt");
    Files.writeString(manifest, "a.csv\na.csv\n");

    assertThrows(IllegalArgumentException.class,
            () -> new ManifestFilePartitioner(input, manifest)
                    .partition(4));
}

@Test
void rejectsPathTraversal() throws Exception {
    Path input = Files.createDirectory(temp.resolve("input"));
    Path manifest = temp.resolve("manifest.txt");
    Files.writeString(manifest, "../other.csv\n");

    assertThrows(IllegalArgumentException.class,
            () -> new ManifestFilePartitioner(input, manifest)
                    .partition(2));
}
~~~

JUnit 5, Java NIO, and Spring Batch imports are omitted. The first test relies on `@TempDir` providing a fresh directory per test case. Additional tests can cover missing files, empty manifests, absolute paths, symlinks escaping `inputRoot`, and `gridSize <= 0`.

**Key property:** when a finalized manifest has N distinct files, the one-file-per-partition `Partitioner` result must contain **N entries**, the normalized `inputPath` set must have **no duplicates**, and re-running with the same manifest must yield the **same partition names with the same `fileId`/`inputPath`**. In this sample implementation, entry count does not depend directly on `gridSize`.

## 15. Integration Testing: From Files to Output Data

Run integration tests against a production-equivalent database using several small, tightly controlled files:

1. Create three CSV files: file A with 5 records, file B with 3 records, file C with 4 records. Use unique `orderId`s within each file and a fixed `batchKey`.
2. Create a manifest listing A, B, C in a fixed order, then run the job with a two-worker pool.
3. Verify that the manager step and all worker `StepExecution`s complete; check that the output `(batchKey, fileId, orderId)` set matches **all 12 input records** when no filtering/skipping applies.
4. Reconcile `netTotal` values record-by-record; never rely solely on `COUNT(*)`.
5. Deliberately inject a failure after one or more chunks of B commit, let the job fail, then restart with the same identifying `JobParameters`. Verify completed A/C are not re-processed unexpectedly and outputs are not duplicated.
6. Modify or swap a file while keeping its name in a test environment; verify that your application's snapshot/checksum check **detects the changed input** instead of silently resuming.
7. For multi-file/group setups, verify resource ordering and checkpoints when a failure occurs right at the transition from the first file to the second.

Queries checking for missing or mismatched output rows must reference the job's manifest/snapshot. If ingestion populates a staging table `expected_sale(batch_key, file_id, order_id, expected_net_total)`, you can reconcile with:

~~~sql
-- Expected records without a corresponding result
SELECT e.batch_key, e.file_id, e.order_id
FROM expected_sale AS e
LEFT JOIN normalized_sale AS n
  ON n.batch_key = e.batch_key
 AND n.file_id = e.file_id
 AND n.order_id = e.order_id
WHERE e.batch_key = :batchKey
  AND n.order_id IS NULL;

-- Records whose value differs from the expected data
SELECT e.file_id, e.order_id, e.expected_net_total, n.net_total
FROM expected_sale AS e
JOIN normalized_sale AS n
  ON n.batch_key = e.batch_key
 AND n.file_id = e.file_id
 AND n.order_id = e.order_id
WHERE e.batch_key = :batchKey
  AND e.expected_net_total <> n.net_total;
~~~

If business rules filter valid records or skip malformed lines, `expected_sale` must reflect that policy; you cannot conclude data is missing simply because the target row count is lower than the raw input count. Primary keys prevent **two rows with the same key**, but do not by themselves prove data was processed with the right version or rules.

## 16. Operations: Observability by File, Group, and Worker

When running many partitions, logging only `JobExecutionId` is rarely enough. Include `partitionName`, `fileId` or `groupId`, source (stripped of sensitive data), version/digest, `StepExecutionId`, and thread/worker node.

| Metric | Operational Question |
| --- | --- |
| Pending, running, completed, failed files/groups | How much workload remains? |
| Byte size and record count per file/group | Is any worker overloaded? |
| Read/write/filter/skip/rollback counts per `StepExecution` | Which file hit parse or business-rule errors? |
| Time spent opening files, parsing, writing, committing | Is the bottleneck filesystem, CPU, or DB? |
| Active threads and executor queue depth | Is configured concurrency actually being used? |
| Disk throughput, IOPS, network latency, HTTP throttling | Can storage sustain multiple concurrent workers? |
| DB connection wait, lock wait, SQL batch latency | Is the writer throttling throughput? |
| Restart/retry count, checksum mismatches | Are there durability issues or mutating inputs? |

A dashboard showing only overall records/sec can mask a single massive file running for hours. Inspect the **per-partition duration distribution** and the slowest worker's workload. Reducing skew usually helps far more than endlessly raising thread count.

### Runbook When a File Worker Fails

1. Record `JobExecution`/`StepExecution`, partition, `fileId`/`groupId`, `manifestId`/version, and the error.
2. Verify whether the file still belongs to the immutable snapshot and matches checksum/size; check permissions, mounts, or exact object keys.
3. Distinguish **transient** errors (network/storage timeouts) from **permanent** errors (corrupted file, invalid CSV schema, mutated source).
4. Inspect committed chunks, written record counts, and any external non-transactional side effects.
5. Allow retry/restart only with the exact same source set and replay-safe writer; never manually mark a `StepExecution` `COMPLETED` in `JobRepository`.
6. Reconcile outputs after restart before closing the incident or releasing downstream jobs.

## 17. Choosing Concurrency from Measurements

Suppose there are 800 files and a four-thread pool; `gridSize=4` does not mean the job creates only four partitions. In the one-file-per-partition example, **800 partitions are managed**, with roughly four concurrent workers depending on the executor and resources.

A practical benchmarking matrix:

| Experiment | Splitting Approach | Pool | What to Measure |
| --- | --- | --- | --- |
| A | One file / partition | 1 thread | Baseline, metadata overhead, disk I/O |
| B | One file / partition | 4 threads | Throughput, storage queue, DB wait |
| C | One file / partition | 8 threads | Does throughput keep rising, or hit throttling/locks? |
| D | Groups of 20 files / partition | 4 threads | Coordination overhead and duration skew |
| E | Grouped by total bytes | 4 threads | Duration of the slowest worker |

With fairly uniform file sizes and independent processing, adding workers can cut total runtime. However, with tiny files, creating thousands of `StepExecution`s and repeatedly opening files can cost more than the actual work; with huge files, the single slowest worker dictates completion time.

**Never treat total bytes as an absolute predictor of duration.** A CSV with many fields can cost far more parsing CPU than a simpler file of equal size; an object store may throttle concurrent streams; DB batch inserts may contend on unique indexes. Choose `gridSize`, group count, and pool size based on the metrics listed earlier.

## 18. Common Mistakes and Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Restart skips a file by mistake | File list changed or partition names unstable | Pin the manifest; never alter contents or order on restart |
| File processed twice by two partitions | Manifest has duplicate paths or aliases/symlinks | Canonicalize, deduplicate, and validate the mapping |
| Duplicate output written after retry | Writer lacks unique key/idempotency | Design logical record keys and proper transactions |
| Reader resumes on the wrong line | File content changed or `MultiResourceReader` order shifted | Snapshots, version/checksum checks, and stable resource order |
| Empty or header-only file | No empty-file policy defined | Check and log; completing with `readCount=0` may be valid |
| Job spawns hundreds of thousands of `StepExecution`s | One-file-per-partition used for too many tiny files | Group files, balance groups, and bound metadata |
| One worker takes almost all the runtime | File group or directory has skewed workload | Re-split by byte/record cost and measure critical path |
| Adding threads slows the job | Disk I/O, remote storage, DB pool, or CPU saturated | Reduce concurrency, tune reader/writer, measure bottleneck |
| Remote worker cannot open file | Local path exists only on the manager | Use shared storage, object URI/version, or worker-side staging |
| Parser fails only on new files | Schema/encoding/header differs from expectations | Validate schema version, UTF-8/BOM, and format before building manifest |

## 19. End-of-Lesson Practice Lab

Prepare a test dataset containing at least six CSV files:

- Two small files, one empty header-only file, and one file with a malformed/missing-field row.
- Two large files with strongly skewed record counts.
- Two different directories each containing a file named `sales.csv`.
- An immutable manifest for one `batchKey`, with recorded order and checksums.

Execute these runs:

1. **One file / partition:** build the job per Sections 5–7, run with two and then four pool threads, and verify every file reads from the right source.
2. **One directory / partition:** switch to `MultiResourceItemReader`, keeping the resource list and order immutable; compare metadata and runtime.
3. **Group by size:** form balanced groups over the same manifest, comparing slowest-worker duration and throughput.
4. **Failure test:** fail a worker after several chunks commit, then restart with the same `JobInstance`, verifying zero duplicates or omissions.
5. **Negative test:** try adding a file to a directory and altering a file after the manifest is finalized; verify change detection rejects silent processing outside the snapshot.
6. **Reconciliation:** compare expected records against outputs, including business values and any external side effects.

### Pre-Production Checklist

- [ ] Files are fully published before the manager builds the manifest.
- [ ] Manifest has a durable identifier/version, immutable across restarts; partition order and mapping are fixed.
- [ ] Paths are canonicalized and verified inside the source root; symlinks and permissions are restricted.
- [ ] Workers use `@StepScope` readers, `InputStream`/`ItemStream` resources close cleanly, and checkpoints align properly.
- [ ] If a partition covers multiple files, resource list, comparator, and read order are pinned.
- [ ] Writer uses business unique keys/idempotency; retries do not repeat non-transactional side effects.
- [ ] Tested empty files, malformed files, duplicates, directory skew, post-snapshot file edits, and mid-chunk restarts.
- [ ] Measured `JobRepository` overhead, storage IOPS, network, CPU, DB pool, and slowest partition duration.
- [ ] Chose one-file-per-partition, one-directory-per-partition, or file grouping based on real measurements.

**Remember:** file/directory `Partitioner` strategies leverage natural storage boundaries to scale Spring Batch. For correctness and restartability, **freeze the source set, keep partition names and resource order stable, manage checkpoints, and write idempotently**. For effective scaling, balance workloads by real processing cost and bound concurrency according to filesystem/object store, CPU, `JobRepository`, and database capacity—not merely file count.
