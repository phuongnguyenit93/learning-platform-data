# Closing FileChannel and Resources Opened via Files

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeout, and load-limit lifecycles; and monitor JVM/container metrics to resolve bottlenecks or leaks. File I/O also consumes runtime resources: an open file is typically bound to an operating system file descriptor/handle, a channel, buffers, and sometimes locks or mapped memory regions.

`FileChannel`, `SeekableByteChannel`, `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter`, `DirectoryStream`, and `Stream<Path>` instances created by several `Files` APIs all have lifecycles that must be managed. Forgetting to close them can cause the application to hold file descriptors, prevent files from being deleted/renamed on some operating systems, exhaust the open-files limit, or hold resources longer than the request lifetime. The standard practice is to clearly identify the owner and close resources by scope using **try-with-resources**.

## 1. A File Path Is Not a File Descriptor

`Path` only represents the name/path to a file or directory. Creating a `Path` via `Path.of(...)` does not open a file and does not hold a file descriptor.

```java
import java.nio.file.Path;

Path path = Path.of("/var/app/data/report.csv");
```

Conversely, APIs that open a file or directory can return an object holding native resources:

- `FileChannel` or `SeekableByteChannel`.
- `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter`.
- `DirectoryStream<Path>`.
- `Stream<Path>` from `Files.list`, `Files.walk`, `Files.find`.
- `Stream<String>` from `Files.lines`.
- `AsynchronousFileChannel`.

These objects typically implement `AutoCloseable` or `Closeable`, so they can be managed with try-with-resources.

### What Is a File Descriptor?

On Unix/Linux, a file descriptor (FD) is a small integer that a process uses to reference an open file description, socket, pipe, or certain other kernel resources. On Windows, the corresponding concept is typically a handle. Java APIs hide most of these details, yet an open file channel/stream can still consume an operating system handle.

Every process has a limit on the number of open descriptors/handles. Opening too many files without closing them can lead to errors such as `Too many open files` (`EMFILE` on Linux), inability to open new sockets/files, or I/O operation failures.

## 2. Ownership Rule: Whoever Opens Must Close

Every open resource needs an owner responsible for ending its lifecycle. An easy rule to follow is that **the component that creates or receives ownership of a resource must close it exactly once when its scope ends**.

| Case | Appropriate Ownership | Closing Rule |
|---|---|---|
| Method calls `Files.newInputStream()` itself | Method/task opening the stream | Close in the same method with try-with-resources |
| Method receives `InputStream` from caller | Caller typically retains ownership of the stream | Do not close unless the contract is only borrowing; document semantics clearly |
| Service opens `FileChannel` to process a job | Job/service owns the channel | Close when the job finishes or fails |
| Method returns an open stream to caller | Ownership is transferred to the caller | Caller must close; API must state this clearly |
| `Files.lines()` returns a file-backed stream | Caller receives the stream and is responsible for closing | Use try-with-resources around the stream |
| `DirectoryStream` created in a scope | Scope creating the directory stream | Close after traversal finishes |

Do not close a caller's resource just because the current method has finished consuming part of the data. Conversely, if a method creates a resource and returns it outside, it must transfer ownership explicitly; do not close the resource before the caller uses it.

### Distinguishing Closing a Wrapper from Closing the Underlying Resource

A wrapper such as `BufferedInputStream` or `BufferedReader` typically closes the underlying stream/reader when the wrapper is closed. Therefore, you only need to close the outermost wrapper if the wrapper owns the delegate per the API contract. Closing both the wrapper and the delegate in two different scopes can cause double-close or strip another consumer of access to the resource.

Some implementations allow calling `close()` multiple times without error, but you should not rely on that idempotency unless the API commits to it. Designing single-owner ownership prevents both forgetting to close and closing prematurely.

## 3. Try-with-resources Is the Default Approach

Try-with-resources automatically calls `close()` on the resource when exiting the scope, whether the block finishes normally or throws an exception.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("input.txt");

try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`BufferedReader` is closed automatically. It also closes the underlying reader/stream that it owns. If `process()` throws an exception, `close()` is still invoked.

### Closing Multiple Resources

