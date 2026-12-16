# Distinguishing flush, close, and Data Durability Requirements

When writing data to a file in Java, three concepts are frequently confused: **flush**, **close**, and **data durability**. They are related but solve different problems:

- **flush** pushes data currently buffered in the stream down to the underlying layer.
- **close** ends use of the stream and releases resources; buffered output streams typically flush remaining data before closing.
- **Data durability** is the ability of data to survive a process or system crash. To ask the operating system to synchronize file data down to the storage device, you must use mechanisms such as **FileChannel.force** or **FileDescriptor.sync**.

A successful flush() call does not prove data is safely on the storage device. A successful close() call does not automatically create that guarantee either. When designing durable file persistence, understand every buffering layer and pick the right synchronization points.

This lesson falls under **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing persistence with Path, Files, record formats, and directory layouts in Java. Distinguishing these three concepts keeps applications from acknowledging writes prematurely and helps build write and recovery workflows matched to record criticality.

## 1. Data passes through multiple layers before reaching the device

When an application writes text, data commonly passes through several layers:

1. Application code calls Writer.write.
2. BufferedWriter may hold characters in a character buffer.
3. OutputStreamWriter encodes characters into bytes using a charset.
4. BufferedOutputStream may hold bytes in a byte buffer.
5. The underlying stream or channel passes bytes to the operating system.
6. The operating system and storage hardware may keep data in caches before writing to stable media.

High-level diagram:

~~~text
Application
   |
   v
BufferedWriter          Character buffer
   |
   v
OutputStreamWriter      Encode characters to bytes
   |
   v
BufferedOutputStream    Byte buffer
   |
   v
FileOutputStream / FileChannel
   |
   v
Operating system cache
   |
   v
Storage controller and device
~~~

Not every application uses all layers. For example, Files.writeString manages streams internally; another application might write bytes directly through FileChannel. What matters is identifying which layer holds the data and which operation pushes data across that layer.

If you only call write, part of the data may stay in Java buffers. Calling flush pushes data through the stream buffering layers per their contracts, yet the operating system can still hold data in cache. To request file synchronization, the application must invoke a file synchronization API.

## 2. What does flush() do?

flush() asks an output stream to push any data held in its buffer down to the underlying destination. When streams wrap one another, flush calls generally propagate down to the underlying layer.

Example with BufferedWriter:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndFlush(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {

        writer.write(text);
        writer.flush();

        // Buffered characters have been pushed down to the underlying layer.
        // This does not prove the data is durable on the device.
    }
}
~~~

BufferedWriter.flush() drains the character buffer and asks the underlying writer to flush. If the underlying writer is OutputStreamWriter, it passes encoded bytes down to the byte stream. If that byte stream is also buffered, the flush propagates further to drain its buffer as well.

Streams such as BufferedOutputStream, BufferedWriter, DataOutputStream, and OutputStreamWriter implement flush according to their class contracts. For a custom stream wrapper, inspect its documentation or implementation to verify what flush does.

flush() is useful when the application needs written data pushed down to the underlying layer before continuing, for instance:

- Sending a response over an open network stream.
- Writing logs so a monitoring process can read recent entries.
- Pushing data out of application buffers before another synchronization step runs.
- Writing data incrementally during a long-lived session without closing the stream yet.

Do not call flush() after every write(). Excessive flushing hurts performance by eliminating opportunities to batch small writes into larger chunks. Choose flush boundaries based on data visibility and application latency needs.

## 3. flush() is not equivalent to fsync

When flush() completes, data has left the buffers of the involved stream classes. However, it may still reside in the operating system's cache or storage controller cache.

You can compare the milestones as follows:

