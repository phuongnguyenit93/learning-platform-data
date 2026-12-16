# Tracing the Data Path from Java Buffers to Storage Devices

A write call in Java does not mean data has reached the physical storage surface of a drive. Data typically traverses many layers: character buffers, charset encoders, byte buffers, stream or channel APIs, the operating system page cache, the file system, I/O queues, the storage controller, and finally the storage device.

Each layer may acknowledge completion at a different point. Therefore, an application must distinguish between **finished writing at the Java layer**, **handed data off to the operating system**, **requested file synchronization**, and **achieved the durability level that the deployment device can provide**. Confusing these milestones can cause a program to return success while new data still sits in volatile caches vulnerable to failures.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based persistence in Java using `Path`, `Files`, record formats, and directory organization. Tracing the data path helps select the right timing for `flush`, `close`, and `force`, identify file system and device limits, and design appropriate write, replacement, and recovery workflows.

## 1. Big Picture of the Write Data Path

When an application writes a text string to a file, the processing flow typically has the following general shape:

~~~text
Data in application
        |
        v
Character buffer (e.g., BufferedWriter)
        |
        v
Charset encoder (e.g., OutputStreamWriter)
        |
        v
Byte buffer (if used by application)
        |
        v
Java I/O or NIO (OutputStream / FileChannel)
        |
        v
Operating system call
        |
        v
OS page cache / write cache
        |
        v
File system and block I/O layer
        |
        v
Driver and storage controller
        |
        v
Device cache (if present)
        |
        v
Stable storage medium (SSD, HDD, ...)
~~~

This is a conceptual model. A program may skip some layers, add more wrapper layers, or take a different implementation path depending on the JDK, operating system, provider, and device type. For example, writing bytes directly through `FileChannel` needs no character buffer; writing to a network drive may pass through client/server caches and protocols.

The key is not to collapse all layers into a single vague concept called "written." Each layer has its own completion boundary:

| Layer | Where Is the Data? | What Happens Next? |
|---|---|---|
| Application | Variables, objects, or `ByteBuffer` | Not yet passed to the stream |
| Java buffer | Characters or bytes in heap/direct memory | Waiting for `flush`, buffer full, or `close` |
| I/O API | Data sent via an operating system call | May only have entered the OS cache |
| OS cache | Data pages marked dirty | Kernel writes them down to the device later |
| File system | Data and metadata managed by file system structures | Journaling, allocation, and writeback may continue |
| Queues and drivers | Block requests being processed | Device may not have finished physical writes yet |
| Device cache | Data in controller or drive memory | Requires flush/FUA mechanism or protected cache |
| Storage device | Data written to stable media per device capability | Still subject to device failure or firmware bugs |

An operation completing at an upper layer does not by itself prove that all lower layers have completed.

## 2. Buffers Inside the Java Application

### 2.1. Character Buffers

When writing text, applications commonly use a `Writer`. `BufferedWriter` holds characters in memory to coalesce many small writes into fewer calls to the underlying layer.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeText(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write(text);
    }
}
~~~

During `writer.write`, data may only be copied into the character buffer. Only when the buffer fills, `flush()` is called, or the writer is closed are the characters forwarded to the underlying `Writer`.

`BufferedWriter` improves performance for small writes. It is not a durable buffer: content remaining in the heap is lost if the process terminates abruptly before flushing.

### 2.2. Charset Encoders

`OutputStreamWriter` converts characters into bytes according to the chosen charset. For instance, UTF-8 can encode one character into one or multiple bytes. An encoder may also hold state across writes, especially for character sequences processed in code units.

When writing text, encoding must complete before requesting synchronization at the file level. Closing the `Writer` typically finishes any remaining encoded output and flushes bytes to the underlying `OutputStream`.

Do not calculate byte positions using Java character counts. If a file format addresses records by byte offset, offsets must be based on the number of bytes after encoding.

### 2.3. Byte Buffers

