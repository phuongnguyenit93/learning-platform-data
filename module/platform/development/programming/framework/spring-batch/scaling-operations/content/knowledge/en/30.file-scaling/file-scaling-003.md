# File Ownership Across Workers

## 1. The Problem: Splitting Across Multiple Workers—Who Owns Each File?

In the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we scale Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and suitable distributed patterns. For file-based data, the critical decision is not only **how many workers to run**, but also **which worker owns which file, for how long, and what happens when a worker fails**.

Suppose every night the system receives 800 CSV files ranging from a few MB to several GB each. We run 16 workers to parse, validate, and ingest the data into a database. If all 16 workers scan the directory and arbitrarily open `.csv` files, the following failures can occur:

- Two workers read the same file, producing **duplicate records** at the target.
- One worker is mid-processing while another renames or deletes the file, making checkpoint restart impossible.
- Two writers open the same output file, interleaving lines or corrupting the contents.
- A worker crashes after committing data but before reporting completion; the supervisor reassigns the file without checking prior results.
- Rescanning the directory on restart sees a different file list than the first run, causing partition names and state stored in `JobRepository` to no longer match.

**File ownership** is the contract specifying which owner is assigned **a logical unit of work tied to a file or byte/record range**, preventing invalid owners from concurrently causing side effects. In Spring Batch, `Partitioner` and `StepExecution` manage work splitting and checkpoints; however, when deploying across multiple JVMs/brokers, the application must still design **claiming, retry, idempotency, and result publishing** properly.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input ownership**, **output ownership**, **partition/attempt ownership**, and **result publish ownership**.
2. Design an **immutable manifest** for a `JobInstance` to distribute files to workers without arbitrary rescanning.
3. Configure local partitioning with a `@StepScope` `FlatFileItemReader` per file in Spring Batch 5.x.
4. Explain why `gridSize`, pool size, partition count, and actual file count do not necessarily match.
5. Use claim/lease/fencing mechanisms to limit duplicate processing when a remote worker crashes or messages are redelivered.
6. Protect output files using isolated filenames, staging, checksum verification, and publishing only after the entire job is valid.
7. Handle checkpoints/restarts, mutated input files, large files requiring record-range splits, and filesystem/object storage limitations.
8. Measure backlog, per-file duration, retries/duplicates, I/O throughput, and metadata overhead to choose a practical architecture.

> **Principle:** A file should have **only one owner permitted to write results for a unit of work at a time**, unless the system intentionally splits the file into independent regions with explicit record-boundary rules. **Missing a heartbeat or reply does not prove the previous owner has stopped.**

## 2. Three Types of Ownership to Distinguish

| Type | Owned resource | Purpose | Risk if confused |
| --- | --- | --- | --- |
| **Input file ownership** | A file/version or data range to read | Only the assigned worker processes that input slice | Two workers read duplicates; undefined checkpoints |
| **Output file ownership** | The temp path/file a worker writes to | Prevents multiple writers from opening and overwriting the same file | Corrupt files, lost updates, overwritten checkpoints |
| **Publish ownership** | Authority to promote staging to official output | Prevents publishing incomplete data | Final file appears while some workers are still failing |

There is also **execution ownership**: which run, which `JobInstance`, and which worker/attempt is currently authorized to execute the `StepExecution`. A worker may read input without owning a shared output path; a manager may hold publish authority without **directly reading individual rows**.

### Example

```text
Input manifest (fixed):
  file A: orders-01.csv, version V1
  file B: orders-02.csv, version V7
  file C: orders-03.csv, version V2

Work assignment:
  partition:file-A -> worker JVM 1 -> read A -> DB / staging A
  partition:file-B -> worker JVM 2 -> read B -> DB / staging B
  partition:file-C -> worker JVM 1 -> read C -> DB / staging C

Publish:
  manager -> verify A + B + C -> publish manifest/result
```

Worker JVM 1 processes **two files**, but not simultaneously; each file remains **a unit of work with its own owner and checkpoint**. If worker JVM 1 crashes halfway through file C, already-completed data from file A is not automatically rolled back. File C must recover based on metadata and target state.

## 3. One-File-Per-Partition Architecture

The easiest strategy to manage when dealing with many independent files is **one file per partition**, with an `ExecutionContext` carrying the file identifier, version, and URI.

```mermaid
flowchart TD
    D["Discovery / intake"] --> S["Verify file READY,<br/>size/hash/version"]
    S --> MF[("Fixed manifest<br/>per JobInstance")]
    MF --> P["Partitioner"]
    P --> A["partition: file-A<br/>fileId + inputUri"]
    P --> B["partition: file-B<br/>fileId + inputUri"]
    P --> C["partition: file-C<br/>fileId + inputUri"]
    A --> WA["Worker A:<br/>FlatFileItemReader"]
    B --> WB["Worker B:<br/>FlatFileItemReader"]
    C --> WC["Worker C:<br/>FlatFileItemReader"]
    WA --> ST[("DB / isolated staging")]
    WB --> ST
    WC --> ST
    WA --> JR[("JobRepository")]
    WB --> JR
    WC --> JR
    JR --> V["Manager reconciles status"]
    ST --> V
    V --> PUB["Publish results"]
```

In Spring Batch, the manager `PartitionStep` uses a splitter and `PartitionHandler` to dispatch worker `StepExecution` instances. A worker step shares a common definition, yet receives **isolated execution state** per partition; `@StepScope` ensures each reader opens the exact file from its own context.

### 3.1. Distinct Parameters

| Quantity | Example | What does it determine? |
| --- | ---: | --- |
| Files in manifest | 800 | Number of input data units |
| Actual partitions | 800 | If the partitioner returns **one partition/file** |
| `gridSize` | 32 | Hint passed to the partitioner; does not enforce 32 partitions |
| Local worker threads | 16 | Number of tasks running concurrently in the executor |
| Remote worker JVMs | 4 | Number of processes receiving tasks; also depends on per-JVM concurrency |
| Chunk size | 500 | Processing/commit cadence within **each** worker step |
| Open file handles | Varies | Affected by reader/writer, worker concurrency, and OS |

