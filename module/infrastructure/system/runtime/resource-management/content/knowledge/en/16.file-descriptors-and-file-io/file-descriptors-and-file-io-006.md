# Chunked Reading/Writing and Bounding Buffer Sizes

## Why Should You Not Read an Entire File into Memory?

A file can be many times larger than the application's available heap. Calling `Files.readAllBytes()`, `InputStream.readAllBytes()`, or deserializing the entire contents into a collection forces the application to retain nearly all data at once. When multiple requests process files concurrently, heap usage grows as the file size multiplied by the number of active tasks. Creating additional copies for decoding, transforming, or serializing can multiply peak memory usage even further.

Chunked I/O splits data into bounded portions. Each read fills a buffer; the application processes or writes that chunk and then reuses the buffer for the next portion. Memory required for the processing pipeline thus depends primarily on the buffer size and the number of buffers per task, rather than total file size.

In runtime resource management, three limits must be designed together: **the maximum accepted data size, the buffer size per I/O stream, and the maximum number of concurrent I/O operations**. Too small a buffer increases I/O call count; too large a buffer increases memory footprint and can exhaust heap/off-heap memory under high concurrency.

## 1. How Does Chunked Reading Work?

A sequential processing flow typically consists of these steps:

1. Open the file or stream and take ownership of the corresponding handle.
2. Allocate a fixed-size buffer.
3. Read up to as many bytes as the buffer can hold.
4. Process the exact number of bytes just read.
5. Write the result or forward that chunk to the next stage.
6. Reuse the buffer for the next read.
7. Close the stream/channel on every exit path.

```mermaid
flowchart TD
    A[Open input and output] --> B[Allocate bounded buffer]
    B --> C[Read up to buffer capacity]
    C --> D{Bytes read?}
    D -->|EOF| H[Close resources]
    D -->|Yes| E[Validate and process exact byte count]
    E --> F[Write output or forward chunk]
    F --> G[Reset/reuse buffer]
    G --> C
    H --> I[Complete]
```

The buffer is temporary scratch space, not storage for the entire file. If a downstream step retains the chunk for asynchronous processing, ownership of the chunk must be explicitly transferred or the data must be copied into a separate buffer; never reuse the buffer while the consumer is still reading it.

### 1.1. Buffer Size Is Independent of File Size

A 5 GiB file can be processed using a 64 KiB buffer if the algorithm operates sequentially. Increasing the buffer to 1 MiB does not shrink the file or change the accepted data limit; it only changes the amount of data handled per call and the memory footprint of each task.

The buffer size must be chosen based on workload, filesystem, device, API, syscall cost, concurrency count, and latency requirements. There is no single optimal value for every application.

## 2. Reading an InputStream with a Bounded Buffer

`InputStream.read(byte[])` can return fewer bytes than the buffer size. The return value is the number of bytes actually read; `-1` indicates EOF. Never assume a single `read()` fills the buffer.

Example copying a file with a 64 KiB buffer:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

void copyFile(Path source, Path target) throws IOException {
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        int bytesRead;
        while ((bytesRead = input.read(buffer)) != -1) {
            output.write(buffer, 0, bytesRead);
        }
    }
}
```

Each loop iteration writes only the exact `bytesRead` bytes. The remainder of the buffer can contain stale data from the previous read and must not be written to output. `try-with-resources` ensures both input and output are closed whether reading/writing succeeds or throws an exception.

### 2.1. Do Not Use Requested Bytes Instead of Bytes Actually Read

The following code is wrong:

```java
int n = input.read(buffer);
output.write(buffer, 0, buffer.length); // Wrong if n < buffer.length.
```

It can write stale trailing bytes left from the prior read or bytes not initialized as intended. You must use `output.write(buffer, 0, n)`.

### 2.2. BufferedInputStream and BufferedOutputStream

`BufferedInputStream` and `BufferedOutputStream` batch small operations into an internal buffer, reducing calls down to the underlying I/O layer. You can specify the buffer size upon construction:

```java
int bufferSize = 64 * 1024;

