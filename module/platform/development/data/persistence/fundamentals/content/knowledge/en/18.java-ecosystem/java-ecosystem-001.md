# The Role of Java I/O and NIO in File-Based Storage

## Learning Objectives

After this lesson, learners can:

- Describe the role of **Java I/O** (`java.io`) and **NIO/NIO.2** (`java.nio`, `java.nio.file`) in reading, writing, managing, and accessing data stored on the filesystem.
- Distinguish between a **byte stream** and a **character stream**, choose a charset when converting between bytes and text, and avoid corrupting binary data.
- Select `Path`, `Files`, `InputStream`, `OutputStream`, `FileChannel`, and `ByteBuffer` appropriately for data volume, access patterns, and performance requirements.
- Use `try-with-resources` and safely handle partial reads/writes, size limits, exceptions, and resource errors.
- Explain the difference between a **successful write**, **flushing a buffer**, an **atomic rename**, and **durable storage across failures**.
- Design a file storage workflow in a Java application with controlled paths, filenames, consistency with database metadata, and recoverability.

## 1. The Filesystem as a Persistence Option in Java

Suppose a Java service needs to store product images, PDF invoices, and report export files. For structured data such as orders, balances, or customer relationships, the application typically uses a database. However, for large binary data or content readable by external software, the **filesystem** remains an important storage option.

A file storage operation involves more than calling `Files.write(...)`:

1. Determine the **path** and allowed permissions for the operation.
2. Open the read/write resource and choose between streaming or random access.
3. Convert the data if it is text, or preserve the raw bytes if it is binary data.
4. Ensure all data is read/written and close the resource on both completion and failure.
5. Decide when the filename is published to other readers and what level of **durability** must be guaranteed.
6. Synchronize state with the database if the file's metadata resides in a separate transaction.

In the `DATA_PERSISTENCE_FUNDAMENTALS` module, the **Java Ecosystem** chapter connects concepts of durable storage, querying, transactions, connections, security, and performance with concrete Java APIs. Java I/O and NIO do not replace a database management system: they provide ways to work with **bytes, files, and storage resources**, while the application itself must design constraints and consistency workflows at the business layer.

### From Java Objects to Bytes on the Device

```mermaid
flowchart TD
    A[Objects / data in Java] --> B{Data type}
    B -->|Binary| C[Byte stream or Channel]
    B -->|Text| D[Charset encode to bytes]
    D --> C
    C --> E[FileSystem provider / OS]
    E --> F[Page cache / filesystem]
    F --> G[Storage device]
    E --> H[Metadata: name, size, permissions]
    G --> I[Recoverability depends on sync and hardware]
    H --> I
```

**Key distinction:** `write()` returning successfully means the operation was accepted by the underlying layer according to the API contract; it does **not** automatically mean all bytes are on durable storage that survives power loss.

## 2. How Do Java I/O, NIO, and NIO.2 Differ?

### 2.1. `java.io`: Streams of Bytes or Characters

The `InputStream`, `OutputStream`, `Reader`, and `Writer` APIs model data as a stream of elements consumed or produced sequentially. They are well suited for sequential reads/writes, uploads, downloads, compression, decryption, and processing large files that cannot fit entirely in RAM.

Many traditional streams are **blocking I/O**: calls may wait for data or the device. This does not mean the `java.io` API is obsolete; it remains the practical abstraction for most byte-processing pipelines.

### 2.2. `java.nio`: Buffers, Channels, and Positional Access

NIO introduces `Buffer`/`ByteBuffer`, `Channel`, and APIs capable of working with **memory buffers** or **positions within a file**. `FileChannel` supports positional reads/writes, querying size, moving the cursor position, forcing data synchronization, memory-mapping files, and certain forms of channel-to-channel transfer.

The term "NIO" does not mean **all I/O is non-blocking**. Standard `FileChannel.read/write` calls can block; `Selector` and non-blocking socket channels serve network I/O, not a promise that all filesystem operations become asynchronous. `AsynchronousFileChannel` provides an asynchronous API, though execution behavior depends on the provider.

### 2.3. NIO.2: `Path`, `Files`, `FileSystem`

Since Java 7, `java.nio.file` provides a feature-rich API for the filesystem: `Path` represents a path; `Files` provides operations to create, copy, move, read/write, inspect attributes, traverse directories, and open streams/channels. Different **file system providers** may have different behaviors, attributes, and limitations.

