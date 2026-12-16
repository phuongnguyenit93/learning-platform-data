# Distinguishing Between New Data Visibility and Crash Durability

## 1. Two Different Questions When Writing Data

An application writing data to a file typically needs to answer two questions:

1. **Is the new data visible yet?** Can another reader thread or another process observe the newly written content?
2. **Is the new data durable yet?** If the process terminates abruptly, the operating system reboots, or the machine loses power, will that content still exist?

These two questions are related but not synonymous. A write may already be readable by another process while the data still resides only in the operating system or device cache. If power is lost before the data is synchronized, the content that was just seen may disappear after a reboot.

Conversely, a write may already be synchronized to the device, yet another application has not been notified that the new version has been published. In that case, the data may be durable, but it has not yet been selected as the current version.

When designing file persistence in Java, it is essential to clearly distinguish:

- **Visibility:** when and under what conditions a reader can observe new data.
- **Durability:** the level of guarantee that data remains intact after a defined class of failure.
- **Atomicity:** whether a reader observes a change as one complete step or may observe an intermediate state.
- **Consistency:** whether the read data satisfies structural rules and business invariants.

An operation may achieve one property without achieving the others. For example, `flush()` can push data out of a Java buffer so another reader can observe it, without guaranteeing that the data survives power loss.

## 2. Which Buffer Layers Does Data Pass Through?

When a Java application writes to a file, data may pass through multiple layers:

~~~text
Application
  |
  | write()
  v
Java buffer
  |
  | flush()
  v
OS I/O call
  |
  v
Page cache / OS buffer
  |
  | force() / sync()
  v
Driver and storage controller
  |
  v
Device cache
  |
  v
Non-volatile storage across power loss
~~~

Not every operating system or device has each layer in this exact form. Some layers may be merged, bypassed, or implemented differently. However, the diagram illustrates why completing `write()` at the Java layer does not by itself prove that the data is on durable storage media.

The layers to distinguish are:

- **Application buffer:** for example, `BufferedWriter` or `BufferedOutputStream`, which holds data in the heap before passing it down to the underlying layer.
- **Operating system buffer:** the operating system may accept data into the page cache and defer physical writes.
- **Device cache:** an SSD, disk drive, or controller may acknowledge a write while the data is still in the device cache.
- **Durable medium:** storage designed to retain data when power is cut, subject to device characteristics and configuration.

A synchronization command can only issue a request within the scope supported by the API, operating system, driver, and device. No Java call can turn a non-compliant device or file system into an unconditionally durable store.

## 3. When Does a Reader See New Data?

Consider an application using `BufferedWriter` to write a text file:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeStatus(Path path, String status) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(status);
        writer.newLine();
        writer.flush();
    }
}
~~~

`writer.write()` may update only the character buffer. Before flushing, a reader opening the file via another stream may not see the data still residing in the Java buffer.

After `writer.flush()`, the data is pushed through the writer to the underlying stream and the operating system. On a typical local file system, another reader can usually observe the new content once the corresponding write operations complete. However, this does not establish an atomic publication protocol for the entire file, nor does it guarantee consistency across all network file systems or caching modes.

If a writer replaces the entire file by truncating and rewriting it, a reader may open the file while the new content is only partially written. The reader might observe an empty file, a new header with an incomplete payload, or a partial record.

Therefore, two goals must be separated:

- **Pushing data so a reader can observe it:** use flush at the buffer layer along with an appropriate reader/writer synchronization protocol.
- **Publishing a complete version:** write to a temporary file, verify it, and perform an atomic rename if supported by the provider.

## 4. `flush()`, `close()`, and `force()` Are Not the Same

| Operation | Primary Effect | Guarantees Protection Against Power Loss? |
| --- | --- | --- |
| `flush()` | Pushes data from the current layer's buffer to the underlying layer | No |
| `close()` | Ends resource usage; many streams/writers flush before closing | Not by itself |
| `FileChannel.force(false)` | Requests synchronization of modified file content | Durability request for content according to platform capability |
| `FileChannel.force(true)` | Requests synchronization of modified file content and metadata | Stronger for file metadata, but does not cover all directory metadata |
| `FileDescriptor.sync()` | Requests synchronization of modified data and metadata for the file descriptor | Synchronization request according to OS/device capability |
| `StandardOpenOption.DSYNC` | Requests that content updates be written synchronously | Applies per update; I/O cost may be high |
| `StandardOpenOption.SYNC` | Requests that content and metadata updates be written synchronously | Applies per update; I/O cost may be high |

