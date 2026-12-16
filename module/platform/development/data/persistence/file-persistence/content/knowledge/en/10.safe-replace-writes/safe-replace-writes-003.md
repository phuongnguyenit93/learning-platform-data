# Completing Content Writes and Checking Before Publishing

When updating a data file currently used by an application, writing directly to the target file can lose the previous valid version if the process stops mid-way. For example, the application opens `settings.json` in truncate mode, writes half of the JSON, and then encounters an error. On the next startup, the old configuration is no longer there to read, while the new configuration is still incomplete.

A safer design is to separate creating the new data from publishing that data. The application writes to a temporary file, completes and synchronizes its contents, validates the written data, and only then replaces the filename in use. This workflow is commonly called **safe replace** or **write-then-publish**.

In the Java durable file persistence module, this workflow combines `Path`, `Files`, `FileChannel`, `ByteBuffer`, checksums, `force`, and an atomic move operation. The goal is for readers to see a validated version of the data while preserving recoverability if preparation fails.

## 1. Separating data preparation from data publication

Suppose the application has `data/settings.json` containing a valid configuration. When updating, do not open this file directly with `TRUNCATE_EXISTING`. Instead, follow these stages:

1. **Prepare:** build the new data representation and verify business conditions before writing.
2. **Stage:** create a separate temporary file, preferably in the same directory as the target file, and write all new bytes to it.
3. **Flush:** call `FileChannel.force(true)` if durability requirements require asking the operating system to synchronize the file's contents and metadata.
4. **Validate:** close the write channel, reopen the temporary file, and verify size, checksum, format syntax, and business invariants.
5. **Publish:** replace the target file with an atomic move operation if supported by the provider.
6. **Reconcile:** handle leftover temporary files, ambiguous post-crash states, and old-version cleanup per policy.

```mermaid
flowchart TD
    A[Start update] --> B[Prepare and serialize data]
    B --> C[Create temp file next to target file]
    C --> D[Write all bytes]
    D --> E[force and close channel]
    E --> F[Re-read and validate temp file]
    F --> G{Data valid?}
    G -- No --> H[Keep target file, clean up or quarantine temp file]
    G -- Yes --> I[Atomic move to target name]
    I --> J{Publish succeeded?}
    J -- No --> K[Report error, keep old version, and handle temp state]
    J -- Yes --> L[New version published]
```

The key point is that the target filename is only changed after the new data has been fully written and validated. The temporary file holds unpublished state; the target file is the name readers use to find the current version.

## 2. Why direct writes easily lose data

Suppose the old file contains 10 KB. The application opens the file with `CREATE`, `TRUNCATE_EXISTING`, `WRITE`, resetting the file size to 0 and starting to write the new contents. If only 4 KB are written before running out of disk space or the process stops, the target file is left with 4 KB of incomplete new data. The old version was erased right from the start.

| Failure time | Direct write to target | Write to temp file then publish |
|---|---|---|
| Before writing bytes | Target file may already be truncated | Old target file still remains |
| Mid-write | Target file contains partial new contents | Old target file remains; temp file may be incomplete |
| After write completes but data not validated | New contents already at target name despite possible format errors | Temp file not yet published |
| Data validation fails | Old version may be lost | Can discard temp file and keep using old version |
| Publish succeeds | Target name points to new data | Target name points to prepared new data |

Safe replace cannot fix corrupted source data on its own, but it creates a clear boundary between the version in use and the version under preparation.

## 3. Creating the temporary file in the same directory as the target

The temporary file should be in the same directory as the target file. This usually places both files on the same file store and increases the chance of renaming via an atomic rename operation. If you create the temporary file in the OS shared temporary directory, that directory may be on a different volume; when moving to the target directory, the provider might have to copy and delete, or reject `ATOMIC_MOVE`.

