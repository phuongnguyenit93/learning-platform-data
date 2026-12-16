# Classifying IOException and Common Access Errors

When working with files in Java, many operations can fail because a path does not exist, access is denied, a name is already taken, the filesystem does not support an operation, or the storage device encounters an error. These failures usually appear as `IOException` or one of its subclasses. If you catch everything and return a generic message like "could not save file", the application will struggle to decide whether to ask the user to fix input, wait and retry, recover data, or raise an operational alert.

Good error-handling design starts by classifying by cause and the operation being performed. Java NIO provides many specialized exceptions such as `NoSuchFileException`, `AccessDeniedException`, `FileAlreadyExistsException`, and `AtomicMoveNotSupportedException`. However, providers and operating systems may map the same underlying platform error to different classes. Therefore, use exception types to identify known cases, record diagnostic details, preserve the root cause, and do not rely on message strings to drive control flow.

## 1. What Is IOException?

`IOException` is a checked exception in Java representing errors arising during input/output operations. In Java NIO, many methods in `Files`, `FileChannel`, `InputStream`, and `OutputStream` declare that they may throw `IOException` or a subclass.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] content = Files.readAllBytes(Path.of("data", "snapshot.dat"));
```

The call above can fail for many reasons: the file does not exist, read permission is missing, the path points to a directory, a device error occurs, or a provider error occurs. `IOException` is the base class telling the caller that the I/O operation failed; by itself it does not fully specify how to recover.

### 1.1. Exceptions, Runtime Exceptions, and System Errors

Not every path-related error is an `IOException`:

| Category | Examples | Characteristics |
|---|---|---|
| Checked I/O exception | `IOException`, `NoSuchFileException`, `AccessDeniedException` | Caller must catch or declare `throws`. |
| Runtime exception | `InvalidPathException`, `SecurityException`, `OverlappingFileLockException` | Does not need declaration; usually reflects invalid input or invalid API usage state, depending on the case. |
| JVM Error | `OutOfMemoryError`, `LinkageError` | Not normal I/O errors; should not catch `Throwable` and treat it like a file error. |

For example, `Path.of(...)` can throw `InvalidPathException` if the string cannot be parsed by the provider. This is not an `IOException`. Conversely, a syntactically valid path whose file does not exist is typically detected upon accessing the filesystem and may produce `NoSuchFileException`.

### 1.2. Superclasses and Subclasses

Many specialized exceptions inherit from `FileSystemException`, and then from `IOException`:

```text
IOException
└── FileSystemException
    ├── NoSuchFileException
    ├── AccessDeniedException
    ├── FileAlreadyExistsException
    ├── DirectoryNotEmptyException
    ├── NotDirectoryException
    ├── FileSystemLoopException
    └── AtomicMoveNotSupportedException
```

This diagram shows only common classes, not the entire Java exception hierarchy. `EOFException`, `InterruptedIOException`, `ClosedByInterruptException`, and `FileLockInterruptionException` are other examples with their own inheritance relationships in the I/O and NIO systems.

When using multiple `catch` blocks, catch specific classes before general classes. If you catch `IOException` first, subsequent branches for `NoSuchFileException` or `AccessDeniedException` will be unreachable.

## 2. Common Exceptions When Accessing Files

### 2.1. NoSuchFileException

`NoSuchFileException` indicates a required object along the path could not be found. Causes may include:

- The target file has not been created yet.
- A parent directory does not exist.
- The path is wrong or points to a moved location.
- A symbolic link is broken or the target it points to does not exist.
- Another process deleted or renamed the object before the operation.

Example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static byte[] readRequired(Path path) throws IOException {
    try {
        return Files.readAllBytes(path);
    } catch (NoSuchFileException missing) {
        throw new IOException("Required data file is missing: " + path,
                missing);
    }
}
```

Do not automatically create an empty file whenever reading encounters `NoSuchFileException`. For snapshots or journals, a missing file can be a serious error; creating an empty file could make the application start with default state and lose track of old data. Create a new file only when business rules explicitly define "never had data" as a valid state.

If the file is optional, missing status can be handled as a distinct business result. However, distinguish "does not exist" from "could not be determined due to permission or I/O error."

### 2.2. AccessDeniedException

`AccessDeniedException` usually appears when the process lacks permission to perform the operation, for example:

- No read permission on the file.
- No write permission on the parent directory.
- File or volume is in read-only state.
- Security policy or filesystem denies the operation.
- Some platforms deny deleting or replacing a file currently held open by another process.

Example:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeConfig(Path path, byte[] bytes) throws IOException {
    try {
        Files.write(path, bytes);
    } catch (AccessDeniedException denied) {
        throw new IOException(
                "Cannot write configuration; check directory permissions",
                denied);
    }
}
```

Do not automatically retry `AccessDeniedException` in a loop. If permissions or policies do not change, retrying does not help. Check directory permissions, owner, ACLs, read-only status, and processes holding the file if the platform enforces file locking.

### 2.3. FileAlreadyExistsException

`FileAlreadyExistsException` commonly occurs when creating a new path that already exists:

```java
Files.createFile(path);
```

or when using `StandardOpenOption.CREATE_NEW`.

This can be a normal conflict, not necessarily a system failure. For example, two processes simultaneously try to create an ID or file name. The application should decide:

- If the name must be unique: reject and ask to choose another ID.
- If the operation is idempotent: read the existing entry, verify content/ID, and return the previously created result if they match.
- If replacement is needed: use a protocol that writes a new version and publishes atomically rather than overwriting arbitrarily.

### 2.4. DirectoryNotEmptyException and NotDirectoryException

`DirectoryNotEmptyException` occurs when deleting a directory that still contains entries inside. The application must decide whether to clean contents per policy or reject deletion; do not automatically delete an important data directory recursively just to make the operation succeed.

`NotDirectoryException` indicates a path component expected to be a directory is actually not a directory. For example, `data/archive/2026` cannot be created if `data/archive` is currently a regular file.

### 2.5. FileSystemLoopException

`FileSystemLoopException` can occur when resolving symbolic links forms a cycle. When traversing directory trees, the application must decide whether to follow symbolic links. If following links, implement cycle detection and bound traversal scope.

### 2.6. AtomicMoveNotSupportedException

`AtomicMoveNotSupportedException` indicates the provider does not support the requested atomic move operation. This commonly occurs when:

- Moving between two different filesystems or volumes.
- The provider does not implement atomic move.
- The storage system does not provide the required semantics.

If the application relies on atomic move to publish snapshots or manifests, do not silently fall back to copy-then-delete while still claiming the operation is atomic. Choose a clear policy: fail and report an unsupported environment, or use a separate designed and tested versioning protocol.

### 2.7. EOFException and Incomplete Data

`EOFException` commonly occurs when reading structured data and the stream ends before the expected number of bytes is read. For journals, this can indicate the final record was truncated because the process stopped mid-write.

Not every EOF is an error. When reading a stream, a normal EOF may be represented by `-1`. But if a parser has read a header declaring a 100-byte payload and receives only 60 bytes, that is an incomplete record.

Applications must distinguish normal EOF at record boundaries from EOF mid-record. For append-only logs, accept only records with valid framing and checksums; do not apply an incomplete tail.

## 3. What Information Does FileSystemException Provide?

`FileSystemException` can carry three useful pieces of information:

- `getFile()`: the primary path involved in the error.
- `getOtherFile()`: the second path, such as the target in a move operation.
- `getReason()`: description of the cause supplied by the provider, if any.

Logging example:

```java
import java.nio.file.FileSystemException;

