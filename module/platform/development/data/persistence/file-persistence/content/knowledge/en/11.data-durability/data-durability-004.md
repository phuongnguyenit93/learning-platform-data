# Distinguishing Content Synchronization from Metadata Synchronization

When a Java application writes data to a file, a completed write call does not mean the data is durably stored on the storage device. Bytes may still reside in Java buffers, the operating system page cache, or the device controller cache. If power is lost or the system crashes, these buffer layers may not yet have flushed the data to stable storage.

To design durable storage, you must distinguish **pushing data out of application buffers**, **synchronizing file content**, **synchronizing file metadata**, and **synchronizing directory metadata**. These are distinct steps with different guarantee scopes. In particular, a stream's `flush()` is not equivalent to `FileChannel.force(true)`, and `force(true)` on a file does not automatically guarantee that a rename operation in a directory is durable after power loss.

This article explains how these layers interact, how to choose between `force(false)` and `force(true)`, the safe sequence for writing temporary files and renaming, and the limitations that must be tested on the deployment operating system, file system, and hardware.

## 1. Which Buffer Layers Does Data Pass Through?

A data write can pass through the following general layer chain:

```mermaid
flowchart TD
    A[Application: String / byte[] / ByteBuffer] --> B[Java buffer]
    B --> C[I/O API and system call]
    C --> D[OS page cache]
    D --> E[Filesystem and journal]
    E --> F[Driver / controller cache]
    F --> G[Stable storage device]
```

When `OutputStream.write()` or `FileChannel.write()` returns, data has been handed off through the corresponding API. That does not prove the storage device has completed the write. The operating system may defer I/O to coalesce writes, reorder operations, or optimize performance.

Layers to distinguish:

| Layer | Example | What Is Guaranteed When Operation Completes? |
|---|---|---|
| Application buffer | `BufferedOutputStream`, `BufferedWriter`, `ByteBuffer` | Data has been processed per buffer API state; may remain in buffer if not flushed/flipped/fully written |
| I/O API | `OutputStream.write`, `FileChannel.write` | Bytes passed through I/O call; does not implicitly mean durable on device |
| Page cache | Operating system page cache | Data may be held by OS for deferred writeback |
| File system metadata/journal | File size, directory entry, journal | May be updated per file system's lazy write and ordering policy |
| Device cache | Disk drive or controller cache | Data may not yet be in power-loss-safe storage |
| Stable device | SSD/HDD with proper flush mechanism | Final durability depends on device, firmware, controller, and power configuration |

Therefore, saying "finished writing" requires clarification: were all bytes written to the buffer, passed through the API, requested to sync at the file level, or completed through a commit protocol aimed at failure protection?

## 2. `flush()` Is Not Synonymous with Device Synchronization

`flush()` typically pushes data sitting in a Java class's buffer down to the underlying stream or writer. For example, `BufferedOutputStream.flush()` moves bytes from its buffer into the backing `OutputStream`. `BufferedWriter.flush()` pushes buffered characters through the encoder to the underlying writer.

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndFlush(Path path, byte[] bytes) throws IOException {
    try (var output = new BufferedOutputStream(
            new FileOutputStream(path.toFile()))) {
        output.write(bytes);
        output.flush();
    }
}
```

The snippet ensures `BufferedOutputStream`'s buffer is pushed down to `FileOutputStream`. It does not ask the operating system to synchronize the data to stable storage. When a stream closes, associated Java buffers are flushed per stream contract, yet closing is not equivalent to `fsync`.

If data synchronization via file descriptor is needed in traditional I/O APIs, `FileDescriptor.sync()` is an option:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] bytes) throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream output = new BufferedOutputStream(file)) {
        output.write(bytes);
        output.flush();       // push Java buffer down to file stream
        file.getFD().sync();  // request sync of file data and attributes
    }
}
```

Wrappers must be flushed before calling `sync()`. If bytes stay inside `BufferedOutputStream`, the underlying file descriptor has not received them, so `sync()` cannot synchronize them. For newer NIO-based code, `FileChannel.force(...)` is usually the cleaner API to express explicit choices between content and metadata synchronization.

## 3. `FileChannel.force(false)` and `force(true)`

`FileChannel.force(metaData)` requests that modifications made to the file through the channel be written to the storage device per Java's contract. The parameter determines the scope of metadata synchronization:

| Call | File Content | File's Own Metadata |
|---|---|---|
| `force(false)` | Requests syncing content updates | Does not request syncing metadata updates |
| `force(true)` | Requests syncing content updates | Also requests syncing metadata updates |

File metadata may include size, modification timestamp, and attributes managed by the file system. Which exact attributes are updated and synced depends on the platform. If changes to file size, state, or attributes are part of the commit protocol, consider `force(true)`.

