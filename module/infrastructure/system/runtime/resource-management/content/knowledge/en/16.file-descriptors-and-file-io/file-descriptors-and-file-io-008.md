# Boundaries Between Flush, Close, and Data Durability Requirements

## 1. Three Operations Solving Three Different Problems

In Java file I/O, **flush**, **close**, and **force/sync** often appear close together, yet they do not share the same meaning:

- **flush:** pushes data currently sitting in an I/O layer's buffer down to the underlying layer per the API contract.
- **close:** ends usage of a stream, channel, or file descriptor; buffered wrappers typically flush before closing the underlying resource.
- **force/sync:** requests the operating system to push file modifications down to storage according to the guarantees provided by the API and platform.

Calling **flush()** does not mean data rests safely on the storage device. Calling **close()** is also not automatically equivalent to **fsync**. If an application must confirm a transaction is durable before returning success, it must clearly define the durability point and use an appropriate API.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, file descriptors and file channels are resources with lifecycles. Applications must close them to avoid handle leaks while choosing data synchronization mechanisms that match acceptable data-loss requirements.

## 2. Data Path from Java to Storage

When writing a file, data can traverse multiple layers:

~~~mermaid
flowchart TD
    A[Application produces bytes/chars] --> B[Java Writer or OutputStream buffer]
    B --> C[write system call via file descriptor]
    C --> D[Kernel page cache]
    D --> E[Filesystem and writeback]
    E --> F[Device/controller cache]
    F --> G[Storage media]
    H[flush] -. pushes Java buffer .-> C
    I[close] -. closes stream/channel/descriptor .-> C
    J[force/sync] -. requests sync .-> E
~~~

Each layer has its own buffers and rules:

1. **Application buffer:** bytes/characters may still sit in **BufferedOutputStream**, **BufferedWriter**, encoders, or application-managed buffers.
2. **Kernel page cache:** after the write system call, data has usually been accepted by the kernel, though it may not yet be written to the device.
3. **Filesystem:** metadata, journal, and dirty pages may be written on a writeback schedule.
4. **Controller/device cache:** the storage device may have its own cache; guarantees depend on whether the device and system properly execute flush/barrier requests.
5. **Storage media:** where data must survive power loss if durability is required at that level.

Therefore, the question "has the file been written?" must be clarified: written to the Java buffer, accepted by the kernel, synchronized by the filesystem, or acknowledged by storage per platform semantics?

## 3. What Does flush() Do?

The contract of **OutputStream.flush()** is to request writing bytes buffered by the stream out to the underlying output stream. With **Writer.flush()**, buffered characters are pushed through the encoder/underlying stream.

Example:

~~~java
try (var output = new BufferedOutputStream(
        Files.newOutputStream(path))) {
    output.write(payload);
    output.flush();
    // BufferedOutputStream buffer has been pushed to the underlying stream.
}
~~~

**flush()** is useful when:

- The application needs data to leave the Java buffer before a specific point in time.
- Multiple writes were batched in a buffer and must be sent down to the underlying I/O layer.
- A writer needs to finish encoding pending characters.
- A protocol requires pushing data onto a socket/underlying stream so the receiver can proceed.

However, **flush()** does not promise that data has been written to the storage device. For files, the underlying stream can hand data to the kernel, and the kernel may continue holding it in the page cache.

### 3.1. Nested Buffers

A pipeline can have multiple buffer layers:

~~~text
BufferedWriter
    -> OutputStreamWriter (character encoding)
        -> BufferedOutputStream
            -> FileOutputStream
                -> kernel
                    -> filesystem/page cache
~~~

Calling flush at the outer layer pushes data down through the inner layers according to their contracts. If there is a custom application buffer or wrapper that does not forward flush properly, data may remain held back.

Flush at the outermost layer owned by the application. There is no need to call flush repeatedly on every wrapper if the outer wrapper forwards properly; what matters is understanding the chain of layers in use.

### 3.2. Flushing Unbuffered Streams

Some streams maintain no separate buffer. For instance, **FileOutputStream** writes via native I/O and its inherited flush method may perform no significant extra work. Calling flush on such a stream adds no new durability guarantee.

If the application uses **BufferedOutputStream**, flush pushes the Java buffer down to **FileOutputStream**; the kernel can still hold the data in the page cache.

### 3.3. Flushing PrintWriter

**PrintWriter** offers convenient write overloads, yet generally does not throw **IOException** directly from write/flush methods. When error detection is needed, check **checkError()**:

~~~java
try (PrintWriter writer = new PrintWriter(
        Files.newBufferedWriter(path, StandardCharsets.UTF_8))) {
    writer.println("record");
    writer.flush();

    if (writer.checkError()) {
        throw new IOException("PrintWriter reported an I/O error");
    }
}
~~~

**checkError()** detects errors recorded by `PrintWriter`. It does not confirm data is durable on storage. If durability is needed, you still must use an appropriate file sync API after application-layer buffers are flushed.

## 4. What Does close() Do?

**close()** ends usage of a stream or channel and releases OS resources owned by the object, such as a file descriptor. For buffered classes like **BufferedOutputStream** and **BufferedWriter**, closing normally flushes remaining buffered data before closing the underlying stream.

Example:

~~~java
try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("first line");
    writer.newLine();
    writer.write("second line");
}
~~~

When exiting try-with-resources, the writer is closed. In standard buffered implementations, remaining buffered data is flushed before the stream closes. If flush/close encounters an error, **close()** can throw **IOException**; do not ignore this error.

### 4.1. Close Releases the Descriptor, Not a Durability Commitment

Closing **FileOutputStream**, **FileChannel**, or a writer generally releases the file descriptor/handle owned by the object. The kernel can continue writing dirty pages to storage after the descriptor is closed.

Therefore:

- Close is critical to avoid leaking file descriptors.
- Close typically flushes wrapper-owned buffers per specific contracts.
- Close does not replace **FileChannel.force()** or **FileDescriptor.sync()**.
- You cannot infer "data is durable" solely from try-with-resources completing normally.

Consult the documentation of the specific class because different wrappers and providers can have different flush/close behavior. Do not assume every abstraction automatically flushes or closes the same underlying resource.

### 4.2. Close Can Fail

Closing a file is also an I/O operation and can report errors. For instance, delayed write errors may appear only when flush or close pushes remaining data to the lower layer. Hence try-with-resources is valuable: it ensures close is invoked and preserves cleanup errors as the primary or suppressed exception per Java rules.

If an application writes critical data, it must handle **IOException** from write, flush, force, and close. Do not return success before the steps required by the durability contract complete.

## 5. FileChannel.force() and FileDescriptor.sync()

Java provides APIs to request file data synchronization:

- **FileChannel.force(boolean metaData)** requests that updates made to the file through this channel be pushed to storage per API semantics.
- **FileDescriptor.sync()** requests synchronizing system buffers associated with the file descriptor to the storage device.

On local storage, **FileChannel.force()** guarantees that updates made via the channel since it was created or last forced are pushed to the device per the API contract. For files not residing on a local device, Java provides no such guarantee; network filesystems, providers, and storage servers may have different semantics.

### 5.1. force(false) vs. force(true)

The **metaData** parameter controls metadata:

| Call | Request |
|---|---|
| **channel.force(false)** | Requests synchronizing file content |
| **channel.force(true)** | Requests synchronizing file content along with associated metadata |

Metadata can include information such as file size or filesystem metadata needed to access data. If the application creates a new file, truncates, extends, or modifies metadata, evaluate **force(true)** according to durability requirements.

Do not treat this parameter as a portable guarantee that every directory entry or all filesystem metadata has been committed in a specific order. Those details also depend on the filesystem and platform.

### 5.2. Example: Writing Bytes and Forcing

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeDurably(Path path, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);

        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

The example executes these steps:

1. Encode content into UTF-8 bytes.
2. Open the channel with create, write, and truncate permissions.
3. Write until the `ByteBuffer` is completely consumed. A single **FileChannel.write()** does not necessarily write the entire buffer.
4. Call **force(true)** to request syncing content and metadata.
5. Close the channel to release the descriptor.

If **write()** or **force()** throws **IOException**, the method must not report success. Close is still executed by try-with-resources.

### 5.3. Example with FileDescriptor.sync()

If using **FileOutputStream**, flush the Java buffer first and then call sync:

~~~java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

void writeAndSync(Path path, byte[] payload) throws IOException {
    FileOutputStream file = new FileOutputStream(path.toFile());

    try (BufferedOutputStream output = new BufferedOutputStream(file)) {
        output.write(payload);
        output.flush();       // Push Java buffer down to FileOutputStream.
        file.getFD().sync();  // Request syncing system buffers.
    }
}
~~~

