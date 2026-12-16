# Designing Data Inventory Without Reading Full File Contents

A file-based storage application may manage thousands or millions of files. Many tasks only need to know which files exist, where they are located, their sizes, when they were last modified, and which data group they belong to. If every inventory pass opens and reads every file's full contents, the application wastes significant I/O, time, and memory, even when it only needs a descriptive file listing.

**File inventory** is the process of collecting and maintaining metadata describing objects in a directory tree. An inventory can be built primarily from path names, directory structure, and filesystem-provided metadata such as object type, size, and modification time. This avoids reading every file's payload.

In Java, `Path`, `Files`, `DirectoryStream`, `Files.walkFileTree`, `BasicFileAttributes`, and `WatchService` are useful tools. However, metadata-based inventory still traverses directory entries and may need to read attributes for each entry. It is not a free operation, does not guarantee a strictly consistent snapshot, and cannot replace checksums when content verification is required.

This lesson explains how to design a cost-effective inventory, how to build and update a catalog, how to detect changes, and the limits of metadata when durable data integrity controls are needed.

## 1. What Information Does an Inventory Store?

An inventory is a catalog describing objects managed by the application. An entry may contain:

| Field | Purpose |
|---|---|
| Relative path | Identifies location within the chosen root directory |
| Object type | Distinguishes regular file, directory, symbolic link, or other type |
| Size | Tracks file size in bytes |
| Last modified time | Helps detect potential changes |
| Creation time | Reference information if supported by the provider |
| File key | Opaque identifier provided by the provider, if available |
| Inventory generation | Version of the inventory pass or snapshot |
| Status | States such as active, missing, inaccessible, or pending verification |
| Optional checksum | Content fingerprint when stronger verification is required |

Not every field is required. A minimal catalog for a cleanup tool may only need relative path, type, size, and `lastModifiedTime`. A catalog supporting backups or synchronization may also need checksums, format versions, backup status, and last verification timestamp.

Store relative paths against a configured root rather than machine-dependent absolute paths. When restoring onto another machine, the application can resolve relative paths under the new root using `Path.resolve`.

An inventory should not store file contents. If content must be read to compute checksums, treat that as a separate verification step applied only to files selected by policy.

## 2. Metadata Inventory Differs from Content Scanning

There are three common inspection levels:

1. **Name listing:** reading directory entries to learn filenames and subdirectories.
2. **Metadata reading:** retrieving object type, size, timestamps, permissions, or file keys.
3. **Content reading:** opening files, reading bytes, and possibly decoding or computing checksums.

The first two levels are usually enough for initial catalog building. The third incurs far higher I/O cost, especially for large files or remote storage.

| Task | Required Information | Must Read Payload? |
|---|---|---|
| Display file list | Name and type | No |
| Storage usage statistics | Size | No |
| Find old files | Last modified time | No |
| Plan backups | Path, size, timestamp, status | Usually not during planning |
| Verify backup content | Checksum or byte comparison | Yes |
| High-confidence change detection | Checksum or application-managed version | Usually yes, unless reliable versioning exists |

Reading metadata still causes disk or network access. For large directory trees, the OS and provider must return directory entries, and the application may make additional attribute-lookup calls. Thus, metadata inventory reduces bytes read but does not make inventorying `O(1)`.

## 3. Defining the Root and Scope Rules

Before taking inventory, clearly determine the root directory. The root can come from deployment configuration, environment variables, or user settings. Avoid relying on the process working directory when running from an IDE, service manager, or scheduled job.

~~~java
import java.nio.file.Path;

Path storageRoot = Path.of(
        System.getProperty("user.home"),
        ".inventory-app",
        "data").toAbsolutePath().normalize();
~~~

Scope rules must explicitly state:

- Which subdirectories are included in the inventory.
- Which directories are excluded, such as temp, cache, or export scratch directories.
- Whether symbolic links are followed.
- Whether hidden files are inventoried.
- How unreadable files, invalid names, or unsupported provider attributes are handled.
- Whether the root may change during inventory or configuration must stay locked throughout the run.

Use a single root per inventory. If managing multiple independent storage areas, create separate catalogs or record an explicit root ID to prevent mixing relative paths across regions.

## 4. Traversing Directories with Files.walkFileTree

