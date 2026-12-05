# Shared Filesystem and Latency

## 1. The Problem: Multiple Workers Reading Files, Yet the Job Is Still Slow

A Spring Batch system ingests **2 TB of CSV data every night**. Files live on a shared filesystem, the manager runs on node A, and eight workers run on nodes B–I. Each worker receives independent files via partitioning. Operations scales workers from 4 to 16, yet total job duration barely drops—sometimes it even increases and throws file-open errors.

The root cause may lie in **shared filesystem latency**, not in the Java processor:

- Every `open`, `stat`, `lookup`, `close`, or directory listing can require one or more network/metadata round trips.
- Reading thousands of small files pays metadata costs repeatedly.
- Multiple workers share a single backend, throughput/IOPS quota, cache, network path, or hot directory.
- A file still being uploaded/edited may be opened by another worker before completion.
- When manager and workers do not mount **the exact same namespace and contents**, `/shared/input/a.csv` may be valid on one machine and invalid on another.
- A worker hitting a network error mid-read can leave a checkpoint tied to an unrecoverable file state.

The lesson **"Shared Filesystem and Latency"** belongs to the **File scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module aims to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating reliably.

> **Foundational principle:** a shared filesystem solves **multiple processes seeing the same set of files**; it **does not guarantee** local-SSD latency, automatically balance I/O per worker, or turn mutating files into a consistent snapshot.

### Target Outcomes

After this lesson, you will be able to:

1. Distinguish **per-operation latency**, **throughput**, **IOPS**, **metadata operations**, and **end-to-end job completion time**.
2. Understand pros/cons of NFS, SMB, cloud-managed shared filesystems, and container-mounted storage.
3. Configure Spring Batch file partitioning with `ExecutionContext`, `@StepScope`, and paths workers can genuinely access.
4. Design an **immutable manifest**, file-ready protocol, safe staging/publishing, and recovery after network failures.
5. Reduce open/close overhead, group small files, mitigate large-file skew, and bound concurrency to storage limits.
6. Benchmark cold/warm cache, metadata latency, and throughput across client counts, and decide when to move to object storage or local staging.

## 2. What Is a Shared Filesystem in Batch Architecture?

A shared filesystem is a file system that **multiple nodes/processes can access concurrently** through a file/directory namespace. Architectural examples:

| Model | Example | Notable characteristics |
| --- | --- | --- |
| Local file | SSD/NVMe attached to one node | Usually low latency, yet workers on other nodes cannot read directly |
| Network File System | NFS on NAS/on-prem | Shared namespace with network RTT, caching, and mount semantics |
| SMB/CIFS share | `\\\\server\\data` on Windows or Linux SMB mount | Permissions, file locking, and cache behavior vary by server/client |
| Managed shared filesystem | Amazon EFS, Azure Files, Filestore | Mounted by many clients; latency/throughput/quotas vary |
| Kubernetes shared persistent volume | PVC with suitable access mode and CSI driver | Multiple pods can mount if provider supports it; mount path/UID/GID must match |
| Object storage | S3, Azure Blob, GCS | Typically accessed via API/object keys, **not a POSIX filesystem by default** |

**Do not equate object storage with a shared filesystem.** A library or driver may expose object storage as a mounted directory, yet `rename`, append, locking, directory listing, and atomicity semantics can differ from POSIX. Verify the exact adapter rather than treating every `/mnt/...` path as NFS.

### 2.1. Data and Control Diagram

```mermaid
flowchart TB
    IN["Uploader / upstream source"] --> TMP["Unpublished staging area"]
    TMP --> READY["Seal files + immutable manifest"]
    READY --> FS[("Shared filesystem /data")]
    MM["Manager: Job + Partitioner"] --> JR[("JobRepository database")]
    MM --> Q["Partition dispatch"]
    Q --> W1["Worker node B"]
    Q --> W2["Worker node C"]
    Q --> W3["Worker node D"]
    W1 -->|"/data/input/a.csv"| FS
    W2 -->|"/data/input/b.csv"| FS
    W3 -->|"/data/input/c.csv"| FS
    W1 --> SINK[("DB sink / partition output")]
    W2 --> SINK
    W3 --> SINK
    W1 --> JR
    W2 --> JR
    W3 --> JR
    SINK --> PUB["Reconcile + publish"]
```

Here the **`JobRepository` database** and **shared filesystem** are **two systems with distinct roles**. The shared filesystem holds data; `JobRepository` persists `JobExecution`, `StepExecution`, and `ExecutionContext`. Having a shared mount does **not** replace a durable `JobRepository`, and sharing a `JobRepository` does **not** make local files appear on every worker.

### 2.2. Shared Paths Must Share the Same Namespace

Suppose the manager builds a partition context:

```text
partitionName = "file-000042"
inputPath     = "/data/batch/2026-11-26/part-042.csv"
```

If worker B mounts the share under `/data/batch` while worker C mounts it under `/mnt/nas`, opening that path on worker C throws `FileNotFoundException`. Worse, if `/data/batch` exists on worker C pointing to a **different local disk**, the worker can silently read **the wrong data without throwing an error**.

Two options:

1. **Standardize the mount path across all workers** and verify it points to the same backend/export.
2. Pass a **logical resource ID** in `ExecutionContext` and resolve it via a **trusted storage registry** on each worker to its corresponding local mount path.

Never serialize an open Java `InputStream` or file descriptor from manager to worker over a broker. Workers must **independently open the exact immutable file** per the resource contract.

## 3. How Do Latency, Throughput, and IOPS Differ?

| Term | Unit | Question to answer |
| --- | --- | --- |
| **Operation latency** | ms/op | How long does opening/stat-ing/closing a file take? |
| **Metadata latency** | ms/lookup, ms/stat, ms/list | Are name and attribute lookups slow? |
| **Read latency** | ms/read request | How long until the first bytes or full block arrive? |
| **Throughput** | MB/s, GiB/s | How many bytes transfer per second? |
| **IOPS/ops/s** | operations/s | How many operations execute per second? |
| **End-to-end job runtime** | minutes/hours | When do all partitions finish and data get published? |
| **Tail latency** | P95/P99 | How do the slowest file opens/reads impact SLAs? |
| **Queue/wait time** | ms/s | Are workers waiting on storage/DB/APIs or actually processing? |

### 3.1. Why Are Many Small Files Usually Slow?

Compare two workloads with identical total volume:

- **A:** 100,000 files, 10 KB each → roughly **1 GB**.
- **B:** 10 files, 100 MB each → also roughly **1 GB**.

Assume each file incurs **8 ms total open/metadata/close overhead**, before reading payload, executed sequentially:

```text
Workload A:
100,000 files × 8 ms/file = 800,000 ms = 800 seconds ≈ 13.3 minutes

Workload B:
10 files × 8 ms/file = 80 ms = 0.08 seconds
```

**This calculation is illustrative**, not a standard latency figure for NFS/EFS/SMB. Caching, parallelism, batched I/O, and client implementations alter real numbers. It demonstrates that **1 GB of data** alone cannot predict runtime: **file operation count** matters just as much.

### 3.2. Cost Model for Reading One File

A rough approximation:

```text
T_file ≈ T_lookup_open
       + T_data_transfer
       + T_parse_process
       + T_close
       + T_wait_downstream

T_data_transfer ≈ fileBytes / effectiveReadBandwidth
```

When the network or shared filesystem is contended, add `T_queue` or reduce `effectiveReadBandwidth`. With buffered reading and the OS page cache, **not every Java `read()` call is a network round trip**; actual RPC counts depend on block size, read-ahead, caching, and protocol. Avoid multiplying `network RTT × record count` without measuring.

