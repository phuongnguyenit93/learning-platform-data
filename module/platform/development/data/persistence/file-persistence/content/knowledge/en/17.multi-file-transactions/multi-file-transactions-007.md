# Designing the Order of Writing, Syncing, and Publishing State

A business operation may need to update multiple files: the primary record, indexes, attachment metadata, and a manifest. Filesystems usually provide atomic replacement only for individual paths. If an application writes sequentially and directly to multiple active files, readers can observe part new data and part old data when the process stops midway.

To maintain consistency, the application must define an explicit order: prepare new data, write all bytes, sync contents, verify, and only then publish the state to readers. **State publication is the point at which readers are allowed to treat the new version as current.** Unpublished files remain merely staging data, even if writing them has finished.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage in Java using `Path`, `Files`, record formats, directory layout, atomic writes, fsync, inter-process locking, integrity checks, crash recovery, and backups. The examples use Java 11 or later. Manifest parsers/codecs and business formats are application-provided components.

## Objectives

After this lesson, you will be able to:

- Explain why atomically replacing one file does not create a transaction for multiple files.
- Identify dependencies among payloads, indexes, manifests, and publication pointers.
- Design write ordering, `force`, validation, and publication.
- Use immutable generations and a single pointer to publish multiple files as one logical snapshot.
- Distinguish written data, synced data, and published data.
- Design WAL/transaction markers for multi-path updates that modify files in place.
- Handle crashes at every boundary and build idempotent recovery.
- Coordinate writers using in-JVM locks and inter-process locks.
- Keep readers pinned to the same generation and manage old generation lifecycles.
- Test write ordering, durability, visibility, and recovery.

## 1. Why Does Write Ordering Matter?

Suppose an order is stored across three files:

```text
orders/records/O-1001.json       # Order state
orders/indexes/by-customer.idx   # Mapping customer -> orders
orders/manifest.json             # Describes the published data version
```

When an order changes customer, the application must update both the record and the index. If it writes the new record first and crashes before updating the index, readers may see the record under the new customer while the index still lists the old customer. If it updates the index before the record, readers may find a mapping pointing to a record state not yet written.

A sequence of sequential `Files.write(...)` or `Files.move(...)` calls does not automatically create a transaction. Even if each individual step succeeds, the chain can still stop midway. Therefore, the design must answer:

- Which file must exist before which other file?
- When are bytes requested to be synced to storage?
- When is a generation considered complete?
- Which single operation serves as the publication point?
- Will running readers see the old version or the new version?
- After a crash, does the application resume, roll back, or quarantine the transaction?

## 2. Distinguishing Write, Sync, and Publish

These three states are frequently confused:

| State | Meaning | May readers treat it as current? |
|---|---|---|
| Written | Write API accepted bytes; data may still sit in buffers/caches | Not necessarily. |
| Synced | Application requested syncing content/metadata per durability contract | Not yet, if unpublished. |
| Published | Pointer/manifest/commit state switched to the new version per protocol | Yes, after readers verify and select that generation. |

A temporary file may have had `force(true)` called on it yet still not be used by readers. Conversely, a new pointer may have been swapped in, yet if payloads were not synced beforehand, publication can point to non-durable data after a power event.

The typical ordering for a generation model is:

```text
Write new payloads
      |
      v
Force each payload
      |
      v
Validate payloads
      |
      v
Write and force manifest
      |
      v
Validate full generation
      |
      v
Atomically publish pointer
      |
      v
Readers switch to new generation
```

Never invert the order to publish the pointer first and write payloads afterward. Readers could then follow the pointer to an incomplete generation.

## 3. Atomic Move Is Only Atomic for a Single Rename

`Files.move(source, target, StandardCopyOption.ATOMIC_MOVE)` can publish a single file via an atomic rename if the provider supports it and source and target reside on the same filesystem. It does not group multiple moves into one transaction.

Example:

```java
Files.move(recordTemp, recordPath,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
Files.move(indexTemp, indexPath,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
```

Between the two commands, a reader can see the new `recordPath` alongside the old `indexPath`. A crash after the first move also leaves a mixed state. The atomicity of each move does not create atomicity for the pair.

