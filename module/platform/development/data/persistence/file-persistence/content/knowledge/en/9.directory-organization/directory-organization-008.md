# Keeping Directory Structures Stable as Object Counts Grow

## Lesson Objectives

When an application stores each object in a separate file, the file count can grow from dozens to thousands, millions, or more. If all files are placed in a single directory, listing, backups, cleanup, and operations can become hard to manage. Conversely, splitting directories too deeply or continuously changing partitioning rules also complicates paths and makes it difficult for the application to locate older data.

Directory organization is the practice of designing a directory tree so data maintains stable locations over time. A good structure helps the application locate the right file, bound operation scope, scale object counts, and recover from failures.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, directory structure must work alongside `Path`, `Files`, object identifiers, atomic writes, inter-process locking, integrity control, backups, and data lifecycles. There is no single file-count limit per directory suited for every filesystem; design for the workload and measure in the deployment environment.

This lesson covers:

- Why directory structures must be designed before data grows large.
- How to separate primary data regions, temporary files, indexes, locks, and quarantine areas.
- How to partition by ID, hash, tenant, time, or size.
- How to keep path-mapping rules stable.
- How to safely create directories and write files in Java.
- How to list, back up, clean up, and recover by region.
- How to migrate when partitioning strategies must change.
- How to test directory structures with large object counts.

Java examples in this lesson use Java 11 or later.

## 1. Why Does a Single Directory Become a Problem?

Suppose each user is stored as a JSON file:

~~~text
data/
  users/
    user-000001.json
    user-000002.json
    user-000003.json
    ...
~~~

When counts are small, this structure is easy to understand and implement. As counts grow, several operations become more expensive:

- Listing an entire directory to locate a subset of objects.
- Backing up or restoring a large dataset in one pass.
- Pruning expired files without affecting active data.
- Splitting work across multiple processes or workers.
- Diagnosing issues within a specific data region.
- Moving a portion of data to another device or storage region.

Modern operating systems and filesystems can handle very large directories, yet metadata cost, listing latency, caching, and backup tool behavior still depend on the platform. Do not assume a directory fails at a fixed threshold such as 10,000 or 100,000 files.

Measure real operations with expected file counts and sizes. Partition design aims to bound operational scope and provide a clear scaling path, not to chase a universal file-count threshold.

## 2. Defining Regions in the Directory Tree

Before choosing how to shard, identify which data types and lifecycles must be managed separately.

A reference layout:

~~~text
app-data/
  objects/
    v1/
      00/
      01/
      ...
  indexes/
  manifests/
  staging/
  quarantine/
  archive/
  locks/
~~~

Purpose of each region:

| Directory | Contents | Lifecycle |
|---|---|---|
| objects | Primary object records | Follows business lifecycle |
| indexes | Derived indexes for fast lookup | Can be rebuilt from primary data |
| manifests | Metadata for generations, snapshots, or datasets | Updated per version |
| staging | Files being created or prepared for publication | Cleaned after recovery once confirmed safe |
| quarantine | Corrupted files or indeterminate state | Retained for investigation or recovery |
| archive | Inactive data that must still be retained | Follows retention policy |
| locks | Files used in inter-process locking protocols | Never deleted while processes may hold locks |

Not every application needs all of these regions. Create a region only when a concrete workflow uses it.

### Do Not Mix Temporary Files with Committed Data

A temporary file may be incompletely written, lack a checksum, or remain unpublished. If given the same name and extension as primary data, listing tools may mistake it for a valid record.

Use a distinct prefix or suffix, such as `.pending-...tmp`, and define clearly how recovery identifies temporary files. Temporary files should reside on the same filesystem as target files if atomic move will be used to publish.

### Separate Backups from the Primary Data Region

Backups need their own retention policies, access permissions, and restore testing. If backups reside on the same device or failure domain as primary data, a single device failure can destroy both. A local backup folder works in development examples, but production environments should evaluate an independent device or storage location.

