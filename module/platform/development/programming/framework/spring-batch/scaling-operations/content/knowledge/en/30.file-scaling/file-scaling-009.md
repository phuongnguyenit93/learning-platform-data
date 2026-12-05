# Object Storage and Remote Workers in Spring Batch

> **Chapter:** File scaling
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed processing models; measuring bottlenecks, ensuring thread safety, handling retry/restart, operating jobs, and choosing architectures based on real-world resources.

When a job processes terabytes of data and workers run across multiple machines or containers, `/data/import/orders.csv` on the manager **does not automatically exist on workers**. Attaching a network filesystem to every node can simplify getting started yet easily creates bottlenecks and deployment coupling. Object storage such as Amazon S3, Google Cloud Storage, or Azure Blob Storage is one option to **share input/output data via APIs** without requiring workers to share a disk.

However, replacing `File` with an `s3://...` URI **does not automatically make distributed batch processing correct**. Workers must access **the exact object version**, read the right data slice, maintain recoverable checkpoints, avoid overwriting another worker's outputs, and recover safely when **an upload succeeds but its reply is lost**. This lesson builds the model from **immutable manifest → partitioner → remote workers → output staging → reconciliation/publish**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **object storage**, shared filesystems, and pod-local disks; choose the right read strategy for large files and distributed workers.
2. Define an **immutable input manifest** with bucket/container, object key, version/generation, size, and checksum, then use it to build stable partitions.
3. Structure `Partitioner`, `ExecutionContext`, `@StepScope`, and `FlatFileItemReader` so each remote worker reads the exact object without depending on manager local paths.
4. Distinguish **per-file/object partitioning** from **byte-level HTTP Range GETs** and the risks of slicing CSV, UTF-8, gzip, or multiline formats.
5. Design output staging per partition/attempt, prevent duplicate writes, and **publish via manifest** rather than treating each PUT as a job-wide commit.
6. Handle checkpoints, retry/restart, redelivery, worker crashes, and ambiguous outcomes using fixed versions, unique operation keys, and reconciliation.
7. Tune worker counts around bandwidth, request rates, cost, disk, heap, connection pools, security, and observability; write fault-injection tests in a production-like environment.

## 1. Why Do Remote Workers Change How Files Are Managed?

In a single-machine environment:

~~~text
Manager JVM
  /data/orders/part-001.csv
  /data/orders/part-002.csv
          |
          +--> worker threads on the same machine can read this path
~~~

In Kubernetes or separate VMs:

~~~text
Manager pod       Worker pod A        Worker pod B
/data/import      /tmp/work-A         /tmp/work-B
      |                 |                   |
      +---------- no shared filesystem -------------------+
~~~

If the manager hands a worker `/data/import/part-001.csv`, that path is **local to the manager**, not a remotely resolvable data address. `@StepScope` and `ExecutionContext` only transport **parameters**—they never copy files across machines.

With object storage:

~~~mermaid
flowchart TB
    U["Upstream: create input objects"] --> OS[("Object storage<br/>immutable input versions")]
    U --> MF["Sealed input manifest"]
    MF --> M["Spring Batch manager<br/>Partitioner + JobRepository"]
    M --> Q["Partition requests<br/>broker / remote handler"]
    Q --> A["Worker pod A<br/>download/stream object A"]
    Q --> B["Worker pod B<br/>download/stream object B"]
    Q --> C["Worker pod C<br/>download/stream object C"]
    OS --> A
    OS --> B
    OS --> C
    A --> OUT[("Staged output objects / business DB")]
    B --> OUT
    C --> OUT
    OUT --> V["Reconcile + publish manifest"]
~~~

**The manager launches one logical job**; the manager step dispatches multiple worker `StepExecution`s. Every worker must be authorized to read its exact data from object storage. Shared metadata in `JobRepository` tracks progress and restarts; object storage stores payloads—it **does not replace the repository**.

## 2. How Object Storage Differs from a Filesystem

| Aspect | Local/NFS filesystem | Object storage |
| --- | --- | --- |
| Access | `File`, POSIX streams, and paths | API/SDK via bucket + object key |
| Identity | Path, inode/metadata depending on system | Bucket/container + key + version/generation if enabled |
| Partial file edits | Seek/append possible depending on FS | Usually replaces the object; never treat as a POSIX in-place append file |
| Reading a slice | `FileChannel.position(...)` or stream | HTTP Range GET if provider/object supports it |
| Rename/publish | Some filesystems support atomic rename on same volume | Usually **no general atomic rename**; copy+delete is not equivalent |
| Listing many files | Directory listing | Prefix listing and pagination; not an atomic multi-object snapshot |
| Latency | Usually low when data is close to CPU | Network latency, request overhead, and service limits |
| Shareability | Requires shared mount/volume | Workers with network access + proper credentials |
| Retries | Local I/O/volume errors | HTTP 429/5xx, timeouts, auth, version conflicts, throttling |

**Do not lump all providers into one semantic model.** Amazon S3 currently guarantees strong read-after-write consistency for PUT/DELETE and LIST per its documentation, yet that **does not create a multi-key atomic snapshot transaction**. Conditional writes, generation preconditions, range requests, and consistency guarantees must be verified against your **specific provider, region, and API**.

### A URI Is an Address, Not a Snapshot

~~~text
s3://orders-input/2026-11-25/part-0001.csv
~~~

This URI identifies an **object key**, but if a producer can overwrite that key, Worker A may read the old version while Worker B reads a new version on restart. Identical keys **do not prove identical bytes**.

Safer representation:

~~~text
provider      = S3
bucket        = orders-input
key           = 2026-11-25/part-0001.csv
versionId     = <locked object version ID>
sizeBytes     = 734003200
sha256Hex     = <SHA-256 of official bytes>
sourceVersion = orders-2026-11-25-v1
~~~

`versionId` applies to an S3 bucket with Versioning enabled; GCS uses `generation`, and Azure Blob offers versions/snapshots or ETag preconditions depending on configuration. If your provider or bucket lacks versioning, use **immutable keys scoped by content/run** with overwrite-prevention policies—and verify nothing mutates data after the manifest is sealed.

## 3. Using a Manifest to Freeze the Input Set

### Why Should `Partitioner` Not Call LIST Every Run?

Suppose the manager lists a prefix at 01:00, and upstream uploads a new file at 01:02. When a worker fails and the job restarts at 02:00, `Partitioner` calls LIST again and receives a different list. Logical partitions shift contents, invalidating saved checkpoints.

A **manifest** is the **verified complete list** of one input batch. Build the manifest after upstream uploads and validates all objects; the manager loads **the exact manifest version** bound to the `JobInstance`.

~~~json
{
  "manifestId": "orders-2026-11-25-v1",
  "createdAt": "2026-11-26T00:30:00Z",
  "schemaVersion": "orders-csv-v3",
  "recordCountExpected": 18000000,
  "objects": [
    {
      "partitionKey": "object-0000",
      "bucket": "orders-input",
      "key": "snapshots/2026-11-25/part-0000.csv",
      "versionId": "3HL4-example-version",
      "sizeBytes": 734003200,
      "sha256Hex": "sha256-of-exact-bytes"
    },
    {
      "partitionKey": "object-0001",
      "bucket": "orders-input",
      "key": "snapshots/2026-11-25/part-0001.csv",
      "versionId": "9hT4-example-version",
      "sizeBytes": 629145600,
      "sha256Hex": "sha256-of-exact-bytes"
    }
  ]
}
~~~