static void logFileSystemFailure(FileSystemException error) {
    System.err.println("File: " + error.getFile());
    System.err.println("Other file: " + error.getOtherFile());
    System.err.println("Reason: " + error.getReason());
}
```

`reason` can be `null`, varies across operating systems or providers, and may be localized. Do not string-match `getReason()` or `getMessage()` to decide business branches. Use the exception class, the operation being performed, and platform error codes if the application has specialized integration.

Path information can also contain sensitive data such as usernames, customer names, or internal directory structures. In production environments, log according to security policy: consider using object IDs, operation types, and shortened paths instead of logging full absolute paths.

## 4. Classification by Files Operation

The same exception means different things depending on the operation. The following table helps guide investigation; actual providers may throw a more general class.

| Operation | Common Errors | Questions to Check |
|---|---|---|
| `Files.readAllBytes` | `NoSuchFileException`, `AccessDeniedException`, `IOException` | Does the file exist? Is it a regular file? Is read permission present? |
| `Files.newInputStream` | `NoSuchFileException`, `AccessDeniedException` | Did the path change between checking and opening? |
| `Files.write` | `NoSuchFileException`, `AccessDeniedException`, `FileAlreadyExistsException`, `IOException` | Does the parent directory exist? Is write permission present? Which options are used? |
| `Files.createDirectories` | `FileAlreadyExistsException`, `AccessDeniedException`, `IOException` | Is one of the components a file instead of a directory? |
| `Files.delete` | `NoSuchFileException`, `DirectoryNotEmptyException`, `AccessDeniedException` | Does the entry still exist? Does it have child entries? Is delete permission present? |
| `Files.move` | `NoSuchFileException`, `FileAlreadyExistsException`, `AtomicMoveNotSupportedException` | Where are source/target? Across filesystems? Does target already exist? |
| `Files.copy` | `NoSuchFileException`, `FileAlreadyExistsException`, `AccessDeniedException` | Is replacement policy clear? Is there enough space? |
| `FileChannel.force` | `IOException` | At which step did sync fail? Is commit status uncertain? |
| `FileChannel.lock` | `FileLockInterruptionException`, `OverlappingFileLockException` | Does another thread in the JVM hold an overlapping lock region? Was the thread interrupted? |

Notably, out-of-disk-space errors usually lack a portable `NoSpaceLeftException` class in Java NIO. They may surface as `FileSystemException` or `IOException` with a reason provided by the OS/provider. Do not rely on a single exception type to detect all disk-full scenarios.

## 5. Pre-Checks Do Not Replace Error Handling During Operations

Methods such as `Files.exists`, `Files.notExists`, `Files.isReadable`, and `Files.isWritable` are useful for displaying status or optimizing control flow. However, they do not guarantee the subsequent operation will succeed.

Example:

```java
if (Files.exists(path)) {
    byte[] bytes = Files.readAllBytes(path);
}
```

Between `exists` and `readAllBytes`, another process may delete, rename, or replace the file. Furthermore, `Files.exists(path)` returns `false` both when the file does not exist and when existence cannot be determined due to access or I/O errors. `Files.notExists(path)` can also return `false` when indeterminate. Hence both methods can return `false` at the same time.

If you need to distinguish "does not exist" from access errors, perform the needed operation and catch `NoSuchFileException` specifically:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes inspectOptional(Path path) throws IOException {
    try {
        return Files.readAttributes(
                path, BasicFileAttributes.class);
    } catch (NoSuchFileException missing) {
        return null; // Appropriate only if missing file is a valid state.
    }
}
```

The `null` return in the example is purely illustrative. In production code, use `Optional`, a dedicated result type, or return an explicit domain status. Do not catch broad `IOException` and return `null`, as that turns permission, device, and network errors into "file absent."

## 6. Catching Exceptions Properly

### 6.1. Catch Specific Classes Before General Classes

A handling pattern might look like:

```java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static void load(Path path) throws IOException {
    try {
        byte[] bytes = java.nio.file.Files.readAllBytes(path);
        // Decode and validate bytes in the next step.
    } catch (NoSuchFileException missing) {
        // Treat as non-existent data only if business rules permit.
        throw missing;
    } catch (AccessDeniedException denied) {
        // Report access permission or operational configuration error.
        throw denied;
    } catch (IOException io) {
        // Other I/O error: preserve cause for upper layers to analyze.
        throw io;
    }
}
```

Do not catch an exception just to rethrow it untouched if you add no context and perform no handling. Declaring `throws IOException` is usually simpler and preserves information cleanly.

### 6.2. Wrapping Exceptions at Business Boundaries

A storage layer can translate technical exceptions into domain errors, but it must preserve the cause:

```java
final class StorageReadException extends RuntimeException {
    StorageReadException(String message, Throwable cause) {
        super(message, cause);
    }
}

static byte[] readSnapshot(Path path) {
    try {
        return Files.readAllBytes(path);
    } catch (IOException error) {
        throw new StorageReadException(
                "Unable to read account snapshot", error);
    }
}
```

The caller can handle `StorageReadException` in business context, while logs and telemetry still access the root cause via `getCause()`. Do not drop the cause or keep only a message string.