try (InputStream input = new BufferedInputStream(
             Files.newInputStream(source), bufferSize);
     OutputStream output = new BufferedOutputStream(
             Files.newOutputStream(target), bufferSize)) {
    input.transferTo(output);
}
```

`transferTo()` reads until EOF and writes the entire content. This example fits when file size is already bounded at another layer or comes from a trusted source. If max bytes must be enforced while reading, use a byte-counting loop as shown in Section 3.

Do not stack multiple buffering layers out of habit. For instance, `BufferedInputStream` already has an internal buffer; if code also allocates a large array to read chunks, total memory per task includes both regions. Add buffering only with a clear, measured reason.

### 2.3. When Is Flush Needed?

`BufferedOutputStream` holds data in its buffer until the buffer fills, `flush()` is called, or the stream is closed. You do not need to call `flush()` after every regular chunk because doing so negates buffering benefits and increases writes to the lower layer.

Call `flush()` when buffered data must be pushed to the underlying stream before proceeding with a step that depends on that data. `flush()` does not mean the data is durable on the storage device; if durability is required, inspect APIs such as `FileChannel.force()` and filesystem semantics.

## 3. Bounding Data Size While Reading

A fixed buffer bounds temporary memory, but does not automatically cap the total volume read. A huge file can still cause a task to run for a very long time, consuming I/O, CPU, and storage. Set `maxBytes` or a business limit on total data.

Example bounded copy:

```java
static long copyBounded(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int n;

    while ((n = input.read(buffer)) != -1) {
        if (n > maxBytes - total) {
            throw new IOException("Input exceeds configured size limit");
        }

        output.write(buffer, 0, n);
        total += n;
    }

    return total;
}
```

Checking `n > maxBytes - total` avoids adding `total + n` before checking the limit, thus not relying on addition that could overflow. When the limit is exceeded, the example throws an exception; the caller must delete temporary files or roll back incomplete output per application policy.

### 3.1. Checking Files.size() Is Not Enough

You can check the file size before reading:

```java
long size = Files.size(path);
if (size > maxBytes) {
    throw new IOException("File is too large");
}
```

This is a useful early-rejection step, but it does not replace bounding during reading. The file may change after checking; a stream may not report a size; data may arrive from a pipe, socket, or virtual source. Therefore, for untrusted data, you must still count actual bytes read.

### 3.2. Bounding Record Count and Individual Record Size

If a file contains variable-length records, bounding only the total file size is insufficient. A single oversized record can force the parser to allocate a huge array. You need:

- Max bytes for the entire file/stream.
- Max bytes for a single record or frame.
- Max record count.
- Max nesting depth or parsed structure size if the format has nested object graphs.
- Timeout/deadline for the entire operation.

When reading a length-prefix, validate the length before allocating:

```java
int length = readRecordLength(input);
if (length < 0 || length > MAX_RECORD_BYTES) {
    throw new IOException("Invalid record length");
}

byte[] record = new byte[length];
readFully(input, record);
```

`readFully` must loop until enough bytes are read or EOF occurs; a single `read()` does not guarantee filling `record`.

## 4. Choosing Buffer Size

### 4.1. Trade-Off Between I/O Call Count and Memory Footprint

Small buffers:

- Reduce temporary memory per task.
- Can increase `read`/`write` call counts and loop overhead.
- Can suit high concurrency or devices with specific characteristics.

Large buffers:

- Can reduce call counts and improve throughput in some workloads.
- Increase memory per task.
- Can hurt cache locality or waste memory when only part is processed.
- Increase total memory when concurrency is high.

Sizes such as 8 KiB, 16 KiB, 64 KiB, or 128 KiB are commonly used as benchmark starting points, not mandatory standards. Measure on the actual filesystem, storage, OS, JDK, and workload.

### 4.2. Calculating Memory by Concurrency

If each task holds `k` buffers, each of size `B`, and there are `N` concurrent tasks, approximate buffer memory is:

\[
M_{buffers}=N\times k\times B
\]

For example, with 80 concurrent tasks, each holding one 64 KiB read buffer and one 64 KiB write buffer:

\[
M_{buffers}=80\times2\times64\ KiB=10\ MiB
\]

This figure counts only those two buffer arrays. It excludes internal stream buffers, task objects, request contexts, page cache, direct buffers, metadata, output staging, and data retained by parsers.

If each task accidentally retains the entire 8 MiB input as well, 80 tasks can hold 640 MiB of payload, far larger than the 10 MiB of buffers. Chunked I/O helps only when the pipeline does not accumulate all data at a downstream stage.

### 4.3. Heap or Direct Buffers?

`byte[]` and `ByteBuffer.allocate()` use the heap. `ByteBuffer.allocateDirect()` allocates off-heap memory according to JVM mechanisms. Direct buffers can benefit certain I/O paths, but allocation/cleanup carries overhead and that memory still consumes the process/container budget.

Do not switch every buffer to direct just to reduce heap usage. Benchmark throughput, CPU, GC, direct memory, RSS, and cleanup together. If using a direct buffer pool, set a maximum capacity and manage leases; never return a buffer while asynchronous I/O is still accessing the memory region.

## 5. Reading and Writing with FileChannel and ByteBuffer

`FileChannel` supports reading/writing data through `ByteBuffer`. `ByteBuffer` has position, limit, and capacity properties; use `flip()`, `clear()`, or `compact()` properly according to buffer state.

Example copying a file in chunks with a heap buffer:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void copyWithChannel(Path source, Path target) throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);

    try (FileChannel input = FileChannel.open(
                 source, StandardOpenOption.READ);
         FileChannel output = FileChannel.open(
                 target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE)) {

        while (true) {
            buffer.clear();
            int bytesRead = input.read(buffer);
            if (bytesRead == -1) {
                break;
            }

            buffer.flip();
            while (buffer.hasRemaining()) {
                output.write(buffer); // write may write fewer bytes than remaining.
            }
        }
    }
}
```

