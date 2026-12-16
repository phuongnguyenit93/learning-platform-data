# The Role of `FileChannel.force` and `FileDescriptor.sync`

A successful write call in Java does not necessarily mean data is durably stored on the storage device. Bytes may still reside in application buffers, the operating system page cache, or the device write cache. If the process terminates, the OS reboots, or power is lost before these layers are synchronized, newly written data may be lost.

Java provides two commonly used APIs to request file synchronization: `FileChannel.force(boolean metaData)` and `FileDescriptor.sync()`. Both aim to push written changes down to the storage device according to the platform's contract. They differ in usage and level of control: `FileChannel.force` allows choosing whether to request metadata synchronization; `FileDescriptor.sync` synchronizes modified data and attributes associated with the file descriptor.

To use these two APIs properly, distinguish them from stream `flush()` and resource `close()`. `flush()` primarily pushes data out of application buffers; `close()` finalizes and releases resources; `force()` or `sync()` requests data synchronization at the storage layer. These operations do not substitute for each other and do not automatically create atomic transactions across multiple files.

## 1. Why Is Data Synchronization Needed?

The path of a write typically spans multiple layers:

```text
Java application
  |  BufferedOutputStream / BufferedWriter / ByteBuffer
  v
Operating system
  |  page cache, dirty pages, writeback
  v
Controller / storage device
  |  write cache, flush command
  v
Storage medium
```

When an application calls `write()`, data may only be copied into a buffer inside the JVM. When the buffer is flushed, data is handed off to the underlying stream or channel, typically the operating system. The kernel may hold bytes in the page cache and write them down to the device later. The device may also accept bytes into its own cache before writing to non-volatile storage media.

Therefore, there are several distinct milestones:

1. Bytes have been created in application memory.
2. Bytes have left application buffers and been passed to the underlying I/O layer.
3. The operating system has accepted the changes into its cache.
4. A synchronization request has been issued and completed according to the API contract.
5. The storage device has fulfilled its durable write commitment.

Applications typically cannot observe each hardware layer directly. They can request synchronization using `force` or `sync`, and then rely on the contract of the operating system, file system, and device. This forms the basis for determining when to inform the caller that a transaction has been durably saved under the application's commitment level.

## 2. Distinguishing `flush`, `close`, `force`, and `sync`

| Operation | Primary Layer Affected | Meaning |
|---|---|---|
| `flush()` | Application buffer | Pushes bytes/characters held in the buffer down to the underlying stream |
| `close()` | Java resource and I/O layer | Completes stream, usually flushes buffers, then releases resources |
| `FileChannel.force(false)` | File channel and storage system | Requests syncing file content; metadata not needed to read it back may not be synced |
| `FileChannel.force(true)` | File channel and storage system | Requests syncing both file content and metadata |
| `FileDescriptor.sync()` | File descriptor and storage system | Requests syncing data and attribute changes associated with the descriptor |

For example, `BufferedOutputStream.flush()` is not synonymous with `FileDescriptor.sync()`. Flushing may only transfer bytes from the Java buffer to `FileOutputStream`; data can still sit in the page cache. If the application needs synchronization, it must call `sync()` after flushing.

Similarly, closing `FileOutputStream` or `FileChannel` is not a commitment that all changes have been durably written to the device. Closing resources is necessary to release handles and finalize I/O layers, but when business requirements demand durability at a specific point, call the synchronization API explicitly before confirming success.

## 3. What Does `FileChannel.force(boolean metaData)` Do?

`FileChannel.force(boolean metaData)` requests writing changes made to the file associated with the channel down to the storage device. The `metaData` parameter controls metadata synchronization:

- `force(false)`: requests synchronization of file content. Metadata not strictly needed to read the content back may not be synchronized.
- `force(true)`: requests synchronization of both file content and metadata.

Metadata may include file size, modification timestamps, and other file attributes. When creating or extending a file, metadata such as file size can be essential to read the content back. When you want to request syncing both the content and metadata of the file itself, use `force(true)`.

