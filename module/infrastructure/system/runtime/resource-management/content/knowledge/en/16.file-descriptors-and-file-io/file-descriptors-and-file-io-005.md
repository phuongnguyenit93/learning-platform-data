# Handling Failed File Opens or Partially Completed Read/Write Operations

File operations do not always succeed completely in a single API call. Opening can fail due to path issues, permissions, file descriptor limits, or an unavailable filesystem. After opening succeeds, a read may return fewer bytes than requested; a channel write may also write only part of a buffer. Errors can also occur mid-operation, during flush, or when closing the resource.

Applications must distinguish file-open errors from I/O errors after opening, distinguish EOF from a partial read, and accurately track the offsets read/written. Retries must depend on the error type and data state; blindly retrying an entire operation after a partial write can produce duplicate data or corrupt the file.

## 1. Lifecycle of a File I/O Operation

A read/write operation typically has the following stages:

1. Validate the path and choose open options.
2. Open the file, creating a channel or stream.
3. Read/write data in chunks.
4. Check bytes processed and termination conditions.
5. Flush buffered data if required by the API.
6. Close the channel/stream and handle close errors.
7. Verify integrity or commit state if business logic requires.

Succeeding at open confirms only that the runtime obtained a handle for the operation at that moment. It does not guarantee subsequent read/write calls will succeed. The device can run out of space, the filesystem can disconnect, permissions can change, or I/O errors can be detected later.

~~~text
Validate path and options
          |
          v
       Open file
       /      \
   failure   success
     |          |
 classify     read/write loop
 and handle       |
                  v
             flush/force
                  |
                  v
                close
                  |
                  v
        verify result / commit
~~~

Each stage needs its own error policy. Do not lump everything into one `catch IOException` and retry the whole operation without knowing how far it progressed.

## 2. Classifying File-Open Errors

Java NIO typically represents file errors using subtypes of `IOException`. Catching subtypes helps distinguish errors fixable by correcting input from potentially transient errors.

| Exception | Common Cause | Handling Approach |
| --- | --- | --- |
| `NoSuchFileException` | File or directory component does not exist | Verify path; create directory/file if valid for business logic |
| `AccessDeniedException` | Insufficient read/write permission or policy denial | Check owner, permissions, ACL, and process identity |
| `FileAlreadyExistsException` | Creating a file with `CREATE_NEW` when destination already exists | Handle naming conflict or choose idempotent behavior |
| `NotDirectoryException` | A path component expected to be a directory is not | Fix path structure |
| `FileSystemException` | Specific filesystem error, e.g., mount or device | Inspect reason, `file`, and `otherFile`; evaluate bounded retry |
| `IOException` | General I/O error | Record cause and state; do not assume transient by default |

### 2.1. Verify Path and Working Directory

Relative paths resolve against the process's working directory, which can differ between developer machines, service managers, and containers. On failure, log the normalized path and working directory per logging policy; avoid logging sensitive data inside filenames or queries.

~~~java
Path path = Path.of("data", "input.bin").toAbsolutePath().normalize();
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

Do not assume a relative path always points to the project directory. In production, use configured absolute paths or a clearly defined base directory.

### 2.2. Do Not Rely on exists Before open as a Guarantee

The following pattern has a race condition:

~~~java
if (Files.exists(path)) {
    return Files.newInputStream(path);
}
~~~

The file can be deleted or permissions changed between `exists` and `open`. The open operation itself is the decision point. Perform `open` directly and handle the corresponding exception.

If exclusive creation is needed, use `CREATE_NEW` so the filesystem checks existence and creates the file atomically in one operation. Avoid checking beforehand and then creating, because another process can create the file between the two steps.

### 2.3. Creating Parent Directories

If business logic permits creating parent directories, use `createDirectories`:

~~~java
Files.createDirectories(path.getParent());
try (OutputStream output = Files.newOutputStream(
        path, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
    writeContent(output);
}
~~~

`createDirectories` creates any missing parent directories. If the path already exists as a directory, the operation is not necessarily an error. However, if a path component is a regular file or permissions are insufficient, it will fail.

Do not automatically create directories on every `NoSuchFileException` when the path may be a mandatory input; creating directories improperly can mask configuration errors.

## 3. Choosing the Right OpenOption for the Purpose

Open options directly affect existing data. Choosing the wrong one can wipe content or create unintended files.

| Option | Meaning |
| --- | --- |
| `READ` | Open for reading |
| `WRITE` | Open for writing |
| `CREATE` | Create file if it does not exist |
| `CREATE_NEW` | Create only if it does not exist; fail if it already exists |
| `TRUNCATE_EXISTING` | Clear existing content when opening for writing |
| `APPEND` | Write at the end of the file per provider semantics |
| `DELETE_ON_CLOSE` | Request file deletion on close if provider supports it |
| `SYNC` / `DSYNC` | Request synchronous updates of data or metadata per provider semantics |

### 3.1. Avoid Accidentally Truncating Data

~~~java
Files.newOutputStream(path); 
~~~

Default options for `newOutputStream` can create a new file or truncate an existing file. If appending is needed, specify `APPEND` explicitly. If overwriting must be prevented, use `CREATE_NEW`. If safe replacement is desired, write to a temporary file and perform a separate replace step.

Do not use `TRUNCATE_EXISTING` before confirming the target file can be replaced. If a subsequent write step fails, the old file's content is already lost.

### 3.2. Creating a New File Without Overwriting

~~~java
try (SeekableByteChannel channel = Files.newByteChannel(
        path,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    writeAll(channel, source);
}
~~~

`CREATE_NEW` suits uniquely named files, markers, or outputs where overwriting other data must be avoided. If `FileAlreadyExistsException` occurs, treat it as a conflict or check prior job state; do not automatically switch to truncate.

### 3.3. Append Does Not Create a Transaction

`APPEND` places data at the end of the file as supported by the provider. It does not guarantee that a large record is always written atomically across all environments, nor that two writers will not interleave data if writing to the same file concurrently. If multiple writers must write to a shared file, use a single writer owner/queue, appropriate locking, or a log format with framing and recovery.

## 4. File Descriptors and Failures to Open Files

On an operating system, a file descriptor or handle is a resource used to access files, sockets, pipes, and certain other I/O objects. The JVM can hold descriptors for streams, channels, sockets, directory watchers, and native libraries.

If an application opens resources without closing them, the descriptor count climbs. Upon hitting the limit, opening new files or creating sockets can fail even when plenty of heap remains.

### 4.1. Signs of File Descriptor Exhaustion

On Linux, errors typically report messages such as `Too many open files`. Some Java APIs wrap the error in `FileSystemException` or `IOException` with the corresponding OS cause.

Common causes:
- Stream or channel not closed on an exception branch.
- Each request creates a new file/socket and forgets cleanup.
- `DirectoryStream` or `WatchService` outlives its owner.
- Connection pool or HTTP client opens too many sockets.
- Log rotation or file watchers retain old handles.
- Process/container `nofile` limit is lower than actual demand.

### 4.2. Checking Descriptors on Linux

Common diagnostic commands:

~~~text
cat /proc/<pid>/limits
ls -l /proc/<pid>/fd
lsof -p <pid>
ulimit -n
~~~

Run commands in an environment with permission to inspect the process. `/proc/<pid>/fd` shows the process's descriptors; `lsof` helps classify files, sockets, and pipes. `ulimit -n` reflects the current shell's limit, not necessarily the limit applied to a service process launched by systemd or a container runtime.

### 4.3. Do Not Only Raise ulimit

Increasing the descriptor limit may be necessary if legitimate workloads exceed the default, but it does not fix leaks. First measure descriptor counts by type and over time. If counts rise with every request or fail to drop after load ends, find the owner that is not closing resources.

The descriptor budget must leave room for logs, inbound/outbound sockets, data files, libraries, health checks, and operational tasks. Do not set the limit equal to average peak usage; leave headroom for bursts and rollouts.

## 5. Managing Ownership and Closing Files Properly

Streams and channels generally implement `AutoCloseable`. Use try-with-resources to close even when reading/writing throws an exception.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    readContent(channel);
}
~~~

If multiple resources are opened in the same scope, declare them in the same try-with-resources. Java closes them in reverse order of initialization. If the `try` body throws an exception and `close` also throws an exception, the close exception is recorded as a suppressed exception.

### 5.1. Who Is the Owner?

The component that opens a stream/channel is usually the owner and must close it. If a component receives a stream from a caller, the API contract must state whether it owns and closes that stream or merely borrows it to read.

Do not close a caller-owned resource unless the contract transfers ownership. Conversely, the caller must not retain the resource after the owner has closed it.

### 5.2. Close Can Also Fail

Do not ignore close errors when data must be written completely. With buffered output, errors may surface only during `flush` or `close` because data remained in the buffer. With a file channel, write errors can surface at `write` or `force`.

Try-with-resources guarantees `close` is called; it does not guarantee `close` succeeds. Record `IOException` on close and determine whether the output file is considered complete or requires recovery.

### 5.3. Do Not Swallow Exceptions

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    writeData(output);
} catch (IOException ignored) {
    // Do not do this for data that must be guaranteed.
}
~~~