| Need | Commonly Used API | Things to Watch Out For |
| --- | --- | --- |
| Stream-read binary file | `Files.newInputStream(path)` | Close the stream and bound the number of bytes read |
| Stream-write binary file | `Files.newOutputStream(path, ...)` | Choose options for creation, overwrite, append, and failure paths |
| Read/write small text | `Files.readString`, `Files.writeString` | Only suitable when size fits in memory; specify charset |
| Traverse paths, copy/move/delete | `Path`, `Files` | Handle symbolic links, metadata, permissions, and atomicity |
| Read/write by offset | `FileChannel` + `ByteBuffer` | Must manage buffer, offset, and read/write loops |
| Stream-read text as characters | `BufferedReader`/`BufferedWriter` | Line-by-line reading, charset, and line endings |
| Map file region into memory | `FileChannel.map` | Manage mapping lifecycle, address space limits, and consistency |

**API selection principle:** prefer the simplest API that meets the requirement. Do not replace `Files.newInputStream` with a direct buffer or memory-mapped file just because it sounds "faster"; you must have measurements and understand the workload's failure model.

## 3. Byte Streams vs. Character Streams: Avoid Confusing Content with Encoding

### 3.1. Byte Streams Do Not Interpret Data

`InputStream` and `OutputStream` handle raw bytes. Use them for PDFs, images, ZIPs, compressed data, encrypted files, or binary protocols. Do not convert a JPEG image into a `String` and write it back as UTF-8; doing so can alter the bytes and corrupt the image.