| Milestone | What was requested | What is not guaranteed |
|---|---|---|
| write() | Passes data into the output stream | Data may remain in Java buffers |
| flush() | Drains stream buffers to the underlying layer | No guarantee data reached stable storage |
| close() | Ends stream and releases resources; buffered writers usually flush remaining data | Does not automatically guarantee physical sync |
| FileChannel.force(...) | Requests file updates be synced per the API contract | Cannot override hardware, provider, or remote storage limits |
| FileDescriptor.sync() | Requests modified data and attributes of the descriptor be synced | Does not replace transactions, atomic renames, or backups |

fsync is an OS-level synchronization mechanism on POSIX platforms. In Java NIO, the closest operation is FileChannel.force. In java.io, FileDescriptor.sync() can be used.

Therefore, if the business requirement is "push data out of Java's buffers," flush() satisfies it. If the requirement is "ask the operating system to synchronize file data," a file synchronization API is required. The two are not interchangeable.

## 4. What does close() do?

close() terminates stream usage and releases associated resources such as file descriptors or OS handles. After closing, the application must no longer use that stream.

For buffered output classes such as BufferedWriter and BufferedOutputStream, closing flushes remaining buffered data before closing the underlying stream. Writer.close() specifies flushing prior to closing. Behavior of other stream classes depends on their specific contracts; never assume every custom class flushes identically.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeAndClose(Path file, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write(text);
        // Even without an explicit flush, closing writes remaining buffered data.
    }
    // writer is closed here.
}
~~~

try-with-resources invokes close() automatically upon exiting the block, even if the block body throws an exception. This prevents handle leaks across error paths.

Closing streams promptly is also helpful when an application finishes a processing phase and wants to release handles so the OS allows other processes to open, delete, or rename the file. This matters especially in environments where deleting or replacing an open file is restricted.

Still, closing a stream does not mean all bytes have reached physical storage. Closing frees resources and fulfills the stream contract; crash durability must be requested explicitly.

## 5. Why handle errors during flush and close?

flush() and close() can throw IOException. For example, a disk may fill up, a drive may disconnect, or a filesystem error may occur while draining buffers. A prior write() returning without error does not guarantee the data was fully written.

~~~java
try (var output = Files.newOutputStream(file)) {
    output.write(bytes);
    output.flush();
} catch (IOException ex) {
    // Record save failure and handle according to recovery policy.
}
~~~

With try-with-resources, if the try body already threw an exception and close() also throws an exception, the close exception is attached as a **suppressed exception**. The primary exception remains the one thrown out. You can inspect suppressed exceptions via getSuppressed() for diagnostics.

~~~java
try {
    writeRecord(file);
} catch (IOException ex) {
    logPrimaryFailure(ex);

    for (Throwable suppressed : ex.getSuppressed()) {
        logCloseFailure(suppressed);
    }
}
~~~

In production applications, logs should capture the operation name, masked path if sensitive, record identifier, and root cause. Never catch IOException and ignore it, and never report success if flush or close fails.

### 5.1. Note on PrintWriter

PrintWriter behaves uniquely: many I/O errors are not thrown as IOException; instead, they are recorded in an internal error flag. If using PrintWriter, call checkError() to test the error state.

~~~java
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeWithPrintWriter(Path file, String text) throws Exception {
    try (PrintWriter writer = new PrintWriter(
            Files.newBufferedWriter(file, StandardCharsets.UTF_8))) {
        writer.println(text);
        writer.flush();

        if (writer.checkError()) {
            throw new java.io.IOException("Failed to write content");
        }
    }
}
~~~

For critical persistence code, BufferedWriter or OutputStream provides clearer error propagation. If PrintWriter is used, remember to check for errors before confirming success.

## 6. What is data durability?

Data durability is the assurance that acknowledged written data survives failures such as:

- Abrupt process termination.
- JVM or operating system crashes.
- Power loss.
- Storage device faults during writes.
- Disconnection from a server or network filesystem.

An application can write to a Java buffer, call flush(), and close the stream while data is still not synced to the device. If power fails before caches flush to stable media, recent data can be lost.