**Note:** `versionId`/`sha256Hex` values in the JSON are **illustrative placeholders**, not valid checksums. Real systems compute checksums from actual bytes and store them in the manifest.

### Minimum Manifest Contract

| Field | Role |
| --- | --- |
| `manifestId` / `sourceVersion` | Identifies the snapshot; stays constant across restarts |
| `schemaVersion` | Tells the reader which parser/mapping to use |
| `partitionKey` | Unique, stable logical partition name |
| `bucket` + `key` | Object location |
| `versionId` / `generation` | Pins bytes to a specific immutable version |
| `sizeBytes` | Detects alterations and supports partition sizing |
| `sha256Hex` or reliable checksum | Verifies integrity; never treat ETag as SHA-256 |
| `recordCountExpected` | Reconciles record counts when reliably provided by producer |
| `tenant/sourceSystem` | Data isolation and authorization |
| `compression` / `encoding` | Selects the right reader format |

### Safe Snapshot Creation Sequence

1. Upstream uploads each object to an immutable prefix/key and waits for **PUT/multipart complete** to succeed.
2. Read metadata; verify size, checksum, and permissions.
3. Build a manifest listing the **exact** objects belonging to the data period.
4. Publish **one manifest version/marker** last, under rules forbidding silent edits.
5. Pass `manifestId` or an immutable manifest pointer in **identifying `JobParameters`**.
6. Manager/workers **never expand the list via LIST** during execution or restarts.

Publishing one final manifest defines **the recognized dataset**, even though object storage itself lacks multi-object transactions. If an object in the manifest can still be deleted or overwritten, the manifest alone is insufficient: add versioning, retention/immutability, and validation.

### Which `JobParameters` Carry Identity?

~~~text
jobName        = importOrdersJob
businessDate   = 2026-11-25   (identifying)
manifestId     = orders-2026-11-25-v1   (identifying)
triggeredBy    = SCHEDULER   (non-identifying)
~~~

When retrying a failed job, **keep the exact same identifying parameters** to restart the same `JobInstance`. Never generate a new `run.id` or `manifestId` simply because a worker temporarily failed to download a file.

## 4. Choosing Partition Granularity: One Object or Multiple Objects?

Suppose a manifest contains 120 CSV files, 500 MB–4 GB each. A practical choice is **one object per worker `StepExecution`**. With millions of tiny objects, however, one `StepExecution` per object creates excessive metadata and request overhead.

| Partitioning mode | Best fit | Trade-off |
| --- | --- | --- |
| **One object → one partition** | Moderate object count, independently processable files | Severe size skew creates stragglers |
| **N objects → one partition** | Many tiny objects | Must checkpoint object index + record index and keep list fixed |
| **Byte-range → one partition** | Huge objects in splittable formats | Must align record boundaries; tricky with compression/encoding |
| **One shard/row group → one partition** | Parquet/columnar formats with split metadata | Reader must understand format/row groups |
| **Dynamic work queue** | Many objects/ranges with skewed workload | Needs atomic claims, lease/fencing, and restart reconciliation |

The goal is not forcing `gridSize` to equal object count; `gridSize` typically hints **concurrent worker count to the handler**, while the `Partitioner` decides how many logical partitions to emit based on your code and architecture.

**Data-driven decision:** with 500,000 1 KB files, creating 500,000 `StepExecution` rows is usually unsuitable. Group the manifest stably or use a dedicated queue/reader pattern, then measure `JobRepository` and object-store overhead.

## 5. `Partitioner` Reading Metadata from an Immutable Manifest

Java 17 / Spring Batch 5.x example: the `Partitioner` receives a **sealed list** instead of calling LIST whenever queried for partitions.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public record ObjectRef(
        String partitionKey,
        String bucket,
        String key,
        String versionId,
        String sha256Hex,
        long sizeBytes) {}

public final class ObjectManifestPartitioner implements Partitioner {

    private final List<ObjectRef> objects;

    public ObjectManifestPartitioner(List<ObjectRef> sealedObjects) {
        this.objects = List.copyOf(sealedObjects);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions =
                new LinkedHashMap<>();

        for (ObjectRef object : objects) {
            ExecutionContext context = new ExecutionContext();
            context.putString("partitionName", object.partitionKey());
            context.putString("bucket", object.bucket());
            context.putString("objectKey", object.key());
            context.putString("versionId", object.versionId());
            context.putString("sha256Hex", object.sha256Hex());
            context.putLong("sizeBytes", object.sizeBytes());

            ExecutionContext prior =
                    partitions.putIfAbsent(object.partitionKey(), context);
            if (prior != null) {
                throw new IllegalArgumentException(
                        "Duplicate partitionKey: " + object.partitionKey());
            }
        }
        return partitions;
    }
}
~~~

`ObjectRef` and `ObjectManifestPartitioner` are **two public types** and belong in separate Java files when implemented. `gridSize` is not used here to alter the list: the manifest determines the partitions, while the handler/executor bounds concurrency. With huge object counts, **group** them when creating the manifest/partition plan instead of emitting one partition per object.

### Invariants Across Restarts

~~~text
JobInstance + managerStep + partitionKey
    -> bucket/key/versionId/sha256Hex MUST NOT CHANGE
~~~

If `partition-0007` read `part-0007.csv` on the first run and `part-0098.csv` on restart, saved `ExecutionContext`/checkpoints are invalid. Never derive partition keys from mutable LIST ordering; use stable IDs recorded in the manifest.

A manifest list loaded from the database before running should also be **fingerprint-checked** on restart if upstream changes are possible. Never "re-tune partition counts" by altering the mapping of an existing `JobInstance` that already has executions.

## 6. How Do Remote Workers Read Objects?

Three common approaches:

1. **Stage to local disk**, then use standard `FlatFileItemReader`.
2. **Stream directly** from the SDK into a custom reader / custom `Resource`.
3. **Range GET / format-aware reader** for massive splittable objects.

### Choosing an Approach

| Criterion | Stage to disk | Direct SDK stream | Range / format-aware |
| --- | --- | --- | --- |
| Integration with standard file readers | Easiest | Needs adapter/resource | Needs specialized reader |
| Network retries | Decoupled from parsing; re-download as needed | Must handle mid-stream disconnects | Must retry by range + version |
| Record-level checkpoints | Standard `ItemStream`/reader on immutable bytes | Must maintain/reposition read offset on reopen | Must map checkpoint to offset/record |
| Local disk | Needs space per active partition | Minimal | Depends on buffers and format |
| Objects hundreds of GB | Can cost space and staging time | Avoids full disk copy, but restart is tricky | Strong if format is splittable |
| Complexity | Low to moderate | Moderate to high | High |

**Never assume Spring Batch's `FlatFileItemReader` understands `s3://bucket/key` as a local path.** It reads whatever `Resource` it is given; supported schemes depend on Spring/extensions configured. To integrate S3/GCS/Azure SDKs, use an explicit adapter or local staging—never pass a raw URI string hoping the framework downloads it automatically.