With 800 files and only 16 workers, **you do not need to open 800 files at once**. Each worker finishes one partition before pulling the next unit of work. However, creating 800 `StepExecution` rows and contexts incurs metadata overhead; when overhead needs trimming, group small files into a fixed list per partition.

## 4. The Manifest as the Fixed Contract of a JobInstance

A very common bug is having the `Partitioner` rescan `/dropbox/*.csv` on every run or restart. If new files arrive, old files move, or listing order changes, the same `partition3` name can point to a different file while `JobRepository` still holds the old checkpoint.

**Separate two phases**:

1. **Discovery/intake:** identify files that are truly ready, verify integrity, and build an **immutable manifest** for the run.
2. **Processing:** the partitioner reads the **manifest of that exact `JobInstance`** to emit stable partitions; restarts never pick up arbitrary new files.

Example manifest entry:

```json
{
  "jobKey": "orders-2026-11-26-run01",
  "manifestVersion": 1,
  "fileId": "vendor-A/orders-001@sha256:7f3a...",
  "inputUri": "file:/data/ready/vendor-A/orders-001.csv",
  "sizeBytes": 15204381,
  "checksumSha256": "7f3a...",
  "recordFormat": "CSV_V1",
  "partitionName": "file_001",
  "state": "READY"
}
```

The hash value is truncated for illustration only; real implementations must store the full checksum. Here `jobKey` is a business identifier tied to identifying parameters and the manifest—it **does not replace** the `JobInstance` ID generated by Spring Batch.

### One File Can Have Multiple Identifiers

| Identifier | Purpose | What to avoid |
| --- | --- | --- |
| `inputUri` | Specifies where to open the file | A URI might be reused for new contents |
| `fileId` | Logical file identifier for the run | Must not change across restarts |
| `checksum/versionId` | Proves a specific content version | Never treat filename as a content hash |
| `partitionName` | Partition key in `StepExecution` | Must not depend on directory scan order |
| `jobKey/manifestId` | Keeps the input set fixed | Never inject new files into a failed run awaiting restart |

**Never use a bare basename as a global identifier:** two vendors can send files both named `data.csv`. A stronger key combines source, business period, file ID, and version/hash. On versioned object storage, store the version ID; if versioning is disabled, use immutable staging/snapshots and checksums.

### How Do You Know a File Is READY?

- Producers upload to a **staging path** and then write a completion marker or publish metadata once the upload finishes.
- On filesystems that support it, producers can write a temporary file and **rename within the same filesystem** before marking it READY.
- On object storage, rely on object version/ETag/checksum and upload completion status; **never assume rename is atomic** (it is usually copy + delete).
- Verify size, checksum, format, and permissions before the manager dispatches work.
- Never rely solely on "file size unchanged for 5 seconds" to declare a file complete: a producer may pause longer than that.

Manifests should be persisted outside large `ExecutionContext` blobs, such as in an input manifest table. `ExecutionContext` should hold only **manifestId, fileId, URI/version**, and necessary checkpoints—not thousands of URLs, raw file bytes, or large objects.

## 5. Input File Ownership Is Not Just File Locking

OS-level file locks can help in certain local scenarios, but should not be treated as the sole ownership mechanism in distributed batch processing:

- Advisory/mandatory locking behavior varies by OS and filesystem.
- Network filesystems have their own lock/lease semantics; crashes or network partitions make lock state unpredictable.
- Object storage has no local-filesystem-style `FileChannel.lock()`.
- A process that lost its lock may still hold buffered data or continue side effects against another database.
- File locks are not natively tied to `JobInstance`/`StepExecution` and restart metadata.

**Recommendations:**

1. Use partition assignments and `JobRepository` to model **Batch work**.
2. In a cluster where duplicate dispatch is possible, use an **atomic claim/lease** in the coordination store.
3. When ownership must transfer automatically while an old worker might still be alive, use **fencing** or a mechanism to reject side effects from the old owner.
4. Ensure target data stores safely handle replays via business keys/idempotency.

If all workers only **read an immutable file**, multiple workers opening it for reading may be filesystem-safe, yet **does not mean business logic permits processing the same records multiple times**. "Read-only file" does not remove the responsibility for partitioning data and deduplicating outputs.

## 6. Spring Batch 5.x Example: One File per StepExecution

This example assumes three input CSV files are already verified READY and recorded in a `JobInstance` manifest. Each record contains `orderId,amount`; a worker reads one file with `FlatFileItemReader` and writes rows to a PostgreSQL table `imported_order(file_id, order_id, amount)`. The pair `(file_id, order_id)` has a unique/primary key constraint.

**Prerequisites to run in practice:**

- Java 17+, Spring Batch 5.x, compatible Spring Framework.
- Configured `JobRepository`, `PlatformTransactionManager`, and `DataSource`.
- File URIs must resolve to **the exact same contents** accessible by the executing worker. `file:/data/...` on the manager may **not exist** on a remote JVM without a shared mount or equivalent copy/lookup.
- For restarts, the three files below come from a **locked manifest**, not a directory rescan; hardcoding is for readability only.
- Files are UTF-8, have one header line, and each data row has two simple CSV columns with **no multiline quoted fields**.