Java NIO can create a temporary file using `Files.createTempFile`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path createSiblingTempFile(Path target) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    String prefix = "." + absoluteTarget.getFileName() + ".";
    return Files.createTempFile(parent, prefix, ".pending");
}
```

`createTempFile` generates a unique name and creates the file immediately in the specified directory. A dot prefix helps keep the temporary file from being confused with primary data when listing the directory; the `.pending` extension helps recovery tools identify unpublished state.

Do not construct temporary names yourself using only a timestamp or an in-memory counter and assume that name does not exist. Use a new-file creation API to prevent two writers from accidentally using the same name. If the target directory can be modified by untrusted users, protect the directory and permissions; random names do not replace access control.

## 4. Writing all bytes to the temporary file

`FileChannel.write` may write fewer bytes than remain in the `ByteBuffer`. Therefore, loop until the buffer runs out of data. For regular files in blocking mode, if a call makes no progress while bytes remain in the buffer, fail with an error rather than looping infinitely.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer source) throws IOException {
    while (source.hasRemaining()) {
        int count = channel.write(source);
        if (count == 0) {
            throw new IOException("File write made no progress");
        }
    }
}
```

After the buffer has been fully written, call `force(true)` when needed to request the operating system to synchronize the file's contents and metadata:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTempAndForce(Path temporary, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writeFully(channel, ByteBuffer.wrap(content));
        channel.force(true);
    }
}
```

Closing the `FileChannel` before validating and moving releases the write handle. This is also important on platforms with stricter file-sharing rules, where an open file may not be allowed to be renamed or replaced.

`force(true)` requests synchronizing file contents and metadata through the operating system. It does not absolutely guarantee that every device, controller, or virtualization layer has saved the data to stable physical media; the final guarantee depends on the platform and hardware. It also does not automatically synchronize the metadata of the containing directory.

## 5. Validating the temporary file before publishing

Do not treat writing the full byte count as proof of valid data. Before publishing, reopen the temporary file and validate it against the format contract.

Validation layers may include:

- **Size:** does the file have the expected byte count or stay within allowed bounds?
- **Checksum or hash:** do the bytes read back match the prepared contents?
- **Format:** can the JSON, CSV, XML, or binary structure be parsed?
- **Version:** are the header and version supported?
- **Semantics:** are required fields, value domains, and business invariants valid?
- **Data links:** do IDs or references to other records exist and remain consistent?

Example of verifying the SHA-256 of written contents:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is unavailable", impossible);
    }
}

static byte[] sha256(Path path) throws IOException {
    try {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return digest.digest();
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is unavailable", impossible);
    }
}

static void verifyBytes(Path temporary, byte[] expected) throws IOException {
    if (Files.size(temporary) != expected.length) {
        throw new IOException("Unexpected staged file size");
    }
    if (!Arrays.equals(sha256(expected), sha256(temporary))) {
        throw new IOException("Staged file checksum mismatch");
    }
}
```

The checksum here helps detect if the temporary file contents differ from the prepared bytes. SHA-256 is not an origin-authentication signature and does not stop an actor with permission to alter both the data and the expected hash. If protection against intentional tampering is needed, use a MAC or digital signature with protected keys.

For large payloads, do not hold the entire contents in a single `byte[]`. Compute the hash while streaming data into the temporary file, then re-read the file to verify. Memory used per read should be bounded and the parser must enforce record size limits.

### Semantic validation

Suppose the file contains a user snapshot. After the checksum matches, the application still needs to parse and confirm:

- The format version is supported.
- The record count does not exceed limits.
- IDs are not duplicated.
- All required references are valid.
- Numeric fields fall within allowed ranges.
- Totals and cross-field relationships satisfy business invariants.

Only when all required checks pass is the temporary file eligible to be published.

## 6. Publishing with `ATOMIC_MOVE`

