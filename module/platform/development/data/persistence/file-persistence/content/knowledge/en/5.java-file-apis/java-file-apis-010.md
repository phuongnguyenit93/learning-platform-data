# Choosing APIs Based on Memory, Performance, and Portability Requirements

No single file read/write API is optimal for all data. Reading an entire file into `byte[]` is simple and fast for small, bounded data, but can sharply spike memory usage for large files. Streams process sequentially with bounded memory; channels support positional access and `ByteBuffer` operations; memory mapping can help with large data needing random access; asynchronous APIs can help coordinate multiple pending I/O operations. Each option has its own costs and limitations.

When building a persistent storage layer in Java, select APIs according to data size, access pattern, concurrency load, durability requirements, and the target filesystem. Performance must be measured under conditions close to the real environment; portability must be evaluated against the capabilities the provider actually supports.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module. Java NIO.2 has existed since Java 7; the examples also use `Path.of`, `Files.readString`, and `Files.writeString`, so they require Java 11 or later. Code snippets illustrate method bodies; declare or handle the corresponding exceptions.

## Objectives

After this lesson, you will be able to:

- Choose among full-file reads, streams, buffered I/O, channels, memory mapping, and asynchronous I/O.
- Estimate the impact of each read/write approach on memory, I/O count, and latency.
- Use `ByteBuffer`, `FileChannel`, and `SeekableByteChannel` properly when partial reads/writes occur.
- Distinguish flush, close, force, and durability requirements.
- Identify features dependent on the operating system or filesystem provider.
- Design performance measurements and portability tests before choosing a solution.

## 1. Start from the Data Access Pattern

Before picking Java classes, determine how the application uses data:

| Access Pattern | Characteristics | Examples |
|---|---|---|
| Sequential | Reading or writing from start to end, rarely seeking backward | Reading logs, CSV import, backup export. |
| Record-oriented | Processing line by line or record by record with clear boundaries | Reading JSON Lines, journals, configuration files. |
| Random access | Jumping to a specific offset or record | Binary indexes, files with a header and data region. |
| Concurrent operations | Many pending read/write requests | Servers handling many files or clients. |
| Mapped access | Accessing file regions like mapped memory | Large indexes, data structures with stable random access. |

Also determine minimum, average, and maximum file sizes; growth rate; number of readers/writers; maximum acceptable data loss; and whether the filesystem is a local disk, network drive, container volume, or custom filesystem. These details usually guide selection better than looking at a single benchmark.

## 2. Reading Entire Data into Memory

For small files with clear size limits, convenience methods are usually the simplest choice:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path binaryFile = Path.of("data", "settings.bin");
byte[] bytes = Files.readAllBytes(binaryFile);

Path textFile = Path.of("data", "settings.txt");
String text = Files.readString(textFile, java.nio.charset.StandardCharsets.UTF_8);
```

`Files.readAllBytes`, `Files.readString`, and `Files.readAllLines` load all data into memory. For text, `readAllLines` additionally creates a list of strings, so memory consumption can be significantly larger than the byte size on disk.

Suitable when:

- Files are small and maximum size is controlled.
- The application needs to process the entire content at once.
- Implementation simplicity is more valuable than optimizing a small amount of I/O.

Unsuitable when:

- Files can grow to hundreds of MB or multiple GB.
- Many large files are read concurrently.
- Content can be processed line by line or chunk by chunk.
- Input size is externally controlled without resource limits.

Checking `Files.size(path)` before reading can help reject overly large files, but that is only information at the moment of checking. The file can change between the check and the read; if input is untrusted, enforce byte limits during the read itself.

### Full Read with a Byte Limit

The following example is only for small data with a hard limit. When the limit is exceeded, the method stops reading and fails:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] readAtMost(Path path, int maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    try (InputStream input = Files.newInputStream(path);
         ByteArrayOutputStream output = new ByteArrayOutputStream(
                 Math.min(maxBytes, 8192))) {
        byte[] buffer = new byte[8192];
        int total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Input exceeds configured size limit");
            }
            output.write(buffer, 0, count);
            total += count;
        }
        return output.toByteArray();
    }
}
```

`ByteArrayOutputStream.toByteArray()` makes a copy of the data buffer, so this approach still incurs extra memory overhead. Use it for small bounded payloads; for large data, process chunk by chunk instead of collecting everything into a single array.