Additionally, when using `ATOMIC_MOVE`, behavior if `target` already exists depends on the provider; do not assume every filesystem replaces the target identically. If atomic move is unsupported, `AtomicMoveNotSupportedException` may be thrown. When atomicity is mandatory, never silently fall back to copy-then-delete.

## 4. Building a Dependency Graph Before Writing

Before writing code, list all artifacts and their dependencies. Example:

| Artifact | Content | Dependency |
|---|---|---|
| Record payload | Object state | Validated business data. |
| Attachment metadata | References to blobs/attachments | Blobs must be written and verified first. |
| Index | Lookup key -> ID/path/offset | Record payloads and metadata complete. |
| Manifest | File list, sizes, hashes, format version | All artifacts belonging to the generation. |
| `CURRENT` pointer | Generation used by readers | Manifest and entire generation ready. |

Dependency graph:

```mermaid
flowchart TD
    A[Validate input] --> B[Write payload files]
    B --> C[Force payload files]
    C --> D[Validate payloads]
    D --> E[Build indexes]
    E --> F[Force indexes]
    F --> G[Write manifest]
    G --> H[Force manifest]
    H --> I[Validate complete generation]
    I --> J[Publish CURRENT]
    J --> K[Readers use new generation]
```

This graph defines valid ordering. If indexes are derived from payloads, accurate indexes cannot be built before payloads are verified. If the manifest contains index checksums, the manifest must be built after index bytes are finalized.

Independent artifacts can be written in parallel to boost throughput, but only when there are no dependencies and the writer bounds concurrency. Before publication, wait for all write/force tasks to finish and collect all errors.

## 5. Immutable Generation Model

An easily verifiable design writes each version into a new generation directory. Never modify published generations in place.

```text
store/
  CURRENT
  generations/
    g-000041/
      records/
      indexes/
      manifest.json
    g-000042/
      records/
      indexes/
      manifest.json
  locks/
    writer.lock
```

`CURRENT` holds the active generation name, e.g., `g-000042`. To create a new version, the writer writes all contents into `g-000043`, verifies everything, and then replaces `CURRENT`. The publication point is just one pointer replacement.

Advantages:

- Readers cannot see a generation under construction because no pointer references it yet.
- The old generation remains intact while the new generation is built.
- Crashes prior to publication preserve the old `CURRENT`.
- Easy inspection/rollback by selecting a verified generation.
- Indexes and payloads are always bound to the same manifest/generation.

In return, staging capacity is needed for the new generation along with an old-generation cleanup policy. Do not delete the old generation immediately after replacing `CURRENT`, as readers may have read the old pointer and still have files open in that generation.

## 6. Write Ordering for a New Generation

A general sequence:

1. Acquire the writer lock so two writers do not both publish based on a stale `CURRENT`.
2. Read the active generation and determine the new generation.
3. Create the new staging/generation directory on the same filesystem as the publish area.
4. Write each payload under its final name inside the unpublished generation.
5. Call `force(true)` on every file requiring durability.
6. Close files and verify sizes, checksums, schemas, and record counts.
7. Build indexes from verified payloads; write and force indexes.
8. Build the manifest listing all files, versions, sizes, checksums, and generation.
9. Write/force the manifest and validate the entire generation.
10. Write a temporary pointer pointing to the new generation and force the temporary pointer.
11. Atomically move the temporary pointer to `CURRENT`.
12. Retain the old generation per retention policy; release the writer lock.

Inside an unpublished generation, files can be written directly under their final names because readers are not allowed to access that generation. If any step fails, mark the generation incomplete or let recovery clean it up after verifying no writer still owns it.

### Same Filesystem

The staging/generation directory and `CURRENT` should reside on the same filesystem if atomic move is required. Creating temp files in a system directory like `/tmp` and moving them to the data volume may cross filesystems; the provider may reject `ATOMIC_MOVE` or the operation may lose desired semantics.

## 7. Syncing Each File Before Publishing