`BufferedOutputStream` can batch bytes before calling the underlying stream. When wrapping multiple layers, a `flush()` call on the outer layer must propagate down through the inner layers according to their contracts.

~~~java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeBytes(Path file, byte[] bytes) throws IOException {
    try (BufferedOutputStream output = new BufferedOutputStream(
            Files.newOutputStream(file))) {
        output.write(bytes);
        output.flush();
    }
}
~~~

After `flush()`, bytes have been transferred out of `BufferedOutputStream`'s buffer. However, that does not mean the operating system has pushed the data to the physical device.

### 2.4. `ByteBuffer` and Direct Memory

NIO supports writing via `ByteBuffer`. A `ByteBuffer` may use heap memory or direct memory:

- Heap `ByteBuffer` stores bytes in the JVM heap.
- Direct `ByteBuffer` stores bytes outside the heap and can reduce intermediate copies when interacting with native I/O.
- Neither type by itself creates a durability guarantee.
- A direct buffer is not synonymous with direct I/O and does not automatically bypass the OS page cache.

Regardless of buffer type, the application must wait for the write operation to complete, handle partial writes, and invoke file synchronization mechanisms when durability requirements demand it.

## 3. From Java I/O or NIO to the Operating System

Once Java buffers are flushed, or when writing directly through a channel, data is passed to OS APIs. For example:

- `FileOutputStream` writes via an OS file descriptor or handle.
- `Files.newOutputStream` provides an `OutputStream` created by the file system provider.
- `FileChannel.write` writes bytes from a `ByteBuffer` at the channel's current position or a specified offset.
- `AsynchronousFileChannel` submits requests and reports results later via a `Future` or `CompletionHandler`.

When a write call returns successfully, it indicates that the corresponding number of bytes has been accepted according to the API contract. On common operating systems, the data may merely have been copied into the kernel page cache and marked dirty. The kernel will write it out to the device according to its writeback schedule or upon a synchronization request.

Therefore, the following statements are not equivalent:

1. Java has accepted the data into its buffer.
2. The I/O call has transferred the data to the operating system.
3. Another process can observe the new data through the file system.
4. Data synchronization to the device has been requested.
5. Data has achieved power-loss durability within hardware capabilities.

Another reader can read the new data from the page cache before it is stably written to the device. **Data visibility** and **crash durability** are two distinct properties.

## 4. Operating System Page Cache

Many operating systems use a page cache to accelerate file reads and writes. When an application writes, the kernel can update cache pages in RAM and mark them as needing writeback to the device.

This mechanism helps:

- Coalesce many small writes into larger writes.
- Reduce the number of device accesses.
- Allow the application to continue executing without waiting for each physical write.
- Serve subsequent reads from cache if the data remains in memory.

However, the page cache typically lives in volatile RAM and is lost on power failure. The kernel writes dirty pages to the device periodically, under memory pressure, or when an application explicitly requests synchronization. Automatic writeback timing is not a commit guarantee for any specific transaction.

For example, suppose an application writes record A and returns success. Immediately afterward, the machine loses power before the kernel writes dirty pages to the device. If the application did not request synchronization and the device lacks suitable protection, the new record may be lost or left incomplete.

Do not wait a few seconds, re-read the file, or inspect the file size to infer that the page cache has been durably written. Use the synchronization API appropriate to your requirements and understand platform limits.

## 5. What Does the File System Do with Data?

The file system manages filenames, directories, metadata, storage locations, and structural recovery after failures. A single write can modify multiple components:

- Contents of data blocks.
- File size.
- Timestamps and attributes.
- Block or extent mapping metadata.
- File system metadata journal or log.
- Directory entries when creating, deleting, or renaming files.

Some file systems journal metadata; some configurations or file systems have varying forms of data journaling. Journaling helps the file system recover metadata structures after a crash, but it does not automatically turn multiple application writes into an atomic transaction.