Under Java's contract, for files residing on a local storage device, when `force` returns, updates made to the file through the channel since it was created or since the last `force` call have been written to the device. For files not on local storage devices, Java does not provide the same guarantee. Specific behavior also depends on the provider and platform.

Understand the scope properly: `force` is called on a channel bound to that file; do not assume one channel syncs concurrent updates from other writers or memory-mapped regions. If modifying data via `MappedByteBuffer`, the API for the mapped region is `MappedByteBuffer.force()`. When multiple objects access the same file, the application still needs synchronization rules and a clear commit boundary.

### Example: Writing and Forcing with `FileChannel`

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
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

The loop ensures all bytes in the buffer are written because a single `write` call may consume fewer bytes than remain. `force(true)` is invoked after writing completes and before the channel is closed. If writing or forcing throws `IOException`, the method must not report success to the caller.

The example uses `TRUNCATE_EXISTING`, so it replaces old content immediately upon opening. For important files where old versions must be preserved on failure, write to a temporary file, force the temporary file, validate it, and publish via a safe replacement workflow.

## 4. When to Choose `force(false)` vs. `force(true)`?

Choose the parameter based on metadata commitments:

| Scenario | Typically Considered Option | Explanation |
|---|---|---|
| Appending to an existing file where metadata need not be synced at every commit | `force(false)` | Focuses on content; non-essential metadata may be written later |
| Creating a new file or changing file size | `force(true)` | Requests syncing both file content and metadata |
| Writing a complete snapshot before publication | `force(true)` | Ensures snapshot content and metadata are synced before the move step |
| Batch logging | `force(false)` or `force(true)` depending on format and contract | Determine which metadata must be durable to read back properly |
| Unsure which metadata is important | `force(true)` is the safer choice | May incur higher I/O cost |

`force(false)` does not mean metadata is guaranteed not to be written; it only refrains from requesting synchronization of metadata unnecessary to read content back. The provider may still write more than the bare minimum of metadata.

If the application relies on file size, filename, or other metadata for recovery, determine separately at which step each must be synchronized. `force(true)` syncs the file's own metadata, but it does not automatically sync parent directory entries after create, rename, or delete operations.

## 5. What Does `FileDescriptor.sync()` Do?

`FileDescriptor` represents the underlying platform descriptor of an open file. `FileOutputStream.getFD()` returns the stream's descriptor. Calling `sync()` requests synchronizing system buffers so modified data and relevant file attributes are written to the storage device.

The method takes no boolean parameter. Unlike `FileChannel.force`, the caller cannot selectively choose content vs. metadata via an argument. `sync()` can throw `SyncFailedException`, a subclass of `IOException`, if the system cannot synchronize.

### Example with `FileOutputStream`

```java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] bytes) throws IOException {
    try (FileOutputStream out = new FileOutputStream(path.toFile())) {
        out.write(bytes);
        out.getFD().sync();
    }
}
```

`FileOutputStream` does not add an application-level byte buffer like `BufferedOutputStream`, so `sync` can be called directly after `write`. Data may still be cached by the kernel or device, and `sync` asks system layers to perform synchronization per the platform contract.

### Using with `BufferedOutputStream`