Order matters: flush the wrapper first, then sync the descriptor. Calling sync while data still sits in **BufferedOutputStream** means those bytes have not been sent to the file descriptor, so sync cannot synchronize them.

This example uses **FileOutputStream** in new/truncate mode via the default constructor. For append or existing files, choose the appropriate constructor/open options and consider concurrency with other processes.

## 6. Direct Comparison of flush, close, force, and sync

| Operation | Pushes Java Buffer? | Closes Descriptor? | Requests Storage Sync? |
|---|---|---|---|
| **BufferedOutputStream.flush()** | Yes, to underlying stream | No | No |
| **BufferedWriter.flush()** | Yes, through encoder/underlying stream | No | No |
| **BufferedOutputStream.close()** | Normally yes, per class contract | Closes underlying stream | Does not create a force guarantee |
| **FileOutputStream.close()** | No separate Java buffer to flush | Yes | Not fsync |
| **FileChannel.close()** | Not a force operation | Yes | No |
| **FileChannel.force(false)** | Does not replace outer wrapper flush | No | Requests syncing file content |
| **FileChannel.force(true)** | Does not replace outer wrapper flush | No | Requests syncing content and metadata |
| **FileDescriptor.sync()** | Does not flush Java wrapper buffers not yet pushed to descriptor | No | Requests syncing system buffers |

The "Requests Storage Sync?" column describes the API request, not an absolute guarantee across all filesystems, devices, remote storage, or hardware. Read platform contracts and verify the actual storage path.

## 7. Distinguishing Process Crash, OS Crash, and Power Loss

Durability depends on the failure modes the application must tolerate.

| Failure | What Can Still Survive | Main Risk |
|---|---|---|
| Application/process crash | Kernel and page cache still running | Data not flushed out of Java buffers can be lost |
| JVM killed while OS survives | Kernel can continue writeback of received data | Data sitting only in process buffers can be lost |
| OS/kernel crash | Only data properly committed by filesystem/storage has a chance to survive | Dirty pages or uncommitted metadata can be lost |
| Power loss or device reset | Depends on flush/barriers, controller cache, and storage media | Unprotected caches can lose data already reported written |

A successful **write()** typically indicates only that the kernel accepted the data, not that the data survived power loss. **force()/sync()** makes the sync request more explicit, yet ultimate guarantees depend on the filesystem, storage driver, device, and remote storage.

Do not use a blanket phrase "written successfully" for every durability level. Define precisely whether the system must survive a process crash, an OS crash, or power loss.

## 8. Why Must You Flush Before Forcing?

Suppose an application uses **BufferedOutputStream**:

~~~text
Application
  -> BufferedOutputStream buffer
  -> FileOutputStream
  -> Kernel page cache
  -> Storage
~~~

If the application calls **FileDescriptor.sync()** while the payload is still in the Java buffer, the kernel has not received those bytes. Sync can synchronize only data that has already been sent down to the descriptor.

Correct order:

1. Write data to the wrapper.
2. Flush the wrapper to push bytes to the file stream.
3. Call force/sync on the appropriate channel/descriptor.
4. Handle errors if force/sync fails.
5. Close the resource.

If writing directly through **FileChannel**, there is no wrapper buffer above it, so call force after writes finish. If using **Channels.newOutputStream(channel)** or a writer wrapper, still flush the wrapper before forcing the channel.

## 9. Metadata, New Files, and Atomic Rename

Durability of file contents and durability of the filename in the directory are two related but distinct concerns.

Suppose an application writes a temporary file and renames it to the main file:

1. Create the temporary file on the same filesystem as the target file.
2. Write complete content to the temporary file.
3. Force content and metadata of the temporary file.
4. Close the file.
5. Rename/move the temporary file to the target name via atomic move if the filesystem supports it.
6. If the new name must persist across a system crash, sync the parent directory's metadata using a platform-appropriate mechanism.

**Files.move(..., StandardCopyOption.ATOMIC_MOVE)** requests an atomic move if supported by the provider; if unsupported, the API can throw **AtomicMoveNotSupportedException**. Atomic visibility does not automatically mean the rename is durable across power loss.

Standard Java NIO does not provide a universal, portable API to force directory metadata across all operating systems/providers. On some Unix systems, applications must open the directory and call `fsync` via native APIs or an appropriate library to guarantee directory entries. Check filesystem and platform contracts before building a crash-safe protocol.

### 9.1. Do Not Overwrite the Main File with Unforced Content