For example, if a record consists of a header, payload, and checksum, the file system may recover the directory structure while the payload remains incomplete or the checksum mismatches. The application needs a record format capable of detecting incomplete states and its own recovery procedure.

Distinguish between:

- **File system consistency:** internal file system structures can be recovered and verified.
- **Application record integrity:** content satisfies schema, version, checksum, and business invariants.
- **Update atomicity:** readers observe either the old version or the new version across a transition point, rather than an intermediate state.
- **Durability:** acknowledged data survives failures within the system's guarantee scope.

A journaling file system does not replace checksums, commit protocols, or application transactions.

## 6. From File System to Storage Device

After the file system prepares write requests, the block I/O layer and drivers forward them to the device. Depending on the architecture, the path may include:

1. The file system maps data and metadata into block requests.
2. The block I/O layer queues and orders requests.
3. The driver sends commands to the controller.
4. The controller or device accepts the data.
5. Data may pass through the device's cache.
6. Firmware writes the data to a stable storage medium.

A device reporting completion can mean different things depending on command type, cache configuration, and device capabilities. Storage protocols include mechanisms to request cache flushes or Force Unit Access (FUA) to control write ordering and durability. The operating system and driver must forward synchronization requests to the appropriate layer.

### 6.1. HDD

An HDD writes data to magnetic platters. It may use an on-drive RAM write cache for speed. If the cache is volatile and power is lost before data reaches the platters, new content may be lost. Some devices or systems have backup power protecting the cache; check device configuration and documentation.

### 6.2. SSD and NVMe

SSDs write through a controller and a Flash Translation Layer (FTL), which maps logical addresses to physical NAND locations. Writing may involve programming new pages, updating mapping tables, and garbage collection. SSDs may also have volatile write caches or power-loss protection mechanisms.

Do not assume that an SSD is always more durable than an HDD in every write scenario, or that a completed write command always means data is safely in stable NAND. Rely on device specifications, firmware behavior, and flush/FUA command support.

### 6.3. Power-Protected Cache

A controller or device may use a battery or capacitors to protect its write cache during power loss. If hardware and firmware faithfully honor their specification, data acknowledged into a power-protected cache can be flushed once power returns or during the hold-up window. This is a property of the specific storage subsystem, not something Java can infer on its own.

## 7. `flush()` Only Handles Stream Buffers

**`flush()`** asks a write stream to push data held in its buffer down to the underlying layer. For nested `Writer`/`OutputStream` chains, the flush request propagates downward according to each layer's contract.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void flushText(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write(text);
        writer.flush();
        // Data has left the Writer buffer, but there is no fsync guarantee.
    }
}
~~~

Flushing is useful when an application needs to push data out of a Java buffer before proceeding, such as writing logs for a running reader or preparing to call a lower-level sync operation.

Flushing does not ask the kernel to write page cache contents down to the device. Avoid calling `flush()` after every single character or byte unless specific latency requirements demand it, as doing so defeats the batching benefits of buffering.

Some classes have special rules. For instance, `PrintWriter` records I/O errors internally instead of throwing `IOException` for all operations; if using it, call `checkError()` before confirming a successful write.

## 8. `close()` Releases Resources but Does Not Replace `force()`

**`close()`** finishes use of a stream or channel and releases its associated handles. For buffered write classes, `close()` normally finishes flushing their buffers according to the class contract. Use try-with-resources to close resources even when errors occur.

~~~java
try (var output = Files.newOutputStream(file)) {
    output.write(bytes);
}
// output is closed here.
~~~

Closing files is necessary to prevent handle leaks, free resources, and allow delete/rename operations on systems with handle-sharing restrictions. However, closing does not automatically mean data has been synchronized to the device.

On common operating systems, closing a file descriptor or handle generally does not replace a file synchronization request. Applications requiring durability must invoke the synchronization API before closing the corresponding resource.

## 9. `FileChannel.force()` and `FileDescriptor.sync()`

