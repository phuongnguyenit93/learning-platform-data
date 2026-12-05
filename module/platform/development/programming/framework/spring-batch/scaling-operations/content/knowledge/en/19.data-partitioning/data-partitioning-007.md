# Size-Balanced Data Partitioning

## 1. Why Does Size Balancing Matter?

A Spring Batch job must read 1,000 files to load data into a warehouse. If each file becomes a partition, 1 MB files finish in seconds while one 100 GB file holds a worker for hours. Even after all other workers sit idle, **the job still has to wait on the slowest partition**. Raising threads from 8 to 32 does not magically split a 100 GB file into 32 tasks.

**Size-balanced data partitioning** builds **logical partitions with roughly equal estimated work**, rather than simply splitting into equal counts of files, tenants, ID spans, or physical partitions.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this strategy scales large-data workloads via partitioning while preserving thread safety, retry/restart semantics, and operability. The focus is on **balancing actual work**, not merely making every group have identical byte counts.

> **Partitions of equal size do not necessarily run at equal speed.** Processing cost also depends on record counts, file format, compression, SQL, APIs, data skew, and per-source bandwidth.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish data size, record count, **estimated cost**, and actual completion time.
2. Choose how to group small files, split giant files, or split ID ranges without dropping or duplicating records.
3. Apply the **Largest Processing Time first (LPT)** algorithm across independent files.
4. Write a `Partitioner` backed by a **frozen manifest**, combined with `ExecutionContext` and `@StepScope`.
5. Decouple **generated partition count** from **`PartitionHandler` concurrency**.
6. Measure skew, stragglers, bottlenecks, and validate retries/restarts before going to production.

## 2. Three Distinct Quantities: Data, Work Partitions, and Concurrency

| Quantity | Example | Meaning |
| --- | --- | --- |
| **Data size** | 300 GB, 40,000,000 records | Total source data volume to process |
| **Work partition** | `group-0003` containing 12 files | A unit of Spring Batch management, state, and restart |
| **Concurrency** | Pool of 4 workers | Number of partition tasks that can actually execute concurrently in the executor |

For example, 400 files are packed into **20 groups**; the manager creates 20 `StepExecution`s, while a `ThreadPoolTaskExecutor` with `core=max=4` runs **at most 4 worker threads** for tasks in that pool. Twenty partitions do not mean 20 threads, and `gridSize(4)` does not force a custom `Partitioner` to produce exactly four groups.

In the Spring Batch partitioning model:

```mermaid
flowchart TB
    I["Data sources and size/cost stats"] --> S["Load-balancing planner"]
    S --> MF[("Frozen manifest: groups + members")]
    MF --> P["Partitioner"]
    P --> C1["ExecutionContext group-0000"]
    P --> C2["ExecutionContext group-0001"]
    P --> C3["ExecutionContext group-0002"]
    C1 --> W1["Worker StepExecution"]
    C2 --> W2["Worker StepExecution"]
    C3 --> W3["Worker StepExecution"]
    W1 --> R[("Idempotent sink")]
    W2 --> R
    W3 --> R
    W1 --> A["Partition manager aggregates"]
    W2 --> A
    W3 --> A
```

**Separate two distinct phases:**

- **Planning:** measure size/cost, compute groupings, persist the manifest **once**, and verify completeness.
- **Execution/restart:** `Partitioner` loads **that exact manifest** and passes contexts to workers; never rebalance against fresh listings on every startup.

This boundary keeps performance tuning from breaking restartability.

## 3. Which Metric Should "Balanced" Be Based On?

Do not start by dividing `totalBytes / N` before measuring where time is actually spent.

| Criterion | When it fits | Limitations |
| --- | --- | --- |
| **Byte size** | File copies, object reads, parsing whose cost scales roughly linearly with bytes | Compression and record counts skew actual cost |
| **Record count** | Processor performs near-constant work per item | Record size or external API cost can vary |
| **ID/time range** | Indexed database tables with fairly uniform key distribution | Equal ID spans do not guarantee equal row counts |
| **Estimated processing time** | Historical metrics exist for bytes/s, rows/s, and API latency | Forecasts have error; must calibrate after batches |
| **Hot keys/tenants** | Specific groups carry exceptionally heavy load | Must preserve ordering and isolation; hard to merge arbitrarily |
| **File/object count** | Small files of nearly uniform size | One large file destroys overall balance |

A reference estimation model:

```text
estimatedSeconds =
    fixedOpenCostSeconds
  + uncompressedBytes / measuredParseBytesPerSecond
  + estimatedRecords * measuredProcessingSecondsPerRecord
  + estimatedExternalCalls * expectedCallSeconds
```

This model is strictly **an approximation for ranking work**, not a Spring Batch formula or exact forecast. If a processor batches API calls, cost is non-linear in record count; if HTTP latency fluctuates over time, factor in P95, historical numbers, and headroom when planning.

### 3.1. Compressed Data Distorts Size Metrics

Two 1 GB files can behave completely differently:

- Uncompressed 1 GB CSV: 1 GB read from disk and parsed directly.
- 1 GB GZIP file: after decompression it may expand to 8 GB, demanding far more CPU parsing and holding far more records.
- 1 GB Parquet file: column pruning and predicate pushdown may read only a small fraction of columns/row groups.

When `uncompressedBytes` and `recordCount` metadata are available, include them in the estimate. **Never estimate uncompressed size from compressed file size using one universal multiplier across all sources.**