## 3. Choosing Stable Keys for Paths

Paths should be built from stable identifiers, such as UUIDs or application-managed internal IDs. Avoid using display names, emails, or arbitrary request strings directly.

Example:

~~~text
objects/
  4f/
    4f9c2d7a-3f9a-4d6d-a3a7-2c6a1b4e8c21.json
~~~

If a user's display name changes, the UUID-based path remains unchanged. When paths depend on display names, renames force the application to move files and update every referencing index.

A mapping rule should have these properties:

- Stable across restarts and across machines.
- Produces only application-controlled path segments.
- Never lets input data inject separators or traversal segments.
- Supports verifying the ID inside the record.
- Versioned in case the partitioning algorithm ever changes.

Directory layout is part of the storage format. Changing path-generation algorithms without a migration plan can prevent the application from finding older data.

## 4. Partitioning by ID Prefix

A simple approach takes a leading slice of the ID as a directory name. For UUIDs, one or two leading hex bytes can be used.

Example using the first two hex characters:

~~~text
objects/
  00/
    00a1...json
  01/
    01b2...json
  02/
    02c3...json
  ...
  ff/
    ff91...json
~~~

Two hex characters yield up to 256 buckets. When IDs distribute uniformly, the average object count per bucket is roughly total objects divided by 256.

With random version-4 UUIDs, leading bits suit bucketing well. With time-ordered UUIDs or auto-incrementing IDs, measure prefix distribution first; a stable hash can replace the raw prefix.

Example:

| Total Objects | Bucket Count | Average per Bucket |
|---:|---:|---:|
| 25,600 | 256 | 100 |
| 256,000 | 256 | 1,000 |
| 2,560,000 | 256 | 10,000 |
| 25,600,000 | 256 | 100,000 |

These are merely averages. Real distributions can skew if IDs are non-random or prefixes distribute unevenly. Measure bucket distributions rather than assuming uniformity.

### Example: Creating Buckets from UUIDs

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path objectPath(Path root, UUID objectId) {
    String id = objectId.toString();
    String bucket = id.substring(0, 2);

    return root
        .resolve("objects")
        .resolve("v1")
        .resolve(bucket)
        .resolve(id + ".json");
}
~~~

UUIDs have a canonical format of hex characters and hyphens. This example treats UUIDs as internal IDs; if IDs originate externally, validate or encode them before building paths.

### When Should Another Directory Level Be Added?

If a single bucket still holds too many files under measured workloads, take an additional slice of the prefix:

~~~text
objects/
  4f/
    9c/
      4f9c2d7a-3f9a-4d6d-a3a7-2c6a1b4e8c21.json
~~~

Two levels of two hex characters yield up to 65,536 leaf directories. Actual directory count grows only as buckets become populated. This lowers the average files per directory while increasing directory counts and metadata operations.

Do not add levels based on guesswork. Base the decision on object count, ID distribution, listing latency, backup cost, and path-length limits.

## 5. Partitioning by Hash of the Identifier

If IDs lack good distribution or have clustered prefixes, compute a stable hash and use part of the digest to choose buckets.

Mapping flow:

~~~text
Stable object ID
       |
       v
UTF-8 bytes
       |
       v
SHA-256
       |
       v
Hex prefix
       |
       v
Directory bucket
       |
       v
Object file
~~~

Java example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

static String firstByteHex(byte value) {
    char[] digits = "0123456789abcdef".toCharArray();
    int unsigned = value & 0xff;
    return new String(new char[] {
        digits[unsigned >>> 4],
        digits[unsigned & 0x0f]
    });
}

static String bucketFor(UUID objectId)
        throws NoSuchAlgorithmException {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(objectId.toString().getBytes(StandardCharsets.UTF_8));

    return firstByteHex(digest[0]);
}
~~~

`firstByteHex` converts the first byte into two lowercase hex digits, making the example compatible with Java 11.