If there is a buffering layer above `FileOutputStream`, flush it before calling `sync`:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void bufferedWriteAndSync(Path path, byte[] bytes)
        throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream out = new BufferedOutputStream(file)) {
        out.write(bytes);
        out.flush();
        file.getFD().sync();
    }
}
```

The two resources are declared in order `file` then `out`, so try-with-resources closes `out` first, then `file`. Calling `flush()` moves bytes out of `BufferedOutputStream`'s buffer before `sync()` requests descriptor synchronization. Do not write additional bytes after `sync()` if the caller expects the just-written batch to be durable; any subsequent bytes require a new sync call according to the corresponding commitment.

## 6. Comparing `FileChannel.force` and `FileDescriptor.sync`

| Criterion | `FileChannel.force(boolean)` | `FileDescriptor.sync()` |
|---|---|---|
| Invoked on | `FileChannel` | `FileDescriptor` |
| Parameters | `true` or `false` | None |
| Metadata control | Can choose whether to request metadata sync | Syncs modified data and attributes tied to descriptor |
| Typical acquisition | `FileChannel.open(...)` | `FileOutputStream.getFD()` or `RandomAccessFile.getFD()` |
| Suitable use cases | NIO, `ByteBuffer`, positional I/O, channels | Streams built on `FileOutputStream` or `RandomAccessFile` |
| Error | `IOException` | `SyncFailedException`/`IOException` |

The two APIs serve similar goals, but do not mechanically invoke both after every write. Choose the API tied to the abstraction your application already uses. If writing via `FileChannel`, call `force`; if writing via `FileOutputStream` and accessing the descriptor, call `getFD().sync()` after flushing any outer wrappers.

`FileOutputStream.getChannel()` returns a channel tied to the same file descriptor. The two objects share the underlying resource; do not manage their positions or lifecycles as if they were two independent files. Choose one primary write path and synchronize through that abstraction.

## 7. `RandomAccessFile` Can Also Synchronize

`RandomAccessFile` exposes `getFD()`, so `sync()` can be called after writing:

```java
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Path;