### 3.2. The Balancing Target Is Completion Time

Given N independent workers and each task having expected duration `t_i`, the theoretical lower bound (ignoring overhead and contention) is:

```text
lowerBound >= max(
    sum of estimatedSeconds across all tasks / N,
    estimatedSeconds of the largest indivisible task
)
```

No grouping algorithm can finish an **indivisible** 40-minute task in 10 minutes merely by leaving extra workers idle.

## 4. Example: Balancing 12 Files into Four Groups

Suppose 12 independent files have sizes (in GB):

```text
19, 18, 17, 16, 12, 11, 10, 9, 8, 7, 6, 5
Total = 138 GB; four workers => ideal average 34.5 GB/worker.
```

A **Largest Processing Time first (LPT)** grouping approach:

1. Sort files by estimated size **descending**.
2. Initialize four empty groups.
3. For each file, assign it to the group with the **smallest current total size**.
4. Break ties by lower group ID so the output is **deterministic**.
5. Persist the assignment in the manifest and keep it identical across all restarts.

| Group | Files (GB) | Total |
| --- | --- | ---: |
| `group-0000` | 19 + 9 + 8 | 36 GB |
| `group-0001` | 18 + 10 + 7 | 35 GB |
| `group-0002` | 17 + 11 + 6 | 34 GB |
| `group-0003` | 16 + 12 + 5 | 33 GB |
| **Total** | **12 files, no duplicates** | **138 GB** |

The heaviest group is 36 GB and the lightest is 33 GB. If runtime scales roughly with bytes and workers have equal capacity, this skew is far more acceptable than naive random assignment.

**LPT is a heuristic, not a guaranteed global optimum.** It balances many known-size items quickly. Still compare against a simple baseline on real data, especially when tasks share a common I/O bottleneck.

### 4.1. When One File Is Way Too Large

With four workers and files:

```text
40, 22, 16, 12, 8, 6, 4, 2, 1, 1 (GB)
Total 112 GB, average 28 GB/worker.
```

**No group can be lighter than 40 GB** if the 40 GB file must sit inside a single partition. Thus the lower bound is 40 GB, not 28 GB. To shrink the critical path, you must:

- Split the 40 GB file along **valid record boundaries**, if the format allows.
- Optimize the parser, overhead, and I/O of the huge file itself.
- Convert to a format with row groups, blocks, or splittable shards upstream.
- Or accept it as a straggler and size the SLA accordingly.

Never arbitrarily split `byteOffset`s on CSVs with quoted newlines or standard GZIP streams: you risk dropping/duplicating rows, breaking encoding, and corrupting checkpoints.

## 5. Preparing an Immutable Manifest Before Partitioning

A `Partitioner` receives `gridSize` and returns a `Map<String, ExecutionContext>`. However, **re-running the balancing algorithm on restart** could mutate `group-0002` from files A/B/C into D/E/F if sizes, file counts, or scan order changed.

### 5.1. Sample Manifest

```json
{
  "businessBatchId": "ingest-2026-11-26",
  "manifestId": "size-balanced-v1",
  "algorithmVersion": "LPT-1",
  "groups": [
    {
      "groupId": "group-0000",
      "estimatedBytes": 38654705664,
      "inputs": [
        {"sourceId": "source-a", "path": "/data/ready/a.csv", "sizeBytes": 20401094656},
        {"sourceId": "source-b", "path": "/data/ready/b.csv", "sizeBytes": 18253611008}
      ]
    },
    {
      "groupId": "group-0001",
      "estimatedBytes": 30064771072,
      "inputs": [
        {"sourceId": "source-c", "path": "/data/ready/c.csv", "sizeBytes": 30064771072}
      ]
    }
  ]
}
```

Numbers in this JSON **only illustrate structure**, not the 12-file table from the previous section. To prevent inconsistent metadata, a real manifest builder must verify `estimatedBytes` equals the sum of entry sizes and matches actual sizes/versions.

A production manifest should store at minimum:

- `manifestId`, `businessBatchId`, **`algorithmVersion`**, and input snapshot version.
- `groupId`, list of `sourceId`s, immutable input URIs/identifiers, and deterministic read order.
- Sizes, trusted checksums or object versions/generations; optionally record counts and estimated cost.
- **No-duplicate / no-omission invariant:** every input appears exactly once across the batch's groups.
- Parser/schema version and failure policy for missing or altered files.
- Secure storage location, access controls, and retention covering all `JobInstance`s still eligible to restart.

**Never dump the entire manifest into each partition's `ExecutionContext`.** Contexts are persisted in `JobRepository`, where huge payloads hurt serialization and bloat metadata. Contexts only need `manifestId`, `groupId`, and a few small scalars.

### 5.2. When to Freeze the Manifest?

A sound lifecycle:

```mermaid
flowchart TB
    D["Discover completed file/object uploads"] --> V["Validate schema, size, unique IDs"]
    V --> E["Estimate processing cost"]
    E --> L["LPT/grouping planner"]
    L --> A["Audit: no duplicates, no omissions, group load"]
    A --> F[("Persist immutable manifest")]
    F --> P["JobInstance with identifying manifestId"]
    P --> S["Partitioner reads only frozen groups"]
    S --> W["Workers process and checkpoint"]
    W --> R["Restart reuses original manifest"]
```

**If new inputs continue arriving:** new files belong to a new manifest/batch, or require a formal versioning/snapshot mechanism. Never re-scan a folder to "pick up missing files" while restarting the same `JobInstance`; doing so invalidates checkpoint semantics.

