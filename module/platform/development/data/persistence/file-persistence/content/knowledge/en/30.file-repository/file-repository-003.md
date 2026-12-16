# Implementing a One-File-Per-Object Repository

## Lesson Objectives

A file-based repository can store each business object in its own separate file. For example, each customer profile has its own file, each device configuration has its own file, or each generation's metadata is stored independently. This organization allows reading and updating a single object without scanning or rewriting the entire store.

The one-file-per-object model fits well when objects are moderate in size, accessed primarily by ID, and the file count stays within the filesystem's management capabilities. It requires clear design for mapping object IDs to paths, record formats, schema versions, atomic writes, concurrency synchronization, indexing, backups, recovery, and bounding file counts per directory.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, the repository must safeguard data via `Path`, `Files`, `FileChannel`, atomic replacement, inter-process locking, and integrity controls. This lesson builds a design implementable in Java 11 or later while highlighting limits when object counts grow large or multiple processes access the store concurrently.

This lesson covers:

- When to choose the one-file-per-object model.
- Designing object IDs and mapping IDs to safe paths.
- Organizing directories and sharding to bound entry counts.
- Record formats, schema versions, and checksums.
- Bounded reading, validation, and handling corrupted files.
- Writing temp files, forcing, and atomic replacement.
- Concurrency, revision checks, `FileLock`, and fencing.
- Indexes, caches, listing/pagination, and deletion lifecycles.
- Backups, restores, migrations, recovery, and operations.
- A Java NIO repository skeleton and testing.

## 1. The One-File-Per-Object Model

Each object is stored in an independent file:

~~~text
repository/
  objects/
    00/
      00a1...e9.obj
      00b2...f0.obj
    01/
      01c3...a1.obj
  locks/
    00a1...e9.lck
  metadata/
    repository.meta
~~~

The filename is derived from the object ID using a deterministic rule. Each file contains a complete record consisting of a header, metadata, payload, and integrity check.

Reading an object usually requires resolving the path and reading that file. Updating an object can write the new version to a temporary file and replace the pathname via a controlled publication step.

## 2. When Is This Model Appropriate?

The one-file-per-object model is suitable when:

- Objects are small or medium in size.
- Access is primarily by object ID.
- Updates typically replace the entire object.
- Object counts and creation/deletion rates fit within filesystem limits.
- Strong multi-object transactions are not required.
- Per-file metadata overhead is acceptable.
- Indexes can be rebuilt from the object files.

Suitable examples: profiles, configurations, job metadata, device state, small manifests, and persistent object caches.

## 3. When Should You Avoid It?

Consider a different model if:

- You have tens or hundreds of millions of small objects.
- Complex multi-criteria queries or sorting/filtering are needed.
- Atomic transactions across multiple objects are required.
- Multiple writers update the same object at high frequency.
- Continuous appends to large objects are required.
- Directory metadata becomes a bottleneck.
- Full-dataset snapshots/backups with strong consistency are required.
- Complex replication or multi-host coordination is needed.

One file per object does not turn a filesystem into a database with transactions and a query planner. When workloads exceed these limits, an embedded database or database server may be more suitable.

## 4. Defining the Repository Contract

Before writing implementation code, define the API and semantics:

| Operation | Contract to Define |
|---|---|
| `find(id)` | Returns object, not found, or corruption |
| `create(id, value)` | Creates only when absent |
| `save(id, value)` | Controlled replacement |
| `update(id, expectedRevision, f)` | Compare-and-set revision |
| `delete(id)` | Logical or physical deletion |
| `exists(id)` | Whether tombstones are tracked |
| `list(cursor, limit)` | Ordering and snapshot semantics |
| `verify(id)` | Format/integrity verification |
| `backup(snapshot)` | Captures a consistent set of objects |

Explicitly define exceptions, retryability, durability levels, and process crash behavior. Never leave callers guessing whether `save` overwrites existing data.

## 5. An Object ID Is an Identifier, Not a Path

