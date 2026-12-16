# Defining a Policy When Atomic Operations Are Unsupported

Writing data to a temporary file and then renaming it to the target file is a common technique to prevent readers from seeing partially written contents. In Java NIO, `Files.move` with `StandardCopyOption.ATOMIC_MOVE` requests that the provider perform an atomic move operation. However, not every filesystem, network share, or provider supports this request. When unsupported, Java may throw `AtomicMoveNotSupportedException`.

A durable storage application must have a pre-defined policy for that situation. If atomicity is a condition for protecting data, the application needs to stop the operation and report a clear error. If it must continue on an environment without atomic move support, it must use another recoverable commit protocol, such as immutable generations combined with a commit journal. Calling `Files.move` again without `ATOMIC_MOVE` does not preserve the original guarantee.

## 1. Distinguishing atomicity, durability, and integrity

Three properties are often lumped into a single concept of "safe writes," yet they solve different problems:

| Property | Question | Common mechanism |
|---|---|---|
| Atomicity | Do readers see the old or new version, never a half-published state? | Atomic rename, manifest commit, or framed journal. |
| Durability | After the application confirms commit, does data survive a crash/power loss per contract? | `FileChannel.force`, metadata sync, and filesystem/device guarantees. |
| Integrity | Are the bytes and meaning of the record as expected? | Length, checksum, schema version, and business validation. |

`ATOMIC_MOVE` primarily addresses the atomicity of the rename/move operation within the provider's scope. It does not automatically synchronize data to the device, does not verify checksums, and does not create a transaction across multiple files.

Similarly, `FileChannel.force(true)` requests synchronizing file contents along with metadata per the Java contract, but it does not turn a direct write to the current file into an atomic replace. A file can be forced successfully yet still contain a wrong payload due to serialization errors or business logic bugs.

## 2. When might atomic move be unavailable?

Common situations:

- The provider does not implement `ATOMIC_MOVE`.
- Temporary file and target reside on two different filesystems or volumes.
- Storage is a network filesystem, virtual filesystem, or custom provider with limited semantics.
- The deployment environment behaves differently from the development machine.
- Replacing an already-existing target has semantics that differ across providers.

When calling:

```java
Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
```

the provider may throw `AtomicMoveNotSupportedException` if it cannot satisfy the atomicity request. If the move encounters another I/O error, the application must also treat the operation state as needing verification, rather than inferring that source and target remain untouched.

### 2.1. Temporary file on a different filesystem

For example, the application creates temp in the system temp directory while the target is on a data volume. Even though both paths are valid, moving across two filesystems usually cannot be executed as an atomic rename.

If atomic move is required, create temp in the parent directory of the target or at least on the same filesystem/provider. Placing temp in the same directory is the easiest convention to verify:

```java
Path absoluteTarget = target.toAbsolutePath().normalize();
Path parent = absoluteTarget.getParent();
Path temp = Files.createTempFile(
        parent,
        absoluteTarget.getFileName() + ".",
        ".tmp");
```

This eliminates one common cause, though it does not guarantee the provider definitely supports `ATOMIC_MOVE`.

### 2.2. Target already exists

Per the `Files.move` contract, when `ATOMIC_MOVE` is passed, other options are ignored. If the target already exists, the provider decides whether the operation replaces the target or fails. Therefore, merely adding `REPLACE_EXISTING` alongside `ATOMIC_MOVE` does not create a portable guarantee that every provider can replace an existing target.

If business logic requires replacing a stable name, test on the exact deployment provider and filesystem. If the required semantics cannot be confirmed, use immutable generations and another commit mechanism to determine the current version.

## 3. Do not silently drop ATOMIC_MOVE

The following pattern easily creeps in:

```java
try {
    Files.move(temp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
} catch (AtomicMoveNotSupportedException unsupported) {
    Files.move(temp, target,
            StandardCopyOption.REPLACE_EXISTING);
}
```

The fallback branch changed the contract. The second call does not request atomicity. The provider might have to execute multiple steps or use different semantics. If an error occurs mid-way, the source/target state may become undefined relative to what the application expects. Readers may observe an incomplete target file, or the application may lose the previous version if it already truncated or overwrote.

Therefore, never treat the fallback above as equivalent to atomic replace. Only use a regular move if business requirements explicitly accept intermediate states and a dedicated recovery protocol is in place. Otherwise, stop and report an error.

## 4. Decision policy before writing

A practical policy can be divided into four cases:

| Condition | Policy | Outcome |
|---|---|---|
| Atomic move is mandatory and provider supports it | Write temp, force, atomic move, and verify result. | Publish new version per tested contract. |
| Atomic move is mandatory but provider does not support it | Fail closed: keep current version, report configuration/capability error. | Do not confirm commit. |
| Atomic move unsupported, but storage has reliable append + force | Use immutable generations and a commit journal as source of truth. | Readers only use generations referenced by a valid commit record. |
| Neither atomic move nor reliable commit/durability primitives exist | Reject writes or switch to another storage system. | Avoid claiming guarantees the environment does not provide. |

This decision should be configured and checked at startup, rather than waiting until updating critical data to discover it. A capability check can be run on the exact storage directory, though check results do not replace exception handling on the actual operation since the filesystem can change.

## 5. Option A: fail closed when atomicity is mandatory

If the business contract states readers must never see an incomplete file, and the current architecture relies solely on atomic rename as the publication point, the right approach is rejecting updates when the provider does not support it. Do not overwrite the current file with a weaker operation.

### 5.1. Standard write sequence

1. Resolve the absolute target path and parent directory.
2. Create a unique temp in the same directory.
3. Serialize data and write all bytes to temp.
4. Call `FileChannel.force(true)` per durability requirements.
5. Close the channel.
6. Publish via `ATOMIC_MOVE`.
7. If directory names must survive power loss, synchronize directory metadata using a tested platform mechanism.
8. Only return success after mandatory steps complete.

### 5.2. Java example

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.write(buffer);
        if (count <= 0) {
            throw new IOException("File write made no progress");
        }
    }
}

static void publishAtomically(Path target, byte[] bytes)
        throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target has no parent directory");
    }

    Path temp = Files.createTempFile(
            parent,
            absoluteTarget.getFileName() + ".",
            ".tmp");
    boolean moved = false;
    IOException failure = null;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(bytes));
            channel.force(true);
        }

        // Do not auto-fallback to regular move if atomic move is unsupported.
        Files.move(temp, absoluteTarget, StandardCopyOption.ATOMIC_MOVE);
        moved = true;
    } catch (AtomicMoveNotSupportedException unsupported) {
        IOException error = new IOException(
                "Storage provider does not support atomic publication",
                unsupported);
        failure = error;
        throw error;
    } catch (IOException error) {
        failure = error;
        throw error;
    } finally {
        if (!moved) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                if (failure != null) {
                    failure.addSuppressed(cleanupFailure);
                } else {
                    throw cleanupFailure;
                }
            }
        }
    }
}
```

The example focuses on not downgrading semantics and preserving cleanup errors as suppressed exceptions. If `Files.move` succeeds but a subsequent directory sync step fails, the new version may already be published while name durability is unconfirmed. In that case, the commit outcome must be recorded as unknown and resolved through recovery.

Additional note: the example cannot guarantee every provider replaces an already-existing `target`, since that semantics is provider-dependent when using `ATOMIC_MOVE`. Test the existing-target case properly. If more portable replacement is required, consider immutable generations in the next section.

### 5.3. Handling errors without breaking the old version

Upon catching `AtomicMoveNotSupportedException`:

- Do not delete or truncate the current target file.
- Retain diagnostic logs including provider, filesystem, source path, target path, and operation.
- Clean up temp per policy; if cleanup fails, record the orphan file for later handling.
- Return a clear error to the calling layer and do not confirm the transaction as successful.
- Optionally switch the application to read-only if no safe write path remains.

If the application runs with multiple writers, the fail-closed decision must be applied uniformly. Do not let one instance use atomic move while another instance silently uses regular move on the same data store.

## 6. Option B: immutable generations and journal commit

When atomic rename is unavailable but the filesystem still supports creating new files, sequential writes, locking, and `force` at the needed level, "replacing one filename" can be replaced with "publishing a new generation."

Idea:

- Never overwrite an active data file.
- Each new version has a unique name and is immutable once completed.
- Readers do not select a file solely by name or modification time.
- A structured journal/commit log records which generation has been committed.
- Readers only use generations referenced by a valid commit record.

Example directory:

```text
store/
  snapshots/
    account-42-gen-000041-7f3a.snap
    account-42-gen-000042-91bc.snap
  journal/
    account-42.commit-log
  locks/
    account-42.lock