## 3. Streams and Buffered I/O for Sequential Processing

Streams fit when an application reads or writes data sequentially and does not need to jump to arbitrary offsets. `InputStream`/`OutputStream` work with bytes; `Reader`/`Writer` work with characters and require a charset when converting between bytes and text.

### Sequential Byte Reading

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

void processBinaryFile(Path path) throws IOException {
    byte[] buffer = new byte[16 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            processBytes(buffer, count);
        }
    }
}
```

`processBytes` is an application-defined method and may only use bytes from `0` to `count - 1` in the current buffer. Buffer size is a parameter to measure; a larger buffer is not always faster.

### Buffering to Reduce I/O Call Count

`BufferedInputStream` and `BufferedOutputStream` batch many small operations into larger reads/writes. For text, `BufferedReader` and `BufferedWriter` support line-by-line or character-chunk processing.

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

void copyWithBuffer(Path source, Path target) throws IOException {
    try (var input = new BufferedInputStream(Files.newInputStream(source));
         var output = new BufferedOutputStream(Files.newOutputStream(target))) {
        byte[] buffer = new byte[16 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
    }
}
```

`Files.newInputStream` and `Files.newOutputStream` do not promise that every provider uses the same buffer size. If the application needs to batch small operations, add a buffered layer intentionally. When exiting `try-with-resources`, the output stream's `close()` flushes the Java buffer before closing the resource.

### Reading Text Line by Line

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void importRecords(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.length() > 1_000_000) {
                throw new IOException("Record is too large");
            }
            processRecord(line);
        }
    }
}
```

Line-by-line reading bounds memory to the buffer and current record, though an extremely long line can still consume substantial memory. If the format permits, enforce record-length limits or use a streaming parser with token/field limits.

`Files.lines(path, charset)` also provides a lazy `Stream<String>`. This stream holds file-reading resources and must be closed with `try-with-resources`; do not call `Files.lines(...).forEach(...)` while neglecting to close the stream.

## 4. Channels for Positional Access and Byte Control

Channels work with `ByteBuffer` and can provide capabilities sequential streams lack, such as positional read/write, random access, file locking, or memory mapping. Two common abstractions are `SeekableByteChannel` and `FileChannel`.

### `SeekableByteChannel`: General Random-Access Interface

`SeekableByteChannel` supports `read`, `write`, `position`, `size`, and `truncate`. It is a relatively general abstraction for providers that support seekable channels.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void readHeader(Path path) throws IOException {
    try (SeekableByteChannel channel = Files.newByteChannel(
            path, StandardOpenOption.READ)) {
        ByteBuffer header = ByteBuffer.allocate(16);
        channel.position(0);

        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                throw new IOException("File is shorter than its header");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }

        header.flip();
        processHeader(header);
    }
}
```

`processHeader` is an application-defined method. `read` can return fewer bytes than requested; the loop ensures the buffer is filled or EOF is detected. The example stops with an error if the provider makes no progress, avoiding an infinite busy loop.

### `FileChannel`: Advanced Features

`FileChannel` provides features such as positional read/write, `force`, `lock`, `transferTo`, `transferFrom`, and `map`. It fits when the application needs offset control, data synchronization, or binary file structures.

