# Evaluating the Costs of Many Small Files or Very Large Directories

## Lesson Objectives

Storing each record in its own file looks simple: the filename is the key, file contents are the value, and Java reads and writes via `Path`, `Files`, or `FileChannel`. Yet when record counts climb into the millions, the dominant cost is no longer payload bytes. Every file also carries metadata, a directory entry, open/close calls, permission checks, block allocation, backup, scanning, cleanup, and file-handle overhead.

A directory containing hundreds of thousands or millions of files can also make listing, backup, restore, deployment, antivirus scans, and operations expensive. Performance depends on the filesystem, storage device, caches, directory structure, and workload. There is no universal file-count threshold valid for every system.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, you must evaluate the total cost of file-based storage rather than benchmarking only a single read/write call. This lesson helps identify when to keep separate files, when to shard directories, and when to pack multiple records into indexed segments/containers.

This lesson covers:

- Metadata overhead and fixed per-file costs.
- Why many small files consume disproportionate storage and IOPS.
- Costs when a single directory grows huge in entry count.
- Impacts on open/close, stat, directory scans, backups, and deletes.
- Sharding directories by hash, key range, or time.
- When to pack records into segment/pack files.
- Java NIO patterns for directory traversal and batch reading.
- Benchmarking, capacity estimation, and layout decisions.
- Limits around portability, file handles, and durability.

Java examples in this lesson target Java 11 and above.

## 1. Cost Is More Than Payload Bytes

Suppose an application stores one million records, each with a 200-byte payload. Total payload size is only roughly 200 MB. If each record lives in its own file, the system must also manage one million filenames and their corresponding metadata.

Actual costs can include:

- Directory entries storing names and file references.
- File metadata such as inodes or MFT records depending on the filesystem.
- Block allocation and slack space inside the trailing block.
- Journal/metadata updates on create, rename, or delete.
- Open/close calls and permission checks.
- Cache pressure from numerous metadata objects.
- Backup catalogs, restore manifests, and replication bookkeeping.
- Antivirus scanners, indexers, and ops tools touching each file.
- File handles and open-file limits.
- Metadata and directory-entry sync overhead when durability is required.

Thus, 200 MB of payload does not mean the store needs only 200 MB or behaves like a single 200 MB file.

## 2. Per-File Cost Model

A general model:

\[
TotalCost \approx PayloadCost + FileMetadataCost + DirectoryCost + OperationalCost
\]

Where:

- `PayloadCost`: content bytes and allocated blocks.
- `FileMetadataCost`: fixed or semi-fixed metadata per file.
- `DirectoryCost`: cost to maintain, look up, and enumerate entries.
- `OperationalCost`: backups, scans, open/close, cleanup, replication, and monitoring.

This model guides reasoning and capacity estimates rather than serving as an exact formula across all filesystems. Metadata may reside in inode tables, MFTs, B-trees, directory indexes, or other structures; some filesystems pack small files or optimize metadata internally.

## 3. Why Can Small Files Consume Far More Space Than Their Payloads?

Filesystems commonly allocate storage in blocks or clusters. A file smaller than one allocation unit can still occupy a minimum block footprint in addition to metadata.

Illustrative example:

| Payload per File | File Count | Total Payload | If Each File Takes at Least 4 KiB |
|---:|---:|---:|---:|
| 100 B | 1,000,000 | ~95.4 MiB | ~3.81 GiB |
| 1 KiB | 1,000,000 | ~976.6 MiB | ~3.81 GiB |
| 3 KiB | 1,000,000 | ~2.79 GiB | ~3.81 GiB |

This table illustrates internal fragmentation assuming a 4 KiB allocation unit. Actual space usage also depends on compression, sparse files, filesystem features, metadata, and how OS tools report disk usage.

Never sum logical file sizes and assume that equals disk consumption. Measure both logical size and allocated size.

## 4. Metadata Overhead Scales with File Count

Even an empty file requires metadata and a directory entry. If an application creates numerous marker, lock, progress, or tiny record files, metadata can become substantial.

For example, a store with:

- 2 million record files.
- 2 million checksum sidecars.
- 2 million metadata sidecars.
- 50,000 temporary files left by retries or crashes.
- Thousands of backup chunk files.

The filesystem object count can be several times larger than the logical record count.