Multiple resources can be declared in the same try-with-resources:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(destination)) {
    input.transferTo(output);
}
```

Resources are closed in the reverse order of declaration: `output` closes first, followed by `input`. This is generally the desired order because the dependent/later-created resource finishes first.

### Exceptions on Close

If the `try` body throws an exception and `close()` also throws an exception, the exception from the body remains the primary exception; the resource-closing error is added to the suppressed exceptions list. It can be inspected via `Throwable.getSuppressed()`.

This is a major advantage over a manual `finally` block, where an error from `close()` can inadvertently mask the original error if handled carelessly.

## 4. Closing FileChannel

`FileChannel` is a channel for reading/writing files supporting positioning, size, forcing data to storage, file locks, and memory mapping. It implements `AutoCloseable` through `AbstractInterruptibleChannel`/`Channel`, so use try-with-resources.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data.bin");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

When the block exits, the channel is closed and the associated operating system handle is released according to the implementation. The `while (buffer.hasRemaining())` loop is important because a single `write()` call is not required to write the entire buffer.

### Reading with FileChannel

```java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(8192);
    int bytesRead;
    while ((bytesRead = channel.read(buffer)) != -1) {
        buffer.flip();
        consume(buffer);
        buffer.clear();
    }
}
```

The snippet assumes `consume()` reads the data synchronously before the buffer is cleared with `clear()`. If `consume()` retains the buffer for asynchronous processing, ownership must be transferred or the data must be copied; do not reuse the buffer while the consumer is still reading it.

### Opening a Channel via a Helper

If a method needs to return the read result, keep the channel within the method scope and return the materialized data:

```java
byte[] readAll(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (size > Integer.MAX_VALUE) {
            throw new IOException("File is too large for a byte array");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                break;
            }
        }
        buffer.flip();
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }
}
```

This is a simple example for small files and assumes the file does not change content/size while being read. If the file shrinks, the code returns only the bytes actually read; if the file grows after `size` is read, the additional portion is not in the buffer. Allocating a large byte array can create heap pressure. For large files or files that may change concurrently, process in chunks/streams and define data consistency semantics.

## 5. Closing Resources Opened by Files

`Files` is a utility class. Not all of its methods return an open resource. You must distinguish methods performing short-lived internal operations from methods returning a stream/channel that the caller must close.

| API | Return Value | Does Caller Need to Close? |
|---|---|---|
| `Files.newInputStream(path)` | Open `InputStream` | Yes |
| `Files.newOutputStream(path, options...)` | Open `OutputStream` | Yes |
| `Files.newBufferedReader(path, charset)` | Open `BufferedReader` | Yes |
| `Files.newBufferedWriter(path, charset, options...)` | Open `BufferedWriter` | Yes |
| `Files.newByteChannel(path, options...)` | Open `SeekableByteChannel` | Yes |
| `Files.newDirectoryStream(path)` | Open `DirectoryStream<Path>` | Yes |
| `Files.list(path)` | Directory-backed `Stream<Path>` | Yes, close the stream |
| `Files.walk(path)` / `find(...)` | Traversal-backed `Stream<Path>` | Yes, close the stream |
| `Files.lines(path)` | File-backed `Stream<String>` | Yes, close the stream |
| `Files.readAllBytes(path)` | `byte[]` | No open resource returned |
| `Files.readAllLines(path)` | `List<String>` | No open resource returned |
| `Files.write(path, bytes, options...)` | `Path` | Method manages I/O internally |
| `Files.copy(path, path)` | `long` byte count | Method manages I/O internally |

Practical rule: if an API returns a stream/channel/resource iterator object that has `close()`, read the Javadoc and manage that object's lifecycle. Do not just see the `Files` prefix and assume everything is closed automatically.

## 6. InputStream and OutputStream Opened via Files

`Files.newInputStream()` and `Files.newOutputStream()` return open streams. The caller must close the streams after use.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("source.bin");
Path target = Path.of("target.bin");

try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

`transferTo()` does not automatically close either stream. Try-with-resources ensures both are closed even if the copy fails.

### Distinguishing Files.copy Overloads

- `Files.copy(InputStream in, Path target, ...)`: does not close stream `in`; the caller still owns it and must close it.
- `Files.copy(Path source, OutputStream out)`: does not close stream `out`; the caller still owns it and must close it.
- `Files.copy(Path source, Path target, ...)`: the method opens and manages the internal resources needed for the copy operation.

This rule matters when passing streams between components. A method receiving a stream from a caller generally should not close it if the contract is only borrowing; conversely, the caller must not forget to close the stream it opened itself.

## 7. BufferedReader and BufferedWriter

`Files.newBufferedReader()` and `Files.newBufferedWriter()` return buffered wrappers and close the underlying resource when `close()` is called.

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path output = Path.of("events.log");

try (BufferedWriter writer = Files.newBufferedWriter(
        output,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND)) {
    writer.write("job completed");
    writer.newLine();
}
```