### 4.1. `flush()`

`flush()` belongs to buffered abstractions such as `BufferedWriter`, `BufferedOutputStream`, or certain other writers/streams.

It pushes data from that layer's buffer down to the underlying layer. The underlying layer may continue using the operating system's buffers. Thus, `flush()` typically helps make data visible sooner to another reader on a local file system, but it is not a physical synchronization command.

Example:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("READY");
    writer.flush();

    // Data has been pushed out of the writer's buffer.
    // There is no guarantee that the data is durable across power loss.
}
~~~

### 4.2. `close()`

Closing a `BufferedWriter` or `BufferedOutputStream` normally completes flushing its buffer before closing the underlying resource. However, `close()` does not mean the operating system has durably synchronized all data to the device.

An error during `close()` can be a real write error—for example, out-of-space or an I/O error occurring when the final buffer is flushed. Therefore, use try-with-resources and do not ignore `IOException` thrown during closing.

Convenience methods such as `Files.write()` and `Files.writeString()` manage opening and closing resources according to their contracts, but they do not guarantee that data has been forced to the device before returning. If durability is part of the storage contract, use `FileChannel` or `FileDescriptor` to explicitly request synchronization.

### 4.3. `FileChannel.force()`

`FileChannel.force(boolean metaData)` requests that the operating system synchronize file updates made through the channel to the storage device according to platform capabilities.

- `force(false)` requests synchronization of file content.
- `force(true)` requests synchronization of both file content and metadata, such as information needed to access the new content.

For files residing on local storage devices, the API provides stronger guarantees than `flush()` or `close()` alone. For files not on local devices, Java does not provide the same level of guarantee; behavior depends on the provider and storage system.

`force()` is also not a multi-file transaction. If an application updates data, an index, and a manifest separately, it must define the synchronization order and commit point for the entire workflow.

## 5. Synchronizing with `FileChannel.force(true)`

Example of writing bytes to a file and requesting synchronization of both content and metadata:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeDurably(Path path, byte[] data) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(data);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("No progress when writing file");
            }
        }

        channel.force(true);
    }
}
~~~

The code writes the entire buffer before calling `force()`. If `write()` writes only part of the buffer, the loop continues with the remaining bytes. If `force()` throws `IOException`, the method reports failure; the caller must not publish the data as if the operation had achieved the required durability level.

`force(true)` only requests synchronization of file updates made through this channel according to the API contract. It does not replace:

- Locking to coordinate concurrent writers.
- Checksum or record structure verification.
- Atomic writes when replacing a file currently in use by readers.
- Synchronizing metadata of the containing directory after a rename.
- Verifying whether the device and file system actually honor synchronization requests.

## 6. Synchronizing with `FileDescriptor.sync()`

With `FileOutputStream`, you can call `getFD().sync()` after pushing data out of the Java buffer:

~~~java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] data) throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream out = new BufferedOutputStream(file)) {

        out.write(data);
        out.flush();
        file.getFD().sync();
    }
}
~~~

The order matters:

1. Write data to `BufferedOutputStream`.
2. Call `flush()` to push data out of the Java buffer.
3. Call `FileDescriptor.sync()` to request synchronization of updates on the file descriptor.
4. Close the streams.

If `sync()` is called before `flush()`, data still sitting in the Java buffer may not have been passed down to the file descriptor yet and therefore will not be included in what `sync()` processes.

In Java NIO, `FileChannel.force(true)` is usually more suitable when the application already works directly with `FileChannel`. Both approaches issue synchronization requests down to the storage layer, though details and support depend on the operating system and provider.

Additionally, `StandardOpenOption.DSYNC` and `StandardOpenOption.SYNC` can be passed when opening a channel to request synchronous writes per operation. `DSYNC` focuses on content; `SYNC` includes both content and metadata. They can significantly reduce throughput because each update may wait for synchronous I/O. Measure on the actual provider and choose between per-write synchronization and batching multiple writes followed by `force()`.

## 7. Visibility Does Not Imply a Complete Record

Suppose an application writes a record consisting of a header, length, and payload:

~~~text
[magic][version][length][payload][checksum]
~~~

