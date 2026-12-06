# Atomic File Replacement and Applicability Conditions

When a Java application saves state into a JSON, YAML, CSV, or configuration file, the simplest approach is opening the existing file and overwriting it. That approach carries a severe risk: **the process or server can stop after the old file is truncated yet before the new contents are fully written**. On restart, the application may be left with an empty file or half a document.

**Atomic file replacement** solves the *partial-state visibility* problem by writing the new version to a temporary file and then renaming/replacing the target file entry using a filesystem operation with atomicity guarantees. Readers opening the target path see **either the complete old version or the complete new version**, rather than the start of the new version and tail of the old, provided the filesystem’s atomicity conditions are met.

This topic belongs to the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The overarching goal is to understand durable data persistence in applications, connecting data models, schemas, queries, indexes, and transactions to isolation, concurrency control, and Java persistence boundary design. Understanding file replacement helps applications manage I/O errors, crash recovery, data format evolution, and choose proper sync mechanisms for small storage components. This lesson clearly separates **path-replacement atomicity** from **post-crash durability**, and sets out practical conditions and limits for safe use.

## 1. Why Does Direct Overwriting Easily Corrupt Data?

Suppose `settings.json` currently holds a valid configuration:

```json
{
  "version": 7,
  "featureEnabled": true,
  "retryLimit": 3
}
```

The application opens the file with `TRUNCATE_EXISTING`, writes the new config, and closes the file. A possible failure timeline:

```text
T0  settings.json holds valid version 7
T1  Open settings.json with TRUNCATE_EXISTING -> file may become 0 bytes
T2  Partially write version 8 JSON
T3  Process dies / out of disk space / power loss
T4  Application restarts -> reads truncated JSON
```

The danger lies in **modifying the target file in place while it is also the copy being read and relied on for recovery**. Even adding `flush` after writing cannot protect against a failure *before flush*, which can leave an incomplete file. The write sequence itself must change rather than merely tacking a sync call onto the end.

In practice, a corrupted record can prevent configs from loading, stall checkpoints, or cause state files to reinitialize improperly. For critical data, direct overwriting can destroy the only copy containing enough information to recover.

## 2. Distinguishing Three Different Guarantees

| Concept | What is guaranteed | What is **not** automatically guaranteed |
|---|---|---|
| **Complete content written** | New version is created and verified to have all bytes and valid format | That the new version survives power loss; that readers never see partial writes |
| **Atomic replacement** (*atomicity/atomic visibility*) | Switching the path from old to new occurs as a single transition point | That the data or rename change definitely survives crash/power loss |
| **Durability** | Once success is reported per the storage contract, data recovers across promised failure types | That all replicas, backups, standby hosts, or external services are updated |

For example, a rename can be **atomic to active readers** while the system has not yet durably persisted the directory entry change. On timely power loss, the filename might revert to the old version or another state depending on filesystem and write ordering. Therefore, `rename()` or `Files.move(..., ATOMIC_MOVE)` must not be equated with a transaction fully **`fsync`**ed.

**Data consistency** is also a separate requirement: if an application produces version-new JSON with an invalid schema, an atomic replacement still publishes that invalid JSON intact. Content must be validated before publishing the new version.

## 3. Standard Protocol: Temp File, Sync, and Replace

On local filesystems supporting atomic rename replacement and directory sync, the practical sequence is usually:

1. **Create a dedicated temporary file in the same directory or on the same filesystem as the target.** Temporary names must be unique to avoid collisions across writes.
2. **Write the entire new content to the temp file.** Handle short writes, disk-full errors, and schema/checksum validation before publishing.
3. **Sync contents and required metadata of the temp file** via an equivalent of `fsync`/`FileChannel.force(true)` on supported platforms.
4. **Replace the target path using an atomic rename/move operation.** Do not replace via copy-then-delete if readers must always see a whole file.
5. **Sync the parent directory** to strengthen guarantees that the directory entry change (filename pointing to the new version) is durably persisted per the filesystem’s contract. Report success only afterward if *crash-durable replacement* is required.