Closing the writer flushes buffered data and closes the file resource. If you only call `flush()` without `close()`, the handle may remain open. If the application needs to keep a writer alive across multiple requests, manage it as a service-level resource with a clear lifecycle rather than opening a new writer on every write and forgetting to close it.

Specify the charset explicitly, such as UTF-8, to avoid depending on the environment's default charset. Choose options `CREATE`, `TRUNCATE_EXISTING`, `APPEND`, and `WRITE` according to the desired semantics; do not combine conflicting options.

## 8. Files.lines(): A Stream Is Also a Resource

`Files.lines(path)` returns a `Stream<String>` read lazily from the file. This stream holds an open resource and must be closed with try-with-resources, even if the terminal operation finishes early or throws an exception.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path path = Path.of("application.log");

try (Stream<String> lines = Files.lines(path)) {
    long errors = lines
        .filter(line -> line.contains("ERROR"))
        .count();
    report(errors);
}
```

Avoid writing:

```java
long errors = Files.lines(path)
    .filter(line -> line.contains("ERROR"))
    .count();
```

The second snippet has nowhere to close the stream. After counting finishes, the file descriptor may remain held until the resource is cleaned up by other means; do not rely on GC to close it at the right time.

### Streams Can Terminate Early

Terminal operations such as `findFirst()`, `anyMatch()`, or `limit()` can stop reading before reaching the end of the file. Even though the stream is no longer used, it still must be closed:

```java
try (Stream<String> lines = Files.lines(path)) {
    return lines.anyMatch(line -> line.startsWith("READY"));
}
```

### I/O Errors in the Pipeline

`Files.lines()` can throw `IOException` when opening the stream. Read errors occurring during iteration are typically represented as `UncheckedIOException` from the stream pipeline. Try-with-resources still closes the stream when the pipeline throws an exception; the caller should unwrap/record the cause appropriately.

## 9. Files.list(), walk(), and find()

`Files.list()`, `Files.walk()`, and `Files.find()` return streams attached to directory traversal resources. The streams must be closed.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path root = Path.of("/var/app/archive");

try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .filter(path -> path.toString().endsWith(".log"))
         .forEach(this::processLog);
}
```

`Files.walk()` can open multiple directories during traversal. Closing the stream releases the associated directory streams. If traversal stops due to an exception or short-circuiting, try-with-resources still closes the resource.

### Do Not Retain Streams Across Requests Without an Owner

Avoid returning `Files.walk()` or `Files.list()` directly from a service unless the caller is explicitly informed that it must close the stream. If the API returns a stream, document ownership in Javadoc and the caller must use try-with-resources. In many application APIs, it is better to process traversal inside the service and return a bounded list of results, a custom iterator with `close()`, or a scoped callback.

### Large Traversals and Memory

`Files.walk()` is lazy and does not materialize the entire directory tree immediately. However, traversal still consumes directory handles and may retain significant state. Do not run many unbounded large traversals in parallel. Cap concurrency, close streams early, and avoid storing `Stream<Path>` in long-lived fields.

## 10. DirectoryStream

`Files.newDirectoryStream()` returns a `DirectoryStream<Path>`, which is a resource that must be closed. This API can iterate over entries in streaming fashion without materializing all filenames into a list.

```java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Path.of("/var/app/incoming");

try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory, "*.csv")) {
    for (Path entry : entries) {
        processFile(entry);
    }
}
```

A `DirectoryStream`'s iterator can be obtained only once per the API contract. Do not share the same `DirectoryStream` across multiple threads for concurrent iteration. Close the stream when the loop finishes or during error handling.

### DirectoryStream.Filter