When updating critical configuration or manifest files, writing a new file, forcing data, and then renaming can reduce the risk of a half-written main file. However, for full crash consistency, evaluate directory metadata, filesystem, device, and crash-recovery capabilities.

Atomic move prevents readers from seeing a half-written target file during a supported move. It does not replace force and is not an overall transaction.

## 10. Durability in Logs and Databases

Some applications write logs or journals in append fashion. They may choose to force per record, per batch, or periodically.

| Policy | Write Latency | Potential Data-Loss Window |
|---|---|---|
| Force after every record | Typically higher | Smaller, per storage contract |
| Force per batch | Amortizes I/O cost | Can lose an unforced batch |
| Periodic force | Better throughput in some workloads | Data since the last force can be lost |
| Flush/close only | No durability commitment from force | Dirty data can be lost on OS/power failure |

Databases typically use a write-ahead log (WAL): log records must be written sequentially and synchronized before a transaction is confirmed durable per database configuration. Data pages can be written later because recovery replays the WAL.

Do not build a WAL simply by calling **flush()** and returning success. You must define record framing, checksums, sequence numbers, commit markers, write ordering, force policy, recovery scanning, and handling of partial/torn writes.

### 10.1. Group Commit

If forcing every transaction is too expensive, a database or log writer can batch multiple commits into a single force. Multiple transactions then wait on a shared durability point.

Group commit improves efficiency but increases latency for the first transaction in a batch and creates a window where a transaction is not yet acknowledged. The system must return success only after the force covering that transaction completes per protocol.

## 11. Synchronous I/O Options

Java NIO offers open options related to synchronous writes:

- **StandardOpenOption.DSYNC:** requests each content update be written synchronously per corresponding semantics, without necessarily syncing all metadata.
- **StandardOpenOption.SYNC:** requests content and metadata updates be written synchronously.

These options can significantly impact throughput and latency. Exact behavior depends on the provider, filesystem, and OS. Do not enable them on every file merely for safety; choose based on durability requirements and benchmarks.

You can use **FileChannel.open(path, WRITE, DSYNC)** or **SYNC** when supported by the API/provider. Even so, these options do not replace I/O error handling and do not solve multi-file protocols or directory renames on their own.

## 12. Handling Errors in write, flush, force, and close

A durable write operation has multiple failure points:

- **write()** can write partially and throw an error.
- **flush()** can detect errors when pushing Java buffers down to the underlying stream.
- **force()** or **sync()** can fail when the system cannot synchronize data.
- **close()** can report errors when closing or flushing remaining data.

If force fails, never return success for a transaction requiring durability. If close fails after force already succeeded, analyze the specific contract and error; do not automatically assume data is definitely lost or definitely safe.

With **PrintWriter**, check **checkError()** because write errors may not be thrown directly. With other APIs, let `IOException` propagate or translate it into an observable error state.

Do not blindly retry a write after failure without knowing how many bytes were written. With structured file formats, use positions, lengths, checksums, or record framing to determine valid regions and perform recovery.

## 13. Example: Appending Records and Forcing per Batch

The following example illustrates a simple writer appending multiple records to a file and forcing after a batch. This is not a production-complete WAL; record framing and recovery must be designed separately.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

void appendBatch(Path path, List<String> records) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {

        for (String record : records) {
            byte[] bytes = (record + "\n").getBytes(StandardCharsets.UTF_8);
            ByteBuffer buffer = ByteBuffer.wrap(bytes);

            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
        }

        channel.force(false);
    }
}
~~~

Here, **force(false)** requests syncing file contents; if the protocol requires guaranteeing metadata such as file size, evaluate **force(true)**. If multiple threads/processes append concurrently, use a coordination mechanism and safe record framing; never assume a sequence of multiple writes for a record is automatically an atomic transaction.

Batch forcing means callers should acknowledge records in the batch only after `force` completes. If `force` fails, the batch's result must not be reported as durable; recovery must determine which records are valid on restart.

## 14. Observing and Verifying Durability

Measuring only **write()** duration is insufficient. When durability is required, measure force/sync as well and verify recovery capability.

Useful metrics:

| Metric | Meaning |
|---|---|
| `write_bytes_total` | Total bytes sent for writing by the application |
| `flush_duration` | Time to flush application buffers |
| `force_duration` | Time for force/sync |
| `force_failures_total` | Count of failed force/sync calls |
| `close_failures_total` | Count of close errors |
| `pending_dirty_bytes` | Estimate of data awaiting synchronization if exposed by system |
| `fsync_latency` | OS-level sync latency if measurable |
| `durable_commit_latency` | Time from receiving request to reaching durability point |
| `recovery_truncated_records` | Incomplete records detected during recovery |

