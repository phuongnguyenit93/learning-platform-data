# Implementing Replacement Writes with Temp Files and a Publish Step

When updating a file currently in use by an application, writing directly to the target file can leave partially written contents if the process stops, the device errors, or the application crashes. Readers may observe a truncated file, a new header paired with an old payload, or half a record. For files serving as snapshots, manifests, configurations, or indexes, such an intermediate state can render the entire store unreadable.

A safe replacement protocol separates the operation into two phases: preparing a complete temporary file and publishing that file via an atomic replacement operation on supporting filesystems. The temporary file is created in the same directory as the target to avoid crossing filesystems; the application writes all bytes, forces data per the durability policy, closes the file, and only then publishes it. If preparation fails, the old target file remains intact.

This lesson explains how to implement safe replacement in Java using `Path`, `Files`, and `FileChannel`. It distinguishes atomic visibility from durability, addresses limitations of `ATOMIC_MOVE`, coordinates multiple writers, handles readers with open files, manages temp cleanup, crash recovery, metadata/permissions, and testing on deployment filesystems.

## 1. The Problem with Writing Directly to the Target File

Suppose the current file holds a valid snapshot:

~~~text
snapshot.dat
  generation = 41
  records = 100000
  checksum = valid
~~~

The application needs to replace it with generation 42. If it opens the target file with `TRUNCATE_EXISTING` and writes the new contents:

~~~text
open snapshot.dat with truncate
write header generation 42
write first 30% of payload
PROCESS CRASH
~~~

After the crash, generation 41 is lost and generation 42 is incomplete. Startup cannot recover from that file without another copy or journal.

Similar failures occur when:

- The disk or filesystem runs out of space mid-write.
- The process is killed before writing completes.
- An exception occurs while serializing records.
- Forcing fails.
- A reader opens the file while the writer is truncating/writing.
- Two writers write to the same path concurrently.

## 2. The Prepare-Then-Publish Pattern

Instead of modifying the current file in place, create a temporary file in the same directory:

~~~text
storage/
  snapshot.dat          <- current file
  .replace-a91f.tmp     <- file being prepared
~~~

Flow:

~~~text
CREATE TEMP FILE
      |
      v
WRITE COMPLETE CONTENT
      |
      v
VALIDATE LENGTH / CHECKSUM
      |
      v
FORCE TEMP FILE
      |
      v
CLOSE TEMP FILE
      |
      v
ATOMIC MOVE TO TARGET
      |
      v
OPTIONALLY FORCE PARENT DIRECTORY
      |
      v
PUBLISHED
~~~

The target file is replaced only at the publish step. If serialization, writing, verification, or forcing fails before that step, the old file remains the published version.

## 3. Three Concepts That Must Stay Separate

| Concept | Meaning |
|---|---|
| Atomic visibility | New readers never observe the target file in a partially written state; the publish step appears as a single transition under provider semantics |
| Durability | Once the system confirms success, required data and metadata survive crashes/power loss per filesystem and storage backend guarantees |
| Concurrency control | Multiple writers do not overwrite each other's results or produce state derived from a stale version |

An atomic move does not guarantee data has been durably flushed to storage. Forcing a file does not stop two writers from publishing over one another. `FileLock` does not turn a multi-file sequence of operations into a transaction.

A sound design must address all three concerns according to the application's contract.

## 4. Why Must the Temp File Be in the Same Directory?

`ATOMIC_MOVE` is typically supported only within the same filesystem. If the temp file is created in `/tmp` while the target sits on a different volume, the move may fail with `AtomicMoveNotSupportedException` or an equivalent provider error.

Creating the temp file as a sibling of the target ensures:

- Both paths generally reside on the same filesystem.
- The rename/move step has a chance to execute atomically.
- Permissions and ownership can be managed within the same directory.
- Temp file cleanup stays within the storage root.

Do not treat being in the same directory as absolute proof that the provider supports atomic moves. You must still check and test on the actual filesystem.