According to the `FileChannel` contract, the write-to-device guarantee is explicitly stated for files residing on local storage devices. If the file resides on non-local storage, Java does not provide the same guarantee; behavior is system-dependent. With NFS, SMB, or virtual providers, verify the sync semantics of the specific backend.

Example:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeContentOnly(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.WRITE,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("File write made no progress");
            }
        }
        channel.force(false);
    }
}

static void writeContentAndFileMetadata(Path path, byte[] bytes)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.WRITE,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("File write made no progress");
            }
        }
        channel.force(true);
    }
}
```

These two examples illustrate synchronization scope, not equivalent safe replacement patterns. Both truncate the file before writing and thus can lose old content if the write fails; neither is a safe-replace pattern. `writeContentOnly` requests syncing only content, even though truncating alters file size. If size metadata is required to read the file back accurately, requesting only `force(false)` may fall short of the durability goal. The second example uses `force(true)` to request syncing both content and file metadata.

### When to Choose Each Mode?

- Use `force(false)` when the protocol only needs content updates synced and can regenerate or does not rely on unsynced file metadata.
- Use `force(true)` when file size, attributes, or metadata are part of the state that must survive a crash.
- For new files, truncated files, appends changing EOF, or temporary files about to be published, `force(true)` is usually the more cautious choice because both content and file metadata matter.
- Do not choose `false` purely for performance optimization without proving that metadata can be safely recovered or reconstructed.

Calling `force(true)` does not automatically synchronize the directory entry containing the filename. That is a separate metadata layer and must be addressed independently.

## 4. File Metadata Differs from Directory Metadata

A file has at least two aspects to distinguish:

1. **File object:** byte content and metadata attached to the object, such as size, modification time, permissions, and file system-managed attributes.
2. **Directory entry:** mapping from a name inside a directory to the file object. Creating, renaming, or deleting a file modifies directory metadata.

Example:

```text
data/
  settings.json  ---> file object containing bytes and metadata
```

When writing to `settings.json`, the application modifies content and potentially size/metadata of the file object. When renaming `settings.pending` to `settings.json`, the application modifies an entry in the `data` directory.

`FileChannel.force(true)` applies to the file opened via the channel. It is not a call to synchronize the parent directory. Therefore, even when the temporary file's content and metadata have been forced, creating or renaming the entry may still require a directory metadata sync step to increase survival across power loss.

Operations that commonly change directory metadata:

- `Files.createFile` or `Files.createTempFile`.
- `Files.createDirectories`.
- `Files.move` or rename.
- `Files.delete` and `Files.deleteIfExists`.
- Creating or deleting symbolic links.

If the application must guarantee that the new filename still exists after power loss, you cannot infer that solely from calling `force(true)` on the file content.

## 5. Sync Ordering When Writing a Temporary File and Replacing

A safe replace workflow generally separates three operations: writing temp file content, publishing the new name, and persisting the name change in the directory.

```mermaid
sequenceDiagram
    participant App as Application
    participant Temp as Temp File
    participant FS as Filesystem
    participant Dir as Parent Directory
    App->>Temp: Create temp file in same directory
    App->>Temp: Write all bytes
    App->>FS: force(true) on temp file
    FS-->>App: Sync file content and metadata
    App->>Temp: Close channel and verify data
    App->>Dir: Atomic move temp to target name
    App->>Dir: Sync directory metadata if supported by platform
    Dir-->>App: Complete name durability step
```

General sequence:

1. Create a temporary file in the same directory as the target file.
2. Write all bytes, handle partial writes, and check size.
3. Call `force(true)` on the temporary file's channel.
4. Close the channel, re-read, and verify checksum/format if required.
5. Use `Files.move(..., ATOMIC_MOVE)` to publish the new version if supported by the provider.
6. Synchronize the parent directory via a platform-appropriate mechanism if power-loss durability requirements include the directory entry.

Creating the temporary file in the same directory reduces the risk of moving across file stores and enables atomic moves. `ATOMIC_MOVE` addresses atomicity of the rename operation per provider; it does not automatically guarantee the name change has been durably written to the device.

If the parent directory was newly created, making the directory tree durable may also require syncing the parent directory's entry in its grandparent directory. Identify the exact directory entries modified and the corresponding synchronization mechanism on the deployment platform.

## 6. Directory Synchronization: Limits of Portable Java APIs

Java NIO does not provide a portable API guaranteed across all providers and operating systems to open a directory and sync directory metadata the way POSIX uses `fsync` on a directory descriptor.

Some Unix environments allow opening a directory with `FileChannel` and calling `force(true)`, but this behavior is not uniformly guaranteed across all providers. On some platforms or providers, opening a directory may fail or not support `force`. Thus, do not package such a snippet as a portable guarantee without testing.

You can place this step behind a dedicated interface so business logic makes the sync point explicit while the implementation is chosen per platform:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

static void publishAndSyncDirectory(
        Path temporary,
        Path target,
        DirectorySync directorySync) throws IOException {
    Path destination = target.toAbsolutePath().normalize();
    Path parent = destination.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    // Assumes temporary was previously written, forced, and validated.
    Files.move(temporary, destination, StandardCopyOption.ATOMIC_MOVE);
    // Implementation must use a mechanism verified for the deployment OS/provider.
    directorySync.sync(parent);
}
```