After the temporary file is written, forced, closed, and validated, the application can move it to the target name:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishAtomically(Path temporary, Path target) throws IOException {
    try {
        Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException unsupported) {
        throw new IOException(
            "The file store does not support the required atomic move", unsupported);
    }
}
```

`ATOMIC_MOVE` requests that the move operation be performed atomically according to the provider's capability. Placing the temporary file in the same directory as the target helps avoid crossing file store boundaries. However, Java does not guarantee every provider supports atomic move; the application must handle `AtomicMoveNotSupportedException`.

When `ATOMIC_MOVE` is specified, other move options are ignored per the API contract. If the target file already exists, whether the provider replaces it or rejects the replacement is implementation-dependent behavior. Therefore, test exact replace behavior on the deployment OS and file store. Do not assume adding `REPLACE_EXISTING` always forces the provider to replace the target when `ATOMIC_MOVE` is used.

If atomicity is a mandatory requirement, do not automatically fall back to copy-then-delete and still report success. A copy can expose a partially written target file. Report an error, keep the old target file, and apply an alternative pre-designed deployment approach, such as storing immutable versions and swapping a small manifest.

## 7. Example combining write, validate, and publish

The following code illustrates the overall structure. The validator function is passed from a format-aware layer to inspect the temporary file contents.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface StagedFileValidator {
    void validate(Path stagedFile) throws IOException;
}

static void safeReplace(
        Path target,
        byte[] content,
        StagedFileValidator validator) throws IOException {
    if (target == null || content == null || validator == null) {
        throw new IllegalArgumentException("Target, content and validator are required");
    }

    Path destination = target.toAbsolutePath().normalize();
    Path parent = destination.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }
    Files.createDirectories(parent);

    Path temporary = Files.createTempFile(
        parent,
        "." + destination.getFileName() + ".",
        ".pending"
    );
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count == 0) {
                    throw new IOException("File write made no progress");
                }
            }
            channel.force(true);
        }

        if (Files.size(temporary) != content.length) {
            throw new IOException("Staged file size does not match expected size");
        }
        validator.validate(temporary);

        try {
            Files.move(temporary, destination, StandardCopyOption.ATOMIC_MOVE);
            published = true;
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException("Atomic replace is not supported", unsupported);
        }
    } catch (IOException | RuntimeException failure) {
        if (!published) {
            try {
                Files.deleteIfExists(temporary);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}
```

The function above illustrates the workflow with a payload in a `byte[]`, suitable for small bounded data. For large files, replace the write section with streaming and compute the checksum chunk by chunk. The validator should re-read the temporary file with a strict parser and check required invariants.

Invocation example:

```java
safeReplace(
    Path.of("data", "settings.json"),
    serializedSettings,
    staged -> {
        if (Files.size(staged) > 1_000_000) {
            throw new IOException("Settings file is too large");
        }
        validateSettingsJson(staged); // application parser and business validation
    }
);
```

`validateSettingsJson` is an application function responsible for parsing JSON and checking version, required fields, and value domains. If validation throws an error, the target file has not been published; the temporary file will be cleaned up if possible. If cleaning up the temporary file also fails, the cleanup error is attached as a suppressed exception so the caller does not lose the original cause.

The example still requires a policy when the target already exists and the provider does not allow atomic replacement. This must be tested in the real environment; it cannot be deduced merely from code running on a development machine.

## 8. What happens if a crash occurs at each stage?

A safe replace design must describe the state left on disk if the process stops at each point:

| Stop point | Target file | Temporary file | Action on restart |
|---|---|---|---|
| Before creating temp file | Old version | None | Continue using old version |
| While writing temp file | Old version | May be missing bytes | Identify and clean up or quarantine temp file |
| After write, before force | Old version | Contents may not be durable | Do not publish; inspect or clean up temp file |
| After force, before validate | Old version | Synchronization of contents requested | Re-run validation or clean up per policy |
| Validation failed | Old version | Invalid new file | Keep old version, record error, and clean up/quarantine temp file |
| Before atomic move | Old version | Valid new version, not yet published | Use old version; may resume or clean up temp version per journal |
| After atomic move | Target name points to new version if operation completed | Temp name gone | Verify current version on startup |
| After move, before directory metadata sync | Result after power loss depends on platform | Temp name gone if rename persisted | Inspect manifest/version and recover if needed |