The filter runs during directory traversal. Keep filters lightweight; avoid making network/database calls or performing long-running work inside the filter because doing so can hold the directory handle longer than necessary. If heavy processing is required, collect a bounded batch of paths and close the directory stream before executing the long-running work.

## 11. Files.newByteChannel() and SeekableByteChannel

`Files.newByteChannel()` returns a `SeekableByteChannel`, which supports reading, writing, and accessing position and size. If you need a general channel API instead of a concrete `FileChannel`, this is an appropriate choice.

```java
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (SeekableByteChannel channel = Files.newByteChannel(
        Path.of("data.bin"),
        StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    while (channel.read(buffer) >= 0) {
        buffer.flip();
        consume(buffer);
        buffer.clear();
    }
}
```

`SeekableByteChannel` is also `AutoCloseable`. There is no need to cast to `FileChannel` if the code only needs the `SeekableByteChannel` contract. If you need `map`, `transferTo`, `force`, or file locks, open a `FileChannel` directly.

## 12. AsynchronousFileChannel

`AsynchronousFileChannel` supports asynchronous I/O via `Future` or completion handlers. It is still a resource with a lifecycle and must be closed.

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Future;

try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
        Path.of("data.bin"), StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    Future<Integer> read = channel.read(buffer, 0);
    int count = read.get();
    if (count > 0) {
        buffer.flip();
        consume(buffer);
    }
}
```

The example uses `Future.get()` for illustration; real applications need timeouts/cancellation and buffer ownership. Do not close the channel or reuse the buffer while asynchronous I/O operations may still access them, unless the API/cancellation contract guarantees the operation has ended. When the channel closes, incomplete operations may fail according to the API semantics.

## 13. FileLock Also Has a Lifecycle

`FileChannel.lock()` and `tryLock()` return a `FileLock`, a resource that must be released. You can use try-with-resources for the lock:

```java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        Path.of("job.lock"),
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateSharedFile();
}
```

When the block ends, `FileLock` is released first, and then the channel is closed. Closing the channel also releases locks held by that channel, but declaring `FileLock` explicitly expresses scope and ownership. Do not rely on closing a channel in a distant scope to release the lock.

File locks have OS- and filesystem-dependent semantics; they are not a substitute for database transactions or distributed locks. Understand shared/exclusive locks, locked byte ranges, and how other processes interact.

## 14. FileChannel.close() and Concurrent Operations

`FileChannel` is designed to be safe for use by multiple threads, but sharing a channel does not mean all operations can run in parallel without coordination. Operations that use/modify the current position or change the file size have their own synchronization rules; multiple threads relying on `position()` simultaneously can corrupt logic even though the channel itself is not broken.

### Who Has Permission to Close a Channel?

There should be one owner managing the channel's lifecycle. If thread A is reading while thread B closes the channel, the pending I/O operation can fail. With an interruptible channel, closing from another thread while I/O is blocking can cause the operating thread to receive `AsynchronousCloseException`. If a blocked thread is interrupted, the channel may be closed and the operation throws `ClosedByInterruptException`, while the interrupt status is set.

Therefore:

- Do not let a thread arbitrarily close a channel simply because its request timed out if another worker is still using the channel.
- When cancelling I/O, coordinate with the owner and check the API semantics.
- Do not share a single channel across multiple tasks with independent lifecycles without an explicit ownership/refcount mechanism.
- If multiple threads need to access a file, consider having each task open its own channel, or using a single owner/service to manage the channel and synchronize positions.

### Do Not Use a Channel After Close

After a channel is closed, subsequent I/O operations will fail, typically with `ClosedChannelException`. Do not store a channel in a cache and reuse it after its scope has closed. If reuse is needed, keep the channel alive at service scope and provide an API with an explicit lifecycle/health contract; the service owner is responsible for shutdown.

## 15. Memory-Mapped Files: Channel Close Does Not Mean Unmap

`FileChannel.map()` returns a `MappedByteBuffer`, mapping file contents into memory. Closing `FileChannel` does not automatically invalidate an existing mapping; the mapping has its own lifetime and remains accessible per `MappedByteBuffer` semantics until the mapping is released.

This means:

- Closing the channel frees the channel/file descriptor, but does not necessarily free the mapped memory immediately.
- A large mapping can continue consuming address space and resident pages after the channel is closed.
- The traditional `MappedByteBuffer` API has no public `close()` method for deterministic unmapping.
- Do not rely on GC to achieve exact unmap timing in applications that require tight control over memory/file lifecycles.

Newer JDKs provide mapping APIs integrated with the Java Foreign Function & Memory API/`Arena`; check the overloads and semantics of your JDK version if deterministic lifetime is required. Do not use internal APIs like `Unsafe.invokeCleaner` as a default solution because that is not a public, stable contract.

## 16. Common File Resource Management Mistakes

### Forgetting to Close a Stream on Exception Paths

Code calls `newInputStream()` and then parses the file. If the parser throws an exception before `close()`, the file descriptor is retained. Use try-with-resources so every exit path closes it.

### Returning Stream<Path> Without Documenting That the Caller Must Close

A service returns `Files.walk(root)` to the caller. The caller invokes `findFirst()` and discards the stream. The directory traversal may hold directory handles. APIs returning streams must document `AutoCloseable` ownership and callers must use try-with-resources.

### Opening Many Files Simultaneously from an Unbounded List

A batch job opens streams for thousands of files and processes them later. Even if every stream is closed at the end, the number of concurrent descriptors can exceed the limit. Use a concurrency limit, process in batches, or open each file right before reading.

### Closing a Channel Too Early

Task A submits task B with a `FileChannel` captured in a lambda and closes the channel as soon as method A returns. Task B starts later and receives `ClosedChannelException`. Transfer ownership or let task B open its own channel.

### Double-Close Across Wrapper and Delegate

A method creates a `BufferedReader` from a caller-provided stream and closes both the reader and the stream at two layers. If the ownership contract is unclear, another caller may lose its stream. Close the wrapper only if the wrapper receives ownership; if it only borrows the delegate, design the wrapper/contract accordingly.

### Relying on finalize/GC to Close Resources

Do not rely on finalizers or cleaners to close files on time. Cleanup timing is non-deterministic and does not replace explicit closing. Native resources/file descriptors must be closed at the owner scope.

## 17. File Descriptor Limits and Exhaustion Symptoms

Processes typically have a limit on open file descriptors. On Linux, `RLIMIT_NOFILE` limits the number of FDs a process can open. When the limit is reached, opening a new file/socket can fail with `EMFILE`. If the entire system reaches its file-table limit, `ENFILE` can occur.

Symptoms:

- `IOException: Too many open files`.
- Inability to open log files, sockets, uploaded files, or new connections.
- FD count climbs over time and does not drop after the workload ends.
- Restarting the process temporarily restores operation, and then the error recurs.
- Held files cannot be renamed/deleted on certain operating systems or filesystems.

Do not simply increase `ulimit -n` as a fix. If there is a leak, raising the limit only delays resource exhaustion and can allow the system to open more files/sockets than downstream services can handle.

## 18. Observing Open Files and Finding Held File Descriptors

### Linux

Useful commands:

```bash
# File descriptor limit of the launching shell/process
ulimit -n