### 3.3. High Bandwidth Does Not Guarantee Fast Metadata

A shared filesystem can stream hundreds of MB/s on large files while still having significant open/close latency. Conversely, many small files hit a **metadata-ops bottleneck** long before reaching bandwidth limits.

| Workload | Priority metrics |
| --- | --- |
| Scanning 1,000 large files sequentially | Throughput, network bytes, storage read limits |
| Scanning 1 million tiny KB-sized files | Open/stat/close ops/s, directory lookups, cache |
| Multiple workers creating outputs concurrently | Create/rename/metadata latency, lock/permission errors |
| Random seeks across many segments | Read IOPS, request size, page cache hit ratio |
| Workers distant from storage | RTT, p95 operation latency, cross-zone traffic |
| Hot inputs and newly arriving files | Cache consistency, file-ready protocol, versions/checksums |

## 4. Impact of Network and Caching

### 4.1. Coexisting Cache Layers

```mermaid
flowchart LR
    J["Spring Batch FlatFileItemReader"] --> BUF["Java BufferedReader buffer"]
    BUF --> PC["OS page cache / read-ahead"]
    PC --> NC["NFS/SMB client cache"]
    NC --> NET["Network RTT/bandwidth"]
    NET --> SRV["Shared storage server/cache"]
    SRV --> DISK["Backend disks"]
```

A `FlatFileItemReader` reading record-by-record still performs block-level I/O through `BufferedReader` and the OS. When benchmarking, distinguish:

- **Cold cache:** client lacks cached data/metadata and must fetch from the storage backend.
- **Warm cache:** page cache/dentry cache is populated, dramatically boosting speed.
- **Read-ahead:** client prefetches upcoming bytes during sequential reads.
- **Attribute/directory cache:** cuts metadata round trips at the cost of delayed visibility of remote changes.

Never take a second benchmark run on the same files and report it as production cold-read speed.

### 4.2. NFS and Observation Consistency

NFS typically employs client caching and **close-to-open consistency** depending on version, mount options, and server/client. When process A closes a file after writing, process B reopening it is generally designed to see the flushed changes; however, **never treat this as a global snapshot transaction**:

- Process B can read the file **while A is still writing** if the two lack a coordination protocol.
- Attribute/directory caches can delay visibility of changes under certain conditions.
- A deleted, renamed, or remounted file, or a backend failover, can trigger `ESTALE`, `EIO`, timeouts, or other handle errors depending on the system.
- Lock semantics vary by NFS/SMB/protocol and settings; advisory locks do not replace business ownership rules.

**Conclusion:** use **immutable inputs + ready/seal markers + manifests** rather than hoping every worker sees writes instantaneously and in order.

### 4.3. Mount Optimizations Often Have Side Effects

NFS options like read/write sizes, attribute caching, or lookup caching affect performance. For example, Amazon EFS guidance highlights **per-operation latency** and advises against disabling caching indiscriminately because doing so severely degrades metadata performance.

However:

- **Do not** force every environment to set `rsize/wsize` to a single magic number.
- Do not disable attribute caching just to "make new files appear immediately," turning millions of `stat` calls into network round trips.
- Do not use cache tweaks as a substitute for an immutable input publishing protocol.
- Tune mount options only per provider guidance and benchmark on real workloads.
- Re-test after kernel/client/driver upgrades or AZ/network/topology changes.

## 5. File-Ready Protocol: Never Read Files While Uploading

If upstream copies `orders.csv` straight into a directory workers scan, a worker can open the file at 40% written, parse to EOF, record `COMPLETED`, and silently drop the rest.

A safer protocol:

1. Upstream writes to an **isolated staging area** or temporary name, such as `orders.csv.uploading`.
2. Close and flush/ensure durability per the storage contract.
3. Verify size, checksum (if available), schema, and expected record count.
4. **Publish** the final file using a storage-supported mechanism; on filesystems supporting atomic rename, rename within the same filesystem.
5. Write an **immutable manifest** listing only `READY` files with clear identity/versioning.
6. The scheduler launches Spring Batch with `manifestId` as an identifying `JobParameter`.
7. Workers open only inputs listed in the manifest—never re-listing the "latest" folder on restarts.

```mermaid
flowchart TB
    U["Upstream producer"] --> T["Write staging / *.uploading"]
    T --> V["Close, validate size/checksum/schema"]
    V --> READY["Publish READY file(s)"]
    READY --> M[("Immutable manifest")]
    M --> P["Spring Batch Partitioner"]
    P --> W["Partition workers"]
    U --> NEXT["Files arriving later"]
    NEXT --> M2["Next batch's manifest"]
```

**Note:** `Files.move(..., ATOMIC_MOVE)` guarantees an atomic rename only when the filesystem/provider supports it. An atomic rename **does not automatically ensure all data and directory metadata are fsynced to survive power loss**. Required durability depends on the filesystem/server and `fsync`/mount/provider procedures.

### 5.1. Why Not Rescan Folders Inside `Partitioner` Each Time?

```text
JobExecution #1:
partition-0000 -> a.csv -> COMPLETED
partition-0001 -> b.csv -> FAILED

While job is stopped: c.csv is uploaded, changing sorted order.

Restart same JobInstance:
partition-0000 -> a.csv
partition-0001 -> c.csv   (wrong if mapping is regenerated)
partition-0002 -> b.csv

=> b.csv's checkpoint could be applied to c.csv, or c.csv
   gets processed as an unauthorized part of the old batch.
```

This issue is independent of NFS latency: **new files and shifting listing orders** break logical partition mappings. Even when using the convenient `MultiResourcePartitioner`, keep resource lists and partition name mappings stable across restarts.

## 6. Fixed Manifests and Immutable File Identification

Example manifest stored in a durable location readable by workers:

```json
{
  "businessBatchId": "warehouse-import-2026-11-26",
  "manifestId": "manifest-20261126-v1",
  "mountNamespace": "shared-prod-input-v1",
  "inputs": [
    {
      "partitionId": "file-00001",
      "logicalFileId": "source-A-20261126-1",
      "relativePath": "input/2026-11-26/a.csv",
      "sizeBytes": 157286400,
      "sha256": "example-valid-digest-must-be-supplied"
    },
    {
      "partitionId": "file-00002",
      "logicalFileId": "source-A-20261126-2",
      "relativePath": "input/2026-11-26/b.csv",
      "sizeBytes": 104857600,
      "sha256": "example-valid-digest-must-be-supplied"
    }
  ]
}
```

The `sha256` values in the JSON above are **illustrative placeholders**, **not valid SHA-256 digests**. In production, the manifest creator must compute real digests and every worker must enforce an appropriate fingerprint verification policy.

**Recommended constraints:**

| Attribute | Why it is needed |
| --- | --- |
| `manifestId` | Keeps the exact same file list across restarts |
| `partitionId` | Maps `StepExecution` names to the exact file |
| `logicalFileId` | Identity independent of display path |
| `mountNamespace` | Identifies which environment/mount points to which backend |
| Normalized `relativePath` | Avoids hardcoding host-specific paths in the manifest |
| `sizeBytes + sha256` | Detects file replacement after sealing |
| `schemaVersion` / encoding | Ensures readers parse identically across restarts |
| `sourceGeneration` or immutable version | Allows reopening the exact same content |
| `retentionUntil` | Prevents deleting files while any `JobInstance` may still restart |
| `expectedRecords` if available | Enables post-processing reconciliation |

A **trusted registry** can resolve `mountNamespace + relativePath` into `/data/shared/...` on each worker. The registry must never accept arbitrary user-supplied paths or write secrets into `ExecutionContext`.