Example helper writing all bytes and requesting content and metadata sync:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeNewAndForce(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(true);
    }
}
```

`CREATE_NEW` prevents overwriting an existing artifact in the generation. `force(true)` requests synchronization of file content and metadata per the provider's contract. For very large payloads, stream via buffers rather than holding everything in a `byte[]`; the essential rule is that all writes and forces must finish before the manifest or pointer references the file.

If only content sync is needed, `force(false)` or `DSYNC` may fit depending on the durability contract. `SYNC` requests content and metadata sync per update; `DSYNC` focuses on content. Choose based on real requirements and benchmarks; never assume they create transactions.

### Force Does Not Portably Sync Directory Entries

`force(true)` on a file channel requests synchronization of that file's content and metadata. It does not provide a portable Java NIO.2 API to force the parent directory after creating a generation directory or renaming `CURRENT`. Therefore, namespace durability after power loss still depends on the filesystem, OS, and storage stack. Test on the target deployment platform and never claim guarantees exceeding the actual contract.

## 8. Writing the Manifest After Artifacts Are Fixed

A manifest typically contains:

```json
{
  "manifestVersion": 1,
  "generation": "g-000043",
  "files": [
    {
      "path": "records/O-1001.json",
      "size": 512,
      "sha256": "...",
      "formatVersion": 2
    },
    {
      "path": "indexes/by-customer.idx",
      "size": 4096,
      "sha256": "...",
      "formatVersion": 1
    }
  ]
}
```

The manifest is built after payloads and indexes finish writing so checksums and sizes accurately describe the bytes to be published. After writing the manifest, force and re-parse/re-validate it. Never create a manifest early and then keep editing payloads without updating checksums.

The manifest serves as the generation's commit description, though not necessarily the publication point itself. If readers only use the generation indicated by `CURRENT`, then `CURRENT` is the publication pointer. Separating these two roles lets recovery distinguish a complete-but-unpublished generation from the active generation.

## 9. Publishing the Pointer via Atomic Move

The following example assumes the new generation has been written, forced, and verified. `CURRENT` is a small file containing the generation ID:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

void publishCurrent(Path storeRoot, String generationId)
        throws IOException {
    Path temporary = storeRoot.resolve(
            "CURRENT." + UUID.randomUUID() + ".tmp");
    Path current = storeRoot.resolve("CURRENT");

    writeNewAndForce(temporary,
            (generationId + "\n").getBytes(StandardCharsets.UTF_8));

    Files.move(temporary, current,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
}
```

This is a single publication operation. New readers opening `CURRENT` receive either the old pointer or the new pointer according to atomic move semantics supported by the provider, rather than seeing pointer content being written byte by byte.

### Conditions and Limitations

- The temporary file and `CURRENT` must reside on the same filesystem.
- The provider must support `ATOMIC_MOVE`; otherwise, the call may throw `AtomicMoveNotSupportedException`.
- When the target exists, target replacement behavior with `ATOMIC_MOVE` depends on the provider. Test on the exact filesystem and handle errors explicitly.
- Never delete `CURRENT` first before moving the temporary file; a gap between the two operations can leave readers unable to find the pointer.
- Never fall back to copy/delete if the protocol requires atomic publication.
- After moving, never delete the old generation immediately.

If the provider cannot atomically replace `CURRENT` as required, preserve the active version and report an error. A different pointer/slot protocol may be designed, provided it has tested commit markers, generation ordering, and recovery; never improvise a fallback simply by renaming multiple files.

## 10. Readers Must Pin a Generation

