# Partitioning by File or Object

## 1. The Problem: Each File or Object as a Unit of Work

A Spring Batch pipeline must import 3,000 CSV files from an accounting system every night. If a single reader reads every file sequentially, the job can take hours even while the machine has spare CPU and the database is nowhere near saturation. A natural scaling direction is **file-based partitioning**: assigning one or more files to a partition and letting workers process distinct partitions concurrently.

With object storage such as Amazon S3, Azure Blob Storage, or Google Cloud Storage, the unit can be an **object** identified by bucket/container, key, and version or an immutable content identifier. The model resembles local files, while adding requirements around access permissions, networking, object mutability, and input snapshot management.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this option serves the goal of scaling Spring Batch for large-data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing. Effectiveness must be judged by throughput, resource bottlenecks, thread safety, retry/restart behavior, and **data accuracy**, not merely by worker count.

**Core idea:** a `Partitioner` produces distinct `ExecutionContext`s, each pointing to a **non-overlapping** file/object or group of files/objects. Each worker `StepExecution` reads its exact assigned subset, and the manager aggregates the results.

### Learning Outcomes

After this lesson, you will be able to:

1. Decide when file/object partitioning outperforms a sequential reader or a multi-threaded step.
2. Define the input contract: manifest, object key/version, checksum, size, and ownership.
3. Use `MultiResourcePartitioner` or a custom `Partitioner` together with `@StepScope`/`ExecutionContext`.
4. Distinguish **partition count** from **concurrently executing partitions**.
5. Balance small vs. large files, prevent duplicate processing, and perform safe restarts.
6. Transition from local partitioning to remote partitioning without mistaking a local path for a URI reachable by every worker.

## 2. How Do Files, Objects, and Partitions Differ?

| Concept | Example | Key distinction |
| --- | --- | --- |
| Filesystem file | `/data/invoices/2026-11-26/part-001.csv` | May only be reachable on one host or a shared mount |
| Object storage object | `s3://finance-import/2026-11-26/part-001.csv` | Bucket + key identify a logical location; can be overwritten unless version-locked |
| Object version / immutable identifier | S3 `versionId` or immutable object key | Must be pinned to exact content for restarts |
| Partition | `file-001` with `ExecutionContext` pointing to input | Unit managed by Spring Batch; does not always mean strictly one file |
| Worker `StepExecution` | `fileWorkerStep:file-001` | Dedicated status, counts, and checkpoint for the partition |
| `gridSize` | `gridSize(4)` | Hint for splitting work; **does not automatically equal file count or worker count** |

A single partition can contain **one file**, **one object**, **multiple small files**, or a **byte/record range** of a large file if the format supports safe splitting. Choose the partition unit based on independence, processing cost, and restartability.

### Why Not Always Use Parallel Steps?

All files run through the same `read → process → write` pipeline, differing only in source data. Manually creating one flow and one step per file bloats job configuration and makes adapting to changing file counts awkward. **Partitioning** reuses a single worker step, spawning multiple `StepExecution`s with distinct input contexts.

```mermaid
flowchart TB
    M["Immutable input manifest"] --> P["Partitioner"]
    P --> C1["Context: file/object A"]
    P --> C2["Context: file/object B"]
    P --> C3["Context: file/object C"]
    C1 --> W1["Worker StepExecution A"]
    C2 --> W2["Worker StepExecution B"]
    C3 --> W3["Worker StepExecution C"]
    W1 --> DB[("DB / idempotent output")]
    W2 --> DB
    W3 --> DB
    W1 --> AG["Partition manager / aggregator"]
    W2 --> AG
    W3 --> AG
    AG --> J["Job proceeds when completion criteria are met"]
```

The diagram does not imply three workers run concurrently in every configuration; the executor, `PartitionHandler`, partition count, and infrastructure quotas determine actual concurrency.

## 3. When Should You Choose File/Object Partitioning?

| Workload | Strategy to consider | Reason |
| --- | --- | --- |
| 500 roughly equal-sized files, independent processing | One file → one partition | Easy to list, track, and restart |
| 100,000 tiny files of a few KB each | Group multiple files into one partition | Reduces `StepExecution`/task count and file-open overhead |
| 3 files, each hundreds of GB | Split by range/row group if format allows | One file/partition yields too little concurrency |
| CSV files with quoted fields containing newlines | Avoid arbitrary byte slicing | Easy to slice mid-record and break the parser |
| Standard `.gz` files | One file/partition or convert to splittable format | Conventional gzip streams cannot seek arbitrarily to decompress independently |
| Parquet/ORC with row groups or pre-partitioned data | Consider splitting by valid block/row-group units | Avoids scanning the entire object when the library supports range reads |
| Data consists solely of large DB tables, no independent files | Partition by ID/range/key | File/object partitioning is not the natural split |
| Two datasets with different business logic | Parallel steps/flows | Runs two pipelines with different responsibilities, not partitions of the same worker step |