After `read()`, the buffer is in write mode with `position` after the last byte received. `flip()` sets `limit` to that position and `position` to zero so output reads the exact data slice. `FileChannel.write()` can write fewer bytes than remaining, so you must loop while `buffer.hasRemaining()`.

### 5.1. Do Not Ignore Partial Writes

A single `WritableByteChannel.write(buffer)` call is not guaranteed to write the full buffer. Skipping the loop can drop unwritten bytes when the buffer is cleared via `clear()` for the next chunk.

With non-blocking channels, write can return zero when it cannot write more yet; do not busy-spin. Use `Selector` or an appropriate readiness mechanism to wait until the channel is writable and resume. The `FileChannel` example above is a blocking file stream.

### 5.2. `transferTo()` and `transferFrom()`

`FileChannel.transferTo()`/`transferFrom()` can transfer data more efficiently in some cases, but a single call does not necessarily transfer all requested bytes. The caller must loop until complete or no further progress is possible per the channel's contract.

Example:

```java
long position = 0;
long size = input.size();

while (position < size) {
    long transferred = input.transferTo(position, size - position, output);
    if (transferred == 0) {
        // Handle per channel type; do not loop infinitely without progress.
        break;
    }
    position += transferred;
}
```

The snippet updates the offset by the bytes actually transferred. If stopping because `transferred == 0`, the caller must choose a buffer-copy fallback or wait for readiness depending on channel type; never treat the file as completely copied if `position < size`.

## 6. Buffering, Flush, and Durability

Buffering batches many small operations into larger reads/writes. It can exist at multiple layers:

- Application code buffers (`byte[]` or `ByteBuffer`).
- `BufferedInputStream`/`BufferedOutputStream`.
- Buffers in codecs or serialization libraries.
- Operating system page cache.
- Storage device cache.

These layers have different purposes. Adding buffers at every layer can increase memory and copying without improving throughput. Measure bytes per I/O, syscall rate, CPU, allocations, and latency to decide.

`flush()` pushes data out of a stream's buffer to the lower layer, but does not guarantee the data is persisted durably on the device. For durability requirements, `FileChannel.force(true)` can request updating content and metadata to storage per contract; actual behavior still depends on the filesystem, OS, and device.

## 7. Bounding Buffers in Multi-Task Systems

A 1 MiB buffer may be negligible in a single task, but 500 tasks each holding two such buffers require about 1 GiB just for those arrays. Therefore, buffer size must be tied to the concurrency budget.

### 7.1. System-Wide Buffer Budget

You can budget using the formula:

\[
B_{total}=N_{active}\times B_{perTask}+B_{shared}+B_{queue}
\]

Where:

- `N_active`: number of I/O tasks currently holding buffers.
- `B_perTask`: total private buffers per task.
- `B_shared`: shared buffers/pools and staging regions.
- `B_queue`: data or buffers held by queues for tasks not yet running.

If the queue holds full payloads instead of only metadata/IDs, `B_queue` can exceed the workers' buffer footprint. A bounded worker count with an unbounded queue can still grow heap indefinitely.

### 7.2. Choosing Buffer Size from a Memory Budget

Suppose the heap budget allocated to I/O buffers is 96 MiB, each task holds one read buffer and one write buffer, and maximum concurrency is 192. The rough mathematical ceiling for buffer size is:

\[
B\le\frac{96\ MiB}{192\times2}=256\ KiB
\]

This is a mathematical ceiling for the counted buffer portion, not an immediate recommended configuration. Leave room for object graphs, queues, stream wrappers, and other components; in practice, choose a smaller buffer and test throughput.

