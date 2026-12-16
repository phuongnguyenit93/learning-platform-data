# Naming Data Files, Temporary Files, Lock Files, and Index Files

In a file-based storage application, filenames are part of the operational protocol. The application must distinguish primary data files, journals, snapshots, temporary files being written, inter-process lock files, and rebuildable indexes. If file types use arbitrary names or ambiguous conventions, the application can easily overwrite the wrong data, read the wrong version, delete files still in use, or fail to determine where to recover after a failure.

A good naming convention should answer: which object does this file belong to, what kind of data does it hold, which format and generation is it, and is it a published complete file or a temporary artifact? The convention must stay consistent across all processes, be safe on the target filesystem, be verifiable in code, and support cleanup without losing needed data.

## 1. Starting from the Role of Each File Type

Do not pick filenames before defining data lifecycles and roles. In an example account management system, a directory might contain:

| File Type | Role | Source of Truth? | Rebuildable? |
|---|---|---:|---:|
| Journal | Stores committed changes in order. | Yes, if chosen as source of truth. | Should not depend on another rebuild. |
| Snapshot | Stores state at a sequence/checkpoint for fast startup. | Usually no; checkpoint of journal. | Can be rebuilt from the journal. |
| Data segment | Stores immutable data or a data partition. | Depends on design. | Depends on data source. |
| Manifest | Publishes a generation and consistent file set. | Publication point for current version. | Can be regenerated only if valid generation is certain. |
| Temporary file | Holds content being constructed before publish. | No. | Can be deleted once confirmed unused. |
| Lock file | Provides a stable object for processes to lock together. | Contains no business state. | Should not be deleted while application runs. |
| Index | Maps lookup keys to data positions or IDs. | Usually no. | Usually rebuildable. |
| Backup | Recovery copy at a point in time or generation. | Standby copy. | Does not replace restore verification. |

This classification governs naming, write permissions, replacement rules, and cleanup policies. For instance, snapshots can be replaced by newer generations; journals are typically append-only; indexes can be deleted and rebuilt; lock files must retain the same path throughout process coordination.

## 2. A Visually Identifiable Directory Structure

Example layout for an account-based storage application:

```text
store/
  accounts/
    2f/
      account-2f8a....dat
      account-2f8a....journal
      account-2f8a....snapshot-0000000042.snap
      account-2f8a....index-v3.idx
      account-2f8a....lock
  manifests/
    accounts.current
  tmp/
    account-2f8a....snapshot-0000000043.<random>.tmp
  backup/
    generation-0000000042/
      manifest.json
      ...
```

This is just one example. Small applications may not need sharding or a separate `tmp` directory; large applications may partition by tenant, range, or hash prefix. What matters is that every process uses the exact same ID-to-path mapping and the exact same file classification rules.

### 2.1. Grouping by Data Type or by Object?

Two common organization patterns:

**By object:** all files related to one account sit together. This is convenient when reading, backing up, or locking a single object. The downside is that a directory can accumulate very many files if the object count is large.

**By data type:** journals, snapshots, indexes, and locks live in separate directories. This makes applying permissions, quotas, cleanup, and monitoring by type convenient. Conversely, operating on one object requires accessing multiple directories.

Both can be combined: shard by hashed ID, then place typed files inside the shard directory. Avoid creating a directory with millions of entries if the filesystem and operational tools are not designed for that scale.

### 2.2. Using Stable, Meaningful Directory Names

Directory names should reflect stable partitions or data types, such as `accounts`, `journals`, `snapshots`, `indexes`, `locks`, `tmp`, and `backup`. Avoid UI-language-dependent names or mutable user names as root storage path segments.

If sharding is needed, use a stable mapping such as the first two characters of a hashed ID. Do not use `String.hashCode()` as a long-term shard identifier if the storage contract requires stability across versions or if algorithms may change. Specify the hash algorithm, input encoding, and shard count in a versioned schema or configuration.

## 3. Naming Conventions for Primary Data Files

Primary data filenames should be built from a stable object ID, data type, and format-describing extension. For example:

```text
account-<storage-id>.dat
account-<storage-id>.journal
account-<storage-id>.snapshot-<sequence>.snap
```

A convention can include these components:

| Component | Purpose | Example |
|---|---|---|
| Object type prefix | Helps identify the domain. | `account-`, `order-`. |
| Storage ID | Identifies the object stably, independent of display names. | UUID or random ID. |
| Role | Distinguishes main data, journal, snapshot, index. | `.journal`, `.snap`, `.idx`. |
| Generation/sequence | Distinguishes immutable versions. | `snapshot-0000000042`. |
| Format version | Selects the appropriate parser. | Header version or `-v3` suffix. |
| Extension | Hints content type to operational tools. | `.dat`, `.json`, `.idx`. |

Do not stuff all metadata into filenames. Information affecting parsing and consistency should live in headers or manifests. Filenames assist discovery and classification; headers and manifests confirm what the content actually is.

### 3.1. Use IDs Instead of Display Names

Display names can contain spaces, Unicode, separators, mixed casing, or change over time. Using them directly as physical names forces the application to handle collisions, normalization, non-portable characters, and path traversal.

A more stable approach:

- Generate a `storageId` when creating an object.
- Use `storageId` as the physical filename.
- Store the display name inside content or metadata.
- Use an index to map business names to `storageId` if lookup by name is required.

If external IDs may contain unsafe characters, encode or map them to a filename-safe form. For system-generated IDs, hex/hyphen UUIDs work well; for external IDs, consider namespaced hashes or URL-safe encoding while keeping the original ID in metadata for verification.

Avoid placing emails, phone numbers, customer names, or secrets in filenames unless necessary. Filenames frequently appear in logs, backup listings, admin UIs, and error messages; using random IDs reduces PII leakage.

### 3.2. Do Not Reuse Deleted IDs

If an object is deleted and a new object receives the same physical ID, old journal, snapshot, or backup files may be mistakenly associated with the new object. If business rules allow ID reuse, add a generation/epoch or tombstone to distinguish lifecycles. It is better to use non-reusable IDs within the storage layer.

## 4. Naming Conventions for Temporary Files

Temporary files hold unpublished content. They commonly appear when writing snapshots or manifests:

1. Create a unique temporary name in the same directory or on the same filesystem as the target.
2. Write the entire content.
3. Sync content with `FileChannel.force(true)` per durability contract.
4. Verify checksum or re-read if required by protocol.
5. Rename to the official generation name via `ATOMIC_MOVE` if supported.
6. Update the manifest/metadata publishing the version.

Example names:

```text
snapshot-0000000043.8d0f4c...tmp
manifest.current.2a9b...tmp
index-v3.4d11...tmp
```

### 4.1. Temporary Names Must Be Unique

Never use a fixed name like `snapshot.tmp` if multiple threads or processes might write concurrently. Two writers could open, truncate, or overwrite each other's files.

In Java, `Files.createTempFile` creates a temporary file with a unique name in the specified directory:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path createSnapshotTemp(Path target) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    String prefix = target.getFileName().toString() + ".";
    return Files.createTempFile(parent, prefix, ".tmp");
}
```

If file permissions or attributes need control on creation, use the overload accepting `FileAttribute<?>...` with platform-appropriate permissions. Do not create temporary files in the system temp directory if they will later be atomically moved to a different filesystem: cross-filesystem moves are usually not atomic.

### 4.2. Temporary Files Should Be on the Same Filesystem as the Target

Atomic moves generally require source and target to reside on the same supporting filesystem/provider. Thus, a simple approach is creating the temporary file directly in the target's parent directory:

```java
Path parent = target.toAbsolutePath().getParent();
Path temp = Files.createTempFile(parent, target.getFileName() + ".", ".tmp");
```

After writing and forcing:

```java
import java.nio.file.StandardCopyOption;