One way to cut overhead is embedding small metadata inside record headers or batch manifests/pack indexes rather than creating multiple sidecar files, if format and update protocols permit.

## 5. Lookup Costs in Large Directories

To open a file by path, the filesystem resolves each path component. Directories may use linear lists, hashing, or balanced trees depending on implementation. Neither assume lookups are always O(1), nor assume every filesystem scans the entire directory linearly.

Even with indexed directory lookups, huge directories can still cause:

- Many metadata pages needing reads.
- Directory index cache misses.
- Slow directory enumeration.
- Sluggish listing/management tooling.
- Heavy entry counts during backup/restore.
- Contention when multiple processes create/delete files in the same directory.
- Filename management and collision costs.

Benchmark on your actual target filesystem and platform. Results across NTFS, ext4, XFS, APFS, or network filesystems can vary markedly.

## 6. Directory Lookup vs. Directory Enumeration Are Different Workloads

Opening a file whose name you already know differs from listing every file in a directory.

- Point lookup: resolves one specific filename.
- Enumeration: sequentially reads all directory entries.
- Recursive walk: traverses nested subdirectories and files.
- Filtered scan: enumeration plus inspecting metadata or contents per file.

A strong directory index speeds up point lookups without making enumeration free. When backup or cleanup must inspect every entry, total work still scales with object count.

Benchmarks must model the right operation. Do not time `Files.exists` on a known filename and treat it as representative of backing up the entire directory.

## 7. File Open/Close Has Fixed Overhead

Each file open may require:

- Path resolution.
- Permission and file-type checks.
- Creating a process file descriptor/handle.
- Allocating or retrieving a channel object.
- Updating reference counts and metadata caches.
- Coordinating with lifecycle/rotation if managed by the store.

If records are only 80 bytes yet every lookup opens and closes a separate file, open/close overhead can dwarf payload read time.

You can consider keeping channels open for frequently accessed files, provided you manage:

- File descriptor limits.
- Rotation and file replacement.
- Invalidation when generations change.
- Closing channels on shutdown.
- LRU or bounded channel caches.
- Cross-process locks and access rights.

Never keep all one million files open simultaneously.

## 8. File Descriptor and Handle Limits

Every open file consumes OS resources. Unix-like systems enforce per-process/user descriptor limits; Windows manages handles via its own limits. Containers and service managers impose limits too.

An unbounded channel cache can trigger open-file errors as load scales. Use bounded caches and monitor:

- Current open channels.
- Peak open channels.
- Open failures.
- Channel eviction counts.
- File-open latency.
- Reopen counts.
- Process handle counts if exposed by the OS.

Never raise OS limits before ruling out leaks or unbounded cache designs. Raising limits only postpones failures without fixing the root cause.

## 9. File Metadata Cache and OS Page Cache

Multiple caching tiers exist:

- Application caches holding records/indexes/channels.
- JVM heap holding metadata objects.
- OS page cache holding data pages.
- Filesystem caches holding directory/inode/MFT metadata.
- Storage device internal caches.

A file read can look fast because both metadata and payload already sit in caches. When datasets exceed RAM or after restarts, costs change dramatically.

Distinguish warm-cache from cold-ish workloads. Closing a `FileChannel` does not necessarily purge OS caches. Never call a warm-cache benchmark disk performance.

## 10. Many Small Files Inflate Backup Costs

File-level backups may process each object through:

1. Enumerating directory entries.
2. Reading attributes.
3. Opening the file.
4. Copying the payload.
5. Computing checksums.
6. Writing catalog/metadata.
7. Closing the file.

With tiny files, metadata and open/close times can surpass byte-copy time. One million 100-byte files can take far longer to back up than one large file carrying the same total payload.

Incremental backups must also detect changed files. Relying on filesystem timestamps makes change detection vulnerable to timestamp resolution and filesystem semantics. Use manifests/generations or change logs when strong consistency is required.

## 11. Restore and Cleanup Can Cost Even More Than Backup

Restoring millions of files creates directory entries, allocates metadata, and writes payloads. Cleanup must enumerate and delete each file or subtree.

These operations can:

- Create metadata write amplification.
- Lengthen incident recovery times.
- Prolong maintenance windows.
- Multiply exposure to permission errors or open-file locks.
- Trigger heavy antivirus/indexer activity.
- Leave extensive partial state if crashes occur mid-way.