Distinguish application metrics from OS metrics. Low **flush_duration** does not prove fast storage; **force_duration** reflects most of the sync request cost, yet still must be interpreted in context of the filesystem/device.

### 14.1. Crash Recovery Testing

For critical files, test at different stop points:

1. After `write` but before `flush`.
2. After `flush` but before `force`.
3. After `force` but before `close`.
4. After `close`.
5. After `rename` but before syncing directory metadata if the protocol includes that step.

Use a test environment capable of simulating a process crash or system crash appropriately. Killing a process does not fully simulate power loss because the kernel can still write back the page cache. Do not use a process-kill test to claim power-loss durability is proven.

After restart, verify record framing, checksums, sequences, and recovery policy. A file may contain an incomplete trailing region; readers must detect and handle partial regions.

## 15. Common Mistakes

- **Treating flush as fsync:** flush only pushes the I/O layer's buffer to the lower layer.
- **Treating close as durability:** close releases resources and does not replace force/sync.
- **Calling sync before flush:** bytes still in Java buffers have not reached the file descriptor.
- **Ignoring close errors:** flush/close errors can surface only at the end of the pipeline.
- **Using PrintWriter without checkError():** I/O errors can be retained silently.
- **Writing once and assuming FileChannel.write consumes the whole buffer:** must loop while the buffer has remaining data.
- **Using force(false) when metadata durability is required:** content and metadata may need different sync levels.
- **Assuming atomic move equals durable rename:** atomic visibility and durability are two distinct properties.
- **Assuming all remote storage has local-disk semantics:** NFS, SMB, object stores, and providers can offer different guarantees.
- **Forcing every record without measuring:** can sharply reduce throughput.
- **Batch forcing yet returning success before force:** the application reports durable before the protocol finishes.
- **Testing only process kill:** does not simulate kernel crashes or power loss.
- **Lacking a recovery protocol:** force alone does not handle partial records, checksums, or transaction ordering.

## 16. Checklist for Choosing flush, close, and force

- [ ] Identify which buffer holds the data: writer, stream, library, or kernel.
- [ ] Flush the outermost buffer layer before requesting descriptor/channel synchronization.
- [ ] Use try-with-resources to close streams/channels and handle `IOException`.
- [ ] Do not treat normal `close` as a durability commitment.
- [ ] Use **FileChannel.force(false/true)** or **FileDescriptor.sync()** when durability requires it.
- [ ] Choose metadata forcing appropriate to creating, truncating, extending, or updating files.
- [ ] Handle partial writes and loop until the `ByteBuffer` is fully consumed.
- [ ] Handle errors from `write`, `flush`, `force`, `sync`, and `close`.
- [ ] Check **PrintWriter.checkError()** when using `PrintWriter`.
- [ ] For atomic replacement, consider file data, rename, and directory metadata.
- [ ] Document semantics when using network filesystems or storage providers.
- [ ] Measure `force` latency and choose batch/group commit per acceptable data-loss window.
- [ ] Test recovery after crashes at different points.

## 17. Guiding Principles

- **flush()** pushes Java I/O buffers down to the underlying stream; it does not guarantee data has reached storage.
- **close()** ends the stream/channel/descriptor lifecycle and normally flushes wrapper buffers per contract; it is not equivalent to force.
- **FileChannel.force()** and **FileDescriptor.sync()** are the APIs requesting file data synchronization to storage.
- Flush Java buffers before forcing/syncing the descriptor or channel.
- Use **force(true)** when the protocol requires syncing both content and metadata; evaluate **force(false)** when only content is needed.
- Check filesystem, storage provider, and device semantics; never assume all platforms share identical durability guarantees.
- Atomic move protects namespace atomicity when supported, without automatically making renames durable across crashes.
- Confirm transactions only after the defined durability point; handle errors and recovery explicitly.
- Close resources on every path, even when write/flush/force fails.
- Measure latency and test crash recovery for the exact failure types the system must tolerate.

**flush**, **close**, and **force/sync** form distinct boundaries in the file write lifecycle. By knowing which buffer layer holds data, which descriptor belongs to which component's ownership, and which point satisfies the durability contract, applications can both release file handles on time and avoid reporting success before data is synchronized as required.