### 6.1. Partitioner from an Immutable Manifest

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class FileOwnershipBatchConfig {

    record FileEntry(String partitionName, String fileId, String uri) {}
    record OrderRow(String fileId, String orderId,
                    java.math.BigDecimal amount) {}

    @Bean
    Partitioner fileManifestPartitioner() {
        // Production: load from the JobInstance manifest before partitioning.
        // The same JobInstance must always have the same list and partitionName values.
        List<FileEntry> frozenManifest = List.of(
            new FileEntry("file_001", "vendorA-001-v1",
                          "file:/data/ready/vendorA-001.csv"),
            new FileEntry("file_002", "vendorA-002-v1",
                          "file:/data/ready/vendorA-002.csv"),
            new FileEntry("file_003", "vendorB-001-v1",
                          "file:/data/ready/vendorB-001.csv")
        );

        return gridSize -> {
            Map<String, ExecutionContext> contexts =
                new LinkedHashMap<>();

            for (FileEntry entry : frozenManifest) {
                ExecutionContext ctx = new ExecutionContext();
                ctx.putString("fileId", entry.fileId());
                ctx.putString("inputUri", entry.uri());
                contexts.put(entry.partitionName(), ctx);
            }
            return contexts;
        };
    }
}
```

In this example, `gridSize` is accepted as a parameter but **not used to decide the number of partitions**. Since the manifest has three files, the partitioner returns three contexts. This is valid `Partitioner.partition(int)` behavior: `gridSize` is a **hint**, while the returned map defines the actual partitions.

Never derive partition names from the positional index returned by `Files.list(...)` or an object-listing API on each run. If a manifest already exists, reuse `file_001`, `file_002`, etc. mapped to the exact same files as the first run. For externally supplied filenames, sanitize/derive partition keys without unsafe characters or collisions.

### 6.2. Reader Scoped to StepExecution, No Shared Cursor

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ResourceLoader;

@Bean
@StepScope
FlatFileItemReader<OrderRow> ownedFileReader(
        ResourceLoader resources,
        @Value("#{stepExecutionContext['inputUri']}") String inputUri,
        @Value("#{stepExecutionContext['fileId']}") String fileId) {

    return new FlatFileItemReaderBuilder<OrderRow>()
        .name("ownedFileReader")
        .resource(resources.getResource(inputUri))
        .strict(true)
        .encoding("UTF-8")
        .linesToSkip(1)
        .saveState(true)
        .delimited()
        .names("orderId", "amount")
        .fieldSetMapper(fields -> new OrderRow(
            fileId,
            fields.readString("orderId"),
            fields.readBigDecimal("amount")))
        .build();
}
```

In this snippet, the `OrderRow` record was declared in the configuration class above; when splitting across multiple Java files, use a public class/record or import the corresponding DTO.

**Why is `@StepScope` needed?**

- Each worker `StepExecution` gets its own reader instance and cursor.
- `inputUri` and `fileId` are *late-bound* from that partition's own context.
- The reader implements `ItemStream` with `saveState(true)` to persist read position for restarts.
- Never share a mutable singleton `FlatFileItemReader` across multiple threads or partitions.

**Restart warning:** `saveState(true)` persists progress tracked by the reader, not the file contents themselves. If the file is modified, replaced, deleted, or parsed with a different encoding/parser between runs, line-based checkpoints become meaningless.

### 6.3. Database Writer Keyed by Business Key

```java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
JdbcBatchItemWriter<OrderRow> importedOrderWriter(
        DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<OrderRow>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO imported_order
                (file_id, order_id, amount)
            VALUES (:fileId, :orderId, :amount)
            ON CONFLICT (file_id, order_id)
            DO UPDATE SET amount = EXCLUDED.amount
            """)
        .itemSqlParameterSourceProvider(row ->
            new MapSqlParameterSource()
                .addValue("fileId", row.fileId())
                .addValue("orderId", row.orderId())
                .addValue("amount", row.amount()))
        .build();
}
```

The SQL example uses PostgreSQL; the target table requires `PRIMARY KEY (file_id, order_id)` or an equivalent unique constraint. `ON CONFLICT` allows repeating a write for the same key without creating **two rows**, yet it is **not automatically business-correct** if input files have different versions or data mutates between attempts. For financial data, you typically need `sourceVersion`/`businessDate` and reconciliation rather than blind "last writer wins."

### 6.4. Worker Step and Manager PartitionStep

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step ownedFileWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        FlatFileItemReader<OrderRow> ownedFileReader,
        JdbcBatchItemWriter<OrderRow> importedOrderWriter) {
    return new StepBuilder("ownedFileWorker", repository)
        .<OrderRow, OrderRow>chunk(500, transactionManager)
        .reader(ownedFileReader)
        .writer(importedOrderWriter)
        .build();
}

@Bean
TaskExecutor fileWorkerExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("file-worker-");
    executor.initialize();
    return executor;
}

@Bean
Step ownedFileManager(
        JobRepository repository,
        @Qualifier("ownedFileWorker") Step worker,
        Partitioner fileManifestPartitioner,
        @Qualifier("fileWorkerExecutor") TaskExecutor executor) {

    return new StepBuilder("ownedFileManager", repository)
        .partitioner("ownedFileWorker", fileManifestPartitioner)
        .step(worker)
        .gridSize(8)
        .taskExecutor(executor)
        .build();
}

@Bean
Job ownedFileImportJob(
        JobRepository repository,
        @Qualifier("ownedFileManager") Step manager) {
    return new JobBuilder("ownedFileImportJob", repository)
        .start(manager)
        .build();
}
```

This is a **local partitioning** example in Spring Batch 5.x. Three files create three partitions even with `gridSize=8`, and the executor caps concurrency at four threads, so eight workers will not run simultaneously. Moving to remote partitioning requires configuring a remote handler, request/reply channels, and deploying the worker step on separate JVMs.

**Important:** This code only handles **file assignment and ingestion**. It does not yet implement distributed claim/lease, manifest persistence, staged output, checksums, monitoring, transport, or post-completion file lifecycle management. Within a single JVM and a single active manager, `PartitionStep` separates `StepExecution` instances; when duplicate delivery or multiple coordinators are possible, you need the extended ownership mechanisms in the next section.

## 7. Distributed Claim: Preventing Two Workers from Taking the Same File

In local partitioning, the manager and `TaskExecutorPartitionHandler` coordinate partitions inside a single JVM. With remote partitioning over a broker, a request may be redelivered when a worker crashes, an ACK is lost, or the manager times out. **Never assume a request message always reaches exactly one consumer exactly once**.

One approach is storing a **file work registry** outside the Batch schema, tracking state and owner:

| Column | Role |
| --- | --- |
| `job_key` | Fixed business identifier of the run/manifest |
| `file_id` | Logical file/version in the manifest |
| `input_uri` / `content_hash` | Verifies the immutable source |
| `state` | `READY`, `CLAIMED`, `PROCESSED`, `PUBLISHED`, or `QUARANTINED` |
| `owner_id` | Worker/process currently holding the claim |
| `generation` | Monotonically increasing ownership generation number |
| `lease_expires_at` | Lease expiration timestamp according to the store's clock |
| `updated_at` | Used for diagnostics and alerting |

### 7.1. PostgreSQL Claim Store Example

```sql
-- Application table, NOT a standard BATCH_* table.
CREATE TABLE batch_file_work (
    job_key           TEXT NOT NULL,
    file_id           TEXT NOT NULL,
    input_uri         TEXT NOT NULL,
    content_hash      VARCHAR(64) NOT NULL,
    state             TEXT NOT NULL
        CHECK (state IN ('READY', 'CLAIMED',
                        'PROCESSED', 'PUBLISHED', 'QUARANTINED')),
    owner_id          TEXT,
    generation        BIGINT NOT NULL DEFAULT 0,
    lease_expires_at  TIMESTAMPTZ,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (job_key, file_id)
);