Readers should read the pointer once per logical operation, then resolve all artifacts beneath that generation:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path openCurrentGeneration(Path storeRoot) throws IOException {
    String generationId = Files.readString(
            storeRoot.resolve("CURRENT"), StandardCharsets.UTF_8).trim();

    if (!generationId.matches("g-[0-9]{6}")) {
        throw new IOException("Invalid generation pointer");
    }

    Path generationsRoot = storeRoot.resolve("generations").toRealPath();
    Path generation = generationsRoot.resolve(generationId).normalize();
    if (!generation.startsWith(generationsRoot)
            || Files.isSymbolicLink(generation)
            || !Files.isDirectory(generation,
                    java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Published generation is unavailable");
    }
    return generation;
}
```

Once `generation` is obtained, the reader loads the manifest and reads records/indexes from that same directory. Never re-read `CURRENT` mid-operation for individual files; doing so can mix files from old and new generations.

For long-running readers, pinned generations must be retained until the reader finishes. Use sufficiently long retention, in-JVM reference counting/leases, or an inter-process reader pinning protocol. A brief pointer read alone does not protect a generation from immediate deletion by a garbage collector.

## 11. Writer Locking and Preventing Lost Updates

Two writers can both read `CURRENT=g-000042` and simultaneously build two new generations from the same state. If both publish sequentially, the later writer overwrites the earlier writer's outcome (lost update).

To prevent this:

1. Acquire a JVM lock to coordinate threads within the same process.
2. Acquire a `FileLock` on a stable lock file to coordinate other processes.
3. Read `CURRENT` after holding the lock.
4. Build the new generation from the state just read.
5. Publish the pointer.
6. Release locks.

Never delete the lock file after each transaction. `FileLock` is an OS lock state tied to a channel; the guard file should stay permanently in place. On network filesystems, verify locking semantics of the provider/server.

If rebuilding a generation takes time and holding the writer lock too long is undesirable, use optimistic concurrency: read the base generation, build outside the lock, then acquire the lock, check that `CURRENT` still equals the base generation; if it changed, discard or rebase the result instead of publishing a generation built from a stale snapshot.

## 12. Crash Matrix for Generation Publication

Recovery should be designed before implementation. The table below assumes `CURRENT` is the publication pointer, generations are immutable, and writers never modify old generations:

| Crash Point | Possible Remaining State | Recovery |
|---|---|---|
| Before creating new generation | Old generation and old `CURRENT` only | Continue using old generation. |
| While writing payloads | Incomplete new generation; old `CURRENT` | Discard/quarantine incomplete generation after confirming no active writer. |
| After forcing payloads, before manifest | New payloads may be complete but undescribed | Do not publish; verify or rebuild. |
| While writing manifest | Manifest may be missing/corrupt; old `CURRENT` | Do not use new generation; rebuild manifest or discard generation. |
| After forcing manifest, before temp pointer | New generation complete but inactive | Can validate and finish publishing per policy; default stays on old generation. |
| While writing temp pointer | Old `CURRENT`; temp pointer may be partial | Discard temp pointer after confirming owner exited. |
| After forcing temp pointer, before move | Old `CURRENT`; temp pointer complete | Can complete publication after validation. |
| After atomic move | `CURRENT` points to new generation in namespace | Validate pointer/manifest; use new generation if valid. |

In a process crash, the kernel may still flush page cache. In an OS crash or power loss, directory entry and device cache states depend on the platform. After reboot, never pick a new generation merely because its directory exists; verify the manifest, checksums, and publication state.

## 13. Recovery and Generation Selection Rules

At startup:

1. Read `CURRENT` and parse the generation ID using a strict format.
2. Check that the generation directory exists and is not a disallowed symbolic link.
3. Read the manifest; verify the manifest version and matching generation ID.
4. Verify required files, sizes, checksums, and formats.
5. If valid, select this generation.
6. If invalid, preserve faulty data for investigation and locate a prior verified generation using a recovery catalog/commit history.
7. Update `CURRENT` back to the recovered generation only after full verification and using the same publication protocol.

Never blindly pick the directory with the largest generation name. A newer-looking generation may be unpublished staging data. You must know which generation committed, which manifest is valid, and which predecessor chain is accepted.

A recovery catalog can store prior generations, manifest hashes, and operation IDs. Without a catalog, keep a backup pointer or commit journal per defined protocol. Backup pointers must also be verified, not trusted merely because they have an older timestamp.

## 14. When Immutable Generations Cannot Be Used: Transaction Journals

Some applications must update fixed paths and cannot switch readers to generation directories. For example, external tools may require stable filenames. In those cases, a dedicated transaction protocol is needed, typically based on a write-ahead log (WAL), backups, or staged replacements.

A transaction can have these states:

```text
NEW -> PREPARING -> PREPARED -> APPLYING -> COMMITTED
                    |              |
                    +-> ABORTED <---+
```

The WAL writes records such as:

| Record | Meaning |
|---|---|
| `BEGIN` | Starts transaction, records transaction ID and base version. |
| `STAGED_FILE` | New file created in staging, with path/size/hash. |
| `PREPARED` | All staged files written/forced/validated; safe to proceed with apply. |
| `APPLY` | One replacement applied; records progress if needed for recovery. |
| `COMMIT` | All changes applied and transaction confirmed complete. |
| `ABORT` | Transaction canceled per policy and prior state restored. |

A WAL must have framing, bounded lengths, sequences, checksums, and sync rules. Each critical WAL record must be forced before the application relies on it for recovery decisions.

### Write-Ahead Rule

Information needed for recovery must be durably written before the change it describes is published. For example, if recovery needs to know where the old file is to roll back, a backup or undo record must be created and synced before replacing the target file.

If choosing roll-forward, all staged files must be forced and verified before writing a durable `PREPARED`. Recovery can repeat apply steps from staged files because replacements are designed to be idempotent.

### COMMIT Is the Decision Point

If `COMMIT` is the decision record, it is written only after all file replacements finish and required states are synced. Readers must coordinate with transaction locks/journals so they do not read mid-apply states. If a reader does not check transaction state or hold a read lock, it can still see a subset of new files before `COMMIT`.

This is why immutable generations plus one pointer are usually simpler for readers: new files do not yet occupy active names, so readers never need to interpret in-progress states.

## 15. Idempotent Recovery

Recovery can be interrupted midway and rerun. Therefore, each step must be safe to repeat:

- Check transaction ID and generation before recreating staging.
- Never overwrite a file with different contents without verifying owner/generation.
- When applying a staged file, check the target's checksum; if it already matches expected contents, treat that step as done.
- Record progress with checksummed sequence/records to detect truncated log tails.
- Never write `COMMIT` twice in a way that creates ambiguity; use transaction IDs and sequences to recognize duplicates.
- Delete backups/staging only after commit is durable and retention allows.

Example recovery logic for a roll-forward transaction:

```text
Read WAL and find unfinished transactions
          |
          v
Valid and durable PREPARED record?
    | No                     | Yes
    v                        v
Roll back / discard staging  Verify staged files
                             |
                             v
                    Apply each replacement idempotently
                             |
                             v
                    Force required target files
                             |
                             v
                    Append and force COMMIT
```

If the WAL ends with an incomplete record, the parser stops at the truncated final record per format rules; never interpret partial bytes as `COMMIT`. Mid-log checksum errors require isolation and recovery from checkpoints/backups rather than arbitrary skipping.

## 16. Reader Consistency in Multi-File Transactions

Even when the writer obeys ordering, a reader can see mixed state if it opens paths individually while the writer replaces them. There are three main approaches:

1. **Immutable generations**: the reader pins a generation from the pointer and reads only files in that generation.
2. **Read locks**: the reader acquires a dataset-level shared lock throughout the operation; the writer needs an exclusive lock.
3. **Transaction-aware readers**: the reader checks WAL/manifest/version before and after reading, retrying if the generation changed or a transaction is `APPLYING`.

Immutable generations are usually simplest. Read locks fit small stores or short operations but can block writers. Transaction-aware readers can improve concurrency but add complexity, version checks, and bounded retries.

Never assume a reader only needs to open files after the writer called `move`. If a reader opens the new record and the old index at two different instants, it can still mix versions. Readers must pin a snapshot or use appropriate locking.

## 17. Cleanup and Garbage Collection of Old Generations

After `CURRENT` switches to a new generation, the previous generation may still be in use by readers. Cleanup must safely determine when an old generation is no longer referenced.

Strategies:

- Retain at least the last N generations.
- Retain generations for a retention window longer than maximum read duration.
- Use reader leases/reference counts when readers have explicit lifecycles.
- Delete only generations not referenced by `CURRENT`, not referenced by backup catalogs, and having no reader pins.
- Delete in two phases: mark retired, wait a grace period, then delete.

On Windows, open files can cause deletes to fail depending on sharing modes; on Unix, `unlink` can succeed while contents persist for open handles. Never rely on a single OS behavior. Cleanup should retry with backoff and never delete the active generation.

## 18. Concurrency: Two Writers Publishing Together

A stable writer lock serializes reading the base generation and publishing. To optimize by building in parallel outside the lock:

1. Writers A and B both read base `g-000042`.
2. Both build their own generations `g-A` and `g-B`.
3. A acquires the writer lock, confirms `CURRENT` is still `g-000042`, and publishes.
4. B acquires the writer lock and observes `CURRENT` has become `g-A`.
5. B must rebase/rebuild on `g-A` or discard its result; never publish `g-B` based on the stale base.

This is optimistic concurrency control. If A's and B's data can be merged by business logic, merge with version checks. Otherwise, require a single writer or serialize upfront.

## 19. Common Mistakes

### Writing Active Files Directly in Arbitrary Order

A crash can leave readers seeing a new record and an old index. Define a dependency graph and a single publication point.

### Calling Atomic Move on Each File and Treating the Group as Atomic

Each move protects only one path. Use immutable generations + pointer or a WAL/reader protocol.

### Publishing the Pointer Before Forcing Payloads

Readers can consume non-durable generations. Force and validate every artifact before publication.

### Forcing the Manifest While Forgetting Indexes/Payloads

The manifest can reference unsynced bytes. Sync each artifact per the durability contract before the manifest references it.

### Using Staging on a Different Filesystem

Atomic move may not be supported across filesystems. Create staging within the same storage domain as the target.

### Reading `CURRENT` Multiple Times in One Request

A request can mix generations. Read once and pin the generation.

### Deleting the Old Generation Immediately After Publishing

Older readers may still use it. Use retention/reader pins and controlled cleanup.

### Using Timestamps to Pick the Latest Generation

The newest directory may be uncommitted staging. Rely on pointer/commit history and validation.

### Retrying When Publication Errors Without Checking State

The move may have succeeded while the response was lost or cleanup failed. Re-read the pointer and verify transaction ID/generation before retrying.

### Treating `force` as a Transaction

`force` requests file synchronization; it does not roll back multiple files or create atomic publication.

## 20. Testing Write Ordering and Recovery

Tests must inject stop points after each step, not just test the happy path:

1. Stop after creating the generation directory.
2. Stop after writing one payload before `force`.
3. Stop after forcing payloads before building the index.
4. Stop after writing the index before `force`.
5. Stop after writing the manifest before `force`.
6. Stop after forcing/validating the manifest before writing the temp pointer.
7. Stop after forcing the temp pointer before the atomic move.
8. Stop immediately after the atomic move.
9. Stop while cleaning up old generations.
10. Run two writers with the same base generation.
11. Reader continuously reads records and indexes during publication; verify it sees only one generation.
12. Corrupt a checksum or delete a file in the new generation; recovery must not publish that generation.

Distinguish fault types:

- Exception/fault injection tests error handling in code.
- Process kill tests recovery when the JVM exits without cleanup while the kernel survives.
- OS crash/reset and power-loss tests additionally exercise the filesystem, controller, and devices; use an isolated test environment.

Log the generation observed by readers, manifest hash, transaction ID, fault point, and recovery status. Never claim power-loss safety based solely on process kill tests.

## 21. Design Workflow

1. List all files to be modified and dependencies among them.
2. Define which states readers are permitted to observe.
3. Choose immutable generations + pointer when possible; use a WAL if fixed paths must be modified.
4. Write staged payloads, handle partial writes, and force per durability contract.
5. Build indexes after payloads; build the manifest after all artifacts.
6. Validate sizes, checksums, formats, generations, and references before commit.
7. Publish via a single pointer/commit record per protocol.
8. Serialize writers or verify base generation prior to publishing.
9. Ensure readers pin snapshots and old generations are retained long enough.
10. Build idempotent recovery and staging/old-generation cleanup.
11. Test crashes at every boundary and on the actual deployment filesystem.

## Practice Exercise

Build an order store containing JSON records, a customer index, and a manifest. On every update, create a new generation. Write records, force, build the index, force, create the manifest containing checksums and source generation, force, and validate everything. Finally write `CURRENT.<uuid>.tmp`, force, and atomically move to `CURRENT`.

Write a reader that reads `CURRENT` once, verifies the manifest, and uses that exact generation for both records and indexes. Run the writer and multiple concurrent readers; readers must always observe a consistent snapshot. Retain old generations so running readers finish.

Next, inject faults after each write/force/publish step. After each crash, run recovery and verify `CURRENT` points to a valid generation. Test two writers sharing the same base generation and add a writer lock or optimistic version check.

Finally, simulate an in-place multi-file update design using a WAL. Implement `BEGIN`, `STAGED_FILE`, `PREPARED`, `APPLY`, and `COMMIT` records; ensure staged files are forced before `PREPARED`, recovery can safely repeat `apply`, and readers never observe states while being applied. Compare complexity, recovery time, and testability against the immutable generation model.
