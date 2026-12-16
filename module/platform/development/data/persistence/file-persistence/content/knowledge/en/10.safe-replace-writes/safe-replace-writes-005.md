# Using Atomic Move Requests and Checking Support

When saving a critical file, overwriting a file currently in use directly can leave partially written contents if the process stops mid-way. A common way to reduce this risk is to write the new version to a temporary file, complete and validate the data, and then move the temporary file to the official name using `Files.move(...)` with the `StandardCopyOption.ATOMIC_MOVE` option.

An atomic move request helps readers observe the filename change as an indivisible operation, if the filesystem provider supports it. However, the API does not guarantee all filesystems support it; Java also has no portable method like `supportsAtomicMove(path)` to query beforehand. Applications must handle `AtomicMoveNotSupportedException`, define a policy when unsupported, and test on the exact deployment filesystem.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, safe replacement is part of a durable write workflow using `Path`, `Files`, and `FileChannel`. Three requirements must be clearly distinguished: atomicity of the name publication operation, durability of bytes after a failure, and coordination among multiple writers. `ATOMIC_MOVE` addresses part of the first requirement; it does not automatically solve the other two.

## 1. Why is atomic replacement needed?

Suppose the application has `state.json` containing a valid state. When updating, the application opens that file directly in truncate mode and writes the new contents:

```text
state.json before write:   { "version": 10, "status": "ready" }
state.json mid-write:      { "version": 11,
```

If the process stops mid-write, the primary file may only contain partial contents. The next startup cannot parse either the old or the new state.

A safer replacement workflow separates data preparation from publication:

```text
1. Create temporary file next to state.json
2. Write entire new version to temporary file
3. Flush/force per durability requirements
4. Validate temporary data if needed
5. Move temporary file to state.json with ATOMIC_MOVE
6. Clean up temporary file if workflow fails
```

Before the publication step, the old `state.json` remains the referenced version. When the atomic move is supported and succeeds, the official name switches to the new version at the boundary of the operation. Unpublished temporary files can be identified and cleaned up during recovery.

## 2. `Files.move` and `ATOMIC_MOVE`

Java NIO provides:

```java
Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
```

Where:

- `source` is the path to the prepared file.
- `target` is the official name readers will use.
- `ATOMIC_MOVE` requests that the provider perform the move as an atomic operation.

If the provider cannot perform an atomic move, the operation may throw `AtomicMoveNotSupportedException`. This exception must be handled explicitly so the application knows the atomicity requirement was not met.

When `ATOMIC_MOVE` is specified, the Java specification states that other options are ignored. If `target` already exists, whether it is replaced or fails is implementation-dependent. Therefore, passing `REPLACE_EXISTING` in addition does not create a portable guarantee that an existing target file is always replaced atomically. You must test the specific provider's behavior and design a policy for when the target already exists.

Do not use `Files.copy(...)` and then delete the source to simulate an atomic move. Copying can make `target` appear while the new contents are only partially written; deleting `source` afterward is also a separate operation.

## 3. Creating the temporary file in the same directory as the target

To increase the likelihood that source and target are on the same filesystem, create the temporary file in `target`'s parent directory. For example:

```text
data/
  state.json
  state.json.8f3a.tmp
```

If the temporary file is created in an OS temporary directory, that directory may reside on a different volume or filesystem. In that case, the move operation might not support atomicity or might not succeed.

Creating the temporary file with `Files.createTempFile(parent, prefix, suffix)` makes temp name collisions unlikely. The temporary file should be placed in an application-controlled directory with appropriate permissions.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path createSiblingTemp(Path target) throws IOException {
    if (target == null || !target.isAbsolute()) {
        throw new IllegalArgumentException("target must be an absolute path");
    }
    Path absoluteTarget = target.normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target has no parent directory: " + target);
    }

    Files.createDirectories(parent);
    String fileName = absoluteTarget.getFileName().toString();
    String prefix = fileName + ".";
    if (prefix.length() < 3) {
        prefix = "tmp-" + prefix;
    }
    return Files.createTempFile(parent, prefix, ".tmp");
}
```

This example illustrates creating a temporary file in the same directory. In an application with a stable storage root, `target` should be constructed from the configured root; do not let `toAbsolutePath()` silently decide where to store data based on the working directory.

Being in the same directory avoids crossing filesystems in many common deployments, but it is not ironclad proof that the provider will support atomic move. The final outcome still has to be handled through the actual move operation.

## 4. Writing temporary data and synchronization requirements

The temporary file must be completely written before publication. With `FileChannel`, loop until the buffer is fully written, then call `force(true)` if durability requirements demand asking the OS to synchronize both file contents and metadata.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path temp, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Temporary file write made no progress");
            }
        }
        channel.force(true);
    }
}
```