Packing records into segments lets copy/delete operate on far fewer objects, provided an index and recovery protocol exist for inner records.

## 12. Sidecar Files Multiply Object Counts

One record might carry:

~~~text
customer-42.data
customer-42.idx
customer-42.sha256
customer-42.lock
customer-42.meta
~~~

With five files per record, one million records create five million filesystem objects. Several sidecars can often be replaced by headers/trailers inside the data record, batch manifests, or shared indexes.

However, folding metadata into data files complicates in-place updates and atomicity. Weigh total overhead against consistency requirements rather than blindly minimizing file counts.

## 13. When Are Individual Files Still Suitable?

Individual files offer advantages:

- Easy identification and inspection per record.
- Independent atomic replacement per object.
- Corruption in one file does not necessarily affect other records.
- Easy per-object permissions or storage placement.
- Simple selective backup/restore at moderate scale.
- Observable with standard OS tooling.

Separate files work well when:

- Record count stays moderate for measured workloads.
- Records are relatively large.
- Key-level access rates are high and independent.
- Individual objects are updated/replaced frequently.
- Directories use sensible sharding.
- Backups and cleanup are tested at target scale.

Never switch to container files simply because file counts look large without first measuring actual bottlenecks.

## 14. Directory Sharding to Cap Entries per Directory

A common layout partitions files into subdirectories using key hashes.

Example:

~~~text
store/
  records/
    00/
    01/
    02/
    ...
    ff/
~~~

Using the first two hex characters of a hash yields up to 256 shards. Across one million uniformly distributed records, each shard averages about 3,906 files.

Actual counts depend on key distribution and hash quality. Skewed keys or poor hashes unbalance shards.

Sharding lowers entries per directory, but does not reduce total file count, total metadata, or whole-store backup effort.

## 15. Choosing Shard Count

With N files and S balanced shards, average files per shard is:

\[
FilesPerShard \approx \frac{N}{S}
\]

Example with N = 4,000,000:

| Shard Count | Average Files/Shard |
|---:|---:|
| 256 | 15,625 |
| 1,024 | 3,906 |
| 4,096 | 977 |
| 16,384 | 244 |

Larger S shrinks each directory while adding directories, directory metadata, and path depth. No single S fits all cases. Measure enumeration, lookups, backups, and operational manageability.

## 16. Shard by Hash, Range, or Time?

| Strategy | Advantages | Limitations |
|---|---|---|
| Hash prefix | Fairly even distribution with good hashes | Hard to scan key ranges |
| Key range | Convenient range scans | Hot ranges can skew load |
| Time bucket | Easy daily/monthly retention | Current bucket becomes hot |
| Tenant/customer | Easy per-tenant isolation and backup | Large tenants create hot shards |
| Hybrid | Combines query and operational needs | More complex rules |

Choose shard keys around query patterns and data lifecycles. If most operations look up by customer ID, hashing customer ID fits well. If monthly purging dominates, time buckets simplify retention.

## 17. Use Stable Hashes for Path Construction

Never use `String.hashCode()` as a persistent locator when formats must remain stable across implementations or languages. Use a format-defined hash such as SHA-256 or a versioned stable hash.

Example deriving a shard from the first byte of SHA-256:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static String shardFor(String key) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(key.getBytes(StandardCharsets.UTF_8));

        return String.format("%02x", digest[0] & 0xff);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable in runtime", e);
    }
}
~~~

Changing the hash algorithm or key normalization alters shard mappings. Store shard schemes/versions in metadata and maintain a migration plan before changing them.

## 18. Never Let Raw Key Strings Control Paths

User-supplied keys can contain slashes, backslashes, dots, or special characters. Never concatenate raw keys directly into paths.

Use safe encodings/IDs or hashed keys, keeping the original key inside the record for verification. When opening files, still resolve under the root and validate against symbolic links and path traversal.

Shard hashes do not replace path validation. Filenames or directories can still be altered externally.

## 19. Multi-Level Directory Hierarchies

At very large file counts, multiple levels help:

~~~text
records/
  a4/
    2f/
      a42f...data
~~~