### 5.3. Object Storage Sources

An `s3://bucket/key` object can be overwritten. If the source changes between restarts, line- or byte-based checkpoints point into different data. Pin the object version ID (when supported) or enforce immutable keys; verify checksums/sizes before reading. In S3, an ETag **is not always a full-object MD5** (e.g., multipart uploads), so never treat it as an integrity checksum without accounting for upload mode and server-side encryption.

For remote workers, manager-local paths such as `C:\data\file.csv` **do not exist on another worker pod**. You need a shared filesystem or an object-store reader with appropriate credentials and versions.

## 6. Java: Deterministic LPT Algorithm

The code below performs **planning only**. It creates no `StepExecution`s and must run **before freezing the manifest**. Inputs are independent files with stable IDs, allowlisted paths, and verified byte sizes. Each group is returned in deterministic order.

```java
record InputFile(String sourceId, String path, long sizeBytes) {}

record FileGroup(
        String groupId,
        List<InputFile> files,
        long estimatedBytes) {}

final class SizeBalancedPlanner {

    static List<FileGroup> plan(List<InputFile> input, int requestedGroups) {
        if (requestedGroups <= 0) {
            throw new IllegalArgumentException("requestedGroups must be > 0");
        }
        if (input.isEmpty()) {
            return List.of();
        }

        Set<String> seen = new HashSet<>();
        for (InputFile file : input) {
            if (file.sourceId() == null || file.sourceId().isBlank()
                    || file.path() == null || file.path().isBlank()
                    || file.sizeBytes() < 0
                    || !seen.add(file.sourceId())) {
                throw new IllegalArgumentException("Invalid or duplicate input");
            }
        }

        List<InputFile> ordered = new ArrayList<>(input);
        ordered.sort(
            Comparator.comparingLong(InputFile::sizeBytes).reversed()
                      .thenComparing(InputFile::sourceId));

        int groupCount = Math.min(requestedGroups, ordered.size());
        List<List<InputFile>> bins = new ArrayList<>();
        long[] loads = new long[groupCount];

        for (int i = 0; i < groupCount; i++) {
            bins.add(new ArrayList<>());
        }

        for (InputFile file : ordered) {
            int target = 0;
            for (int i = 1; i < groupCount; i++) {
                if (loads[i] < loads[target]) {
                    target = i;
                }
            }
            bins.get(target).add(file);
            loads[target] = Math.addExact(loads[target], file.sizeBytes());
        }

        List<FileGroup> result = new ArrayList<>();
        for (int i = 0; i < groupCount; i++) {
            result.add(new FileGroup(
                String.format(Locale.ROOT, "group-%04d", i),
                List.copyOf(bins.get(i)),
                loads[i]));
        }
        return List.copyOf(result);
    }
}
```

**Strengths of this example:**

- Files are sorted by size descending, with ties broken by `sourceId` so filesystem listing order has zero effect.
- When two groups have equal total size, the loop picks the lower group index; re-planning identical inputs/version yields identical results.
- `Math.addExact` catches `long` overflow instead of silently wrapping to negative byte totals.
- Each input goes into exactly one bin; duplicate IDs are rejected.

**Limitations to keep in mind:**

1. The code does **not** persist manifests, read files, validate path permissions, or guarantee inputs will not mutate after planning.
2. Group load uses `sizeBytes`, ignoring record count/CPU/API cost. You can swap weights to precomputed **`estimatedMillis`**, provided you version the algorithm and stats.
3. Never re-run `plan(...)` with a different `requestedGroups` for **an existing `JobInstance` that already has checkpoints**.
4. For huge counts, sorting takes `O(F log F)` for F files; this is planning cost and should never sit in a worker's hot path.
5. Never use `sourceId`s containing sensitive data or unvalidated client paths as log/partition names.

### 6.1. Verify Outputs Before Saving the Manifest

After planning, verify:

```text
1. Total source IDs across groups = total source IDs in input.
2. Each source ID appears exactly once.
3. Sum of estimatedBytes(groups) = sum of sizeBytes(input).
4. Group IDs are unique and non-empty.
5. Every group has at least one input (unless the initial input is empty).
6. No input points to an object version/path outside the approved set.
```

If any file is unreadable or its size no longer matches, **fail preflight before the Job starts**; never proceed with an "approximately good enough" manifest when complete business data is required.

## 7. Building a Partitioner from Frozen Groups

Do not let `Partitioner.partition(gridSize)` re-scan the source, recompute LPT, and alter groupings during a job restart. Separate responsibilities cleanly:

- **Planner:** runs LPT and saves an immutable manifest.
- **Partitioner:** reads the **frozen `FileGroup`s** and creates compact `ExecutionContext`s.
- **Worker:** uses `manifestId + groupId` to open the exact snapshotted resources.

```java
final class FrozenFileGroupPartitioner implements Partitioner {

    private final String manifestId;
    private final List<FileGroup> frozenGroups;

    FrozenFileGroupPartitioner(
            String manifestId,
            List<FileGroup> frozenGroups) {
        this.manifestId = manifestId;
        this.frozenGroups = List.copyOf(frozenGroups);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> contexts = new LinkedHashMap<>();

        for (FileGroup group : frozenGroups) {
            ExecutionContext context = new ExecutionContext();
            context.putString("manifestId", manifestId);
            context.putString("groupId", group.groupId());
            context.putLong("estimatedBytes", group.estimatedBytes());

            if (contexts.putIfAbsent(group.groupId(), context) != null) {
                throw new IllegalStateException(
                    "Duplicate group ID: " + group.groupId());
            }
        }
        return contexts;
    }
}
```