If finer domain classification is needed, translate selectively: for instance `NoSuchFileException` to `SnapshotMissing`, `AccessDeniedException` to `StoragePermissionFailure`, and remaining errors to `StorageUnavailable`. Avoid creating an overly granular taxonomy if the application takes no distinct actions per category.

### 6.3. Do Not Swallow Errors

Dangerous pattern:

```java
try {
    Files.write(path, bytes);
} catch (IOException ignored) {
    // proceed as if the write succeeded
}
```

If the application continues after a write failure, memory may hold the new state while disk still holds the old state or partial data. The caller then receives a false success and the next startup may read a different state.

If an error can be handled locally, handle it explicitly and continue only after verifying state. Otherwise, propagate the error up to a layer with enough context to decide.

## 7. Retries: Which Errors Can Be Retried?

Not every I/O error is transient. Blind retries can increase load, mask misconfigurations, or apply a write operation multiple times.

| Error Group | Typically Appropriate Policy |
|---|---|
| Invalid path (`InvalidPathException`) | Fix input; do not retry with the same data. |
| Required file not found | Check path or data-generation workflow; do not auto-create an empty file. |
| Access denied | Fix permissions or configuration; do not retry continuously. |
| Name already exists | Handle conflict or verify idempotent operation. |
| Atomic move unsupported | Choose another protocol or reject environment; retrying the same operation usually does not help. |
| Out of space | Free space or expand volume; retry only after conditions change. |
| Transient network or device error | May perform bounded retry if operation is safe and provider can recover. |
| Error during `force` or journal append | Commit state may be uncertain; recover/read journal before retrying. |

### 7.1. Conditions for Safe Retries

Before retrying, answer:

1. Is the error genuinely transient?
2. Might the operation have partially completed?
3. If run again, could it write duplicates, overwrite, or delete the wrong data?
4. Can current state be verified before retrying?
5. Are attempt count, wait time, and jitter bounded?

For pure reads over network storage, bounded retries may be appropriate. For writes, use temporary files, stable transaction IDs, checksums, and commit protocols to determine how far the previous attempt succeeded.

### 7.2. Bounded Backoff

A retry strategy for transient errors can increase wait time exponentially and add jitter so multiple processes do not retry in lockstep:

```text
attempt 1: 100 ms + jitter
attempt 2: 200 ms + jitter
attempt 3: 400 ms + jitter
attempt 4: stop and report error
```

This is only a policy example. Real values depend on latency, SLA, and storage type. Do not retry indefinitely on request-handling threads. If a thread is interrupted, respect the cancellation signal and restore interrupt status when catching `InterruptedException`:

```java
try {
    Thread.sleep(delayMillis);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IOException("Retry interrupted", interrupted);
}
```

## 8. Write Failures: Data May Have Partially Changed

An important aspect of I/O is that an exception does not mean rollback. For example, `OutputStream.write` or `FileChannel.write` may have written part of the data before a subsequent write fails. `FileChannel.write(ByteBuffer)` also does not guarantee writing the entire buffer in a single call.