Files.move(temp, target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
```

A provider may throw `AtomicMoveNotSupportedException`. Define an explicit policy when atomic moves are unsupported. Never silently fall back to copy/delete and claim the snapshot was published atomically. Also verify replacement semantics when using `ATOMIC_MOVE`: behavior when the target exists can depend on the provider.

### 4.3. A Temporary Extension Is Not a Commit State

A `.tmp` suffix is merely a naming convention. Never conclude a file is valid just because `.tmp` is absent, or useless just because `.tmp` is present. Commit points must be defined by the publish protocol: rename, manifest, generation, or synced commit record.

When a manifest serves as the publication point, data files may exist on disk before being referenced by the manifest. Readers must ignore unpublished generations. On restart, the application can inspect orphaned temporary files and generations and clean them up according to policy.

## 5. Naming Conventions for Lock Files

Lock files help multiple processes coordinate updates to shared data. A lock path must remain stable for as long as processes may concurrently access it. For example:

```text
locks/account-<storage-id>.lock
```

Or placed next to the data:

```text
account-<storage-id>.lock
```

Pick one location and ensure every writer derives the exact same path after normalizing root and ID.

### 5.1. A Lock File Is a Stable Lock Target, Not a "Locked" Flag

A common mistake is creating a `.lock` file when starting an operation and deleting it on completion. If process A holds a lock on the file and deletes the path, process B can create a new file with the same name and lock a different inode/file object. Both A and B then believe they locked the same resource while actually holding locks on two separate objects.

With `FileLock`, keep the lock file stably in place and simply open/lock it. The file can be 0 bytes; its existence does not mean the resource is currently locked. Lock state is managed by the OS/provider on the open file handle.

Do not delete or replace lock files while the application is running. Releasing the lock happens via `FileLock.release()` or closing the channel; if a process dies, the OS normally releases the lock while the `.lock` file remains on disk. That is normal, not a stale lock to be deleted.

### 5.2. Locking Example with FileChannel

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withProcessLock(Path lockPath, IoAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
```

The example above uses a blocking exclusive lock. For non-blocking acquisition, use `tryLock()` and handle a `null` return. Within the same JVM, overlapping lock region requests throw `OverlappingFileLockException`; therefore, multithreaded applications may also need an in-process lock, such as `ReentrantLock`, before acquiring `FileLock`.

`FileLock` is advisory on many systems: every process writing the same data must follow the same protocol. Do not assume locks behave identically across all network filesystems, container volumes, or providers. Test in the actual deployment environment.

### 5.3. Lock Names Must Match the Lock Scope

If locking per account, derive the lock name from the account's storage ID. If updating a store-wide manifest, use a dedicated manifest lock such as `locks/store-manifest.lock`. Do not use one global lock for everything if it unnecessarily throttles parallelism; conversely, do not split locks so finely that a multi-file transaction is no longer protected as a unit.

The resource-to-lock-path mapping must be one-to-one for the lock scope. Two distinct IDs must never normalize to the same lock filename; two representations of the same ID must never map to different locks.

## 6. Naming Conventions for Index Files

Indexes accelerate lookups—for example, mapping transaction IDs to journal offsets or account keys to storage IDs. Indexes are usually derived data; journals or data segments remain the source of truth.

Index filenames should convey:

- The object or partition the index serves.
- The type of key indexed.
- The version of the index structure.
- The generation/checkpoint the index corresponds to.

Examples:

```text
account-<id>.transaction-index-v2.idx
account-<id>.name-index-v1.idx
partition-03.order-index-v4.idx
```

If an index reflects the journal up to sequence 42, metadata inside the index or manifest should record checkpoint 42. Do not rely solely on filenames for compatibility checks; headers should include magic bytes, format version, source generation/checkpoint, and checksum.

### 6.1. Indexes Must Declare Their Data Source

Suppose the journal has advanced to sequence 120 while the index is built only up to sequence 100. The application can:

- Load the index at sequence 100 and replay the journal from 101 to 120 to build a new index.
- Rebuild the entire index from the journal if the cost is acceptable.
- Reject the index if the checkpoint mismatches and cannot be replayed safely.

Never use an outdated index as if it reflects the latest data. A stale index can return wrong offsets, miss records, or cause incorrect reads.

### 6.2. Publishing Indexes by Generation

A safe approach is writing immutable index generations:

```text
transaction-index-v2-gen-0000000042.idx
transaction-index-v2-gen-0000000043.idx
```

After writing and verifying a new index generation, the manifest references that generation. Readers open only the index specified by the current manifest. Old indexes are retained until no readers need them and retention allows deletion.

If an index is corrupted, it can be rebuilt from the journal/data source. When rebuilding, write to a temporary file, force, publish, and update the manifest using the same protocol. Never overwrite an index currently open by readers unless the filesystem or design guarantees consistent versioning for readers.

## 7. Manifests and Generations: Filenames Do Not Replace Metadata

When multiple files form a consistent snapshot, a manifest describes the published generation. For example:

```json
{
  "generation": 43,
  "formatVersion": 2,
  "checkpointSequence": 120,
  "files": [
    {
      "name": "account-2f8a.snapshot-0000000120.snap",
      "length": 8192,
      "sha256": "..."
    },
    {
      "name": "transaction-index-v2-gen-0000000043.idx",
      "length": 4096,
      "sha256": "..."
    }
  ]
}
```

Generation names help operators identify versions quickly. The manifest is what precisely specifies the file set, lengths, checksums, format version, and checkpoint published together.

The current manifest name should be stable, such as `manifest.current`; on update, write `manifest.current.<random>.tmp`, force, and atomically move to replace the manifest. If history is needed, store immutable manifests `manifest-gen-0000000043.json` and keep a small pointer identifying the current generation.

Do not infer the current generation by picking the highest-numbered file if publishing can fail partway through. The highest generation file might be a temporary file or an uncommitted generation. The manifest/pointer is what defines the published version.

## 8. Extensions and Format Headers

Extensions like `.dat`, `.journal`, `.snap`, `.idx`, `.lock`, or `.tmp` help operators classify files, but they are not enough to validate contents. A `.idx` file might contain corrupted bytes or have been misnamed.

Data files should include a validating header or metadata:

```text
magic | formatVersion | flags | generation | payloadLength
```

When opening a file, verify magic, version, length, and checksum before using its contents. If the format version is unsupported, report a compatibility error rather than attempting to parse it with a similar format.

Do not rename extensions to "upgrade" formats without migration and compatibility rules. When schemas change incompatibly, create a new generation or a new version suffix, update the manifest, and only then prune old versions under retention rules.

## 9. Creating Safe Filenames in Java

Do not concatenate arbitrary input strings. Physical filenames should be generated from validated components, and paths combined with `Path.resolve`.

```java
import java.nio.file.Path;
import java.util.UUID;

static String newStorageId() {
    return UUID.randomUUID().toString();
}

static Path accountDataPath(Path root, String storageId) {
    if (storageId == null) {
        throw new IllegalArgumentException("Invalid storage ID");
    }

    final UUID id;
    try {
        id = UUID.fromString(storageId);
    } catch (IllegalArgumentException invalidId) {
        throw new IllegalArgumentException("Invalid storage ID", invalidId);
    }
    if (!id.toString().equalsIgnoreCase(storageId)) {
        throw new IllegalArgumentException("Non-canonical storage ID");
    }

    return root.resolve("accounts")
            .resolve("account-" + id + ".dat");
}
```

This example handles canonical UUID strings. If IDs use another format, define a corresponding validator. Never use display names as `storageId`.

### 9.1. Normalizing the Root Directory

The root directory should be configured once, created, and verified at startup. All data paths must resolve beneath that root. For critical data, protect parent directory permissions and handle symbolic links; `Path.normalize()` only resolves `.` and `..` lexically and does not prevent symlinks pointing outside.

Example of lexical containment check:

```java
Path root = configuredRoot.toAbsolutePath().normalize();
Path target = root.resolve(relativeName).normalize();
if (!target.startsWith(root)) {
    throw new IllegalArgumentException("Path escapes storage root");
}
```

This check is only one layer of protection. If directories could be modified by untrusted processes, enforce directory permissions, verify real paths where appropriate, and consider `SecureDirectoryStream` if supported by the provider to reduce race conditions.

### 9.2. Use CREATE_NEW When Names Must Be Unique

Never write `if (!Files.exists(path)) Files.createFile(path)` to enforce uniqueness; another process could create the file between the two calls. Use `CREATE_NEW` or `Files.createFile` so the filesystem checks and creates atomically in one step:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (var out = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    out.write(bytes);
}
```

If the name already exists, handle the collision per domain rules. Never silently truncate an existing file just because the name came from the same ID.

## 10. Naming Conventions and Collisions

Filenames can collide because:

- Two writers generate the same fixed temporary filename.
- Two distinct IDs become identical after lowercasing or normalization.
- The filesystem is case-insensitive.
- Names are truncated by length limits.
- A hash is truncated too aggressively or lacks collision checks.
- An ID is reused after deletion.

Mitigations:

1. Use stable IDs with sufficient entropy or uniquely managed system IDs.
2. Use `CREATE_NEW` when creating new objects.
3. Use random temporary names created via atomic APIs.
4. Keep normalization and case-handling rules consistent.
5. When using truncated hashes for sharding, store the full ID in content and verify collisions.
6. Include generation/epoch if objects have lifecycles and IDs can be reused.
7. Handle `FileAlreadyExistsException` as an expected conflict rather than overwriting automatically.

Never rely solely on timestamps to generate unique names. Clock resolution may be too coarse, clocks can jump backward, and multiple processes can create files within the same interval. Timestamps can add human-readable context, but random IDs or locked sequence generators are needed to guarantee uniqueness.

## 11. Cleaning Up Temporary and Orphaned Files

After a crash, directories may contain `.tmp` files, unpublished snapshot generations, or half-built indexes. Do not delete every `.tmp` file on startup without checking ownership and protocol state.

A safe cleanup workflow can:

1. Acquire a maintenance lock or the relevant partition lock.
2. Read the current manifest to see which generations/files are referenced.
3. Identify temporary files by defined prefix, suffix, and naming version.
4. Check file age, process/lease status if the protocol uses leases, and confirm no valid writer is creating the file.
5. Retain files needed for recovery or investigation.
6. Delete orphaned files per retention rules and log results.

Never use file age as the sole proof that a file is unused. A long-running job may keep a temporary file longer than a threshold; clocks can skew; another process may still be active. Cleanup should run under an appropriate lock or rely on explicit manifest/lease protocols.

### 11.1. Distinguishing Stale Lock Files from Stale Locks

A `.lock` file remaining after a process dies is normal with `FileLock`; OS locks are released when channels close or processes terminate. Never delete a lock file merely because it is old or sits on disk. Deleting and recreating it can cause processes to lock different file objects.

If an application uses file-content locks or self-managed leases, it needs an explicit protocol with owner IDs, expiration times, heartbeats, clock assumptions, and takeover rules. That is distinct from `FileLock`; do not mix the two concepts.

## 12. Backups and Generation Names

Backup names should indicate the generation or UTC creation time, while internal metadata records the exact checkpoint and file list. For example:

```text
backup/
  generation-0000000042/
  generation-0000000084/
  backup-20261209T031500Z/
```

If names include timestamps, use a lexicographically sortable format with an explicit timezone like `yyyyMMdd'T'HHmmss'Z'`. Timestamps aid identification; backup IDs or generations must still be unique.

A consistent backup must contain the manifest and every file referenced by the manifest, or a snapshot frozen under protocol. Never copy files piecemeal while they are changing and call the result a consistent backup. Lock writers, use filesystem snapshots, or back up immutable generations and verify checksums.

Do not overwrite an existing backup of the same name. Use `CREATE_NEW` or create a unique generation directory; if a collision occurs, stop and investigate rather than replacing the previous backup.

## 13. Consolidated Naming Convention Example

A system might publish the following convention:

| Type | Name Pattern | Lifecycle Rules |
|---|---|---|
| Account data | `account-<id>.dat` | Changed only via defined generation/publish. |
| Journal | `account-<id>.journal` | Appended under lock; monotonically increasing sequences. |
| Snapshot | `account-<id>.snapshot-<seq>.snap` | Immutable after publish; checkpoint in header. |
| Temporary snapshot | `account-<id>.snapshot-<seq>.<random>.tmp` | Uncommitted; only owning writer writes. |
| Lock | `account-<id>.lock` | Stable path; never deleted during operation. |
| Transaction index | `account-<id>.transaction-index-v2-gen-<g>.idx` | Derived; checkpoint and source generation in header. |
| Manifest | `manifest.current` | Stable pointer to published generation. |
| Temporary manifest | `manifest.current.<random>.tmp` | Used only prior to atomic publish. |
| Backup | `backup-generation-<g>/` | Immutable; includes manifest and checksums. |

Naming conventions should be implemented in one centralized place—such as `StoragePaths` or `FileNamingPolicy`—rather than letting each service build paths on its own. When changing rules, increment the version or provide an explicit migration.

## 14. Common Mistakes

| Mistake | Consequence | Correct Practice |
|---|---|---|
| Using a fixed `.tmp` filename | Writers can overwrite each other's files. | Use random names via `createTempFile`. |
| Placing temp files on another filesystem | Atomic moves may not be supported. | Create temp files in the same directory/filesystem as the target. |
| Deleting lock files after unlocking | Other processes may lock a different file object. | Keep the lock path stable; do not delete while running. |
| Treating `.lock` file existence as locked | Old files remain after a process crashes. | Rely on `FileLock` state or an explicit lease protocol. |
| Using user names as filenames | Path traversal, collisions, and PII leaks. | Use storage IDs and keep display names in metadata. |
| Treating indexes as source of truth | Stale/corrupted indexes break lookup correctness. | Keep indexes rebuildable from journals/data sources. |
| Picking highest sequence file as current | May select an uncommitted generation. | Use a manifest/pointer as the publication point. |
| Deleting all `.tmp` files at startup | May delete active writer files or recovery artifacts. | Clean up under locks using manifest/ownership checks. |
| Using timestamps as unique IDs | Collisions on identical ticks or clock skew. | Use random IDs or synchronized sequence generators. |
| Changing extensions to change schemas | Readers may misparse the format. | Use versioned headers and migrations. |

## 15. Naming Convention Design Checklist

- [ ] Each file type has a defined role and lifecycle.
- [ ] Physical names use stable storage IDs, not display names.
- [ ] Data, journal, snapshot, manifest, temp, lock, index, and backup names are clearly distinguished.
- [ ] Temporary names are unique and created with non-overwriting APIs.
- [ ] Temporary files reside on the same filesystem as the target when atomic moves are required.
- [ ] Lock paths remain stable and are never deleted/recreated while processes may hold locks.
- [ ] All writers adhere to the same locking protocol.
- [ ] Indexes record format version and source checkpoint/generation.
- [ ] Manifests determine the published generation; never infer solely from the highest name.
- [ ] Headers/checksums verify content rather than relying solely on extensions.
- [ ] Rules exist for collisions, case sensitivity, Unicode, and name length.
- [ ] Cleanup distinguishes active temporary files from orphaned files.
- [ ] Backups contain a consistent generation and can be restored.
- [ ] Naming rules are centralized in one module with versioning/migration.

## Conclusion

File naming conventions should reflect data roles and lifecycles. Primary data files use stable IDs; temporary files use unique names on the same filesystem as their target; lock files keep a stable path throughout coordination; indexes declare their version and checkpoint; manifests identify the published generation; and backups represent a consistent dataset.

Filenames aid identification and operations, while headers, checksums, manifests, locks, and commit protocols confirm which contents are valid. When these rules are implemented centrally and applied consistently by all processes, Java applications avoid accidental overwrites, recover partial writes cleanly, and maintain lookup capability even when indexes or snapshots must be rebuilt.