### 7.3. Bounding Borrowed Buffers

If using a pool, cap total capacity rather than just allocation count. For example, a pool of 100 buffers where each buffer can be resized up to tens of MiB still leaves total memory uncontrolled.

A lease should follow a contract:

- Only the current borrower may use the buffer.
- The lease is returned exactly once.
- Do not return the buffer while asynchronous I/O still accesses it.
- Buffers have a maximum size and the pool has a maximum total capacity.
- If the pool is exhausted, callers wait within a timeout or receive an overload error.

## 8. Managing File Descriptors and File I/O Lifecycle

Opening files/sockets typically consumes process-level file descriptors. Each stream/channel/socket must be closed on time to avoid descriptor leaks.

### 8.1. try-with-resources

```java
try (InputStream input = Files.newInputStream(path)) {
    processInChunks(input);
}
```

`InputStream`, `OutputStream`, `FileChannel`, and many I/O resources implement `AutoCloseable`/`Closeable`, so try-with-resources can be used. When opening multiple resources, declare them in the same block so all close in reverse order on exit.

Do not close only on the happy path. Exceptions during parsing, writing output, timeouts, or cancellation must also go through cleanup. For resources passed in by a caller, verify whether the API takes ownership or only borrows; never close a resource whose ownership was not transferred by contract.

### 8.2. Causes of FD Leaks

- Opening a stream/channel and forgetting to close on an exception branch.
- Iterating `Files.list()`/`Files.walk()` without closing the returned stream.
- Each request opens a new file/socket and retains a reference in a cache/registry.
- Failing to close response body streams or archive entries.
- Task gets cancelled without closing the I/O resource per API.
- Retrying by opening a new resource before closing the previous attempt's resource.

### 8.3. Monitoring Descriptor Limits

On Linux, you can inspect open descriptor counts with:

```bash
ls /proc/<pid>/fd | wc -l
```

Process limits typically relate to `RLIMIT_NOFILE`; check with `ulimit -n` in the process's shell or appropriate operational tools. As the FD count approaches the limit, the application can encounter errors opening files/sockets such as `Too many open files`.

Do not raise the FD limit to hide a leak. First identify the growing descriptor type, owner, and cleanup path. Only if legitimate workloads require more concurrent files/sockets should you adjust the limit alongside memory, kernel, and container budgets.

## 9. Concurrent I/O and Backpressure

Chunked I/O bounds each task's buffer, but does not automatically bound the number of tasks. Combine it with:

- A bounded executor or cap on in-flight I/O.
- Finite queue capacity.
- Max bytes per file/stream.
- Aggregate max bytes per tenant or request window.
- Acquisition timeouts for file/connection/buffer pools.
- Backpressure/rejection when capacity is exceeded.
- Overall deadlines so tasks do not hold descriptors and buffers indefinitely.

If a producer reads a file faster than a consumer processes it, queued chunks can accumulate and negate the benefits of streaming. A pipeline should bound in-flight chunks and read the next chunk only when downstream has capacity.

### 9.1. Producer-Consumer with a Bounded Queue

In multi-stage pipelines, a bounded queue can cap waiting chunks. When the queue is full, the producer must wait within a deadline or pause reading; do not keep materializing new chunks and placing them into another unbounded list.

If each chunk has size `B` and the queue has capacity `Q`, maximum payload memory in the queue is roughly `Q × B`, excluding object wrappers. With multiple producers/consumers, sum buffers created by producers, held in queues, and processed by consumers.

### 9.2. Do Not Hold Descriptors During Unnecessary Waits

If a task finishes reading the necessary data before waiting on a slow dependency, close the file/channel before waiting if the data has been copied to safely owned storage. For large files, do not copy the entire file onto the heap just to close the file; process in chunks and release resources per stage.

## 10. Reading Text Data and Charsets

Chunked byte I/O and text processing require attention to character boundaries. A UTF-8 character can span multiple bytes; a boundary between two chunks can split a multi-byte sequence.

Do not decode each chunk independently with `new String(bytes, UTF_8)` if a chunk may end mid-character. Doing so can replace malformed bytes or corrupt data. Use `InputStreamReader` with `CharsetDecoder` so the decoder retains incomplete bytes for the next character, or use `CharsetDecoder` directly and preserve state between decode calls.