### 6.1. Integrity Verification vs. Performance

Computing SHA-256 over a **500 GB file** right before every reader open adds a full extra I/O pass, increasing pre-processing latency. Options to weigh:

- Compute checksums **when the producer seals** inputs; block overwrites with policies/ACLs/read-only mounts.
- Record immutable storage snapshots/versions when supported.
- Validate size/metadata and checksums at intake, then spot-check or re-verify on anomalies per policy.
- If business rules require end-to-end checksums every time, **include that I/O cost in benchmarks**.
- Never treat matching `lastModifiedTime` or file size as proof contents did not change.
- For files vulnerable to mid-read modification, checking only at open time is insufficient; **enforce immutability architecturally** rather than relying on `Files.size()` checks.

## 7. Shared Filesystems and Splitting Files in Spring Batch

Common splitting patterns:

| Strategy | Best suited when | Weakness |
| --- | --- | --- |
| **One file → one partition** | Files are sizable, uniform, and read independently | Huge files create stragglers; tiny files inflate metadata |
| **Multiple files → one partition** | Tens of thousands of small files | Multi-resource readers must checkpoint both current file and offset |
| **One large file → multiple record ranges** | Format supports clean record/block boundaries | Complex reader; cannot slice bytes arbitrarily |
| **Per-partition local staging** | Shared FS RTT is high, parsing is CPU-heavy, local disk suffices | Adds copy/checksum, cleanup, and versioning |
| **Direct object storage** | Sources are naturally immutable objects, multi-node | SDK/retry/throughput semantics differ from filesystems |

When **one file per partition** fits, `MultiResourcePartitioner` creates one `ExecutionContext` per resource. Per the Spring Batch API, that implementation **ignores `gridSize`**, so `gridSize=4` with 1,000 resources **does not mean only four partitions are created**. Actual concurrency is governed by the executor/handler.

When you need grouping, stable manifests, or partition IDs independent of resource scan order, write a custom `Partitioner` as shown below.

## 8. Java: Partitioner Using Paths on a Shared Mount

The following examples use familiar **Spring Batch 5.x** and Java 17+ APIs. They illustrate the mechanics rather than a complete application; imports, `Job`, `DataSource`, `ManifestRepository`, and error handling are omitted for brevity.

### 8.1. Defining Frozen Inputs

```java
record SharedFileEntry(
        String partitionId,
        String relativePath,
        long sizeBytes
) {}

final class SharedFilePartitioner implements Partitioner {

    private final Path trustedRoot;
    private final List<SharedFileEntry> frozenEntries;

    SharedFilePartitioner(
            Path trustedRoot,
            List<SharedFileEntry> frozenEntries) {
        this.trustedRoot = trustedRoot.toAbsolutePath().normalize();
        this.frozenEntries = List.copyOf(frozenEntries);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        for (SharedFileEntry file : frozenEntries) {
            Path relative = Path.of(file.relativePath()).normalize();
            if (relative.isAbsolute() || relative.startsWith("..")) {
                throw new IllegalArgumentException("Unsafe relative path");
            }

            Path absolute = trustedRoot.resolve(relative).normalize();
            if (!absolute.startsWith(trustedRoot)) {
                throw new IllegalArgumentException("Path outside trusted root");
            }

            ExecutionContext context = new ExecutionContext();
            context.putString("inputPath", absolute.toString());
            context.putLong("expectedSizeBytes", file.sizeBytes());

            if (result.putIfAbsent(file.partitionId(), context) != null) {
                throw new IllegalArgumentException("Duplicate partition ID");
            }
        }
        return result;
    }
}
```

**Explanation:**

- Each `partitionId` is stable and maps to the manifest's exact **relative path**.
- `ExecutionContext` holds the **path the worker opens** and expected size; the context stays small without streams or secrets.
- `gridSize` is a hint intentionally ignored here; partition count equals entry count.
- `trustedRoot` must be properly **configured on the reading worker**. When remote workers use different mount paths, pass `relativePath + mountNamespace` instead of a manager absolute path and resolve on the worker.
- `startsWith(trustedRoot)` checks only **path syntax**. Symlinks can escape the root despite normalized paths; enforce **allowlists and safe real-path resolution**, filesystem permissions/read-only mounts, and TOCTOU protection if manifests originate from untrusted sources.

**Production preflight checks are still needed** to confirm files exist, belong to the right backend/mount, are unaltered, contain no duplicate logical entries, and that the manifest is locked. Avoid opening or hashing every file inside `partition(...)` to prevent thousands of metadata network ops on the manager.

### 8.2. Reading Files with `@StepScope`

```java
record InvoiceRow(String invoiceId, BigDecimal amount) {}

@Bean("sharedFileReader")
@StepScope
FlatFileItemReader<InvoiceRow> sharedFileReader(
        @Value("#{stepExecutionContext['inputPath']}") String inputPath) {

    return new FlatFileItemReaderBuilder<InvoiceRow>()
            .name("sharedFileReader")
            .resource(new FileSystemResource(inputPath))
            .linesToSkip(1)
            .delimited()
            .names("invoiceId", "amount")
            .fieldSetMapper(fields -> new InvoiceRow(
                    fields.readString("invoiceId"),
                    fields.readBigDecimal("amount")))
            .saveState(true)
            .build();
}
```

**Important points:**

1. `@StepScope` instantiates one reader per **worker `StepExecution`**, isolating read positions across partitions.
2. `FileSystemResource` opens files from the **filesystem visible to the worker process**; it does not automatically read S3/GCS URIs via SDKs.
3. `saveState(true)` and a stable reader name support checkpoints, yet **cannot guarantee correct restarts** if file contents, encoding, or row counts change.
4. `@StepScope` does **not** make mutable singleton processors/writers thread-safe. If a worker `StepExecution` itself runs multi-threaded chunks, its step-scoped reader can still be accessed concurrently by those threads.
5. Readers buffer reads; never read byte-by-byte from an unbuffered network file handle unnecessarily.
6. Test empty files, missing headers, quoted CSV newlines, CRLF/UTF-8, permissions, and inputs vanishing mid-read.

### 8.3. Worker Step Writing to an Idempotent Sink

```java
@Bean("sharedFileWorkerStep")
Step sharedFileWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("sharedFileReader")
            ItemStreamReader<InvoiceRow> reader,
        ItemWriter<InvoiceRow> idempotentInvoiceWriter) {

    return new StepBuilder("sharedFileWorkerStep", jobRepository)
            .<InvoiceRow, InvoiceRow>chunk(200, transactionManager)
            .reader(reader)
            .writer(idempotentInvoiceWriter)
            .build();
}
```

`idempotentInvoiceWriter` is an application-implemented dependency, not a default Spring Batch bean—for example, a JDBC `UPSERT` keyed by `businessBatchId + sourceRecordId`. `chunk(200)` sets transaction chunk size, **not 200 threads or 200 files**.

### 8.4. Manager Step Running Local Partitioning

```java
@Bean("filePartitionExecutor")
ThreadPoolTaskExecutor filePartitionExecutor() {
    ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
    pool.setThreadNamePrefix("shared-file-partition-");
    pool.setCorePoolSize(4);
    pool.setMaxPoolSize(4);
    pool.setQueueCapacity(16);
    return pool;
}

@Bean("sharedFileManagerStep")
Step sharedFileManagerStep(
        JobRepository jobRepository,
        @Qualifier("sharedFileWorkerStep") Step worker,
        @Qualifier("sharedFilePartitioner") Partitioner partitioner,
        @Qualifier("filePartitionExecutor") TaskExecutor executor) {

    return new StepBuilder("sharedFileManagerStep", jobRepository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(4)
            .taskExecutor(executor)
            .build();
}
```

