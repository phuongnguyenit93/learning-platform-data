# The Role of `SYNC` and `DSYNC` Options When Opening Files

When an application writes data to a file, a returning `write()` call does not necessarily mean the data has been durably synchronized to the storage device. Operating systems and file systems typically use caches to improve performance. Java NIO.2 provides two open options, `StandardOpenOption.SYNC` and `StandardOpenOption.DSYNC`, to request that updates be written synchronously on each write operation.

`SYNC` requests synchronization of both file content and file metadata. `DSYNC` requests synchronization of file content; other metadata may be updated less strictly. These two options govern how writes complete throughout the channel's lifetime. They differ from `FileChannel.force(...)`, which lets the application actively request synchronization at specific points.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable persistence in Java using `Path`, `Files`, record formats, atomic writes, inter-process locking, integrity checks, and crash recovery. Examples use Java 11 or later. Actual guarantees still depend on the file system provider, operating system, device type, and storage cache configuration.

## Objectives

After this lesson, you will be able to:

- Explain the differences between `SYNC` and `DSYNC`.
- Open a `FileChannel` with the appropriate synchronization option.
- Distinguish file-open sync options from `flush()`, `close()`, and `force()`.
- Choose synchronization levels based on durability requirements, I/O cost, and update patterns.
- Understand why synchronizing a file does not automatically guarantee directory entries after creation or renaming.
- Combine `SYNC`/`DSYNC` with record framing, checksums, locking, and journal recovery.
- Design benchmarks and tests on the actual deployment file system.

## 1. Why Is Data Synchronization Needed?

When an application writes bytes, data may pass through multiple layers before settling onto storage media:

1. Application buffers, such as `BufferedOutputStream` or `BufferedWriter`.
2. Java APIs such as `FileChannel` or `OutputStream`.
3. Operating system and file system caches.
4. Storage controller or device caches.
5. The final storage medium.

A write method returning normally typically confirms only that data was accepted at the I/O layer per the API contract. The operating system may defer writing to the device to coalesce multiple updates into a more efficient operation.

If the process terminates abruptly, the operating system can still continue flushing data in the page cache. However, if the OS crashes or loses power, unsynchronized bytes may be lost. For critical data such as journals, transaction state, or manifests, the application must define when a commit takes place and request the corresponding durability level.

`SYNC` and `DSYNC` allow requesting synchronous write mode right when opening the file. Instead of waiting for a checkpoint to call `force`, every write update through the channel carries the synchronization semantics requested by that option.

## 2. `SYNC`: Synchronizing Content and Metadata

`StandardOpenOption.SYNC` requests that every update to **file content or metadata** be written synchronously to the storage device per the provider's contract.

File metadata may include size, modification timestamp, and related file system attributes. When an application writes sequentially or extends a file, both content bytes and metadata covered by the sync requirement must be handled in `SYNC` mode.