```

Generation 42 file may exist before the commit record is written. During that time, it is an orphan/unpublished file. Readers ignore it. Once a valid commit record is appended and synchronized, readers can treat generation 42 as the new version.

### 6.1. Update sequence

1. Acquire a stable lock for the object or partition.
2. Read the commit log and determine the latest committed generation/sequence.
3. Create a unique new generation name using a random ID or locked sequence.
4. Create the generation file with `CREATE_NEW`, write the entire payload, and call `force(true)`.
5. If the contract requires surviving power loss, ensure the generation file's directory entry is durable using a platform-supported directory sync mechanism. `force(true)` on the file does not provide a portable guarantee for the new name's directory entry.
6. Compute or verify the length and checksum of the generation file.
7. Build a commit record containing sequence, transaction ID, generation filename, length, and checksum.
8. Append the commit record to the journal; write all bytes and call `force(true)`.
9. Only after the commit record is forced successfully return a success result.
10. Readers read the commit log, validate framing/checksum/sequence, and then open the exact generation referenced by the commit.
11. Clean up unreferenced or old generations only after ensuring no readers still need them.

There is no need to rename the generation file to another name. The unique name is created from the start; the commit log governs whether the file is considered published data.

### 6.2. Commit record structure

The commit log needs framing to distinguish complete records from a partially written tail. For example:

```text
magic | formatVersion | recordLength | sequence
      | transactionId | generationFileName
      | payloadLength | payloadSha256 | recordChecksum
```

The parser must verify:

- Magic and format version are supported.
- `recordLength` is within bounds and has enough bytes.
- Record checksum matches.
- Sequence increases according to rules.
- Transaction ID is not applied twice.
- Generation filename is a valid component within the expected data directory.
- Generation file exists and has matching length and checksum.
- Business invariants of the payload are satisfied.

Do not trust arbitrary paths read from a commit record. Only accept filenames matching the naming policy, resolve them under the configured root directory, and verify they do not escape the root.

### 6.3. Appending the commit log in Java

The following snippet illustrates appending under a lock. `encodeCommitRecord` must create a frame with length and checksum; `findLastValidOffset` must scan the journal, verify all records, and return the end offset of the valid prefix. Both functions are parser/serializer components of the format and should not be replaced with arbitrary `split` or newline searching.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendCommit(Path lockPath, Path logPath,
                         Commit commit) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock ignored = lockChannel.lock();
         FileChannel log = FileChannel.open(
                logPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

        long validEnd = findLastValidOffset(log);
        if (validEnd < log.size()) {
            // Only truncate the tail identified by the parser as an incomplete final record.
            // Mid-log corruption must halt and require dedicated recovery.
            log.truncate(validEnd);
        }

        ByteBuffer frame = encodeCommitRecord(commit);
        log.position(validEnd);
        while (frame.hasRemaining()) {
            int count = log.write(frame);
            if (count <= 0) {
                throw new IOException("Commit log write made no progress");
            }
        }
        log.force(true);
    }
}
```

`Commit`, `encodeCommitRecord`, and `findLastValidOffset` represent the model and parser of the specific format. `findLastValidOffset` must not be implemented by skipping over every bad record. Only a final tail proven to be structurally incomplete may be treated as an unfinished append. A final record with full length but a bad checksum must also be classified per recovery policy; do not auto-discard without determining it was an uncommitted write. Checksum or sequence errors mid-log must halt recovery.

All readers and writers must follow the same locking/reading protocol. The simplest approach is for readers to also acquire the same exclusive lock when scanning the commit log; if using a shared lock to increase read concurrency, verify the provider supports the proper semantics. Within the same JVM, overlapping `FileLock` requests from multiple threads can throw `OverlappingFileLockException`, so an in-process lock is usually needed before requesting the filesystem lock. Readers only expose the verified complete record prefix and do not read while a writer is appending. If the writer dies, the lock is released; readers re-scan the log and ignore the incomplete tail.

### 6.4. Unknown state when force fails

If an append has written all bytes but `force(true)` throws an error, the caller cannot definitively conclude that the commit did not happen. Upon restart, the commit record may remain intact, be truncated, or vanish depending on failure timing and storage. Scan the journal and determine state from actual data.

The caller must retry using the same `transactionId`. If a valid record already exists, return the old result; if it does not exist yet, execute again. Idempotency prevents a request from being applied twice when a response is lost.

### 6.5. Cleaning up uncommitted generations

A generation file not referenced by a commit record is an orphan, though it need not be deleted immediately. Cleanup must:

1. Acquire an appropriate lock.
2. Read the commit log/manifest to determine the set of referenced generations.
3. Verify the file is not a generation currently being prepared by a writer.
4. Keep files needed for investigation or recovery.
5. Delete orphans per retention and log it.

Do not use "lower sequence in filename" or "file older than one hour" as sole evidence for deletion. Account for active readers, backups, and snapshot workflows.