With `FileChannel`, loop until the buffer is exhausted:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, byte[] bytes)
        throws IOException {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new IOException("Unexpected end while writing");
        }
    }
}
```

For normal blocking file channels, the loop handles partial writes. If using non-blocking channels, a return value of 0 can occur and requires proper readiness waiting instead of busy-looping.

### 8.1. Writing Temporary Files to Avoid Corrupting the Old Version

For snapshots, a safer workflow is:

1. Create a temporary file in the same directory as the target file.
2. Write the entire content into the temporary file.
3. Synchronize file content and metadata with `FileChannel.force(true)` as required.
4. Close the channel and verify content if the protocol requires it.
5. Publish with `Files.move` using `ATOMIC_MOVE` if supported by the provider.
6. Synchronize directory metadata using platform mechanisms if the durability contract requires it.
7. Confirm success only after required steps complete.

If a step fails, do not assume the old target file always remains intact in every scenario. Rely on the designed protocol, generation names, manifests, and checksum verification to determine post-failure state.

### 8.2. Errors During force and Uncertain State

If `force(true)` throws `IOException`, the application must not return success. However, one cannot always conclude that zero bytes were written either. Part of the data may have reached storage; actual outcomes depend on the failure point and provider.

For journals, restart or re-scan the tail, check framing/checksums/sequence numbers, and determine whether the record counts as committed under the protocol. Callers retry with the same transaction ID to avoid double application.

## 9. Resource Handling and Suppressed Exceptions

Use try-with-resources to close streams and channels even when operations fail:

```java
try (var input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

If the body throws an exception and `close()` also throws an exception, the exception from the body is the primary exception; the close failure is attached in `getSuppressed()`.

```java
try {
    // I/O operation
} catch (IOException primary) {
    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Close failure: " + suppressed);
    }
    throw primary;
}
```

Do not manually close resources in `finally` and overwrite the original exception with an exception from `close()`. Try-with-resources handles this cleanly and with fewer bugs.

## 10. Diagnostics Useful for Operations

A good log entry should answer:

- Which operation failed: read, write, create, move, delete, lock, or force?
- Which business entity or storage ID is involved?
- What is the exact exception type?
- Does `FileSystemException` have file, otherFile, or reason?
- Did the error occur before or after the commit point?
- Was a retry performed, how many attempts were made, and what was the state-verification outcome?

Example log structure:

```text
operation=publish_snapshot
object_id=account-42
exception=AtomicMoveNotSupportedException
source_generation=18
target_generation=19
commit_state=not_published
retryable=false
```

Do not log snapshot contents, tokens, personal information, or full absolute paths unnecessarily. Exception messages can contain paths and sensitive system details. Keep stack traces in access-controlled technical logs while returning concise errors that do not leak internal details to clients.

## 11. Quick Decision Table

| Symptom | Initial Classification | Next Action |
|---|---|---|
| Reading required snapshot but file not found | `NoSuchFileException` | Check path, generation, and backup; do not auto-create an empty snapshot. |
| Write denied | `AccessDeniedException` or `FileSystemException` | Check permissions, ACLs, read-only, owner, and file status. |
| Creating an existing ID | `FileAlreadyExistsException` | Verify ID/content or generate a new ID per business rules. |
| Directory delete failed | `DirectoryNotEmptyException` | Inspect contents and retention policy. |
| Intermediate path is a file | `NotDirectoryException` | Check directory structure and target name. |
| Atomic rename failed | `AtomicMoveNotSupportedException` | Choose a tested compatible protocol. |
| Journal tail lacks bytes | `EOFException` or parser reports truncated data | Stop at last valid record and handle tail per policy. |
| `force` failed | `IOException` | Treat commit as uncertain; recover and inspect journal. |
| Two threads lock overlapping regions | `OverlappingFileLockException` | Add intra-JVM locking or adjust lock regions. |

Mappings in this table are starting points for investigation. Always inspect the actual exception, operation, provider, and data state; do not infer the entire root cause from a single symptom.

## 12. Error-Handling Design Checklist

- [ ] Catch specialized exceptions before `IOException` when different actions are needed.
- [ ] Distinguish path errors, permission errors, name conflicts, data corruption, and device errors.
- [ ] Do not use message or reason strings to drive control flow.
- [ ] Do not treat `Files.exists() == false` as definitive proof a file does not exist.
- [ ] Do not swallow `IOException` and continue reporting success.
- [ ] Preserve the cause when wrapping exceptions into domain errors.
- [ ] Log operation, object ID, exception class, and commit state per security policy.
- [ ] Retry only potentially transient errors, with limits and backoff.
- [ ] Ensure write operations can recover after partial writes or force failures.
- [ ] Use try-with-resources and preserve suppressed exception information.
- [ ] Test permission errors, missing files, disk full, conflicts, moves, and storage failures on the target environment.

## Conclusion

`IOException` is the starting point for I/O error handling, not a single root cause. Subclasses such as `NoSuchFileException`, `AccessDeniedException`, `FileAlreadyExistsException`, and `AtomicMoveNotSupportedException` help identify many common scenarios. Other errors may only be represented by the provider as `FileSystemException` or general `IOException`.

Persistent storage applications must classify by exception and operation, preserve causes, log sufficient diagnostics, and retry only when safe. In particular, failures during writes or synchronization can leave partial state or uncertain commit state. Journals with framing, checksums, sequence numbers, stable transaction IDs, and recovery workflows help applications determine which data is valid before resuming service.