Swallowing exceptions causes the system to report success even though the file may contain only partial data. If handling the error at a boundary, log with context, update job status, and return an explicit failure result.

## 6. Partial Read: Reading Fewer Bytes Than Requested

A single `read` does not always fill the buffer. On `InputStream`, `read(byte[], off, len)` returns the number of bytes actually read, which may be less than `len`. A value of `-1` signals EOF; it is not an error.

On `ReadableByteChannel` or `FileChannel`:
- A positive value is the number of bytes read.
- `-1` signals end-of-stream.
- `0` can occur when no bytes were read in that call or the buffer has no remaining space; evaluate channel type and buffer state.

Do not assume a single `read` will fetch a full record size or fill the buffer capacity.

### 6.1. Reading InputStream in a Loop

~~~java
byte[] buffer = new byte[8192];
int count;

try (InputStream input = Files.newInputStream(path)) {
    while ((count = input.read(buffer)) != -1) {
        process(buffer, 0, count);
    }
}
~~~

The loop processes the exact number of bytes actually read. Do not pass the entire buffer to `process` if `count` is smaller than `buffer.length`, because the remainder can contain stale data or default values.

### 6.2. Reading an Exact Expected Byte Count

If a protocol or file format requires exactly N bytes, loop until N bytes are read or EOF is reached:

~~~java
static void readFully(InputStream input, byte[] target)
        throws IOException {
    int offset = 0;

    while (offset < target.length) {
        int count = input.read(target, offset, target.length - offset);
        if (count < 0) {
            throw new EOFException("Unexpected end of input");
        }
        if (count == 0) {
            throw new IOException("FileChannel made no read progress");
        }
        offset += count;
    }
}
~~~

With standard `InputStream` and a positive length, `read` generally attempts to read at least one byte or return EOF; returning `0` should not turn into a busy loop in a custom implementation. When using a library-defined stream, check the implementation's contract and have a no-progress detection policy.

Java also provides `DataInputStream.readFully` to read the required bytes or throw `EOFException`. Use the appropriate API rather than assuming a single `read` fills the array.

### 6.3. EOF Differs from Partial Read

EOF is indicated only when the API returns `-1`. A `read` returning 300 bytes when the caller requested 1,024 bytes does not mean the file has ended; the next call may return the remaining bytes.

If the file contains fixed-length records, EOF before completing a record usually indicates truncated data or a malformed format. If the file is a variable-length stream, EOF may be a valid termination. Decide based on the protocol and framing.

### 6.4. Reading with ByteBuffer

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(8192);

    while (true) {
        int count = channel.read(buffer);
        if (count < 0) {
            break;
        }
        if (count == 0) {
            continue;
        }

        buffer.flip();
        consume(buffer);
        buffer.compact();
    }

    buffer.flip();
    consumeRemaining(buffer);
}
~~~

After `read`, the buffer is in write mode with `position` at the end of the newly read data. `flip` switches to read mode so the consumer can read from the start up to `position`. `compact` retains unconsumed bytes and sets `position` after the remaining data so the next `read` appends there.

With `FileChannel` on a regular file, blocking operations typically make progress while the buffer has space and data is available. Zero-progress loops should be carefully evaluated if code is generalized to other channels; never spin infinitely on a non-blocking channel.

## 7. Partial Write: Writing Less Than the Full Buffer

`WritableByteChannel.write(ByteBuffer)` can write fewer bytes than remaining in the buffer. After the call, the buffer's `position` advances by the number of bytes written. The caller must continue from the current `position` until the buffer has no remaining data.