Durability also depends on hardware and configuration: battery-backed caches, controllers, firmware, filesystem journaling, mount options, storage devices, and network protocols. Java can request synchronization through APIs, but cannot guarantee every hardware layer honors the request in every failure mode.

Therefore, express guarantees at concrete levels:

- **Application write completed:** the write call finished.
- **Java buffers drained:** relevant streams were flushed or closed cleanly.
- **File sync requested:** force or sync was called after data reached the channel/descriptor.
- **Safe update write:** combines temporary files, sync, atomic rename, and recovery procedures.
- **Protection against device loss or accidental deletion:** requires backups, independent replicas, and restore testing.

## 7. FileChannel.force() in Java NIO

FileChannel.force(boolean metaData) requests synchronization of updates to the channel's file with the storage device. The boolean parameter controls whether file metadata must also be synced:

- force(false): requests syncing file content; metadata is not required to sync unless needed to ensure content integrity.
- force(true): requests syncing both file content and metadata.

Example writing raw bytes and requesting sync:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path file, String text) throws IOException {
    Path absoluteFile = file.toAbsolutePath().normalize();
    Files.createDirectories(absoluteFile.getParent());
    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            absoluteFile,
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

The write loop continues until ByteBuffer has no remaining bytes because a single channel.write() does not necessarily consume the whole buffer. force(true) is called after data has been written to the channel and before closing it.

This example demonstrates file synchronization, yet it truncates the target file before writing new content. If the process stops midway, the old version is already lost and the new file may hold only partial data. For critical records, write to a temporary file and replace the live file using a safer workflow.

Under Java's contract, the strongest guarantee of force applies when the file resides on a local storage device. For remote filesystems, the same guarantee does not hold. Likewise, do not assume force(true) bypasses every cache or controller/firmware bug.

## 8. FileDescriptor.sync() in java.io

If an application uses FileOutputStream, you can obtain its FileDescriptor via getFD() and call sync():

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void writeAndSync(Path file, String text) throws IOException {
    Files.createDirectories(file.toAbsolutePath().normalize().getParent());
    try (FileOutputStream output = new FileOutputStream(file.toFile())) {
        output.write(text.getBytes(StandardCharsets.UTF_8));
        output.flush();
        output.getFD().sync();
    }
}
~~~

flush() pushes data out of any stream buffers. sync() requests synchronization of modified data and attributes for the file descriptor with the storage device within platform capabilities.

FileOutputStream in this example opens the file for overwriting from the start, truncating existing content. If you must retain the old version during updates, do not run this directly on the live file; apply a temporary-file workflow.

FileDescriptor.sync() can throw SyncFailedException, a subclass of IOException, if the system cannot sync. Never ignore this exception when business requirements treat synchronization as a precondition for acknowledging a save.

In Java NIO, FileChannel.force is generally preferred because channels offer buffer-based writes and explicit position control. FileDescriptor.sync() remains useful in codebases using java.io APIs.

## 9. Flushing a Writer before requesting file sync

When using a Writer, data starts as characters. Before requesting file-level sync, characters must be encoded into bytes and pushed down to the channel or descriptor.

One clear approach is to use FileChannel directly to write encoded bytes:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "records", "user-1001.dat")
               .toAbsolutePath()
               .normalize();
Files.createDirectories(file.getParent());

String text = "User record";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