## 5. Creating Unique Temp Filenames

Never use a fixed name like `snapshot.tmp` for every writer. Two processes could open and overwrite each other's temp files.

Use `Files.createTempFile` with the parent directory:

~~~java
Path temporary = Files.createTempFile(
        target.getParent(),
        ".replace-",
        ".tmp");
~~~

The provider generates a name that does not collide with existing files at creation time. The prefix should meet the API's minimum length requirement. Temp filenames must not contain sensitive data.

If recovery or auditing is needed, record an operation ID in separate metadata or use a naming convention containing a random ID. Never rely on the temp filename to conclude its contents have committed.

## 6. Safe Write Ordering

A typical sequence:

1. Resolve and validate the target path.
2. Create a temp file in the same directory.
3. Write all bytes.
4. Verify byte count and checksum if defined by the format.
5. Call `FileChannel.force(true)`.
6. Close the channel.
7. Publish via `Files.move` with `ATOMIC_MOVE` per policy.
8. Force parent directory metadata if supported by the platform and required by the durability contract.
9. Record commit/publish success.

Never publish before writing and verification finish. Never return a success acknowledgement before the commit point.

## 7. Java: Writing All Bytes to the Temp File

`FileChannel.write` may write fewer bytes than remain in the `ByteBuffer`. Loop until the buffer is exhausted:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path temporary, byte[] content)
        throws IOException {

    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

`createTempFile` created the file beforehand, so this snippet reopens it with `WRITE` and `TRUNCATE_EXISTING`. `force(true)` requests flushing both file content and file metadata within the provider's capabilities. Closing the channel after forcing ends the handle lifecycle before the move step.

If content is serialized as a stream, use `FileChannel` or `OutputStream` on the temp file and ensure flush/close succeed before publishing. With `FileChannel`, flushing does not substitute for forcing.

## 8. Java: Basic Safe Replace Implementation

The following example requires Java 17 or later and illustrates replacing a file using a byte array:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileReplace {

    static void replace(Path requestedTarget, byte[] content)
            throws IOException {

        Path target = requestedTarget.toAbsolutePath().normalize();
        Path parent = target.getParent();
        if (parent == null
                || !Files.isDirectory(
                        parent, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Parent directory does not exist or is invalid");
        }
        if (Files.isSymbolicLink(target)) {
            throw new IOException(
                    "Refusing to replace target that is a symbolic link");
        }

        Path temporary = Files.createTempFile(
                parent, ".replace-", ".tmp");
        boolean published = false;
        Throwable primaryFailure = null;

        try {
            try (FileChannel channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {

                ByteBuffer buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            try {
                Files.move(
                        temporary,
                        target,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException(
                        "Filesystem does not support atomic replace per policy",
                        unsupported);
            }

            published = true;
        } catch (IOException | RuntimeException | Error failure) {
            primaryFailure = failure;
            throw failure;
        } finally {
            if (!published) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupFailure) {
                    if (primaryFailure != null) {
                        primaryFailure.addSuppressed(cleanupFailure);
                    } else {
                        throw cleanupFailure;
                    }
                }
            }
        }
    }
}
~~~

This example does not create parent directories, adjust permissions, or lock between multiple writers. The caller must provide a provisioned parent and coordinate writers per protocol. In real systems, content should be serialized/validated beforehand or streamed directly into the temp file.

## 9. Key Limitations of `ATOMIC_MOVE` and `REPLACE_EXISTING`

Java NIO specifies that when `ATOMIC_MOVE` is requested, other options may be ignored under the `Files.move` contract. When the target already exists, whether it is replaced or fails depends on the implementation/provider. Consequently, seeing `ATOMIC_MOVE` in code does not mean every filesystem replaces existing files identically.

Before relying on direct atomic replacement:

- Verify the provider supports atomic moves within the same filesystem.
- Verify behavior when the target already exists.
- Test on the exact OS, filesystem, container volume, and storage driver.
- Define what the application should do if the move is unsupported.

If the contract requires atomic replacement and the provider lacks support, fail closed and preserve the old file. Never silently fall back to copying or standard moves while still reporting atomic success.

## 10. Falling Back to Standard Moves Can Expose Intermediate States

Moves without `ATOMIC_MOVE` may execute non-atomically depending on the provider. Some implementations copy then delete the source; crashing between steps can leave an incomplete target or both files present.

If the application permits a fallback, it must advertise a weaker durability/visibility guarantee and employ an explicit protocol such as:

- Exclusive writer locks.
- Backup/rollback of the old file.
- Temporary targets with commit markers.
- Readers opening only manifest-verified files.
- Recovery handling incomplete states.

If the API promises atomic replacement, never silently switch to a non-atomic fallback.

## 11. Atomic Move Does Not Equal Power-Loss Durability

A workflow can achieve atomic visibility yet lack power-loss durability:

~~~text
write temp
move temp to target
return success
power loss
~~~

If the temp file was not forced before moving, directory metadata was not persisted, or the backend does not honor flush semantics, after reboot the target may not hold the expected state.

A durability policy typically requires:

1. Forcing the temp file before publication.
2. Atomic move.
3. Forcing parent directory metadata if supported by the filesystem/platform and required to survive renames across power loss.
4. Re-verifying the commit point during recovery.

Java NIO provides no portable API to force directories across all providers. Opening a directory via `FileChannel` and calling `force(true)` works on some OSes/providers but is rejected on others. If power-loss durability is required, verify platform and storage backend semantics or use tested native/provider-specific integrations.

## 12. Create and Force the Temp File Before Publishing

Avoid:

~~~text
truncate target
write new content
force target
~~~

Prefer:

~~~text
create sibling temp
write all bytes
verify temp content
force temp
close temp
publish temp over target
~~~

Forcing the temp file prior to publishing ensures the candidate content crosses whatever durability boundary the provider supports before becoming the active file.

If read-back verification of the temp file is needed, perform it before publishing. On verification failure, retain the old target and clean up the temp file per policy.

## 13. Verifying the Temp File Before Publication

For snapshot or manifest files, you can verify:

- Actual byte count.
- Header magic and format version.
- Record count.
- Payload checksum.
- Generation ID.
- Schema version.
- Domain invariants.

Do not merely check that the temp file exists or has size greater than 0. A serialized file can contain bytes yet still violate the format.

## 14. Computing Checksums from the Exact Bytes Written

If a checksum is calculated before serialization finishes, the digest might not match the bytes on disk. Compute the digest over the canonical byte stream being written or re-read the temp file to verify.

Example re-reading and hashing the temp file:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(Path file) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new AssertionError(impossible);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

For large files, re-reading adds I/O but verifies the bytes persisted through the filesystem. Digests can also be calculated while streaming serialization alongside byte counts; deciding whether read-after-write verification is needed depends on durability/risk policies.

## 15. Publishing the Temp File and Handling Existing Targets

When the target does not exist, an atomic move can publish the new filename. When the target exists, the provider determines whether the entry can be atomically replaced under `ATOMIC_MOVE` semantics.

Never use the sequence:

~~~text
delete target
move temp to target
~~~

Between delete and move, readers observe the target missing. If the move fails, the old file is lost. This is not atomic replacement.

Do not rename the old target aside and then rename temp into target without a recovery protocol; those are separate operations with a crash window.

## 16. Immutable Generations and `CURRENT` Pointer Alternative

When providers lack reliable target-replacement semantics or readers must pin older versions, use immutable generations:

~~~text
store/
  generations/
    gen-41.bin
    gen-42.bin
  CURRENT
~~~

Flow:

1. Write `gen-42.bin` via a temp file.
2. Force and verify `gen-42.bin`.
3. Move the new generation to its immutable name.
4. Create `CURRENT.tmp` containing `gen-42` and its digest.
5. Force `CURRENT.tmp`.
6. Atomically publish `CURRENT.tmp` as `CURRENT`.
7. Readers read `CURRENT` once, open the exact generation, and hold a handle/lease.
8. Clean up `gen-41` only after no readers, backups, or references need it.

This is a copy-on-write model. Data files are never modified in place; only a small pointer is published. `CURRENT` still needs a publish operation with tested semantics. This shrinks replacement scope and lets readers retain older snapshots.

## 17. Atomic Replace and Multi-File Consistency

A single atomic move replaces one directory entry/file path. It does not atomically swap an entire group:

~~~text
snapshot.dat
index.dat
manifest.json
CURRENT
~~~

If each file is replaced separately, a crash can leave a new snapshot paired with an old index. For multiple artifacts, write everything into a new generation, verify it, and publish a single manifest/`CURRENT` as the commit point.

Readers must only open artifacts referenced by the specified generation's manifest. Never assemble the latest files independently from individual directories.

## 18. Multiple Writers Need Locks or Compare-and-Swap

Atomic replacement does not prevent lost updates:

~~~text
Writer A reads generation 10
Writer B reads generation 10
Writer A prepares generation 11A
Writer B prepares generation 11B
Writer A publishes 11A
Writer B publishes 11B
~~~

B's publish overwrites A's result even though both moves are atomic. Serialize writers or verify the base generation using:

- A stable inter-process lock held across read-modify-publish.
- A transaction coordinator.
- Compare-and-swap on generation/version if supported by the backend.
- Fencing tokens so stale writers cannot publish after losing ownership.

If using `FileLock`, the lock file must remain stable and never be replaced or deleted. Within the same JVM, pair it with a local mutex to avoid overlapping locks. Test multi-process behavior on the actual filesystem.

## 19. Java: Wrapping Read-Modify-Publish in a Lock

Conceptual example:

~~~java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = lockChannel.lock()) {

    byte[] current = Files.readAllBytes(target);
    byte[] updated = transform(current);
    AtomicFileReplace.replace(target, updated);
}
~~~

This example assumes `lockPath` is a dedicated stable lock file and all writers follow the same protocol. Within one JVM, acquire a local mutex before locking to prevent `OverlappingFileLockException`. On network filesystems, verify `FileLock` truly coordinates across processes; otherwise use a different coordinator.

Avoid holding locks longer than necessary if content can be prepared from an immutable snapshot, while still verifying the base generation has not changed before publishing.

## 20. Readers Holding Open Files When a Writer Publishes

Readers should open a file once and read through that same handle:

~~~text
Reader A opens target -> old file handle
Writer publishes new file at target path
Reader B opens target -> new file
Reader A continues using its already-open handle
~~~

On some filesystems, a reader holding an open handle continues reading old contents after rename; on other platforms, replacement can fail if sharing modes forbid it. Never assume all OSes/providers behave identically.

When readers require a consistent multi-file snapshot, use generation IDs and manifests rather than reopening multiple files via `CURRENT` within one request.

## 21. Do Not Read `CURRENT` Multiple Times in One Operation

A reader might:

1. Read `CURRENT` to get `gen-41`.
2. Open snapshot `gen-41`.
3. Read `CURRENT` again and get `gen-42`.
4. Open index `gen-42`.

The result mixes snapshot and index from two different generations. Readers must capture the generation ID once, verify its manifest, and use all artifacts from that same generation throughout the operation.

If a generation could be garbage-collected while in use, register a reader lease/pin beforehand per protocol.

## 22. Permissions and Metadata of Replaced Files

Replacing via a temp file creates a new file object. Do not assume the old file's owner, group, ACLs, POSIX mode, DOS attributes, timestamps, or extended attributes are preserved automatically.

Before publishing, define a metadata policy:

- Use secure default permissions for new files.
- Copy an allowlisted set of attributes from the old target.
- Set owner/group/ACLs per deployment policy.
- Preserve or reset timestamps as intended.
- Verify the new file is readable by required processes after publishing.

Never blindly copy all ACLs from the old file if they may carry stale principals or overly broad permissions. Apply metadata to the temp file before publishing so readers never observe a newly published file with missing permissions.

## 23. Permissions on Temp Files

`Files.createTempFile` typically creates files with secure provider defaults, though specifics vary by filesystem. If an application requires a specific POSIX mode, pass `FileAttribute` at creation or apply attributes to the temp file before publishing.

Never create a world-readable temp file and `chmod` it after publishing. Sensitive data must have proper permissions before becoming active.

For Windows ACLs, POSIX permissions are an insufficient abstraction. Use `AclFileAttributeView` or platform policies and test in practice.

## 24. Symlinks and Path Validation

A target path can be swapped for a symbolic link if another process can modify the parent directory. Normalizing paths does not prevent symlink escapes or TOCTOU races.

Safeguards:

- Write only inside strictly controlled storage roots.
- Reject targets that are symbolic links unless allowed by the format.
- Use application-generated filenames rather than arbitrary user-supplied paths.
- Verify parent directory ownership and permissions.
- Consider `SecureDirectoryStream` where supported when directory-handle-relative operations are needed.
- Never allow untrusted processes to create or rename entries in storage directories.

The safe replace example above is a skeleton for application-owned directories. It does not eliminate every race between checking symlinks and moving if an attacker can modify the directory concurrently.

## 25. Handling Failures Before Publication

If an error occurs during serialization, writing, verification, or forcing:

- Do not replace the target.
- Log the failure phase and operation ID.
- Preserve the cause chain.
- Clean up temp only if confirmed to belong to the current operation and no writer still uses it.
- If cleanup fails, record the orphan temp for later GC.
- Do not retry with a new operation ID if the caller is retrying a single logical transaction.

If an error occurs during the move and the outcome is unknown, do not assume the old target remains intact. Re-read target/manifest, check generation ID and digest to determine the commit point. Never initiate a new write before resolving the previous transaction's state.

## 26. Crash-State Matrix

| Crash Point | Possible Remaining State | Recovery |
|---|---|---|
| Before temp creation | Old target | Use old target |
| After temp create, before write | Old target and empty temp | Verify ownership then clean up temp |
| Mid-write | Old target and incomplete temp | Do not publish temp; clean up after verification |
| After write, before force | Old target and possibly non-durable temp | Do not treat temp as prepared candidate |
| After force, before move | Old target and complete temp | Verify and either resume or clean up per transaction state |
| During move | Provider-dependent outcome | Re-read target and commit metadata |
| After move, before directory force | New target may be visible; power-loss durability uncertain | Recovery inspects `CURRENT`/manifest and backend semantics |
| After publish and durability barrier | New target committed per contract | Use new target |
| After publish, during temp cleanup | Temp usually moved; cleanup idempotent | Verify and complete cleanup |

Never use file timestamps to pick the newest candidate when multiple temp files exist. Use operation IDs, generations, checksums, and commit records.

## 27. Cleaning Up Temp Files and Orphans

Temp files may remain after a crash. Cleanup must:

- Identify the exact namespace/pattern of application-created temp files.
- Verify the owning process/transaction is no longer active.
- Verify the temp file is unreferenced by manifests or recovery journals.
- Apply a grace period if needed.
- Delete in batches and record an audit trail.
- Be idempotent without modifying published files.

Never delete every file ending in `.tmp` inside the storage root; temp files belonging to another library or active transaction may still be in use.

## 28. Do Not Use Backup Renames as a Two-Step Transaction

A common pattern:

~~~text
move target -> target.bak
move temp -> target
delete target.bak
~~~

These are multiple separate operations. Crashing after the first step leaves `target` missing; crashing after the second leaves both old backup and new target; cleanup itself can fail. Readers can see gaps between steps.

If rollback to a previous version is needed, use immutable generations with a manifest pointer or a journal recording transaction states. Never assume a chain of renames is an atomic transaction.

## 29. When the Target File Is a Manifest or `CURRENT`

A manifest/`CURRENT` file is usually small but determines which generation readers open. It requires:

- Writing a complete temp manifest.
- Including generation ID, schema version, artifact inventory, and checksum.
- Forcing the temp file.
- Publishing with tested atomic move semantics.
- Forcing the parent directory if supported by policy/platform.
- Readers verifying the manifest before opening artifacts.

If a new `CURRENT` is published while a generation file is missing, startup must detect the integrity failure and never create an empty replacement file.

## 30. File Replacement in Java for Large Content

You do not need to serialize everything into a `byte[]`, as large files create heap pressure. Instead:

1. Create a sibling temp file.
2. Open an `OutputStream` or `FileChannel` on the temp file.
3. Serialize per record/chunk.
4. Update checksum and byte count as the stream progresses.
5. Flush and force.
6. Verify metadata/checksum.
7. Close the handle.
8. Publish.

Bound record sizes, buffer sizes, and concurrent writers. If the serializer fails partway through, discard the temp file and keep the old target.

## 31. Setting Timeouts and Cancellation

A large write can take time. Cancellation must stop before publishing if the candidate is incomplete:

- Check for cancellation between chunks.
- Never skip forcing simply because a request timed out.
- If cancellation arrives after force but before publish, the temp can be cleaned up or resumed per protocol.
- If the move already published, return the result based on commit state; never report cancelled as though the change did not occur.

An HTTP request timeout does not automatically roll back a committed file replacement. Operation IDs and transaction statuses allow callers to query outcomes after timeouts.

## 32. Testing Atomic Replacement

Tests should cover:

- Old target is preserved if serialization throws an exception.
- Old target is preserved if writing fails.
- Old target is preserved if forcing fails before publish.
- Temp and target share the same parent/`FileStore`.
- New file has exact bytes, size, and checksum.
- Failed move never causes the application to report success.
- `AtomicMoveNotSupportedException` is handled according to policy.
- Pre-existing target is properly replaced on the real provider.
- New readers never see partially written files.
- Readers holding open files behave as expected for the OS/provider.
- Post-replace permissions/ACLs adhere to policy.
- Symlink targets are handled per policy.
- Two writers cannot lose updates.
- Orphan temp files are safely cleaned up.

## 33. Crash and Process Restart Testing

Place fault injection at:

~~~text
after temp create
after partial write
after complete write
after force
before move
after move
after parent directory force
before cleanup
~~~

Run the writer in a child process, halt it at each boundary, and start a fresh recovery process. Verify:

- Target is always either the old or new valid version per commit protocol.
- Target never contains a prefix of the new version paired with a suffix of the old version.
- Unpublished candidates are never treated as current.
- When publication occurred, operation ID/generation identifies the outcome.
- Orphan temp files are never used as committed data.

Killing a process does not fully simulate power loss because the OS page cache may still flush. Testing power-loss durability requires fault injection at the filesystem/block-device layer or a storage test platform.

## 34. Testing on Deployment Filesystems

Atomic move, force, opening directories, and file sharing can behave differently across:

- Linux local filesystems.
- Windows NTFS.
- macOS filesystems.
- Docker bind/named volumes.
- Kubernetes CSI block volumes.
- NFS or SMB.
- Network/cloud filesystems.

Testing in a local temp directory proves only the test provider's behavior. For production, build an integration suite running on the exact volume/driver type and mount options. Document explicitly which providers support atomic replacement of existing targets.

## 35. Observing Replacement Operations

Structured logs should capture:

| Field | Meaning |
|---|---|
| `operationId` | Stable ID of the replace attempt |
| `targetId` | Logical name/path ID with sensitive details redacted |
| `tempId` | Temp file ID |
| `phase` | `CREATE`, `WRITE`, `VERIFY`, `FORCE`, `PUBLISH`, `DIRECTORY_FORCE`, `CLEANUP` |
| `oldGeneration` | Previous version |
| `newGeneration` | Candidate version |
| `expectedBytes` | Expected byte count |
| `actualBytes` | Actual bytes written/read |
| `checksum` | Candidate digest |
| `atomicMoveSupported` | Provider capability result |
| `commitState` | `NOT_PUBLISHED`, `PUBLISHED`, `UNKNOWN` |
| `duration` | Duration of each phase |

Useful metrics:

- `file_replace_attempts_total`.
- `file_replace_failures_total` by phase.
- `file_replace_force_duration`.
- `file_replace_publish_duration`.
- `file_replace_atomic_unsupported_total`.
- `file_replace_orphan_temp_count`.
- `file_replace_bytes_written`.

Never place full paths, payloads, or secrets in metric labels. Restrict access to log paths.

## 36. Common Pitfalls

- **Writing directly to target:** crashes can destroy the old copy. Write temp then publish.
- **Creating temp in `/tmp`:** may cross filesystems. Create a sibling temp file.
- **Calling `write` once:** `FileChannel` can perform partial writes. Loop until the buffer empties.
- **Skipping temp force:** moves can publish bytes that have not met durability policy.
- **Assuming `ATOMIC_MOVE` replaces targets on every provider:** behavior for existing targets is provider-dependent. Test semantics.
- **Falling back to copy while claiming atomic:** readers may see intermediate states. Fail closed or document a different contract.
- **Deleting target then moving temp:** leaves a gap and risks losing the old file.
- **Thinking atomic move solves multi-writer races:** lost updates still happen. Use locks/version checks.
- **Replacing multiple files individually:** crashes can yield mixed generations. Use immutable generations and one manifest pointer.
- **Forgetting metadata/permissions:** new files may become unreadable or expose data.
- **Deleting all `.tmp` files:** may delete another transaction's candidate. Clean up by ownership and state.
- **Assuming `force` guarantees power-loss safety on all backends:** semantics depend on provider and storage stack.
- **Using shutdown hooks to finish replacement:** hooks may not run. Commits must be self-sustaining.

## 37. Recommended Implementation Workflow

A file-replacing repository method should:

1. Accept a controlled target path and stable operation ID.
2. Verify parent directory and store ownership.
3. Acquire a writer lock or verify base generation.
4. Serialize the candidate into a uniquely named sibling temp file.
5. Write all bytes via a loop handling partial writes.
6. Compute/verify byte count, format, and checksum.
7. Force the temp file per durability policy.
8. Close the temp channel.
9. Publish via atomic move if the provider supports the required semantics.
10. Force the parent directory when supported by the platform and required by the contract.
11. Verify the commit point if the publication outcome is uncertain.
12. Record success/operation result.
13. Clean up orphan temp files according to transaction ownership.
14. Release the writer lock once the state is determined.

For multi-file state, write an immutable generation and publish a single manifest/`CURRENT` pointer. Readers pin the generation before reading; GC deletes old generations only when zero references remain.

## Conclusion

Safe replacement protects existing files by preparing new content in a sibling temporary file, writing and verifying it completely, forcing per the durability policy, and only then publishing. Atomic moves prevent new readers from seeing partially written data where supported by the filesystem/provider, yet they do not by themselves guarantee power-loss durability, resolve lost updates, or replace multi-file transactions. Java NIO has caveats around replacing existing targets and forcing directories; test on the target provider, OS, container volume, and storage driver. When atomic replacement is unsupported, never silently fall back while still claiming atomicity. For multi-artifact data, use immutable generations and a single manifest pointer as the commit point. On errors or crashes, preserve old files, verify commit state, and clean up temp files by ownership rather than guessing from names or timestamps.