## 7. Example: Staging an S3 Object Version to Local Disk

A straightforward, testable pattern: **each worker** receives bucket/key/version/checksum, downloads the object to its own temp directory, verifies the checksum, and opens `FlatFileItemReader` on that local file.

~~~mermaid
flowchart LR
    E["StepExecutionContext<br/>bucket/key/version/hash"] --> S["S3 SDK GetObject<br/>exact version"]
    S --> F["Worker local temp dir"]
    F --> C{"SHA-256 matches?"}
    C -- "No" --> X["Fail worker<br/>never read corrupt data"]
    C -- "Yes" --> R["FlatFileItemReader<br/>ItemStream checkpoint"]
    R --> W["Processor / Writer"]
    W --> DB[("Business output / JobRepository")]
~~~

### 7.1. S3 SDK for Java v2: Checksum-Verifying Downloader

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import software.amazon.awssdk.core.sync.ResponseTransformer;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;

public final class S3VersionedStager {

    private final S3Client s3;
    private final Path stagingRoot;

    public S3VersionedStager(S3Client s3, Path stagingRoot) {
        this.s3 = s3;
        this.stagingRoot = stagingRoot;
    }

    public Path stageAndVerify(
            String bucket, String key, String versionId,
            String expectedSha256Hex) throws IOException {

        Files.createDirectories(stagingRoot);
        Path workDir =
                Files.createTempDirectory(stagingRoot, "batch-object-");
        Path file = workDir.resolve("input.csv");

        try {
            GetObjectRequest request = GetObjectRequest.builder()
                    .bucket(bucket)
                    .key(key)
                    .versionId(versionId)
                    .build();

            // Target path does not exist yet; SDK downloads exact object version.
            s3.getObject(request, ResponseTransformer.toFile(file));

            String actualSha256Hex = sha256Hex(file);
            if (!actualSha256Hex.equalsIgnoreCase(
                    expectedSha256Hex)) {
                throw new IOException(
                        "Checksum mismatch for staged input object");
            }
            return file;
        } catch (Exception error) {
            Files.deleteIfExists(file);
            Files.deleteIfExists(workDir);
            if (error instanceof IOException io) {
                throw io;
            }
            throw error;
        }
    }