Example of streaming a binary file copy:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class BinaryCopy {
    public static long copy(Path source, Path target) throws IOException {
        try (InputStream in = Files.newInputStream(source);
             OutputStream out = Files.newOutputStream(
                     target,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {
            byte[] buffer = new byte[64 * 1024];
            long total = 0;
            int count;
            while ((count = in.read(buffer)) != -1) {
                if (count == 0) {
                    continue; // Some implementations may not make progress immediately.
                }
                out.write(buffer, 0, count);
                total += count;
            }
            out.flush();
            return total;
        }
    }
}
```

`CREATE_NEW` prevents overwriting an existing target name during file creation. However, if an exception occurs after the file is created, the **target file may be an incomplete copy**. Do not expose it to users simply because it exists; a later section uses a **temporary file and atomic move** to avoid having the official name point to incomplete data.

When both source and target are on a filesystem, `Files.copy(source, target)` is also an appropriate choice when chunk-by-chunk logic is not needed. Writing your own buffer loop is only useful when you must count bytes, enforce limits, compute checksums, or transform the stream.

### 3.2. Character Streams Convert Bytes Using a Charset

`Reader` and `Writer` work with **characters**, not raw bytes. For example, a Vietnamese character may require multiple UTF-8 bytes; reading a given number of characters does not correspond to the same number of bytes on the device.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TextStore {
    public static void writeTitle(Path path, String title)
            throws IOException {
        try (BufferedWriter writer = Files.newBufferedWriter(
                path, StandardCharsets.UTF_8)) {
            writer.write(title);
            writer.newLine();
        }
    }

    public static String readFirstLine(Path path)
            throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8)) {
            return reader.readLine();
        }
    }
}
```

Choose `StandardCharsets.UTF_8` explicitly so the read/write contract is clear and consistent between development machines and production. `readLine()` returns the line without line-ending characters; if you need to preserve **exact bytes**, use a byte stream rather than reading and rewriting line by line.

Several characteristics to keep in mind:

- `InputStreamReader` and `OutputStreamWriter` bridge byte streams and character streams; the charset determines encoding/decoding.
- `BufferedReader`/`BufferedWriter` reduce small read/write operations on text; `flush()` only pushes data from the **Java-layer buffer** to the underlying layer and does not guarantee durable storage on the device.
- `Files.readAllBytes` or `Files.readString` are convenient for small data, but load the entire content into memory; do not use them by default for gigabyte-scale uploads.
- Text data invalid for the charset may be replaced or trigger an error depending on the decoder and configuration; when accepting external input, validation and size-limit rules are required.
- JSON and CSV are both text, but each has its own **format**: you must use an appropriate parser/serializer rather than concatenating delimiters manually or assuming one line always equals one CSV record.

### 3.3. `Files.lines()` Returns a Stream That Must Be Closed

`Files.lines(path, UTF_8)` supports line-by-line processing without loading the whole file, but the stream holds an open file-reading resource. Example:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public long countNonBlankLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

If a `Stream<String>` is returned from a method, closing responsibility must be clearly handed over to the caller. Some I/O errors encountered while consuming the stream may be wrapped in a runtime exception rather than appearing when opening the file.

## 4. `Path` and `Files`: Managing Files with a Path Model

`Path` is an object representing a path according to a provider, **not an open file itself**. Operations like `resolve`, `normalize`, and `getFileName` manipulate path structure; operations on `Files` actually access the filesystem.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class DirectoryExample {
    public static Path ensureReportDirectory(Path storageRoot)
            throws IOException {
        Path reports = storageRoot.resolve("reports").normalize();
        Files.createDirectories(reports);
        return reports;
    }

    public static Path resolveReport(Path storageRoot, String fileId) {
        // fileId must be application-generated or validated via an allowlist.
        Path reports = storageRoot.resolve("reports");
        return reports.resolve(fileId + ".pdf").normalize();
    }
}
```

`resolve` joins a child path onto a parent path; `normalize` removes syntactic elements such as `.` and `..`. **However, `normalize()` does not inspect symbolic links and does not verify that the resolved path truly stays inside the storage root.** Therefore, `resolveReport` must only be used when `fileId` has already been verified as a simple system-generated filename, never accepting arbitrary paths directly from clients.

Common `Files` methods:

| Method | Purpose | Common Pitfalls |
| --- | --- | --- |
| `createDirectories` | Create missing directory path | Must control permissions, symlinks, and creation environment |
| `newInputStream` / `newOutputStream` | Open file as a byte stream | Must close via `try-with-resources` |
| `readAllBytes` / `readString` | Read full content | Unsuitable for large files or untrusted sizes |
| `write` / `writeString` | Convenient byte/text write | Does not provide durable publish across crashes by default |
| `copy` | Copy file | Not atomic by default; attributes may not be preserved identically across providers |
| `move` | Move/rename | `ATOMIC_MOVE` only works when supported by the provider/filesystem |
| `delete` / `deleteIfExists` | Delete file or entry | Fails on insufficient permissions or non-empty directory; affects real data |
| `readAttributes` | Read size, timestamps, and file type | Info may change right after reading; avoid unsynchronized check-then-act |

`Files.exists(path)` is not proof that the file will still exist at the next operation: another process may rename or delete it between **check** and **use**. Similarly, `Files.size(path)` is useful for observation, but should not be the sole safeguard against over-reading if data can change during the read.

## 5. `FileChannel` and `ByteBuffer`: Positional Read/Write

### 5.1. Lifecycle of a `ByteBuffer`

`ByteBuffer` has three key values:

- **capacity:** maximum number of bytes the buffer can hold.
- **position:** index of the next byte to read or write in the buffer.
- **limit:** boundary that operations must not exceed.

When transferring data from a channel into a buffer, the buffer is in **write** mode; then call `flip()` to switch to **reading** the received data. After consuming it, use `clear()` to prepare for writing from the beginning again, or `compact()` to retain unprocessed bytes.

```text
ByteBuffer.allocate(8)
capacity = 8, position = 0, limit = 8

channel.read(buffer)     // E.g. 5 bytes received: position = 5
buffer.flip()            // position = 0, limit = 5
process(buffer)          // Consume 5 bytes: position = 5
buffer.clear()           // position = 0, limit = 8
```

Forgetting `flip()` commonly causes code to read unwritten regions; forgetting `clear()/compact()` leaves the next loop iteration with no space to receive bytes.

### 5.2. Reading by Offset: No Need to Load the Entire File

`FileChannel` allows reading a byte region at a specific offset. Example reading up to 16 bytes starting at position 128:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class RandomRead {
    public static byte[] readWindow(Path path, long offset)
            throws IOException {
        if (offset < 0) {
            throw new IllegalArgumentException("offset must be >= 0");
        }
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            ByteBuffer buffer = ByteBuffer.allocate(16);
            long filePosition = offset;
            while (buffer.hasRemaining()) {
                int n = channel.read(buffer, filePosition);
                if (n == -1) break;       // Reached EOF.
                if (n == 0) break;        // Made no progress on this attempt.
                filePosition += n;
            }
            buffer.flip();
            byte[] result = new byte[buffer.remaining()];
            buffer.get(result);
            return result;
        }
    }
}
```

This is a **positional file read** using `read(buffer, position)`, which does not mutate the channel's global position. The API fits files with fixed headers, separate indexes, or binary structures requiring partial reads. For files that may be modified concurrently, synchronization/versioning must be defined; reading regions at different times does not automatically guarantee a consistent snapshot.

**Never call `read()` once and assume the buffer is full.** The return value may be less than remaining capacity; `-1` indicates EOF. When reading a fixed-size record, an early EOF must be reported as a missing/truncated file rather than silently accepted.

### 5.3. Writing a Buffer May Require Multiple Calls

`FileChannel.write(buffer)` may consume fewer bytes than remain; code must loop until `!buffer.hasRemaining()`. If a channel repeatedly returns `0`, there must be a handling policy rather than spinning the CPU indefinitely.

```java
public static void writeFully(FileChannel channel, ByteBuffer payload)
        throws IOException {
    int stalls = 0;
    while (payload.hasRemaining()) {
        int n = channel.write(payload);
        if (n == 0) {
            if (++stalls > 100) {
                throw new IOException("File channel made no progress");
            }
        } else {
            stalls = 0;
        }
    }
}
```

This is a small pattern illustrating write completeness. For network or non-blocking channels, progress-waiting design differs (selector/backpressure); do not apply a busy-spin loop as a general solution.

## 6. Buffering, File Transfer, Memory Mapping, and Asynchronous I/O

### 6.1. Buffers Improve Efficiency, Not Create Transactions

Reading/writing one byte at a time across many OS calls usually costs more than chunked processing. `BufferedInputStream`, `BufferedOutputStream`, `BufferedReader`, and `ByteBuffer` batch operations. However:

- Buffering primarily reduces the number of data transfers across layers; it **does not guarantee atomic writes or survival after a crash**.
- Optimal buffer size depends on the workload and system; there is no single number (4 KiB, 64 KiB, or 1 MiB) that is always best.
- Avoid allocating large buffers across thousands of concurrent requests. A 1 GiB file does not need to become a 1 GiB `byte[]`.
- `ByteBuffer.allocateDirect()` can help when interacting with native I/O, but allocating/reclaiming direct memory also has overhead. Measure before choosing it.

### 6.2. `transferTo` and `transferFrom`

`FileChannel.transferTo`/`transferFrom` can leverage efficient OS data transfer mechanisms, avoiding unnecessary copies through user space. However, **a single call is not guaranteed to transfer all requested bytes**; you must inspect the return value.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class ChannelCopy {
    public static long copy(Path source, Path target) throws IOException {
        try (FileChannel in = FileChannel.open(
                    source, StandardOpenOption.READ);
             FileChannel out = FileChannel.open(
                    target,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
            long size = in.size();
            long transferred = 0;
            while (transferred < size) {
                long n = in.transferTo(transferred, size - transferred, out);
                if (n <= 0) {
                    throw new IOException("Transfer stopped before copy finished");
                }
                transferred += n;
            }
            return transferred;
        }
    }
}
```

This example assumes the source **does not change during the copy**. If the file is modified concurrently, the initially captured size does not equal a consistent snapshot. The target may retain an incomplete copy on exception; to publish completely, write to a temporary file and rename.

### 6.3. Memory-Mapped Files

`FileChannel.map(...)` creates a `MappedByteBuffer` allowing access to file content regions through mapped memory. It can fit structured data requiring frequent random access, but requires understanding address space limits, mapping lifecycles, and OS compatibility.

- Do not assume mapping a file is automatically faster than streaming.
- Modifying or deleting a currently mapped file has OS-dependent behavior.
- Mapping does not inherently provide a snapshot when another writer modifies the file, and truncation errors can be complex.
- `MappedByteBuffer.force()` synchronizes changes in the mapped region per the API contract; it does not automatically make a directory entry durable after a rename.

### 6.4. `AsynchronousFileChannel`

The `AsynchronousFileChannel` API allows submitting positional read/write requests and receiving results via `Future` or `CompletionHandler`. Providers may use a thread pool or OS mechanisms; never assume every operation is kernel non-blocking I/O or faster than `FileChannel`.

When using asynchronous I/O, you must manage buffers still in flight, channel closure, cancellation, exceptions, progress, and backpressure. Start with synchronous APIs unless the workload has demonstrated benefits from asynchronicity.

## 7. Publishing New Files: Atomic Is Different from Durable

### 7.1. Why Not Write Directly to the Official Name?

If a service writes `daily-report.csv` directly, another reader may see partially written content. When a process fails, the filename may remain with half the data. The typical workflow is:

1. Create a temporary file **in the same directory/filesystem** as the target.
2. Write the complete content and verify byte count or checksum.
3. Sync the temporary file's content and required metadata.
4. Atomically move/rename to the official name.
5. When OS crash or power-loss tolerance is required, sync the **directory entry** according to the OS/filesystem contract.
6. Only publish the complete status to clients after meeting the committed durability condition.

`Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE)` requests an **atomic** rename, though the provider may throw `AtomicMoveNotSupportedException`. An atomic move does not automatically mean a **durable rename** across power loss. If the target already exists, semantics combining `ATOMIC_MOVE` with replacing the target depend on the provider; prefer unique, immutable target names.

### 7.2. Example: Write Temp, Sync File, Then Atomic Move

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

public final class AtomicFilePublisher {
    private AtomicFilePublisher() {}

    public static Path publish(Path directory, byte[] data)
            throws IOException {
        // directory must be a directory trusted and controlled by the application.
        Path target = directory.resolve(UUID.randomUUID() + ".bin");
        Path temp = Files.createTempFile(directory, ".upload-", ".tmp");
        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(data);
                while (buffer.hasRemaining()) {
                    if (channel.write(buffer) == 0) {
                        throw new IOException("Cannot make progress writing file");
                    }
                }
                channel.force(true); // Sync data + metadata of the file itself.
            }
            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            // STILL MISSING OS-DEPENDENT STEP:
            // sync the parent directory to make the new filename entry durable.
            // Do not claim power-loss durability without that step.
            return target;
        } catch (AtomicMoveNotSupportedException error) {
            throw new IOException("Atomic rename unsupported", error);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

This is an **illustrative skeleton**, not a power-loss-safe implementation across all platforms. `FileChannel.force(true)` syncs the file per the API contract, but **is not a portable API for fsyncing a directory**. On many POSIX systems, durable publishing uses `fsync(file)` and `fsync(parent directory)`. Java does not provide a directory-sync mechanism with uniform cross-platform guarantees; strict requirements must be implemented against the verified OS/filesystem contract.

In production code, cleanup failures in `finally` can mask the original error; preserve exception info and sweep leftover temp files. Atomic moves across two filesystems may not be supported. If a request loses its response after the move succeeds, retries need an ID/idempotency to avoid creating orphaned duplicate files.

### 7.3. Crash Points Worth Checking

| Point in Time | Official Name State | Recovery Handling |
| --- | --- | --- |
| Writing temp file | Not published | Clean up incomplete temp file |
| Write finished, before `force` | Not published | Do not assume data is durable |
| After `force`, before move | Not published | Reconcile temp by ID/checksum |
| After move, before directory sync | May have been visible before crash | Not yet confirmed that new name is durable |
| After both file and directory sync | Durably published per platform contract | Still need backups/replicas for device failure or storage loss |

**Successful write**, **atomicity**, and **durability** are three distinct guarantees. Java I/O does not automatically turn multiple writes across files into an ACID transaction.

## 8. Multiple Readers/Writers, File Locks, and Directory Events

### 8.1. Readers Can See Inconsistent Data

When a writer edits a file while a reader is reading it, there is no general guarantee that the reader sees a consistent snapshot. The reader may read an old header and a new body, hit an early EOF, or see the file size change between calls.

Strategies to consider:

- **Immutable versions:** writer creates a complete new file, then updates a pointer/metadata; readers use an immutable version ID.
- **Single writer per resource:** serialize write commands via a queue or lock keyed by file ID.
- **File locks:** coordinate participating parties using the same protocol on supported platforms.
- **Checksums and versions:** detect mismatched content or changes; checksums alone do not stop a writer from modifying data.

### 8.2. `FileLock` Is Not Equivalent to a Transaction

`FileChannel.lock()` and `tryLock()` request a lock over all or part of a file. Locking behavior depends on the OS, filesystem, and driver; on many systems, locks are **advisory**, meaning other actors must voluntarily follow the same convention. On some platforms, handling the same file within the same JVM also has specific constraints.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public static void runUnderLock(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.CREATE, StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        // Short operation on the file; lock is released when exiting try.
        // Other writers must follow the same convention.
    }
}
```

A lock may be released when a process dies, yet prior bytes are not necessarily durably flushed. It also does not lock a PostgreSQL transaction or make multiple files commit atomically. If data must stay synchronized across multiple systems, design a recovery protocol or use a mechanism with direct transaction support.

### 8.3. `WatchService` Is a Change Notification, Not a Completion Confirmation

NIO.2 includes `WatchService` to monitor directory entry create, modify, and delete events. Events may arrive late, be coalesced, or lose details upon `OVERFLOW`. Never use a "file created" signal to conclude that content has finished writing or is durable on disk. Consumers should read publication state, IDs/versions, and reconcile periodically for critical business requirements.

## 9. Path Security and Resource Management

### 9.1. Preventing Path Traversal and Unauthorized Access

Applications should never concatenate client-supplied names directly into a path:

```java
// UNSAFE if rawName comes directly from a request.
Path target = storageRoot.resolve(rawName);
```

A name like `../../config/secrets.yml` can point outside the upload directory; symbolic links can also cause the real path to diverge from the string path. Simply calling `normalize()` or checking `startsWith(root)` does not protect against all forms of **symbolic-link race / time-of-check-to-time-of-use (TOCTOU)**.

A simpler and safer option is **server-generated filenames**, storing only the ID for the client:

```java
import java.nio.file.Path;
import java.util.UUID;

public static Path newUploadPath(Path trustedRoot) {
    String name = UUID.randomUUID() + ".dat";
    return trustedRoot.resolve("uploads").resolve(name);
}
```

`trustedRoot` must be a configured directory with controlled permissions, not arbitrary input. If the system lets users choose paths, it needs an allowlist policy, OS permission controls, and directory-handle/provider-appropriate safe operations; `SecureDirectoryStream` supports some race-resistant operations when the provider allows. Never assume `Files.isRegularFile()` followed by opening the file guarantees nobody swapped a symlink in between.

### 9.2. Controlling Byte Counts and Integrity

- **Upload size limits:** count **actual** bytes while streaming, rather than trusting only `Content-Length` or a client-declared file length.
- **Format:** verify file signatures/content when needed, rather than trusting only the `.pdf` extension or client-sent MIME type.
- **Permissions:** uploaded files should have minimal permissions/ACLs; APIs and providers handle these differently per OS.
- **Hashing:** SHA-256 helps verify data against metadata, though it does not authenticate origin if an attacker can alter both file and hash.
- **Capacity:** monitor quotas, disk-full conditions, temp files, and open file descriptors; an `IOException` on out-of-space must never become a success status.
- **Do not publish directly:** for sensitive files, do not place content in a public directory served by a web server without authentication or authorization.

Example of a bounded upload read to prevent a single request from consuming unbounded resources:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public static long copyWithLimit(
        InputStream in, OutputStream out, long maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be >= 0");
    }
    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n == 0) continue;
        if (n > maxBytes - total) {
            throw new IOException("Upload exceeds allowed size");
        }
        out.write(buffer, 0, n);
        total += n;
    }
    return total;
}
```

This method **does not close** `in` or `out` because the caller owns them; the contract must state this clearly. In an upload pipeline, the caller should use `try-with-resources` to close both resources even when the limit is exceeded. If partial data was written to a temp file, clean it up and never publish an incomplete file.

### 9.3. Directory Traversal: Streams Also Hold Resources

`Files.list`, `Files.walk`, and `Files.find` return `Stream<Path>` which can hold directory handles. Close them:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public static long countRegularFiles(Path directory) throws IOException {
    try (Stream<Path> entries = Files.list(directory)) {
        return entries.filter(Files::isRegularFile).count();
    }
}
```