~~~java
static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("FileChannel made no write progress");
        }
    }
}
~~~

This example illustrates a blocking `FileChannel` with a finite buffer source. If generalizing code to non-blocking channels, do not use `Thread.onSpinWait` as a wait strategy; register readiness with a `Selector` or event-loop mechanism. For channels making no progress, enforce a timeout or bound to avoid a busy loop.

### 7.1. Do Not Reset Position After a Partial Write

Suppose a buffer has 1,000 bytes and the first `write` writes 400 bytes. The buffer's `position` is now 400. The next call must write the remaining 600 bytes.

Calling `rewind` or resetting `position` to 0 can write the first 400 bytes twice. Creating a new buffer from the entire payload and retrying from the start can leave a duplicate prefix in the file.

Tracking `position`/offset is essential to resume writing the exact remaining portion.

### 7.2. Writing Fully with OutputStream

`OutputStream.write(byte[], off, len)` does not return the number of bytes written. The API contract requires writing the specified bytes or throwing `IOException`, but if an exception occurs, the caller has no exact offset indicating how many bytes actually reached the underlying destination.

Therefore, after an `OutputStream.write` failure, do not retry the entire payload into the same append file without a framing/idempotency mechanism. A partial write may already have occurred before the error was detected. For data requiring exact recovery, use an offset-tracked write protocol or a temporary file that can be atomically replaced.

### 7.3. transferTo and transferFrom Can Also Be Partial

`FileChannel.transferTo` and `transferFrom` can transfer fewer bytes than requested. The caller must update the offset and loop until complete, EOF, or a stop condition is reached. Do not assume a single transfer always moves the entire byte range.

If transfer returns `0`, identify the cause and channel type. On a non-blocking socket channel, waiting for readiness may be needed; on a file channel, zero progress must be checked to prevent an infinite loop.

## 8. No Progress and Infinite Loops

A read/write loop must have clear termination conditions:
- Required number of bytes processed.
- EOF.
- Exception.
- Deadline expired.
- Cancellation accepted.
- Zero-progress count exceeding an allowed threshold.

If code loops only on buffer remaining data without handling `write` returning `0`, it can create a busy loop. If code treats `0` as EOF, data can be skipped.

With non-blocking channels, `0` usually means it is not currently possible to read/write more. Use `Selector` to wait for `OP_READ` or `OP_WRITE` instead of spinning continuously.

~~~java
// Concept for non-blocking channel:
// 1. Call write(buffer).
// 2. If buffer still has data, register OP_WRITE.
// 3. Wait for selector to report writable.
// 4. Resume from current position.
// 5. Clear interest when buffer is empty.
~~~

`FileChannel` is a blocking channel and cannot be switched to non-blocking mode. `Selector` is typically used with `SelectableChannel` such as `SocketChannel`, not `FileChannel`.

## 9. Truncated Files or Partially Written Records

If a process stops mid-write, a file may contain a prefix without the rest. A file existing with size greater than 0 does not prove valid content.

For record formats:
- Write length/header before payload per the defined format.
- Include a checksum or hash to detect missing/corrupted payloads.
- Define commit markers or footers if needed.
- On read, verify full length and checksum before accepting the record.
- Skip or recover trailing partial records according to format semantics.

Do not treat a partial record as complete data. For append logs, use a format that enables identifying incomplete records after a crash.

### 9.1. Write to a Temporary File and Replace

To avoid corrupting the old file while creating a new version, write to a temporary file on the same filesystem and move it to the target:

~~~java
Path temp = Files.createTempFile(target.getParent(), "write-", ".tmp");

try {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writeFully(channel, ByteBuffer.wrap(payload));
        channel.force(true);
    }

    Files.move(
            temp,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);

} catch (IOException failure) {
    try {
        Files.deleteIfExists(temp);
    } catch (IOException cleanupFailure) {
        failure.addSuppressed(cleanupFailure);
    }
    throw failure;
}
~~~

In this example, `move` is inside the same `try` so a move failure also triggers temporary file cleanup.

This pattern illustrates the write-then-replace strategy. `ATOMIC_MOVE` is supported only when the filesystem/provider permits; if unsupported, `move` can throw `AtomicMoveNotSupportedException`. When using `ATOMIC_MOVE`, other options may be ignored by the provider; if `target` already exists, whether it replaces or fails depends on the implementation. Check provider semantics and do not silently drop `ATOMIC_MOVE` and still claim the operation is atomic.