Never use user-supplied names or values directly as filenames. Object IDs should follow a bounded, stable format, such as a UUID or an opaque identifier encoded with a safe alphabet.

IDs should never contain:

- Slashes or backslashes.
- Drive prefixes or UNC prefixes.
- Single-dot or double-dot components.
- Control characters.
- Usernames, emails, or PII unless strictly required.
- Unbounded-length data.

The path is an internal repository detail. Callers pass an ID, and the repository decides the path.

## 6. Mapping UUIDs to Filenames

For UUIDs, hyphens can be stripped to produce a lowercase hex string:

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path objectPath(Path objectsRoot, UUID id) {
    String hex = id.toString().replace("-", "");
    String shard = hex.substring(0, 2);

    return objectsRoot
        .resolve(shard)
        .resolve(hex + ".obj");
}
~~~

A UUID yields 32 hex characters without hyphens. The first two characters distribute objects across 256 shard directories. The repository should still verify that the normalized path lies beneath `objectsRoot` and that parent directories are protected.

## 7. Do Not Accept Arbitrary String IDs as Path Components

If the API accepts a `String` ID, parse and validate it before resolving. Example with canonical UUIDs:

~~~java
static UUID parseObjectId(String value) {
    UUID id = UUID.fromString(value);
    if (!id.toString().equalsIgnoreCase(value)) {
        throw new IllegalArgumentException("Non-canonical object ID");
    }
    return id;
}
~~~

Do not rely on `normalize` as the sole defense against traversal. Enforcing a strict ID grammar incapable of containing separators is the first line of defense.

## 8. Sharding to Prevent Overly Large Directories

A single directory with too many entries slows down listing, backups, cleanup, and metadata operations. Sharding distributes objects across subdirectories by ID prefix.

Example:

~~~text
objects/
  00/
  01/
  02/
  ...
  fe/
  ff/
~~~

With hex UUIDs, the first two characters create 256 shards. If the object count grows very large, add another prefix level. Choose the shard count based on object count, filesystem characteristics, and actual benchmarks.

Do not create one directory per object unless each object has multiple subfiles or an independent lifecycle requiring directory ownership.

## 9. Setting Limits Per Shard

There is no universal entry threshold across all filesystems. Set operational targets, such as maximum files per shard, and measure:

- Create/delete latency.
- Directory enumeration time.
- Backup duration.
- Startup scan duration.
- Metadata IOPS.
- Cleanup throughput.

When shards exceed thresholds, a migration/rebalance protocol is required. Never alter the mapping algorithm in place because old object paths will no longer be found.

## 10. Repository Layout and Metadata

A sample layout:

~~~text
repository/
  repository.meta
  objects/
    00/
    01/
  locks/
    00/
    01/
  indexes/
    by-status/
  temp/
  quarantine/
  backup-staging/
~~~

- `repository.meta` holds the repository ID, format version, and configuration metadata.
- `objects` holds the primary records.
- `locks` holds stable lock artifacts.
- `indexes` holds rebuildable derived data.
- `temp` holds files under construction.
- `quarantine` holds corrupted files awaiting investigation.
- `backup-staging` holds temporary backup artifacts.

Do not place `temp` on a different filesystem if atomic moves to object paths are required.

## 11. Distinguishing Primary Records and Indexes

Object files are the primary source of data. Indexes speed up queries by attributes such as status, owner, or update time.

Indexes should be treated as derived data unless the protocol includes transactions guaranteeing consistency between objects and indexes. If an index becomes corrupted, the repository can rebuild it by scanning object files and reading metadata.

Never return results from an index without verifying the object still exists and its revision still matches when consistency requires it.

## 12. Record Formats Need Explicit Headers

Do not merely serialize objects to JSON or bytes and write them arbitrarily. An envelope can contain:

~~~text
magic
formatVersion
schemaVersion
objectId
revision
createdAt
updatedAt
payloadLength
payload
checksum
~~~