`Files.list` lists only one level; `Files.walk` can traverse deep trees and encounter permissions, symlinks, or mid-traversal errors. For deletions, strictly guard the target directory and never pass a path computed from untrusted input into recursive deletion. Do not treat listing results as a stable snapshot if other processes continuously create/delete files.

## 10. When the Application Stores Files While Metadata Lives in a Database

A document management service may store PDF files on disk alongside PostgreSQL records:

```sql
CREATE TABLE stored_file (
    id UUID PRIMARY KEY,
    relative_path TEXT NOT NULL UNIQUE,
    size_bytes BIGINT CHECK (size_bytes >= 0),
    sha256_hex CHAR(64),
    status VARCHAR(16) NOT NULL
           CHECK (status IN ('PENDING', 'READY', 'FAILED'))
);
```

**A JDBC transaction covers only data managed by the database.** Writing files with `Files.newOutputStream` or `FileChannel` happens outside the PostgreSQL transaction; if the database rolls back, an already written file does not vanish. If the file write fails, an already committed DB transaction does not automatically roll back just because Java caught an `IOException` after commit.

### State-Based Publication Protocol

1. Create a stable ID and a `PENDING` record in the database; download APIs **do not** serve this record.
2. Create a temporary filename tied to the ID; stream the content and verify size and checksum.
3. Perform file sync, atomic rename, and directory sync if crash durability is required per platform.
4. In a DB transaction, update `status = 'READY'` along with verified size/hash.
5. If a failure occurs between the two storage locations, a **reconciliation job** finds stale `PENDING` records and orphan files to complete or clean them up in a controlled manner.