Two levels of 256 x 256 yield 65,536 theoretical buckets. Yet thousands of empty buckets waste metadata and complicate tree traversal. Create shard directories lazily when needed, or use fixed partitioning only when operationally justified.

Balance entries per directory, total directory count, path depth, and recursive scan costs.

## 20. Directory Fan-Out and Recursive Scans

Sharding forces backups and cleanups to walk a directory tree. Excessive shard counts raise the overhead of opening subdirectories and reading attributes.

A multi-level tree shrinks individual directories but increases:

- Directory opens.
- Metadata lookups.
- Total entries processed.
- Traversal depth.
- Potential error points per subtree.

Measure whole-store enumeration time, not just point lookups within one shard.

## 21. Directory Layouts Should Support Retention

When data ages out over time, bucketing lets you drop whole subtrees upon expiration:

~~~text
store/
  by-month/
    2026-10/
    2026-11/
    2026-12/
~~~

Deleting an entire directory can take fewer operations than deleting individual records, provided no readers, backups, or references still use anything in that bucket. Never treat a directory name alone as proof that all files inside are expired.

With immutable segments, retention by generation/segment is usually easier to verify than arbitrary per-object deletions.

## 22. When Should Records Be Packed into Segments?

When records are very small and accessed by key, pack multiple records into segments:

~~~text
store/
  segments/
    seg-000001.data
    seg-000002.data
    seg-000003.data
  manifests/
    manifest-0042
  CURRENT
~~~

Each segment holds multiple frames. An index maps keys/sequences to segment IDs and offsets. Large files amortize metadata and open/close costs over many records.

Benefits:

- Far fewer files.
- Fewer directory entries and metadata objects.
- Backup/copy/delete at segment granularity.
- Efficient sequential reads.
- Fits append-only logs and immutable generations cleanly.

Tradeoffs:

- Requires framing and indexing.
- Corruption in one segment can affect multiple records.
- Random lookups require seeking or caching.
- Compaction/rotation adds complexity.
- Per-record retention becomes harder.
- Oversized segments raise restore or rewrite costs.

## 23. Pack Files and Sidecar Indexes

A pack file stores multiple objects:

~~~text
pack-0007.data:
  header
  record-1
  record-2
  record-3
  ...
  footer
~~~

Separate index:

~~~text
key -> packId, offset, length
~~~

Indexes must be built and published alongside the pack generation. Never use an old index if a pack was rewritten, as offsets shift.

A manifest should record pack ID, size, digest, record count, sequence range, and index reference. Readers validate the manifest before reading packs.

## 24. Choosing Segment Size

Oversized segments raise rotation, backup, compaction, and recovery costs. Undersized segments inflate file counts and metadata overhead.

Factors:

- Total data size and append rate.
- Record sizes.
- Sequential/random read patterns.
- Acceptable scan and restore durations.
- Disk headroom for compaction.
- Retention windows.
- Number of readers pinning old segments.
- Index memory budgets.
- Chunked upload/backup capabilities.

There is no universal segment size. Choose a target size and hard limit separately, then test across workloads and failure scenarios.

## 25. Multi-Record Segments Require Framing

Each record needs explicit boundaries:

~~~text
+---------+---------+----------+---------+---------+
| Magic   | Length  | Sequence | Payload | CRC32C  |
+---------+---------+----------+---------+---------+
~~~

Readers must validate length before allocating, verify checksums after reading complete frames, and check sequences per policy. EOF inside the trailing frame can be an incomplete tail; mid-segment corruption must be surfaced explicitly.

Never use newline delimiters if payloads can contain newlines without escaping or versioned encoding.

## 26. Append-Only Segments Reduce Metadata Churn

With separate files, each update may create files, replace old files, or mutate metadata repeatedly. Append-only segments funnel updates into a few active files.

Workflow:

1. Writer appends frames to the active segment.
2. Logs/records follow the WAL contract.
3. Forces per durability policy.
4. Upon reaching threshold, seals the segment.
5. Creates a new segment.
6. Updates manifest/`CURRENT` per protocol.
7. Compaction merges old segments when appropriate.

Append-only layouts curb constant file creation without removing the need for segment management, indexing, and retention.

## 27. Compaction Cuts File Count at the Cost of Write Amplification

Compaction reads multiple segments and writes new output. It reduces segment fan-out during lookups while creating extra I/O and requiring temporary disk space.