`force(true)` requests synchronizing file contents and metadata according to the capabilities of the OS and device. It does not automatically synchronize the directory entry containing the filename. Some systems require directory synchronization after a rename to improve the likelihood of retaining namespace changes across a power loss; Java does not provide a portable way to force a directory across all platforms.

Closing the channel after forcing releases resources. Simply closing a stream or channel does not equate to a guarantee that data has been durably written to the device.

## 5. Example of replacing with ATOMIC_MOVE

The following example prepares a temporary file next to `target`, writes all bytes, forces the file, and then requests an atomic move:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    static void replace(Path target, byte[] content) throws IOException {
        if (target == null || !target.isAbsolute()) {
            throw new IllegalArgumentException("target must be an absolute path");
        }
        Path absoluteTarget = target.normalize();
        Path parent = absoluteTarget.getParent();
        if (parent == null) {
            throw new IOException("Target has no parent directory: " + target);
        }

        Files.createDirectories(parent);
        String prefix = absoluteTarget.getFileName().toString() + ".";
        if (prefix.length() < 3) {
            prefix = "tmp-" + prefix;
        }
        Path temp = Files.createTempFile(parent, prefix, ".tmp");
        boolean moved = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    int count = channel.write(buffer);
                    if (count == 0) {
                        throw new IOException("Temporary file write made no progress");
                    }
                }
                channel.force(true);
            }

            try {
                Files.move(
                        temp,
                        absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
                moved = true;
            } catch (AtomicMoveNotSupportedException exception) {
                throw new IOException(
                        "Filesystem does not support atomic move for target: " + absoluteTarget,
                        exception);
            }
        } finally {
            if (!moved) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
```

The example uses `REPLACE_EXISTING` to express the intent to replace the old file, but per the specification, when `ATOMIC_MOVE` is used, other options are ignored. Therefore, if `target` already exists, the code must be tested on the target provider and operating system; do not deduce that every provider will replace `target` the same way. If the provider does not replace an existing target appropriately, choose a different publication protocol.

The method above intentionally does not fall back to a regular move when atomic move is unsupported. If the application requires readers never to see a partially written file, using a non-atomic move can break that contract. The temporary file is cleaned up in `finally`; the old target is not deleted beforehand to retry.

In real applications, avoid calling `toAbsolutePath()` directly if `target` could be a relative path from unvalidated configuration. Pass an absolute target constructed from the storage root.

## 6. Can support be checked beforehand?

Java NIO does not have a standard method such as:

```java
// This portable API does not exist:
// boolean supported = Files.supportsAtomicMove(path);
```

`FileStore` can provide information about the filesystem and attribute views, but there is no portable capability flag to assert that a specific pair of paths will support `ATOMIC_MOVE` under all conditions.

Three levels of checking are commonly considered:

1. **Checking configuration and placement:** ensure the temporary file is created in the same directory as `target`, the directory is writable, and the storage root matches expectations. This increases the chance of success but does not prove atomic move is supported.
2. **Probing in the target directory:** create two unique temporary names in the same directory, attempt `Files.move(source, target, ATOMIC_MOVE)`, then clean up the probe files. Probing shows whether the provider performs that specific operation at the time of the check; it does not guarantee replacing an existing target or that all future moves will succeed.
3. **Attempting the actual publication operation:** this is where the application must catch `AtomicMoveNotSupportedException` and decide whether to proceed or report an error. This is the most meaningful check for the real operation.

Do not check by moving a real data file and then moving it back. Probing can cause unwanted side effects if another process is accessing it, or if the reverse move fails. If startup probing is needed, use unique names in an application-owned directory and never touch the real target.

## 7. Probing atomic move in an application-managed directory

The example below attempts moving a probe file to another probe name in the same directory. It does not test semantics when the target already exists:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static boolean probeAtomicMove(Path directory) throws IOException {
    Files.createDirectories(directory);
    Path source = Files.createTempFile(directory, "atomic-probe-", ".src");
    Path target = directory.resolve(source.getFileName() + ".moved");

    try {
        try {
            Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
            return true;
        } catch (AtomicMoveNotSupportedException exception) {
            return false;
        }
    } finally {
        Files.deleteIfExists(source);
        Files.deleteIfExists(target);
    }
}
```

The probe must run in an application-owned temporary directory, not use fixed names, and not run against a target holding real data. A `true` result only confirms that specific probe operation succeeded. It is not a permanent commitment: filesystems can be remounted, directories can cross volumes, and providers or access conditions can change.

If the requirement is to replace an existing target, probe separately on a pair of probe files with the same target-exists state and exact option set, or better yet, run integration tests on the real provider. Even so, the actual operation must still handle errors.

## 8. Scope and limitations of atomic move

`ATOMIC_MOVE` applies to a single move operation. It does not create a transaction across multiple files and does not resolve all concurrent modifications.

| Scenario | What can be concluded |
|---|---|
| Temp file and target in the same directory | Usually avoids cross-filesystem issues; actual move still must be attempted |
| Source and target on two filesystems | Atomic move usually cannot be performed; provider may throw `AtomicMoveNotSupportedException` |
| Target does not yet exist | Can atomically publish source if provider supports it |
| Target already exists | Replacement behavior is provider-dependent when using `ATOMIC_MOVE`; no portable guarantee from `REPLACE_EXISTING` |
| Two writers replace the same target concurrently | Atomic move does not prevent the later writer from overwriting the earlier writer's result |
| Updating payload and sidecar | Two separate moves do not form a joint transaction |
| Power loss right after move | Atomicity does not mean the namespace entry is durable across power loss |
| Reader already opened the old file | Open handle may continue referencing old object depending on OS; new readers resolve the current name |

If replacing an existing target more portably is required, consider an immutable-version design with unique generation names, updating a manifest or pointer according to a verified protocol. The pointer itself also needs safe publication; if the provider does not support atomic move, you may need a journal, two checksummed slots, or another storage engine.

## 9. Atomicity differs from durability

These two concepts are often confused:

- **Atomicity:** readers do not observe a split namespace operation. With a supported atomic move, the rename can be seen as occurring at a single boundary.
- **Durability:** after the application confirms write success, the data and namespace change survive an OS crash or power loss per the required guarantee level.

A workflow can perform an atomic move without having forced the temporary file's contents. In that case, the new name may be published while bytes are not yet synchronized as required. Conversely, forcing the temporary file before moving does not automatically guarantee the new directory entry will survive a power loss.

For high durability requirements, the general sequence is usually:

1. Write the entire temporary file.
2. Call `FileChannel.force(true)` on the temporary file.
3. Perform atomic move to publish.
4. Synchronize directory metadata if supported by the platform and required by durability guarantees.

Java has no portable API to force a directory across all operating systems. Some systems allow opening a directory as a channel and calling `force`, but this is not portable and may fail on Windows or other providers. Document the actual guarantees of the deployment platform and run appropriate failure tests.

## 10. Coordinating multiple writers

Suppose two processes concurrently generate new contents for `state.json`:

```text
Writer A: creates state-A.tmp, writes version A
Writer B: creates state-B.tmp, writes version B
Writer A: atomic move -> state.json
Writer B: atomic move -> state.json
```

Each move may be atomic, but the final result depends on which writer publishes last. `ATOMIC_MOVE` is not compare-and-swap and does not prevent lost updates.

If multiple writers can update the same data, a coordination protocol is required:

- Inter-process locking via `FileLock` requiring all writers to follow the same protocol.
- A single-writer service receiving all write requests.
- Checking the base generation/version before publishing to detect conflicts.
- Using unique generation names and a commit manifest with clear rules.

The lock must span reading the base version, creating the new version, and publishing if those steps form one logical update. Locking only the move operation can still allow two writers to base their work on the same stale state.

## 11. Leftover temporary files after a crash

If the application stops before the move, `.tmp` files may remain. On startup, the application can scan temporary files in its managed directory, but it must not blindly delete all files with a `.tmp` suffix.

A safe cleanup rule needs to:

1. Use a distinct prefix or directory to identify temporary files created by the application.
2. Check whether the file belongs to an active writer, using locks or session metadata.
3. Verify the official target is still valid before discarding the temporary file.
4. Keep or quarantine recoverable temporary files if referenced by a journal/manifest.
5. Delete only when certain the file does not belong to an ongoing transaction.

A temporary file may have been completely written but not yet published; or it may contain only partial data. If the format includes checksums and generations, inspect them before deciding whether to recover or delete.

## 12. Permissions and metadata of the file after replacement

Replacing a file with a temporary file typically changes the underlying file object behind that name. Consequently, attributes tied to the old file are not necessarily preserved automatically:

- POSIX permissions or ACLs.
- Owner/group.
- Extended attributes.
- Creation/modification timestamps.
- File identity or file key.

If the application needs to preserve permissions, set appropriate permissions on the temporary file before publication, or use platform-appropriate attribute APIs. Do not assume a rename automatically copies all metadata from the old target to the new source.

The parent directory also needs permissions allowing temporary file creation and renaming. A successful temporary file write does not prove the move operation will succeed if directory permissions or target state differ.

## 13. Testing atomic move capability

Tests must run on the exact deployment filesystem and environment, because a test on a development machine does not prove the behavior of a production volume.

Cases to test:

1. Moving a temporary file to a new name in the same directory with `ATOMIC_MOVE`.
2. Moving between two directories on the same filesystem.
3. Testing source/target on two different filesystems if the architecture includes that case.
4. Replacing an existing target and recording actual provider behavior.
5. Target directory without write permissions or target opened under a restrictive sharing mode.
6. Temporary file missing, deleted, or modified before move.
7. Two concurrent writers publishing two generations.
8. Process stops after writing temp, after force, and after move.
9. Restarting and cleaning up leftover temporary files.
10. Checking permissions/ACLs of the target after replacement.
11. Verifying checksum and generation after each publication.

If requirements include power loss, test on the target device and filesystem with appropriate synchronization procedures. Killing a Java process does not fully simulate OS caches, storage controllers, or power loss.

## 14. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Assuming all filesystems support `ATOMIC_MOVE` | Fails when deployed on a different provider | Catch `AtomicMoveNotSupportedException` and define an explicit policy |
| Creating temp in OS temp directory and moving to data volume | Source/target on different filesystems | Create temp in `target`'s parent directory |
| Using `REPLACE_EXISTING` thinking it always takes effect with `ATOMIC_MOVE` | Existing-target behavior is provider-dependent | Test the provider and choose an appropriate protocol |
| Falling back to regular move silently | May expose a partially written target to readers | Fail closed or use another protocol with clear guarantees |
| Copying then deleting source to simulate atomic move | Multiple intermediate states may be exposed | Use `ATOMIC_MOVE` or a dedicated commit protocol |
| Treating atomic move as equivalent to fsync | New name may not be durable across power loss | Force the file and handle directory durability per platform |
| Assuming atomic move prevents two writers from overwriting each other | Later writer can still win | Use locks, generations, or single-writer |
| Failing to clean up temp files after errors | Debris accumulates or causes confusion during recovery | Use identifiable names and a recovery process |
| Failing to preserve permissions/ACLs on replacement | New file has different permissions from old file | Set metadata on temp before publishing |

## 15. Implementation checklist

- [ ] Create the temporary file in `target`'s parent directory.
- [ ] Use a unique temp name and only inside an application-managed directory.
- [ ] Write full contents, handle partial writes, and verify data before publishing.
- [ ] Call `force(true)` if durability requires synchronizing file contents/metadata.
- [ ] Use `Files.move(..., ATOMIC_MOVE)` for the publication operation.
- [ ] Catch `AtomicMoveNotSupportedException` and explicitly decide whether to fail or use an alternative protocol.
- [ ] Do not assume `REPLACE_EXISTING` is guaranteed when combined with `ATOMIC_MOVE`.
- [ ] Test existing target on the real provider and operating system.
- [ ] Do not fall back to regular move if the contract requires atomicity without warnings/alternative design.
- [ ] Distinguish atomicity, durability, and concurrency control.
- [ ] Preserve required permissions/ACLs/metadata on the new file.
- [ ] Design temporary file cleanup and crash recovery.
- [ ] Test multiple writers and stop points mid-workflow.

## 16. Self-check

1. What does `ATOMIC_MOVE` request the provider to guarantee for a move operation?
2. When unsupported, which exception does Java throw?
3. Why does creating the temporary file in the same directory as `target` increase the chance of atomic move succeeding?
4. Is there a portable API to query `supportsAtomicMove` beforehand? If not, how should an application verify it?
5. When `ATOMIC_MOVE` is used, does `REPLACE_EXISTING` guarantee an existing target is always replaced?
6. Why do `FileChannel.force(true)` and `ATOMIC_MOVE` solve two different problems?
7. Why does atomic move not prevent two writers from losing each other's updates?
8. After replacement, which metadata of the old file may not be preserved?

`ATOMIC_MOVE` is an important requirement when publishing a new file version, but it is only meaningful when the provider actually supports it and the application handles exceptions properly. Creating a temporary file in the same directory, writing and forcing contents, attempting the real move, and verifying existing-target behavior on the deployment filesystem are necessary steps. When atomicity cannot be satisfied, the application must use a different recoverable commit protocol or reject the operation; it should never silently downgrade data guarantees.