If the writer writes each part sequentially and a reader reads concurrently, the reader might observe the new header and length before the full payload is written. A reader must not assume that a file with size greater than 0 contains a complete record.

A record format should define clear rules for determining completeness:

- A header with `magic` and `version` to identify the format.
- A `length` field bounding valid payload size.
- A `checksum` to detect modified or truncated payloads.
- A commit marker or journal state to determine whether the record has been published.
- Readers accepting a record only after verifying sufficient bytes and full integrity.

For an append-only log, the final record may be truncated if a failure occurs mid-write. On startup, the application can scan from the beginning to the last valid record, verify length and checksum, and ignore or truncate the uncommitted tail according to a defined policy.

You should not rely on EOF alone to conclude that the last record is valid. EOF appearing inside a header or payload can be evidence of an interrupted write.

## 8. Publishing Snapshots via Temporary Files and Atomic Move

One way to reduce the chance of readers seeing a partially written file is to write the snapshot to a temporary file in the same directory. After finishing the write and synchronizing the content, the application renames the temporary file to the published name.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishSnapshot(Path target, byte[] snapshot) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    if (parent == null) {
        throw new IOException("Cannot determine parent directory");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".snapshot-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(snapshot);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("No progress when writing snapshot");
                }
            }

            channel.force(true);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Provider does not support atomic snapshot publication", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

The workflow consists of these stages:

1. Create a temporary file in the same directory as the target.
2. Write the entire snapshot to the temporary file.
3. Call `force(true)` on the temporary file.
4. Close the channel.
5. Publish via atomic move.
6. Clean up the temporary file if publication did not succeed.

If atomic move is supported, the filename change can be observed as a single step: a reader opening the target name before publication sees the old version; a reader opening it after publication sees the new version. A reader that already holds an open file handle to the old version may continue reading the old content depending on operating system behavior.

There is an important caveat: when using `ATOMIC_MOVE`, other options may be ignored, and behavior when the target already exists depends on the provider. Do not assume that `ATOMIC_MOVE` combined with `REPLACE_EXISTING` behaves identically across all operating systems. Test on the deployment provider; alternatively, use unique generation names to avoid replacing an existing target filename.

Atomic move solves how the name is published, not synchronizing directory metadata to the device. To increase rename durability across power loss, the application must also synchronize the parent directory using a platform-appropriate mechanism. Java SE does not provide a portable way to guarantee directory `fsync` across all providers; some systems allow opening a directory with `FileChannel` and calling `force()`, while other systems or providers reject it.

## 9. Commit Ordering When Both Visibility and Durability Are Required

A snapshot workflow needs two distinct milestones:

- **Durable content milestone:** the temporary file's data has been forced.
- **Publication milestone:** the target filename has been atomically updated.

A common sequence is:

~~~text
Create temp
   |
   v
Write full payload
   |
   v
Verify length / checksum
   |
   v
force(true) on temp
   |
   v
close temp
   |
   v
ATOMIC_MOVE temp -> target
   |
   v
Sync parent directory if supported by platform and required for durability
   |
   v
Report commit success to caller
~~~

Why is this order necessary?

- If published before writing finishes, a reader could open an incomplete version.
- If moved before `force()`, the new name could be published while its content has not yet been requested to synchronize.
- If the file is forced but the move has not occurred yet, the temporary file may be durable, yet readers are still using the old version.
- If the move succeeds but the parent directory is not synchronized, the state of the filename after power loss may depend on the file system.

This is a design pattern, not a uniform guarantee across all platforms. You must test atomic move behavior and directory synchronization mechanisms on the target system.

## 10. Visibility Across Threads and Across Processes

There are multiple reader scopes:

| Reader | What Must Be Considered |
| --- | --- |
| Same writer thread | May see data in memory even before it is written to the file |
| Another thread in the same JVM | Requires coordination via synchronization, locks, or a state-publication mechanism |
| Another process on the same machine | Requires considering buffers, page cache, file system rules, and locking protocols |
| Another machine over a network file system | Caching and consistency depend on protocol, server, and mount options |

The Java Memory Model governs inter-thread visibility for data in Java memory. It does not turn `write()` into a durable disk operation, nor does it replace synchronization protocols for files shared across multiple processes.