CREATE INDEX batch_file_work_claimable_idx
    ON batch_file_work(state, lease_expires_at);
```

When building the manifest, the application inserts exactly one row per file/version for `job_key`; never register two files with different contents under the same `file_id` within a run.

An **atomic claim** in PostgreSQL:

```sql
UPDATE batch_file_work
SET owner_id = :ownerId,
    generation = generation + 1,
    state = 'CLAIMED',
    lease_expires_at = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND file_id = :fileId
  AND (
      state = 'READY'
      OR (state = 'CLAIMED'
          AND lease_expires_at < CURRENT_TIMESTAMP)
  )
RETURNING generation, input_uri, content_hash;
```

How it works:

1. Only **one** transaction can succeed under the update predicate when contending for the same row at a time.
2. A worker starts processing only if a row is returned, and records `generation`.
3. If no row is returned, the work unit is held by another owner, already finished, or no longer claimable: do not process it speculatively.
4. The worker verifies that the input URI/version/hash matches the manifest before reading.
5. An expired lease **does not kill** the old worker; it merely allows the coordinator to **consider** transferring ownership according to policy.

**This illustrates PostgreSQL mechanics**, not a complete production failover protocol. You still need liveness checks, multi-coordinator claim control, transaction handling, retries, and fencing at the target resource.

### 7.2. Lease Renewal and Rejecting Stale Owner Heartbeats

```sql
UPDATE batch_file_work
SET lease_expires_at = CURRENT_TIMESTAMP + INTERVAL '90 seconds',
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND file_id = :fileId
  AND owner_id = :ownerId
  AND generation = :generation
  AND state = 'CLAIMED'
  AND lease_expires_at >= CURRENT_TIMESTAMP;
```

If `rowsAffected=0`, the worker **must no longer consider itself the file owner**. The system must transition to a controlled ownership-loss path, block further side effects, and emit an alert.

### 7.3. Fencing: An Expired Lease Can Still Leave a Zombie Worker

```mermaid
sequenceDiagram
    participant M as Coordinator
    participant A as Worker A, gen=4
    participant L as Claim store
    participant B as Worker B, gen=5
    participant D as Business DB / output
    M->>A: Assign file F
    A->>L: Claim F, generation=4
    Note over A,L: Network connection to claim store lost
    M->>L: Lease gen=4 expired
    M->>B: Reassign F
    B->>L: Claim F, generation=5
    A->>D: Attempt write from old owner
    D-->>A: Must reject when fencing is applied
    B->>D: Write with generation=5
```

**Warning:** `generation` in the claim store is **only a token**; by itself it does not stop worker A from writing to the DB or a file. For real fencing:

- Every critical write path must **verify the active generation** at the destination or via an equivalent atomic guard.
- If the business DB and claim store share the same DB, transactions can serialize the ownership row with business writes; benchmark concurrency and locking in your implementation.
- When writing to object storage or APIs without fencing support, use idempotency, conditional writes/version checks, or confirm the old owner has stopped before failing over.
- Responses/notifications from an older attempt must never overwrite results from a newer generation.

**Never rely solely on a UUID attempt token** to decide which owner is newer: UUIDs distinguish attempts but carry no generation ordering.

### 7.4. Marking a File Processed

Once the worker finishes, a conditional update transitions `CLAIMED` to `PROCESSED`:

```sql
UPDATE batch_file_work
SET state = 'PROCESSED',
    lease_expires_at = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE job_key = :jobKey
  AND file_id = :fileId
  AND owner_id = :ownerId
  AND generation = :generation
  AND state = 'CLAIMED';
```

Mark a file processed only when expected row counts, business data, and checkpoints align. If the business writer commits to a different DB than the claim update, the two states **can diverge on crash**; reconciliation and idempotency are required. `PROCESSED` also does not automatically mean the data has been **published** to end consumers.

## 8. Output Ownership: Never Let Multiple Workers Write to the Same File

`FlatFileItemWriter` supports state/restart, yet is **not thread-safe when shared across threads**. Even if each worker has its own instance, two instances pointing to **the same file path** risk truncation, interleaved writes, broken headers/footers, and file corruption.

Recommended layout:

```text
JobInstance: 2026-11-26/orders-import

Worker partition0:
    staging/orders-import/partition0/attempt-4.csv.tmp

Worker partition1:
    staging/orders-import/partition1/attempt-2.csv.tmp

Worker partition2:
    staging/orders-import/partition2/attempt-1.csv.tmp

Manager / finalizer:
    verify all partitions COMPLETED
    verify checksums and business counts
    publish manifest or combined result
```

**Separate three concepts**:

- `partitionName` identifies the logical unit of work.
- `attempt/generation` identifies a specific worker attempt writing a temporary file.
- `finalOutputKey` identifies the published result and must never point to a file currently open by a writer.

### 8.1. Generating Context-Scoped Output Names

```java
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemWriter;
import org.springframework.batch.item.file.builder.FlatFileItemWriterBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;