Different filesystems or network storage have different durability semantics. `force(true)` requests forcing updates to file metadata/content per the API, but it should not be treated as a universal guarantee that every hardware cache layer or directory metadata is committed identically across all platforms.

### 9.2. Do Not Accidentally Delete the Target File During Cleanup

In the example, only the temporary file is deleted when the operation fails. Do not delete `target` in `finally` because `target` may hold the previous valid data version. When temporary file cleanup also fails, record the cleanup error without losing the original exception.

### 9.3. Idempotency on Retry

If an operation may have written partially before reporting an error, retry logic must know:
- Write to a new file or append to the existing file?
- Can the committed offset be determined?
- Is there a record ID to detect duplicates?
- Can the whole file be replaced via a temporary file?
- Must the file be truncated back to a verified checkpoint?

Do not retry from byte 0 into the same append file unless the format and protocol guarantee that doing so is safe.

## 10. Distinguishing Open Errors, Read/Write Errors, and Close Errors

| Stage | Example Errors | What to Preserve |
| --- | --- | --- |
| Open | `NoSuchFileException`, `AccessDeniedException`, `Too many open files` | Path, options, process identity, descriptor usage |
| Read | `IOException`, device/mount error, EOF before complete record | Offset, bytes received, expected length |
| Write | Disk full, quota exceeded, `IOException` | Offset/position, bytes written if API provides |
| Flush | Buffer could not be pushed to lower layer | Buffer state and unflushed content |
| Force/sync | Error requesting data synchronization | File may not yet be durable as required |
| Close | `IOException` when releasing/flushing resource | Final output may be incomplete |

Errors can occur after partial processing. Logging should indicate the stage, normalized path, operation, offset/length, and cause. Avoid logging file contents or sensitive data.

## 11. Conditional Retry

Retry is appropriate only when the error is likely transient and the operation can be safely repeated.

### 11.1. Cases Not to Retry Immediately

- `AccessDeniedException`: usually requires fixing permissions or identity.
- `NoSuchFileException`: if the file is a required input, fix the path or provisioning.
- `FileAlreadyExistsException` with `CREATE_NEW`: requires conflict handling.
- Disk full or quota exceeded: immediate retry creates no extra disk space.
- `Too many open files`: close descriptors or adjust limits after finding the root cause.
- Invalid path or option: fix configuration/code.

### 11.2. Retryable Cases

Some I/O errors on network filesystems or temporary storage conditions can recover. When retrying:
- Use a maximum attempt count.
- Use exponential backoff and jitter.
- Respect an overall deadline.
- Close the old resource before reopening.
- Determine the state of already-written data.
- Emit metrics for attempts and outcomes.
- Do not concurrently retry multiple copies of the same non-idempotent operation.

### 11.3. Do Not Retry a Partial Error as If Nothing Happened

If `FileChannel` wrote 400 bytes out of 1,000 bytes, continuing from the current position may be safe within the same channel if the file state remains trustworthy. If the channel failed and must be reopened, verify file size/offset or use a temporary file/checkpoint. Do not assume zero bytes were written simply because the final `write` threw an exception.

## 12. Buffered I/O and Flush

`BufferedOutputStream` and `BufferedWriter` hold data temporarily in memory to reduce I/O calls. `write` may write only to the buffer; errors may appear when the buffer fills, on `flush`, or on `close`.

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writer.write("record");
    writer.newLine();
    writer.flush();
}
~~~

`flush` requests pushing data from the Java buffer down to the underlying stream/writer. It does not mean data has been persisted durably to the storage device. If durability is required, use an appropriate API such as `FileChannel.force` and understand filesystem semantics.

### 12.1. Flush Does Not Replace Close

`close` releases the resource and typically flushes the buffer before closing. If `flush` or `close` fails, treat the output as potentially incomplete. Do not ignore exceptions just because earlier `write` calls reported no error.

### 12.2. Do Not Flush After Every Byte

Flushing too frequently reduces buffering effectiveness and increases syscall/I/O overhead. Choose flush boundaries by record, batch, checkpoint, or durability requirements. For logs needing reduced data loss on crash, choose a flush policy balancing latency and durability trade-offs.