Similarly, `synchronized` only coordinates threads sharing a monitor within a single JVM. It does not lock other processes. If multiple processes update a file concurrently, an inter-process mechanism such as `FileLock` is required, and every writer must follow the same protocol.

`FileLock` helps coordinate access within the locking scope supported by the provider. It does not make data durable, does not guarantee that external programs respect the lock, and does not replace `force()`.

## 11. Append Logs: When Can New Data Be Considered Committed?

With append-only logs, applications often want to add a record without rewriting the entire file. It is necessary to clearly define when a record is considered complete.

A record may have the following structure:

~~~text
+----------+---------+----------+---------+----------+
| Magic    | Version | Length   | Payload | Checksum |
+----------+---------+----------+---------+----------+
~~~

A write workflow may be:

1. Serialize the record into a buffer or staging area.
2. Compute `length` and `checksum`.
3. Write the complete header and payload.
4. Call `force()` according to the durability policy.
5. Only after `force()` succeeds, report to the caller that the record has reached the chosen commit milestone.

If multiple records are written in a batch, you can call `force()` once for the entire batch to increase throughput. In return, if a failure occurs before the next `force()`, all records in the batch since the previous sync may be lost. This is a data-loss window that must be explicitly stated in the design.

A single `write()` or append call does not guarantee that the entire record is an atomic unit when multiple writers operate concurrently. A single writer, locking, or an appropriate record/commit protocol is required. Never allow two processes to append fields of a record without coordination.

## 12. Choosing a Durability Policy Based on Business Requirements

Synchronizing after every operation can reduce throughput and increase latency. Not all data requires the same level of guarantee.

| Level | Behavior | Accepted Risk |
| --- | --- | --- |
| Best effort | Write and close stream without requesting `force` | Most recent data may be lost if the OS or machine fails |
| Flush for visibility | Flush Java buffers after each record or batch | Readers may see data, but data can still be lost on power failure |
| Force per batch | Write multiple records, then `force` once | Records in the batch may be lost if failure occurs before `force` |
| Force per record | `force` after every record commit | Higher write latency; smaller data-loss window |
| Snapshot publish | Write temp, `force`, atomic move, sync directory if supported | Readers see complete versions; durability depends on provider and device |

Choose the level based on:

- Business value of the data.
- Maximum acceptable data loss (RPO).
- Maximum acceptable write latency.
- Number of records in a batch.
- Capabilities of the file system and device.
- Backup, replication, and recovery mechanisms.

For example, a regenerable cache can usually accept best effort. Transaction logs or state confirmed to users may need `force()` before returning success. Configuration snapshots may fit temp + `force` + atomic publish.

## 13. State Table When Failures Occur

Suppose an application replaces `state.dat` with a new snapshot:

| Failure Timing | Possible State After Restart |
| --- | --- |
| Before creating temporary file | The old target remains the published version |
| While writing temporary file | The old target remains; the temporary file may be incomplete |
| After write, before `force` | The temporary file may not be durable yet |
| After `force`, before move | The temporary file has been requested to sync; the old target remains published |
| During atomic move | Under the atomic move contract, the target name should not expose a partial rename; state after power loss still depends on metadata durability |
| After move, before directory sync | The new version is visible while the system is running; after power loss, the outcome of the directory change may be uncertain |
| After directory sync succeeds | Stronger guarantee for filename publication, within the scope of a compliant file system and device |

Do not interpret this table as a universal recovery guarantee. It is a model for design and testing. Always specify the failure type: process kill, kernel panic, machine reset, power loss, or device failure each have different impact scopes.

## 14. What `force()` Does Not Solve

`force(true)` is very useful, but it does not replace an entire durability design:

- It does not verify that content is business-valid.
- It does not repair a previously partially written record.
- It does not create multi-file transactions.
- It does not prevent two writers from overwriting each other's data.
- It does not guarantee that a rename is durable if directory metadata has not been synchronized.
- It does not guarantee that a network file system server has persisted data to durable media as the application expects.
- It does not protect against device failures or controllers lying about flush completion.
- It does not replace backups or independent replicas.

If a device has an unprotected write cache during power loss, or if firmware fails to honor flush commands, software may fail to achieve expected durability. You must consider drive type, cache configuration, controller, file system, and deployment platform.

## 15. Handling Errors During `flush()`, `force()`, or `close()`