```mermaid
flowchart TD
    A[Read state / prepare new data] --> B[Create temp file on same filesystem]
    B --> C[Write all bytes + validate content]
    C --> D[fsync temp file]
    D --> E[Atomic rename/replace target path]
    E --> F[fsync parent directory of target]
    F --> G[Report success per durability contract]
    C -->|Write/validation error| X[Keep old copy, clean temp when safe]
    D -->|Sync error| X
    E -->|Move unsupported/fails before swap| X
    F -->|Durability unverified| H[State may already show new copy without confirmed durability]
```

**Important conditions on this diagram:** step 4 holds atomicity guarantees only if the provider/OS/filesystem actually supports that operation for the specific path pair and target state; how far steps 3 and 5 guarantee durability still depends on hardware, OS, mount options, and storage type. In particular, if step 5 fails **after step 4 already succeeded**, never tell the caller "the old file definitely remains." The new file may already be visible on disk without confirmed durability.

Placing the temp file **right next to the target** is good practice because it typically ensures the same filesystem and directory to sync. Still, being in the same directory does not replace verifying the provider’s atomic rename support.

## 4. What Can Happen If a Crash Occurs at Each Point?

Suppose version `V1` was already durably persisted earlier, the application is publishing `V2`, and no other writers exist. On a local filesystem implementing sync operations properly:

| Failure point | Observable situation | Safe interpretation |
|---|---|---|
| Before creating temp file | Target remains `V1` | Update has not started |
| While writing temp file | Temp file may be empty, truncated, or corrupt; target remains `V1` | Do not use incomplete temp files for recovery |
| After `fsync` of temp file, before rename | `V2` may sit under the temp name; target path remains `V1` | Clean/reconcile temp file; `V2` not yet published |
| After rename, before parent directory sync | While running, target may be `V2`; after crash, durability of the rename is **unconfirmed** | Do not promise `V2` definitely exists after reboot |
| After parent directory sync succeeds | `V2` published and synced per filesystem/device contract | Can report success if all durability conditions are met |

Do not assume files always recover cleanly to one of the two versions across **every kind** of failure on **every** filesystem. For instance, network filesystems, disk controller caches ignoring flushes, firmware bugs, hardware faults, and filesystems with different crash-consistency models change guarantee scopes. The sequence above is an important pattern, yet real guarantees of the storage target must be verified.

### Do Readers with Open Files Immediately See the New Version?

On POSIX systems with atomic rename, a process already holding an **open file descriptor** pointing to `V1` can continue reading `V1` after the path switches to `V2`; processes **opening the path after the rename** see `V2`. That is how **directory entry** atomicity works: open file descriptors do not automatically jump to the new inode.

```text
Reader A: open("settings.json") ------------> V1 (old file descriptor)
Writer:   write V2 to .settings.tmp
Writer:   rename(.settings.tmp, settings.json)  [swap point]
Reader B: open("settings.json") ------------> V2 (newly opened)
Reader A: keeps reading --------------------> V1 (still old file)
```

Atomicity **does not mean every process immediately shares the new version**. A process retaining an open descriptor, cached buffer, or deserialized RAM object needs a reload/versioning mechanism to adopt the new configuration. On Windows, open-file behavior also depends on handle sharing/rename flags; replacement can fail if another process holds the file open without delete/rename sharing.

## 5. Mandatory Conditions and Applicability Limits

### 5.1. Temp Source and Target Must Support Atomic Rename Together

Renaming on the **same filesystem/volume** is usually a core requirement. Cross-filesystem moves may fall back to **copy + delete**, which is non-atomic: during copying, the new target can be incomplete or fail midway. Avoid default `/tmp` paths if the target resides on a different mount/volume.

Even on the same volume, not every provider supports atomic replace for the given source/target types. Java lets you request `StandardCopyOption.ATOMIC_MOVE` and **you must handle `AtomicMoveNotSupportedException`** when atomicity is unavailable. Never silently fall back to a regular move when integrity is required.

In Java NIO, when `ATOMIC_MOVE` is specified, other move options may be ignored and **behavior when the target already exists is implementation-specific** per the API contract. Thus combining `ATOMIC_MOVE` with `REPLACE_EXISTING` **does not guarantee** every provider replaces existing targets in POSIX fashion. Test the target OS/filesystem and specify handling if the provider rejects or errors on replacement.

### 5.2. Do Not Assume Atomic Rename Survives Power Loss