This is **local partitioning**: worker tasks run as threads inside one JVM even when inputs sit on a shared NFS mount. With **remote partitioning**, the manager uses a remote `PartitionHandler` and middleware; workers run on separate processes/nodes and open files via matching mounts/resolvers.

**Version note:** `chunk(200, transactionManager)` illustrates Spring Batch 5.x. Spring Batch 6.x uses updated builder APIs; verify against your project's version documentation before copying. Do not treat this local configuration as a complete remote setup.

### 8.5. Why Can a Small Queue Reject Tasks?

If the partitioner emits 1,000 partitions with executor `max=4` and `queue=16`, the handler can submit tasks faster than workers finish, throwing `TaskRejectedException`. `gridSize(4)` **does not automatically cap the number of partitions generated**.

The fix is not simply raising queue capacity to 1,000. Instead:

- Balance files and **group small files** into right-sized partitions.
- Throttle dispatch if your handler/protocol supports it.
- Monitor active threads, queued tasks, rejected tasks, and metadata overhead.
- Pick a partition count balancing **throughput** and **restart granularity**.
- Never silently discard tasks; fail/retry cleanly against immutable inputs.

## 9. One Large File vs. Many Small Files Need Different Handling

### 9.1. Many Small Files: Minimize Metadata Round Trips

With 200,000 5 KB files, one partition per file pays two heavy penalties: **network open/close** and **`StepExecution`/`JobRepository` overhead**.

**Better approach:**

1. Freeze the file list in a manifest with deterministic ordering.
2. Group small files by **total bytes + file count + estimated read time**.
3. Store only `manifestId + groupId` in `ExecutionContext` instead of stuffing 1,000 file paths.
4. Workers use `MultiResourceItemReader` or an appropriate composite reader, opening files in the group in fixed order.
5. Test checkpoint restarts mid-group after committing chunks on the Nth file and killing the worker.
6. Do not assume grouping always increases throughput if the metadata backend is fast enough and the workload benefits from per-file isolation.

An example planning cost weight:

```text
estimatedCost(file) =
    fixedOpenCloseCost
  + fileSize / measuredReadThroughput
  + estimatedRecords * averageProcessingCostPerRecord
```

If you balance only by total bytes, a group of 10,000 tiny files can run far slower than a group with one large file of identical total size.

### 9.2. Large Files: Stream Sequentially, Do Not Slice Arbitrarily

For a 500 GB file, open/close cost is negligible; throughput and parsing CPU become the bottlenecks. When splitting into multiple partitions:

| Format | Splittable? | What must be proven |
| --- | --- | --- |
| CSV with quoted newlines | Not by arbitrary byte offsets | Exact record boundaries, encoding, headers |
| JSON Lines | Possible on line boundaries | Every line is a valid record; handle CRLF/UTF-8 |
| Standard GZIP stream | Cannot seek to arbitrary bytes | Requires splittable compression/index/blocks |
| Parquet/ORC | By row group/stripe | Reader reads exact blocks, predicates, checkpoints |
| Multi-file upstream output | Split while producer writes | Each shard/file is immutable with a stable manifest |

For non-splittable formats, adding workers cannot split **one monolithic file**. Rather than opening multiple concurrent streams against the same file and causing NFS read storms, shard upstream before compressing or adopt a format with clean boundaries.

### 9.3. Avoid Dumping Every Output into One Directory

Hundreds of thousands of files in one directory can degrade listing and metadata operations depending on filesystem/provider. You can organize into subdirectories:

```text
/data/batch/input/2026-11-26/00/...
/data/batch/input/2026-11-26/01/...
/data/batch/input/2026-11-26/02/...

/data/batch/output/staging/<businessBatchId>/<partitionId>.part
/data/batch/output/published/<businessBatchId>/...
```

Avoid architectures where **every worker creates, deletes, and renames thousands of files inside one hot directory** without measuring metadata latency. Yet do not shard directories by rigid guesswork without evidence: modern filesystems handle directory indexing differently.

## 10. Writing Outputs to a Shared Filesystem: Collisions and Publishing

Reading immutable files from a shared mount is straightforward. **Multiple workers writing** introduces extra hazards:

- Two workers open the same output path in truncate/append mode.
- A partition retry overwrites an already-published file.
- Consumers see a new file **before writing completes**.
- A worker crash leaves behind `*.part` files that restarts wrongly append to or truncate.
- Cross-mount renames/moves are **not atomic**.
- A client-side `write()` returning does not guarantee durability under all storage failure modes.

### 10.1. Ownership Rules

Each worker partition writes only to **its own isolated output paths**, for example:

```text
businessBatchId = invoice-2026-11
partitionId     = file-00042

Staging path:
  /data/output/staging/invoice-2026-11/file-00042.part

Published path:
  /data/output/published/invoice-2026-11/file-00042.csv
```

If two workers can receive the same partition due to lost replies or replays, **"one file per partition" is not enough**: two executions could open `file-00042.part` concurrently. Require **fencing/leases**, a single authorized writer generation allowed to publish, or per-attempt output paths where **one valid artifact** is promoted after business reconciliation.

### 10.2. Publish Only Once the File Is Complete

Simple pattern:

1. Writers write to an exclusively owned **staging path**.
2. Close the writer and secure checkpoints/integrity per policy.
3. Reconcile rows/counts/checksums and verify all partitions reached required states.
4. Publish via an **atomic rename/move on the same filesystem if supported**, or versioned artifacts + publish markers.
5. Consumers read only published files/versions—never scan `*.part`.
6. Clean up staging per retention rules, never deleting early while a `JobInstance` might still restart.

**Never** run `Files.copy(source, published)` while consumers scan `published/`: consumers can read partially copied files. If storage lacks atomic rename, use **immutable objects/artifacts + an atomic manifest/marker supported by the storage**.

### 10.3. Java: Require `ATOMIC_MOVE` and Fail When Unsupported

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

final class FilePublisher {

