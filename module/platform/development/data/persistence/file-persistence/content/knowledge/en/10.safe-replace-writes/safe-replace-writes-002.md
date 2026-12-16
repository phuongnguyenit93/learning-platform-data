# Designing New-Version Writes to a Temporary File in the Same Storage Area

When updating a file containing critical data, overwriting the target file directly can leave incomplete contents if the application stops mid-way, runs out of space, or encounters an I/O error. Readers may see part of the old data overwritten and part of the new data incomplete. For snapshots, configurations, manifests, or state files, this situation can prevent the application from starting or make it unclear where to recover from.

A common pattern for safe replacement is to **write the new version to a temporary file in the same directory as the target file**, complete and synchronize its contents, validate the data, and then publish the new version via an atomic rename/move operation if the filesystem supports it. The old file remains the referenced version while the new version is being prepared. When publication succeeds, the target name switches to the new version according to the provider's atomicity capabilities.

In Java, `Path` and `Files` manage file locations and operations; `FileChannel.force()` requests synchronization of file changes; `Files.createTempFile()` creates temporary files; and `Files.move()` with `ATOMIC_MOVE` requests an atomic move. These APIs help construct the workflow, but they do not eliminate the distinction between atomicity and durability, nor do they guarantee every filesystem behaves the same way. This lesson explains the sequence of operations, Java examples, platform limitations, and testing strategies.

## 1. Why write to a temporary file?

Suppose `state.json` currently holds valid state. The application needs to write a larger new state. If it opens the file directly with `TRUNCATE_EXISTING`, the old contents are truncated immediately upon opening. If the process stops after writing only part of the data, `state.json` may contain only incomplete JSON.

The temporary file workflow separates creating the new version from the moment of publication:

1. The target file retains its old contents.
2. The application creates a separate temporary file in the same directory.
3. All new bytes are written to the temporary file.
4. Application buffers are flushed, file synchronization is requested, and contents are validated.
5. The temporary file is moved to the target name using an atomic operation if supported by the provider.
6. The temporary file is cleaned up if the process fails before publication.

<escape>```text
                 state.json (old version)
                         |
                         | still used during preparation
                         |
   create .state-xyz.tmp |
              |          |
              v          |
      +-----------------------+
      | Write full new version|
      +-----------------------+
              |
              v
      +-----------------------+
      | force + validate      |
      +-----------------------+
              |
              v
      +-----------------------+
      | Atomic move           |
      +-----------------------+
              |
              v
       state.json (new version)
```</escape>

If an error occurs before the publication step, the old version remains at the target name; the temporary file can be cleaned up or retained for investigation. If publication succeeds, the target name points to the new version according to the semantics of the move operation. This approach reduces the risk of readers opening a partially written file.

## 2. The temporary file must reside in the same storage area

The temporary file should be created in the parent directory of the target file:

```java
Path target = Path.of("data", "state.json").toAbsolutePath().normalize();
Path parent = target.getParent();
Files.createDirectories(parent);
Path temp = Files.createTempFile(parent, ".state-", ".tmp");
```

Creating the temporary file in the same directory usually places both paths on the same filesystem or same `FileStore`, giving the provider the opportunity to perform an atomic rename. If you create the file in the OS default temporary directory and then move it to another volume, the operation may fail with a cross-filesystem error or require a non-atomic copy/delete workflow.

"Same directory" is a practical rule that is easy to control. Merely having the same drive letter on Windows or the same root path is not enough to prove two files belong to the same mount/volume. If the application uses linked directories, mount points, or network filesystems, verify the behavior on the exact deployment provider.

The temporary file needs a distinct, collision-resistant name that cannot be easily guessed. `Files.createTempFile` creates a new file and returns the created path; do not build a timestamp string yourself and open with `CREATE`, as two processes could pick the same name.

## 3. Operation order and states

A replacement workflow should have clearly identifiable states:

| State | Completed work | Target file |
|---|---|---|
| `OLD_PUBLISHED` | Old version is published | Contains old version |
| `TEMP_CREATED` | Temporary file has been created | Still contains old version |
| `TEMP_WRITTEN` | New bytes have been fully written to temp file | Still contains old version |
| `TEMP_FORCED` | Synchronization of temp file contents and metadata requested | Still contains old version |
| `TEMP_VALIDATED` | Structure/checksum checked or re-read verified | Still contains old version |
| `PUBLISHED` | Move succeeded | Target name published for new version |
| `CLEANED` | Temporary file no longer exists under temp name | New version at target name |

Dividing into states helps determine what to do when a step fails. For instance, a failure while writing or validating the temporary file must not cause the application to report that saving succeeded. Errors at the move step must be handled according to publication policy; if the move does not succeed, do not assume the target file changed.

Do not delete the target file before moving. If you delete the old version and then rename the temporary file, there is a window with no target file at all; a failure during that window loses both the old and new versions at the canonical name.

## 4. Writing all data to the temporary file

When using `FileChannel`, a single `write` call may write fewer bytes than remain in the `ByteBuffer`. You must loop until the buffer is completely consumed:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(Path temp, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

This snippet assumes `temp` was previously created with `Files.createTempFile`. Because the file already exists, it only needs to be opened with `WRITE` and `TRUNCATE_EXISTING`. The loop ensures partial writes are handled; making zero progress is treated as an error rather than looping indefinitely.

If using `BufferedOutputStream`, `BufferedWriter`, or a streaming codec, call `flush()` before requesting file synchronization. `flush()` pushes data remaining in the application buffer down to the underlying stream. It does not mean data has been durably written to the device.

Do not use `Files.write(target, bytes)` to write directly to the target file if the goal is to keep the old version until the new version is complete. Write the bytes to a temporary path first, then publish.

## 5. Synchronizing temporary file contents with `force`

After writing all bytes, the application can call `FileChannel.force(true)`:

```java
try (FileChannel channel = FileChannel.open(
        temp,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(content);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("Write made no progress");
        }
    }

    channel.force(true);
}
```

`force(true)` requests synchronizing changes to the file's contents and metadata to the storage device per Java's contract. `force(false)` focuses on contents; metadata not required for reading the contents back might not be synchronized. For a new file about to be published, `true` is usually the clearer choice because the file's size and metadata are also involved when reading it back.

`force` must be called after all application buffers have been flushed and after all bytes to be written have been transferred to the channel. Calling `force` before flushing a `BufferedOutputStream` will not synchronize bytes still sitting in that buffer.

Java guarantees the synchronization level of `force` according to the API contract on local storage devices; for non-local devices, the same guarantee does not hold. Actual durability also depends on whether the operating system, filesystem, controller, and device properly execute flush commands. Do not interpret `force` as an absolute guarantee against all hardware failures.

## 6. Validating the new version before publishing

After writing and synchronizing, the temporary file can be verified before replacing the old version. Validation steps depend on the format:

- Check minimum/maximum size.
- Read header, magic bytes, and `formatVersion`.
- Check length-prefix and record counts.
- Compute checksum or hash over the exact defined byte range.
- Decode again with the codec and check business invariants.
- Compare sequence or revision against the state the update intends to replace.

For example, if the application writes a JSON snapshot, it can re-read the temporary file with a parser and verify `formatVersion`, sequence, and required fields. For a binary file, it can read the header, verify the checksum, and then attempt to decode. This check does not replace `force`; it verifies logical contents before publication.

If validation fails, keep the old target file and do not move the temporary file to the canonical name. You may delete the temporary file or move it to a quarantine area per investigation policy, but never allow a faulty file to appear under the name the application considers the current state.

## 7. Publishing with `ATOMIC_MOVE`

After the temporary file is fully written, synchronized, and validated, the application can use:

```java
Files.move(
        temp,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
```

`ATOMIC_MOVE` requests that the move operation be performed atomically per the provider's contract. If the provider does not support it, Java may throw `AtomicMoveNotSupportedException`. When atomic publication is mandatory, treat this error as a storage failure and preserve the old version; do not automatically fall back to copy-then-delete and still report success as though atomicity held.

There is an important detail in the `Files.move` contract: when `ATOMIC_MOVE` is present, other options are ignored. If the target file already exists, whether it is replaced or fails is implementation-dependent behavior. Therefore, combining `ATOMIC_MOVE` with `REPLACE_EXISTING` does not create a portable atomic-replace guarantee across all providers. Test on the exact target operating system and filesystem, or design a manifest/generation publication mechanism if stricter cross-platform guarantees are required.

Do not silently catch `AtomicMoveNotSupportedException` and call `Files.move` without `ATOMIC_MOVE` if the business requirement is that readers must only see either the complete old version or the complete new version. A regular move may be implemented as multiple operations or lack the same visibility guarantees.

## 8. Example of a safe replacement workflow

The following example illustrates creating a temporary file in the same directory, writing all bytes, calling `force(true)`, and requesting an atomic move:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceAtomically(Path target, byte[] content)
        throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    String prefix = "." + absolute.getFileName() + "-";
    Path temp = Files.createTempFile(parent, prefix, ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        // You can re-read and verify temp here before publishing.
        try {
            Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE);
            published = true;
        } catch (AtomicMoveNotSupportedException error) {
            throw new IOException(
                    "Atomic replacement is not supported by this file store",
                    error);
        }
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

The code intentionally does not add `REPLACE_EXISTING` to the move call. Per the Java contract, when `ATOMIC_MOVE` is specified, other options are ignored and behavior when the target already exists is provider-dependent. If the application must replace an existing target, you must verify the specific provider supports that behavior; otherwise, choose a different publication protocol.

In production, the `finally` block needs to be designed so cleanup errors do not mask the primary error. You can catch the primary error, attempt `deleteIfExists`, attach any cleanup error using `addSuppressed`, and rethrow the primary error. You must also decide how to handle temporary files if the process is killed or the machine loses power, as `finally` will not run in those scenarios.

The example assumes `content` has already been encoded and bounds-checked before calling. For large payloads, use a streaming writer so you do not hold the entire contents in a single `byte[]`, while still flushing and forcing in the proper order.

## 9. Atomicity differs from durability

These two concepts solve two different classes of problems:

| Concept | Question | Related mechanism |
|---|---|---|
| Atomicity | Can a reader see an intermediate state of the publication operation? | Atomic rename/move per provider |
| Durability | After reporting success, does the data survive a system failure? | Flush, `force`, directory metadata sync, and device capabilities |
| Consistency | Does the new version satisfy the schema and business invariants? | Validate, checksum, version, transaction protocol |
| Isolation | Can two writers overwrite or publish over each other? | Locks, compare-and-set, generation/manifest |

An atomic move can make someone opening the file by its target name see that name switch from the old version to the new version without observing a partially copied file. However, atomicity does not by itself guarantee the data is durable across a power loss.

Conversely, `force(true)` on the temporary file requests synchronizing file contents and metadata, but does not by itself make the rename atomic. A safe workflow usually requires both: write and force the new version first, then publish via an atomic move.

## 10. Directory metadata and cross-platform Java limitations

Creating a temporary file, renaming, or deleting a file all modify directory metadata. `FileChannel.force(true)` on a file synchronizes the contents and metadata of that file itself; it does not synchronize the directory entry containing the filename. After a power loss, some systems may require a directory sync operation to ensure the name change is durably stored.

Java NIO does not provide a portable, uniform API to `fsync` a directory across all operating systems. Some platforms allow opening a directory channel and forcing it in a platform-specific way; other platforms reject it or have different semantics. If durability after power loss must cover the new filename as well, identify the platform-specific mechanism and test on the exact filesystem.

Do not claim "100% durable" just because `force(true)` and `ATOMIC_MOVE` returned. The commitment level must explicitly state assumptions about the operating system, provider, filesystem, device, and controller.

## 11. Metadata and permissions of the new file

When replacing a file by creating a new file and moving it, the target file object after publication may carry the metadata of the temporary file. Do not assume the permissions, owner, group, ACL, timestamps, or extended attributes of the old file are automatically preserved.

If the application requires specific permissions:

1. Determine the desired permissions for the new file.
2. Set permissions on the temporary file before publication using an OS-appropriate API.
3. If ACLs or owner need to be preserved, read and apply them according to an explicit security policy.
4. Verify permissions after the move in the deployment environment.

Do not blindly copy all permissions from the old file if those permissions are outdated or overly broad. Permissions are a security policy and must be defined according to the data type and the account running the application.

## 12. Multiple writers and inter-process locking

An atomic move does not prevent two processes from writing the same file concurrently. Suppose both read revision 10. Process A creates a new version from revision 10 and publishes revision 11. Process B also creates a new version from revision 10 and publishes afterward. If B wins last, A's changes may be lost even though both moves were atomic.

Therefore, read-modify-write operations require a coordination mechanism:

- In-JVM locks if there is only one process with multiple threads.
- `FileLock` on a stable lock file if multiple processes follow the same protocol.
- Revision or generation checks to detect that the version changed since it was read.
- A dedicated single writer receiving requests via a queue if all updates should be serialized.

If using `FileLock`, lock a separate lock file with a stable name rather than locking the target file that will be replaced. When renaming the target file, the old handle or inode may no longer represent the current name on some operating systems. A separate lock file avoids replacing the object used as the synchronization point.

The lock must span the entire transaction of reading the current state, computing the new version, and publishing. Locking only during the move does not prevent two writers from building new versions from the same stale state. `FileLock` may be advisory and has filesystem-dependent limits; all writers must adhere to the same protocol.

## 13. Concurrent reading during replacement

With a provider that supports atomic move, a reader opening the file by its target name before or after publication may receive either the old version or the new version. This is useful when readers only read snapshots and do not modify the file directly.

However, the behavior of already-open handles and the ability to replace an open file depend on the operating system. On some platforms, an open file can restrict move/delete operations; on other platforms, a reader holding an open handle can continue reading the old object while new opens receive the new version. Test on Windows, Linux, or the application's actual filesystem.

If a reader needs a consistent snapshot, open the file once and read through that same handle, or use a generation/manifest to identify the exact version to read. Do not read the header in one open and reopen the path to read the payload, because the file may have been replaced between the two opens.

## 14. Recovery and cleaning up orphaned temporary files

If the process is killed or the machine loses power, the `finally` block does not run. Temporary files may remain in the directory. On startup, the application may need to clean up old temporary files, but must follow strict rules:

- Use an application-specific prefix/suffix for temporary files.
- Scan only the designated storage directory, not the entire disk.
- Do not delete files recently created by an active writer.
- Use locks or process metadata to determine whether a file is still in use.
- Only clean up files exceeding a configured safe age threshold.
- Log cleanup counts and errors so operations can monitor them.

Do not treat a temporary file as a valid new version simply because it has a large size or a recent timestamp. Without a confirming manifest/commit marker, the temporary file may only be partially written. A simple rule is usually that only the file at the canonical name is considered published; orphaned temporary files are kept for investigation or deleted after verifying no writer is still using them.

If the new version needs to be recovered after a move completed before the process could record confirmation state, the application can inspect the target name, version, sequence, and checksum at startup. The protocol should clearly define the source of truth: the target name, a manifest, a journal, or a generation. Do not automatically pick the latest temporary file by timestamp without a commit rule.

## 15. Keeping version history when rollback is needed

Writing to a temporary file and replacing the target typically keeps only the new version at the canonical name. If rollback or keeping multiple snapshots is required, use immutable generation names and a small manifest pointing to the current version:

```text
store/
├── snapshots/
│   ├── state-000120.dat
│   ├── state-000121.dat
│   └── state-000122.dat
└── CURRENT
```

The application writes the new snapshot to an unused generation name, forces and validates it, then writes `CURRENT.tmp` pointing to the new generation and publishes `CURRENT` using the safe replacement workflow. While the old manifest remains, readers continue using the old generation. Once the new manifest is published, new readers switch to the new generation.

This design requires rules for retaining old snapshots, cleaning up unreferenced generations, and recovering if the manifest fails. It is suitable when rollback or long-lived readers are needed. For a small configuration file that only needs the current version, managing multiple generations may be overly complex.

## 16. Creating temporary files safely and avoiding path traversal

Target paths should be controlled by the application. Do not concatenate user-provided filenames directly into the storage directory without validation. Normalize the path and verify it stays within the expected root:

```java
Path root = configuredRoot.toAbsolutePath().normalize();
Path target = root.resolve(userProvidedName).normalize();

if (!target.startsWith(root)) {
    throw new SecurityException("Target is outside the storage root");
}
```

This check blocks simple `../` sequences, but does not solve all attacks via symbolic links or concurrent directory modifications. If the storage directory can be modified by other users, control directory permissions, restrict symbolic links, and use appropriate platform-specific measures.

Creating temporary files with `Files.createTempFile(parent, prefix, suffix)` helps avoid name collisions and unsafe check-then-create operations. Do not create temporary files in a directory controlled by untrusted users if they could replace or read temporary contents before publication.

## 17. Testing each failure point

A replacement write workflow must be tested for both success and failure. Failures can be injected at each stage to verify the target file and temporary file are in expected states.

| Simulated failure point | Result to verify |
|---|---|
| Cannot create directory or temp file | Old target file unchanged |
| Temp write fails mid-way | Old target file intact; temp file cleaned up or recorded |
| `force(true)` fails | New version is not published |
| Checksum/schema validation fails | Old target file intact |
| Provider does not support `ATOMIC_MOVE` | Clear error reported; no silent downgrade if atomicity is required |
| Move fails due to permissions or open file | Success not reported; old state preserved per provider |
| Temp file cleanup fails | Cleanup error recorded without masking primary error |
| Two concurrent writers | Lock/revision prevents lost updates |
| Reader opens before and after publication | Each reader reads a consistent version per protocol |
| Process stops before move | Target name still points to old version; temp file handled on startup |
| Stop after move | Restart identifies new version by version/sequence/checksum |

Killing a process is not equivalent to a power loss. The kernel can still flush data sitting in the page cache after the process stops. Testing durability against power loss requires an environment and methodology suited to the target hardware and filesystem.

## 18. Observability and operations

In production environments, record the following information for each replacement:

- Transaction ID or new generation.
- Normalized temporary filename and target filename, avoiding logging sensitive contents.
- Byte size and write duration.
- `force` duration and move duration.
- Checksum/schema validation result.
- Whether the provider supports atomic move.
- Cleanup failures and orphaned temporary file counts.

Do not log the entire payload if the data may contain sensitive information. Logs should suffice to trace a replacement without exposing data or secrets.

If `force` is frequently slow, you may need to review batch sizes, storage devices, or snapshot frequency. Do not omit `force` merely to reduce latency if the application promises durable data before returning success.

## 19. Implementation checklist

Before using a temporary-file write workflow, confirm:

- The temporary file is created in the same directory/storage area as the target.
- The temporary name is uniquely generated using a safe API.
- The old version is not truncated or deleted while preparing the new version.
- Writes loop until the entire buffer is consumed.
- Application buffers are flushed before synchronizing.
- `force(true)` is called when durability level requires it.
- Temporary contents are checked for schema, version, and checksum before publication.
- `ATOMIC_MOVE` is supported on the target provider and behavior when target exists is verified.
- Atomic move failures are not silently downgraded if atomicity is a mandatory requirement.
- Permissions, ACLs, and metadata of the new file are set per policy.
- Multiple writers are coordinated using locks or revision/generation checks.
- Readers use a consistent snapshot and do not reopen the path mid-read.
- Orphaned temporary files have safe cleanup rules.
- Directory sync requirements and platform durability limits have been evaluated.
- Error tests exist for every step and are tested on the deployment OS/filesystem.

Writing the new version to a temporary file in the same storage area creates a clear boundary between preparing data and publishing data. When the temporary file is fully written, synchronized, validated, and replaced via a provider-supported atomic operation, the application significantly reduces the risk of exposing incomplete contents. To protect data after a crash, you must still handle durability, directory metadata, concurrent writers, file permissions, and temporary file recovery separately; no single `move` call solves all of those issues.