@Bean
@StepScope
FlatFileItemWriter<OrderRow> partitionOutputWriter(
        @Value("#{stepExecutionContext['outputPath']}") String outputPath) {

    return new FlatFileItemWriterBuilder<OrderRow>()
        .name("partitionOutputWriter")
        .resource(new FileSystemResource(outputPath))
        .encoding("UTF-8")
        .lineAggregator(row ->
            row.orderId() + "," + row.amount())
        .saveState(true)
        .shouldDeleteIfEmpty(true)
        .build();
}
```

This is an **alternative to the JDBC writer** in section 6 when the job needs to produce files; do not combine both writers simultaneously without a clear transaction/side-effect plan.

`outputPath` must be generated by a **trusted manifest/partition assignment**; never concatenate paths supplied directly in input data if there is any risk of path traversal (`../`), symlinks, overwriting files outside staging, or collisions across partitions.

**File writer restart warning:** `saveState(true)` and `FlatFileItemWriter` restartability work properly only when the resource, writer name, checkpoint, and file lifecycle match. Do not blindly enable `append(true)` or `shouldDeleteIfExists(true)` to "fix" errors without testing mid-chunk crashes. Writing a fresh temp file per new attempt versus resuming an old attempt's file are **two different strategies**; if you include a new generation in the filename, decide consistently whether to rebuild the whole file or copy and resume from the checkpoint.

### 8.2. Publishing Files: Conditional Atomic Rename

On certain filesystems, renaming/moving **within the same filesystem** can provide near-atomic semantics or support `ATOMIC_MOVE`. However:

- Never assume every filesystem or network share supports `ATOMIC_MOVE`.
- An atomic rename protects only the **filename**; by itself it does not prove data was flushed/fsynced and durable across power loss.
- When high durability is required, consider fsyncing the file and directory according to OS/filesystem capabilities, then verify.
- Moving across two different filesystems may execute as copy-then-delete, which is not atomic.
- Readers must not see the `final` file until the worker has closed it, verified the checksum, and the manager approves publishing.

Java example checking atomic move support:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

void publishSameFilesystem(Path staged, Path finalPath)
        throws java.io.IOException {
    // Only call after staged file is closed, verified, and approved for publishing.
    Files.move(
        staged,
        finalPath,
        StandardCopyOption.ATOMIC_MOVE
    );
}
```

If the filesystem does not support it, `Files.move` throws `AtomicMoveNotSupportedException`. Never silently fall back to non-atomic copy/move if consumers assume "file presence means complete data." Instead, publish via a manifest/ready marker or move outputs to storage that honors the required contract.

### 8.3. Object Storage: Staging + Manifest/Pointer Instead of Assuming Rename

For S3-compatible or object storage:

1. Workers upload to an **isolated staging key**, ideally immutable per attempt.
2. Verify upload completion, size, and checksum/version ID per provider capabilities.
3. The manager selects only **successful attempts** in the proper state.
4. Publish a **versioned manifest** or update a pointer/index using conditional writes if the provider supports them.
5. Consumers read only the keys listed in the published manifest.
6. Clean up old staging objects per retention rules after the restart/audit window closes.

Never treat "rename object" as a POSIX atomic file operation. With multiple output objects, **publishing a manifest** is clearer and easier to audit than treating a batch of uploads as a single transaction.

## 9. Restart: What Did the Previous File Owner Do Before Crashing?

### 9.1. Crash Mid-File Read

Suppose a worker reads file A with 10,000 records at chunk size 500; the first 10 chunks have committed, and chunk 11 is writing:

```mermaid
sequenceDiagram
    participant W as File worker
    participant R as FlatFileItemReader
    participant DB as Business DB
    participant JR as JobRepository
    W->>R: read() file A (records 1..500)
    W->>DB: write chunk 1
    W->>JR: ItemStream checkpoint / StepExecution
    W->>DB: commit transaction
    Note over W: Multiple chunks processed
    W->>R: read() chunk 11
    W->>DB: write uncommitted records
    Note over W: Process crashes
    W-xJR: fails to write final status
    Note over JR,DB: Restart from last valid saved checkpoint
```

If metadata and business writes share **a single appropriate transaction**, the uncommitted transaction normally rolls back along with the chunk's checkpoint. On restart, the reader resumes from the last saved state and replays the uncommitted chunk.

If metadata and the business database use **two independent transaction managers**, a failure window exists: data may commit while the checkpoint is not saved. On replay, the writer must be idempotent. With file output or HTTP POSTs, side effects usually do not participate in a shared JDBC transaction, making deduplication even more critical.

### 9.2. Crash Matrix Around File Ownership

| Failure point | What is uncertain? | Safe action |
| --- | --- | --- |
| File scanned before READY | Is the producer still writing? | Do not dispatch; require reliable markers/manifests |
| Worker claimed but never opened file | Was the request actually received? | Check owner, lease, process, and broker |
| Worker read half the file then crashed | Where did checkpoints and committed output stop? | Recover from context; verify file/version |
| Worker committed DB then crashed before reply | Did the manager observe success? | Reconcile DB and repository; do not blindly resend |
| Worker lost heartbeat while still alive | Might the old owner keep writing? | Apply fencing or verify termination before failover |
| Worker wrote temp file then crashed before closing | Temp file may lack footer/flush | Do not publish; inspect and resume or rebuild |
| Worker `COMPLETED` but publish failed | Is staging intact? | Retry **idempotent publish**; do not reprocess input needlessly |
| Manager crashed while remote workers kept running | Old workers may have continued committing | Verify ownership/`StepExecution` before new dispatch |
| File overwritten at same URI between restarts | Checkpoint corresponds to old contents | Refuse resume; use immutable versions/snapshots |

**Never arbitrarily edit `BATCH_STEP_EXECUTION.STATUS` or `VERSION` via raw SQL to force a restart**. Before applying version-appropriate administrative recovery, verify the old process can no longer cause side effects and reconcile metadata with target data.

### 9.3. Partition Names and File Versions Must Remain Stable

A `JobInstance` is identified by job name and identifying `JobParameters`. When restarting the same `JobInstance`:

- Use the **exact same `manifestId`/version** and partition names.
- Restore each partition with the **same `fileId`, URI/version, and format**.
- Partitions already `COMPLETED` are skipped by default; failed/incomplete ones are reconsidered for re-execution.
- Never change `gridSize` or grouping logic so that `partition3` points to a new file while an old checkpoint exists.
- When an old worker remains `STARTED` after a crash, perform controlled metadata recovery before issuing a valid restart.

**Process restart is not Batch restart.** Restarting a container only starts a new JVM; it does not automatically select the right `JobInstance` and resume each `StepExecution`.

## 10. One Oversized File: Range Splitting Means Ownership Splitting

"One file per partition" creates *stragglers* if one file is 200 GB while others are 100 MB. You can split a single file into multiple data regions, provided you determine **record boundaries**.

### 10.1. The Unit of Ownership Is Now a Range, Not the Whole File

```text
File: events-2026-11-26.log (immutable)

partition0 -> bytes [0, 128 MiB)          -> adjusted record boundaries
partition1 -> bytes [128 MiB, 256 MiB)    -> adjusted record boundaries
partition2 -> bytes [256 MiB, 384 MiB)    -> adjusted record boundaries
partition3 -> bytes [384 MiB, end)        -> adjusted record boundaries
```

If `partition1` starts at byte 128 MiB in the middle of a CSV line, parsing directly from that offset produces a corrupted or dropped record. You must:

- Seek to the byte offset and **find the start of the next valid record**.
- Define a **half-open** rule `[start,end)` so two partitions never process the same record.
- Let only the preceding partition process a record that begins inside its region under a consistent rule.
- Handle BOMs, CRLF, multi-byte UTF-8 characters, line endings, and headers.
- Guard against CSV fields with **newlines inside quotes**: searching for `\\n` alone is insufficient to locate record boundaries.
- For standard `gzip` or non-seekable/non-splittable compression formats, arbitrary byte splitting is generally infeasible; consider upstream splitting, staged decompression, or a splittable format.

**Default `FlatFileItemReader` does not provide a safe byte-range splitting algorithm for arbitrary CSVs**. If you need a range-based reader, build and test a reader that seeks and parses the format accurately, implements `ItemStream`, and checkpoints on record boundaries.

### 10.2. When Should You Not Split Inside a File?

- CSVs with quoted multiline fields where boundaries cannot be detected without full parsing.
- Files still being appended to by a producer without an immutable snapshot/version.
- Compressed files that do not support independent splitting.
- Records whose processing depends on prior records' state or global ordering.
- Data with summary footers/trailers requiring whole-file validation.

In those cases, a simpler and more reliable solution is usually **splitting upstream into multiple manifested files** or using an intermediate staging/schema rather than forcing random-access concurrency.

## 11. MultiResourceItemReader, MultiResourcePartitioner, and File Ownership

Spring Batch offers several options for reading multiple files:

| Option | How it works | Key consideration |
| --- | --- | --- |
| `MultiResourceItemReader` | One step reads multiple resources sequentially | Does not create a separate worker `StepExecution` per file |
| `MultiResourcePartitioner` | Creates partition contexts from multiple resources | Must keep resource list and naming stable for restarts |
| Custom `Partitioner` from manifest | Assigns specific files/groups/ranges with explicit contexts | Application owns snapshots, naming, and validation |
| Remote chunking | Manager reads files and ships item chunks to workers | Reader/file ownership stays on the manager; workers do not own source files |
| Remote partitioning | Dispatches `StepExecution` with file URI/manifest to workers | Workers must access the exact file version; requires duplicate/timeout policies |

With 20,000 tiny files, **one file per `StepExecution`** can flood `JobRepository` with metadata relative to useful work. You can group them—say 50–200 files per partition—provided each group is **frozen** in a snapshot, ordered deterministically, and checkpointed well enough to track **which file and line** it is on. Recording only the last filename without an offset can cause heavy duplicate processing on crash.

Do not switch to remote chunking just to "give workers ownership of individual files": in standard remote chunking, **the manager reads the files**, while workers own chunk messages and business processing rather than the input files.

## 12. Storage and Path Do Not Equal Ownership

### 12.1. Local Filesystem

Pros: fast sequential reads, efficient seek/rename, minimal network dependency. Cons: a file path on the manager **does not necessarily exist** on another worker JVM.

If a remote worker receives `file:/data/input/001.csv`, ensure either:

- The same file is mounted at the exact same path on the worker, **or**
- A mechanism transfers the file to worker-local staging and verifies its checksum, **or**
- A shared URI via an appropriate service/object store is used.

### 12.2. Shared Filesystem/NFS

All workers can see the same path, yet shared access does not stop workers from colliding. Check cache consistency, lock/rename semantics, open file limits, network throughput, and mount failures. In particular, never rely solely on NFS file locks as distributed leases for business side effects.

### 12.3. Object Storage

Input identity should bind bucket/key with version/checksum. Workers read via an appropriate client with bounded timeouts and retries. Never assume:

- An object key is written only once.
- An ETag is always the SHA-256 of the file.
- Rename/copy has filesystem-like atomic semantics.
- An in-progress multipart upload is ready for consumers to read as expected.

If auditing is required, record the reliable version ID and checksum per provider/upload contract and verify them before processing.

### 12.4. Paths Must Be Validated

Never allow producers to instruct workers to open `file:/etc/...` or write `../../results/xxx`. Enforce prefix/bucket allowlists, path normalization, environment-appropriate symlink/race checks, least privilege, and size/format limits to prevent path traversal, zip bombs, or malicious payloads.

## 13. Thread Safety and File Worker Resources

### 13.1. @StepScope Is Scoped to StepExecution

A `@StepScope FlatFileItemReader` in partitioning creates a dedicated target instance for **each worker `StepExecution`**, not for **each arbitrary thread**. If you enable multi-threaded chunks inside the same worker step, multiple chunk threads will still access the same reader and checkpoint. `FlatFileItemReader` and `FlatFileItemWriter` must not be assumed thread-safe.

Accordingly, a more restart-friendly model is **multiple independent partitions**, each sequentially processing its own file/range, rather than multiple threads contending over one reader/file writer.