`Files.walkFileTree` walks a directory tree and supplies `BasicFileAttributes` for each entry without opening file contents:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void inventory(Path root) throws IOException {
    Path absoluteRoot = root.toAbsolutePath().normalize();

    Files.walkFileTree(
            absoluteRoot,
            new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs) {
                    if (attrs.isRegularFile()) {
                        Path relative = absoluteRoot.relativize(file);
                        System.out.printf(
                                "%s | %d bytes | %s%n",
                                relative,
                                attrs.size(),
                                attrs.lastModifiedTime());
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path file, IOException error) {
                    System.err.printf(
                            "Unable to inventory %s: %s%n",
                            file, error.getMessage());
                    return FileVisitResult.CONTINUE;
                }
            });
}
~~~

This example prints only regular file metadata. It never calls `Files.readAllBytes`, `newInputStream`, or opens payloads. `visitFileFailed` records inaccessible entries while continuing across other branches. In production code, record errors in the inventory output so operators know the catalog has uninspected sections.

`walkFileTree` does not follow symbolic links by default. Passing `FileVisitOption.FOLLOW_LINKS` can lead outside the root or create cycles; doing so requires containment checks, cycle detection, and explicit policy. For durable storage inventories, it is usually safer to record symbolic links as their own object type rather than traversing them automatically.

## 5. Traversing One Level at a Time with DirectoryStream

When listing a single directory or controlling traversal order explicitly, use `DirectoryStream`:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void listOneDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries =
                 Files.newDirectoryStream(directory)) {
        for (Path entry : entries) {
            BasicFileAttributes attrs = Files.readAttributes(
                    entry,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);

            System.out.printf(
                    "%s | directory=%s | regular=%s | size=%d%n",
                    entry.getFileName(),
                    attrs.isDirectory(),
                    attrs.isRegularFile(),
                    attrs.size());
        }
    }
}
~~~

`DirectoryStream` must be closed because it holds directory iteration resources. The example reads attributes of each entry without reading file content. For recursive traversal, the application can push subdirectories onto a queue and process them sequentially.

Avoid holding millions of `Path` instances in a single list unnecessarily. Stream and write entries to the catalog or process in batches to bound memory. If full sorting is required, evaluate storage cost, external sorting, or sorting per shard.

## 6. Reading Metadata with BasicFileAttributes

`BasicFileAttributes` exposes the core fields an inventory typically needs:

~~~java
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class);

boolean regularFile = attrs.isRegularFile();
boolean directory = attrs.isDirectory();
boolean symbolicLink = attrs.isSymbolicLink();
long size = attrs.size();
FileTime modified = attrs.lastModifiedTime();
Object fileKey = attrs.fileKey();
~~~

Important notes:

- `size()` is the byte size reported by the provider. For directories, it is not the sum of child file sizes.
- `lastModifiedTime()` resolution depends on the filesystem; two rapid modifications can share the same timestamp.
- `creationTime()` and `lastAccessTime()` may be unsupported or behave differently from application expectations.
- `fileKey()` may return `null`, is opaque, and is not guaranteed permanently unique.
- Attributes reflect state at read time; the file can change immediately afterward.

To read attributes of a symbolic link itself rather than its target, use `LinkOption.NOFOLLOW_LINKS`:

~~~java
BasicFileAttributes linkAttrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
~~~

Never treat `fileKey` as a long-term business ID. It can serve as an object identity hint across inventory runs on the same provider, yet the catalog should maintain its own ID or identify entries by root and relative path.

## 7. Designing the Inventory Schema

A catalog can be stored as JSON Lines, CSV, a binary format, or partitioned files. JSON Lines is convenient for streaming reads and appending entries, though it needs schema and version rules. CSV fits tabular reporting but requires careful escaping. Binary formats can be smaller and faster, at the cost of defining framing, versioning, and checksums.

Example JSON Lines entry:

~~~json
{"version":1,"rootId":"primary-data","path":"customers/2026/customer-001.json","type":"FILE","size":4096,"modifiedMillis":1796786400000,"generation":42}
~~~

Design principles:

- Store relative paths using application canonicalization rules; do not lowercase everything automatically because filesystems can be case-sensitive.
- Store timestamps as epoch values or standardized timezone-aware formats; never rely on locale-dependent strings.
- Include `schemaVersion` or `version` for catalog evolution.
- Distinguish nonexistent, inaccessible, and unverified entries.
- Specify how filenames containing Unicode, separators, commas, or newlines are represented.
- Include a generation or snapshot ID so entries from the same inventory pass are grouped.
- When storing checksums, record the algorithm, byte scope, and version.

Inventories can grow far larger than configuration files. With millions of entries, partition by directory, hash prefix, time, or root ID to avoid loading the entire catalog into memory.

## 8. Writing the Catalog in Batches and Publishing Snapshots