## 7. Option C: controlled non-atomic overwrite

Some applications can tolerate short downtime or more complex recovery states. In that case, a non-atomic update workflow with backups and a recovery journal can be designed. This is a weaker contract and must be described accurately.

A controlled protocol can:

1. Block readers and writers with a maintenance lock.
2. Write a verified backup of the current version.
3. Write recovery intent to a journal and synchronize.
4. Perform copy/replace using a provider-supported mechanism.
5. Re-read the target, verifying length, checksum, and schema.
6. Write recovery completion/commit record and synchronize.
7. Re-open readers/writers.

If the process dies between steps 4 and 6, the next startup must read the recovery journal and decide whether to restore the backup or complete the update. Readers must never open a file in an undetermined state.

This option requires substantial recovery logic and may halt read service during updates. Backups must also reside on sufficiently reliable storage; if the backup and target share the same device failure, it will not protect against that failure. Do not use this approach if the application lacks the time and ability to thoroughly test all crash points.

### 7.1. Regular move is not an atomic fallback

`Files.move(temp, target, REPLACE_EXISTING)` does not request atomicity. The provider may execute it in multiple steps. If an I/O error occurs, file state may be undefined per the API contract.

Only use regular move when the application already has access blocking, backups, recovery intent, post-write verification, and restoration. Without those parts, fail closed.

### 7.2. Copy then delete does not create atomic replace either

Copying from temp to target can let readers observe incrementally growing target contents. If the copy stops mid-way, target may be a partial file. Deleting temp after copying does not help restore the old target either.

If copying is unavoidable, readers must be blocked throughout the update window and recovery must know where the old version resides. Never delete the source before the target has been verified and committed per protocol.

## 8. Choosing an option based on business requirements

| Question | If the answer is "yes" | Direction of choice |
|---|---|---|
| Must readers never see a partially written target file? | Atomic visibility is mandatory. | Verified atomic move or immutable generation + commit log. |
| Can multiple generations be stored and old versions retained? | In-place overwrite can be avoided. | Immutable generations. |
| Does the filesystem support reliable append, lock, and force? | An alternative commit primitive exists. | Framed commit journal with recovery. |
| Can the application tolerate read pauses during updates? | A maintenance gate can be used. | Backup + recovery journal, with explicit downtime. |
| Are sufficiently reliable primitives absent? | Durable commits cannot be promised. | Reject writes or move to an appropriate database/object store. |

Do not choose a fallback merely because it makes an exception disappear. Choose based on the guarantees the data needs after a crash and the actual capabilities of the storage.

## 9. Checking capability on startup

Applications can test atomic move on the exact storage directory with a small test:

1. Create two unique test files in the data directory.
2. Write a small payload and close them.
3. Attempt `Files.move(source, target, ATOMIC_MOVE)` for the non-existent target case.
4. Verify contents and clean up the test files.
5. If replacing an existing target is needed, separately test those semantics on the real provider.

Do not run checks using production filenames or replacing real data. Capability checks also do not guarantee every subsequent move will succeed; permission errors, read-only volumes, mount changes, or storage failures can still occur.

If the application needs to know capabilities before accepting traffic, check at startup and reject write mode when requirements are not met. Still catch `AtomicMoveNotSupportedException` on the actual write path to handle cases where the environment changes.

## 10. Durability after publication

Even when an atomic move succeeds, the application still needs to consider durability:

- Call `force(true)` on the temp file before publishing to request synchronizing file contents and metadata.
- After renaming, parent directory metadata may need synchronization so the new name survives power loss.
- When creating a new generation file or commit log, the filename's directory entry may also need synchronization before a durable commit record references it.
- Standard Java does not provide a portable directory fsync mechanism that works identically across all OS/providers.
- Some filesystems or devices may have distinct caches and semantics; understand the deployment environment's contract.
- Do not return success before mandatory durability steps complete.

If directory metadata cannot be synchronized with a platform-supported API, document that limitation in the durability contract. Do not claim "complete power-loss safety" just because `force(true)` and `ATOMIC_MOVE` were called.

## 11. Testing the fallback policy

Tests must run on the real filesystem/provider, not just on a development machine's filesystem.