```mermaid
flowchart TD
    A[Create PENDING metadata] --> B[Write temp file]
    B --> C[Verify hash / size]
    C --> D[Sync file]
    D --> E[Atomic rename]
    E --> F[Sync directory per platform contract]
    F --> G[Commit READY status in DB]
    G --> H[Allow file download]
    B --> I[Failure / crash]
    E --> I
    I --> J[Reconcile PENDING and orphan files]
```

If a crash occurs **after the file is complete but before the DB updates to READY**, the file may exist unreferenced: the reconciler checks ID, size, hash, and status for idempotent handling. Updating to READY before the file is truly complete risks exposing a missing or corrupted path.

Another option is storing moderately small content directly in the database so metadata and bytes are managed in the **same transaction**. The trade-off is larger DB size, WAL, replication, and backups. For object storage, follow the service's API/versioning contract; do not apply POSIX `fsync(parent directory)` rules to a remote object service.

## 11. Performance and Choosing APIs by Workload

| Use Case | Sensible Starting Choice | When to Consider Alternatives |
| --- | --- | --- |
| Read small, trusted UTF-8 config file | `Files.readString(path, UTF_8)` | Switch to `BufferedReader`/`Files.lines` if file can grow large |
| Read or write multi-hundred-MB PDF/images | `InputStream`/`OutputStream` with buffer and limits | `FileChannel`/`transferTo` when high performance is needed and measured |
| Read records at known offsets | `FileChannel.read(buffer, offset)` | `MappedByteBuffer` for heavy repeated access after evaluating mapping lifecycle |
| Export CSV reports | `BufferedWriter` + UTF-8 | Write temp and atomic publish if readers may download concurrently |
| User uploads | Stream to temp file + byte limit + hash | Object storage or streaming service when scaling/resilience is needed |
| Many concurrent file reads/writes | Bounded thread pool and backpressure | `AsynchronousFileChannel` if benchmarks confirm gains |
| Metadata needing complex queries/transactions | Database + separate stateful file content | Store BLOB in DB when atomicity is needed and workload fits |
| Operations needing crash survival | File sync + publish + platform directory sync | Storage service with clear durability contract and backups |