Do not accumulate every entry into a `List` before writing when file counts are unbounded. Instead, stream each entry to a buffered writer:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeInventoryHeader(Path output) throws IOException {
    Path parent = output.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Catalog has no parent directory");
    }
    Files.createDirectories(parent);

    try (BufferedWriter writer = Files.newBufferedWriter(
            output,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writer.write("{\"schemaVersion\":1,\"type\":\"inventory\"}");
        writer.newLine();
    }
}
~~~

This snippet illustrates creating a new file; a real writer stays open across the traversal pass and accepts entries incrementally rather than reopening per line. If readers need a usable snapshot even when an inventory run is interrupted, write to a temporary file and publish upon completion.

Snapshot workflow:

1. Create a unique temporary file in the same directory as the target snapshot.
2. Write the header and entries in batches.
3. Close the writer and verify entry count, generation, and checksum or footer.
4. If durability is required, use `FileChannel` or an appropriate mechanism to force contents before publishing.
5. Rename the temporary file to the new snapshot per the provider's atomic move policy.
6. Delete older snapshots only after the new snapshot is published and readable.

Atomic renames depend on the provider and filesystem. Closing a writer does not guarantee directory metadata durability across power loss. For catalogs relied upon for recovery, test the publish flow in the target environment and keep a prior valid snapshot.

## 9. Using Metadata to Detect Changes

A common optimization to avoid re-reading all contents is comparing current metadata against stored entries:

- Newly appearing path: add a new entry.
- Path no longer present: mark missing or wait for verification before removing the entry.
- Size changed: mark content as needing verification.
- Last modified time changed: mark content as potentially changed.
- File key changed: may indicate a new object created at the same path, depending on provider.

Metadata is an effective filter, not absolute proof of content state. A program can write the exact same byte count and restore an old timestamp; timestamp granularity can be coarse; file keys may be absent or reused. Thus, metadata comparison fits only when policy accepts probabilistic change detection or relies on known environment guarantees.

A tiered strategy:

| Tier | Condition | Action |
|---|---|---|
| 1 | Path and metadata unchanged | Retain previous checksum per trust policy |
| 2 | Size or modified time changed | Mark content for verification |
| 3 | New object, changed file key, or anomalous metadata | Read content and compute checksum |
| 4 | Backup/restore or periodic audit | Verify checksums on schedule even when metadata is unchanged |

For critical data, schedule independent checksum verification. Never skip content checks indefinitely solely because metadata appears unchanged.

## 10. Computing Checksums Selectively

When content verification is needed, stream files to avoid loading entire files into memory:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return digest.digest();
}
~~~

SHA-256 compares content with negligible collision probability, yet computing checksums still reads every byte of the file. Therefore, compute it selectively for new files, files with changed metadata, critical datasets, or periodic verification schedules.

If a file can change while being hashed, the checksum can reflect an inconsistent state. Coordinate with writer locks, take snapshots, or read immutable versions. After hashing, recheck metadata or generation to detect modifications occurring mid-verification.

Checksums do not replace access controls and do not authenticate origin if an attacker can alter both files and the inventory catalog. When defending against deliberate tampering, use MACs or digital signatures with protected keys.

## 11. Maintaining Incremental Inventory with WatchService

Scanning entire directory trees can be expensive. Java's `WatchService` delivers creation, modification, and deletion events to update the inventory incrementally:

~~~java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

static void watchOneDirectory(Path directory) throws IOException {
    try (WatchService watcher =
                 FileSystems.getDefault().newWatchService()) {
        directory.register(
                watcher,
                StandardWatchEventKinds.ENTRY_CREATE,
                StandardWatchEventKinds.ENTRY_MODIFY,
                StandardWatchEventKinds.ENTRY_DELETE);

        while (!Thread.currentThread().isInterrupted()) {
            WatchKey key;
            try {
                key = watcher.take();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                break;
            }

            for (java.nio.file.WatchEvent<?> event : key.pollEvents()) {
                if (event.kind()
                        == StandardWatchEventKinds.OVERFLOW) {
                    // Mark watched region for full reconciliation.
                    continue;
                }

                Path changed = directory.resolve(
                        (Path) event.context());
                handleChange(changed, event.kind());
            }

            if (!key.reset()) {
                break;
            }
        }
    }
}
~~~

This example watches a single directory. To watch a tree, register every existing subdirectory and register newly created subdirectories on `ENTRY_CREATE`. When directories are deleted or keys become invalid, update the registered set.

`WatchService` has important limitations:

- Events can be coalesced or dropped when queues overflow; `OVERFLOW` requires reconciliation.
- Not all providers offer identical mechanisms or reliability.
- Events are not a durable log; process restarts miss interim changes.
- `ENTRY_MODIFY` is not guaranteed to fire only once or only after a writer finishes.
- A filename event does not supply a consistent snapshot of metadata and content.

Therefore, use `WatchService` to reduce inventory latency, paired with periodic scans or startup reconciliation. Never treat the event stream as the sole source of truth.

## 12. Combining Background Scans and Event Updates

A practical design uses two update paths:

1. **Full reconciliation:** scheduled or startup tree scans to reconcile the catalog against current state.
2. **Incremental updates:** `WatchService` events marking entries for early refresh.

Upon receiving an event, reading content immediately is unnecessary. Push the relative path onto a bounded queue, coalesce repeated events for the same path, and read metadata after an application-managed debounce window. If the path no longer exists, mark it missing; if it exists, update metadata and decide whether hashing is required.

The queue must be bounded to prevent unbounded memory growth under event storms. On queue overflow or `OVERFLOW` events, flag the affected directory or entire root for reconciliation. After completing a batch, persist a checkpoint/generation so processing can resume after restarts.

## 13. Inventory Is Not a Transactional Snapshot

While traversing the directory tree, other processes may create, delete, rename, or modify files. Consequently, an inventory built over time can contain metadata gathered at different instants.

Example:

1. The application inventories `data/a.json`.
2. Another process replaces `data/b.json`.
3. The application inventories `data/b.json`.
4. Another process deletes `data/a.json`.

The final catalog may record `a.json` as present and `b.json` at its new version, even though those two states never coexisted at a single moment.

If a consistent snapshot is needed:

- Pause writers during inventory capture.
- Use storage-system or volume snapshots if supported by the platform.
- Use application generations/manifests to designate an immutable dataset.
- Record start/end timestamps and label the snapshot best-effort when no true snapshot mechanism exists.

Never claim a `walkFileTree` pass is an atomic snapshot. An inventory suffices for statistics and planning, while critical backup or restore workflows require an explicit consistency mechanism.

## 14. Handling Symbolic Links, Permissions, and Anomalous Paths

The inventory must define how symbolic links are handled. Following links can take traversal outside the root, create loops, or visit the same file multiple times. Without following links, the catalog can still record the link as an entry with its object type.

For files lacking permission to read metadata, record an `inaccessible` status rather than silently skipping them. Never collapse permission errors into `missing`, as the two states carry distinct operational meanings.

When storing relative paths:

- Normalize `Path` via the provider before writing the catalog.
- Verify paths stay beneath the root when resolved back.
- Never compare paths via raw string prefixes; use `Path.startsWith(Path)`.
- Never assume case-insensitivity everywhere.
- Preserve original Unicode names per provider rules; if normalizing Unicode for comparison, follow an explicit policy without overwriting original names.

Paths can change after inspection. For sensitive tasks, restrict directory-tree write permissions and coordinate locks or snapshots to mitigate TOCTOU risks.

## 15. Partitioning Inventory for Large Trees

A single catalog becomes a bottleneck when entry counts grow huge. Inventories can be partitioned by:

- Root or tenant ID.
- Top-level directory, such as `customers/`, `orders/`, `exports/`.
- Hash prefix of the relative path.
- Time range or generation.

Example:

~~~text
inventory/
├── manifest.json
├── generation-0042/
│   ├── customers.jsonl
│   ├── orders.jsonl
│   └── exports.jsonl
└── generation-0043.pending/
~~~

A manifest indicates the active generation and shard list. When building a new generation, write shards into a temporary directory, verify entry counts and checksums, and publish the new manifest. Readers open only the shards referenced by the current manifest.

Avoid placing excessive small files in one directory if the filesystem or operational tools degrade with entry count. Shard data by prefix to cap directory size. Sharding rules must stay stable and be recorded in the catalog version.

## 16. Pruning Stale Entries and Retention Policies

An entry missing from a scan might reflect file deletion, permission changes, an unavailable mount, or an I/O error. Therefore, do not purge an entry the first time a file is unseen.

A cautious policy:

1. Mark the entry `MISSING_PENDING` when absent in one reconciliation pass.
2. Check root and mount health; confirm the scan completed without errors or permission loss.
3. Wait for a subsequent inventory pass or grace interval.
4. Transition to `DELETED` only when confirmation rules match policy.
5. Keep tombstones as long as required for sync or audit.
6. Prune old entries per retention policy, preserving recoverability if required by the domain.