An atomic move prevents readers from seeing a half-finished rename according to the provider's guarantee. It does not by itself guarantee the rename is durable across power loss. To achieve durability requirements, you must understand synchronizing both file contents and the metadata of the directory containing the filename.

## 9. Directory synchronization and portability limits

`FileChannel.force(true)` on a file requests synchronizing file contents and metadata. After a rename, the filename and directory entry have changed. On some Unix systems, to increase the durability of a name change after power loss, the parent directory is also synchronized. Java NIO does not provide a portable directory synchronization mechanism guaranteed across every provider and operating system.

Some environments allow opening a directory with `FileChannel` and calling `force(true)`, but that behavior is not uniformly supported across all platforms. You may receive `IOException` or `UnsupportedOperationException`. If durability across power loss is mandatory, identify the deployment platform and use APIs or libraries appropriate for that platform; also test on the real filesystem and device.

Distinguish three levels of guarantee:

- **Fully written via API:** all bytes have been consumed from `ByteBuffer` and none remain pending at the calling layer.
- **File sync requested:** `force(true)` has been called successfully on the file's channel.
- **Durable across crash/power loss:** depends on the operating system, filesystem, directory metadata sync, controller, and storage device.

Do not report "saved with absolute durability" just because the write loop finished or `force(true)` returned.

## 10. Which version do readers see?

When the provider supports atomic move, changing the target name is observed as an atomic transition at the directory entry level. A reader opening the path before publication may still be reading the handle of the old file; a reader opening after publication will resolve the name to the new file. Details of handles and file sharing vary across operating systems.

On Unix-like systems, a reader that already opened the old file can usually continue reading the old inode after the name is replaced. On Windows, handle-sharing rules can cause replacement to fail if a reader opened the file without allowing delete/rename. Therefore, close streams promptly, define reader policies, and test on the deployment operating system.

Atomic replace does not protect dependent structures outside the file. If the application concurrently updates `settings.json` and `settings.idx`, two separate moves do not form a single joint transaction. When multiple files must take effect together, use a manifest/generation, a journal, or a transactional storage mechanism.

## 11. Multiple writers and update locking

If two processes concurrently run safe replace for the same target, each process can create its own temporary file, write, and validate successfully. Then both sequentially move to the same target name. The result can be "last writer wins"; an atomic operation does not prevent losing business updates.

For read-modify-write operations, the lock must span the entire cycle:

1. Acquire a stable lock for the resource.
2. Read the current version.
3. Produce new data from the version that was read.
4. Write, force, validate, and publish.
5. Release the lock.

Do not lock the target file itself and then replace it, because after renaming, the target name may point to a different file object while the lock remains attached to the old handle. Usually, a separate lock file with a stable name, such as `settings.lock`, is used, and all writers are required to follow the same protocol.

`FileLock` has platform- and file-store-dependent semantics; on some systems locks are advisory. Within the same JVM, overlapping locks can cause `OverlappingFileLockException`, so thread coordination using `Lock` or an appropriate synchronization mechanism is still required. If the application has multiple writers, test with multiple independent processes on the exact filesystem type to be deployed.

## 12. Leftover temporary files and recovery workflow

If the JVM is killed, the `finally` block does not run. `.pending` files may remain after a crash. Do not delete every temporary file just because its name has a `.pending` suffix: another process might still be writing or validating it.

A safe recovery workflow can:

1. Acquire a recovery lock or ensure no active writer is running.
2. Read the manifest/journal if the application records transaction state.
3. List temporary files according to the defined naming convention.
4. Check age, transaction ID, size, checksum, and commit state.
5. Only delete files proven to be unpublished and no longer owned by a writer.
6. If the temporary file is valid and the journal indicates publication can proceed, proceed per protocol; otherwise, keep the old version and quarantine the temporary file.
7. Log recovery results for auditing.