When optimizing, measure **throughput**, p50/p95/p99 latency, allocated bytes, heap/direct memory, file descriptors, system calls, disk IOPS, bandwidth, page cache pressure, and concurrent I/O operations. Do not optimize by blindly increasing thread counts or buffer sizes; both can increase RAM usage, lengthen queues, and reduce throughput.

### Three Cache Layers and a Common Misconception

A writer may push data from a Java buffer down to the kernel while it still sits in the OS **page cache** and device cache. Therefore:

- `OutputStream.flush()` clears application-level buffers (if any), not a durable write command.
- `FileChannel.force(true)` requests syncing file data and metadata per the API contract, but cannot guarantee safety on storage/devices outside that contract.
- `Files.move(..., ATOMIC_MOVE)` handles atomic name publication, not guaranteeing directory metadata survives power loss.
- Backups and replicas are a separate concern, necessary for device failures, storage volume loss, accidental deletion, or logical data corruption.

## 12. Testing Resources, Crashes, and Correctness

### 12.1. Failure Paths That Tests Must Cover

| Scenario | What to Verify |
| --- | --- |
| File does not exist | `NoSuchFileException` is handled per policy, never returning fake data |
| Insufficient read/write permissions | `AccessDeniedException`/`IOException` is logged; never published as success |
| Disk fills mid-write | Temp file never becomes the official file; cleanup/reconciliation runs |
| Read hits early EOF | Never assume full binary record was received |
| `FileChannel.write` writes fewer bytes than requested | Loop continues, avoiding loss of remaining bytes |
| File exceeds quota | Rejected after counting actual bytes, temp cleaned up, source closed |
| Text parser encounters invalid byte sequence | Charset/validation policy is applied consistently |
| `ATOMIC_MOVE` unsupported | Fails explicitly or uses a specifically designed workflow, never silently downgrades |
| Reader opens file while writer is writing | Never observes incomplete data under official name per publish protocol |
| Crash between file and DB metadata | Reconciler finds and resolves `PENDING`/orphan files |