If the inventory drives backups, deleting an entry on first disappearance can cause the next backup to drop data that was only temporarily unreachable. `missing`, `inaccessible`, and `deleted` must remain distinct states.

## 17. Measuring Cost and Performance Limits

Inventory cost depends on directory entry count, metadata lookup count, tree depth, provider, and storage latency. Reading metadata for one million files on a local SSD behaves very differently from one million files on a network filesystem.

Cost-reduction measures:

- Skip full-content hashing during routine inventory passes.
- Stream catalog writes in batches instead of holding all entries on the heap.
- Cap concurrent metadata tasks to avoid overloading disks or file servers.
- Coalesce `WatchService` events for the same path and debounce.
- Maintain snapshots and re-verify only changed entries per policy.
- Partition the catalog to narrow reads during queries.
- Record durations, entry counts, error counts, and catalog size to track trends.

Do not scale threads unboundedly expecting faster inventories. High metadata concurrency increases disk seeks, I/O contention, or file-server load. Benchmark in the real deployment environment.

## 18. Common Mistakes

- **Reading entire file contents just to get size:** use `BasicFileAttributes.size()` or `Files.size()` instead of opening streams.
- **Treating metadata as a checksum:** size and timestamps do not prove unchanged content. Hash when verification is needed.
- **Holding all `Path` objects in a list:** stream or batch entries to bound memory.
- **Ignoring access errors:** makes catalogs look complete while branches went unchecked. Record statuses and errors.
- **Following symbolic links unboundedly:** can escape the root or loop infinitely. Define explicit link policies.
- **Using `WatchService` as the sole data source:** events can drop or coalesce. Pair with reconciliation.
- **Deleting entries immediately when unseen:** distinguish temporary missing, inaccessible, and deleted.
- **Treating a scan as an atomic snapshot:** data can mutate mid-traversal. Use snapshots or generations when consistency is required.
- **Using `fileKey` as a long-term ID:** `fileKey` may be null or vary across providers. Maintain dedicated catalog IDs.
- **Publishing half-written catalogs:** write to temporary files, verify, and publish complete snapshots.

## 19. Testing Inventory

A reliable inventory must be tested against both directory trees and concurrent mutations:

- Empty roots, deep directories, high file counts, and Unicode names.
- Zero-byte files, large files, empty directories, and symbolic links.
- Files without metadata read permissions or inaccessible subdirectories.
- Files created, modified, renamed, or deleted mid-traversal.
- Two files sharing identical size and timestamp but differing contents to prove metadata does not replace checksums.
- `WatchService` emitting `OVERFLOW` or invalidated keys.
- Process termination mid-snapshot write; verify old snapshots stay readable and temporary snapshots are not treated as complete.
- Catalogs containing missing/inaccessible entries; verify retention never deletes valid data prematurely.
- Partitioned catalogs and manifests pointing to incomplete generations.
- Post-startup reconciliation recovering missed events.

Reconciling the inventory against a known test dataset verifies entry counts, total sizes, object types, and statuses. When checksums are enabled, verify source and backup hashes under the same algorithm.

## 20. Recommended Operational Workflow

An inventory workflow can operate as follows:

1. Load root and scope policies from validated configuration.
2. Create a new generation in `PENDING` state.
3. Traverse the tree and collect metadata; avoid opening payloads during normal inventory.
4. Stream entries in batches into catalog shards.
5. Record errors, inaccessible paths, and inspected entry counts.
6. Compare metadata against the previous generation to detect new, changed, missing, or hash-eligible entries.
7. Compute checksums selectively according to policy.
8. Verify manifest, entry counts, and shard checksums.
9. Publish the new generation via manifest or appropriate replacement step.
10. Maintain `WatchService` for incremental updates and run periodic reconciliation to fix drift.
11. Apply retention to old generations and tombstones once the new snapshot is confirmed.

If the system cannot capture a consistent snapshot, the manifest should explicitly mark the inventory as best-effort with start/end timestamps. Backup or restore procedures should rely on real snapshots or application generation protocols when strong consistency is required.

## Conclusion

A directory tree can be inventoried without reading every file's payload by traversing directory entries and collecting metadata through `BasicFileAttributes`. Inventories should record relative paths, object types, sizes, timestamps, generations, and access statuses; checksums are computed only when content verification is required. Combining catalog snapshots, incremental updates via `WatchService`, and periodic reconciliation lowers I/O while still catching changes. Remember that metadata is not proof of integrity, `WatchService` is not a durable log, and a directory scan does not by itself produce a transactional snapshot.