For critical systems, store a transaction ID or generation ID in the contents/manifest. A timestamp alone is insufficient to determine the newest version because clocks can drift, timestamps can be copied, and a newer file might not be committed.

## 13. Errors that must be handled explicitly

| Error | Impact | Appropriate response |
|---|---|---|
| Out of space while writing temp | Temp file may be missing bytes; old version intact | Stop publish, clean up/quarantine temp file, and report error |
| `force(true)` fails | Did not achieve required sync level | Do not publish if durability is a mandatory condition |
| Checksum or parser fails | New data is invalid | Keep old version, preserve evidence or clean up temp file per policy |
| `AtomicMoveNotSupportedException` | Provider does not meet atomic move requirement | Do not silently copy/delete; report error or use a tested alternative architecture |
| Target already exists and provider rejects atomic replacement | Cannot publish via chosen operation | Keep old version; choose version/manifest strategy or suitable platform API |
| `AccessDeniedException` | Cannot create, write, or rename | Check parent directory permissions, ACLs, and read-only mounts |
| Temp file cleanup fails | Temporary debris remains | Preserve cleanup error via suppressed/log; let recovery handle it |
| Two writers publish concurrently | Updates may be lost | Use locks and version checks across the entire read-modify-write |

Do not catch every `IOException` and return success simply because "the old target file is still there." Callers need to know the update was not published. Also, if an error occurs around the time of a move or process crash, the next startup should verify generation/checksum instead of relying solely on in-memory state of the dead process.

## 14. Testing the safe replace workflow

Tests must verify both the new contents and preservation of the old version:

1. Successful write: target file after publication contains the exact new contents.
2. Failure mid-write: old target file remains readable; temp file is cleaned up or identified by recovery.
3. `force` failure: new data is not published.
4. Validator rejection: old target file unchanged.
5. Atomic move unsupported: operation reports error and does not use a non-atomic fallback outside policy.
6. Target already exists: verify atomic replacement behavior on the deployment provider.
7. Reader holds file open: verify behavior on Windows/Linux or target OS.
8. Two concurrent writers: verify lock, version conflict, and last-writer-wins policy if accepted.
9. Crash before and after publish: restart and identify current version via generation/checksum.
10. Leftover temp files: recovery does not delete files belonging to active writers.

A useful testing technique is injecting faults at hooks after creating temp, after partial write, after force, after validate, and right before move. For testing power loss or hardware durability, killing the process only partially simulates it; an appropriate testing environment for the target filesystem and device is required.

## 15. Checklist before publishing new data

- Has the new data been serialized and input-validated?
- Is the temporary file created in the same directory/file store as the target file?
- Is the temporary name unique and created via a safe API?
- Does the write loop handle partial writes and detect zero progress?
- Has the write channel been `force(true)`d as required and closed before validation?
- Have size, checksum, version, syntax, and business invariants been checked?
- Is atomic move supported by the provider in the target environment?
- Has behavior when the target already exists been tested?
- Is there a stable lock covering the entire read-modify-write if there are multiple writers?
- Is there a process to identify and clean up temporary files after a crash?
- Have directory metadata durability requirements been evaluated per platform?
- Are there tests verifying old-version preservation when every pre-publish step fails?

## Conclusion

Safe replacement writes separate new data from the version currently in use: create a temporary file next to the target, write all bytes, force and close the file, validate size/checksum/format/semantics, and publish via atomic move if supported by the provider. This workflow protects the old version when preparation or validation fails and creates a clear publication boundary. However, atomic move does not automatically solve multiple writers, multi-file transactions, or directory metadata durability after power loss. Those requirements need locks, manifests/journals, platform-specific testing, and separate recovery workflows.