static void updateAndSync(Path path, long offset, long value)
        throws IOException {
    try (RandomAccessFile file = new RandomAccessFile(path.toFile(), "rw")) {
        file.seek(offset);
        file.writeLong(value);
        file.getFD().sync();
    }
}
```

This example illustrates the `seek`, write, and sync order. It does not solve multi-field record writes being interrupted if the process stops mid-way; `sync()` does not turn multiple writes into an atomic transaction. If multiple threads or processes update the same region, locks or a revision/transaction protocol are needed.

## 8. Application Buffers Must Be Flushed Before Syncing

A common bug is calling `force` or `sync` while data still resides in application buffers. For example:

```java
BufferedOutputStream out = new BufferedOutputStream(fileOutputStream);
out.write(payload);
fileOutputStream.getFD().sync(); // Wrong order if payload remains in out buffer.
```

In this case, `sync()` can only synchronize data that has reached the file descriptor. Bytes that have not yet left `BufferedOutputStream` have not been transferred to the descriptor. The correct order is:

```java
out.write(payload);
out.flush();
fileOutputStream.getFD().sync();
```

With `BufferedWriter`, flush the writer to push characters through the encoder to the byte stream, flush any byte buffers if present, and then call `sync`. With a `FileChannel` writing directly from a `ByteBuffer` without an enclosing `BufferedOutputStream`, simply write the full buffer to the channel and call `force`.

If a streaming codec maintains internal buffers, the codec must finish or flush its own buffers before returning; the storage layer is responsible for `force`/`sync` at commit boundaries. Layer contracts should specify who flushes which buffer.

## 9. Batch Synchronization and Commit Boundaries

Calling `force` or `sync` after every byte or small record can severely reduce throughput. A log can batch multiple records, write a commit marker, and synchronize once:

```java
writeRecord(channel, firstRecord);
writeRecord(channel, secondRecord);
writeCommitMarker(channel, transactionId);
channel.force(true);
acknowledgeTransaction(transactionId);
```

This is the conceptual order: write full transaction content, write confirmation marker, synchronize, and only then return success. A real format requires sequence numbers, lengths, checksums, and a way to bind the marker to the exact transaction. On startup, the application only applies transactions that have all records and a valid commit marker.

If a batch contains multiple transactions, identify precisely which transactions were confirmed after the `force`. If `force` fails, do not return success for any transaction dependent on that batch until a recovery procedure determines its state. Callers may retry, so business operations should be idempotent or carry transaction IDs to prevent double application.

Two metrics are commonly used to express requirements:

- **RPO (Recovery Point Objective):** the maximum amount of data acceptable to lose when a failure occurs.
- **RTO (Recovery Time Objective):** the target duration to recover the service.

A lower RPO generally requires more frequent synchronization at the cost of higher I/O overhead. A low RTO may require periodic snapshots and bounded logs to avoid replaying too much data.

## 10. `SYNC` and `DSYNC` When Opening Files

In addition to on-demand synchronization calls, Java provides `StandardOpenOption.SYNC` and `StandardOpenOption.DSYNC`:

- `SYNC` requests that updates to file content and metadata be written synchronously.
- `DSYNC` requests synchronization of content and metadata needed to read the data back.

Example:

```java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.DSYNC)) {
    writeRecord(channel, recordBytes);
}
```

These options apply the synchronization policy to updates performed through the channel, which can increase the cost of each individual write. They are helpful when the application wants synchronous mode from open time. If batching multiple records and syncing once is preferred, opening a normal channel and calling `force` at commit boundaries is usually easier to control.

`SYNC`/`DSYNC` do not replace buffer flushing. If a `BufferedOutputStream` sits above the channel, it must still be flushed so bytes reach the channel before they can be synced. Support and cost also depend on the provider and file system.

## 11. File Synchronization Is Not Synonymous with Atomic Replacement

A snapshot write workflow typically requires both synchronization and publication:

1. Create a temporary file in the same directory as the target file.
2. Write all new bytes to the temporary file.
3. Flush application buffers.
4. Call `force(true)` or `sync()` on the temporary file.
5. Verify schema, version, and checksum.
6. Move the temporary file to the target name using `ATOMIC_MOVE` if supported by the provider.
7. Synchronize directory metadata if platform and durability requirements demand it.

`force` or `sync` addresses durability of the file data. `ATOMIC_MOVE` addresses atomicity of the publication operation per provider support. Calling `force` does not make a rename atomic; calling atomic move does not prove directory metadata is durable across power loss.

When using `Files.move` with `ATOMIC_MOVE`, Java specifies that other options are ignored; if the target exists, replacement behavior depends on the provider. Test on the target file system and never silently fall back to copy/delete when atomicity is mandatory.

## 12. Directory Metadata Is a Separate Concern

`FileChannel.force(true)` requests synchronization of the file's own content and metadata. It does not automatically synchronize the directory entry holding the filename. Creating, renaming, or deleting a file modifies directory metadata.

If the application must guarantee that the new filename still exists after power loss, some operating systems/file systems require syncing the parent directory after a rename. Java NIO does not have a portable, uniform API to `fsync` directories across all platforms. A platform-specific mechanism or an appropriate generation/manifest protocol for the deployment platform may be required.

Therefore, state guarantees accurately: file data synchronization was requested; the rename was performed atomically by the provider; whether directory metadata is synchronized depends on the implemented platform mechanism. Never claim absolute durability from a single `force(true)` call.

## 13. Device Caches and Hardware Limits

After the OS sends write commands, the controller or device may hold data in its own cache. If that cache is volatile, power loss can discard data even after the application received a lower-layer write completion.

Operating systems and drivers can issue flush commands or equivalents to ask the device to finish writing. Some devices and controllers have power-loss protection via capacitors or backup power. Final guarantees depend on firmware and faithful device compliance with the protocol.

Not all devices have the same cache policy. For critical data, verify the SSD/HDD model, controller, RAID cache, write cache configuration, and power-loss protection of the deployment environment. Java can only issue synchronization requests via its API; it cannot fix lying firmware or protect a physically failing device.

## 14. Synchronization on Network File Systems

The contracts for `FileChannel.force` and `FileDescriptor.sync` do not yield identical guarantees for all storage types. Java explicitly states there is no equivalent guarantee for files not located on local storage devices. With NFS, SMB, or storage gateways, outcomes also depend on the protocol, server, mount options, client caches, and how the server acknowledges writes.

If deploying on a network file system, verify:

- Does the server acknowledge writes when bytes are in RAM or when durable on the device?
- How are client synchronization requests forwarded and executed?
- Can client caches return stale data after another writer updates the file?
- Are renames atomic within the same export/share?
- Are file locks supported and coordinated across clients?

Do not extrapolate local disk results to infer durability on network file systems. Test and consult the documentation of the exact storage system.

## 15. Handling Synchronization Failures

`FileChannel.force` can throw `IOException`. `FileDescriptor.sync` can throw `SyncFailedException`. These errors must be treated as synchronization step failures; the application must not confirm that data is durable.

Example handling at the repository layer:

```java
try {
    writeBatch(channel, batch);
    channel.force(true);
    markCommitted(batch.id());
} catch (IOException error) {
    markCommitUncertain(batch.id());
    throw error;
}
```

`markCommitUncertain` represents recording an inconclusive status; it should not overwrite or assume the transaction completely failed. If an error occurs during `force`, part or all of the data may have been written to the device without the caller receiving confirmation. On startup, inspect the journal, commit markers, and checksums to determine the actual state.

Do not catch and ignore `IOException` and continue as if the transaction succeeded. Also avoid blindly retrying non-idempotent operations; use transaction IDs, sequences, or state inspection before replaying.

## 16. Testing Durability and Stopping Points

Testing must distinguish process failures from OS failures or power loss. Killing a process does not halt the kernel; the page cache can still be written back afterward. Thus, process-crash testing does not prove power-loss resilience.

Points to test:

| Stopping/Failure Point | What to Verify |
|---|---|
| Before flushing application buffer | Data is unconfirmed; subsequent startup does not apply partial writes |
| After flush, before `force`/`sync` | Data is not treated as durable merely because the stream was flushed |
| Mid-write | Parser detects incomplete record/file and stops according to policy |
| `force`/`sync` throws error | Caller does not receive success acknowledgement; state checked during recovery |
| After `force`, before atomic move | Temp file may be valid, but not yet published |
| After move, before directory sync (if needed) | Check filename recovery behavior on target file system |
| Two concurrent writers | Locks or revisions prevent lost updates |
| Device/network storage returns error | Errors propagate and are not masked |

Use temporary directories for regular I/O tests, inject errors at each step, and restart the process to verify the protocol. True power-loss testing requires controlled hardware environments or evidence from storage/file system vendors; it cannot be fully simulated merely by throwing exceptions in the JVM.

## 17. Choosing the API Based on How the Application Writes

| Write Method | Typical Sync API | Order |
|---|---|---|
| `FileChannel` + `ByteBuffer` | `channel.force(true/false)` | Write full buffer → force → acknowledge |
| `FileOutputStream` | `out.getFD().sync()` | Write bytes → sync → acknowledge |
| `BufferedOutputStream` wrapping `FileOutputStream` | `file.getFD().sync()` | Write → flush buffer → sync descriptor → acknowledge |
| `BufferedWriter` wrapping `OutputStreamWriter`/`FileOutputStream` | `file.getFD().sync()` | Write chars → flush writer/encoder → sync descriptor → acknowledge |
| `RandomAccessFile` | `file.getFD().sync()` | Seek/write → sync descriptor → acknowledge |
| `FileChannel` opened with `SYNC`/`DSYNC` | Per-update sync via channel | Open with option → write → handle per-write errors |

Choose a mechanism matching the abstraction in use. Avoid calling multiple sync APIs concurrently for the same batch without a clear reason and understanding of the cost. What matters is that bytes have left all application buffers, the synchronization operation has completed, and the caller receives success only after the defined commit boundary.

## 18. Design Checklist

Before confirming a write as durable, answer:

- Are there any buffer layers between the application and the channel/descriptor?
- Have all application buffers been flushed?
- Did the write consume the entire `ByteBuffer` or payload?
- Does only content need synchronization, or file metadata as well?
- Is `FileChannel.force` or `FileDescriptor.sync` being used, and why?
- How are `IOException`/`SyncFailedException` propagated?
- Is the file being created or renamed; does directory metadata need separate synchronization?
- Are there concurrent writers or readers?
- Is the device local or a network file system; what are the actual guarantees?
- Does the transaction have sequence/commit markers for post-failure recovery?
- Have process crashes been tested and power-loss behavior evaluated separately?

`FileChannel.force` fits direct NIO channel work where metadata sync granularity matters. `FileDescriptor.sync` fits descriptor-based streams like `FileOutputStream` or `RandomAccessFile`. Both serve to request system synchronization of written data, but must be placed after flushing application buffers and before confirming commit. To protect data across failures, combine the right API with framing, commit protocols, temporary file writes, atomic moves, directory metadata handling, and testing on the target storage platform.