Here the hash serves purely for directory distribution. It is not authentication proof and should not be treated as a security mechanism. Filenames should still contain the internal ID or rely on metadata to verify the object.

### How Many Bits Should Be Used for Buckets?

Each hex digit represents 4 bits:

| Prefix | Bit Count | Maximum Buckets |
|---|---:|---:|
| 1 hex char | 4 | 16 |
| 2 hex chars | 8 | 256 |
| 3 hex chars | 12 | 4,096 |
| 4 hex chars | 16 | 65,536 |

More buckets lower the average files per directory while increasing directory counts. Balance listing cost, metadata overhead, and projected object volume. Avoid pre-creating all buckets; create directories on demand when objects are stored.

## 6. Partitioning by Tenant or Namespace

For multi-tenant applications, tenant can be the top directory level:

~~~text
objects/
  tenant-a/
    00/
    01/
  tenant-b/
    00/
    01/
~~~

This helps when:

- Backing up or archiving by tenant.
- Applying distinct retention policies.
- Scoping access permissions per tenant.
- Moving a tenant to another storage region.
- Confining business operations within a single tenant.

Tenant IDs must be mapped safely just like object IDs. Never use user-entered tenant names directly as directories. If tenants can change names, use immutable tenant IDs and store display names in metadata.

When tenants hold vast object counts, combine tenant partitioning with hash buckets. Avoid excessive nesting, especially when tenant counts are high and each tenant holds only a few records.

### Checking Access Permissions

Placing tenants in separate directories does not automatically create a security boundary. The application must still verify authorization before reading or writing. Filesystem permissions support isolation, but do not replace business-layer tenant checks.

## 7. Partitioning by Time and Lifecycle

Logs, events, or snapshots often follow time-based access patterns. They can be organized by date or month:

~~~text
events/
  2026/
    12/
      09/
        shard-00.log
        shard-01.log
~~~

Advantages:

- Prune old data by time range.
- Back up or archive by month.
- Read data for a time range without scanning the whole store.
- Separate hot data from infrequently accessed data.

Specify the timezone explicitly—typically UTC for partition names. Using local timezones or daylight saving changes can route the same instant into different partitions across hosts.

Avoid creating daily directories for every data type. If only a few objects arrive each day and time-range queries are unnecessary, the tree becomes sparse and hard to manage. Use time as a partition key only when it reflects real workload or lifecycle needs.

### Immutable Data vs. Frequently Updated Data

Immutable logs or events fit time partitioning because older data rarely changes. User profiles are frequently updated by ID; ID or hash partitioning usually fits better.

Choose partition keys based on access and update patterns, not merely because a field happens to exist.

## 8. Partitioning by Size or Segment

Some applications append multiple records into target-sized segment files. For example:

~~~text
journal/
  segment-000001.log
  segment-000002.log
  segment-000003.log
~~~

When the active segment reaches a size threshold, the writer rolls over to a new segment. This helps:

- Cap individual file sizes.
- Back up or archive by segment.
- Recover logs in smaller units.
- Avoid moving or rewriting a single endlessly growing file.

Segment size should balance recovery time, memory usage, write throughput, and file-open overhead. Large segments reduce file counts but increase data scanned during recovery. Small segments increase file counts and metadata overhead.

Segment names should follow stable ordering, such as monotonically increasing sequence numbers. Never rely solely on filesystem modification timestamps to determine commit order.

## 9. Designing a Hybrid Structure

An application can combine tenants, hash buckets, and lifecycles:

~~~text
app-data/
  objects/
    v1/
      tenant-a/
        00/
          0001...json
        01/
          0102...json
      tenant-b/
        00/
          00ab...json
  indexes/
    v1/
  manifests/
  staging/
  quarantine/
  archive/
  locks/
~~~

This supports tenant-scoped access and distributes objects within each tenant. Still, weigh actual tenant counts, bucket counts, and object volumes. If each tenant holds very few objects, a per-tenant bucket layer may be unnecessary.