Measure:

- Input bytes.
- Output bytes.
- Records kept/dropped.
- Duration and throughput.
- Read/write amplification.
- Segment counts before/after.
- Disk headroom.
- Reader pin age.
- Publish lock durations.

Do not run compaction so aggressively that maintenance starves foreground I/O, nor let backlogs grow until lookup fan-out degrades continuously.

## 28. Java: Traversing Directories with DirectoryStream

`DirectoryStream` iterates over entries without forcing the entire filename list into a collection:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;

static void scanDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(directory, "*.data")) {

        for (Path entry : entries) {
            if (Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)) {
                inspect(entry);
            }
        }
    }
}
~~~

Always close `DirectoryStream` with try-with-resources. `DirectoryStream` does not guarantee a consistent snapshot if the directory changes concurrently. Enumeration order and behavior depend on the provider.

## 29. Java: Files.list and Files.walk Must Close Their Streams

~~~java
try (java.util.stream.Stream<Path> paths = Files.list(directory)) {
    paths.forEach(this::inspectSafely);
}
~~~

Recursive walk:

~~~java
try (java.util.stream.Stream<Path> paths = Files.walk(root, 4)) {
    paths.filter(path -> Files.isRegularFile(
            path,
            java.nio.file.LinkOption.NOFOLLOW_LINKS))
         .forEach(this::inspectSafely);
}
~~~

`Files.walk` does not follow symbolic links by default unless instructed. Never enable `FOLLOW_LINKS` on untrusted stores without cycle detection and root confinement.

These streams hold directory traversal resources; always close them. Avoid collecting millions of `Path` objects into a `List` when entries can be processed streamingly.

## 30. Java: Per-Entry Error Handling

In large directories, one permission-denied file should not abort the entire report if policy allows continuing—yet must never be silently ignored.

~~~java
try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory)) {
    for (Path entry : entries) {
        try {
            inspect(entry);
        } catch (IOException e) {
            reportFailure(entry, e);
        }
    }
}
~~~

Reports must tally succeeded, failed, and skipped files. If a mandatory file cannot be read, store validation must fail as incomplete/error, not `PASS`.

## 31. Java: Reading Multiple Records Through One Channel

With multi-frame segments, open the channel once and read multiple offsets rather than reopening per record.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

try (FileChannel channel = FileChannel.open(
        segment,
        java.nio.file.StandardOpenOption.READ)) {

    for (IndexEntry entry : batch) {
        if (entry.length() < 0 || entry.length() > MAX_RECORD_BYTES) {
            throw new IOException("Record length exceeds limit");
        }
        if (entry.offset() < 0
                || entry.offset() > channel.size() - entry.length()) {
            throw new IOException("Offset outside segment bounds");
        }

        ByteBuffer buffer = ByteBuffer.allocate(entry.length());
        readFully(channel, buffer, entry.offset());
        buffer.flip();
        decodeAndVerify(buffer);
    }
}
~~~

This is illustrative; production code must check offset/length arithmetic for overflow, sort or group offsets to optimize access patterns, and bound total batch memory.

Positional reads do not modify channel position, making them suitable when multiple readers share a channel under proper synchronization. Never share one mutable `ByteBuffer` across threads.

## 32. Batching Directory Operations

When scanning many files:

- Batch metadata checks where APIs/workloads allow.
- Cap simultaneously open files.
- Stream entries rather than retaining all `Path` instances.
- Use a bounded worker pool for checksums.
- Never spawn one thread per file.
- Throttle scan rates to avoid starving foreground workloads.
- Batch reporting instead of logging one console line per file.

Parallel scans can boost throughput on capable devices, yet can also increase seeks, metadata contention, and cache thrashing. Benchmark sequential vs. parallel separately.

## 33. Creating Small Files Safely

If separate files are still required, create them with unique names and `CREATE_NEW` to avoid overwriting existing files:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void createRecord(Path path, byte[] encoded)
        throws IOException {

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {

        ByteBuffer buffer = ByteBuffer.wrap(encoded);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Write record made no progress");
            }
        }
        channel.force(true);
    }
}
~~~

This illustrates writing a single file. If the record is exposed via a manifest or index, write and `force` the complete file before publishing metadata referencing it. Address directory durability per platform if the durability contract requires surviving power loss.