Two sync operations cover two kinds of information:

- **Syncing the temp file** asks the system to durably persist contents and associated metadata of the new version before it becomes the primary copy.
- **Syncing the parent directory after rename** asks the system to durably persist switching the directory entry to the new version.

Merely calling `flush()` on a `BufferedOutputStream` or `Writer` pushes bytes from the application buffer down to the underlying I/O layer; it **is not equivalent** to ensuring kernel and storage device caches flush. Java’s `FileChannel.force(true)` requests writing file updates and metadata to the storage device, though JDK contracts emphasize **local storage**; network filesystems may not honor equivalent guarantees.

**Directory synchronization** also lacks a fully portable pure-Java API across every OS/provider. Some POSIX systems allow opening a directory file descriptor and calling `fsync`; `FileChannel.open(directory, READ)` does not work across every OS or provider. If the application layer has no verified way to sync directories on the target platform, **document explicitly that only atomic visibility is guaranteed** and do not claim post-crash durability of the rename.

If the parent directory itself was **newly created**, `fsync`ing only the immediate directory holding the file may not guarantee the path of newly created parent directories survives a crash. Consider syncing upper directories holding newly created directory entries; the simple pattern in this lesson assumes **the target directory already exists durably**.

### 5.3. Permissions, Symlinks, Hard Links, and Metadata

When replacing a file via rename, what lands at the target path is the **temp file’s underlying file object**. If the old file carried ACLs, POSIX permissions, owner, timestamps, extended attributes, or additional hard links, the new file **does not automatically inherit all metadata of the old file**. In particular, other hard links continue pointing to the old file object and do not update with the replaced path.

Before publishing, decide which metadata must be preserved or newly set: permissions, ownership, ACLs, security labels, encryption, and read/write rights. Never create temporary files containing secrets in directories readable or writable by untrusted users. `Files.createTempFile` uses provider permission defaults that are not guaranteed to match the target file; set appropriate permissions **before moving** when needed.

If the target path is a **symbolic link**, rename may replace the symlink’s own directory entry rather than modifying the file the symlink points to. Paths can also be altered by another actor between check and rename (*TOCTOU*). For sensitive data, use trusted application-controlled directories, enforce symlink policies, and consider OS directory-handle primitives. Never accept unvalidated user-supplied paths for system file writes.

### 5.4. Disk Space, Quotas, and Write Errors

Writing the new version to a temp file requires **enough free space for both V1 and V2** during transition. If both versions are large, account for free space, inode/quota limits, filesystem boundaries, and snapshot/backup overhead. `ENOSPC` or quota errors can surface on write, sync, or metadata operations.

The safe sequence is write completely, check all exceptions, sync the file, and only then rename. Never publish a file merely because `write()` accepted some bytes. For large streams, loop until all data is written; for checksummed or schema-validated formats, verify temp contents before moving. Syncing can expose delayed I/O errors later than when `write` returned.

### 5.5. Atomicity of **One Path** Is Not a Multi-File Transaction

If a business operation must update both `accounts.json` and `ledger.json`, replacing each atomically still leaves a gap between the two renames:

```text
replace(accounts.json) -> succeeded
crash
replace(ledger.json)   -> not yet executed
```

After a crash, the system can hold **one new file and one old file**, even though each single replacement was atomic. This is not an ACID transaction across two files. When multiple components must update as one unit, consider:

- Combining related contents into **one snapshot file** if size and update frequency permit.
- Writing **immutable versioned** data files and then atomically replacing **one manifest/version pointer** once referenced data is durable; requires recovery and old-version cleanup.
- Using a **database with transactions and WAL/journaling** when there are many records, constraints, concurrent writers, or rich query needs.

The manifest itself must follow the file-and-directory sync workflow; if a new manifest points to unsynced files, atomically renaming the manifest alone is still insufficient.

## 6. Java NIO: Example Toward Safe File Replacement

The example below targets **regular files on a local filesystem**. It aims to write all bytes, sync the temp file, request an atomic move, and sync the parent directory if the provider supports opening and forcing on a directory. This is a **pattern with platform assumptions**, not a universal guarantee across every OS or storage type.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

public final class AtomicFileWriter {
    private AtomicFileWriter() {}