### 13.2. Pools and I/O Resources

| Resource | Risk when adding workers | Metric to measure |
| --- | --- | --- |
| Open file descriptors | Exceeding OS/JVM limits | Open handles, "too many open files" errors |
| Disk throughput/IOPS | Heavy random reads slow the entire job | Read bandwidth, IOPS, queue depth |
| Shared filesystem | NFS/SMB saturation | Latency, throughput, server load |
| Object storage/API | Rate limits, 429/503, request cost | Request rate, retries, P95/P99 latency |
| Heap memory | Large chunks, many reader buffers | Heap, GC, OOM |
| JobRepository | Many `StepExecution` rows and checkpoints | DB commit latency, metadata rows, pool pending |
| Target database | Lock/index/transaction contention | Commit latency, deadlocks, connection wait |
| Staging storage | Temp volume runs out of space | Used/free space, stale temp files |

With 16 workers, each opening one input file and one output file, the baseline is roughly 32 handles just for those two file sets—not counting logs, libraries, sockets, connection pools, and other resources. This is only an illustration, **not a fixed formula** for OS open-file limits.

## 14. Measuring Performance: Good Ownership Still Needs Load Balancing

When each worker processes an independent file, total manager runtime is typically governed by the **slowest file/partition** plus scheduling waves when workers are fewer than partitions.

\[
T_{\text{job}} \gtrsim \max(T_1,\ldots,T_P) + T_{\text{dispatch/aggregate}}
\]

This expression captures an **intuitive lower bound** when partitions run in parallel; with 800 files and only 16 workers, total runtime also depends on multi-wave scheduling, backlog, and I/O contention.

### Skewed Data Example

| File | Size | Processing time |
| --- | ---: | ---: |
| `file_A.csv` | 120 MB | 30 seconds |
| `file_B.csv` | 150 MB | 35 seconds |
| `file_C.csv` | 8 GB | 22 minutes |
| `file_D.csv` | 100 MB | 25 seconds |

Running four workers will not finish the job in 35 seconds if `file_C` ties up one worker for 22 minutes. Potential remedies:

- Classify large/small files from the manifest and prioritize dispatching large files early.
- Group tiny files to reduce metadata overhead.
- Split **only splittable file formats** into safe regions.
- Add workers only when I/O, DB, and repository still have headroom.
- If a single massive file is the bottleneck, consider changing the upstream format rather than pointlessly raising `gridSize`.

### Metrics to Track

| Metric | Source | Question answered |
| --- | --- | --- |
| Files READY/CLAIMED/PROCESSED/PUBLISHED | Manifest/claim store | How much backlog remains? |
| Duplicate claims, lease renew failures | Claim store | Is there contention or a zombie owner? |
| File size and per-partition duration | Manifest/JobRepository | Is there size skew? |
| Rows/s, bytes/s, and parse error count | Reader/worker | Is the bottleneck parsing or I/O? |
| Chunk commit/rollback/retry count | `StepExecution` | Is work progressing or hitting a retry storm? |
| Open handles, disk/NFS/object latency | OS/storage | Is the filesystem saturated? |
| Queue age, redelivery, DLQ | Remote middleware | Are workers keeping up and ACKing properly? |
| Staging bytes, orphan temp file age | Output storage | Are temp files leaking without cleanup? |
| Business keys/checksum/manifest completeness | Reconciliation | Is the output complete and accurate? |

Never measure only "files processed": a 10 KB file and a 10 GB file do not cost the same. Combine bytes, rows, error counts, and per-partition durations.

## 15. Observability via JobRepository and the Manifest

### 15.1. Querying Worker StepExecutions

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

In partitioning, a job execution typically contains a **manager step** and workers such as `ownedFileWorker:file_001`, `ownedFileWorker:file_002`. The manager may aggregate worker counters; **do not sum manager counts with worker counts** or you will double-count.

`LAST_UPDATED` records the last time metadata was saved—it is **not a fixed-interval mandatory heartbeat**. A worker reading/writing a long chunk may not update metadata while actively running.

### 15.2. Combining the Claim Store with Metadata

```sql
-- PostgreSQL illustration: mapping file_id to step name
-- must be managed by the application; do not blindly infer it from SQL.
SELECT
    job_key, file_id, state,
    owner_id, generation,
    lease_expires_at, updated_at
FROM batch_file_work
WHERE job_key = :jobKey
ORDER BY file_id;
```

No default column in `BATCH_STEP_EXECUTION` automatically maps to an application `file_id`. For accurate dashboard joins, store `partitionName`/`fileId` in your registry or read contexts via the `JobExplorer` API instead of parsing step names with unguaranteed conventions.

### 15.3. Runbook When a File Has an Unclear Owner

1. Identify `jobKey/manifestId`, `fileId`, version/hash, `partitionName`, and `StepExecutionId`.
2. Check whether the file is READY, CLAIMED, PROCESSED, or PUBLISHED; are there incomplete earlier attempts?
3. Inspect the actual owner process/JVM/container and broker request/reply queues.
4. Read `JobRepository`: status, checkpoint, and read/write/commit/rollback counts.
5. Inspect temp output/target DB: committed rows, checksums, and business key counts.
6. If a lease expired without fencing the previous owner, **do not reassign unconditionally**.
7. If the input URI's contents changed, **do not resume with the old checkpoint**; handle via the snapshot/version workflow.
8. Restart the same `JobInstance` only after metadata is in a restartable state, the old owner can no longer conflict, and the writer enforces deduplication.
9. Once all partitions are `COMPLETED` and reconciliation passes, the finalizer publishes output.
10. Clean up staging according to audited retention rules and record an audit trail.

**Never delete input files immediately when one worker reports `COMPLETED`**. Restarts, reconciliation, audits, or other unfinished partitions may still depend on them; retention must be decided at the workflow level.

## 16. Common Pitfalls