| Scenario | What to verify |
|---|---|
| Atomic move supported, target does not exist | Readers only see the file after publish; contents complete. |
| Atomic move supported, target exists | Replace/fail behavior matches provider and application contract. |
| Atomic move unsupported | Application fails closed or switches to chosen commit protocol; no silent regular move. |
| Temp and target on two filesystems | Error handled as capability/placement issue. |
| Crash while writing temp | Old target remains usable; temp identified as orphan. |
| Crash after force, before commit | Recovery identifies unpublished generation or unknown commit. |
| Crash while appending commit record | Parser only accepts valid record prefix; incomplete tail is not applied. |
| Force returns error | Caller does not receive success; retry with same transaction ID creates no duplicate transaction. |
| Multiple concurrent writers | Lock/sequence prevents conflicting commit records. |
| Cleanup while writer is running | Owned temp/generation is not deleted. |
| Out of space or permissions revoked | Error reported; current data remains recoverable. |

Inject faults after each step: creating temp, writing payload, force, move, appending commit, forcing journal, updating index, and cleanup. Killing a process is not equivalent to power loss; if the contract requires surviving power loss, test in an environment capable of simulating appropriate storage/power failures.

## 12. Observability and operations

When atomic move is unsupported, logs must help pinpoint the exact environment and data state:

- Operation: publish snapshot, publish manifest, or replace index.
- Provider and filesystem type if determinable.
- Source/temp path and target path redacted per security policy.
- Generation, sequence, and transaction ID.
- Exception class and root cause.
- Chosen fallback policy: fail-closed, journal commit, or maintenance recovery.
- Commit state: not committed, committed, or outcome unknown.
- Temp/orphan needing cleanup and cleanup result.

Do not log payloads or sensitive information. Do not turn `AtomicMoveNotSupportedException` into a warning and proceed as if successful. It is a signal that the environment's capabilities do not meet the required contract.

## 13. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Catching `AtomicMoveNotSupportedException` and calling regular move | Downgrades atomicity without caller knowing. | Fail closed or use another commit protocol. |
| Creating temp in OS temp directory | May be on a different filesystem from target. | Create temp in target directory. |
| Assuming `REPLACE_EXISTING` guarantees replace with `ATOMIC_MOVE` | Other options are ignored; existing-target semantics are provider-dependent. | Test provider or use immutable generations. |
| Calling `force` after move without forcing temp file | Contents may not have been requested to sync before publish. | Force temp before publishing. |
| Treating atomic move as durability | Atomic rename does not automatically sync data and directory. | Design force and directory metadata sync per platform. |
| Writing a new generation and picking the file with the largest name | Generation might not be committed. | Use commit journal/manifest as the determining source. |
| Appending journal without framing | Cannot distinguish a truncated final record. | Use length, version, sequence, and checksum. |
| Deleting old files right after publish | Readers or recovery may still need the old version. | Retention and reader coordination before cleanup. |
| Treating backup as a transaction | Backup may capture files at different points in time. | Back up by consistent generation/manifest. |

## 14. Policy definition checklist

- [ ] Atomicity, durability, and integrity are defined separately.
- [ ] Whether the target provider/filesystem supports `ATOMIC_MOVE` has been determined.
- [ ] Temp is created on the same filesystem as the target.
- [ ] Both non-existent target and existing target cases have been tested.
- [ ] `ATOMIC_MOVE` is not silently dropped when an exception occurs.
- [ ] If atomic move is mandatory, the application fails closed when unsupported.
- [ ] If using immutable generations, generation names are unique and files are immutable after writing.
- [ ] Commit log has framing, length, checksum, sequence, and transaction ID.
- [ ] Writers and readers adhere to the same lock/commit protocol.
- [ ] Generation files are only used when referenced by a valid commit record.
- [ ] Recovery distinguishes a truncated final record from mid-log corruption.
- [ ] `force` failures are treated as unknown outcomes and have an idempotent retry workflow.
- [ ] Cleanup does not delete files in use by writers/readers or needed for recovery.
- [ ] Directory fsync and storage provider limits are defined.
- [ ] Crash, I/O error, out-of-space, multiple writers, and restore have been tested.

## Conclusion

`AtomicMoveNotSupportedException` is not an error that can be bypassed by calling `Files.move` again without `ATOMIC_MOVE`. It indicates the provider does not satisfy the atomicity requirement of the publication operation. If atomicity is mandatory, preserve the current version and fail closed. If the environment has reliable append, lock, and force primitives, you can switch to immutable generations combined with a commit journal so readers only use data published by a valid record.

Regular moves, copy-then-delete, or direct overwrites all have weaker semantics and are only appropriate when the application has tested backups, maintenance gates, and recovery protocols. The policy must be chosen from business requirements, verified on the deployment filesystem, and explicitly record commit state on errors. That way, Java applications do not trade away data integrity merely to continue an operation the storage cannot guarantee.