Example opening a channel with `SYNC`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeWithSync(Path path, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.SYNC)) {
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

In this example, writes through the channel are performed in `SYNC` mode. `TRUNCATE_EXISTING` modifies file content/size immediately upon opening; if the application needs to keep the old version on update failure, do not use this direct overwrite approach. Write to a temporary file and publish via a safe replacement workflow instead.

### When to Consider `SYNC`?

`SYNC` fits when the application needs both content and file metadata synchronized on every update, and the additional I/O overhead is acceptable. For instance, certain formats or protocols may depend on file metadata updating alongside content. However, if only data bytes need protection and syncing all metadata on every write is unnecessary, `DSYNC` may be better suited.

Do not pick `SYNC` simply because its name sounds safer. Determine which metadata is actually part of the data contract and measure the cost on the target file system.

## 3. `DSYNC`: Synchronizing File Content

`StandardOpenOption.DSYNC` requests that every update to **file content** be written synchronously to the storage device. Other metadata updates do not necessarily need to be synchronized as strictly as with `SYNC`.

This is often the suitable option for journals or append-only logs where it matters that written record bytes are synchronized, while synchronizing all file metadata after every single write is not an application requirement.

Example:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void appendWithDsync(Path journal, byte[] record) throws IOException {
    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND,
            StandardOpenOption.DSYNC)) {
        ByteBuffer buffer = ByteBuffer.wrap(record);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

The example illustrates a single append. In applications handling many records, it is usually better to manage a long-lived channel rather than opening and closing per record. `APPEND` positions write operations at the end of the file per provider behavior; it is not an inter-process lock and does not guarantee that a record written across multiple write calls will not interleave with another writer.

### Which Metadata Is Not Guaranteed to Sync Like `SYNC`?

With `DSYNC`, the application requests file content synchronization. Other metadata, such as access timestamps or certain administrative attributes, may be deferred. The file system may still synchronize metadata necessary to locate and read back the content properly, but you should not assume all metadata is durably updated after each write.

## 4. Comparing `SYNC` and `DSYNC`

| Criterion | `SYNC` | `DSYNC` |
|---|---|---|
| File content | Sync requested | Sync requested |
| File metadata | Sync requested | Sync not requested for all metadata; only portions needed per provider/file system may update |
| Goal | File integrity: content and metadata | Data integrity: data content |
| Potential cost | Often higher due to broader metadata scope | Potentially lower if metadata need not sync every time |
| Considered use cases | When metadata updates alongside content are required | Journals, logs, or data where content bytes are primary |

Both options are stronger than normal writes regarding sync requests, and both can reduce throughput and increase latency. Outcomes depend on workload, file system, hardware, and provider; one cannot conclude `DSYNC` is always faster than `SYNC` in every case.

There is no need to combine `SYNC` and `DSYNC` simultaneously. Pick one mode matching the required contract. `SYNC` already encompasses content and metadata sync requests; if only content is needed, pick `DSYNC`.

## 5. Using `SYNC`/`DSYNC` with `FileChannel`

Both options are `OpenOption`s passed when opening the channel. They are not methods called after writing:

```java
FileChannel syncChannel = FileChannel.open(
        path, StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.SYNC);

FileChannel dsyncChannel = FileChannel.open(
        path, StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.DSYNC);
```

The two channels above only show how to open them; in real code, manage them with try-with-resources or an object with clear lifecycle ownership. If the provider does not support an option or the file system has specialized behavior, opening/writing may fail or exhibit semantics different from application expectations. Check provider documentation and run tests in the deployment environment.

`SYNC` and `DSYNC` can be combined with options like `CREATE`, `WRITE`, `APPEND`, or `TRUNCATE_EXISTING` when supported by the provider. Avoid conflicting combinations such as pairing `APPEND` with arbitrary write offsets; for appending, use `write(buffer)` and let the provider position at EOF.

### Writing Multiple Records Over the Same Channel

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void appendJournal(Path path, Iterable<byte[]> records) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND,
            StandardOpenOption.DSYNC)) {
        for (byte[] record : records) {
            ByteBuffer buffer = ByteBuffer.wrap(record);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
        }
    }
}
```

Each `write` through the channel obeys the selected sync mode. If one record is written across multiple `write` calls due to partial writes, earlier parts may already be synchronized before the entire record finishes. If the process stops mid-record, the file can still end with an incomplete record. `SYNC`/`DSYNC` do not turn a sequence of multiple writes into an atomic transaction.

## 6. Distinguishing from `flush`, `close`, and `force`

The mechanisms below operate at different layers:

| Mechanism | When It Takes Effect | Primary Scope |
|---|---|---|
| `flush()` | When called on buffered stream/writer | Pushes data out of Java buffers to underlying layer |
| `close()` | When resource is closed | Completes/releases resource; buffered streams usually flush before closing |
| `FileChannel.force(false)` | When explicitly called by application | Requests syncing modified file content |
| `FileChannel.force(true)` | When explicitly called by application | Requests syncing modified file content and metadata |
| Open with `DSYNC` | Throughout channel lifetime | Requests content sync on each update |
| Open with `SYNC` | Throughout channel lifetime | Requests content and metadata sync on each update |

### `flush()` Is Not Device Synchronization

If using `BufferedOutputStream`, `write()` may update only the Java buffer. `flush()` pushes bytes down to the underlying stream. If the underlying stream writes to a channel opened with `DSYNC`, channel writes undergo that sync mode. If the underlying stream is a regular channel, `flush()` does not add a `force` request on its own.

### `close()` Does Not Replace `force`

Closing a resource releases handles and typically flushes Java-layer buffers. For channels opened with `SYNC` or `DSYNC`, updates written through the channel follow the corresponding sync mode. For regular channels, calling `close()` alone provides no universal guarantee that data survives power loss.

### `force()` Is an Explicit Checkpoint

`force(false)` and `force(true)` are useful when an application wants to batch multiple updates and request synchronization at a commit point. `SYNC`/`DSYNC` apply sync requests on every write update. If a channel is already opened with either option, calling `force()` additionally may be redundant for updates already synced under that mode, though it may still serve as an explicit synchronization point in the design. Measure and verify behavior on the specific provider.

## 7. `SYNC`/`DSYNC` Do Not Make Records Atomic

This is an important limitation. A synchronous write does not mean a logical record is written atomically. `FileChannel.write(ByteBuffer)` can write fewer bytes than remain in the buffer; the application may need multiple `write` calls. A crash between writes can still leave the start of a record without its tail.

Example record structure:

```text
length | sequence | payload | checksum
```

On startup, the reader must:

1. Read the full header and verify `length` is within bounds.
2. Read the full payload and checksum.
3. Verify checksum and sequence number.
4. Accept only complete records matching commit rules.
5. Stop at an incomplete trailing record and handle the tail according to policy.

`DSYNC` ensures written bytes receive per-operation sync requests, but does not confirm that a record committed. Protecting logical boundaries requires framing, checksums, sequence/commit markers, journal recovery, or snapshots/generations.

If a record is composed of multiple fields, encode the entire record into one buffer before writing to reduce the number of `write` calls. This lowers the chance of interruption between fields, though it does not guarantee a single write always finishes or is atomic. Partial writes and truncated records must still be handled.

## 8. `SYNC`/`DSYNC` Do Not Synchronize Directory Entries

A file has two state layers to distinguish:

- Content and metadata of the file itself.
- The entry in the directory linking the filename to the file object.

`SYNC` requests synchronization of file metadata; that does not mean the directory entry was synchronized. When creating a new file, renaming, or replacing a file, the namespace change occurs in the parent directory. Java NIO.2 does not provide a universal portable API to open and force directories the way some OSes allow via native APIs.

Thus, even when payload is written with `SYNC` or `DSYNC`, the application must still be cautious regarding crashes/power loss right after create or rename. If durability requirements cover ensuring the new filename exists after restart, test on the target platform, understand the OS's directory sync mechanism, and maintain backups/recovery capabilities.

### Combining with Safe Replacement

A file update workflow may consist of:

1. Create a temporary file on the same file system as the target.
2. Open the temporary file with `DSYNC` or `SYNC` as required.
3. Write complete content, handle partial writes, and close the channel.
4. Check size, version, checksum, and structure.
5. Publish using `Files.move(..., ATOMIC_MOVE)` if supported by the provider.
6. Retain old versions or prior generations per retention rules for recovery.

Syncing temporary file content and publishing the filename are two separate steps. Atomic move protects namespace visibility/atomicity when supported; `SYNC`/`DSYNC` request syncing file content/metadata updates. Neither mechanism replaces the other.

## 9. Choosing `SYNC` or `DSYNC` by Workload

| Workload | Starting Choice | Rationale and Notes |
|---|---|---|
| Append-only journal, record content is key | `DSYNC` | Requests record byte sync; still needs framing, checksums, and truncated-tail handling. |
| File updates where file metadata must sync every time | `SYNC` | Broader sync scope; measure metadata cost. |
| Snapshot written once then published | Normal channel + `force(true)` before move | Gives explicit force point; still must handle atomic publication and directory durability. |
| Regenerable cache | Normal writes or batch checkpoints | Avoid per-write sync overhead if cache loss loses no canonical data. |
| Multiple records suitable for group commit | Normal channel + batch `force`, or `DSYNC` per record | Pick per max loss window and required latency. |
| File needing random updates across regions | `DSYNC` or `SYNC` after benchmarking | Define commit region; positional writes do not create multi-region transactions. |

These are initial guidelines. If an application needs to confirm each transaction is durable before returning success, per-update sync mode can fit. If a small data-loss window is acceptable, group commit can raise throughput, provided it is clearly stated when transactions count as committed.

### Performance Cost

Synchronous writes can force each write to wait for the device to finish syncing. Device and file system latency can be far higher than writing to cache. When writing many small records, higher sync counts can sharply drop throughput.

Ways to reduce overhead while keeping the data contract:

- Encode multiple fields of a record into one buffer before writing.
- Batch multiple records if business rules allow group commit.
- Use a single writer to serialize updates and reduce contention.
- Benchmark `DSYNC`, `SYNC`, and batch `force` on the same data.
- Avoid synchronous I/O for regenerable cache data unless needed.
- Set timeouts and backpressure to prevent unbounded write queues.

Do not lower synchronization levels just to improve benchmarks if doing so alters the product's data-loss commitment.

## 10. Multiple Writers, Appends, and Inter-Process Locking

`SYNC` and `DSYNC` are not locks. Two processes opening the same journal with `APPEND` and `DSYNC` still need a coordination protocol. If one record takes multiple write calls, writes from the two writers can interleave depending on provider and file system.

One way to organize this is using a stable lock file:

1. Every writer opens the same lock file.
2. Acquire a `FileLock` before allocating a sequence number or appending a record.
3. Write the complete record according to the defined format.
4. Wait for the synchronous write under `DSYNC`/`SYNC` to complete.
5. Update necessary commit state, then release the lock.

All processes must follow the same protocol. `FileLock` can be advisory, and behavior on network file systems depends on the provider. Do not delete and recreate the lock file while another process might hold the lock. Locking also does not replace checksums or recovery.

With a single writer process, keep the channel open long-term to avoid repeated open/close costs. If multiple threads in the same JVM append concurrently, synchronize record creation and writing to guarantee sequence order and record boundaries.

## 11. Provider, OS, and Hardware Limitations

Java exposes standard options, but the file system provider and OS determine how they map to underlying I/O mechanisms. Keep in mind:

- Network file systems may have different caches, write acknowledgements, and durability semantics than local file systems.
- Custom providers may not fully support all open options.
- Devices with write caches or controllers can alter the practical meaning of synchronization.
- Container volumes may reside on the host's file system or another storage tier.
- Synchronous writes can increase tail latency, especially under heavy device load.
- Syncing file content does not automatically guarantee directory entries after create/rename.

Do not assume results on a developer laptop prove durability in production. Record Java runtime, OS, file system type, volume type, and device details in test reports.

## 12. Error Handling with `SYNC`/`DSYNC`

Synchronous writes can still fail. Exceptions may appear when opening the channel, writing, forcing, or closing:

- `AccessDeniedException`: insufficient permissions or access denied by provider.
- `NoSuchFileException`: path or required component does not exist.
- `FileSystemException`: specific file system error, such as device or file state issues.
- `IOException`: general I/O error during write/sync/close.
- `UnsupportedOperationException`: provider does not support an operation or option in that context.

Never catch a sync error and proceed to report transaction success. If a `DSYNC`/`SYNC` write throws an error, the application cannot treat the data as committed per requirements. Preserve the primary exception; if cleanup or close also fails, attach secondary errors to the suppressed list.

Example:

```java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.DSYNC)) {
    writeRecord(channel, encodedRecord);
} catch (IOException failure) {
    logger.error("Failed to durably write journal: {}", path, failure);
    throw failure;
}
```

`writeRecord` and `logger` are application-defined. When logging errors, do not include sensitive contents or keys in messages. Inspect suppressed exceptions if `close()` also fails.

## 13. Testing and Benchmarking

Proper testing verifies both performance and recovery. Compare at least three modes: normal writes, `DSYNC`, and `SYNC`; also compare `force(false)`/`force(true)` in batches if considering group commit.

### Metrics to Measure

- Throughput: records or bytes written per second.
- Latency: per-write duration and p95/p99 under concurrent load.
- Number of `write` calls and synchronization calls.
- CPU, heap, direct/native memory, and thread contention.
- Startup recovery time after simulated crashes.
- Rate of truncated records or bad checksums in fault tests.

### Test Cases

1. Open channel with `DSYNC`, write record, and verify reader reads content after closing channel.
2. Open channel with `SYNC`, update file content and metadata; record latency.
3. Write many small records to compare per-write sync vs. group commit.
4. Terminate process mid-way while writing a multi-part record; verify recovery rejects the incomplete record.
5. Simulate device or file system errors if the test environment supports it; verify application does not report commit success.
6. Create a new file and rename after `force`; test namespace state after restart on the target file system.
7. Two concurrent writers appending; verify locks, sequence numbers, and record boundaries.
8. Run on local file systems and network/container volumes if supported by the product.

Process crash is not equivalent to power loss: the OS can still keep flushing the page cache after the process dies. Evaluating power-loss durability requires a suitable test environment or storage-layer fault injection; never infer it from killing a process.

## 14. Common Mistakes

### Assuming `DSYNC` Syncs All Metadata

`DSYNC` focuses on file content. If file metadata also needs syncing on every update, consider `SYNC`.

### Assuming `SYNC` Covers the Parent Directory

`SYNC` applies to the file's content and metadata. Directory entries after create/rename are a separate layer, and there is no portable directory force API in Java NIO.2.

### Treating `SYNC`/`DSYNC` as Atomic Transactions

A record may be written across multiple write calls. An interruption mid-way can still leave an incomplete record. Framing, checksums, and commit/recovery logic are required.

### Using Synchronous I/O for Every File

Per-write synchronization can drive up latency and cut throughput. Choose based on acceptable data loss rather than applying it uniformly.

### Confusing `flush` with `force`

`flush` only pushes Java buffers to the underlying layer. `force` requests file synchronization; `SYNC`/`DSYNC` sets sync mode on updates.

### Not Testing the Actual File System

Providers, network file systems, container volumes, and hardware devices may have different semantics. Test on the actual deployment platform.

## 15. Selection Workflow

1. Identify which data must not be lost once the application reports success.
2. Determine whether file metadata must sync after each write or only content.
3. If per-update content sync is required, evaluate `DSYNC`.
4. If per-update content and file metadata sync are required, evaluate `SYNC`.
5. If updates can be batched, evaluate a regular channel combined with batched `force`.
6. Design record boundaries, checksums, sequences, and recovery because synchronous writes do not create transactions.
7. Design separate locking/writer protocols because `SYNC`/`DSYNC` do not prevent competing writers.
8. Verify filename publication separately from content durability.
9. Benchmark and inject faults on the target file system before finalizing.

## Hands-On Exercise

Create a binary journal with records consisting of `length`, `sequenceNumber`, `payload`, and `checksum`. Implement three modes: a regular write channel followed by `force(false)` after each batch; a channel opened with `DSYNC`; and a channel opened with `SYNC`. Use identical datasets and measure throughput, p95/p99 latency, records per second, and recovery time.

Next, intentionally kill the program mid-way through writing a record. On restart, the parser must distinguish a clean EOF at a record boundary from a truncated header/payload, verify checksums, and replay only valid records. Add inter-process locking so two writers never allocate duplicate sequence numbers or interleave writes.

Finally, create a temporary snapshot file, force content, validate, and publish via atomic move. Specifically test creating a file, renaming, and crashing right after publication. Write an explanation of why `SYNC`, `DSYNC`, `force(true)`, and atomic move protect different aspects of the data.