Writing an entire buffer:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeBytes(Path path, byte[] data) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(data);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(false);
    }
}
```

`FileChannel.write` can also write fewer bytes than requested. Always check `buffer.hasRemaining()` until all data is written. `force(false)` requests syncing file content; `force(true)` additionally requests syncing file metadata. Final guarantees depend on the provider, filesystem, operating system, and storage device.

`transferTo` and `transferFrom` can transfer data between channels with fewer intermediate copies in some providers. Do not assume a single call transfers all requested bytes or always uses zero-copy; check the return value and loop by offset until complete. If the provider returns 0 while data remains, the application needs a fallback strategy or no-progress handling rather than busy-looping infinitely.

When opened with `StandardOpenOption.APPEND`, writes are positioned at the end of the file per provider rules. Atomicity of moving to the end and writing data is system-dependent. Do not treat `APPEND` as an inter-process lock or a guarantee that multiple writers will always write large records in non-interleaved chunks.

### Heap Buffers and Direct Buffers

`ByteBuffer.allocate(size)` creates a heap buffer; `ByteBuffer.allocateDirect(size)` requests off-heap direct memory. Direct buffers can eliminate some intermediate copies along certain I/O paths, but allocation and reclamation are typically costlier, and they consume off-heap memory.

Do not assume direct buffers are always faster. Start with heap buffers, measure with real data and load, and try direct buffers when profiling reveals significant copy overhead. Avoid allocating a new direct buffer for every small record; when appropriate, reuse buffers with a controlled lifecycle.

### When to Use a Channel Instead of a Stream?

- Need to read/write at specific offsets or update headers/indexes: choose a channel.
- Need `force`, `FileLock`, or memory mapping: choose `FileChannel` if supported by the provider.
- Sequential byte or text processing only: stream/reader/writer is usually simpler.
- Need portability across providers supporting only general seekable channels: consider `SeekableByteChannel` via `Files.newByteChannel`.

## 5. Memory-Mapped Files

`FileChannel.map` maps a region of a file into the process's address space. The application accesses data via `MappedByteBuffer`, while the operating system manages paging data in and out of physical memory.

Memory mapping can be useful when:

- Data is large and randomly accessed repeatedly.
- File structure has stable offsets and parsers can access byte regions directly.
- Leveraging the OS page cache benefits the workload.

It may be unsuitable when:

- Files are small or read sequentially only once.
- Files are frequently replaced, truncated, or deleted.
- The application requires deterministic control over unmapping lifecycle.
- The filesystem provider does not support `FileChannel` or mapping as needed.

Minimal example for a non-empty file:

```java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void inspectMappedFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long length = channel.size();
        if (length == 0) {
            return;
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, length);
        byte firstByte = mapped.get(0);
        processFirstByte(firstByte);
    }
}
```

`processFirstByte` is a business method defined by the application. Closing `FileChannel` does not mean the mapping is immediately released; `MappedByteBuffer` has a lifecycle tied to buffer reclamation and runtime mechanisms. Do not assume you can immediately rename or delete a mapped file, especially on Windows. Mapping size is also constrained by address space and JVM/provider limits; do not attempt to arbitrarily map a very large file in a single region.

For writable mappings, `MappedByteBuffer.force()` requests flushing changes in the mapped region to the device per Java's contract. It does not replace commit design, checksums, atomic publishing, or backups. A separate protocol is needed so multiple processes do not overwrite the same data region without coordination.

## 6. Asynchronous I/O

`AsynchronousFileChannel` provides asynchronous read/write operations via `Future` or `CompletionHandler`. This allows the program to continue working while I/O is pending, useful when many independent requests are in flight.

However, the name "asynchronous" does not guarantee every OS and provider uses kernel-level non-blocking I/O. A provider may implement it using a thread pool. Therefore, actual benefits depend on workload, provider, and executor management.

Choose the asynchronous API when:

- There are many independent I/O operations and the application can handle results upon completion.
- You need to avoid blocking caller threads per operation.
- There is a clear model for error handling, timeouts, cancellation, and backpressure.

Do not choose the asynchronous API merely because the application has one large file. If the workflow inherently must wait for the result before continuing, synchronous I/O may be simpler and easier to control.

When using `AsynchronousFileChannel`, manage the lifecycle of channels, executors, and buffers. Do not reuse a `ByteBuffer` for another operation while a prior asynchronous operation is still incomplete. Errors in callbacks must be captured and routed to the appropriate coordination flow; do not ignore exceptions in `CompletionHandler.failed`.

## 7. Flush, Close, Force, and Durability

These concepts are not synonymous:

| Operation | Meaning | Primary Guarantee |
|---|---|---|
| `flush()` on buffered writer/stream | Pushes data out of Java buffer to underlying stream | Does not mean data is durable on the storage device. |
| `close()` | Finalizes resource, usually flushes buffer and closes handle | Releases resources; not a universal power-loss durability guarantee. |
| `FileChannel.force(false)` | Requests syncing file content | Does not request syncing all file metadata. |
| `FileChannel.force(true)` | Requests syncing file content and metadata | Stronger durability per provider/OS contract; still depends on device and filesystem. |
| `MappedByteBuffer.force()` | Requests writing changes of mapped region | Does not replace a commit protocol for the entire dataset. |

If data is merely regenerable cache, the cost of forcing after every record may be unnecessary. If data is critical transactions, define commit points and desired durability levels. You can batch multiple records and force per policy, while clearly defining the acceptable data-loss window.

A critical update workflow typically writes to a temporary file on the same filesystem, writes all bytes, forces the temporary file, verifies content, and moves to publish. Atomic move protects the atomicity of the name change when supported by the provider; it does not automatically guarantee directory metadata is durable across power loss. Backups and restore testing remain essential.

## 8. Portability Across Operating Systems and Providers

Java NIO.2 creates a common interface, but does not give all filesystems the same capabilities or identical semantics.

| Aspect | Differences to Anticipate |
|---|---|
| Names and separators | Forbidden characters, reserved names, case sensitivity, and Unicode normalization can differ. |
| Symbolic links | Creation permissions, resolution behavior, and link-following policies depend on the system. |
| Access permissions | POSIX permissions, ACLs, DOS attributes, and owner views are not uniformly present. |
| Renaming/deleting open files | POSIX usually lets existing handles keep reading; Windows may deny depending on sharing flags. |
| Atomic move | Guaranteed only when supported by the provider and filesystem conditions are met. |
| File locking | Lock implementation and coordination level on network filesystems can differ. |
| Timestamps | Precision, updatability, and semantics of timestamps are not uniform. |
| File channel, mapping, async | Custom providers may lack some features or perform differently from the default provider. |
| Default charset | Depends on runtime/configuration; always specify charset explicitly for formatted text data. |

### Keeping Code at the Appropriate Abstraction Level

If only sequential reading/writing is needed, `Files.newInputStream`, `newOutputStream`, `newBufferedReader`, and `newBufferedWriter` are generally easier to port across providers than relying on `FileChannel`-specific features.

If random access is needed without `force`, mapping, or locking, `Files.newByteChannel` returning `SeekableByteChannel` may suffice. Use `FileChannel` only when its additional capabilities are required and provider support has been verified.

Do not assume a feature is supported just because the code compiles. Check provider documentation, handle `UnsupportedOperationException`, `AtomicMoveNotSupportedException`, or `IOException`, and run tests on the target filesystem.

### Avoiding Platform-Dependent Paths

Construct paths from components:

```java
Path dataRoot = Path.of(configuredRoot);
Path record = dataRoot.resolve("records").resolve("record-001.dat");
```

Do not concatenate path strings with fixed separators. Relative paths should also not depend on an arbitrary working directory; obtain the root from configuration or a defined application location.

## 9. API Selection Table by Memory, Performance, and Capabilities

| API / Approach | Memory Model | Access Pattern | When to Consider | Main Limitation |
|---|---|---|---|---|
| `Files.readAllBytes` / `readString` | Proportional to entire file | Whole content | Small files, clear size limit | Easily causes heap pressure on large files. |
| `Files.readAllLines` | Full list of lines and strings | Sequential yet holds all results | Small text files needing a list | High object/heap overhead. |
| `InputStream` / `Reader` | Buffer and active record/chunk | Sequential | Import/export, logs, large data | No direct seeking. |
| Buffered stream/reader/writer | Bounded buffer plus active data | Sequential | Many small operations | Buffering adds slight latency and memory; size needs measuring. |
| `SeekableByteChannel` | Application-supplied buffer | Positional | Random access needing generality | Lacks specialized `FileChannel` features. |
| `FileChannel` | Application-supplied buffer | Sequential or by offset | `force`, lock, transfer, map, random access | Capabilities and semantics depend on provider. |
| `MappedByteBuffer` | Mapped address space and page cache | Region access | Large files, repeated random access | Complex mapping lifecycle and portability. |
| `AsynchronousFileChannel` | Buffer per pending operation | Asynchronous | Many independent I/Os needing callbacks/futures | Complex concurrency and executor management. |

A reasonable starting rule of thumb:

1. Small, bounded files: use `readString` or `readAllBytes`.
2. Large files, sequential processing: use buffered streams.
3. Need offsets, header/index, or synced writes: use channels.
4. Large repeated random access: try memory mapping if supported by the provider.
5. Many independent pending I/Os: evaluate asynchronous channels.

These are starting points for experimentation, not absolute performance rules. Storage devices, OS caches, record sizes, thread counts, and filesystems can alter outcomes.

## 10. Measuring Performance Properly

Do not pick an API based on a single run or a single MB/s number. Measurements should represent the application's workload and capture both speed and resource impact.

### What to Measure

- **Throughput**: bytes or records processed per second.
- **Latency**: time for a single read/write; also examine percentiles like p95/p99 under concurrent load.
- **Heap and allocation**: heap usage, allocation rate, and garbage collection pressure.
- **Native/direct memory**: off-heap memory when using direct buffers or mapping.
- **CPU**: overhead of parsing, copying, checksumming, encoding/decoding, and callbacks.
- **I/O operation count**: request sizes, read/write call counts, and flush/force counts.
- **Durability**: commit time when forcing is required and recovery outcomes after crashes.

### How to Structure Benchmarks

1. Prepare a dataset matching production sizes and distributions, including small files, large files, and edge cases.
2. Run alternatives on the same machine, same filesystem, same data, and same cache state where controllable.
3. Separate time spent opening files, reading/writing, parsing, flushing/forcing, and closing resources to locate where costs lie.
4. Include warm-up and multiple runs; report medians and percentiles instead of only the best run.
5. Measure under realistic concurrent load, not just a single sequential thread.
6. Repeat across filesystems and operating systems supported by the product.
7. Verify data correctness after each run to ensure optimizations do not lose or alter bytes.

If the project has a benchmark harness, use it and keep benchmark configuration and runtime versions consistent. In Java, JMH suits microbenchmarking Java code; however, I/O benchmarks still require controlling caches, filesystems, devices, and environment state. An in-memory microbenchmark cannot represent disk storage performance.

## 11. Common Pitfalls When Optimizing

### Reading the Whole File Because the Code Is Shorter

Shorter code does not mean lower cost. If a file grows unexpectedly, `readAllBytes` can cause `OutOfMemoryError`. Enforce limits or switch to streaming.

### Increasing Buffer Size Without Measuring

Overly large buffers increase memory per operation and can reduce concurrency. Overly small buffers increase call overhead. Test a few representative sizes and measure on the target device.

### Assuming One `read` or `write` Processes the Entire Buffer

Channels are permitted to perform partial reads/writes. Always check the returned byte count and loop until completion or EOF/error.

### Using Direct Buffers for Every Case

Direct buffers have their own allocation and management costs. Use them only when profiling proves a benefit and buffer lifecycles are well-managed.

### Using Memory Mapping for Frequently Mutated Files

Mapping complicates file lifecycles. Truncating or modifying a file while a mapping is still in use can create hard-to-handle errors; on some OSes, mapping also blocks renaming/deleting.

### Calling `flush()` and Assuming Data Is Durable

Flush pushes data out of Java buffers, not guaranteed onto the device. For durability requirements, define commit points and consider `FileChannel.force` per policy.

### Using Advanced APIs Without Checking the Provider

Not every filesystem supports file locks, atomic moves, mapping, or async channels. Verify and test on the actual provider.

### Optimizing Throughput While Ignoring Latency and Recoverability

A batched write strategy may boost throughput while extending the window during which data is not forced. Evaluate latency, data-loss windows, and recovery time together.

## 12. Decision Workflow

When choosing an API for a storage component, walk through these questions in order:

1. Is the data's maximum size small and controlled? If yes, full-file reading may fit; otherwise prefer streaming.
2. Is data processed sequentially or is seeking needed? Sequential uses streams; seeking uses `SeekableByteChannel` or `FileChannel`.
3. Are `force`, locking, mapping, or transfers needed? If yes, verify `FileChannel` is supported by the provider.
4. Are many independent I/O operations pending? If yes, benchmark `AsynchronousFileChannel` and account for executor/callback overhead.
5. Is crash durability required? Define commit points, buffer flushing, forcing, atomic publishing, and backups.
6. Which filesystems does the product run on? Check charsets, permissions, symbolic links, atomic moves, locks, and handle lifecycles.
7. Do measurements on representative workloads show improvement? If not, keep the simpler and easier-to-test solution.

## Practice Exercise

Create a binary file containing multiple fixed-length records. Write three readers: `Files.readAllBytes`, `BufferedInputStream`, and `FileChannel`. Each must decode the same number of records and produce the same verification output. Measure time, heap allocation, and throughput across multiple file sizes.

Next, add random access to read records by offset using `SeekableByteChannel` and `FileChannel`. Compare heap buffers with direct buffers, vary buffer sizes, and record actual read/write call counts.

Finally, test on at least two filesystems or operating systems if the environment permits. Check atomic moves, file locks, rename/delete while a channel is open, and resource closing behavior. Write a decision table explaining why the chosen API meets the application's memory limits, performance requirements, and deployment platform.