## 13. Reading Large Files and Managing Memory

`Files.readAllBytes` or `readString` are convenient for small files of controlled size. For large files or untrusted input, reading everything onto the heap can cause large allocations or `OutOfMemoryError`.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[64 * 1024];
    int count;

    while ((count = input.read(buffer)) != -1) {
        processChunk(buffer, count);
    }
}
~~~

Streaming bounds application memory to the buffer and necessary state. However, `processChunk` must not retain a reference to `buffer` after the loop overwrites it with the next data; if retention is needed, copy `count` bytes or transfer buffer ownership.

### 13.1. Bounding Input Size

Before reading a file provided by users or external systems, define a valid maximum size. `Files.size` can help with an initial check, but the file can change after checking; still enforce limits during actual reading.

Do not allocate a byte array of a size declared by untrusted input without bounds and overflow checks. When adding offset/length, check for integer overflow and confirm the size fits within budget.

## 14. Charsets and Truncated Text Data

For text, a partial read can end in the middle of a multi-byte UTF-8 character. Do not decode each chunk independently if a byte sequence might be split across chunks. Use a stateful `Reader`/decoder or `CharsetDecoder` to process data chunk by chunk.

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

`BufferedReader` manages character reading and line boundaries. If using `ByteBuffer` and `CharsetDecoder` directly, retain any trailing bytes insufficient to form a complete character across decode calls.

Do not use the machine's default charset for interchange files. Specify UTF-8 or the format's charset to avoid differences across environments.

## 15. Concurrent Multiple Writers and Readers

Multiple threads/processes reading a file concurrently can usually run in parallel if the file is not modified in a way that breaks semantics. Multiple writers modifying one file require coordination.

Risks:
- Two writers append interleaved records.
- One writer truncates while a reader is reading.
- A reader observes an incomplete temporary file.
- Two processes replace the target concurrently and overwrite each other's results.
- Advisory file locks are not obeyed by every process.

With multiple writers, consider a single writer owner with a bounded queue, file rotation, or a log format with record framing. `FileLock` can help coordinate across processes within provider/OS support, but it does not replace a consistent protocol and not all filesystems share identical semantics.

## 16. Observability and Diagnostics

Monitor errors, resource counts, and I/O progress:

| Group | Metrics/Logs | Purpose |
| --- | --- | --- |
| Open | Open success/failure, exception type, latency | Find path, permission, and filesystem errors |
| Descriptor | Open FD count, FD limit, socket/file breakdown | Detect leaks or limit exhaustion |
| Read | Bytes read, EOF, short reads, read latency | Distinguish small files, EOF, and errors |
| Write | Bytes requested/written, partial write count, failure offset | Determine progress and retry safety |
| Flush/close | Flush/force/close failures | Detect errors occurring at end of lifecycle |
| Storage | Free space, quota, inodes, mount health | Find filesystem root causes |
| Integrity | Record length, checksum, temp file age | Detect truncated or uncommitted data |
| Application | Task retries, timeouts, rejections, end-to-end latency | Correlate I/O errors with runtime load |

Recording byte counts and offsets helps investigate partial I/O. Avoid logging every small read/write at INFO level under heavy workloads; use aggregated metrics and detailed logs on error.

## 17. Troubleshooting Workflow

When opening, reading, or writing a file fails:

1. Identify the operation and stage: open, read, write, flush, force, or close.
2. Record exception class, cause, normalized path, and open options.
3. Check permissions, path, file type, and working directory.
4. Check free space, quota, mount health, and descriptor limits.
5. Determine how many bytes the API processed and the current offset.
6. If reading, distinguish valid EOF from a truncated record.
7. If writing, determine what data was written and the file's state.
8. Close the old resource; do not continue using a failed channel unless the contract permits.
9. Choose bounded retry only if the operation is idempotent and the error can be transient.
10. If output integrity is required, write to temp and replace per verified semantics.
11. Verify checksum/length or re-read output as required by business logic.
12. Emit metrics and alerts if errors repeat or descriptors/storage approach thresholds.

## 18. Comprehensive Example: Chunked File Copy