    public static void replace(Path target, byte[] content) throws IOException {
        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path directory = absoluteTarget.getParent();
        if (directory == null) {
            throw new IOException("Target has no parent directory");
        }

        // Create temp file next to target to maximize same-filesystem probability.
        Path temp = Files.createTempFile(
                directory, "." + absoluteTarget.getFileName() + ".", ".tmp");

        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                // Sync data and necessary metadata of the new version.
                channel.force(true);
            }

            // Before moving: run schema/checksum validation,
            // apply permissions/ACLs if required by the business logic.
            try {
                Files.move(temp, absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException e) {
                // Do not silently copy + delete if atomicity is required.
                throw new IOException("Atomic replacement is unavailable", e);
            }

            // Requires OS/provider support; may fail on Windows/network FS.
            // If this step fails, the new copy MAY already be published.
            try (FileChannel dir = FileChannel.open(
                    directory, StandardOpenOption.READ)) {
                dir.force(true);
            }
        } finally {
            // If move succeeded, temp name normally no longer exists.
            // If not moved, clean up leftover temp file.
            Files.deleteIfExists(temp);
        }
    }
}
```

**Usage for small validated data:**

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

String json = """
        {"version": 8, "featureEnabled": false, "retryLimit": 5}
        """;
AtomicFileWriter.replace(
        Path.of("/var/lib/myapp/settings.json"),
        json.getBytes(StandardCharsets.UTF_8));
```

This snippet uses an illustrative Unix path; on Windows deployments, choose an appropriate data directory and test atomic replace and directory sync support. `Files.createTempFile` creates a new file, so old file metadata **is not automatically preserved**. The code does not coordinate concurrent writers or sanitize untrusted user paths; those safeguards must be added separately.

Points to remember before adopting this in production:

1. **`ATOMIC_MOVE` does not guarantee `REPLACE_EXISTING` works on every provider.** When the target exists, Java leaves exact behavior to implementations. Rejection cases must be tested and handled explicitly; never delete the target first before moving the new file, as that breaks atomicity.
2. **Directory sync is platform-dependent.** Failure at `FileChannel.open(directory)` or `dir.force(true)` must be classified as "possibly replaced with unverified durability"; never label it rolled back or blindly rewrite under a new operation ID.
3. **`finally` cleanup can itself fail.** In production code, preserve the original exception and attach temp-deletion errors as suppressed or log them so the root cause is not masked. A recovery task can clean stale `.tmp` files after reconciliation.
4. **Avoid buffering huge files in RAM.** For large files, stream chunks into `FileChannel`, compute incremental checksums, and keep file transitions disciplined. Still ensure full writes, error checks, and temp sync before moving.
5. **If strict crash-durable guarantees are required,** verify actual directory `fsync` capability and device semantics. When unsupported, refuse to advertise durability or switch to a storage engine with explicit contracts.

### Error Handling Must Reflect the Exact Stage

| Failure stage | What can be told to the caller | Action |
|---|---|---|
| Creating or writing temp file | Target was not intentionally replaced | Keep old version; clean temp when safe |
| Temp `force(true)` fails before move | New version was not intentionally published | Do not rename temp; handle I/O and disk space |
| Move reports atomic move unsupported | Cannot use this atomic replacement flow | Report error / pick different storage; no silent copy fallback |
| Other move error or unstable storage/connection | Outcome must be checked per error type and provider | Reconcile path, version/checksum; do not guess from exception alone |
| Move succeeds, directory `fsync` fails | New version may be visible; post-crash durability unconfirmed | Record uncertain durability status; verify and recover as needed |
| Move and directory sync both succeed | Can report completion per storage contract | Record new version; proceed with workflow |

Do not confuse **a Java call throwing an exception** with **the target path definitely remaining unchanged**. Just like lost `COMMIT` acknowledgements in databases, a failure after the rename executed can leave the state switched without sufficient confirmation to the caller.

## 7. Multiple Writers: Atomic Replace Does Not Prevent Lost Updates

Suppose two processes read `settings.json` at version 7 simultaneously:

```text
Writer A reads V7, builds V8-A: changes retryLimit
Writer B reads V7, builds V8-B: changes featureEnabled

A: rename V8-A -> settings.json
B: rename V8-B -> settings.json

Result: V8-B is intact, yet A's retryLimit change is lost.
```