**Critical requirement:** partitions must **neither omit nor overlap**. For every logical input record, it must be clear which partition owns it, and the writer must handle replays after a worker or manager failure.

## 4. Locking Down Inputs: Don't Just List a Folder and Run

### 4.1. Use an Immutable Manifest

Listing `*.csv` right when workers run can cause two workers to see different file sets if a provider is still uploading or renaming files. It is much safer to create a **run manifest** before partitioning begins.

Illustrative manifest example:

```json
{
  "batchId": "invoice-2026-11-26",
  "manifestVersion": 1,
  "inputs": [
    {
      "partitionId": "file-00001",
      "uri": "file:/data/invoices/2026-11-26/a.csv",
      "sizeBytes": 3120045,
      "sha256": "example-sha256-of-a"
    },
    {
      "partitionId": "file-00002",
      "uri": "file:/data/invoices/2026-11-26/b.csv",
      "sizeBytes": 4120091,
      "sha256": "example-sha256-of-b"
    }
  ]
}
```

The `example-*` checksums are illustrative placeholders only, **not valid digests**. A real manifest must store properly computed and verified checksums or appropriate immutable versions.

Recommended workflow:

1. Producer writes files/objects to a staging prefix and publishes only after upload completes.
2. A preparation step enumerates inputs, validates schema/size/duplicate keys, and fixes a deterministic sort order.
3. Write an immutable manifest with a dedicated ID/version and persist it in durable, access-controlled storage.
4. Pass the **manifest ID/URI** as an identifying `JobParameter`; never stuff thousands of files into `JobParameters`.
5. `Partitioner` reads **the exact same manifest** during initial execution and restarts; never re-scan a mutable folder.
6. Each `ExecutionContext` stores only compact metadata: file path/object key/version, partition ID, and corresponding checkpoints.

**Never alter manifest ordering on restart.** With numbered partition names like `file-00001`, if the first input switches from file A to file B, Spring Batch will apply A's checkpoint to B because the partition name stayed the same. Partition names must remain stably bound to the same unit of work throughout the `JobInstance` lifecycle.

### 4.2. Object Keys and Object Versions

An object at `s3://bucket/key` does not inherently have immutable content. When the source overwrites the same key, a restarted worker could read different data. Therefore:

- When storage supports it, **pin the version ID** or immutable object generation.
- If versioning is unavailable, enforce **immutable keys** and block overwrites via upload policies.
- Record size, trusted checksums, or verification metadata to detect altered inputs.
- Do not assume **ETag equals a full-object SHA-256 or MD5**. For instance, S3 ETags for multipart uploads or certain encryption modes **are not full-object MD5s**.
- If input changes after a partition has committed, **do not silently restart** as though the data were unchanged; fail explicitly and trigger a new `JobInstance` or correction workflow.

With S3, reading a specific version also requires the `GetObjectVersion` permission when using version IDs. With GCS/Azure, use the provider's corresponding generation/version mechanism; never assume all providers share identical field names.

## 5. Partitioning Files with MultiResourcePartitioner

Spring Batch provides `MultiResourcePartitioner`, which takes a `Resource[]` array and creates **one partition per resource**. Each partition gets an `ExecutionContext` containing the filename/location under a key (`fileName` by default); partition identifiers take the form `partition0`, `partition1`, ...

**Commonly misunderstood detail:** `MultiResourcePartitioner.partition(int gridSize)` **ignores `gridSize`**. If you pass 250 resources, it creates 250 partitions even with `gridSize(4)`; **concurrent execution** still depends on `PartitionHandler` and the executor. To bundle 250 files into four groups, you need a custom `Partitioner`.

### 5.1. Configuring the Resource Partitioner

Example for files already staged on a filesystem accessible to workers in **the same JVM/host**:

```java
@Bean("invoiceFilePartitioner")
Partitioner invoiceFilePartitioner(
        @Value("file:/data/invoices/ready/*.csv") Resource[] resources) {

    MultiResourcePartitioner partitioner = new MultiResourcePartitioner();
    partitioner.setResources(resources);
    partitioner.setKeyName("fileName");
    return partitioner;
}
```