The header helps readers verify the file matches the repository format. The `objectId` inside must match the ID derived from the path; this detects misplaced files or mapping errors.

## 13. Separating Format Version and Schema Version

- Format version describes framing, byte order, headers, checksums, and how to read the file.
- Schema version describes the business payload structure.

You can switch from JSON to a binary codec while preserving the business schema, or add a field to the schema without changing the envelope. Separate versions keep migrations clean.

Readers must define which versions are supported, which require migration, and which must be rejected. Never silently read a future format by ignoring unknown fields if doing so alters semantics.

## 14. Choosing a Codec with a Stable Contract

The repository should depend on a codec interface:

~~~java
interface RecordCodec<T> {
    byte[] encode(T value) throws Exception;
    T decode(byte[] payload, int schemaVersion) throws Exception;
}
~~~

The codec handles payload serialization/deserialization. The envelope handles object ID, revision, length, format, checksum, and integrity.

Avoid Java native serialization for long-lived files unless class evolution and deserialization security are tightly controlled. JSON, CBOR, Protocol Buffers, or schema-based binary formats are generally easier to version when properly configured.

## 15. Bounding Record Sizes

An object file must never be read unboundedly into the heap. Enforce:

- Maximum file size.
- Maximum payload size.
- Maximum string/collection length.
- Maximum nesting depth if supported by the codec.
- Maximum decompressed size if payloads are compressed.
- Maximum decode time or resource budget.

Check sizes before allocating. An abnormally large file may indicate corruption or malicious input.

## 16. Checksums and Integrity

Checksums detect accidental corruption or truncated files. CRC32C can be used for fast error checking, and SHA-256 when a stronger digest is needed.

If an attacker can modify files, checksums do not authenticate origin. Use a MAC or digital signature with separately managed keys if the threat model requires authenticity.

Integrity checks should cover critical header fields and the payload, for example:

~~~text
digest = SHA-256(
    magic || formatVersion || schemaVersion ||
    objectId || revision || payloadLength || payload
)
~~~

Never compute the checksum over a different representation than the actual bytes stored.

## 17. Java: Conceptual Envelope and Checksum

A codec produces payload bytes; the envelope writer adds metadata and a digest. Simple structure example:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable", e);
    }
}

static byte[] encodeEnvelope(
        UUID id,
        long revision,
        int schemaVersion,
        byte[] payload) {

    if (id == null || payload == null || revision < 0
            || schemaVersion < 1 || payload.length > 16 * 1024 * 1024) {
        throw new IllegalArgumentException("Invalid envelope input");
    }

    byte[] idBytes = id.toString().getBytes(
        java.nio.charset.StandardCharsets.US_ASCII
    );

    final int bodyLength;
    try {
        bodyLength = Math.addExact(
            22 + idBytes.length,
            payload.length
        );
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Envelope too large", overflow);
    }

    ByteBuffer body = ByteBuffer.allocate(bodyLength)
        .order(ByteOrder.BIG_ENDIAN);

    body.putInt(0x46505231); // FPR1
    body.putShort((short) 1); // format version
    body.putShort((short) schemaVersion);
    body.putShort((short) idBytes.length);
    body.put(idBytes);
    body.putLong(revision);
    body.putInt(payload.length);
    body.put(payload);

    byte[] bodyBytes = body.array();
    byte[] digest = sha256(bodyBytes);

    ByteBuffer result = ByteBuffer.allocate(
        Math.addExact(bodyBytes.length, digest.length)
    );
    result.put(bodyBytes);
    result.put(digest);
    return result.array();
}
~~~

This illustrates envelope construction, not a production parser. The parser must validate magic, version, lengths, overflow, object ID, revision, and digest before decoding the payload. Never cast lengths from untrusted files to `int` before checking limits.

## 18. Reading Objects Safely

Read workflow:

1. Validate object ID.
2. Compute path from ID.
3. Open file with `NOFOLLOW_LINKS` if supported by the provider.
4. Verify file type and size.
5. Read within bounds.
6. Parse envelope.
7. Verify format/schema versions.
8. Verify the embedded object ID matches the path.
9. Verify checksum/MAC.
10. Decode payload.
11. Return object with revision/metadata.

Never return a payload before integrity validation completes if the API promises only valid objects.

## 19. Distinguishing Not Found from Corruption

The repository should define distinct error outcomes:

| Outcome | Meaning |
|---|---|
| `NotFound` | File does not exist |
| `CorruptRecord` | Header, length, checksum, or payload invalid |
| `UnsupportedVersion` | Unsupported format/schema |
| `AccessDenied` | Service identity lacks permissions |
| `StorageUnavailable` | Filesystem inaccessible |
| `Conflict` | Revision no longer matches |
| `InvalidId` | Invalid ID |

Do not catch every `IOException` and return `Optional.empty`. Doing so turns corruption and permission failures into missing objects, risking data loss when callers create a new record under the same ID.

## 20. Java: Checking Size Limits Before Reading

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static long checkedFileSize(Path file, long maxBytes)
        throws IOException {

    BasicFileAttributes attrs = Files.readAttributes(
        file,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (!attrs.isRegularFile()) {
        throw new IOException("Object path is not a regular file");
    }

    long size = attrs.size();
    if (size < 0 || size > maxBytes) {
        throw new IOException("Object file exceeds size limit");
    }

    return size;
}
~~~

Attributes can change after the check. In environments where an attacker can modify directories, protect parent directories and open files safely; checking size then opening a path creates a check-then-open race if the namespace is untrusted.

## 21. Writing an Object: Temp Then Publish

Never truncate an active object file and write the new payload in place. Readers could see an empty or partial file. Safe pattern:

1. Serialize the object and construct the envelope.
2. Create a temp file in the same shard directory.
3. Write all bytes.
4. Force temp according to durability policy.
5. Close the channel.
6. Verify temp if required.
7. Atomically replace the target.
8. Write index/outbox updates per consistency protocol.
9. Clean up leftover temp files after crashes.

If the provider does not support atomic move, do not silently fall back to copy/delete when the contract requires atomic visibility.

## 22. Java: Writing Temp and Atomic Replace

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceAtomically(Path target, byte[] bytes)
        throws IOException {

    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Target lacks parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, ".object-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Temp write made no progress");
                }
            }
            channel.force(true);
        }

        try {
            Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Filesystem does not support atomic replace", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

`ATOMIC_MOVE` behavior when the target already exists is provider-dependent; test on the target filesystem. File `force` alone does not guarantee the directory entry survives power loss on every OS. If strong durability is required, design directory sync/provider-specific handling and run crash tests.

## 23. Create Differs from Replace

`create(id, value)` must ensure the object does not already exist. `save(id, value)` can replace the current object according to revision or policy.

Do not reuse the same helper and accidentally allow `create` to overwrite. `CREATE_NEW` is useful for create-only semantics, though concurrency and publication still require a lock/commit protocol.

For immutable objects, you can write uniquely named generation files and publish a pointer or metadata reference. For mutable object files, lock and check revisions before replacing.

## 24. Revisions and Optimistic Concurrency

Each record should carry a monotonically increasing revision:

~~~text
objectId=...
revision=18
payload=...
~~~

The caller reads revision 18, computes an update, and sends `expectedRevision=18`. The repository commits only if the current revision is still 18; if another writer already saved revision 19, it returns `Conflict`.

This prevents lost updates when two requests read the same version and overwrite each other. The revision check must happen inside the critical section alongside the replace, not merely before acquiring the lock.

## 25. Locking Within the JVM and Across Processes

There are two coordination layers:

- JVM lock/striped locks to prevent two threads in the same process from triggering overlapping `FileLock` errors.
- OS `FileLock` on a stable lock file to coordinate processes, if supported by the provider/filesystem.

Lock files should be separate from object files because object files are replaced via rename. Never delete lock files during operation; if another process holds a lock on the old file and the file is unlinked/recreated, processes may lock two distinct filesystem objects.

`FileLock` may be advisory and its semantics differ on NFS/SMB. Test on the actual provider; multi-host deployments need a coordinator or backend with explicit fencing if locks are insufficient.

## 26. Java: Per-Object-ID Locking

Skeleton using striped JVM locks and lock files:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class ObjectLockManager {
    private final ReentrantLock[] stripes;
    private final Path lockRoot;

    ObjectLockManager(Path lockRoot, int stripeCount)
            throws IOException {
        if (stripeCount < 1) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }
        this.lockRoot = lockRoot;
        Files.createDirectories(lockRoot);
        this.stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    <T> T withLock(String safeId, IOCallable<T> action)
            throws Exception {
        int index = Math.floorMod(safeId.hashCode(), stripes.length);
        ReentrantLock local = stripes[index];
        local.lock();
        try {
            Path lockFile = lockRoot.resolve(safeId + ".lck");
            try (FileChannel channel = FileChannel.open(
                    lockFile,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = channel.lock()) {
                return action.call();
            }
        } finally {
            local.unlock();
        }
    }

    interface IOCallable<T> {
        T call() throws Exception;
    }
}
~~~

`safeId` must be a validated/encoded ID, not an arbitrary path input. Striped locks may lock two distinct IDs mapped to the same stripe; this only reduces concurrency and never corrupts data. Never delete lock files while the repository is running.

The stripes in this example belong to one `ObjectLockManager` instance. All repository instances sharing a store root within one JVM must share the same manager/lock registry; if each creates its own stripes, two threads can still call `FileChannel.lock` on the same lock file and encounter `OverlappingFileLockException`. `FileLock` does not replace JVM coordination. If timeouts are required, loop with `tryLock` under a deadline and handle `OverlappingFileLockException` explicitly; never block request threads indefinitely.

## 27. Revision Check Must Happen Under the Lock

Update sequence:

1. Acquire JVM lock.
2. Acquire process lock.
3. Read current record.
4. Verify envelope and revision.
5. Compare `expectedRevision`.
6. Construct new revision.
7. Write temp, force, and verify.
8. Atomically replace.
9. Update outbox/index per protocol.
10. Release locks.

If the revision check runs before locking, two writers can both observe revision 18 and publish revision 19. One update is then lost even though each individual file replacement was atomic.

## 28. Java: Updating with Expected Revision

~~~java
final class Stored<T> {
    final T value;
    final long revision;

    Stored(T value, long revision) {
        this.value = value;
        this.revision = revision;
    }
}

static <T> Stored<T> nextRevision(
        Stored<T> current,
        long expectedRevision,
        T replacement) {

    if (current.revision != expectedRevision) {
        throw new IllegalStateException("Revision conflict");
    }

    if (current.revision == Long.MAX_VALUE) {
        throw new IllegalStateException("Revision exhausted");
    }

    return new Stored<>(replacement, current.revision + 1);
}
~~~

This illustrates pure logic only. The repository must call it under the lock and persist the new version before reporting success. Production APIs should use a dedicated `Conflict` exception rather than generic `IllegalStateException`.

## 29. Atomic File Updates Are Not Multi-Object Transactions

If a business operation updates two objects A and B, replacing A and then replacing B can crash in between. Per-file atomicity does not make two files commit together.

Options:

- A journal/transaction log recording intent and commit markers.
- A generation manifest containing a multi-object snapshot.
- An outbox with reconciliation.
- A single-writer protocol with recovery.
- Moving to a database if multi-object transactions are frequent.

Never label a single-file repository a transactional database without a multi-file protocol.

## 30. Indexes Are Derived Data

An index might map status or owner to object IDs. If updating the object and index are independent operations, a crash can leave the index stale.

Safe pattern:

- Object records are the source of truth.
- Write objects and outbox/index updates per protocol.
- Index entries store the object revision.
- Readers verify revisions before trusting index results.
- Rebuild indexes from object files when needed.
- Write a checkpoint/index generation after rebuild finishes.

If index and object must commit atomically together, use a transaction journal or shared manifest pointer.

## 31. Listing and Pagination on the Filesystem

Directory listing can be slow and return unstable orderings. Never assume `Files.list` returns items ordered by ID or update time.

For list APIs:

- Use an index if queries require sorting/filtering.
- When scanning shards, read in batches.
- Enforce a maximum page size.
- Cursors must define ordering and snapshot semantics.
- Handle files disappearing mid-scan.
- Skip temp/quarantine/lock files.
- Never expose absolute paths.

For consistent pagination across requests, cursors must embed an index generation or snapshot token. A cursor holding only the last filename can skip or duplicate entries during concurrent additions/deletions.

## 32. Caching and Invalidation

Caching objects by ID reduces disk reads but requires revision-aware invalidation. Multiple processes may modify an object without another process's cache knowing.

Options:

- Bounded TTL with accepted staleness.
- Version/revision checks against metadata.
- Invalidation events/journals.
- Request-scoped snapshot caching only.
- Avoiding caching for objects with strong consistency needs when no coherence protocol exists.

Never treat an in-memory cache as the source of truth. After restarts, the repository must read files and verify integrity.

## 33. Deletion: Physical Delete or Tombstone?

Physical deletion removes the pathname immediately. Yet if indexes, backups, readers, or audits still hold references, immediate deletion can cause errors.

Tombstones store a deleted state and a new revision. Physical cleanup runs after retention/reference gates expire.

For object files, a tombstone can be an envelope record with a deleted flag, or a dedicated tombstone record in a journal. Choose one approach and clearly define `find`/`list` semantics.

`find(id)` may return `NotFound` for tombstones while audits/replication still observe that deletion occurred.

## 34. Java: Controlled Idempotent Deletion

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteIfPresent(Path objectFile) throws IOException {
    return Files.deleteIfExists(objectFile);
}
~~~

This helper is just a filesystem operation. A production repository must hold the object lock, verify ID/generation, and update tombstones/indexes/outboxes per protocol. Never allow a late-arriving retry task to delete a newly recreated object at the same path; use non-reused IDs or generation-specific filenames.

## 35. Temp Files and Orphan Recovery

Crashes can leave behind temp files. Temp files should have:

- Distinct prefixes/suffixes.
- Job/operation IDs or a naming convention.
- Same shard directory when atomic moves are required.
- Exclusion from being read as active objects.
- Ownership/leases if writers may pause for long periods.

Startup cleanup must not delete all `.tmp` files purely by `mtime`. Check task state, process ownership, leases, and minimum age per policy. Move temp files of unknown origin to quarantine instead of deleting blindly.

## 36. Quarantining Corrupted Files

When a record's checksum or header fails validation:

1. Do not decode/return the payload as a valid object.
2. Record an integrity event with object ID, logical path, and error code.
3. Preserve the original file if investigation is needed.
4. Copy/hash to an evidence area per policy.
5. Optionally move the file to quarantine under lock if permitted by protocol.
6. Never create an empty replacement object under the same ID.
7. Recover from backup or rebuild per the recovery plan.

Read failures must never become `NotFound`. Corruption must surface distinctly so callers do not overwrite it with default data.

## 37. Repository Backups

Backups need a consistent snapshot. You can:

- Pin an immutable generation.
- Pause writers or use a journal high-water mark.
- Copy object files shard by shard.
- Capture metadata/index checkpoints.
- Record a catalog, file count, byte count, and checksums.
- Verify the backup before releasing pins.

If object files are mutable and writers keep modifying files during a scan, the backup can mix revisions. Record the exact snapshot point and any replay logs required.

## 38. Restores and Migrations

Restore into a separate staging root. Verify repository ID, format version, schema, object ID/path mappings, checksums, file counts, and index references before cutover.

Format migrations should write new files or new generations. Do not mutate millions of objects in place without checkpoints, progress tracking, and a rollback plan. Readers must know which schema versions are supported during rolling deployments.

## 39. Performance and Filesystem Limits

Because each object is a file, metadata costs can be significant:

- Inode/MFT entries.
- Directory lookups and enumeration.
- Open/close system calls.
- Per-file ACLs/metadata.
- Backup file counts.
- Antivirus/indexer overhead.
- Network round trips on shared filesystems.

Benchmark across object size distributions, read/write ratios, shard counts, concurrency, filesystem types, and cache states. Measure p50/p95/p99, IOPS, metadata latency, open handles, disk usage, and recovery scan times.

If object counts grow rapidly, consider migrating to pack files/segment stores or a database; migrations require mapping and verification.

## 40. File Descriptors and Batching

Do not keep thousands of `FileChannel`s open simultaneously unnecessarily. Use `try-with-resources` and close channels early. Batched reads can reduce overhead, but bound open handles and in-flight bytes.

Never leave channels open indefinitely merely to avoid open costs if doing so exhausts handles or blocks delete/replace operations on Windows. Cache metadata instead of unboundedly caching channels where appropriate.

## 41. Repository Interfaces and Separation of Concerns

Separate responsibilities into:

- ObjectId codec: parses and validates IDs.
- Path mapper: maps IDs to shards/paths.
- Record codec: serializes payloads.
- Envelope codec: format/revision/checksum.
- Storage engine: open/read/write/move/force.
- Lock manager: JVM and process coordination.
- Index manager: derived indexes.
- Repository service: business semantics.
- Recovery/maintenance: scan, verify, quarantine, rebuild.

Layer separation enables testing each contract and swapping providers without exposing filesystem details to business logic.

## 42. Java: Minimal Repository Interface

~~~java
import java.util.Optional;
import java.util.UUID;

interface FileRepository<T> {
    Optional<Stored<T>> find(UUID id) throws Exception;

    void create(UUID id, T value) throws Exception;

    Stored<T> update(
        UUID id,
        long expectedRevision,
        T replacement
    ) throws Exception;

    void delete(UUID id, long expectedRevision) throws Exception;
}
~~~

This interface intentionally requires `expectedRevision` on update/delete to prevent lost updates. Production exceptions should distinguish `NotFound`, `Conflict`, `CorruptRecord`, `UnsupportedVersion`, and `StorageUnavailable`.

## 43. Contract-Based Repository Testing

Unit tests:

- ID validation and path mapping.
- Envelope encode/decode.
- Schema/format versions.
- Length limits and checksum mismatches.
- Create-only semantics.
- Revision conflicts.
- Temp cleanup on write failure.
- `NotFound` vs. `CorruptRecord`.

Integration tests:

- Atomic replacement on the target filesystem.
- Readers holding handles during updates.
- Concurrent updates across two threads and two processes.
- `FileLock` behavior.
- Disk full / permission denied.
- Crashes before/after force and move.
- Temp/orphan recovery.
- Index rebuilds.
- Backup/restore staging.
- Shard directory growth.

Tests must verify contents and revisions, not merely assert no exceptions were thrown.

## 44. Observability and Operations

Monitor:

- Object counts and counts per shard.
- Object size distributions.
- Read/write latencies.
- Conflict rates.
- Checksum failure / corruption counts.
- Open channel/handle counts.
- Lock wait/hold durations.
- Atomic move failures.
- Temp/orphan counts.
- Index lag / rebuild durations.
- Backup age and verification status.
- Free disk space and inode usage.

Log opaque object IDs, revisions, operation IDs, and error codes. Avoid logging payloads or paths containing PII. Corruption and permission failures require dedicated alerts; never lump them into generic read failures.

## 45. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using raw object ID directly as path | Traversal and path collisions | Validate/encode IDs |
| Putting all files in one directory | Slow metadata/listing | Sharding |
| Overwriting active file via truncate | Readers see partial data | Temp + atomic publish |
| No revision tracking | Lost updates | Optimistic concurrency |
| Checking revision outside lock | Two writers both commit | Check inside critical section |
| JVM-only locks | Other processes still write | `FileLock`/coordinator |
| Deleting active lock files | Split lock identity | Keep lock files stable |
| Treating index as source of truth | Stale index loses objects | Object record is source |
| Updating object and index separately | Crashes create inconsistencies | Outbox/journal/rebuild |
| Turning all `IOException` into `NotFound` | Hides corruption/permissions | Error taxonomy |
| Reading files unboundedly | Heap exhaustion | Size limits |
| Cleaning temp files by `mtime` | Deletes live writer's temp | Leases/task ownership |
| Assuming atomic move is portable | Replacement violates contract | Test on provider |
| Using for multi-object transactions | Partial commits | Journal/DB |
| Never benchmarking file counts | Metadata bottlenecks | Load tests and migration thresholds |

## 46. Implementation Workflow

1. Determine object sizes, counts, access patterns, and consistency needs.
2. Define the repository API and error taxonomy.
3. Select an opaque, canonical, non-reused object ID.
4. Design stable shard mappings.
5. Define the envelope, format/schema versions, and checksums.
6. Implement bounded reads and validation prior to decoding.
7. Implement create-only and temp-plus-atomic-replace flows.
8. Add revision checks under locks.
9. Select JVM locks and process coordination fitting the provider.
10. Build derived indexes with an outbox/rebuild protocol.
11. Define tombstones, cleanup, and quarantine rules.
12. Build backup/restore snapshots and migrations.
13. Add metrics, alerts, and startup recovery.
14. Test concurrency, crashes, permissions, corruption, and scale.
15. Establish thresholds to switch models when file counts or transaction needs outgrow limits.

## Design Checklist

Before shipping a file repository to production:

- Does the object ID have a strict grammar free of path syntax?
- Does the path mapper implement stable sharding and root containment?
- Are directory entry counts bounded and measured?
- Does the record envelope contain magic, version, ID, revision, length, and checksum?
- Are payloads/schemas versioned with a migration policy?
- Do readers check file size limits before allocating?
- Are `NotFound`, corruption, and permission failures distinguished?
- Do writers use same-filesystem temp files, force, and controlled publication?
- Has atomic move been tested on the target provider?
- Is the revision check inside the lock?
- Is multi-process locking/fencing suitable for the deployment?
- Are lock files kept stable?
- Can indexes be rebuilt from object files?
- Do multi-object updates have a transaction/journal protocol?
- Do deletes have tombstone/retention/reference gates?
- Do temp/orphan/quarantine files have a recovery policy?
- Do backups record a snapshot point and checksums?
- Are restores staged and verified before cutover?
- Do metrics track object counts, shard sizes, latencies, corruption, and lock waits?
- Are benchmarks and migration thresholds defined for growing file counts?

## Conclusion

A one-file-per-object repository offers simple access by ID and allows replacing individual records independently. To be reliable, it needs IDs that cannot become arbitrary paths, stable sharding rules, versioned and integrity-checked envelopes, bounded reads, atomic publication, and revision checks under coordination locks.

Indexes should remain rebuildable derived data; deletes require lifecycle/tombstone handling; backups must pin a consistent snapshot; and corruption must be kept distinct from `NotFound`. Atomic replacement of individual files does not provide transactions across multiple objects. When workloads require rich queries, multi-object transactions, or massive file counts, consider pack/segment stores or a database.

Benchmark on the real deployment filesystem and monitor metadata latency, file counts, lock contention, backup durations, and recovery times. When the repository contract, path mapping, concurrency, integrity, and lifecycle are well defined, the one-file-per-object model operates predictably and recovers under control.