If the manifest has 20 groups, this implementation creates **20 partition contexts**, even when `gridSize=4`. `gridSize` is an SPI hint that only takes effect if an implementation chooses to use it; it is not a hard resource cap.

**Do not treat `estimatedBytes` as an identity key:** file sizes can change if a source mutates. `manifestId` and `groupId` identify **the exact input set**. On restart, `COMPLETED` worker `StepExecution`s normally do not re-run, while `FAILED` partitions resume from checkpoints; altering group membership meanwhile can drop or duplicate data.

### 7.1. PartitionNameProvider: Optimization for Certain Cases

Spring Batch supports `PartitionNameProvider` to supply just partition names on restart, avoiding expensive context reconstruction. If implemented, returned names **must match** the keys of `partition(...)` exactly. It does not allow generating a new grouping and reusing old names.

### 7.2. Bounding Very Large Partition Counts

With 100,000 files, the planner can pack them into 64 or 256 groups instead of 100,000 individual `StepExecution`s. Balance among:

- **Groups too large:** a failure near the end of a group prolongs recovery and hides stragglers.
- **Groups too small:** metadata, reader-open, transaction, and dispatch overhead mount.
- **Too many groups relative to the pool:** queues can overflow if the handler submits all at once; choose a `PartitionHandler`/admission strategy with bounded dispatch.

Do not blindly set `queueCapacity` to 100,000 as a fix. Queues hold waiting tasks—they do not add processing capacity.

## 8. @StepScope: Worker Reads the Exact Group of Data

An `ExecutionContext` carrying `manifestId` and `groupId` must resolve to the exact file list when the worker starts. The example below applies only to **local/shared-mount filesystems**; for S3/Azure/GCS, use a resource/reader adapter supporting those URIs.

### 8.1. Manifest Retrieval Interface

This is an application contract **you implement yourself** (backed by an access-controlled database/object store), not a built-in Spring Batch interface:

```java
interface FrozenManifestStore {
    // Returns exact files for the group from the verified immutable manifest.
    // The list order must remain stable across restarts.
    List<InputFile> filesFor(String manifestId, String groupId);
}

record InvoiceRow(String invoiceId, BigDecimal amount) {}
```

### 8.2. Group-Based MultiResourceItemReader

```java
@Bean("balancedGroupReader")
@StepScope
MultiResourceItemReader<InvoiceRow> balancedGroupReader(
        FrozenManifestStore store,
        @Value("#{stepExecutionContext['manifestId']}") String manifestId,
        @Value("#{stepExecutionContext['groupId']}") String groupId) {

    List<InputFile> entries = store.filesFor(manifestId, groupId);
    if (entries.isEmpty()) {
        throw new IllegalStateException("Empty frozen file group");
    }

    Resource[] resources = entries.stream()
            .map(file -> new FileSystemResource(file.path()))
            .toArray(Resource[]::new);

    FlatFileItemReader<InvoiceRow> delegate =
            new FlatFileItemReaderBuilder<InvoiceRow>()
                    .name("invoiceCsvDelegate")
                    .linesToSkip(1)
                    .delimited()
                    .names("invoiceId", "amount")
                    .fieldSetMapper(fs -> new InvoiceRow(
                            fs.readString("invoiceId"),
                            fs.readBigDecimal("amount")))
                    .build();

    MultiResourceItemReader<InvoiceRow> reader =
            new MultiResourceItemReader<>();
    reader.setName("balancedGroupReader");
    reader.setResources(resources);
    reader.setDelegate(delegate);
    reader.setComparator(Comparator.comparing(Resource::getDescription));
    reader.setSaveState(true);
    return reader;
}
```

This Java example uses standard Spring Batch 5.x APIs; imports and infrastructure beans are omitted. `FileSystemResource` is for local/shared-mount files and does **not** natively open cloud object URIs. For object storage, use a dedicated SDK/`Resource` and proper checkpointing.

**Points to verify in integration tests:**

1. `store.filesFor(...)` reads the immutable manifest, returns the exact group, and never takes paths from untrusted requests.
2. Every file still exists and matches its **checksum/version/size**; otherwise fail loudly instead of reading wrong data.
3. `MultiResourceItemReader` requires stable resource ordering for saving and restoring checkpoints; the example's comparator uses `Resource::getDescription`, which must provide a **stable total order**. If two `Resource`s could share a description, derive a unique key from the manifest and sort deterministically.
4. The reader saves state via `setSaveState(true)`; if underlying data mutates, saved state is no longer enough for accurate restarts.
5. `@StepScope` creates a bean **per `StepExecution`**, isolating readers/cursors across partitions. Singleton processors/writers still need thread-safety checks if shared across partitions.
6. If every file has a header line, confirm `linesToSkip(1)` works cleanly in the delegate as the reader transitions across resources; test multi-file groups, empty files, and headerless files.

### 8.3. Do Not Group Files in a Way That Loses Source Provenance

Within a multi-file group, when the same `invoiceId` appears in two sources, it could be a duplicate error, a valid separate record, or a newer version. Define the business key explicitly.

If the writer is idempotent on `invoiceId`, ensure IDs are genuinely unique within that scope. Otherwise, use a composite key such as `sourceSystem + sourceRecordId + sourceVersion` or apply an agreed deduplication policy. Never assume one file always runs before another when file ordering is tuned for throughput.