This example helps explain the API; **do not rely on dynamic wildcard scanning for production restarts**. In a real system, `Resource[]` should be constructed from a frozen manifest, checked for duplicates, sorted deterministically, and verified unchanged.

### 5.2. @StepScope Reader for a Partition's File

Each worker partition's `ExecutionContext` is bound via SpEL when the worker starts. For a CSV reader, declare `@StepScope` so every `StepExecution` gets its own reader instance:

```java
@Bean("invoiceFileReader")
@StepScope
FlatFileItemReader<Invoice> invoiceFileReader(
        @Value("#{stepExecutionContext['fileName']}") Resource resource) {

    return new FlatFileItemReaderBuilder<Invoice>()
            .name("invoiceFileReader")
            .resource(resource)
            .linesToSkip(1)
            .delimited()
            .names("invoiceId", "amount")
            .fieldSetMapper(fs -> new Invoice(
                    fs.readString("invoiceId"),
                    fs.readBigDecimal("amount")))
            .build();
}
```

This code targets **Spring Batch 5.x and its builder syntax**; imports, the `Invoice` record, and dependencies are omitted. `@StepScope` requires step scope registration (standard Spring Batch/Spring Boot configuration provides this). StepScope is **per StepExecution**, not per `Thread` in a multi-threaded step.

**Verify actual value types:** `MultiResourcePartitioner` stores the filename as a string, and Spring can convert a resource location string into a `Resource` via property conversion. Depending on paths and how `Resource[]` is built, injecting `String fileName` and explicitly creating `FileSystemResource`/`UrlResource` can offer tighter control. Test with real environment URIs, especially across Windows/Linux and filesystem mounts.

A checkpointed stateful reader must properly implement `ItemStream`; `FlatFileItemReader` supports line-count state when configured appropriately. Do not disable `saveState` arbitrarily if restarts must resume from the last committed position.

## 6. Custom Partitioner from a Manifest for Stable Identity

`MultiResourcePartitioner` is convenient, but when dealing with object storage, grouped manifests, business IDs, or version checks, implement a custom `Partitioner`.

**Design pattern:** each manifest entry has a unique, immutable ID; `Partitioner` simply turns each entry into an `ExecutionContext` without reading file contents.

```java
record ManifestFile(String partitionId, String absolutePath) {}

final class FrozenManifestPartitioner implements Partitioner {

    private final List<ManifestFile> files;

    FrozenManifestPartitioner(List<ManifestFile> files) {
        this.files = List.copyOf(files);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (ManifestFile input : files) {
            ExecutionContext context = new ExecutionContext();
            context.putString("inputFile", input.absolutePath());

            if (result.putIfAbsent(input.partitionId(), context) != null) {
                throw new IllegalArgumentException(
                        "Duplicate partition ID: " + input.partitionId());
            }
        }
        return result;
    }
}
```

Here `gridSize` is a framework hint, while **the partitioner itself decides the partition count**. If the manifest has 12 files, the method creates 12 contexts—it cannot split a single file's contents into four just because `gridSize=4`.

In production, the `ManifestFile` list must be loaded from a **verified immutable manifest** (with manifest ID as a `JobParameter`), not hardcoded. IDs such as `file-00001` must stay stable; use IDs assigned when creating the manifest or deterministically derived from object identity. If IDs are derived from hashed keys, prevent collisions and characters that cause issues in step names.

### 6.1. Using the Context Path in a Dedicated Reader

```java
@Bean
@StepScope
FlatFileItemReader<Invoice> invoiceReaderFromManifest(
        @Value("#{stepExecutionContext['inputFile']}") String inputFile) {

    return new FlatFileItemReaderBuilder<Invoice>()
            .name("invoiceReaderFromManifest")
            .resource(new FileSystemResource(inputFile))
            .linesToSkip(1)
            .delimited()
            .names("invoiceId", "amount")
            .fieldSetMapper(fs -> new Invoice(
                    fs.readString("invoiceId"),
                    fs.readBigDecimal("amount")))
            .build();
}
```

**Path scope:** `FileSystemResource` suits local/shared-mount files; it **cannot directly open S3/Azure/GCS URIs**. For object storage, use a supported resource/reader adapter or SDK client, and ensure the reader handles checkpoint/close/seek or reopens against the pinned object version.

### 6.2. Keep Contexts Small