    static void publish(Path staged, Path finalPath)
            throws IOException {
        // Preconditions enforced by workflow:
        // - staged is closed/validated, no writer still open
        // - finalPath is a fresh name not contended by two executions
        // - both paths belong to the same filesystem supporting atomic rename
        // - partitions and reconciliation are complete

        try {
            Files.move(staged, finalPath, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException unsupported) {
            // Do not silently fall back to non-atomic copy + delete.
            throw new IOException(
                    "Storage does not support required atomic publish",
                    unsupported);
        }
    }
}
```

**Limitations of this example:**

- `ATOMIC_MOVE` throws if the backend does not support it or the two paths span different `FileStore`s/providers.
- When the target **already exists**, replacement behavior under `ATOMIC_MOVE` is **implementation-specific**; this pattern expects a **fresh final path** with races blocked upstream by the workflow.
- Atomic rename does not equal **crash durability after power loss** if file data and directory metadata were not flushed per filesystem contract.
- `Files.move` is not a distributed transaction across broker, `JobRepository`, and filesystem; if a crash occurs after rename before metadata updates, recovery must reconcile the artifact before retrying publication.
- On cloud object storage, use dedicated publish/version/conditional-write APIs rather than assuming POSIX rename.

### 10.4. Watch Out for `FlatFileItemWriter` on Restart

`FlatFileItemWriter` maintains `ItemStream` state and options like `append`, `shouldDeleteIfExists`, and `saveState`. Depending on configuration, reopening can resume/truncate at the checkpoint or create a new file.

**Never assume `append(true)` is always safe.** If the last chunk physically wrote to disk before its checkpoint persisted, appending duplicates records. Explicitly test:

- Crashes before and after chunk commits.
- Staging files still present when `StepExecution` restarts.
- Writer names/state keys remaining stable across deployments.
- Two attempts accidentally opening the same output file.
- Publishing re-invoked when the final file already exists.

For financial data, it is often easier to verify when workers **write to idempotent DB staging** and a separate post-processing step exports files once input processing completes—trading storage/time for cleaner durability and auditability.

## 11. Local Partitioning vs. Remote Partitioning

| Dimension | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Worker location | Multiple threads in one JVM | Multiple processes/pods/nodes |
| Local path reads | Single JVM filesystem view | Must share identical mounts or map logical IDs |
| Shared FS latency | Same mount on client host | Different clients/AZs can see varying RTTs |
| `JobRepository` | Shared metadata DB | Workers and manager need compatible topology/permissions |
| In-flight failures | JVM crash hits many tasks | Workers/nodes/brokers introduce separate failure windows |
| Credentials | JVM OS user | Per-pod/node UID/GID/ACL/IAM/service identity |
| Scaling | Single machine CPU/RAM/network | Multiple nodes, still sharing backend storage quotas |
| Checkpoints | `StepExecution` per partition | Same, plus dispatch/reply/reconnect failures |

### 11.1. Remote Partitioning Does Not "Ship Files"

Remote partitioning ships **work identifiers/`StepExecution` metadata**, not file bytes over the network. If workers do not mount the filesystem or lack a reader accessing shared storage, putting a path in `ExecutionContext` does nothing.

Never pass a manager-local absolute path assuming it is portable. In distributed deployments with varying mount paths, pass **mount namespace + relative path** and resolve via a validated worker-side resolver.

### 11.2. Remote Chunking Shifts Where Bottlenecks Live

In **remote chunking**, the manager reads items and ships chunk payloads to workers for processing/writing. Only the **manager reader** needs shared filesystem access for file inputs, yet:

- The manager can become an **I/O bottleneck** reading all files from the shared mount.
- The broker transports chunk payloads; serializing large records adds network/memory overhead.
- Workers cannot read files in parallel under manager-reader remote chunking.
- Lost replies after worker commits still require idempotency, not just manager checkpoints.

When file volumes are large and files split cleanly, **remote partitioning** (workers opening files themselves) is usually more natural. When processing is CPU-heavy and reading is light, **remote chunking** can fit. Decide using benchmarks and failure models—not buzzwords.

## 12. When Should You Copy Files to Local Staging?

One way to cut network latency is **staging each partition onto the worker's local SSD**, then parsing/transforming locally. Pattern:

```mermaid
flowchart LR
    FS[("Shared filesystem immutable input")] --> DL["Worker: copy pinned file"]
    DL --> VERIFY["Validate size/checksum/version"]
    VERIFY --> LS[("Local SSD / ephemeral staging")]
    LS --> R["Step-scoped reader"]
    R --> W["Processor + writer"]
    W --> OUT[("Idempotent sink / shared output")]
```

### 12.1. When Is It Beneficial?

- Large files parsed in multiple passes, needing random access, or CPU-intensive processing.
- High-RTT network filesystems paired with fast, roomy local disks.
- Workers re-open/seek repeatedly where network metadata dominates runtime.
- Reducing repeated network reads when re-reading the same input within one run.

### 12.2. When Should You Avoid It?

- Files read sequentially **once**: extra copying can **double total I/O** and slow end-to-end runtime.
- Insufficient local ephemeral disk or risk of pod eviction / OOM under storage pressure.
- Workers restart on different pods; prior local staged files vanish.
- Multiple workers copying the same file trigger network traffic spikes.
- Parsing CPU or DB writes are the real bottleneck, which local SSD cannot fix.

### 12.3. Safety Rules

- Shared source must be immutable or pinned by version/checksum.
- Local temp paths must be uniquely named per `JobInstance + partition + attempt` with proper permissions.
- Copy, **verify**, and only then let the reader open the local file; never read half-copied files.
- If another worker retries the partition, it can re-copy the exact same source; checkpoints remain valid for identical byte contents.
- Clean up local staging per lifecycle rules and never treat local cache as permanent storage.
- When benchmarking local staging, include **copy time** in total job runtime—not just the subsequent `FlatFileItemReader` phase.

## 13. Measuring Latency and Throughput Systematically

A sound benchmark holds **dataset, filesystem, worker count, and cache state** explicit and controlled.

### 13.1. Recommended Metrics

| Metric | Why it is needed |
| --- | --- |
| `file_open_duration_ms` P50/P95/P99 | File-open cost and metadata RTT |
| `file_stat_duration_ms` | Attribute lookup / cached metadata |
| `file_close_duration_ms` | Close/flush cost |
| `file_read_bytes_total` | Actual bytes read per worker |
| `file_read_throughput_mbps` | Client and aggregate filesystem read bandwidth |
| `file_read_calls_total` | Detects excessive tiny read calls |
| `storage_request_size_bytes` | I/O block/read-ahead efficiency where observable |
| `storage_errors_total` by type | `ESTALE`, timeouts, `EIO`, permission errors |
| `worker_wait_on_storage_ms` | Separates I/O wait from CPU work |
| `shared_fs_metadata_ops_per_sec` | Metadata backend ceiling |
| `cache_hit_ratio` or suitable proxy | Compares cold vs. warm cache |
| `executor_active_threads` / queue | Concurrency and backlog |
| `StepExecution.readCount`/`writeCount` | Tracks batch progress |
| `job_duration` and `partition_duration` | Surfaces stragglers and critical path |
| `input_output_reconciliation_mismatch` | Verifies correctness across restarts |

These are **suggested metric names**, not exact built-in names emitted identically by Spring Batch, OSes, or EFS. Collect via Micrometer, OpenTelemetry, profilers, client filesystem telemetry, `iostat`/`nfsstat`, or storage provider monitoring. Always check **which layer you are measuring**: Java call duration is not pure server-side I/O latency.

### 13.2. Four Isolated Benchmark Suites

1. **Metadata-only:** open, stat, and close many small files mirroring production naming without heavy reads.
2. **Sequential read:** stream large files using your real reader/buffers; measure bytes/s and CPU.
3. **Concurrent read:** sweep 1 → 2 → 4 → 8 → 16 workers over the exact same input.
4. **End-to-end batch:** reader + processor + writer + `JobRepository` with real churn, queues, and DB/API load.

Running `cp` or `dd` on one big file **never measures** opening 200,000 tiny files or checkpoint/writer latency.

### 13.3. Illustrative Benchmark Table

Suppose a job reads **400 GB** from a shared filesystem. Numbers below are **hypothetical**:

| Local/remote workers | Total runtime | Effective throughput | Observation |
| ---: | ---: | ---: | --- |
| 1 | 200 min | ~33.3 MB/s | Baseline, metadata and parsing |
| 2 | 116 min | ~57.5 MB/s | Effective speedup |
| 4 | 69 min | ~96.6 MB/s | Headroom remains |
| 8 | 62 min | ~107.5 MB/s | Storage backend nears ceiling |
| 16 | 70 min | ~95.2 MB/s | Contention, network waits, and retries rise |

This example uses decimal MB (`400,000 MB / (runtime in minutes × 60)`). It does not predict real EFS or NFS numbers. Looking only at higher CPU usage at 16 workers can trick you into thinking scaling worked while **the job actually took longer**.

### 13.4. Cold Cache vs. Warm Cache Measurement

- Record how long clients have been mounted and whether the dataset was read beforehand.
- Avoid comparing a **cold read** on 1 worker against a **warm read** on 8 workers.
- For true cold-cache tests, use an approved, controlled cache-clearing method—never flush production caches serving other apps.
- Measure read-ahead and client caching effects.
- Repeat runs and track median/P95 and variance.
- Add a **peak-hour test** when shared storage also serves concurrent workloads.

## 14. Common Bottlenecks and Fixes

| Symptom | Possible cause | Investigation / fix |
| --- | --- | --- |
| Small files take ages to open | Metadata RTT, hot directory, cache config | Group small files; measure open/close and directory ops |
| Large files stream slowly | Bandwidth/IOPS limits, network, backend read quota | Check sequential throughput, read sizes, cross-zone RTT |
| Adding workers yields zero throughput gain | Shared filesystem or DB/API is saturated | Measure shared resources; cap concurrency |
| Workers fail only on new nodes | Mount path/ACL/UID/GID, DNS, security groups | Compare mount namespaces and file identities |
| Unfinished upload read prematurely | Missing ready/seal protocol | Staging + publish + immutable manifest |
| Restart reads the wrong file | Directory listing shifted, partition names reused | Pin inputs/versions and partition identities |
| `ESTALE`/`EIO` mid-file | NFS failover, stale handles, network/storage | Classify errors, reopen pinned version, verify checkpoint |
| Corrupted/interleaved outputs | Two partitions/attempts share output path | Partition-exclusive staging, fencing, publish gate |
| Rename loses atomicity | Cross-filesystem move or unsupported adapter | Same filesystem + `ATOMIC_MOVE`, or version markers |
| Queue grows while workers wait on I/O | Slow storage backend | Backpressure, bounded executor, optimize I/O |
| `JobRepository` slows down | Too many `StepExecution`s for tiny files | Group files, cut partition count, tune metadata DB |
| Long tail on a few partitions | Skewed file sizes, unbalanced groups | LPT cost-based grouping, safely shard large files |

**When multiple components slow down together, never change multiple variables at once.** Raising worker count, DB pool size, NFS mount options, and chunk size simultaneously makes benchmarks uninterpretable.

## 15. Backpressure When the Shared Filesystem Cannot Keep Up

If the manager queues 1,000 partition tasks faster than workers can open and process files, executor/broker backlogs swell. If workers pile on more concurrent reads, the shared filesystem overloads—slowing every worker and triggering retries.

A resilient system needs:

- **Bounded producer/dispatch:** never flood queues with unbounded `StepExecution`s.
- **Bounded concurrency:** cap open file handles and concurrent reading workers.
- **Storage-aware admission:** if p95 open latency, read throughput, or error rates degrade, throttle concurrency or pause new jobs.
- **Backoff** on transient errors; never retry thousands of metadata ops in lockstep.
- **Circuit breaker / stop** when shared storage is genuinely down; preserve checkpoints and fail cleanly rather than dropping inputs.
- **Monitoring** backlog age and actual completed partitions—not just submitted task counts.

### 15.1. Multiple Readers Opening the Same File?

Multiple readers can physically open the same immutable file, though cache/network contention may erase any gain. **Prevent** two partitions from processing overlapping record sets unless the sink enforces deduplication. Partition ownership strictly by file or verified record range; shared read permissions are not permission for duplicate processing.

### 15.2. Retries and Network Errors

An `IOException`/timeout reading NFS may be transient, yet on restart:

1. File version, size, and checksum must still match the manifest.
2. Reader checkpoints/offsets must reconstruct cleanly over **the exact same bytes**.
3. Previously committed chunks do not automatically roll back across the whole step.
4. Writers must be idempotent since items around the failure boundary may replay.
5. If the file vanished, remounted to another backend, or changed contents, **fail safely**—never open the "latest file with that name" and resume an old checkpoint.

Never blindly retry every `IOException` forever. `ESTALE`, permission denied, and disk full require distinct policies and operation-level observability.

## 16. Restart and Input/Output Verification in Shared Environments

### 16.1. Partition Failure Example

```text
JobInstance: sharedFileImportJob(manifestId=manifest-20261126-v1)

sharedFileWorkerStep:file-00001 -> COMPLETED
sharedFileWorkerStep:file-00002 -> FAILED (NFS timeout)
sharedFileWorkerStep:file-00003 -> COMPLETED

Restart same JobInstance:
- file-00001 and file-00003 are normally not re-executed.
- file-00002 is reopened from pinned input with matching checkpoint.
- Do not rescan folder to assign a new file to file-00002.
- Writer replay must not produce duplicate business rows.
```

**Distinguish restart vs. rerun:** a restart creates a new `JobExecution` under the same `JobInstance` when eligible; incrementing an identifying `run.id` creates a **different `JobInstance`** and re-reads all inputs. If inputs changed incompatibly with checkpoints, never "fix" it with an unguarded rerun—run a deliberate recovery/correction workflow.

### 16.2. Illustrative Idempotent DB Output

In PostgreSQL, business keys prevent duplicates on replay:

```sql
CREATE TABLE imported_invoice (
    business_batch_id TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (business_batch_id, source_record_id)
);

INSERT INTO imported_invoice (
    business_batch_id, source_record_id, source_version, amount
)
VALUES (
    :batchId, :recordId, :sourceVersion, :amount
)
ON CONFLICT (business_batch_id, source_record_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE imported_invoice.source_version < EXCLUDED.source_version;
```

This predicate holds when `source_version` increases monotonically per record. Different payloads sharing the same version must be detected and reconciled rather than silently taking first-writer-wins. External HTTP/email/broker side effects still require dedicated idempotency/outbox mechanisms; one DB transaction does not cover them.

### 16.3. Four Mandatory Reconciliations

| Verification | Meaning |
| --- | --- |
| Manifest entries vs. processed source IDs | Were all expected files processed? |
| Expected record counts vs. output unique keys | Are any records missing or duplicated? |
| Business totals/checksums vs. sink | Are results domain-accurate? |
| `StepExecution`/`JobExecution` statuses vs. publish marker | Was anything published while a partition was incomplete? |

Never rely solely on Spring Batch's `readCount`/`writeCount` to claim zero duplicates: items can replay after crashes, so the sink must enforce business uniqueness.

## 17. Security, Access Control, and Isolation

A shared filesystem simplifies data sharing while expanding the **blast radius of a buggy or compromised worker**.

- Input directories should be **read-only** for workers; producers hold write access to staging/ready per workflow.
- Output staging should enforce **batch/partition ownership**, preventing any worker from overwriting arbitrary outputs.
- Verify UID/GID/ACLs, SMB share credentials, NFS export policies, mount options, and service identities.
- Never store passwords, access tokens, or mount secrets in `ExecutionContext`/`JobParameters`.
- Block path traversal (`..`), symlink escapes, untrusted absolute paths, and special-character filenames.
- Use TLS/in-transit encryption or network isolation per provider; never assume NFS/SMB encrypts traffic by default.
- Log file identity/partition ID only as needed; omit full paths carrying tenant names or PII unless auditing requires them.
- Enforce clear retention: never purge old snapshots while a `FAILED` `JobInstance` might restart.
- In multi-tenant deployments, enforce isolation at mount/ACL/sink layers—never treat a partition ID as a security boundary.

**A Kubernetes `ReadWriteMany` PVC declares only the volume/provider access mode**—it does not guarantee low NFS latency, lock semantics, or identical mount paths across pods. Choose CSI drivers, network zones, and resource quotas to fit real workloads.

## 18. Test Plan: Proving the Shared Filesystem Handles Load and Restarts

| Test | Load / failure injection | Expected outcome |
| --- | --- | --- |
| Many small files | 100,000 × 10 KB files, sweep 1→16 workers | Metadata ops/latency measured; zero missed files |
| Few large files | 10 × 10 GB files, sequential and parallel | Clear throughput and saturation curves |
| Cold vs. warm cache | Controlled repeat benchmarks | Cached runs never mistaken for cold storage |
| Shared mount namespace | Open same relative ID on 3 worker nodes | Sizes/checksums/versions match |
| Wrong mount path | Mount share at wrong path on one pod | Preflight fails cleanly; never reads wrong local file |
| Producer mid-upload | Delay producer `close/rename` | Readers never touch files before ready/seal |
| File modified after seal | Alter input on one node | Mismatch blocked, or pinned immutable version read |
| NFS drop mid-read | Network drop / forced unmount in test | Bounded fail/retry; clean restart on snapshot |
| `ESTALE` / deleted file | Detach/rename active input | No silent skip; incident raised, recovers right version |
| Worker crash after commit | Kill after DB commit before metadata/reply | Zero sink duplicates after restart |
| Concurrent output attempts | Two workers run same partition ID | Never publish two conflicting artifacts |
| Unsupported atomic move | Local temp to shared mount | Fails cleanly; never copies+deletes while claiming atomic |
| `JobRepository` reboot | Transient metadata DB disconnect | Never emits false success |
| 1,000 partitions, queue 16 | Burst load exceeds executor | Rejections handled cleanly; zero lost tasks |
| Multi-node / multi-AZ | Compare latency across zones | Exposes network RTT or throughput skew |
| Rolling deploy | Mixed old/new workers briefly coexist | Metadata/reader checkpoints stay compatible |

### 18.1. Separate Correctness from Performance Testing

A 100,000-file run can hit throughput targets while silently dropping 10 files published prematurely. A restart test can finish `COMPLETED` with duplicated output rows. Require **two assertion suites**:

- **Performance:** throughput, p95 latency, CPU, open handles, queue depth, storage IOPS, job duration.
- **Correctness:** file IDs/versions, record IDs, totals, zero duplicate business effects, `StepExecution` mapping, publish markers.

**Declare `PASS` only when both groups meet thresholds**, or explicitly mark unverified dimensions.

### 18.2. Reproducible Benchmark Template

```text
Scenario: shared-fs-small-files-cold-cache
Mount namespace: shared-prod-input-v1
Input manifest: M-20261126-A
File count: 100000
File size distribution: p50=10KB; p99=25KB
Workers: 1, 2, 4, 8, 16
Reader: FlatFileItemReader / grouped MultiResourceItemReader
Observations:
  p50/p95/p99 open latency
  metadata ops/s
  read bytes/s
  CPU and GC
  storage throttling / network RTT
  partition duration and job runtime
  output unique record count
Validation:
  same manifest and input versions for each measured run
  cold/warm cache labeled
  no missing/duplicate business records
```

With real sinks, isolate each benchmark run using a **separate `businessBatch`/version** or sandbox sink so runs never pollute each other with duplicates. Never run cache-flushing or fault-injection benchmarks on shared production storage serving live workloads.

## 19. Runbook When the Shared Filesystem Slows Down or Fails

### Step 1 — Identify the Symptoms

Is the entire job slow or only a few partitions? Did `file_open_duration` spike or `read throughput` drop? Are there `EIO`/`ESTALE` errors or slow DB writes? Record the time window, batch ID, and worker nodes.

### Step 2 — Verify the Shared Mount Is Truly Shared

Across affected workers, verify namespace/export identity, mount paths, permissions, network routes, and exact file versions. **Never judge by matching path strings alone.**

### Step 3 — Classify the Bottleneck

- Metadata ops bottleneck: many small files, heavy open/close/stat traffic.
- Data throughput bottleneck: large files, network or backend IOPS saturation.
- Hot directory or lock contention: excessive create/rename/list calls.
- Downstream bottleneck: DB/API slowing down independently of storage.
- Queue/dispatch bottleneck: excessive `StepExecution`s or queued threads.

### Step 4 — Contain Blast Radius

Pause new jobs while storage is degraded; lower worker concurrency if retries/IOPS spiral; avoid restarting thousands of partitions in one burst. Preserve snapshots and metadata for recovery.

### Step 5 — Determine Committed State

Inspect `JobRepository` and sinks; separate `COMPLETED`, `FAILED`, orphaned `STARTED` `StepExecution`s, and published outputs. If old workers may still be running, quiesce/fence before restarting to prevent dual-generation writes.

### Step 6 — Recover by Version

Restore exact immutable inputs and mounts/backends, verifying file opens from **an actual worker node**. Restart the same `JobInstance` only when checkpoints and partition mappings match; if input versions changed, execute an intentional correction/rerun.

### Step 7 — Reconcile After Recovery

Verify source file IDs/record counts, unique output keys, totals, every partition's status, and published artifacts. Never close an incident merely because NFS errors dropped or `JobExecution` flipped to `COMPLETED`.

### Step 8 — Tune Configuration

Grounded in measurements, apply small-file grouping, read-ahead/buffering, local staging, mount/network topology fixes, bounded worker pools, or higher-quota storage tiers. Record before/after benchmarks so you do not optimize the wrong bottleneck.

## 20. Case Study: 120,000 CSV Files on NFS

A retail platform produces **120,000 CSV files** nightly averaging 20 KB each (~**2.4 GB** total). Previously, one sequential JVM finished in 75 minutes. The team deployed remote partitioning with 12 worker pods mounting NFS. Afterward, the job took **90 minutes** despite idle CPU.

### 20.1. Investigation

- Each file became a `StepExecution`, bloating `JobRepository` metadata.
- Every worker continuously ran `stat/open/close` on tiny files, causing heavy NFS round trips.
- Pods all hit one massive directory while producers were still uploading.
- `gridSize(12)` did not bundle 120,000 files into 12 groups.
- Several in-progress files were opened mid-upload, triggering parse errors and retries.

### 20.2. Improvements

1. Producers write to staging, validate checksums/record counts, and publish an immutable manifest once uploads finish.
2. Bundle the 120,000 files into **work groups** of balanced estimated cost—for example, **240 groups** as a starting point, each holding multiple files.
3. `Partitioner` emits 240 compact contexts holding `manifestId/groupId`; group readers open files in fixed order with verified checkpoints.
4. Worker pods share one mount namespace with read-only input permissions and preflighted path resolution.
5. Benchmark worker concurrency at **4, 8, and 12** rather than assuming 12 is always fastest.
6. Monitor `open/close P95`, metadata ops/s, NFS network bytes, CPU/GC, `JobRepository` writes, and actual throughput.
7. Consider bundling files upstream into larger shards where formats/pipelines allow, trimming metadata overhead.
8. Make writers idempotent by business key; isolate output staging and publish only batch-wide so consumers never read partial outputs.
9. Test NFS timeouts, worker kills, and restarts with the exact manifest and file versions.
10. Scale out further only when metrics prove CPU/worker processing is the bottleneck and the shared filesystem has headroom.

### 20.3. Expected Outcome

Do not promise "240 groups will definitely finish in X minutes"—actual speed depends on network, filesystem server, caching, parser cost, and DB writer capacity. The verifiable targets are **fewer `StepExecution`s and open calls, lower metadata overhead, zero partial-file reads, and safe restarts**.

## 21. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "A shared filesystem runs at local SSD speed." | Remote storage has its own RTT, quotas, and backend contention. |
| "More workers always speed up a shared FS." | Speeds up to a threshold, then saturates or slows down. |
| "Identical path strings mean the exact same file." | Mount paths can point to different backends or unmounted local disks. |
| "NFS immediately shows every write from other nodes." | Caching, close-to-open semantics, and producer sealing timing all matter. |
| "Bigger queues fix latency." | Queues only hide backlogs; they add zero I/O throughput. |
| "One tiny file = one partition is optimal." | Open/metadata and `StepExecution` overhead can dwarf payload work. |
| "`gridSize(4)` groups 100,000 files into four groups." | No; the `Partitioner`/manifest determines logical partitions. |
| "`@StepScope` makes shared singletons thread-safe." | Scoped per `StepExecution`; shared writers/processors still must be thread-safe. |
| "`FileSystemResource` reads any cloud object URI." | No; use storage-protocol-appropriate resources/SDKs. |
| "Renames from local to shared mount are atomic." | Cross-filesystem moves are not guaranteed atomic. |
| "`ATOMIC_MOVE` succeeding means data survives power loss." | Atomic visibility and crash durability are distinct guarantees. |
| "A file appearing in listing means upload finished." | Require ready/seal/manifest signals, not bare directory listings. |
| "Restarts can rescan for the latest files." | Partition and checkpoint mappings may shift. |
| "Identical file sizes mean unchanged contents." | Require fingerprints/versions or truly immutable sources. |
| "Hashing entire files on every restart is free." | Adds full extra read passes that hurt I/O. |
| "Per-partition output files prevent races on redelivery." | Two attempts for the same partition still target the same path. |
| "Warm-cache benchmarks represent production throughput." | Measure cold/warm caches and peak contention. |
| "Job `COMPLETED` means outputs have no duplicates." | Verify business totals, ownership, and publication gates. |
| "Adding pods fixes a metadata-server bottleneck." | Usually increases metadata request rate and contention. |

## 22. Self-Check Questions

**Question 1.** You have 100,000 files with an average open/close/metadata cost of 8 ms per file. If executed sequentially, roughly how long does that overhead take?

*Hint:* `100,000 × 0.008 s = 800 s ≈ 13.3 minutes`, before reading payload bytes or processing records.

**Question 2.** The manager puts `/data/a.csv` in context, and a worker pod also has `/data/a.csv`. Is it guaranteed to read the right file?

*Hint:* No; verify mount/export identity, contents, and permissions. Two identical paths can point to different backends.

**Question 3.** Scaling workers from 8 to 16 lowers aggregate throughput and raises file-open P95. What bottleneck does that suggest?

*Hint:* Metadata, network, or shared filesystem saturation/contention—check DB/APIs alongside storage before concluding.

**Question 4.** A producer is writing `orders.csv` and a worker sees it in a directory listing. Should the worker read it immediately?

*Hint:* No; wait for the publish/ready protocol, verify completion, and read from an immutable manifest.

**Question 5.** Is `Files.move(temp, final, ATOMIC_MOVE)` between a local SSD and NFS guaranteed atomic?

*Hint:* No. The provider can throw `AtomicMoveNotSupportedException`; verify same-filesystem rules and design a fallback publish mechanism when unsupported.

**Question 6.** A worker hits an NFS timeout and `StepExecution` fails (`FAILED`). What must remain unchanged before restarting?

*Hint:* `JobInstance` identifying parameters, manifest, partition names, file content/version, reader checkpoints, and writer idempotency.

**Question 7.** Why can copying 500 GB from a shared FS to local SSD make a single-pass sequential job **slower**?

*Hint:* Copying adds an entire extra network/I/O pass; if the reader streams sequentially once without heavy metadata/seek latency, local read speedups may not repay copy time.

## 23. Pre-Production Checklist

- [ ] Verified shared filesystem type/protocol, backend, and mount namespace across all workers.
- [ ] Confirmed workers open the exact same file ID/version, not merely matching path strings.
- [ ] File-ready/seal protocol, immutable manifest, and retention for restarts are in place.
- [ ] Guarded against symlinks/path traversal, checked ACLs, UID/GID, and read-only input mounts.
- [ ] Measured open/stat/close latency, sequential throughput, storage errors, and p95/p99.
- [ ] Benchmarked cold cache vs. warm cache, single worker vs. multiple workers.
- [ ] Identified whether the bottleneck is metadata, data transfer, CPU, or DB writer.
- [ ] `Partitioner` emits stable partition IDs and never rescans folders on restart.
- [ ] `ExecutionContext` stays small without secrets or large raw payloads.
- [ ] `@StepScope` readers scoped per worker `StepExecution` with verified checkpoints.
- [ ] For many small files, evaluated grouping and `JobRepository` overhead.
- [ ] For large files, implemented valid record/block splitting or clean sequential streaming.
- [ ] Bounded executor/dispatch queues; full queues never silently drop work units.
- [ ] Accounted for aggregate concurrency across pods/jobs against storage connection quotas.
- [ ] Worker writers use isolated outputs; retries/redeliveries cannot overwrite the same staging path unchecked.
- [ ] Output publication runs only after closing, validating, reconciling, and verified atomic steps.
- [ ] Never assumed cross-filesystem moves are atomic or renames imply crash durability.
- [ ] If local staging is used, copy verification, copy duration, cleanup, and restart rules are explicit.
- [ ] Tested mutated inputs, NFS timeouts, stale file handles, worker crashes, and wrong mount paths.
- [ ] Metrics track network RTT, storage IOPS, metadata throughput, resource headroom, and errors.
- [ ] Runbook covers quiescing workers, reconciling, restoring exact file versions, and restarting the same `JobInstance`.
- [ ] Reconciled source IDs, unique outputs, and business totals before publishing.
- [ ] Never altered mount options or caching strategies without benchmarking and checking provider docs.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): local/remote partitioning, `PartitionHandler`, and worker `StepExecution`.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): `StepBuilder` configuration, partitioning, and concurrency.
- [Spring Batch — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and `stepExecutionContext`.
- [Spring Batch — Flat File ItemReaders and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/flat-files/file-item-reader.html): `FlatFileItemReader` and file reading mechanics.
- [Spring Batch — MultiResourcePartitioner API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/support/MultiResourcePartitioner.html): one resource per partition, `gridSize` ignored.
- [Spring Batch — Restarting a Step](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`/`ExecutionContext` and restarts.
- [AWS EFS — Performance Tips](https://docs.aws.amazon.com/efs/latest/ug/performance-tips.html): impact of file operation latency, small files, and metadata caching.
- [AWS EFS — Performance Specifications](https://docs.aws.amazon.com/efs/latest/ug/performance.html): latency, IOPS, throughput, and configuration limits.
- [Java 17 Files.move API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `ATOMIC_MOVE`, provider requirements, and exceptions.
- [Linux NFS — nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html): mount behavior, cache/attribute consistency, and NFS client semantics.
- [Linux NFS — nfsstat(8)](https://man7.org/linux/man-pages/man8/nfsstat.8.html): inspecting NFS client/server statistics.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): access modes, PVCs, and storage provisioning.

**Key takeaway:** a shared filesystem lets multiple Spring Batch workers access **the same set of files**, yet metadata operation latency, caching/network overhead, shared I/O quotas, and publish/restart semantics can become the true limit. **Lock down an immutable manifest, verify mount identity, isolate readers per `StepExecution`, group small files, protect outputs with staging/publishing, and measure both p95 open latency and aggregate throughput.** Add workers or switch storage tiers only after pinning down the true bottleneck and verifying zero lost or duplicated records under network faults and restarts.