## 34. Measuring Directory and File-Count Costs

Benchmarks should capture:

- Total file and directory counts.
- Mean/max entries per directory.
- Point lookup duration.
- Single-directory enumeration duration.
- Full-store recursive scan duration.
- Open/close duration.
- Stat/`readAttributes` duration.
- Create/delete/rename durations.
- Peak file descriptors/handles.
- Warm/cold metadata cache states.
- Backup/restore duration.
- CPU, I/O wait, and device utilization.

Test across multiple scales—such as 10k, 100k, 1M, and several million entries—within environment limits. Never extrapolate linearly from a single scale point.

## 35. Comparing Individual Files vs. Segments in Benchmarks

Compare using identical logical datasets and workloads:

| Criterion | Individual Files | Segment/Pack |
|---|---|---|
| File count | High | Much lower |
| Metadata overhead | Per record | Per segment and index |
| Point lookup | Open file by key | Index + seek |
| Sequential scan | Many opens/reads | Sequential segment reads |
| Single-record update | Independent file replace | Append/tombstone/compaction |
| Backup | Many entries | Fewer, larger files |
| Retention | Delete individual objects | Segment-level retention/compaction |
| Corruption blast radius | Often narrower | Can impact multiple records |
| Index complexity | Can be simple | Usually higher |

Measure p50/p95/p99 latency, throughput, I/O calls, bytes, force counts, file counts, allocated disk size, and backup/restore times. Never compare only lookup speed.

## 36. Capacity Estimation Before Deployment

Initial estimates:

\[
FileCount = RecordCount \times FilesPerRecord + AuxiliaryFiles
\]

\[
PayloadBytes = RecordCount \times AveragePayloadBytes
\]

\[
EstimatedAllocatedBytes \approx
RecordCount \times AverageAllocatedBytesPerFile
+ MetadataAndDirectoryOverhead
\]

For segments:

\[
SegmentCount \approx
\left\lceil \frac{TotalEncodedBytes}{TargetSegmentBytes} \right\rceil
\]

These formulas yield initial estimates only. Measure `AverageAllocatedBytesPerFile` on the target filesystem rather than deriving it purely from payload size.

Add space for staging, backups, compaction outputs, temporary files, and rollback retention. During migration/compaction, source and output coexist.

## 37. Evaluating Directory Tree Costs

A good layout optimizes more than lookups. Evaluate:

- Total directories.
- Path depth.
- Mean and max entries per directory.
- Entry distribution across shards.
- Empty shard count.
- Speed of creating new directories.
- Recursive enumeration cost.
- Subtree-level backup capability.
- Retention-bucket deletion capability.
- Operational and restore complexity.

If one shard holds 100x more files than another, the hash distribution or shard key may be unsuitable. Measure actual distribution rather than looking only at configured shard count.

## 38. Platform Factors That Change Outcomes

Results depend on:

- Filesystem and version.
- Operating system.
- Local SSD, HDD, network share, or virtual disk.
- Mount options and journaling modes.
- Directory indexing implementation.
- Antivirus/indexers/backup agents.
- Page cache and metadata caches.
- File size distribution.
- Concurrent creates/deletes/reads.
- Permission and ACL checks.
- JVM version and garbage collection.

Document the full benchmark environment. Numbers measured on a developer laptop do not promise production server performance.

## 39. When to Migrate from Separate Files to Packs/Segments?

Signals prompting re-evaluation:

- File count grows much faster than record count due to sidecars.
- Backups/restores spend most of their time on metadata/open/close.
- Directory enumeration becomes a bottleneck.
- High file-descriptor churn.
- Allocated disk space dwarfs payload size by multiples.
- Lookups open huge numbers of tiny files.
- Tooling and retention fail to keep up at current scale.

Before migrating, evaluate whether sharding, bounded channel caches, batching, or metadata consolidation solves the issue sufficiently.

If adopting segments, design indexing, framing, checksums, rotation, compaction, reader snapshots, and recovery. Reducing file counts must never compromise recoverability.

## 40. Migrating from Individual Files to Segments

A safe migration plan:

1. Capture an immutable source manifest or snapshot.
2. Pin source files throughout migration.
3. Build new staging segments.
4. Read records in batches and write checksummed frames.
5. Build an index from key to segment/offset/length.
6. Reconcile record counts and business invariants.
7. `force` data, indexes, and manifest.
8. Publish the new generation via `CURRENT`.
9. Route new readers to segments while older readers finish on individual files.
10. Retain source files throughout the rollback window.
11. Reclaim sources once all readers, backups, and rollback references clear.

If writers remain active, pause writes briefly, replay a change log past a high-water mark, or use a transactional dual-write protocol. Never perform a single pass copy and cut over if new writes could be lost.

## 41. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sizing purely by payload bytes | Underestimates space and metadata time | Measure allocated size and file counts |
| One file for every sidecar | Multiplies filesystem objects | Fold metadata into batch/record formats |
| Storing all files in one directory | Poor enumeration and operations scaling | Shard by key/workload |
| Creating excessive empty shards | Bloated directory tree | Choose fan-out via measurement |
| Using unstable hashes | Keys migrate across shards between versions | Version shard schemes |
| Keeping all channels open | Exhausts handles/descriptors | Bounded channel caches |
| Leaving `Files.walk` streams unclosed | Directory resource leaks | try-with-resources |
| Collecting all paths into a `List` | Heap scales with file count | Stream/`DirectoryStream` per entry |
| Calling Java reads device IOPS | Wrong device conclusions | Measure each tier separately |
| Packing records without index/checksums | Difficult lookups and recovery | Framing, index, and manifests |
| Oversized segments | Slow restores and compaction | Choose workload-fitted targets/hard limits |
| Undersized segments | File count and metadata stay high | Raise targets and verify |
| Deleting sources immediately after migration | Loses rollback and breaks live readers | Pinning and retention |
| Benchmarking only warm caches | Misjudges cold workloads | Measure multiple cache states |

## 42. Decision Workflow

When evaluating a storage layout:

1. Count current records, files, directories, and sidecars.
2. Measure payload sizes and allocated sizes.
3. Measure point lookups, enumerations, open/close, stat, and deletes.
4. Measure backups/restores and cleanup at target scale.
5. Separate logical operations, Java calls, and OS/device metrics.
6. Identify whether bottlenecks sit in metadata, data I/O, caches, locks, or tooling.
7. Test sharding if issues center on directory fan-out.
8. Test batching/channel reuse if open/close churn dominates.
9. Test packs/segments if per-file overhead dominates.
10. Design generation migration, indexing, checksums, and recovery before switching.
11. Run benchmarks and fault-injection tests on the target filesystem.
12. Keep sources/backups until targets pass validation and rollback windows.

## Design Checklist

Before choosing one-file-per-record versus packing into segments, confirm:

- Have file counts and directory-entry distributions been measured?
- Have payload bytes been compared against allocated bytes?
- Do sidecars multiply file counts?
- Were point lookups and directory enumeration benchmarked separately?
- Do open/close and metadata calls take a major share of latency?
- Is any file-handle cache bounded?
- Were backups, restores, cleanup, and antivirus scans factored in?
- Does the shard key fit query and retention patterns?
- Is the hash/shard scheme versioned?
- Is the directory tree overly deep or full of empty shards?
- Do packs/segments include framing, indexes, and checksums?
- Does segment size balance rotation, restores, and compaction?
- Are reader snapshots and `CURRENT` publication clear?
- Does migration preserve sources and replay new writes?
- Were benchmarks run on the production filesystem/OS?
- Were fault-injection and restore tests run prior to deleting sources?

## Conclusion

Many small files can make metadata, directory entries, open/close calls, backups, and cleanup cost more than payload storage itself. A huge directory slows enumeration and operations, while point lookup impact depends on filesystem structure and caching. Always measure lookups, scans, metadata operations, allocated sizes, and operational tasks separately.

Sharding limits entries per directory without reducing total file counts. Packs/segments shrink filesystem object counts and leverage sequential reads, at the expense of requiring strict framing, indexing, checksums, rotation, compaction, and recovery. Separate files remain appropriate when counts and workloads are verified.

Base decisions on benchmarks using identical datasets, access patterns, durability policies, and target filesystems. When changing layouts, build a new generation, verify outputs, cut over via manifests/`CURRENT`, and retain sources for readers, backups, and rollbacks so optimizing file counts never weakens data durability.