**Both renames can be atomic while the business outcome is still wrong.** This is a form of *lost update*. Atomic replacement protects readers from half-written files; it **does not provide** conditional *compare-and-swap* based on prior contents.

Writer coordination strategies:

- **Single responsible writer:** actors submit commands through one file-owning process/queue that serializes versioning and publishing.
- **Cross-writer locking:** process or OS file locks respected by all writers; the lock must cover **version read, validation, new-content computation, and rename**. With lock files, lock a dedicated stable lock file rather than locking the target file’s inode and swapping inodes via rename. Note that file locks behave differently across OSs, providers, and network filesystems.
- **Version checks / optimistic concurrency:** store version/hash inside contents and allow writing only if expectations still match. However, reading-then-renaming are two separate steps; **unsafe with multiple writers without an atomic primitive or coordinating lock**. Some object stores offer conditional writes like `If-Match`/ETag, which is a different API contract rather than a default property of `Files.move`.

When multiple nodes write to a network share, file locks and atomic renames may violate desired assumptions. Study exact storage behavior or move conditional updates to a database or coordination service.

## 8. Crash Recovery and Temp-File Housekeeping

If a machine dies before rename, the directory may retain files like `.settings.json.123.tmp`. Never blindly treat the temp file with the newest timestamp as the version to publish. It may be **truncated**, from an aborted writer, or from an outdated business config.

A cautious recovery procedure:

1. **Read the primary file at the target path**, validating schema, checksum (if present), version, and relevant invariants.
2. **List and inspect old temp files** created by the application itself, strictly within application-managed directories. Never treat user-supplied names or temp-file contents as system commands.
3. If the primary file is valid, clean temp files only after confirming no active writer uses them; with multiple processes, use appropriate locking or file-age/lease protocols.
4. If the primary file is invalid or missing, restore from a verified version/manifest/backup per recovery policy—never blindly rename an arbitrary temp file.
5. Record the incident, final state, and remediation steps. For critical data, test recovery across different failure points before production rollout.

**Temp files are not backups.** After rename, the old path may no longer point to the prior data inode; if rollback across versions is required, actively store snapshots/backups or manifests pointing to immutable versions. Backups require their own retention and restore verification policies.

## 9. Distinguishing Local Filesystems, Network Filesystems, and Object Storage

| Environment | Can atomic replacement pattern apply? | What must be verified |
|---|---|---|
| **Local POSIX filesystem** | Typically suitable when rename stays on same filesystem and `fsync` is supported | Actual atomic replace, file/dir `fsync` order, mount/storage guarantees |
| **Windows/NTFS** | Atomic replacement operations may exist in supported cases | Behavior with open target files, `ATOMIC_MOVE` on existing targets, metadata/dir sync APIs, permissions |
| **NFS/SMB/network filesystem** | Depends on protocol, server/client settings, and provider | Rename semantics, cache coherence, flush/`fsync` durability, disconnections, cross-node locks |
| **Object storage** | Usually lacks a true filesystem `rename()` | PUT/copy/delete, versioning, conditional writes, visibility, and durability per service API |
| **Containers with volumes/bind mounts** | Depends on the underlying real filesystem | Whether temp and target share the same mount; volume driver, overlay, permissions, flush semantics |

A filesystem-emulated cloud object store may implement "rename" as **copy object then delete old object**. That is not equivalent to POSIX atomic directory-entry replacement. Never treat an API named `move` as proof of matching storage guarantees. For multi-record concurrent business data, databases or dedicated logs with WAL, transactions, snapshots, and recovery are usually easier to guarantee.

## 10. Testing Exactly What Must Be Guaranteed

A unit test simply observing `Files.move(..., ATOMIC_MOVE)` succeed is insufficient to prove safety. Identify failure classes and expected invariants:

| Experiment | How to test | Invariant to observe |
|---|---|---|
| **Temp write cut midway** | Inject error after partial write | Target path still contains valid old version |
| **Atomic replace on real storage** | Run while target exists and readers read concurrently | No half-written intermediate target; clear handling if `ATOMIC_MOVE` unsupported |
| **Two readers opening before/after rename** | Keep old handle open, open new handle post-rename | Each reader sees one complete copy; do not assume internal caches auto-reload |
| **Two writers starting from same V7** | Synchronize read–publish schedules with a barrier | No silent lost updates if business logic requires serialization/compare-and-swap |
| **Failure after rename, before directory `fsync`** | Controlled fault injection/process kill/power-failure testing | Do not report crash-durable when unsynced; recovery makes no unwarranted assumptions |
| **Out of disk space / quota** | Constrain test storage | Error reported; old copy not truncated |
| **Multiple related files** | Halt between two replacements | Manifest/transaction/recovery strategy present; never assume all files swap simultaneously |

For crash consistency, **killing a process is not equivalent to power loss**: the kernel may still be alive and flush page-cache data. Testing real power loss or simulating filesystem-level crashes requires appropriate test infrastructure and evaluating outcomes against device contracts; never run destructive tests on production hosts.

Performance testing matters too: `force(true)` and directory `fsync` can increase latency and sync I/O, especially under high update rates. If an application must update thousands of records per second, rewriting a snapshot file via rename each time is likely a poor fit; consider WAL, append-only logs, batching, or a database designed for that workload. Never silently skip sync steps just to improve benchmarks while still claiming durability guarantees.

## 11. Integration Scenario: Saving a Java Job Checkpoint

A periodic worker scans data in batches and writes `checkpoint.json` holding `lastProcessedId` and `schemaVersion`. After each batch, it writes a new checkpoint so the next restart resumes from the right spot.

```json
{
  "schemaVersion": 2,
  "lastProcessedId": 12500,
  "batchCompletedAt": "2026-11-22T01:00:00Z"
}
```

A sound design for a single worker on a reliable local filesystem:

1. Define what constitutes **a completed batch**; do not advance the checkpoint before the batch’s business effects are confirmed.
2. Serialize the checkpoint into complete contents with version and validation.
3. Write a temp file inside the checkpoint directory, sync the file, replace atomically, and sync the directory entry per platform.
4. If an error occurs after rename before confirming durability, read back the persisted version/ID and reconcile; do not assume the write always failed or always succeeded.
5. On restart, validate checkpoint contents. Accept having to reprocess one batch if the checkpoint lags behind completed business effects, so downstream tasks must be **idempotent**; if strict once-only execution is mandatory, checkpoint and business updates must share a transaction boundary or stronger coordination protocol.

That final point shows atomic replacement solves only **one slice of durability**. Even if `checkpoint.json` is always intact, updating a database and updating a checkpoint file separately still leaves a crash window between them. Full system design must analyze recovery points, duplicate work, and cross-store consistency.

## 12. Design Checklist for Choosing Atomic File Replacement

- **Is the data a single standalone file?** Updating multiple constrained files requires transactions/manifests or other recovery mechanisms.
- **Must readers see either the old or new copy intact?** Write to a temp file and use atomic rename when supported.
- **Are temp and target on the same filesystem and provider?** Never let a move silently downgrade to copy+delete.
- **Are new contents validated and short writes handled?** Never publish invalid schemas or incomplete bytes.
- **Are both temp file and directory entry synced per storage contract?** Separate atomic visibility from post-crash durability.
- **Are metadata and permissions right?** Watch ACLs, symlinks, hard links, temp-file permissions, and parent directories.
- **Are there multiple writers or multiple nodes?** Plain atomic rename does not stop lost updates; use locks, versioning, or coordination protocols.
- **Can confirmation be lost after rename?** Use versions/checksums and reconcile before retrying; do not infer solely from exceptions.
- **Tested on the exact production OS/storage/volume?** `ATOMIC_MOVE` support, directory `fsync`, and reader behavior can differ from development machines.
- **Is there a backup and recovery plan?** Never treat temp files or renames as backups of older versions.

**Atomic file replacement** is a strong technique for avoiding publishing half-written data, well suited for configs, small snapshots, and checkpoints on controlled filesystems. Achieving true **durability** requires going beyond rename: writing all bytes and validating the new version, syncing data, swapping paths atomically under supported conditions, syncing directory metadata, and properly handling uncertain post-failure states. In Java persistence design, clearly identifying **guarantee boundaries** tells you when plain files suffice and when database transactions are required.