Example reading text character-by-character with a buffered reader:

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    char[] chars = new char[16 * 1024];
    int count;
    while ((count = reader.read(chars)) != -1) {
        processText(chars, count);
    }
}
```

Here the buffer is `char[]`, not a byte array; character count and byte count are not identical. If input size must be bounded by bytes, count bytes at the stream layer before or during decoding.

## 11. Measuring and Tuning

Do not choose buffer sizes by guesswork. Benchmarks should measure:

| Metric | Question to Answer |
|---|---|
| Throughput | How many MiB/s at each buffer size? |
| Latency | How do p95/p99 per file/request change? |
| CPU | How much CPU do call counts, copies, and buffer processing consume? |
| Heap allocation | Are new arrays allocated per chunk or are buffers reused? |
| GC | How do allocation rate and GC pauses change? |
| Direct memory | Does buffer pool capacity/usage grow with concurrency? |
| FD count | Does the descriptor count return to baseline after tasks finish? |
| Queue | Are chunk/task backlog and oldest age stable? |
| Errors/timeouts | Are there max-bytes exceeded, disk full, or I/O timeout errors? |

### 11.1. Controlled Benchmarking

1. Use the same files, filesystem, storage, and cache conditions when comparing.
2. Test multiple buffer sizes, such as 8, 16, 64, and 128 KiB.
3. Measure both single-task and multi-task concurrency.
4. Use small, medium, and large payloads.
5. Measure warm cache and cold cache if both states are relevant.
6. Record throughput, p95/p99, CPU, allocations, GC, RSS, and FD count.
7. Verify byte-exact output via checksum or content comparison.
8. Run long enough to detect unreturned descriptors/buffers.

Do not conclude from a single run. Results are affected by page cache, hardware, background I/O, JIT, and filesystem state.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `readAllBytes()` for large files | Heap grows with file size | Read in chunks with a fixed buffer |
| Assuming `read()` fills the buffer | Missing data or processing stale bytes | Use returned byte count and handle EOF |
| Writing the entire buffer after a read | Writing stale/invalid trailing bytes | Write exact `bytesRead` |
| Not looping on partial `FileChannel` writes | Unwritten data lost | Loop while `buffer.hasRemaining()` |
| Using overly large buffers for every task | High concurrency exhausts heap | Compute `N × buffers/task × size` |
| Bounding buffers without bounding files | Tasks can run indefinitely or consume excessive I/O | Set max bytes and deadlines |
| Relying solely on `Files.size()` | File/stream may change or lack size | Count actual bytes while reading |
| Layering multiple buffers unmeasured | Increased memory and copying | Pick one appropriate buffering layer |
| Flushing after every chunk | Negates buffering efficiency | Flush at required boundaries |
| Decoding UTF-8 per chunk independently | Characters split across boundaries break | Use stateful Reader/CharsetDecoder |
| Unbounded chunk queues | Streaming becomes a heap-retaining backlog | Bounded queues and backpressure |
| Forgetting to close streams/channels | FD leaks, process limit exhaustion | try-with-resources and clear ownership |
| Returning direct buffers while I/O runs | Data race/use-after-reuse | Hold lease until completion |

## 13. Block I/O Design Checklist

Before implementation, verify:

1. What is the maximum allowed total file/stream size?
2. Is there a size limit per individual record/frame?
3. Has the buffer size been benchmarked against the workload?
4. How many buffers does each task hold, and what is total memory at peak concurrency?
5. Are there other internal buffers in streams, parsers, or codecs?
6. Does the code handle partial reads, EOF, and partial writes properly?
7. Does the pipeline have bounded queues and backpressure?
8. Is output flushed/forced according to durability requirements?
9. Does the text decoder handle characters split across chunk boundaries?
10. Does every stream/channel/file descriptor have an owner and cleanup path?
11. Do timeouts/deadlines bound wait operations and overall tasks?
12. Have throughput, p95/p99, CPU, GC, memory, FD count, and queue depth been measured?
13. Have large files, empty files, mid-record EOF, write errors, and cancellation been tested?

## Conclusion

Chunked reading and writing allows processing large files with bounded temporary memory. Buffer size determines how much data is processed per call; max bytes caps total accepted data; concurrency determines how many buffers and descriptors are held simultaneously. All three must be designed together.

Use loops reading/writing the exact actual byte count, handle partial writes, bound total bytes and record sizes, avoid unnecessary buffer layering, close streams/channels by ownership, and use bounded queues to apply backpressure. Measure throughput, latency, allocations, GC, direct memory, and file descriptors across concurrency levels before finalizing buffer sizes. That way, the application can process large files without letting scratch memory, queues, or descriptors exceed the runtime budget.