try (FileChannel channel = FileChannel.open(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
~~~

If you must write through a character stream, ensure the writer has pushed all data and finished encoding before calling force. You can wrap the OutputStream so close() only flushes without closing the channel, letting you close the writer first and then force the channel:

~~~java
import java.io.BufferedWriter;
import java.io.FilterOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.channels.Channels;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTextAndForce(Path file, String text) throws IOException {
    Path absoluteFile = file.toAbsolutePath().normalize();
    Files.createDirectories(absoluteFile.getParent());

    try (FileChannel channel = FileChannel.open(
            absoluteFile,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        OutputStream channelOutput = Channels.newOutputStream(channel);
        OutputStream nonClosingOutput = new FilterOutputStream(channelOutput) {
            @Override
            public void close() throws IOException {
                flush();
            }
        };

        try (Writer writer = new BufferedWriter(
                new OutputStreamWriter(nonClosingOutput, StandardCharsets.UTF_8))) {
            writer.write(text);
        }

        // Writer is closed and encoding is finalized; channel remains open.
        channel.force(true);
    }
}
~~~

The nonClosingOutput wrapper keeps the channel open when the writer closes. As a result, Writer.close() completes character encoding and flushes data, after which channel.force(true) requests file synchronization. This technique helps when combining character APIs with channels; if the entire text already fits in one string, encoding to bytes and writing directly is simpler.

## 10. flush, close, and force in a single workflow

For a buffered output stream, the sequence depends on whether the writer owns the underlying channel/descriptor:

1. Write data to the writer or output stream.
2. Call flush() when draining Java buffers at an explicit boundary.
3. Finalize character encoding before requesting sync. If closing the writer would also close the channel/descriptor, use a non-closing wrapper or encode to bytes first.
4. Call force or sync while the channel/descriptor is still open.
5. Close the channel/descriptor and acknowledge the write only after all mandatory steps succeed.

When wrapping a channel with a writer, the earlier example uses a non-closing wrapper so the writer can close and finish encoding before calling force. When writing bytes directly via FileChannel, there is no character buffer to close; call force after the write loop and before closing the channel. With FileOutputStream writing bytes directly, call sync after writing/flushing and before closing the stream.

No single sequence applies to all stream types because some write targets are not files—such as sockets, pipes, or custom streams. force applies only to channels that support it, and sync applies only to file descriptors backed by files.

## 11. Why force alone is not enough for safe updates

Suppose an application already stores record user-1001.dat. It opens the primary file, truncates the old content, writes new data, and calls force(true). If the process terminates midway before force completes, the primary file may hold partial content. Force cannot recover an old version that was already truncated.

To protect records, use a temporary-file workflow:

1. Create a temporary file in the same directory as the primary file.
2. Write the entire new content into the temporary file.
3. Flush writer layers and call force(true) on the temporary file's channel.
4. Close the temporary file.
5. Move the temporary file to the primary name using ATOMIC_MOVE if the provider supports it.
6. Maintain a recovery policy for leftover temporary files after a crash.

Example of writing a temporary file and replacing:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceRecord(Path target, String content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "record-", ".tmp");
    boolean moved = false;

    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temp,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        moved = true;
    } catch (AtomicMoveNotSupportedException ex) {
        throw new IOException(
            "Filesystem does not support atomic replacement", ex
        );
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

This is an illustrative example; target replacement behavior when combining ATOMIC_MOVE still depends on the provider and must be tested on the deployment filesystem. When atomicity is mandatory, do not silently fall back to a regular move if the provider lacks support. Keep the old file and report an error.

Even after the temporary file is forced and atomically renamed, directory-entry durability after rename depends on the operating system and filesystem. Java NIO does not provide a cross-platform way to synchronize directory metadata uniformly. Under strict power-loss requirements, identify the deployment environment, consider platform-specific mechanisms, and test actual crash recovery.

## 12. Closing streams and replacing open files

On some systems, an open file can be deleted or renamed; on other platforms, those operations can fail depending on handle sharing modes. Therefore, close application-held streams before replacing or deleting a file.

~~~java
try (var reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    // Read and process record.
}
// Reader is closed here; replacement workflow can proceed.
~~~

Do not keep a Reader, InputStream, or FileChannel alive longer than needed. If multiple threads read and write concurrently, coordinate with application-level locks so readers do not observe stale state while a writer replaces a record.

Closing streams also frees handles when errors occur. Failing to close can cause failures when deleting or renaming files, exhaust system resources, or leave data trapped in Java buffers.

## 13. Limits to understand when requiring durability

Synchronization APIs are vital, yet they do not provide an absolute, environment-independent guarantee:

- FileChannel.force provides its strongest guarantee on local storage devices; remote devices offer different guarantees.
- FileDescriptor.sync depends on operating system and device support.
- Controllers or firmware may maintain private caches and behaviors.
- Syncing file content does not automatically sync directory entries after creation, rename, or deletion.
- ATOMIC_MOVE protects rename atomicity when supported; it does not by itself guarantee data durability.
- Backups protect against data loss scenarios that force cannot address, such as drive failure or accidental deletion.
- Checksums detect corrupted or altered content; they do not repair content on their own.

Consequently, durable storage design combines multiple mechanisms: temporary files, force/sync, atomic replacement, writer locks, versioning, checksums, backups, and recovery procedures.

## 14. Testing flush, close, and durability

Durability against every kind of power loss cannot be proven by a JVM unit test alone. However, you can test each behavioral layer and run fault-injection tests on the deployment environment.

| Test category | How to test | What to verify |
|---|---|---|
| Java buffers | Write to BufferedWriter, call flush, then open another reader | Content has left the writer buffer |
| Stream closing | Write data and exit try-with-resources | Stream is closed and resources are released |
| Flush/close errors | Use a test filesystem or stream that can inject errors | Application does not report success when flush/close fails |
| PrintWriter errors | Trigger write failure and call checkError() | Application detects the error flag |
| Channel sync | Write bytes and call force(true) | force completes or errors are handled |
| Descriptor sync | Write via FileOutputStream and call sync() | sync completes or SyncFailedException is handled |
| Process termination | Kill process during write, flush, force, and move stages | Startup recovery detects and cleans up temp files / partial records |
| Power loss or device reset | Test in controlled hardware environments | Verify real behavior against durability goals |
| Backup and restore | Restore backup to a test directory | Backup reads, validates, and operates cleanly |

When testing flush, open the reader after flush against the same filesystem to verify data left Java buffers. This does not prove data was physically written to the hardware device.

When testing crashes, never simulate power loss using normal close(). Terminate the process abruptly or use a test environment capable of fault simulation. Never run power-loss tests on hardware holding production data.

## 15. Choosing an approach by application requirement

| Requirement | Appropriate handling |
|---|---|
| Data must leave Java buffers immediately | Call flush() on the output stream |
| Finish a file and release resources | Close using try-with-resources |
| Write file and request content/metadata sync | Use FileChannel.force(true) |
| Using FileOutputStream and need sync | Call flush() then getFD().sync() |
| Update record while preserving old version on failure | Write temp file, force, then move per atomic policy |
| Protect against device failure or accidental deletion | Maintain independent backups and test restoration |
| Multiple processes writing concurrently | Use locking or a centralized writer mechanism |

Do not sprinkle flush() after every write thinking it makes data safer. Place flush boundaries according to application needs, and use force/sync when file-level synchronization is required.

## 16. Principles to enforce in source code

- Know whether data resides in character buffers, byte buffers, or OS caches.
- Use flush() to drain stream buffers; never treat it as fsync.
- Use close() to finish a stream and release resources; never treat it as a physical-write guarantee.
- Use try-with-resources to close streams even on failure.
- Handle IOException from write, flush, close, force, and sync.
- When using PrintWriter, check checkError() because write failures may not throw.
- Use FileChannel.force(true) or FileDescriptor.sync() when requesting file sync.
- Ensure character data is encoded and pushed down to the channel before calling force.
- Never overwrite critical records in place if the prior version must survive crashes.
- Combine force with temporary files, atomic replacement, locking, and recovery workflows.
- Test on the exact filesystems and devices your application supports.
- Maintain independent backups because file sync does not protect against all forms of data loss.

By cleanly separating flush, close, and durability requirements, an application knows precisely when data leaves Java buffers, when handles are released, and when file sync was requested. This provides the foundation for reliable save confirmations and sound recovery workflows.