## 9. Wiring into a Local Partitioned Step

A Spring Batch **5.x** local partitioning example consisting of a worker step, a bounded executor, and a manager step. The application supplies `FrozenManifestStore`, `Partitioner`, and `ItemWriter` beans.

### 9.1. Worker Step

```java
@Bean("balancedFileWorkerStep")
Step balancedFileWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("balancedGroupReader")
            ItemStreamReader<InvoiceRow> reader,
        ItemWriter<InvoiceRow> writer) {

    return new StepBuilder("balancedFileWorkerStep", jobRepository)
            .<InvoiceRow, InvoiceRow>chunk(100, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

`chunk(100)` is the chunk size, not partition count or thread count. The writer should use transactions, unique constraints/UPSERT, and business-level idempotency; `JobRepository` manages checkpoints yet **does not guarantee exactly-once for external API/file side effects**.

### 9.2. Bounded Executor

```java
@Bean("sizeBalancedExecutor")
ThreadPoolTaskExecutor sizeBalancedExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setThreadNamePrefix("size-balanced-");
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(16);
    return executor;
}
```

If the planner produces 20 groups and the executor has four workers, at most **four worker tasks run concurrently in this pool** with 16 tasks queued. In practice, submission timing and the partition handler determine whether the queue fills or rejects tasks.

Never enable `CallerRunsPolicy` if you strictly enforce a cap of four **concurrent business partition tasks**: when the pool fills, the submitting thread executes the task itself outside the worker pool, pushing actual concurrency above expectations.

### 9.3. Manager Step

```java
@Bean("balancedFileManagerStep")
Step balancedFileManagerStep(
        JobRepository repository,
        @Qualifier("balancedFileWorkerStep") Step worker,
        @Qualifier("sizeBalancedPartitioner") Partitioner partitioner,
        @Qualifier("sizeBalancedExecutor") TaskExecutor executor) {

    return new StepBuilder("balancedFileManagerStep", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

This example uses Spring Batch 5.x `chunk(size, transactionManager)` syntax. In Spring Batch 6.x, chunk builder APIs changed to `chunk(size).transactionManager(transactionManager)`; check your dependencies before copying code. The concepts of partition manager/worker, `ExecutionContext`, and late binding remain identical.

**Important note:** `.gridSize(4)` will not trim 20 frozen groups down to four partitions because `FrozenFileGroupPartitioner` intentionally ignores that parameter. To change group counts, **run a fresh planning pass for a new business batch** or select another frozen manifest before the job starts; never alter the mapping during a restart.

### 9.4. What If There Are Too Many Partitions?

A handler/executor can submit many `StepExecution`s nearly simultaneously. With a small queue, `TaskRejectedException` can fire before all partitions are processed. Therefore:

- Choose group counts with **dispatch capacity** in mind.
- Verify the actual semantics of `PartitionHandler` and `gridSize` in your framework version.
- Use grouping, bounded dispatch, or a tested custom handler when partition counts are huge.
- Never silently discard tasks or configure an unbounded queue just to "make the job stop throwing errors."

## 10. Balancing Small Files, Large Files, and Special Formats

### 10.1. Very Many Small Files

50,000 files of 20 KB total only ~1 GB, yet one partition per file lets metadata and open/close I/O dominate total runtime.

**Solution:** pack small files into groups accounting for **both total size and file-open cost**. A simple heuristic:

```text
weight(file) =
    estimatedReadSeconds
  + estimatedParseSeconds
  + fixedFileOpenSeconds
```

LPT weighted this way usually beats pure byte balancing when `fileOpenSeconds` is significant. When a group holds many small files, the reader must checkpoint **current file + position inside the file**, not merely an aggregate item count without guaranteed file order.

### 10.2. One Extremely Large File

Byte-range splitting can work for **formats with well-defined block/record boundaries**:

| Format | Splittability | What must be verified |
| --- | --- | --- |
| Plain text, one record per line, no quoted newlines | Can split by line offset with an index and proper boundary handling | Multi-byte UTF-8, CRLF, first/last lines |
| CSV with multiline quoted fields | Cannot slice at arbitrary bytes | Must detect **CSV record** boundaries, not raw `newline`s |
| JSON Lines | Can split on newlines when each line is an independent JSON object | Encoding and record boundaries |
| Standard GZIP | Cannot seek arbitrarily and decompress mid-stream | Needs block/index/splittable compression or pre-compression splitting |
| Parquet/ORC | Has row groups/stripes when supported by the reader | Predicate pushdown, column/row-group semantics |
| Database table | Can split by ID/time/keyset | Non-overlapping ranges, snapshots, indexes, row density |

If an object must be split into multiple ranges, store `objectVersion`, `startOffsetInclusive`, `endOffsetExclusive`, or record-group IDs in the context. The reader must handle boundaries precisely and checkpoint within each range. **HTTP Range GET only returns a byte slice—it never guarantees that byte starts a record.**

### 10.3. Data with Ordering Dependencies

A pipeline computing running account balances cannot scatter transactions of the same account across arbitrary groups just to equalize byte sizes. When later items depend on earlier ones, partition by **a key that guarantees independence** (e.g., account) and preserve ordering within each key. Byte balance is **a secondary goal behind correctness**, never allowed to alter business results.

## 11. Retries/Restarts When a Group Contains Multiple Sources

### 11.1. Partition Identity Must Be Stable

Example first run:

```text
JobInstance: invoiceImport(manifestId=size-balanced-v1)

balancedFileWorkerStep:group-0000  COMPLETED
balancedFileWorkerStep:group-0001  FAILED
balancedFileWorkerStep:group-0002  COMPLETED
balancedFileWorkerStep:group-0003  COMPLETED
```

When restarting the same `JobInstance`, Spring Batch normally **does not re-run** already-`COMPLETED` partitions by default, while the failed partition re-executes per its checkpoint/recovery logic. If on restart `group-0001` suddenly holds a different set of files because the planner re-ran, the checkpoint applies to **the wrong file**, causing duplicate reads or omissions.

**Do not do:** `new SizeBalancedPlanner(...).plan(listDirectoryNow(), gridSize)` directly inside `partition(...)` for a `JobInstance` with prior history.

**Do:** `manifestStore.load(manifestId)` returning the exact frozen groups, verifying checksums/versions before opening each resource.

### 11.2. Transactions Do Not Span an Entire Group

With a chunk-oriented worker:

- Earlier chunks have already committed.
- A later chunk may fail mid-way through the third file.
- An operator restarts the group; previously committed files are not automatically rolled back.
- If the writer calls external non-DB APIs, side effects may have happened even before checkpoint metadata updated.

Therefore ensure:

1. **`ItemStream` checkpointing** suited for multi-file/multi-record readers.
2. **Business keys/idempotency** in the writer; scoped unique constraints or UPSERTs.
3. **Frozen sources:** identical file bytes, order, and schema on restart.
4. **Bounded retries** distinguishing transient vs. permanent errors; never endlessly retry a corrupt file.
5. **Reconciliation:** source ID sets, per-file record counts, unique output counts, and business control sums.

### 11.3. Large Groups Cut Metadata Overhead but Widen Recovery Blast Radius

If a group holds 100 files and the reader checkpoints cleanly, a failure can resume near the active file/line. Still, **never assume** every reader, transformer, and external side effect supports fine-grained safe checkpointing. Without granular checkpoints, replaying a huge group wastes time and raises duplicate risks.

Hence "equal bytes" alone cannot dictate granularity: factor in **maximum recovery time** when a group fails, not just steady-state runtime.

## 12. Thread Safety, Backpressure, and Resource Limits

A local partitioned step opens multiple readers/writers across different workers. Even balanced groups still share source/target CPU, disk, and connections.

| Resource | Saturation signals | Response |
| --- | --- | --- |
| CPU | Cores near 100%, climbing GC | Optimize parser/processor, reduce workers, or add real CPU |
| Disk/object storage | Flat throughput, 429/503s, maxed IOPS | Lower concurrency, throttle requests, tune caching/formats |
| DB | Pending connections, lock waits, deadlocks | Reduce workers, tune SQL, batch writes, scale capacity appropriately |
| Heap | Large queues/backlogs, high allocation rate | Bound queues, stream cleanly, cap item buffers |
| Network | Saturated bandwidth, rising timeouts | Allocate bandwidth, shed load, pace retries |
| `JobRepository` | Excessive metadata/`StepExecution` churn | Group small files, reduce partitions, or tune repository |
| Downstream API | 429/rate limits, rising p95 | Per-API quotas/semaphores/rate limiters, backoff |

**`@StepScope` does not make every shared bean thread-safe.** Per-partition stateful readers are safe; singleton processors with mutable fields or writers sharing a `Connection` can still race. Transactions are thread-bound, and HTTP side effects do not roll back alongside DB transactions.

### 12.1. Multiple Pods or Child Executors

A pool with `max=4` only caps four worker threads **in one pool instance**. Across 5 independent pods with identical pools, total active tasks can reach 20. If each worker opens an internal async executor, active HTTP calls/JDBC connections climb even higher. Enforce quotas on shared resources if cluster-wide caps are required.

### 12.2. Group Sizing Is Not a Substitute for Backpressure

A 30 GB group and a 31 GB group can still overwhelm an external API if both workers fire unthrottled requests. Balancing handles **work distribution**, whereas backpressure handles **intake and consumption capacity**. Production systems need both.

## 13. Measuring Skew and Finding the Sweet Spot

### 13.1. Key Metrics

- `estimated_bytes_per_group` and `actual_bytes_per_group`.
- `estimated_seconds_per_group` and `actual_seconds_per_group`.
- `partition_duration_seconds`, `readCount`, `writeCount`, `skipCount`, `commitCount`.
- `worker_active_count`, queue depth, rejections, and idle time.
- `source_read_bytes_per_second`, DB write latency, and API p95/p99.
- Files per group, resource-open overhead, and GC/heap behavior.
- **Straggler duration:** the final partition finishing long after other workers go idle.
- Correctness: unique input IDs processed, unique output keys, and business sums/checksums.

These metric names are **illustrative suggestions**, not out-of-the-box Spring Batch/Micrometer metric names.

### 13.2. Two Ways to Measure Skew

```text
Size skew ratio =
    max(estimatedBytesPerGroup) / mean(estimatedBytesPerGroup)

Runtime skew ratio =
    max(actualDurationPerGroup) / median(actualDurationPerGroup)
```

Within a given batch, ratios closer to 1 indicate better balance, though **no universal threshold exists**. If median duration is 0 or empty groups exist, redefine the metric to avoid division by zero. When a job has many short groups and one long group, inspect the critical path and worker idle time together.

**Avoid over-optimizing size skew** when runtime skew is already low and database/I/O is the true bottleneck. When all workers hit a shared DB ceiling, prettier byte splits rarely speed up the job.

### 13.3. Illustrative Benchmark

Suppose a job imports **240 GB** of data using the same source snapshot and infrastructure. Numbers below are **purely hypothetical examples**:

| Strategy | Workers | Group count | Runtime | Throughput |
| --- | ---: | ---: | ---: | ---: |
| Single sequential reader | 1 | 1 | 240 minutes | 1.00 GB/min |
| One file/partition, size skew | 4 | 120 | 112 minutes | 2.14 GB/min |
| LPT by bytes | 4 | 16 | 78 minutes | 3.08 GB/min |
| LPT by estimated time | 4 | 16 | 71 minutes | 3.38 GB/min |
| LPT by estimated time | 8 | 24 | 52 minutes | 4.62 GB/min |
| LPT by estimated time | 16 | 48 | 55 minutes | 4.36 GB/min |

This table does not prove one algorithm always wins: changing both the algorithm and group count alters **two variables at once**. In real benchmarks, isolate one variable at a time, repeat runs, and keep the environment consistent. Sixteen workers can easily run slower than eight due to DB/disk/API contention.

### 13.4. Repeatable Measurement Process

1. Freeze the input manifest; validate sizes, record counts, and business control totals.
2. Run a baseline and measure per-file durations (or a representative sample).
3. Using the same worker count, compare **by file count**, **by bytes**, and **by estimated processing time**.
4. Hold group count constant between two algorithms when comparing algorithms.
5. Sweep 2–4–8 workers with a fixed algorithm to locate resource ceilings.
6. Plot `estimatedSize → actualDuration`; if correlation is weak, refine the cost model.
7. Inject mid-group errors, worker crashes, corrupt files, missing objects, restarts, and side-effect replays.
8. Pick the setting that meets SLA with headroom and acceptable RTO—not merely the fastest single-run time.

## 14. Local vs. Remote Partitioning at Large Data Scale

| Criterion | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Worker execution | Single JVM via `TaskExecutorPartitionHandler` | Multiple processes/nodes over transport/integration |
| Grouping | From frozen manifest | Must also use frozen manifest |
| Local file access | Can use shared mounts | Manager paths are not guaranteed on workers |
| Resource scaling | Host CPU/RAM/DB | Adds pods/nodes, network, broker, and quotas |
| Restart | Per-group `StepExecution`/checkpoint | Adds delivery failures, worker timeouts, and correlation |
| Security | Filesystem ACLs, least-privilege JDBC | Per-worker identity, TLS, broker ACLs, object permissions |
| Cost | Fewer operational components | Transport/coordination overhead |

**Never adopt remote partitioning simply because "data is big."** If the bottleneck is a single DB hitting IOPS/lock limits, adding worker nodes can slow the source down further. When local CPU/RAM is exhausted while the source supports concurrent reads and the sink has headroom, remote partitioning can deliver real gains.

A remote worker must never receive credentials, tokens, or short-lived signed URLs via `ExecutionContext` persisted in `JobRepository`. Pass `manifestId/groupId`, and let workers resolve details and identity through platform security mechanisms.

## 15. Case Study: Importing 80,000 Data Objects

A data team ingests **80,000 objects** nightly from object storage. Most objects are under 1 MB while several reach multiple GB; total volume is ~1.5 TB. Their initial design created one `StepExecution` per object on an 8-worker pool:

- Metadata exploded with entries, constantly opening/closing objects.
- A few large objects ran for a long time while most workers sat idle.
- When operators restarted, fresh directory listings included new objects, causing numbered partition names to bind to different files.
- Occasional DB writer timeouts drove up retries.

**Improved design:**

1. During preflight, include only fully uploaded objects; capture versions/generations/checksums.
2. Collect `sizeBytes`, estimated uncompressed bytes, record counts, and historical processing rates.
3. Build an immutable manifest keyed by `businessBatchId` with around **64 groups** as a test starting point—not treating 64 as a fixed magic number.
4. Run LPT by estimated processing time, while capping max files per group so no group accumulates excessive open/close operations.
5. Split giant objects along row groups/record boundaries only where supported by the reader; never slice bytes arbitrarily.
6. `FrozenFileGroupPartitioner` passes only `manifestId/groupId`; each worker processes its fixed list in frozen order.
7. Bound the thread pool and total concurrent object requests; monitor storage throttling, DB connections, and CPU.
8. Writer uses business keys/unique constraints to handle crash replays; stage outputs by batch ID and publish after reconciliation.
9. Track runtime skew and the 5–10 slowest groups; refine the cost model for **the next batch**, never regrouping an actively restarting batch.
10. Benchmark 8/12/16 workers on identical datasets, then select the level meeting SLA with headroom.

If an object no longer matches its pinned version when a worker restarts, fail safely and report source mutation; **never silently read a newer version** to finish an old partition.

## 16. Common Mistakes

| Misconception | Accurate fact to remember |
| --- | --- |
| "Equal file counts per partition mean equal load." | A 100 GB file is nothing like a 1 MB file. |
| "Equal bytes mean equal runtime." | Record counts, compression, API/CPU, and I/O can differ drastically. |
| "LPT guarantees the optimal solution in every case." | LPT is a heuristic; benchmark and measure actual outcomes. |
| "Adding threads automatically splits a huge file." | No; giant files must be split on valid record/block boundaries. |
| "`gridSize(4)` forces `Partitioner` to emit four groups." | No; custom partitioners can return a different group count. |
| "Re-listing the latest files on restart is more accurate." | It can shift partition mappings and corrupt checkpoints. |
| "Keeping group IDs the same while changing members is fine." | No; the old `StepExecution` no longer matches the same unit of work. |
| "An object key and ETag always identify immutable bytes." | Keys can be overwritten; ETag is not always a full-object checksum. |
| "`@StepScope` makes all beans thread-safe." | It scopes per `StepExecution`; shared singletons must still be thread-safe. |
| "A longer queue increases active workers." | Queues hold waiting tasks; they do not raise concurrency. |
| "Writer UPSERT gives end-to-end exactly-once." | API, broker, and file side effects still require idempotency/reconciliation. |
| "Only average group runtime matters." | Watch stragglers and when the final partition completes. |
| "Remote partitioning is always faster." | Shared bottlenecks and transport overhead can make it slower. |
| "Rebalancing groups during a restart is optimal." | Changing groupings breaks checkpoint linkage and drops/duplicates data. |

## 17. Self-Check Questions

**Question 1.** With 12 files in section 4 and four workers, why does LPT place the 19 GB file first and repeatedly pick the lightest group?

*Hint:* Huge items are hardest to fit later; assigning each next-largest file to the group with the smallest current sum minimizes load imbalance heuristically.

**Question 2.** One file is 40 GB out of 112 GB total across four workers. What is the lowest possible size-load of the heaviest group if the file cannot be split?

*Hint:* At least 40 GB, because that file is indivisible—even though the global average is 28 GB.

**Question 3.** Why must a new source object arriving before a restart not be added automatically to the same `JobInstance`'s manifest?

*Hint:* It alters the input set and can shift mappings/checkpoints; new objects require a new batch or an explicit, intentionally designed ingestion strategy.

**Question 4.** One group holds 20 small files, and another holds a single 20 GB gzip file. Do both 20 GB compressed groups represent equal work?

*Hint:* No; gzip can decompress into far more bytes, with different record counts, CPU, and I/O. Estimate cost according to workload characteristics.

**Question 5.** When `MultiResourceItemReader` restarts, what matters besides the read line count?

*Hint:* A frozen resource list, deterministic ordering, unchanged file contents/versions, delegate state, and transaction/idempotency guarantees.

**Question 6.** Why shouldn't you set a huge `queueCapacity` if 100,000 partitions get rejected?

*Hint:* Queues only defer work while inflating memory and latency; tune group counts, bounded dispatch, and downstream capacity instead.

## 18. Pre-Production Checklist

- [ ] Clearly defined what "size" is balanced on: bytes, uncompressed bytes, records, or estimated duration.
- [ ] Measured correlation between size/cost estimates and actual runtimes on representative data.
- [ ] Deterministic grouping strategy verified against duplicate or missing source IDs.
- [ ] Frozen manifest captures source identity, object version/checksum, algorithm version, and group membership.
- [ ] Never re-runs rebalancing for a `JobInstance` that already has `StepExecution`s.
- [ ] `ExecutionContext` stores only compact, safe manifest/group references.
- [ ] `@StepScope` workers maintain isolated readers/checkpoints; file order stays stable across restarts.
- [ ] Large-file splitting is enabled **only when** record/row-group boundaries are valid.
- [ ] Small-file packing policy caps group counts and `JobRepository` overhead.
- [ ] Worker writer is idempotent; external side effects have keys or reconciliation procedures.
- [ ] `TaskExecutor`/dispatch bounded; metrics cover queue depth, rejections, active workers, and DB/API quotas.
- [ ] Never treats `gridSize` as a hard partition cap when using a custom partitioner.
- [ ] Tested missing inputs, post-planning source mutations, post-commit crashes, and restarts with the same manifest.
- [ ] Measured runtime skew, straggler duration, worker idle time, and end-to-end SLA.
- [ ] Benchmarked multiple workloads/worker counts while accounting for infrastructure bottlenecks.
- [ ] Remote workers have proper source/object permissions without relying on manager-local paths.
- [ ] Publishes only after all required partitions complete and data reconciles cleanly.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): `Partitioner`, `PartitionHandler`, `gridSize`, and worker `StepExecution`s.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Java local partitioning, `TaskExecutorPartitionHandler`, and restarts.
- [Spring Batch API — PartitionStepBuilder](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html): `gridSize` as a hint to the splitter.
- [Spring Batch API — MultiResourcePartitioner](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html): one resource per partition, ignores `gridSize`; contrast with custom grouping.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and `stepExecutionContext`.
- [Spring Batch — Flat File ItemReaders and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/flat-files/file-item-reader.html): `FlatFileItemReader` and file handling.
- [Spring Batch API — MultiResourceItemReader](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/item/file/MultiResourceItemReader.html): reading multiple resources and restart state.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restarts.
- [Amazon S3 — Checking Object Integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html): checksums and cases where ETag is not a full-object MD5.

**Key takeaway:** Size-balanced partitioning is a **work-planning problem**, not merely bumping `gridSize` or a thread pool. Use appropriate statistics to balance loads, split/pack along valid data boundaries, keep **manifests and partition identities immutable across restarts**, and measure **runtime skew and real bottlenecks**. The goal is a job that finishes on time, accurately, and recoverably—not just equal-looking byte columns.