Unit tests can use temporary files in a test-dedicated directory, verify actual bytes/hashes, and close resources with `try-with-resources`. For contention tests, use two threads/processes with a latch or controlled synchronization rather than random sleeps.

**Distinguish failure models:** killing a Java process is not equivalent to **machine power loss**; the OS page cache may continue flushing. Testing crash logic via fault injection between steps only proves the **application's recovery flow**, not hardware durability. Verifying a power-loss contract requires a specialized test environment or appropriate storage fault-injection capabilities; never run destructive tests in production.

### 12.2. Checking Open Resources

A system can exhaust **file descriptors** or directory handles if it forgets to close `InputStream`, `FileChannel`, or streams returned by `Files.walk`. Monitor file descriptor/process handle counts and active streaming requests; use JVM/OS profilers or monitoring in an appropriate environment. The garbage collector does not replace closing resources on time.

If a method creates and returns an `InputStream` to the caller, the contract must state that **the caller is responsible for closing it**. If a method reads internally and returns a completed DTO/bytes, it should close the stream itself. An API with unclear ownership commonly causes hard-to-trace leaks.

## 13. Questions and Scenario Exercises

**Question 1 — Binary or text?** An API receives a PDF file and wants to store the exact bytes. Should it use `Reader/Writer` or `InputStream/OutputStream`? Why?

**Question 2 — Incomplete read:** `FileChannel.read(buffer)` returns 128 when the buffer has room for 4096 bytes. Can you conclude the file is corrupted? What must the code do if the record must be 4096 bytes?

**Question 3 — ByteBuffer:** After a channel reads 200 bytes into a buffer in write mode, a developer immediately calls `get()` without calling `flip()`. What can happen?