Java provides two commonly used mechanisms to request file data synchronization.

### 9.1. `FileChannel.force`

**`FileChannel.force(boolean metaData)`** requests synchronization of updates made to the file represented by the channel with the storage device.

- **`force(false)`:** requests synchronization of file content; metadata does not have to be synchronized unless required to preserve the content.
- **`force(true)`:** requests synchronization of both file content and metadata.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path file, String text) throws IOException {
    Path absolute = file.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            absolute,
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

The write loop is required because a single `FileChannel.write` call does not necessarily consume the entire `ByteBuffer`. `force` is invoked after all data has been written to the channel and before the channel is closed.

This example truncates the target file before writing. It illustrates where to invoke `force`, not a safe update workflow for critical records. When preserving the old version is needed, write to a temporary file, verify, and publish according to the designed policy.

Under Java's contract, the strongest guarantee of `force` applies when the file resides on a local storage device. For files on remote devices, Java does not make the same guarantee. Remember as well that `force` cannot overcome firmware, controller, or hardware bugs or misbehavior.

### 9.2. `FileDescriptor.sync`

With `FileOutputStream`, you can call `sync()` on its `FileDescriptor`:

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeAndSync(Path file, String text) throws IOException {
    Path absolute = file.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    try (FileOutputStream output = new FileOutputStream(absolute.toFile())) {
        output.write(text.getBytes(StandardCharsets.UTF_8));
        output.flush();
        output.getFD().sync();
    }
}
~~~

`flush()` pushes data out of Java buffers if any exist. `sync()` requests synchronization of modified data and attributes associated with the file descriptor to the storage device according to platform capabilities. It may throw `SyncFailedException` if synchronization cannot be completed.

This example also opens the file in truncation mode. Do not use it directly for updates that must preserve the old version.

### 9.3. `force` Is Not a Transaction

`force` strengthens the synchronization guarantee of file content. By itself, it does not provide:

- Rollback when a write fails.
- Atomicity across multiple fields or multiple files.
- Directory metadata synchronization after create, rename, or delete on all platforms.
- Protection against device failure or accidental deletion.
- Identical guarantees on network file systems and remote devices.

If `force` fails, you must not confirm that the durability requirement was met. At the same time, do not assume with certainty that zero bytes were written: part or all of the data may have reached the device. Treat the outcome as undetermined, verify records via version/checksum, and run the recovery procedure.

## 10. Directory Metadata and Rename Operations

A file consists of content and a name entry in a directory. When creating a new file, renaming, or deleting, the file system must update directory metadata and related structures.

Calling `force` on a file's channel requests synchronization of updates to that file's content and metadata per the API contract. It does not automatically guarantee that directory entry changes after a rename or create have been portably synchronized.

On some POSIX systems, native applications can open a directory and call `fsync` on the directory descriptor to improve durability of name changes. Java NIO does not provide a uniform way to synchronize directories across all providers and operating systems. Opening a `FileChannel` on a directory may not be supported.

For strict power-loss requirements, you must:

1. Identify supported operating systems and file systems.
2. Check directory metadata synchronization capabilities on that platform.
3. Use a native solution or specialized component if necessary.
4. Run crash tests on the exact deployment volume and hardware.
5. Document guarantee limits if the application runs on unverified file systems.

Do not claim that `force(true)` on a temporary file plus an atomic rename always guarantees the new name will exist after every type of power loss.

## 11. From Safe Writing to Durable Commit

A snapshot update workflow typically needs to separate preparation from publication:

~~~text
Main file A
    |
    | create temp file in same directory
    v
Write content B to temp file
    |
    | flush/close Java layers
    v
FileChannel.force(true)
    |
    | close channel, re-read and verify B
    v
Valid temp file
    |
    | ATOMIC_MOVE if supported by provider
    v
Main file points to B
    |
    | sync directory metadata if required by platform
    v
Committed at defined durability level
~~~

Key points to remember:

- The temporary file must reside on the same file system as the target file for an atomic move.
- Write all bytes and handle partial writes.
- Flush/close Java layers before forcing at the file level.
- Verify header, version, length, and checksum before publication.
- Handle limitations of `ATOMIC_MOVE` when the target already exists; replacement behavior depends on the provider.
- Keep the old version or previous generation until the new version is verified.
- Synchronize the directory if rename durability is required and the platform provides an appropriate mechanism.

Atomicity and durability are different properties. Atomic move helps prevent readers from observing an incomplete rename when supported. `force` requests synchronization of file updates. Both are needed in certain designs, but neither replaces the other.

## 12. Appending and Data Ordering

With append-only logs, applications commonly open the file with `APPEND`. Existing data is preserved, but the final record may be truncated if a failure occurs mid-write.

To detect an incomplete trailing record, the log format should have clear framing:

~~~text
+----------+----------+-------------+----------+
| Magic    | Length   | Payload     | Checksum |
+----------+----------+-------------+----------+
| 4 bytes  | 4 bytes  | N bytes     | 4 bytes  |
+----------+----------+-------------+----------+
~~~

On startup, the reader sequentially reads each frame, checking length and checksum. If the final frame is incomplete, the application can quarantine the tail or truncate back to the offset of the last valid frame according to a defined policy.

If multiple processes append concurrently, do not assume a single `write` call corresponds to an intact record. Locking, a single writer, or a controlled append protocol is required. Calling `force` after every record increases durability at the cost of throughput; multiple records can be grouped into a batch with a clearly defined acceptable data-loss window.

## 13. `MappedByteBuffer` and `force`

Java can map a region of a file into memory using `FileChannel.map`. When the application modifies the mapped region, changes can be reflected into the file through the operating system's mapping mechanism.

**`MappedByteBuffer.force()`** requests writing changes in the mapped region back to the storage device per the API contract. It does not make the mapped memory region transactional and does not synchronize directory metadata.

Points to note:

- Changes in the mapped region may become visible to other processes before achieving durability.
- A crash while updating multiple fields can leave the record structure inconsistent.
- Versions, checksums, commit markers, or dual data regions are needed to detect partially updated records.
- The lifecycle of the mapping and channel must be managed according to the API and Java version in use.
- Do not assume `force` on a mapping and `force` on a channel replace other synchronization requirements.

Mapped I/O suits certain large random-access workloads, but it increases recovery complexity and byte-region management overhead. Choose it only when benchmarks and format design demonstrate clear benefits.

## 14. The Read Data Path

The read path generally moves in the reverse direction:

~~~text
Storage device
      |
      v
Driver / block I/O
      |
      v
File system and page cache
      |
      v
OS system call
      |
      v
FileChannel / InputStream
      |
      v
Byte buffer
      |
      v
Charset decoding (if text)
      |
      v
Character buffer / application
~~~

If data is in the page cache, the kernel can serve it without reading from the device again. On a cache miss, the OS issues a read request to the device.

Being able to read data does not prove that the data was durably written. A reader may see new content in the cache even if the device has not finished writeback. Similarly, a valid checksum on read helps verify content integrity, but does not prove the provenance or consistency of an entire transaction.

If an application needs a consistent snapshot while a writer updates files, use locks, immutable generations, or a snapshot protocol. Do not rely on fast reads or successfully opening a file to infer that no writer is modifying the data.

## 15. Remote Devices and Network File Systems

The path over a network file system adds several layers:

~~~text
Java
  |
  v
Client OS cache and client file system
  |
  v
Network protocol (e.g., NFS or SMB)
  |
  v
Network and server
  |
  v
Server file system
  |
  v
Server cache / storage controller
  |
  v
Server-side storage device
~~~

An operation completing on the client can have a different meaning than completion on the server-side device. Client caches, server caches, write-acknowledgement protocols, leases, network disconnections, and locking mechanisms all affect the outcome.

Do not transfer conclusions from local ext4 or NTFS directly to NFS, SMB, or object-backed file systems. You must test:

- Client and server `force`/`sync` semantics.
- Atomic rename within the same share.
- Locking across clients.
- Outcomes when network connectivity drops after the server commits but before the client receives a response.
- Retry behavior and identification of already-committed transactions.
- Re-readability and recovery after the share reconnects.

If status cannot be determined after a network error, use generation or transaction IDs to inspect which version the server published before retrying.

## 16. Durability, Write Ordering, and Integrity

For a record with a header, payload, and checksum, the application must define the write order and commit point. If the header is written first and the payload later, a crash between the two steps can leave a header claiming a length whose payload is not fully present.

A format can use a commit status:

~~~text
+----------+---------+----------+----------+----------+
| Magic    | Version | Length   | Payload  | Checksum |
+----------+---------+----------+----------+----------+
| ...      | ...     | ...      | ...      | ...      |
+----------+---------+----------+----------+----------+
~~~

When writing a temporary file, the application can construct the entire frame, `force` the file, re-read and verify the checksum, and only then publish it. For append-only logs, each frame must be self-identifying regarding its boundaries and completeness.

A checksum only detects content corruption according to the probability and chosen algorithm. It does not guarantee that data has not been intentionally altered. If origin authentication is required, use a MAC or digital signature.

Operation ordering matters: never publish commit metadata before the referenced data has been written and verified as required. If a commit manifest is forced before the data, a crash can leave the manifest pointing to non-durable payload data.

## 17. When `force` Fails or the Outcome Is Undetermined

If `FileChannel.force` or `FileDescriptor.sync` throws an error, the application must not return success. However, it must not assert with certainty that no data was written either: the device may have received part or all of the data before the error was reported.

A sound handling procedure:

1. Mark the transaction as `UNKNOWN` or `NEEDS_RECOVERY`.
2. Do not blindly overwrite the same record with a naive retry.
3. Close open resources if possible.
4. Re-read the file or generation using an independent validation process.
5. Compare version, transaction ID, and checksum against expected state.
6. Choose to continue, roll back, or restore from backup based on validation results.
7. Log synchronization errors and recovery outcomes.

If an error occurs on a network file system, the operation may already have completed on the server even though the client never received the response. Transaction IDs and generations help determine state before resending requests.

## 18. Synchronization Performance and Cost

File synchronization is usually much slower than writing to caches because it can force lower layers to finish substantial work. Calling `force` after every byte or every field increases I/O cost and prevents coalescing.

Ways to balance trade-offs:

- Group changes belonging to a single transaction and call `force` once at the commit point.
- Batch log records and clearly define the maximum acceptable data-loss window.
- Avoid flushing too frequently when low latency is not required.
- Use buffer sizes suited to the workload.
- Measure `write`, `flush`, `force`, `move`, and total commit times separately.
- Measure both throughput and p95/p99 latency.
- Test on the actual device, file system, and mount configuration.

Do not omit `force` solely to boost performance if business requirements demand durability. If synchronization cost cannot meet the load, revisit transaction batching, log design, or choose a storage engine better suited for the workload.

## 19. Observing and Diagnosing the Data Path

When investigating storage issues, measure and record separate milestones:

| Observation Milestone | What to Record |
|---|---|
| Transaction start | Transaction ID, record ID, generation |
| Write completion | Byte count, offset, and duration |
| Flush completion | Java buffer flush duration |
| Close completion | Close status and suppressed exceptions if any |
| Force/sync completion | Duration, result, and exceptions |
| Move/commit completion | Published generation name or target |
| Post-write verification | Version, size, and checksum |
| Recovery | Selected generation, quarantined files, and cause |

Do not log sensitive contents or tokens. Use transaction IDs to correlate events belonging to the same update.

OS tools can help observe I/O, page cache, queues, and devices, though measurement mechanisms are platform-specific. For example, Linux offers I/O tracing tools and block device statistics; Windows has Performance Monitor and ETW; macOS has system activity observation tools. Performance observations alone do not prove durability across power loss.

## 20. Testing Matrix from Java to Device

Testing must span multiple layers because a single Java unit test cannot fully simulate controller caches or device power-loss behavior.

| Layer | Scenario | Expected Verification |
|---|---|---|
| Character buffer | Write with `BufferedWriter` and flush | Reader sees content flushed from Java buffer |
| Encoder | Write UTF-8 with multi-byte characters, close writer | Byte stream is valid and reads back accurately |
| Byte buffer | Write through `BufferedOutputStream` | Flush and close handled properly; errors propagated |
| Channel | Write `ByteBuffer` subject to partial writes | Loop writes all bytes at proper offsets |
| Page cache | Write and read from another process before `force` | Distinguish visibility from durability |
| Force | Write and call `force(true)` on local volume | Command completes or error is handled |
| Metadata | Create/rename file then simulate crash | Confirm directory sync limits on the platform |
| File system | Terminate process between write steps | Record is validated or recovered |
| Controller/device | Test on controlled test hardware | Confirm flush/cache behavior per device docs |
| Network share | Disconnect around commit time | Identify `UNKNOWN` state and avoid blind retry |
| Backup | Restore onto another volume | Copy is readable and checksums match |
| Performance | Compare write/flush/force across batch sizes | Choose commit boundaries meeting load and durability needs |

Do not conduct power-loss, controller-reset, or hardware-fault tests on devices containing real data. Use recoverable test volumes and test data.

## 21. Practical Design Workflow

When implementing a file-based data store, you can follow this sequence:

1. **Define durability level:** whether the application must survive process failures, OS failures, or power loss.
2. **Choose record format:** include magic, version, length, checksum, and clear termination rules.
3. **Choose write API:** `Writer` for text, `OutputStream` for sequential bytes, or `FileChannel` for offsets and `force`.
4. **Manage buffers:** know which layer holds data and pick sensible flush boundaries.
5. **Synchronize files:** call `force(true)` or `sync` when required; handle errors and uncertain states.
6. **Publish safely:** use temporary files, verify, and move with tested semantics.
7. **Synchronize metadata:** assess durability requirements for create/rename/delete on the target platform.
8. **Coordinate writers:** use locks, generations, or a single centralized writer process.
9. **Recover:** verify checksums, commit markers, backups, and leftover staging files.
10. **Test on devices:** verify behavior on supported file systems and hardware.

If the application requires strong transactional guarantees, multiple concurrent writers, multi-record updates, or complex queries, a database or transactional storage engine may be a better fit than building the entire protocol over raw files.

## 22. Principles to Keep in Code

- Distinguish Java buffers, OS caches, and device caches.
- Never treat `write`, `flush`, or `close` as proof that data is durable.
- Use `flush` to drain stream buffers; use `force` or `sync` to request file synchronization.
- Complete character encoding and write all bytes before calling `force`.
- Understand the differences among visibility, atomicity, integrity, and durability.
- Never treat a file system journal as an application transaction.
- Remember that `force` on a file does not automatically guarantee directory metadata after a rename on all platforms.
- Test `ATOMIC_MOVE` and existing-target behavior on the actual provider.
- Do not assume `force` on remote file systems provides the same guarantee as local devices.
- Use versions, checksums, and transaction IDs to detect partial writes or uncertain outcomes.
- Preserve old versions or backups until the new version is verified and committed.
- Measure `write`, `flush`, `force`, and commit costs separately to optimize the right boundaries.

The data path from Java to the storage device traverses many layers, each with its own buffers and completion semantics. Reliable storage design requires identifying exactly which milestone the application relies on, requesting synchronization at the right layer, and testing in the deployment environment. By understanding this path clearly, an application can make realistic persistence guarantees, detect uncertain states, and recover cleanly after failures.