~~~java
static void copyFile(Path source, Path target) throws IOException {
    Path parent = target.toAbsolutePath().normalize().getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "copy-", ".tmp");
    try {
        try (FileChannel input = FileChannel.open(
                     source, StandardOpenOption.READ);
             FileChannel output = FileChannel.open(
                     temp,
                     StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

            while (true) {
                buffer.clear();
                int count = input.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    throw new IOException("FileChannel made no read progress");
                }

                buffer.flip();
                while (buffer.hasRemaining()) {
                    int written = output.write(buffer);
                    if (written == 0) {
                        throw new IOException("FileChannel made no write progress");
                    }
                }
            }

            output.force(true);
        }

        Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This example illustrates key principles:
- Creating the temporary file in the same destination directory to maximize the chance of moving within the same filesystem.
- Reading chunk by chunk instead of loading the entire file onto the heap.
- Managing the buffer by `position` and `limit`.
- Looping writes until the buffer is consumed.
- Calling `force` before moving per API-level durability requirements.
- Replacing `target` only after the copy completes.

The snippet still needs to account for file permissions, metadata, unsupported atomic moves, and directory durability per platform. With `FileChannel` on regular blocking files, read/write normally makes progress; the example throws `IOException` on zero progress to prevent an infinite loop. If using a non-blocking channel, use a `Selector` instead of this zero-progress handling. If atomic move is unsupported, any fallback decision must match integrity requirements rather than silently weakening guarantees.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming open success means later I/O always succeeds | Missed errors in read/write/close | Handle errors at every stage |
| Using `exists` before `open` | Race between check and operation | Open directly and handle exceptions |
| Using `TRUNCATE_EXISTING` unchecked | Old file lost before new write succeeds | Write temp then replace |
| Assuming one `read` fills the buffer | Remaining data missed | Loop on actual bytes read |
| Treating a short `read` as EOF | Truncated data | Treat only `-1` as EOF per API contract |
| Assuming one `write` writes the full buffer | Unwritten data lost | Loop on `position`/`hasRemaining` |
| Resetting buffer after partial write | Duplicate prefix written | Resume from current `position` |
| Retrying everything after an append failure | Duplicate records or corrupted file | Track offsets, checkpoints, and idempotency |
| Swallowing flush/close errors | Reports success with incomplete output | Record and propagate errors |
| Opening streams without closing | File descriptor exhaustion | try-with-resources and clear owner |
| Reading huge files with unbounded `readAllBytes` | Heap pressure/OOM | Streaming and size budgets |
| Spinning when non-blocking write returns `0` | High CPU and starved event loop | `Selector`/readiness and deadlines |
| Assuming `force(true)` gives identical guarantees on all filesystems | Overestimating durability | Verify provider/storage semantics |

## 20. Practical Checklist

- [ ] Explicitly select `READ`/`WRITE`/`CREATE`/`CREATE_NEW`/`APPEND`/`TRUNCATE_EXISTING` per business logic.
- [ ] Do not use `exists` as a guarantee before `open`.
- [ ] Distinguish path, permission, descriptor exhaustion, and storage errors.
- [ ] Every stream/channel has an owner and is closed via try-with-resources or an equivalent lifecycle.
- [ ] Handle exceptions on open, read/write, flush/force, and close.
- [ ] Read according to actual byte count; treat only `-1` as EOF.
- [ ] Write the full buffer by looping on `position`/`hasRemaining`.
- [ ] Do not reset the buffer or retry from the beginning without knowing the written offset.
- [ ] Have a deadline/no-progress policy for channels that can return `0`.
- [ ] Use `Selector` for non-blocking selectable channels instead of a busy loop.
- [ ] Bound file/input sizes and read in streaming fashion for large data.
- [ ] Use explicit charsets and process text in chunks with a stateful decoder.
- [ ] Use temp files/atomic moves when safe output replacement is needed.
- [ ] Monitor descriptor count, free space, quota, and mount health.
- [ ] Retry with bounds, backoff, and only when the operation is safe to repeat.
- [ ] Validate length/checksum or framing format to detect partial records.

Reliable file I/O handling requires managing both resource state and data progress. Open can fail due to path, permissions, descriptors, or filesystem; read can return partial data and only `-1` signals EOF; channel writes can require multiple calls to consume the buffer. When the owner closes resources properly, tracks offsets, classifies errors, and retries only with idempotent semantics, the application avoids descriptor leaks, truncated data, duplicate writes, and false success states.