Never place an entire manifest, lists of hundreds of thousands of files, raw credentials, or data payloads inside each `ExecutionContext`. Contexts are persisted in `JobRepository` and subject to serialization and size limits. Store compact references such as `manifestId`, `partitionId`, `objectKey`, `versionId`, `size`, or `offset`. Supply secrets at runtime via an identity/secret provider, never persisted.

## 7. Wiring the Partitioner into a Local Step

The following example uses **Spring Batch 5.x** with `StepBuilder`, `ThreadPoolTaskExecutor`, and a shared worker step. The `@StepScope` reader loads the file from context; the business writer must be declared separately and handle writes idempotently.

### 7.1. Worker Step

```java
@Bean("invoiceFileWorkerStep")
Step invoiceFileWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("invoiceReaderFromManifest")
            ItemReader<Invoice> reader,
        ItemWriter<Invoice> writer) {

    return new StepBuilder("invoiceFileWorkerStep", jobRepository)
            .<Invoice, Invoice>chunk(100, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

Here `chunk(100)` means at most 100 items per chunk—**not** 100 partitions or 100 threads. The writer must use `invoiceId`/`sourceVersion` or an appropriate business key to prevent duplicate writes when a partition retries/restarts. The step-scoped reader isolates the read position per `StepExecution`.

### 7.2. Partition Manager Step

```java
@Bean("filePartitionExecutor")
ThreadPoolTaskExecutor filePartitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("file-partition-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(20);
    return executor;
}