Every write and sync step can throw `IOException`. Never simply log the error and return success.

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND)) {

    ByteBuffer buffer = ByteBuffer.wrap(recordBytes);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("Unable to make progress writing record");
        }
    }

    channel.force(true);
}
// Only report commit after the try block completes normally.
~~~

If `write()` or `force()` fails:

- Do not confirm that the record has reached the required durability milestone.
- Record the path, operation, and error cause.
- Determine whether the file might contain an incomplete record.
- Preserve backups or previous snapshots.
- On startup, verify structure and checksums before continuing to append.

If `close()` throws an error, try-with-resources will propagate it or attach it as a suppressed exception if the `try` body already threw a primary exception. Preserve suppressed exception details when logging and diagnosing.

Do not automatically retry an append operation without knowing how many bytes the previous write wrote. Retrying the entire record can create duplicate records. You need an ID/idempotency key or recovery rules to determine whether the record was already committed.

## 16. Testing Visibility and Durability

Conventional tests can verify part of the behavior, but they cannot fully prove power-loss survival.

Recommended test groups:

| Test | What to Verify |
| --- | --- |
| Write then read in same process | Reader sees data after flush/close according to protocol |
| Concurrent reader/writer threads | No intermediate states observed outside contract |
| Two processes on same machine | Locking and publication protocols work |
| Reader opens before atomic move | Understand how readers retain the old file handle |
| Reader opens after atomic move | Observes the newly published version |
| Kill process while writing temp | Old target remains readable; incomplete temp is detected |
| `force` failure | Caller does not receive commit success |
| Atomic move unsupported | Application fails clearly if atomicity is mandatory |
| Files or directories on different file systems | `force`/move behavior verified on actual provider |
| Recovery after reboot or simulated crash | Data and metadata verified after system restart |

`Runtime.halt()` or killing a process only simulates process termination; it does not simulate power loss because the kernel and page cache remain active. Testing power-loss durability requires a test environment capable of resetting a VM/device or suitable fault injection. Never perform power-loss testing on production machines or production data.

Additionally, measure:

- Separate latencies for `write`, `flush`, and `force`.
- Throughput with per-record `force` versus per-batch `force`.
- Batch size and data-loss window.
- Rates of I/O errors, out-of-space errors, and sync failures.
- Recovery time and number of records discarded after a crash.

## 17. Example Repository Commit Contract Design

A repository can clearly define when a write method returns success:

~~~java
interface SnapshotRepository {
    // When returning normally, the snapshot has been written and force has been requested and completed.
    // Actual durability depends on the provider and device.
    void save(Snapshot snapshot) throws IOException;
}
~~~

The contract should answer:

- When is data considered committed?
- From what point can another reader observe the new version?
- Are temporary files and atomic moves used?
- Is content forced before publication?
- Is the parent directory synchronized after publication, and which platforms support it?
- If `save` throws an error, is the old target preserved?
- Can the caller safely retry?
- How is a complete snapshot identified on startup?

A method name like `save()` or the fact that it returns does not by itself describe the durability level. The API contract and operational documentation must clearly state the guarantees callers can rely upon.

## 18. Design Checklist

| Question | Required Outcome |
| --- | --- |
| Have visibility and durability been distinguished? | Separate visibility and commit milestones |
| How are Java buffers handled? | Flushed before reader observation is needed or before sync |
| Is `force` required? | Choose `force(false)`, `force(true)`, or `sync` as required |
| Are multiple files updated? | Journal, manifest, or commit protocol in place |
| Could readers see a partially written file? | Temp + publish or record framing in place |
| Is atomic move used? | Provider and existing-target behavior tested |
| Is directory sync required? | Platform mechanism and portability limits identified |
| Are there multiple writers? | Locking or single writer in place |
| Can append be partially written? | Length, checksum, and log tail recovery in place |
| Can retries create duplicate records? | ID or idempotency rules in place |
| Have `force`/`close` failures been tested? | Never report success when sync fails |
| Has post-crash/reboot recovery been tested? | Test coverage in a corresponding environment |
| Does the device meet durability requirements? | File system, controller, and cache verified |

A durable file persistence application must know precisely when data has only been written to a buffer, when readers can observe it, and when the application can confirm a commit under its chosen policy. By separating visibility, atomicity, and durability, and combining `flush`, `force`, locking, atomic publication, and failure testing, the system will behave predictably when processes or machines fail.