### Principles for Keeping the Directory Tree Stable

- Levels represent stable concepts such as data type, tenant ID, version, or partition.
- Directory names never depend on mutable display names.
- Bucketing rules are defined in one centralized place.
- Never silently change bucket counts or hashing logic.
- Include version metadata so the system knows how to locate older data.
- Provide tooling to list and inspect orphaned files.
- Maintain a migration plan when layout changes become necessary.

## 10. Creating Directories Safely with Files.createDirectories

Java NIO provides `Files.createDirectories` to create missing parent directories.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

static Path prepareObjectDirectory(Path dataRoot, UUID objectId)
        throws IOException {
    String id = objectId.toString();
    String bucket = id.substring(0, 2);

    Path directory = dataRoot
        .toAbsolutePath()
        .normalize()
        .resolve("objects")
        .resolve("v1")
        .resolve(bucket);

    Files.createDirectories(directory);
    return directory;
}
~~~

`createDirectories` can be called when the directory already exists, which is convenient when multiple requests prepare the same bucket concurrently. However, permissions, symbolic links, or concurrent directory modifications can still cause failures; the application must control write permissions on the data root.

There is no need to pre-create every bucket at startup. On-demand creation avoids numerous empty directories and speeds up deployment.

### Validating the Data Root

The data root should come from trusted application configuration. Never accept a root from a user request.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path initializeDataRoot(Path configuredRoot)
        throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();
    Files.createDirectories(root);

    if (!Files.isDirectory(root)) {
        throw new IOException("Data root is not a directory");
    }

    return root.toRealPath();
}
~~~

If the threat model requires defending against symbolic links, verify real path components and directory ownership. `normalize` only processes paths lexically; it does not stop a subdirectory from pointing outside the root via a symbolic link or junction.

## 11. Atomic File Writes Within a Bucket

Temporary files should be created in the same directory as the target file so the move stands a good chance of staying on the same filesystem. Example:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void saveObject(Path directory, UUID objectId, byte[] bytes)
        throws IOException {
    Files.createDirectories(directory);

    Path target = directory.resolve(objectId + ".json");
    Path temporary = Files.createTempFile(directory, ".pending-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            java.nio.ByteBuffer buffer = java.nio.ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Writing temporary file made no progress");
                }
            }

            channel.force(true);
        }

        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Filesystem does not support atomic move for this bucket", e
        );
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

This example assumes `directory` comes from a trusted root and `objectId` is a UUID. Production applications must define explicit policy when atomic move is unsupported. Never silently treat an ordinary move as atomically equivalent.

`force(true)` requests syncing file content and metadata within provider and system capabilities. It does not guarantee directory metadata holding the new entry is durable across every platform. Power-loss durability must be evaluated against the OS, filesystem, and deployment workflow.

When using `ATOMIC_MOVE`, behavior when the target already exists can depend on the implementation; other options may not apply identically to regular moves. When replacing existing files, test target provider behavior or publish versions via new generations and manifests/pointers.

## 12. Separating Primary Data, Indexes, and Manifests

As file counts grow, applications often need indexes to look up objects by a business attribute—for instance, paths keyed by UUID while requests search by email.

An index may map:

~~~text
email -> objectId
objectId -> bucket path
~~~

Identify the primary data source:

- If object files are primary data, indexes can be rebuilt by scanning and reading object files.
- If a manifest is primary, the manifest must be updated and recovered under an explicit commit protocol.
- If an index cannot be rebuilt, protect and back it up like primary data.

Never update an object file and an index with two independent operations and assume both always succeed together. The process can crash between them.

Common handling options:

- Write a journal for mutations and replay on startup.
- Use immutable generations and publish a new manifest.
- Treat indexes as derived data and rebuild when inconsistencies are detected.
- Persist intermediate transition states so recovery knows how far the operation progressed.