@Bean("invoiceFileManagerStep")
Step invoiceFileManagerStep(
        JobRepository jobRepository,
        @Qualifier("invoiceFileWorkerStep") Step workerStep,
        @Qualifier("invoiceFilePartitioner") Partitioner partitioner,
        @Qualifier("filePartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("invoiceFileManagerStep", jobRepository)
            .partitioner(workerStep.getName(), partitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

This example uses `MultiResourcePartitioner` from section 5 when injecting `invoiceFilePartitioner`, and can switch to `FrozenManifestPartitioner` by swapping the bean. With `MultiResourcePartitioner`, `gridSize=4` **does not limit the number of files/partitions created**. `ThreadPoolTaskExecutor` runs up to four workers **locally** inside one JVM; 20 queued tasks do not mean 20 concurrently running partitions.

**API version note:** `chunk(100, transactionManager)` applies to Spring Batch 5.x. In Spring Batch 6.x, chunk builder signatures and certain infrastructure packages changed (e.g., `chunk(100).transactionManager(transactionManager)`); verify dependencies and documentation before copying code. The `Partitioner → ExecutionContext → worker StepExecution` flow remains unchanged.

### 7.3. How Does One Huge File Differ from Many Small Files?

`MultiResourcePartitioner` creates one partition per resource, so one 40 GB file alongside 99 files of 10 MB can make **a single worker the critical path**. Growing the worker thread pool will not finish the 40 GB file any faster if it remains a single partition. See section 9 on load balancing and safely splitting large files.

## 8. Local Partitioning vs. Remote Partitioning

| Criterion | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Where do workers run? | Threads in a single JVM/application | Separate processes or nodes |
| Dispatch mechanism | `TaskExecutorPartitionHandler` | Middleware/adapters and a remote `PartitionHandler` |
| Local file access | Can use shared local paths on the same host | Other hosts are not guaranteed to see that path |
| Object storage input | Each worker uses an appropriate storage client | Every worker needs endpoints, IAM/credentials, and network access |
| Metadata | `JobRepository` per Spring Batch model | Must design repository permissions and access for remote architecture |
| Recovery | `StepExecution`/checkpoints on the same infrastructure | Adds broker failures, worker timeouts, and correlation |
| Scaling ceiling | CPU/RAM/IOPS of a single JVM/host | Multiple nodes, still bounded by broker, DB, and object storage |

Example of **what not to do**: the manager on host A puts `/tmp/orders-001.csv` into the context, and a worker on host B picks up the partition and tries to open that path. `/tmp` on two machines is not the same file. Valid options:

- Store files on a **shared filesystem** with consistent mount paths and proper permissions.
- Download the file to the worker by **object key + version ID** prior to processing, write to local worker staging, and clean up afterward.
- Stream directly via an SDK/object protocol reader supporting retry/seek/checkpoint per contract.

When moving to remote partitioning, never send a Java `Resource` or an open stream over messages. Send **small, serializable identifiers** and let each worker open the target object under the storage contract. Never place credentials in `ExecutionContext` or messages.

## 9. Load Balancing: File Count Does Not Equal Workload

Suppose 100 files vary widely in size:

| Group | File count | Size per file | Total size |
| --- | ---: | ---: | ---: |
| Small | 80 | 5 MB | 400 MB |
| Medium | 18 | 200 MB | 3,600 MB |
| Large | 2 | 10 GB | 20 GB |
| **Total** | **100** | — | **~24 GB** |

If each file is one partition, most small partitions finish quickly while the two 10 GB files tie up workers for a long time. `gridSize(16)` will not automatically split the two 10 GB files into 16 parts.

### 9.1. Grouping Multiple Small Files into One Partition

With 50,000 tiny files of a few KB each, one partition per file generates excessive `StepExecution`s, transaction metadata, and file open/close overhead. Solution:

1. Sort the manifest by immutable ID.
2. Pack files into groups with roughly equal total bytes or estimated record counts.
3. Have each partition store a **groupId** and manifest URI instead of thousands of paths in `ExecutionContext`.
4. Have the worker process the group in **deterministic** order so checkpoints and restarts remain clean.
5. Pick slightly more groups than workers to allow dynamic balancing without creating so many that metadata becomes the bottleneck.

For example, 50,000 tiny files grouped into 200 groups on an 8-worker executor: **200 partitions** are checkpointed work units, while at most **8 workers** execute concurrently in the pool.

### 9.2. Splitting a Single Large File/Object

Only split a file into multiple partitions when the parser and format explicitly support it. For example:

- **Parquet/ORC:** row groups/stripes are semantically clean split units when supported by the reader library.
- **Simple line-based CSV:** you must determine record boundaries and account for headers, encoding, newlines, and quoted fields containing newlines. **Never** slice at arbitrary byte offsets and call `readLine` without proving valid record boundaries.
- **JSON Lines:** can be split on record boundaries when each line is self-contained; verify encoding and actual formatting.
- **Traditional gzip streams:** do not assume you can seek to an arbitrary byte offset to decompress; split before compression or use a block-splittable format.
- **Large object storage:** HTTP range GET only gives byte ranges; it **does not turn** a byte range into valid record boundaries.

If you must support byte ranges, the context should carry `startOffset`, `endOffsetExclusive`, version, and checksum; the reader must implement skip/align logic without dropping or duplicating boundary records. Test thoroughly with multi-byte Unicode, quoted fields, varied line endings, multipart objects, and the trailing record at EOF.

### 9.3. Estimating by Time Instead of Bytes

Two 100 MB files do not necessarily take equal time: file A does simple CSV parsing while file B calls an external API per row. When historical metrics exist, balance by `estimatedProcessingSeconds` or record count weighted by business cost. Watch for skew by tenant, customer, or region, and avoid piling heavy partitions onto one worker.

## 10. Checkpoints, Retries, and Restarts per Partition

### 10.1. Each Partition Owns Separate State

When `Partitioner` returns entries like `file-00001` and `file-00002`, Spring Batch creates corresponding `StepExecution`s with isolated metadata and `ExecutionContext`s. As workers process checkpointed chunks, reader state updates per step commit/stream semantics.

Example:

```text
JobInstance: nightlyInvoiceImport(manifestId=M-2026-11-26)

fileWorkerStep:file-00001 -> COMPLETED (a.csv)
fileWorkerStep:file-00002 -> FAILED    (b.csv, partially committed)
fileWorkerStep:file-00003 -> COMPLETED (c.csv)

Restarting the same JobInstance:
- Completed partitions generally do not re-run under default behavior.
- Failed partition resumes from its valid checkpoint.
- Manifest files/ordering/versions must match the initial run.
```

Do not assume "no reprocessing needed" solely from a `COMPLETED` flag if business rules demand rebuilding the full snapshot. Behavior also differs with `allowStartIfComplete`, custom restart policies, or launching a new `JobInstance`.

### 10.2. Stateful Readers Do Not Guarantee Exactly-Once

Suppose a worker commits 1,000 invoices and then crashes before updating or acknowledging external non-DB state. Upon restart, some items may be reprocessed. `JobRepository` provides checkpoint persistence, **not end-to-end exactly-once guarantees** across files, APIs, or sinks outside the same transaction.

Recommended practices:

- Use unique keys/upserts at the sink, such as `invoiceId + sourceVersion`.
- Establish clear transaction boundaries in the writer; avoid non-idempotent side effects inside processors.
- Use idempotency keys for HTTP APIs or a transactional outbox for emitting events.
- Reconcile total records against the manifest and business keys, not just `readCount`/`writeCount`.
- Test crashes before/after commit, missing inputs, mutated files, parse failures, and killing workers mid-file.

### 10.3. Risks of Mutating Manifest Content or Order

| Change between runs | Possible consequence | Policy |
| --- | --- | --- |
| Object key overwritten | Reads new data with old checkpoint | Pin version or fail on fingerprint mismatch |
| New file arrives in folder | Partition set differs from first run | Keep manifest immutable; new files belong to the next batch |
| Manifest reordered | `file-00001` points to a different file | Freeze ID mapping, never reorder |
| File deleted | Failed partition cannot restart | Restore exact version or fail loudly |
| Worker restarts with new schema | Parse errors or checkpoint line mismatch | Version schemas/readers; test migrations |
| Two partitions write the same invoiceId | Overwrites/duplicates | Deduplicate by business key or enforce clean ownership |
| Reader `saveState(false)` | Loses fine-grained reader checkpoint | Only use when backed by another idempotent reprocessing strategy |

### 10.4. PartitionNameProvider at Scale

Spring Batch provides `PartitionNameProvider` to supply partition names on restart without re-running an expensive `partition()` computation. If a custom Partitioner implements this interface, returned names **must match** those originally generated by `partition(...)`. It reduces partition recreation overhead in certain scenarios, **without permitting changes to file mappings**.

Even when using this provider, the system must still enforce an **immutable manifest**, preventing new data from slipping into an existing run.

## 11. Thread Safety and Isolation Between Workers

Local partitioning creates multiple `StepExecution`s rather than letting threads race on `read()` of a single shared singleton reader.

| Component | Design approach |
| --- | --- |
| `ItemReader` | `@StepScope`; each StepExecution has its own instance/state/offset |
| `ItemProcessor` | Prefer stateless; if singleton shared bean, must be thread-safe |
| `ItemWriter` | Never share mutable file handles or transaction state; idempotent by key |
| `ExecutionContext` | Per-partition input/checkpoint metadata; never treat as a global concurrent map |
| `DataSource` / clients | Use thread-safe pools and clients; never share a `Connection`/`EntityManager` across workers |
| File output | Each partition writes its own temp file; a merge step publishes after all succeed |
| Object storage client | Each worker accesses its assigned object/version; tokens supplied via identity/secret provider |
| JobRepository | Concurrent metadata updates; size DB pool/capacity for active partitions |

**`@StepScope` is not a general per-thread scope.** It binds beans to `StepExecution`; because each partition gets its own StepExecution, readers hold independent state. If a partition enables a multi-threaded step internally, a step-scoped reader **can still be accessed concurrently by threads within that partition**, depending on Spring Batch version. Never deduce thread safety from an annotation alone.

## 12. Security and Object Storage Access Control

When workers open object URIs, never pass access keys or secrets through `ExecutionContext`, `JobParameters`, or messages. Use runtime identity, IAM/workload identity, or a secret manager with least privilege.

| Component | Least-privilege scope to consider |
| --- | --- |
| Manager manifest discovery | List/read manifest prefix and input metadata per policy |
| Worker | Read only assigned objects/prefixes/versions, plus KMS decrypt if required |
| Writer | Write only to target output bucket/container/table; no wildcard delete |
| Operator | Read logs/metrics and sanitized manifests without sensitive payloads |
| Cleanup service | Delete staging files per retention policy; never reuse broad worker credentials |

Also enforce:

- TLS endpoints and hostname verification.
- Network egress controls, SDK timeouts, retries with backoff, and bounded connection pools.
- Never log full object payloads or signed URLs containing credentials.
- Guard against path traversal when mapping manifest keys/filenames to local staging paths.
- Verify checksums/versions before processing; never trust a file based solely on name.
- Monitor cloud request costs, throttling, and API quotas when scaling workers.

**An object URI is not proof of clean input:** upstream providers can create keys with special characters, Unicode quirks, or duplicate names. Validate the manifest and sanitize how keys map to partition IDs, log paths, and local staging paths.

## 13. Benchmarking: Finding Throughput Ceilings and Reasonable Splits

A job must process **600 GB** of input from object storage within 2 hours. When partitioning by file, performance depends not only on file count, but also object storage bandwidth, CPU parsing, DB writers, connection setup overhead, partition sizing, and runtime skew across partitions.

**The following numbers are purely hypothetical** to illustrate configuration tuning:

| Executor workers | Partitions | Total time | Average throughput | Notes |
| ---: | ---: | ---: | ---: | --- |
| 1 | 120 | 240 minutes | 2.5 GB/min | Baseline |
| 4 | 120 | 78 minutes | ~7.7 GB/min | Clear speedup |
| 8 | 120 | 49 minutes | ~12.2 GB/min | Further improvement |
| 16 | 120 | 47 minutes | ~12.8 GB/min | Approaching DB/network ceiling |
| 32 | 120 | 57 minutes | ~10.5 GB/min | Contention/retries/GC increase |

Even though the illustration shows eight workers performing well, **you cannot copy this number to every infrastructure**. If an unsplittable 200 GB file remains, it will keep one worker busy for a long time and limit overall gains.

### 13.1. Metrics to Collect

- Total `JobExecution` duration, manager step duration, and worker partition step duration.
- **Per-partition** duration, bytes/s, records/s, and unique input ID count.
- `readCount`, `writeCount`, `filterCount`, `skipCount`, and `commitCount` per StepExecution.
- Pool active threads, queue depth, rejections, CPU, and heap/GC.
- DB active/pending connections, write latency, and locks/deadlocks.
- Object GET/HEAD/List latency, request counts, throttling/errors, and network bytes.
- Failed partition count, restart count, checkpoint lag, and duplicate output records.
- **Straggler ratio:** slowest partition / median partition duration.

### 13.2. Evaluation Workflow

1. Run a single-worker baseline with a **fixed manifest** and representative data.
2. Measure per-file duration, build size/duration histograms, and spot outlier giant files.
3. Scale a fixed executor from 2 → 4 → 8; keep inputs and chunk size constant and repeat runs.
4. Test grouping small files, or splitting giant files where the format allows; separate partition-strategy changes from concurrency changes.
5. Watch for timeouts, API/storage throttling, DB locks, and retries; once saturated, stop adding workers.
6. Test killing a worker mid-file and restarting with the same manifest; reconcile checksums and outputs.
7. Pick a configuration that meets the deadline with **headroom** and clean recoverability rather than maxing out threads.

## 14. Case Study: 30,000 Objects Every Night

A retailer receives 30,000 JSON Lines objects nightly, ranging from 50 KB to 10 GB each. Data lives in object storage, and Spring Batch workers run across multiple pods. Creating one partition per object creates massive metadata overhead where most partitions finish instantly while a few giant objects monopolize workers.

**Proposed design:**

1. A preparation step builds an immutable manifest for a `businessBatchId`, recording bucket/key/version/size/checksum.
2. Group ~29,900 small objects by total bytes or estimated duration into, say, 300 groups; one object does not have to equal one partition.
3. For giant objects, split by range only if a record index or parser proves valid JSONL boundaries; otherwise keep one object per partition and revisit upstream file sizing.
4. Each partition context holds `manifestId`, `groupId` or `objectKey`, and `versionId`; workers open objects via SDK using runtime identity.
5. Use remote partitioning if scaling across multiple pods, capping concurrent workers by CPU/DB/network quotas.
6. Writers upsert by business key into output staging keyed by business batch ID; publish only after all partitions complete and reconcile.
7. If a worker dies mid-object, restart using the exact manifest/version and committed checkpoint; fail if the input mutated rather than silently reading a newer version.
8. Monitor per-partition duration, stragglers, disk/network, retries, and unique record counts.

**Expected outcome:** the system utilizes multiple concurrent workers without generating a separate Job/Step per object, keeps secrets out of metadata, and retains clear observability to investigate any failing partition.

## 15. Common Design Mistakes

| Misconception | What to remember instead |
| --- | --- |
| "`gridSize(4)` means there are always only four files/partitions." | `MultiResourcePartitioner` ignores `gridSize`; it creates one partition per resource. |
| "One file = one worker thread." | Partition count and concurrency are separate; executor/handler decide worker concurrency. |
| "All remote workers can read the manager's `/tmp/a.csv`." | Local paths are not automatically shared across hosts/pods. |
| "Restarting just means listing the folder again." | File listings can change; use an immutable manifest and stable partition identities. |
| "Key `s3://bucket/a.csv` always holds the same data." | Keys can be overwritten; pin version IDs or enforce immutable keys. |
| "An S3 ETag is always the full-object MD5." | Multipart uploads and encryption can prevent ETags from being full-object MD5s. |
| "Increasing `gridSize` automatically splits a 10 GB file." | Splitting records/ranges requires a `Partitioner` and reader aware of data boundaries. |
| "CSV files can always be sliced evenly by byte offset." | Quoted newlines, encoding, and record boundaries can drop or duplicate records. |
| "`@StepScope` makes every bean thread-safe." | It only scopes per StepExecution; shared components must still be thread-safe. |
| "A checkpointable reader guarantees exactly-once writes." | Side effects, rollbacks, and replays still require idempotency/transactions. |
| "Putting the whole manifest into `ExecutionContext` is convenient." | Bloats metadata, hurts serialization, and increases sensitive-data exposure. |
| "30,000 small files need 30,000 threads." | Group small files and bound concurrency. |
| "COMPLETED partitions always re-run on restart." | By default, completed partitions are recognized and skipped on restart. |

## 16. Self-Check Questions

**Question 1.** `Resource[]` has 500 files, using `MultiResourcePartitioner` and `gridSize(8)`. How many partitions are created?

*Hint:* Per `MultiResourcePartitioner`'s API, one partition per resource: 500 partitions; `gridSize` is ignored by this implementation. The executor may still run at most eight workers concurrently if capped at eight.

**Question 2.** Why should you not re-scan a folder after a restart to create partitions from the latest files?

*Hint:* The file set, ordering, and contents may have changed, breaking checkpoint mappings or causing duplicates/omissions. Use an immutable manifest and stable identities.

**Question 3.** A local worker reads `FileSystemResource("/tmp/data.csv")` fine. What happens when moving to a remote worker on another pod?

*Hint:* The other pod does not have that file. You need a shared mount, object storage, or a file transfer/download step with proper versioning and permissions.

**Question 4.** Can a 50 GB standard gzip object be split into 50 byte ranges and decompressed independently?

*Hint:* Not by default. Standard gzip streams do not support seeking into arbitrary mid-stream byte offsets; use a splittable format, indexed chunks, or split before compression.

**Question 5.** If a worker commits 1,000 records and crashes before metadata is acknowledged, why can reprocessing cause duplicate writes?

*Hint:* External side effects and checkpoint/ack may not share the same transaction. Writers must be idempotent and backed by unique keys.

**Question 6.** One 40 GB file runs for a long time after 100 files of 10 MB have finished. Will bumping the executor from 8 to 32 threads necessarily help?

*Hint:* No. The large file remains a single partition/critical path; safely split that file or optimize its format/processing instead of merely adding threads.

## 17. Pre-Production Checklist

- [ ] Partition unit (file, object, group, or record range) chosen based on measurements.
- [ ] Immutable manifest, stable partition identifiers, and object version/checksum or immutable keys in place.
- [ ] Zero file/object overlap across partitions; entire dataset fully covered.
- [ ] `ExecutionContext` is compact, serializable, and free of secrets, long-lived signed URLs, or payloads.
- [ ] `@StepScope` reader receives exact inputs; writer enforces transactions/idempotency.
- [ ] `PartitionHandler`/executor bounded, with clear understanding of `gridSize` vs. generated partition count.
- [ ] Local/remote workers can genuinely access their URIs/inputs without relying on manager-local paths.
- [ ] Object storage IAM, TLS, checksum/ETag/version checks, and retries are verified.
- [ ] Large and small files have balancing policies; never byte-slice without verified record boundaries.
- [ ] Measured per-partition duration, throughput, CPU/DB/network/GC, and storage throttling.
- [ ] Tested failure/restart with the same manifest and detection of mutated inputs.
- [ ] Input-to-output reconciliation by business key and clear skip/filter accounting.
- [ ] Runbook covers stragglers, missing files, schema mismatches, bad checksums, and dead-letters if required by remote transport.
- [ ] Scale out across multiple nodes only after local scaling reveals true limits and observability is solid.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): partitioning SPI, `Partitioner`, `TaskExecutorPartitionHandler`, and context binding.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Java partitioned step configuration and local execution.
- [Spring Batch — MultiResourcePartitioner API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html): creates one partition per resource; `gridSize` is ignored.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and `stepExecutionContext`.
- [Spring Batch — Restarting a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoint/`ItemStream` and restart behavior.
- [Amazon S3 — Checking Object Integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html): checksums and cases where ETag is not a full-object MD5.
- [Amazon S3 — Object Versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html): locking object content by version.

**Key takeaway:** File/object partitioning works well when each partition is clearly defined, immutable throughout the `JobInstance`, and independently processable and recoverable. File count, `gridSize`, and worker count are three distinct quantities. Choose partition units based on workload and record boundaries, use manifests + versions for safe restarts, cap concurrency according to CPU/DB/storage capacity, and always reconcile data after failures.