This is an integration point, not a portable directory sync implementation. If `sync(parent)` fails, the move may already have taken effect and the target name may now point to the new file, yet durability of the directory entry is unconfirmed. The caller must treat this as an undetermined durability outcome and reconcile via generation or transaction ID during recovery; never assume the old file remains intact.

When rename/create durability is mandatory:

- Identify the deployment operating system and file system.
- Identify the native API or platform library required to sync directories.
- Check for errors when opening or forcing the directory handle.
- If source and destination are in different directories, determine whether both directory entries changed and require syncing.
- Test after crashes or power loss in a representative environment.

If the application cannot synchronize directories on the target platform, document the actual guarantee level clearly. Accepting directory entry risk may be reasonable in some applications, but never claim full durability.

## 7. Post-Failure State Table

Sync ordering shapes the state left behind after a process or machine halts:

| Failure Point | File Content | File Metadata | Directory Name |
|---|---|---|---|
| Before writing | No new bytes yet | No relevant changes yet | Temp file entry may already exist |
| After write, before `force` | May still be in page cache | May not be durable | Temp file entry may not be durable |
| After `force(false)` | Content sync requested | Metadata sync not requested | Not forced merely by forcing file |
| After `force(true)` | Content sync requested | File metadata sync requested | Directory entry remains a separate layer |
| After atomic move, before directory sync | Temp file was forced earlier | File metadata was requested to sync | Filename outcome after power loss depends on file system/platform |
| After directory sync succeeds per platform mechanism | File forced | File metadata forced | Directory entry change sync requested |

This table describes the intent of each step, not an identical guarantee across all devices. File systems may use journaling, copy-on-write, or custom mechanisms to order changes; devices may have proprietary caches and firmware. Rely on platform contracts and real testing.

## 8. Journaling and Commit Ordering

For multi-record storage, a journal or write-ahead log typically records intent to change before updating primary data. The fundamental rule is that information needed for redo/undo must be durable before data that depends on it is published.

A general commit sequence:

1. Build a journal record containing transaction ID, operation type, payload or redo info, length, and checksum.
2. Write the complete record to the journal.
3. Call `force(true)` on the journal if both payload and journal metadata/EOF must be guaranteed by the protocol.
4. Write or update the primary data files.
5. Force the data files according to the required durability level.
6. Write a commit marker to the journal and force it before reporting the transaction committed.
7. After a checkpoint, truncate or reuse the journal only after primary data state has been synchronized according to rules.

```mermaid
flowchart TD
    A[Prepare transaction] --> B[Write journal record]
    B --> C[force journal]
    C --> D[Update data files]
    D --> E[force data files]
    E --> F[Write commit marker]
    F --> G[force commit marker]
    G --> H[Report commit success]
    H --> I[Checkpoint and reuse journal per protocol]
```

This is a general model; exact ordering depends on journal type, redo/undo data, and commit rules. The core point is never to discard or reuse recovery information before the data it protects is durable. If a commit marker was confirmed while the journal or data file was not synced in proper order, a crash may prevent the application from determining which transactions must be preserved.

## 9. Appending and File Size Changes

Appending to a file typically changes both content and size. If the application only cares about written payload bytes, `force(false)` requests syncing content; however, if subsequent reads rely on EOF or file size to identify complete records, size metadata is also part of the state that must be preserved.

For an append-only journal, define:

- Which length prefix, checksum, and commit marker identify a record?
- Is EOF mid-header or mid-payload treated as an incomplete record?
- After `force` at which step is commit confirmed?
- Is file size/EOF used as a validity boundary?
- After a crash, how is an incomplete tail truncated or skipped?

If file size is part of the protocol, `force(true)` is usually the clearer choice at commit points. After a restart, the parser must still verify framing and checksums; `force` cannot turn a malformed record into a valid one.

## 10. Which Operations Require Syncing Content vs. Metadata?

| Operation | File Content | File Metadata | Directory Metadata |
|---|---|---|---|
| Overwrite fixed byte region | Yes | May be unchanged; depends on updated attributes | Typically unchanged |
| Append record | Yes | Size/EOF changes | Typically unchanged if filename already exists |
| Create new file | Yes after write | Yes: size, attributes | Yes: new name entry |
| Truncate file | Content changes | Size changes | Typically unchanged |
| Rename file | Content does not necessarily change | File metadata may stay intact | Yes: name entry changes |
| Delete file | Content not rewritten | Object may be freed afterward | Yes: entry removed |
| Replace file via atomic move | New file must be forced beforehand | New file's metadata must be forced as needed | Yes: target entry changes |