    private static String sha256Hex(Path file) throws IOException {
        try {
            MessageDigest digest =
                    MessageDigest.getInstance("SHA-256");
            try (InputStream stream = Files.newInputStream(file)) {
                byte[] buffer = new byte[8192];
                int read;
                while ((read = stream.read(buffer)) != -1) {
                    digest.update(buffer, 0, read);
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }
}
~~~

This is a **learning example**; add the AWS SDK v2 `s3` dependency, configure/inject `S3Client`, supply credentials, and configure SDK retries/timeouts. Because it names the staged file `input.csv`, it targets uncompressed CSV objects; gzip or Parquet files require matching readers.

**Details to remember:**

- `Files.createTempDirectory(...)` creates an isolated folder per staging attempt so two workers never collide on one local path.
- `ResponseTransformer.toFile(file)` requires a **non-existent** target path. The code creates the work directory first without pre-creating the file.
- `versionId` works only when bucket versioning is properly enabled; never pass a guessed string derived from an ETag.
- Checksums come from a **trusted manifest** computed from **official bytes**. S3 `ETag` is **not** SHA-256 and is not always MD5, especially with multipart uploads or encryption.
- If downloading fails before the reader opens, the step must fail/retry per policy—**never skip all items** in the object.
- Clean up `workDir` once the reader closes / worker finishes; if the process is killed, use container-level cleanup or TTL jobs so ephemeral disk never fills up.
- Runtime SDK exceptions can arise in `stageAndVerify`; distinguish retryable network errors from permanent auth/version/checksum failures at the appropriate layer.

Never persist `stagingRoot`/`file` local paths as **cross-pod checkpoint state**. When a worker restarts on another node, the old path is gone; the new worker must re-download **the exact object version** and restore its valid read position.

### 7.2. `@StepScope` Reader Reading Metadata from `ExecutionContext`

~~~java
import java.io.IOException;
import java.nio.file.Path;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.FileSystemResource;
import org.springframework.beans.factory.annotation.Value;

public record OrderInput(String operationId, long amountMinor) {}

@Bean
@StepScope
FlatFileItemReader<OrderInput> ordersReader(
        @Value("#{stepExecutionContext['bucket']}")
        String bucket,
        @Value("#{stepExecutionContext['objectKey']}")
        String objectKey,
        @Value("#{stepExecutionContext['versionId']}")
        String versionId,
        @Value("#{stepExecutionContext['sha256Hex']}")
        String sha256Hex,
        S3VersionedStager stager) throws IOException {

    Path localFile = stager.stageAndVerify(
            bucket, objectKey, versionId, sha256Hex);

    return new FlatFileItemReaderBuilder<OrderInput>()
            .name("ordersReader")
            .resource(new FileSystemResource(localFile))
            .linesToSkip(1)
            .delimited()
            .names("operationId", "amountMinor")
            .fieldSetMapper(fieldSet -> new OrderInput(
                    fieldSet.readString("operationId"),
                    fieldSet.readLong("amountMinor")))
            .build();
}
~~~

Place `OrderInput` in its own Java file per language rules, and place the `@Bean` method inside a Spring `@Configuration` class rather than as a standalone top-level method. The reader uses Spring Batch's `ItemStream` to persist read position—**do not** build custom checkpoints from raw network offsets.

### Lifecycle and Cleanup

Because this is a **step-scoped bean**, it is instantiated when a worker runs with a matching `StepExecutionContext`. Staging may be invoked again on **restart**, and temporary files may be left behind after hard crashes.

Production workflows need to:

1. Download to a **worker-owned temporary directory** with disk quotas.
2. Validate object version, content hash, and schema before processing.
3. Open the reader, process chunks, and persist checkpoints to `JobRepository`.
4. Close the reader on step exit; remove the temp file via a cleanup listener/hook after closing or via workspace management.
5. If the worker/pod is killed, rely on ephemeral storage reclamation or background TTL cleanup scoped to validated paths.
6. When restarting on a new pod, re-download the exact same object version and resume using the persisted `ExecutionContext`.

Never delete a staged file while the reader/writer is using it, and never share one global temp filename across workers on the same pod. If a step uses multiple readers, assign each `ItemStream.name` **stably and uniquely within that `StepExecution`**.

## 8. Special Considerations for Direct Streaming

Staging an entire object does not fit 200 GB objects or pods with only a few GB of ephemeral disk. You can stream directly from object storage via SDK/HTTP, yet **restartability must be engineered**—it does not come for free just from having an `InputStream`.

~~~text
Remote GET stream
  -> parse records
  -> ItemProcessor
  -> ItemWriter
  -> chunk commit
  -> ExecutionContext checkpoint
~~~

### Questions a Custom Streaming Reader Must Answer

- If the socket drops at byte 2,000,000, where does the reader reopen from?
- Is the checkpoint a **byte offset**, record sequence, or logical source key?
- Can records resume cleanly on **UTF-8 / CSV quoting** boundaries?
- If the object is gzip-compressed, do compressed stream offsets map to record boundaries?
- Could the object version change between two HTTP GET calls?
- If the reader buffers ahead before commit, what could be lost or duplicated on restart?
- When a `StepExecution` fails mid-chunk, can the reader **reposition** cleanly?

**Never** implement a reader with a singleton `InputStream` shared across chunk threads; stream state and checkpoints will race. With one object per partition, one step-scoped reader per worker is far easier to control.

### Staging vs. Streaming?

- **Stage locally** if the file fits on disk and you want standard readers and simple restarts.
- **Stream** if disk is tight, data is sequential, and reopen/resume logic is verified.
- **Range GET** if the format is splittable and readers understand offsets and record boundaries.
- **Pre-split upstream** into moderately sized objects—usually simpler and more durable than slicing a massive CSV mid-flight.

## 9. Range GET: Never Slice CSVs at Arbitrary Byte Offsets

HTTP Range GET requests a byte interval:

~~~http
GET /snapshots/2026-11-25/huge.csv HTTP/1.1
Range: bytes=0-1048575
~~~

The header above is illustrative; SDKs/providers use their own syntax. The problem is that **records do not align with arbitrary byte boundaries**:

~~~text
...,"full name with newline
inside CSV field",125000,...
        ^
        byte boundary can land mid-quoted field
~~~

If Worker 1 reads `[0, 1MB)` and Worker 2 reads `[1MB, 2MB)`, the two workers can:

- Both parse the same record, or both drop it.
- Start mid-**UTF-8 multi-byte character**.
- Start inside CSV quotes or a multiline record.
- Miss the final record spanning the end boundary.

### When Is Byte-Range Splitting Safe?

Only when **both format and parser** let you locate record boundaries cleanly—for example:

1. Records strictly occupy **physical lines**, with no embedded newlines inside fields.
2. Workers seek to start offset, advance to the **next valid newline boundary**, and read past end offset just far enough to finish the final record starting inside their range.
3. Every record has a **single owner** via crisp start-inclusive/end-exclusive rules.
4. UTF-8/encoding is respected—never begin parsing mid-code-point.
5. Object version/checksum is pinned, and range length / `Content-Range` are verified.
6. Replay checkpoints rely on valid, unchanging record keys or offsets.

For CSVs with quoted newlines, you need a **format-aware parser** scanning from the start or a pre-built boundary index. Never trust `positionOfNextNewline` as a guaranteed record boundary.

### Gzip and Compressed Formats

Standard `.csv.gz` files are **not splittable by simple byte ranges**: compressed byte offsets do not map to decompressed record offsets. Instead:

- Compress smaller independent objects upstream.
- Use a supported, verified block-indexed/splittable codec.
- Use Parquet/ORC/columnar formats with row-group metadata when your pipeline and readers fit.
- Process a whole compressed file in one partition and scale by file count.

Never issue Range GETs into the middle of a gzip stream expecting `GZIPInputStream` to start from an arbitrary offset.

## 10. Remote Partitioning vs. Remote Chunking on Object Storage

The two architectures are often confused because both involve a manager and remote workers.

| Criterion | Remote partitioning | Remote chunking |
| --- | --- | --- |
| Who reads the object? | **Workers** usually read their partition's object/range | **Manager** usually reads input and splits chunks |
| Broker request payload | Worker `StepExecution` / partition context | Chunk items |
| Worker owns | Reader + processor + writer in worker step | Processor/writer over chunk requests |
| Traffic through broker | Mostly **work metadata**, not raw records | Can carry heavy **item payloads** |
| Fit for large object storage | Usually natural for independent files/objects | Can create a manager/network bottleneck |
| Checkpoints | Worker `StepExecution`/`ItemStream` per partition | Manager + request/reply/chunk state per design |
| Scaling | By partition plan, worker count, and capacity | By chunk flow, broker throughput, and worker consumers |

**Conditional conclusion:** when object storage holds many large files and workers can access them directly, remote partitioning avoids shipping **every item payload through the broker**. Remote chunking still shines when you need **a centralized reader** or your workflow is already built around chunk messaging.

Never claim remote chunking is "wrong" for object storage; evaluate manager reader throughput, message sizes, broker quotas, serialization overhead, consumer concurrency, restart semantics, and egress costs before deciding.

### The Manager Should Not Read Bytes Just to Dispatch Object Names

A partition request usually needs only:

~~~text
jobInstanceId
workerStepExecutionId
partitionName
manifestId
bucket / object key / versionId / checksum
~~~

This is a **logical envelope**, not a fixed Spring Batch Integration message class. Remote workers pull actual metadata from `StepExecution`/`ExecutionContext` via their adapter—never manually fabricate a new `StepExecution` from raw strings or invoke `JobLauncher` per object.

## 11. From Partitioner to Worker Step

In Spring Batch 5.x, a local manager configuration illustrating partition wiring looks like:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
Step objectManagerStep(
        JobRepository jobRepository,
        Partitioner objectManifestPartitioner,
        Step objectWorkerStep,
        TaskExecutor partitionExecutor) {

    return new StepBuilder("objectManagerStep", jobRepository)
            .partitioner(
                    objectWorkerStep.getName(),
                    objectManifestPartitioner)
            .step(objectWorkerStep)
            .gridSize(8)
            .taskExecutor(partitionExecutor)
            .build();
}
~~~

This is a **local partitioning sample** illustrating `Partitioner` and `gridSize`, **not a remote configuration**. Moving to remote partitioning requires Spring Batch Integration, message channels, request/reply transports, and a version-appropriate remote `PartitionHandler`. Workers must also define the worker step bean and connect to the shared `JobRepository`.

### Worker Step with a `@StepScope` Reader

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step objectWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderInput> ordersReader,
        ItemProcessor<OrderInput, OutputOrder> processor,
        ItemWriter<OutputOrder> writer) {

    return new StepBuilder("objectWorkerStep", jobRepository)
            .<OrderInput, OutputOrder>chunk(200, transactionManager)
            .reader(ordersReader)
            .processor(processor)
            .writer(writer)
            .build();
}
~~~

`OrderInput`, `OutputOrder`, `ordersReader`, processor, and writer are application-defined. When multiple worker JVMs execute concurrently:

- Each worker `StepExecution` receives its own **isolated `ExecutionContext`**.
- `@StepScope` enables late binding and per-step-execution state isolation.
- Never use a mutable singleton `currentObjectKey` mutated across workers.
- If **multi-threaded chunks run inside one worker `StepExecution`**, `@StepScope` **does not automatically make** a stateful reader thread-safe.
- Worker steps do not launch a new `JobExecution` per object; the manager coordinates executions under partitioning.

## 12. Object Storage Outputs: Never Treat PUT as a Job-Wide Commit

Suppose workers must produce 8 output files and publish the dataset. A common bug is all workers writing to or overwriting the exact same object key:

~~~text
Worker A -> PUT reports/orders.csv
Worker B -> PUT reports/orders.csv

Result may be the last version overwriting the prior result;
this is not a shared transactional append operation.
~~~

### Per-Partition Output Layout

~~~text
staging/
  jobInstance-100/
    partition-0000/
      attempt-501-701/part.csv
    partition-0001/
      attempt-501-702/part.csv

published/
  orders/2026-11-25/manifest.json
~~~

**Attempt keys** prevent workers from overwriting each other. They **differ from business operation keys**: two attempts can produce two staging objects for **the exact same logical data**, yet only one output is **accepted/published** after reconciliation.

### Safe Output Workflow

1. Each worker writes to its **own** partition/attempt object, never touching another worker's object.
2. Close the writer, complete the upload/multipart upload, and verify size, checksum, and record count.
3. Record a **partition output descriptor** holding partition name, input manifest ID, output key/version, checksum, status, and execution/attempt.
4. Reconcile all logical partitions: matching inputs, accurate counts, zero duplicate business operations; resolve any `FAILED`/`UNKNOWN` workers.
5. Select exactly one **accepted** output descriptor per logical partition according to policy.
6. Publish **one manifest/pointer** referencing only verified objects along with schema/`sourceVersion`.
7. Downstream reads via the **published manifest**, never by scanning everything under the staging prefix.

~~~mermaid
flowchart TB
    A["Worker A / attempt 1"] --> O1[("Staged object A1")]
    A2["Worker A / attempt 2"] --> O2[("Staged object A2")]
    B["Worker B"] --> O3[("Staged object B")]
    O1 --> R["Reconciliation / select winner"]
    O2 --> R
    O3 --> R
    R --> G{"Input/object/outcome checks pass?"}
    G -- "No" --> H["Fail publish; investigate"]
    G -- "Yes" --> M["Publish immutable manifest"]
    M --> D["Downstream readers"]
~~~

### No Multi-Object Atomic Rename

Some filesystems support atomic renames within one volume, whereas object storage generally **lacks** atomic renaming of **an entire set of objects**. `copy + delete` is not a transactional publish.

A single manifest/pointer updated via **conditional write / optimistic version check** can serve as the logical publication boundary depending on provider guarantees. When using a database as the publish registry, you can atomically transition a `PUBLISHED` row pointing to an immutable output manifest—keeping in mind that the output bytes themselves live outside the DB transaction and must be verified beforehand.

### Multipart Uploads, Versions, and Checksums

- Multipart uploads must **complete** cleanly before downstream reads them as finished artifacts.
- **Never assume** a multipart ETag equals a content MD5.
- If PUT/complete succeeds yet the worker loses the response, run **HEAD/GET and verify metadata/version/checksum** before re-uploading.
- Clean up aborted multipart uploads via lifecycle policies/orchestration.
- On a publish key where two managers could race, use **conditional create/update** where supported (such as `If-None-Match` or version/generation-match preconditions) rather than "last writer wins."
- Exact preconditions and atomicity guarantees must be verified against your provider API and version.

## 13. Writers and External Side Effects Need Separate Idempotency

An object storage PUT is an **external side effect** relative to a Spring Batch chunk transaction. If a writer uploads a file and `JobRepository` fails to persist the checkpoint afterward, retries will re-upload.

~~~text
Worker:
  uploads object O successfully
  broker/repository reply is lost
  StepExecution is retried/restarted
  re-uploads the same work unit
~~~

When object keys include the attempt, multiple **staging objects** may exist—which **does not create duplicate published data** as long as manifest publication picks a single valid winner. When keys point directly to final outputs and overwrite unchecked, data can be silently corrupted.

### Three Identity Levels to Maintain

| Identity | Example | Purpose |
| --- | --- | --- |
| `JobInstance` + `manifestId` | `ordersImport/2026-11-25/v1` | One logical input run |
| `partitionKey` | `object-0007` | One logical work unit, stable across restarts |
| **Business operation key** | `(tenantId, operationId)` | Ensures a business operation applies valid effects once |

`StepExecutionId` and attempt IDs help auditing and staging, yet change on restart. **Never** use them as business operation identities if retrying the same transaction could duplicate side effects.

### When Workers Write to a Database

Enforce unique constraints on business operation keys within transactions. When replaying the same key:

- Identical payload/semantics → idempotent no-op or return existing result.
- Conflicting payload → conflict; route to quarantine/reconciliation.
- Uncommitted operation → safely retry in a new transaction.

PostgreSQL example:

~~~sql
CREATE TABLE order_result (
    tenant_id VARCHAR(100) NOT NULL,
    operation_id VARCHAR(160) NOT NULL,
    manifest_id VARCHAR(160) NOT NULL,
    source_key VARCHAR(300) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    amount_minor BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

A unique constraint protects only **this business database**. If the writer also emits HTTP requests, Kafka events, or emails outside the transaction, enforce downstream idempotency or use a transactional outbox / durable operation intent plus reconciliation.

## 14. Checkpoints and Restarts When Workers Move Pods

`FlatFileItemReader` implements `ItemStream` and writes read state into `ExecutionContext` per the Spring Batch lifecycle when configured properly. After chunk commits, checkpoint metadata enables restarting near the last confirmed position.

~~~text
partitionName = object-0007
object        = bucket/orders/part-0007.csv
versionId     = immutable-version-123

JobExecution #501 / StepExecution #701:
  chunk 1..10 COMMIT
  chunk 11 crash before commit

JobExecution #502 / StepExecution #743 (restart):
  re-downloads exact object version
  opens reader from saved ExecutionContext
  resumes/replays uncommitted work
~~~

### What Must Remain Immutable

1. `manifestId` stays identical for the same `JobInstance`/restart.
2. `partitionName` maps to **the exact same object/range/format**.
3. Reader `name`/checkpoint key is stable—never derived from random pod UUIDs.
4. Source bytes and parsing schema remain unchanged.
5. Writers are idempotent for any replayed items.
6. Business output and metadata commit boundaries are explicitly understood.

### Never Persist Local Paths as Long-Lived Checkpoints

~~~text
JobExecution #501 on pod A: /tmp/batch-object-123/input.csv
JobExecution #502 on pod B: file does not exist
~~~

Checkpoints must bind to **source identity + logical position**; a new worker pod re-downloads the object and restores reader state. If you log local paths for debugging, treat them as ephemeral info **never used for recovery**.

### If the Object Was Deleted or the Version Is Unreadable

**Fail explicitly**—never silently fall back to reading the "latest version" at that key. Options:

- Restore the exact object version from retention/backups per policy.
- Reconstruct **identical bytes** and verify checksums if allowed by procedure.
- Cancel/lock the failed run, then intentionally create a **new snapshot/version and a new `JobInstance`**.

Never edit object keys or checksums inside an already-checkpointed partition's `ExecutionContext` just to force the job forward.

## 15. Network Errors and Ambiguous Outcomes Are Not Bad Records

Object storage over a network hits more transient errors than local disk:

| Error/signal | Category | Priority action |
| --- | --- | --- |
| HTTP 429 / 503 / throttling | Transient if provider documents retryability | Backoff + jitter + bounded retries |
| Connect timeout downloading object | Conditionally transient | Retry GET on same version; respect deadlines |
| GET dropped mid-stream | Transient | Re-download/reposition from verified checkpoint/range |
| 403 `AccessDenied` | Usually config/permissions | Fail fast, check identity/IAM; never skip |
| Missing object/version (404 or equivalent) | Broken input contract or unready object | Check manifest/publish; fail, never fall back to latest |
| Checksum mismatch | Data violates manifest | **Fail/quarantine artifact**; never process altered bytes |
| Range 416 | Invalid offset/range | Inspect plan/version/parser; never skip items |
| PUT timeout after sending | **Ambiguous** upload outcome | HEAD/GET/verify checksum and reconcile before re-PUTting |
| DB checkpoint commit failure | Uncertain metadata | Reconcile business outputs/`JobRepository` before restarting |
| Worker reply lost to manager | Worker may have committed | Deduplicate/reconcile; never blindly spawn a new `JobInstance` |

**Never use `skip(Exception.class)` to skip an unreadable file.** Permission errors or network outages do not prove every record in the object is invalid. Under widespread network faults, unbounded retries across 64 workers cause request storms; enforce circuit breakers and backpressure.

### Retry Policy by Operation Type

- **GET on immutable version**: safe to retry with the exact same key/version on transient failures, with bounded attempts and checksum/byte checks.
- **PUT to isolated staging key**: handle unknown outcomes via conditional writes or verifying object state before retrying.
- **Final manifest publish**: use atomic conditional updates / compare-and-swap via provider or registry—never last-writer-wins.
- **SQL business commits**: retry transactions only with proper idempotency/atomic writes.
- **External APIs**: retry with the same idempotency key and query status on timeouts.

## 16. Failure Windows Between Object Storage and `JobRepository`

Object storage does not participate in Spring Batch JDBC transactions. Consequently:

~~~mermaid
sequenceDiagram
    participant W as Remote worker
    participant S as Object storage
    participant R as JobRepository
    participant M as Manager
    W->>S: Upload result object
    S-->>W: PUT completed
    W->>R: Store checkpoint/StepExecution status
    W--xM: Reply lost / worker crash
    Note over M: Worker status uncertain
    M->>R: Reconcile StepExecution
    M->>S: Verify object version/checksum
    M->>M: Decide continue / retry / publish
~~~

Common failure cases:

| Crash point | Storage | Repository | Recovery |
| --- | --- | --- | --- |
| Before upload | No object | Step unconfirmed | Retry work unit |
| Mid-upload before complete | Possible incomplete multipart upload | Incomplete | Clean up/abort as appropriate; retry |
| After upload commit, before repository update | Object already exists | Possible stale checkpoint | Idempotent replay; verify and select right output |
| Repository wrongly marks completed before external write | No real output | Looks complete | **Incident**; inspect outputs before publishing |
| Manager loses reply after worker completes | Output may exist | Worker metadata may say `COMPLETED` | Reconcile; do not blindly duplicate uploads/operations |
| Publish marker written, operator gets timeout | Downstream may already see manifest | Manager unaware | Query/verify marker and contract; do not mint a second publish |

**There is no automatic two-phase commit** between object storage and `JobRepository` merely because code sits inside an `ItemWriter` or `@Transactional` method. Design **idempotent staging + verification + publishing**, anchored to a single source of truth for **final outcomes**.

## 17. Security, Access Control, and Secret Management

Remote workers need credentials for object storage. Hardcoding static credentials or leaking them into `ExecutionContext` or logs creates severe risk when scaling out to many pods.

### Principles

1. **Platform workload identity**: IAM roles for workloads, service accounts, managed identities, or equivalent.
2. Workers receive **read-only** access to required input buckets/prefixes, and **write** access only to isolated output prefixes when needed.
3. Managers may need only manifest reads and partition dispatch permissions—not necessarily `GET` on every data object.
4. Apply least privilege per namespace, tenant, and environment.
5. Enforce TLS, encryption at rest, and managed keys (KMS/CMEK where regulated).
6. Never put access keys, secrets, session tokens, or sensitive presigned URLs into `ExecutionContext` or logs.
7. Control network egress, private endpoints, firewalls, and DNS per cloud environment.
8. Audit access, credential expiry, key rotation, and version-access conditions.

### Are Presigned URLs Suitable as Input Identities?

Presigned URLs can expire mid-job or before a restart. They are **temporary access mechanisms**, not stable object identities. If you use presigned URLs, mint fresh URLs on demand for **the exact same bucket/key/version** through an authorized service—never store expiring URLs as durable checkpoint state.

### Never Leak Data in Logs

Object keys can embed tenant/customer IDs or sensitive attributes. Log `partitionName`, `manifestId`, error codes, and sanitized keys/hashes; reserve richer detail for properly restricted audit stores. Never log raw CSV lines, payment payloads, or object contents during retries.

## 18. Optimizing Throughput and Cost

Object storage scales request concurrency well, yet **bandwidth, latency, request quotas, network paths, and worker resources** remain finite.

### Rough Capacity Estimation

Example with 800 objects averaging 1.5 GB each:

~~~text
Total input bytes ≈ 1,200 GB (illustrative decimal units)

32 workers, each downloading steadily at 25 MB/s:
  theoretical aggregate ≈ 800 MB/s

Theoretical transfer time:
  1,200,000 MB / 800 MB/s ≈ 1,500 s
  ≈ 25 minutes
~~~

This is **not** real job runtime. It omits CSV parsing, CPU, shared bandwidth, contention, checksum verification, disk writes, request setup, retries, DB writes, object size skew, and throttling. If 32 workers contend on one NAT gateway or one database, actual throughput drops dramatically.

### Common Bottlenecks

| Bottleneck | Symptoms | Remediation |
| --- | --- | --- |
| Bandwidth / network egress | Low worker CPU, high download latency | Co-locate workers in bucket's region, scale network capacity, measure throughput |
| Too many tiny objects | Request overhead, `StepExecution` bloat | Group objects, batch manifests, trim metadata overhead |
| Skewed giant objects | One worker runs far longer than others | Pre-shard objects upstream, or use format-aware ranges |
| Pod ephemeral disk exhaustion | `No space left on device` | Bound staging, clean up promptly, stream, or size disks appropriately |
| CPU parsing / decompression | High CPU while network has headroom | Optimize parser, compression/format, add controlled workers |
| Database writer saturation | Rising pool waits, lock waits, rollbacks | Batch writes, tune indexes, key-partition writes, rate-limit |
| Object storage throttling | Rising HTTP 429/503 and retries | Bounded exponential backoff + jitter, lower concurrency |
| Hot `JobRepository` | Slow `StepExecution` updates | Eliminate tiny partitions, tune pools and metadata |
| Slow broker request/reply | Remote lag, idle workers | Measure middleware capacity/correlation; keep payloads slim |

### Do Not Crank Every Concurrency Knob to Maximum

~~~text
active manager JobExecutions
    × active partitions per job
    × chunk threads per worker
    × concurrent GET/PUT per worker
~~~

This is a **load amplification factor**, not an exact connection counter. Cap concurrency at the launcher, partition handler, worker consumers, HTTP SDK connection pools, and DB connection pools based on benchmarks.

### Co-Locate Workers with Data

Cross-region data transfers raise latency and egress charges; moving terabytes across regions or clouds hurts both budgets and SLAs. Consider:

- Running workers in the same region/network locality as storage.
- Using private endpoints/VPC peering where appropriate.
- Pre-processing/sharding where data is generated.
- Compression when CPU decompression cost pays off in bandwidth savings.
- Avoiding repeated downloads on retries using checksum- and lifecycle-verified staging/caching.

Never cache the "latest object" by key alone while ignoring version/checksum; stale caches silently serve corrupt or outdated data.

## 19. Observability: Tracking Individual Objects and Partitions

Logs should correlate:

~~~text
jobName
jobInstanceId / jobExecutionId
manifestId
partitionName
workerStepExecutionId
workerPodId
bucket + sanitizedObjectKey + versionId
chunkCommitCount / readCount / writeCount / rollbackCount
objectDownloadBytes / time / retryCount
outputObjectKey / checksum / publishStatus
~~~

### Example Structured Log

~~~json
{
  "event": "object_download_verified",
  "jobExecutionId": 502,
  "stepExecutionId": 719,
  "partitionName": "object-0007",
  "manifestId": "orders-2026-11-25-v1",
  "sourceBytes": 734003200,
  "elapsedMs": 42000,
  "checksumVerified": true,
  "workerId": "orders-worker-b"
}
~~~

This is an **illustrative log contract**. MDC/structured logging includes only fields populated by your application or instrumentation. Remote workers must reconstruct `partitionName` from `StepExecutionContext`; manager `ThreadLocal`/MDC state does not cross brokers automatically.

### Key Metrics

| Metric | Purpose |
| --- | --- |
| `object_get_requests_total`, retries | Track network request rate |
| `object_download_bytes_total` | Actual read throughput |
| `object_download_duration_seconds` | Spot stragglers and latency spikes |
| `object_checksum_mismatch_total` | Catch integrity incidents |
| `staging_disk_bytes` | Prevent disk exhaustion |
| `active_partition_workers` | Actual live concurrency |
| `partition_duration_seconds` | Surface data skew and bottlenecks |
| `chunk_rollback_total` | Track transaction failures/retries |
| `output_publish_conflict_total` | Detect competing attempts/managers publishing |
| `staged_objects_pending_cleanup` | Track orphaned crash artifacts/costs |
| `reconciliation_mismatch_total` | Guard final data correctness |

Never attach every full object key, `StepExecutionId`, or source row ID as a long-lived time-series metric label: cardinality will explode. Use structured logs/audits for per-object lookups, and aggregate metrics by job, storage region, status, size bucket, and error class.

## 20. Testing Object Storage and Remote Workers

Unit-testing parsers alone is insufficient. Verify **versioning, SDK wiring, transactions, restarts, and remote deployment**.

### 20.1. Testing the Manifest and Partitioner

Verify:

1. Two objects with distinct partition keys produce two accurate contexts.
2. Duplicate partition keys fail loudly rather than overwriting silently.
3. A fixed manifest yields **the exact same map** across repeated calls/restarts.
4. Bucket/key/version/checksum and `sourceVersion` bind accurately.
5. Manifest mutation mid-job is rejected rather than updating stale contexts.
6. Large object counts enforce tested grouping/limits rather than spawning unbounded `StepExecution`s.

Illustrative test:

~~~java
@Test
void partitionerTruyenDungObjectVersion() {
    ObjectRef ref = new ObjectRef(
            "object-0007",
            "orders-input",
            "snapshots/2026-11-25/part-0007.csv",
            "version-abc",
            "0123456789abcdef",
            4096L);

    ObjectManifestPartitioner partitioner =
            new ObjectManifestPartitioner(List.of(ref));

    Map<String, ExecutionContext> parts =
            partitioner.partition(8);

    assertEquals(1, parts.size());
    assertEquals("version-abc",
            parts.get("object-0007").getString("versionId"));
    assertEquals("orders-input",
            parts.get("object-0007").getString("bucket"));
}
~~~

This test needs JUnit 5 and `List`/`Map`/`ExecutionContext` imports; the sample checksum is not a valid SHA-256 hex string, so it **tests only metadata propagation**, not checksum verification by the downloader.

### 20.2. Integration Testing Against Compatible Object Storage

Use **LocalStack/MinIO** or a dedicated test bucket to validate SDK wiring. Keep in mind emulators **do not always replicate** production cloud versioning, IAM, conditional writes, consistency, and throttling accurately.

A valuable test flow:

1. Upload a sample CSV object and lock its exact version/generation.
2. Compute SHA-256 from the source bytes.
3. Have the stager download that exact version and assert bytes/checksum.
4. Overwrite the key with different bytes; assert the worker still reads **the pinned version**, or fails clearly if that version is gone.
5. Supply a wrong checksum; assert the worker fails **before writing business output**.
6. Delete the referenced version; assert it never falls back to latest.
7. Simulate dropped object streams and bounded retries.
8. Verify temp-file cleanup on step exit; also test killing a pod/process to verify out-of-listener cleanup.

### 20.3. Testing Without Any Shared Filesystem

Run manager and workers in **separate containers/nodes**. Give the manager only the manifest and zero local CSVs. Verify workers still fetch and read inputs using object-store credentials/SDK.

Never treat an integration test running manager and workers in **the same JVM** as proof of remote file access—it may accidentally pass via a shared local dev path.

### 20.4. Testing Restart on a Different Pod

~~~text
Worker pod A:
  downloads object version v1
  commits 4 chunks
  crashes during chunk 5

Worker pod B (restart same JobInstance):
  re-downloads exact version v1
  restores reader checkpoint
  finishes remaining items
~~~

Expectations:

- Zero reliance on `/tmp/...` from pod A.
- Never reads "latest version" even if the source key was overwritten.
- Zero dropped or duplicated business operations after replay.
- New `StepExecution` has a new ID while keeping the same logical partition name.
- `JobRepository` and output manifest confirm clean success.

### 20.5. Fault-Injection Matrix

| Injected fault | Expected behavior |
| --- | --- |
| Object missing when manager builds manifest | Broken manifest is never sealed |
| Object deleted after manifest | Worker fails on missing version; never swaps input blindly |
| Object key overwritten | Reads pinned version/generation or fails |
| Checksum mismatch | Corrupt bytes never processed; alert raised |
| GET timeout, then recovery | Retries exact object version with clean checkpoint |
| GET drops mid-file | Safely re-downloads/resumes without dropping records |
| CSV record contains quoted newline | Partitioning never splits mid-logical record |
| Non-splittable gzip | Never issues arbitrary Range GETs that break parsing |
| Worker pod runs out of ephemeral disk | Fails/applies backpressure; never writes partial outputs |
| Two workers execute same logical partition | Claim/metadata + business idempotency stop duplicates |
| Worker uploaded output, reply lost | Reconcile staged object before resolving duplicate attempt |
| PUT times out after server commit | HEAD/GET verify before retrying with new key |
| Two managers publish manifest simultaneously | Conditional publish blocks last-writer-wins |
| Aborted multipart upload | Cleanup policy detects and aborts |
| `JobRepository` commit fails after output | Restart creates zero duplicate business effects |
| 403 `AccessDenied` / expired credentials | Fails/alerts; never skips the entire object |
| Cross-region egress or request throttling | Metrics surface bottleneck; bounded retry/backoff engages |
| Manifest modified between restarts | Mismatch detected; never silently remaps partitions |

### 20.6. Spring Batch Integration Tests

With `spring-batch-test`, you can:

1. Seed an immutable manifest fixture, test object store, and business DB.
2. Launch the job with a specific identifying `manifestId`; verify the manager creates worker `StepExecution`s and contexts.
3. Inject an intentional failure after several chunks commit; inspect status and checkpoints.
4. Restore the resource and restart **the exact same `JobInstance`** without minting a new identifying run ID.
5. Query business outputs by unique operation key and verify against manifest/source record keys and expected checksums/amounts.
6. If the job writes output objects, assert **only one published manifest** references valid staged objects.
7. Check per-partition counters and logs without mistaking `writeCount` for newly inserted rows when writers are idempotent.

## 21. Incident Runbook for Remote Object Workers

1. **Pin down identity:** `JobInstance`, identifying `manifestId`, `partitionName`, bucket/key/version/checksum, and worker `StepExecutionId`.
2. **Inspect metadata:** worker `COMPLETED`/`FAILED`/`STARTED` status, checkpoints, rollback/commit counts, and manager reply state.
3. **Verify the object:** does the version/generation exist, do size/checksum/schema match, and does the worker have read permissions?
4. **Inspect runtime health:** does the pod have sufficient disk, heap, bandwidth, DNS, TLS, and SDK connection pool capacity?
5. **Classify the error:** 403, 404, 429, 503, timeout, checksum mismatch, 416 range, or data parse error?
6. **Locate the commit boundary:** input GET, DB writer, output PUT/multipart complete, `JobRepository` checkpoint, or publish manifest?
7. **Separate infra errors from bad records:** never skip valid data because of an object-store outage.
8. **Check for lingering old workers:** is a process still running despite manager timeouts? Are there unconfirmed staging objects or HTTP side effects?
9. **Restore the source:** use only the **pinned object version**; if lost, restore from backup or create an intentional new snapshot per policy.
10. **Restart properly:** preserve `JobInstance`/manifest/partition mappings; check for prior committed effects before replaying.
11. **Reconcile:** source record set vs. unique business operations/quarantine, record counts, checksums, and selected staged outputs.
12. **Publish under control:** write the final manifest/pointer only when all invariants pass and no critical `UNKNOWN` states remain.
13. **Clean up afterward:** ephemeral staged files, aborted multipart uploads, and superseded attempt outputs per retention/audit policy.
14. **Harden operations:** update concurrency benchmarks, retry budgets, IAM/credentials, alerts, and add a fault-injection regression test.

### What Never to Do

- Swap `versionId` to latest without creating a new `JobInstance`/manifest.
- Raise `skipLimit` to skip a whole object on a 403 or network failure.
- Send manager local paths to remote pods expecting a durable address.
- Have multiple partitions overwrite the same output key with raw PUTs.
- Delete prior attempts' staging objects before reconciliation finishes.
- Publish by having downstream `LIST` everything in the staging prefix.
- Treat S3 ETags as universal SHA-256 checksums across multipart objects.
- Re-launch the job with a fresh identifying timestamp merely because a remote worker reply was lost.

## 22. Case Study Exercise: 600 Files Across 24 Remote Workers

An organization ingests **600 CSV objects** nightly from S3, 200 MB–3 GB each. The job uses Spring Batch remote partitioning with 24 worker pods. The manager builds a `Partitioner` by calling `ListObjects` and numbering `partition-0 ... partition-599`. Workers read `/mnt/import/part-x.csv` sent by the manager. All workers upload outputs to the exact same key `reports/daily.csv`.

On the first run:

- 480 partitions complete.
- One worker is killed after uploading its output but before the manager receives the reply.
- Several source objects are overwritten by the producer mid-job.
- On restart, the manager calls LIST again and object order shifts; `partition-127` reads a different object.
- Two workers overwrite `reports/daily.csv`, losing large portions of the report.
- An operator suggests adding `skip(Exception.class)` for unreadable files so the job finishes `COMPLETED`.

**Questions:**

1. Why is a local path sent by the manager not a valid address for remote workers?
2. Why does re-calling LIST on restart break checkpoints even when `partitionName` stays unchanged?
3. Which fields must be recorded in the sealed input manifest?
4. How should `versionId`/`generation` and checksums prevent reading overwritten inputs?
5. If CSVs contain quoted multiline records, can you split by arbitrary byte ranges?
6. After a worker uploaded output and lost its reply, what must you check before retrying?
7. Why do multiple PUTs to one `daily.csv` fail to produce a merged report?
8. What output staging/publish design protects all 600 partitions and guarantees downstream sees only complete results?
9. On restart, which metadata must stay fixed and which may change?
10. Which metrics, tests, and runbooks are needed before scaling up to 48 workers?

**Answer guidance:** The manager must construct a sealed manifest containing logical partition key, bucket/key, object version/generation, size, checksum, and schema/`sourceVersion`. Remote workers use an SDK to fetch the pinned object, staging or streaming through a checkpointed reader—never assuming a shared filesystem. Partition mappings must stay immutable across restarts. Quoted multiline CSVs cannot be split arbitrarily by newline bytes. Workers write each attempt/partition to an isolated object key; a reconciler verifies checksums and record counts, picks one winning output per partition, and publishes **one final manifest/pointer**. After an upload with a lost reply, verify existing objects and business operations rather than blindly overwriting. Object-store/infra errors are not bad items—retry, fail, or reconcile rather than skipping. Benchmark network/disk/DB/metadata and test worker crashes, overwrites, mismatches, and duplicate requests.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and scaling patterns.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking and remote partitioning.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, and checkpoints.
- [Spring Batch Reference — Flat File Item Readers and Writers](https://docs.spring.io/spring-batch/reference/readers-and-writers/flat-files/file-item-reader.html): `FlatFileItemReader` and record reading.
- [Spring Batch Reference — JobRepository Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `StepExecution`, counters, and recovery metadata.
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): late binding metadata inside `@StepScope` workers.
- [AWS SDK for Java v2 — Amazon S3 GetObject](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/examples-s3-objects.html): downloading objects via SDK and APIs.
- [Amazon S3 — Strong Consistency](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html#ConsistencyModel): read-after-write and LIST consistency in S3.
- [Amazon S3 — Object Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html): `versionId` and accessing object history.
- [Amazon S3 — Checking Object Integrity](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity.html): checksums, multipart uploads, and ETag caveats.
- [Amazon S3 — Conditional Requests](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-requests.html): preconditions against overwrites and races on PUT.
- [Google Cloud Storage — Object Versioning](https://cloud.google.com/storage/docs/object-versioning): generation/version semantics.
- [Azure Blob Storage — Versioning](https://learn.microsoft.com/en-us/azure/storage/blobs/versioning-overview): object versions and snapshots.

> **Key takeaway:** **object storage shares bytes; Spring Batch shares metadata and progress; business idempotency protects final side effects.** To run remote workers safely, use **sealed manifests, pinned object versions/checksums, immutable partition mappings, checkpointed readers**, concurrency bounded by network/DB/disk, and **output staging + manifest publication after reconciliation**. Never shift inputs to "latest," never send manager local paths to remote workers, and never treat a single PUT or reply as a job-wide atomic transaction.