# Limit of a specific process
grep -i "open files" /proc/<PID>/limits

# Count current descriptors
ls -1 /proc/<PID>/fd | wc -l

# List files/sockets held by the process (if lsof is available)
lsof -nP -p <PID>
```

`/proc/<PID>/fd` contains symbolic links to the objects referenced by descriptors. `lsof` can group by file, socket, pipe, and resource type. Run with sufficient permissions to inspect the target process.

### Monitoring from Java

On HotSpot/OpenJDK, `com.sun.management.UnixOperatingSystemMXBean` can provide `getOpenFileDescriptorCount()` and `getMaxFileDescriptorCount()` on supported Unix platforms. This is an extended/vendor-specific API, not a portable Java SE contract across all JVMs/OSes.

```java
import java.lang.management.ManagementFactory;
import com.sun.management.UnixOperatingSystemMXBean;

var os = ManagementFactory.getOperatingSystemMXBean();
if (os instanceof UnixOperatingSystemMXBean unix) {
    long open = unix.getOpenFileDescriptorCount();
    long max = unix.getMaxFileDescriptorCount();
    System.out.printf("openFD=%d maxFD=%d%n", open, max);
}
```

The snippet uses `var` and pattern matching for `instanceof`, requiring the corresponding JDK; write explicit types if targeting an older JDK. The total open FD metric is not just files; it can include sockets, pipes, and other descriptors.

### Trend Analysis

Record the FD count alongside request count, active files being processed, socket count, executor active count, and runtime duration. If FDs rise after each batch without dropping when the batch ends, check cleanup branches, stream traversals, and resources retained in collections/fields. If FDs rise with open connections, the pool may be configured too large or connections may not be returned.

## 19. Designing File APIs with Clear Ownership

An easy-to-use API should make clear who closes the resource.

### APIs That Open and Close Internally

If a method only needs to read a file to return data, keep the stream internal:

```java
List<String> readLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.toList();
    }
}
```

This example materializes all lines onto the heap, suitable only for appropriately sized files. For large files, process via callback or batch within the method scope.

### APIs That Transfer Ownership to the Caller

If returning a channel/stream is necessary, state clearly that the caller is responsible for closing it:

```java
FileChannel openForRead(Path path) throws IOException {
    return FileChannel.open(path, StandardOpenOption.READ);
}
```

The method's Javadoc should state "caller owns returned channel and must close it". Do not create wrappers that make ownership ambiguous.

### APIs That Borrow the Caller's Stream

If a method accepts an `InputStream` only to read from it, state clearly that the method does not close the stream:

```java
long countBytes(InputStream input) throws IOException {
    long total = 0;
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        total += count;
    }
    return total;
}
```

The caller opens and closes the stream:

```java
try (InputStream input = Files.newInputStream(path)) {
    long count = countBytes(input);
    report(count);
}
```

Do not close `input` inside `countBytes()` if the contract specifies that the caller retains ownership.

## 20. Review and Operations Checklist

When reviewing file I/O, verify:

1. Does the API return a stream/channel/directory stream that needs to be closed?
2. Who is the owner: the method creating the resource, the caller, or a background job?
3. Is try-with-resources used on every success/exception path?
4. Are `Files.lines`, `list`, `walk`, and `find` closed after terminal operations/short-circuiting?
5. Do `Files.copy(InputStream, Path)` or `copy(Path, OutputStream)` preserve ownership of the caller's stream?
6. Do wrappers close their delegates; could any component accidentally double-close or close a caller's resource?
7. Can an async task use a channel/stream after the creating scope has closed it?
8. Can a channel be closed while another thread is performing I/O or a buffer is still in use?
9. Do file locks, asynchronous channels, and mapped memory have separate lifecycles that need management?
10. Is the number of concurrent files/FDs capped by a semaphore/batch/concurrency limit?
11. Are metrics tracked for open FDs, active file operations, and `Too many open files` errors?
12. Have you verified that the FD count returns to baseline after load, errors, and shutdown?

## 21. Key Takeaways

- `Path` does not open a file; streams, channels, directory streams, and traversal streams are the resources that must be closed.
- `FileChannel`, `SeekableByteChannel`, `AsynchronousFileChannel`, `InputStream`, `OutputStream`, readers/writers, and `DirectoryStream` can be managed with try-with-resources.
- `Files.lines()`, `list()`, `walk()`, and `find()` return resource-backed streams; callers must close them even when processing terminates early.
- `Files.readAllBytes`, `readAllLines`, `write`, and path-to-path operations generally manage I/O internally and do not return open resources to the caller.
- `Files.copy(InputStream, Path)` does not close input; `Files.copy(Path, OutputStream)` does not close output. Stream ownership remains with the caller.
- `FileChannel.close()` releases the channel; `FileLock` should have its own scope and be explicitly released.
- Closing a channel while another thread is performing I/O can cause the operation to fail; the owner must coordinate closing and cancellation.
- Closing a `FileChannel` does not mean a memory mapping has been unmapped; mapped buffers have their own lifecycle.
- File descriptors/handles are finite resources. Monitor open FDs, process limits, and trends after every workload.
- Do not rely on GC/finalizers to close files; close at the owner with a clear scope.

Properly closing `FileChannel` and resources opened through `Files` releases file descriptors on time, prevents handle leaks, and stops asynchronous tasks from using closed resources. Design explicit ownership, use try-with-resources for every scoped resource, and monitor open FDs alongside file I/O concurrency.