This is a conceptual map. A file system may update internal metadata or journals across multiple operations; do not infer exact physical I/O counts solely from this table.

## 11. Common Misconceptions

**"`flush()` means data is on disk."** Incorrect. Flushing usually only pushes Java buffers down to the underlying stream. A file synchronization mechanism is required to ask the operating system to write data.

**"Closing a stream is equivalent to `fsync`."** Incorrect. Closing releases resources and usually flushes stream buffers, but does not implicitly synchronize data to stable devices.

**"`force(false)` and `force(true)` are the same."** Incorrect. `false` requests syncing content; `true` requests syncing both file content and file metadata.

**"`force(true)` on a file also syncs the filename in the directory."** Incorrect. A directory entry is directory metadata, which is a separate layer.

**"`ATOMIC_MOVE` means the rename is durable across power loss."** Incorrect. Atomicity describes how an operation is observed; durability after a crash also depends on file, directory, and device synchronization.

**"Once `force(true)` returns, hardware cannot lose data."** Cannot be asserted unconditionally. The OS, file system, controller, and device must faithfully execute flush requests; faulty hardware or unsafe cache configurations can still lose data.

## 12. Layered Durability Testing

Testing must distinguish process failures from full-system failures:

| Test Type | What Can Be Verified | What Cannot Be Proven Alone |
|---|---|---|
| Unit test of buffers and API call order | Application invokes flush/force in proper places and handles exceptions | Data actually survives power loss |
| Kill process after write | Behavior on sudden JVM exit; OS page cache may remain | Behavior on machine power loss |
| Restart JVM or service | Recovery and parser handle remaining files/temps/journals | Device wrote data to stable media |
| Crash test in VM or test bed | Partial file system behavior and post-crash write ordering | All device or controller types |
| Power-loss test on representative hardware | Data survival across power cuts in tested configuration | Absolute guarantee across all hardware and firmware |

Fault-injection points should include:

1. After creating temporary file, before writing.
2. After a partial write.
3. After write completes, before `force`.
4. After `force(true)`, before rename.
5. After atomic move, before directory sync.
6. After directory sync, before returning response to caller.
7. After writing journal, before commit marker.
8. After commit marker, before checkpoint.

After each restart, verify checksums, generations, sizes, manifests, and business invariants. Do not merely check that the file exists; verify that the selected version is a committed version.

## 13. Selecting Durability Levels by Data Type

Not all files require the same synchronization level. They can be categorized:

| Data Type | Primary Concern | Design Direction |
|---|---|---|
| Regenerable cache | Performance, acceptable data loss | May skip forcing per write; rebuild on startup |
| Diagnostic logs | Retain key info, accept trailing loss | Flush in batches or force on defined intervals |
| Application config | Avoid truncated configs | Temp + write + `force(true)` + validate + atomic move; consider directory sync |
| Transaction journal | Never confirm commit before log is durable per protocol | Force at commit boundaries and test recovery |
| Critical snapshots | Content, metadata, and version name must stay consistent | Force file, publish via rename/manifest, sync directory metadata per platform |
| Recoverable data from another source | RPO and regeneration cost | Choose `force` frequency based on acceptable loss target |

Define your RPO (maximum acceptable data loss) and RTO (target recovery time). These two metrics guide `force` frequency, batch sizes, journaling, snapshots, and backups.

## 14. Checklist Before Claiming Data Is Durable

- Have application buffers been flushed or fully written?
- Are `flush` and `force`/`sync` clearly distinguished?
- Does synchronization need only file content or also file metadata?
- Are file size/EOF, permissions, or attributes part of the commit condition?
- If creating/renaming/deleting, which directory entries changed?
- Is parent directory synchronization needed per platform?
- Was the temporary file forced and closed before atomic move?
- Is `ATOMIC_MOVE` supported by the provider on the deployment file system?
- If directory forcing is not portable, are durability limits documented?
- Are journal and data files forced in the proper commit order?
- Are process crashes distinguished from power loss during testing?
- After recovery, does the application verify checksums, versions, and data invariants?

## Conclusion

`flush()` pushes data out of Java buffers; `FileChannel.force(false)` requests syncing file content; `force(true)` requests syncing both content and metadata of the file itself. Creating, renaming, or deleting a file also modifies directory entries, which are not automatically synced merely by forcing the file. For safe replacement, the typical order is writing a temporary file, forcing the file, closing and verifying, atomic move, and then syncing the directory using a platform-appropriate mechanism if durability requirements cover the filename. Final guarantees still depend on the file system, operating system, controller, and device, so test in the actual deployment environment and state remaining limitations honestly.