| Misconception | Why it is dangerous | Correct approach |
| --- | --- | --- |
| "Having all workers scan the directory auto-balances load." | Workers may read the same file | Manifest + partition assignment/claim |
| "A file only needs one reader thread, no owner needed." | Two JVMs can still read duplicates | Assign ownership by `fileId`/version/`jobKey` |
| "`gridSize(8)` means exactly eight files/workers." | Partitioner decides map entries; executor decides concurrency | Inspect partition map and thread pool |
| "`@StepScope` gives every chunk thread its own reader." | Scoped per `StepExecution` | One reader per partition, or handle thread safety |
| "Renaming a file after a worker opens it is always safe." | FS semantics and checkpoints may diverge | Immutable inputs, explicit lifecycle |
| "S3 rename is atomic like POSIX." | Usually copy/delete, not an atomic rename transaction | Staging + versioned manifest |
| "File locks are enough for exactly-once DB writes." | File locks do not cover DB transactions | Claims/fencing + business idempotency |
| "Expired lease means the old worker is dead." | Zombie workers can still commit | Fencing or verified termination |
| "A UUID token stops the old owner on its own." | No ordering or destination check | Monotonic generation and fenced writes |
| "`FlatFileItemWriter` is thread-safe across multiple instances." | Multiple instances on the same path still collide | Dedicated output path per partition/attempt |
| "`saveState(true)` is enough to restart even if the file changes." | Checkpoints no longer match old contents | Immutable URI/version/hash/snapshot |
| "Counting newlines splits any large CSV." | Quoted multiline fields, UTF-8, CRLF | Parser/range-aware reader or upstream split |
| "DB committed and reply lost means unprocessed." | Output may already be committed | Reconciliation + idempotency |
| "Delete input as soon as a worker is `COMPLETED`." | Audit/restart/reconciliation may still need it | Job-level retention and finalization |
| "Sum manager `READ_COUNT` with worker `READ_COUNT`." | Manager metadata may aggregate worker counts | Pick a single properly scoped count source |

## 17. Hands-On Exercise: 1,200 CSV Files, 12 Workers

**Scenario:** Every night the system receives 1,200 CSV files from 15 partners, ranging from 20 KB to 5 GB. Three worker JVMs each run four partitions concurrently. Some workers may crash or lose broker connectivity. You must ingest data without duplicates, recover from failures, and publish results only when all files are valid.

Steps:

1. **Manifest:** build a list of READY files by `businessDate`, recording `fileId`, URI/version, size, checksum, format, and `partitionName`. Store `manifestId` in identifying job parameters or context per design.
2. **Assignment:** create one file/partition for medium-sized files; benchmark metadata overhead for 1,200 `StepExecution` rows. For tiny files, design a fixed grouped manifest.
3. **Reader:** use a `@StepScope` `FlatFileItemReader` reading from the URI in `ExecutionContext` with checkpointing enabled. Guarantee input files are immutable.
4. **Writer:** write to PostgreSQL with a unique business key/file version constraint and an explicit UPSERT/validation strategy.
5. **Ownership:** use the `batch_file_work` table with atomic claims and lease renewals keyed by owner/generation; abort processing if claiming fails.
6. **Mid-chunk crash:** kill one worker JVM after several chunks have committed. Reconcile `JobRepository`/input version/target DB before restarting.
7. **Redelivery:** intentionally redeliver the same `StepExecutionRequest` after the old worker already committed. Test idempotency and dual-owner write hazards.
8. **Lost heartbeat:** stop a worker from renewing its lease while it keeps writing to the DB; verify whether your fencing design or investigation workflow blocks the zombie writer.
9. **File output:** replace the DB writer with a per-partition temp output file; test restarting after a crash before file close and verify footers/size/checksum.
10. **Publish:** only after every partition is `COMPLETED` and business reconciliation passes, generate a versioned output manifest; never assume object storage rename is atomic.
11. **Large file:** split a 100-million-row file by byte offset; write tests guarding against lost or duplicated records at boundaries. Repeat with quoted multiline CSVs to observe the limits of newline splitting.
12. **Tuning:** compare 4, 8, 12, and 24 workers across bytes/s, rows/s, open FDs, disk/network throughput, DB waits, repository latency, and straggler duration.
13. **Runbook:** document procedures for stuck claim locks, lost worker replies, mutated inputs, orphaned staging files, and publish failures.

### Self-Check Questions

1. How do input ownership, output ownership, and publish ownership differ?
2. Why must a partitioner not rescan the file list in arbitrary order on restart?
3. Are `gridSize`, file count, partition count, and thread count always identical?
4. How does `@StepScope` prevent `FlatFileItemReader` from sharing cursors across workers?
5. Why should multiple workers not write via `FlatFileItemWriter` to the same output path?
6. A file committed to the DB but its reply was lost: what mechanism prevents duplicates on replay?
7. Does an expired lease prove the previous owner is dead? Why is fencing needed?
8. Why does merely storing `generation` in a registry fail to stop an old owner from writing to the DB?
9. When should you use `MultiResourceItemReader` versus file-level partitioning?
10. Why should large arbitrary CSVs not be split using raw byte ranges?
11. When is filesystem atomic move useful, and why does object storage need a manifest/pointer?
12. Which metrics reveal whether the bottleneck is file I/O, `JobRepository`, or the target database?
13. If an input file's contents change while a job is failed, is the saved checkpoint still trustworthy?
14. Why does a single `COMPLETED` partition not prove the entire file set has been published correctly?

## 18. References

- [Spring Batch 5.2 — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — FlatFileItemReader](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-reader.html).
- [Spring Batch 5.2 — FlatFileItemWriter](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/flat-files/file-item-writer.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — Late Binding / Step Scope](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Integration — Messaging Endpoints](https://docs.spring.io/spring-integration/reference/endpoint.html).

**Key takeaway:** Reliable file scaling starts with a **fixed file/version manifest**, **one valid owner per partition or record range**, `@StepScope` readers with isolated checkpoints, and non-overlapping outputs. Spring Batch `PartitionStep` and `JobRepository` manage execution and restarts; when scaling across multiple JVMs and brokers, add claims, fencing on ownership transfer, idempotency, and reconciliation. Publish files/outputs only after all relevant workers complete and real data is verified.