**Question 4 — Overwriting a file:** A new job writes directly to `monthly.csv` while users are downloading it. When the job fails halfway through, users download a truncated file. Propose a different publication workflow.

**Question 5 — Durability:** A file is synced with `FileChannel.force(true)` and then `ATOMIC_MOVE`d to its official name. Can you guarantee the target name always exists after power loss on every filesystem? What step is missing?

**Question 6 — Paths:** An application calls `root.resolve(userProvidedName).normalize()` and saves the file. Why is this insufficient against path traversal or symlink races?

**Question 7 — Two storage locations:** Java writes a file and a `READY` DB record. When the DB commits first and the file write fails, what state is the system in? Describe how to use `PENDING` and reconciliation.

**Question 8 — Large file size:** A service loads a 2 GiB file to send an HTTP response using `Files.readAllBytes()`. What is the risk and which API should it switch to?

**Question 9 — Streaming resources:** A repository returns `Stream<String>` from `Files.lines` to another layer without specifying who closes the stream. What operational bug can arise?

**Question 10 — File locks:** One process holds an exclusive `FileLock`. Another process ignoring locks still modifies the content on some platforms. Is this a Java logic bug? What coordination protocol should be chosen?

### Suggested Answers

1. **Byte stream** to preserve PDF bytes verbatim; `Reader/Writer` interpret bytes via a charset and can corrupt binary data.
2. **No.** Read may return fewer bytes than requested. Loop while checking progress/EOF; if EOF is reached before completing a fixed record, report missing data.
3. Position/limit remain in write mode; `get()` may read unwritten regions or fail when no readable bytes remain. Call `flip()` before consuming.
4. Write to a temp file on the same filesystem, close/sync the file, atomically rename to the published name, and handle directory-entry durability as required. Immutable versioned names can be preferred.
5. **No.** Atomic rename differs from durable rename. Sync the directory entry per the platform contract; also never promise protection against hardware failures beyond the storage model.
6. `normalize()` only processes path syntax and does not prevent all symlinks or TOCTOU. Prefer server-generated names/IDs, trusted directories, least-privilege permissions, and provider-safe open mechanisms when an attacker can modify the directory tree.
7. DB `READY` points to a missing/corrupted file. Use `PENDING`, switch to `READY` only after complete file publication, and use a reconciliation job plus idempotent retries.
8. `readAllBytes()` requires huge RAM allocation, risking OutOfMemoryError/GC pressure. Use chunked `InputStream`/`FileChannel` and limit concurrent streaming.
9. Directory/file descriptors can stay open, causing resource leaks. Define clear closing ownership and use `try-with-resources` where the stream is consumed.
10. Not necessarily. `FileLock` is platform-dependent and advisory on many systems. Writers must follow the same convention; use versioned files, a single writer, or a logical locking protocol as needed.

## 14. Checklist for Designing File Storage in Java

- [ ] Know clearly whether data is **binary bytes** or **charset-encoded text**; use explicit UTF-8 when the contract is UTF-8 text.
- [ ] Do not read entire large files into RAM when streaming/chunking is possible.
- [ ] Check actual bytes read/written; handle partial reads/writes, EOF, and exceptions.
- [ ] Close `InputStream`, `OutputStream`, `Reader`, `Writer`, `FileChannel`, and directory listing streams with clear ownership.
- [ ] Choose `Path`/`Files` for routine file operations; use memory mapping/async only with a clear need and measured benefit.
- [ ] Decouple client-sent filenames from real paths; prefer server-generated IDs, permission controls, and symlink safeguards.
- [ ] Enforce upload size limits, quotas, checksums, format validation, and protection for sensitive contents.
- [ ] If readers must only see complete files, write temp then atomic move; never overwrite an in-use file directly.
- [ ] If power-loss durability is required, understand file `force/fsync` and **directory entry** durability per OS/filesystem.
- [ ] Do not confuse `FileLock` or `WatchService` with transactions or durability guarantees.
- [ ] When files live outside the DB, use `PENDING/READY` states, idempotent retries, and failure reconciliation.
- [ ] Monitor latency, throughput, disk space, file descriptors, temp file sizes, and I/O errors.
- [ ] Test failure paths, process crashes, and power-loss scenarios per the defined failure model; maintain backups/restores for data recovery.

**Remember:** Java I/O provides convenient abstractions for reading and writing **byte and character streams**; NIO/NIO.2 adds `Path`/`Files`, `Channel`/`Buffer`, positional access, and richer filesystem management. Choose APIs based on **size, data type, resource ownership, concurrency, and durability guarantees**. When file contents participate in an application with a database, correctness does not end at `write()`: you must explicitly design publication boundaries, metadata, transactions, and failure recovery.