Manifests should carry a version, generation ID, object count, and checksum/digest if verification is required. Never rely solely on timestamps to determine which generation was committed.

## 13. Listing Large Directories Without Loading All Paths into Memory

`Files.list` returns a `Stream<Path>` that must be closed. Use try-with-resources:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static void visitBucket(Path bucket) throws IOException {
    try (Stream<Path> entries = Files.list(bucket)) {
        entries
            .filter(path -> Files.isRegularFile(
                path, java.nio.file.LinkOption.NOFOLLOW_LINKS))
            .filter(path -> path.getFileName().toString().endsWith(".json"))
            .forEach(path -> processObjectFile(path));
    }
}
~~~

`processObjectFile` is an application-supplied record handler. Checking `NOFOLLOW_LINKS` prevents the filter from treating a symbolic link pointing outside the data tree as a regular object file.

Never call `toList()` or collect all paths if a bucket can be huge and the application does not need all entries in memory.

For resource-bounded traversal, `DirectoryStream` iterates entry by entry:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void visitBucketInSequence(Path bucket) throws IOException {
    try (DirectoryStream<Path> entries = Files.newDirectoryStream(bucket, "*.json")) {
        for (Path entry : entries) {
            if (Files.isRegularFile(
                    entry, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
                processObjectFile(entry);
            }
        }
    }
}
~~~

Iteration order is not guaranteed to reflect business order. If ordering by ID or time is needed, sort within batches or use an index. Avoid sorting millions of paths in memory.

### Traversing the Directory Tree

`Files.walk` or `Files.walkFileTree` can assist store-wide inventories. Tree traversal incurs significant I/O; run in batches, cap concurrency, and avoid running inside latency-sensitive requests.

Do not enable `FOLLOW_LINKS` unless governed by an explicit policy. By default, `Files.walkFileTree` does not follow symbolic links, helping avoid accidentally leaving the data tree during scans.

## 14. Pagination and Batch Processing

An inventory or backup tool should not attempt to open all files simultaneously. Process bucket by bucket:

1. List existing buckets.
2. Open one bucket.
3. Process up to a bounded batch of objects.
4. Record a checkpoint or cursor if the job is resumable.
5. Close streams and release resources.
6. Proceed to the next bucket.

Because `DirectoryStream` order is not stable, position-based iteration checkpoints are unreliable. Checkpoint by processed ID, by manifest, or via a deterministically built work list.

When crash-resumability is needed, jobs should be idempotent: re-running a batch neither creates duplicates nor corrupts already-processed data. Persist progress via temporary files and safe publication.

## 15. Cleaning Up Temporary Files, Orphans, and Expired Data

A clear directory structure scopes cleanup. Even so, never delete purely by filename or file age without understanding state.

Distinguish these groups:

- Unpublished temporary files.
- Primary files no longer referenced by indexes.
- Files marked for archive.
- Files in quarantine awaiting investigation.
- Lock files potentially used by other processes.
- Backup files from expired generations.

### Staging Cleanup Rules

A cleanup process can scan staging for temporary files older than a threshold. Before deleting, confirm no writer is actively using the file via locks, leases, or an explicit state protocol.

Never delete lock files simply because they are old. On some systems, deleting and recreating a lock file while another process holds a lock creates two distinct inodes or file objects and breaks coordination.

### Orphaned Files

A file unreferenced by an index is not automatically garbage. It might be a newly created record whose index has not yet committed, or an object needed for recovery. Use journals/manifests or generation states to classify it.

### Lifecycle-Based Deletion

When data has time-based retention, use time partitions or archive generations for group deletion. Deleting a partition directory requires verifying all contained objects are expired and unreferenced.

## 16. Directory-Consistent Backups and Snapshots

Copying a directory tree while writers continue updating can yield backups containing data from multiple points in time—for example, object A at the new generation and object B at the old generation.

If objects are independent, policy may permit non-simultaneous snapshots. When the domain requires a consistent snapshot, define a snapshot point.

Common options include:

- Pause writers while capturing the snapshot.
- Hold a store-wide lock while copying.
- Write immutable generations and publish a manifest pointing to completed generations.
- Use volume- or storage-level snapshots when supported by the platform.

Example generation layout:

~~~text
objects/
  generations/
    gen-000041/
    gen-000042/
  CURRENT
~~~

Writers build a new generation, validate all data, and publish `CURRENT` in one safe write. Backups can copy completed generations without guessing which files are mid-update.

Manifest/`CURRENT` should include versions and checksums where needed. Prune old generations only after confirming no readers or backups reference them.

## 17. Locking by Object, Bucket, or Store

Lock scope should match the region of potentially conflicting data.

| Lock Scope | Advantages | Limitations |
|---|---|---|
| Whole store | Easy to understand; protects multi-bucket ops | Reduces parallelism |
| Per bucket | Reduces contention across buckets | Objects in the same bucket must coordinate |
| Per object | Independent objects update concurrently | Requires managing many locks and lock ordering |
| Per record/region | Precise for positional formats | Complex protocol; deadlock-prone unless ordered |

For file-per-object stores, locking by object ID usually fits if operations rarely update multiple objects together. When multi-object operations occur, acquire locks in a deterministic order to prevent deadlocks.

Never construct lock filenames from arbitrary request strings. Use the same safe IDs or a stable mapping. Never delete lock files while processes may hold locks.

`FileLock` is advisory on many platforms; all writers must obey the same protocol. Within the same JVM, thread-level locking may also be needed because `FileLock` does not replace intra-process synchronization.

## 18. Changing Partitioning Strategies and Migrating

Eventually a bucket may grow too large or require another directory level. Never simply edit the path builder and deploy; the application will fail to locate data stored under the old layout.

### Versioning Layouts

Example:

~~~text
objects/
  v1/
    00/
      object-a.json
  v2/
    00/
      0f/
        object-a.json
~~~

Store metadata records the active layout version and mapping rules. Readers can support both `v1` and `v2` during migration.

### Safe Migration

1. Assess the volume, distribution, and state of existing data.
2. Choose new partitioning rules and assign a version.
3. Keep readers capable of reading the old layout.
4. Write copies into the new layout in batches.
5. Verify IDs, counts, checksums, and indexes.
6. Publish the manifest or pointer to the new layout.
7. Retain the old layout during the rollback window.
8. Delete the old layout only after backups and restore tests pass.

If writers remain active during migration, use locks, dual-writes, or journals so updates are not missed. A simpler option is pausing writers during cutover if operational requirements allow.

### Do Not Change Bucket Counts Arbitrarily

When buckets use hash modulo `N`, changing `N` reshuffles most objects across buckets. Using a fixed hash prefix usually scales more cleanly by adding levels or creating a new layout version, though changes still require a migration plan.

## 19. Observing and Measuring Directory Structures

Monitor directory structures after deployment. Useful metrics include:

- Total objects and files.
- Files per bucket.
- Number of populated buckets.
- Empty directory count.
- Average and percentile file sizes.
- Bucket listing duration.
- Object open, read, and write latencies.
- Leftover temporary file count.
- Orphaned file or checksum error counts.
- Backup and restore durations.

Watch bucket skew. If a few buckets hold unusually high file counts, IDs may distribute unevenly or partitioning logic may have a bug.

Do not measure solely on a developer machine with a few hundred files. Generate data near expected scale and test on the same OS, filesystem, disk type, and permission configuration as deployment.

## 20. Path and Partition Security

The directory tree is part of the security surface. Principles:

- Obtain the data root from trusted configuration.
- Validate or safely map tenant IDs and object IDs.
- Never concatenate request strings directly into a `Path`.
- Use `Path.resolve` per component.
- Check path-segment containment where needed.
- Restrict read/write permissions on the root and subdirectories.
- Define clear policies for symbolic links and junctions.
- Never allow users to pick arbitrary bucket or version paths.
- Keep sensitive data out of directory names and path logs where unnecessary.

`Path.normalize` handles path segments lexically only. It does not prevent a subdirectory from pointing outside the root via a symbolic link. If untrusted actors can modify directories concurrently, TOCTOU risks also arise between checking and opening files.

## 21. Testing Directory Structures at Scale

Test both mapping logic and operational behavior.

| Test Group | Scenario | Expected Outcome |
|---|---|---|
| Initialization | Root and buckets absent | Builds exact directory tree |
| Idempotency | Repeated `createDirectories` calls | Existing directories remain intact |
| Distribution | Many random IDs | Buckets distribute within expected bounds |
| Malformed IDs | Strings with slashes, backslashes, or traversal | Rejected or safely mapped |
| Stability | Same ID across runs | Always maps to the same path |
| Scale | Large file counts | Listing, reads, and writes stay within measured budgets |
| Hot bucket | Skewed bucket distribution | Detected via metrics and handled per plan |
| Atomic write | Crash mid-temp write | Existing primary file remains valid per protocol |
| Orphans | File without index or index without file | Inventory tools detect accurately |
| Cleanup | Temp file actively used by writer | Active data is never deleted |
| Locking | Two processes update same object | Follow locking protocol |
| Backup | Capture alongside writers | Snapshot satisfies consistency policy |
| Restore | Restore a generation | IDs, counts, and checksums validate |
| Migration | Move `v1` to `v2` | No lost or duplicated objects |
| Symbolic links | Subdirectory points outside root | Detected or rejected per policy |

Use temporary directories in tests. For large-scale tests, run in batches and clean up afterward. Never benchmark by creating millions of files in production data directories.

## 22. Directory Structure Design Process

Follow this sequence:

1. Identify object types and data lifecycles.
2. Identify common queries: by ID, tenant, time, or batch.
3. Choose stable identifiers and path-mapping rules.
4. Estimate object counts and storage growth.
5. Choose single-level or multi-level partitioning based on expected distribution.
6. Separate primary data, indexes, staging, quarantine, archive, and locks as needed.
7. Implement a single centralized `Path` resolver for building paths.
8. Use `createDirectories` and atomic writes per the defined protocol.
9. Build listing, inventory, backup, cleanup, and recovery tooling.
10. Version the layout and prepare a migration plan.
11. Measure in the target environment and tune based on data.

## Design Checklist

Before taking a directory structure to production, confirm:

- Are paths derived from stable IDs rather than mutable display data?
- Does the data root come from trusted configuration?
- Have expected object counts and growth rates been estimated?
- Do partition keys reflect access patterns or data lifecycles?
- What metrics justify the chosen bucket count and depth?
- Are bucket distributions measured and hot buckets detected?
- Are temporary files separated from committed data?
- Are indexes rebuildable or committed alongside primary data?
- Can listing tools process batches without loading all paths into memory?
- Does cleanup distinguish temp files, orphans, archives, and locks?
- Do backups produce snapshots with required consistency?
- Do locks share the same protocol across processes and threads?
- Does the layout have explicit versioning and a migration plan?
- Have large scale, restores, and symbolic links been tested?

## Conclusion

Directory structures should reflect how the application accesses, updates, backs up, and prunes data. A single directory works at small scale, but as object counts grow, partitioning by ID, hash, tenant, time, or segment bounds operational scope and clarifies lifecycle management.

Use stable identifiers, versioned mapping rules, on-demand directory creation, and clear separation between committed data and temporary files. Pair a centralized `Path` resolver with batched listing, recoverable indexes, locks, snapshots, and inventory tools to keep the tree manageable as data scales.

No single bucket count or file limit fits every system. Measure against the target workload and filesystem, and change layouts only through a verified, rollback-capable migration workflow.
