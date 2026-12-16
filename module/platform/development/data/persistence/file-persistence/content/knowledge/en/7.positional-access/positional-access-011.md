# Evaluating the Role of Asynchronous File Access

When an application needs to read or write a file, the simplest approach is a synchronous call: the calling thread waits until the operation finishes before continuing. This is easy to follow and suits many storage tasks. However, if an application handles many I/O requests or must keep UI and server threads responsive, blocking on I/O can hurt responsiveness.

Java NIO provides **AsynchronousFileChannel** to perform asynchronous file reads and writes at specific byte positions. The application submits an I/O request and receives the result later via a **Future** or a **CompletionHandler**. This approach can overlap I/O wait time with other work, though it also increases complexity around coordination, resource lifecycles, data synchronization, and error handling.

Examples use APIs available in Java 11 or newer, including **Path.of** and **Set.of**.

This lesson falls within **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing persistent file storage in Java using **Path**, **Files**, record formats, and directory organization. Asynchronous access is a tool to improve responsiveness and manage many I/O operations; it does not automatically make data safer, does not replace locking, and does not guarantee data is durable after a crash.

## 1. Where Do Synchronous and Asynchronous Access Differ?

With synchronous access, the calling thread waits for the operation to finish. For example, **Files.readAllBytes** returns after the data has been read or an error occurs. If the storage device takes a long time, the calling thread waits for that duration.

With asynchronous access, the application submits a request and receives the result through a completion mechanism. The calling thread can continue other work while the operation is pending. When the result is ready, Java delivers the value or invokes a callback.

| Criterion | Synchronous Access | Asynchronous Access |
|---|---|---|
| Calling thread | Waits for operation to finish | Can continue other work |
| Receiving results | Return value or exception | Future or CompletionHandler |
| Coordination | Usually simple | Requires managing callbacks, state, and errors |
| Handling many requests | May need many threads blocked on I/O | Can keep many pending operations at once |
| Complexity | Usually lower | Higher, especially when operations depend on one another |
| Durability | Depends on write method and syncing | Still depends on write method and syncing |
| Best fit | Small files, sequential tasks, simple code | Many concurrent I/Os, high load, or strict responsiveness needs |

The key difference is **how the application waits for and receives results**. Asynchronous does not mean the device always reads or writes in true hardware parallelism. The provider may use OS I/O mechanisms, an internal thread pool, or an executor to perform operations.

## 2. Accessing by Byte Position

**AsynchronousFileChannel** reads and writes at a byte position supplied by the application. The position is passed into each operation rather than relying on a shared position pointer like sequential reads.

For example, a file containing fixed-size records:

~~~text
Data file
+----------------+----------------+----------------+
| Record 0       | Record 1       | Record 2       |
| bytes 0..127   | bytes 128..255 | bytes 256..383 |
+----------------+----------------+----------------+
       ^                ^                ^
       |                |                |
     offset 0         offset 128       offset 256
~~~

If each record is 128 bytes long, the position of the nth record can be computed as:

\[
offset(n) = headerSize + n \times recordSize
\]

In Java, use overflow-checked arithmetic when computing offsets:

~~~java
static long recordOffset(long headerSize, long recordSize, long index) {
    if (headerSize < 0 || recordSize <= 0 || index < 0) {
        throw new IllegalArgumentException("Invalid positional parameters");
    }
    return Math.addExact(headerSize, Math.multiplyExact(recordSize, index));
}
~~~

The position passed to **AsynchronousFileChannel.read** or **write** is a byte position, not a character index. With UTF-8 text, a character can occupy multiple bytes. Never compute offsets using Java character counts when a file format is byte-addressed.

Positional access is helpful when reading an independent record without reading the whole file, or when multiple requests read different regions. It also helps define file formats with headers, index tables, and data regions.

## 3. What Does AsynchronousFileChannel Provide?

**AsynchronousFileChannel** is an API in package **java.nio.channels** for asynchronous file reads and writes. Key operations include:

- **read(ByteBuffer, long):** submits a read request into a buffer at a given offset and returns a Future.
- **read(ByteBuffer, long, attachment, CompletionHandler):** submits a read request and receives the result via a callback.
- **write(ByteBuffer, long):** submits a write request at an offset and returns a Future.
- **write(ByteBuffer, long, attachment, CompletionHandler):** submits a write request and receives the result via a callback.
- **force(boolean):** requests synchronization of file updates; this is a synchronous operation, not an asynchronous I/O request.
- **close():** closes the channel and releases resources.

The API allows multiple pending read or write operations on the same channel. Each operation specifies its own offset, so the application can coordinate independent data regions.

Some operations may be implemented differently depending on the OS and FileSystem provider. Do not assume every call maps directly to hardware-level asynchronous I/O.

## 4. Opening a Channel and Managing ExecutorService

**AsynchronousFileChannel** can be opened with an application-managed **ExecutorService**. The executor is where the provider may run or dispatch operations and callbacks.

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.channels.AsynchronousFileChannel;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

Path file = Path.of("data", "records", "users.dat")
                .toAbsolutePath()
                .normalize();

ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
        file,
        Set.of(StandardOpenOption.READ),
        ioExecutor)) {
    // Submit asynchronous read operations here.
} finally {
    ioExecutor.shutdown();
}
~~~

This snippet illustrates opening a channel for reading. The file must exist and the process account must have read permission. When writing is needed, open the channel with options such as **WRITE** and **CREATE** per data policy.

Executor guidelines:

- Choose thread count based on I/O load, device capability, and expected concurrent operations.
- Avoid creating a new executor per small request; typically use a service-level managed pool.
- Do not call **shutdown** on a shared executor when an individual channel closes.
- Shut down an executor only if owned by the current component, usually during service shutdown.
- Use bounded queues or limits on pending requests to avoid accumulating excessive buffers and callbacks.
- Do not run heavy CPU processing or long lock waits inside I/O callbacks.

If you use the open overload without an executor, the provider picks a default execution mechanism. When load and thread lifecycle control are needed, passing a dedicated executor makes behavior more predictable.

## 5. Asynchronous Reading with Future

One way to receive results is **Future**. Calling read immediately returns a Future representing the in-progress operation. When the result is needed, the application calls **get()**.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Set;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static byte[] readFirstBlock(Path file) throws IOException {
    ExecutorService executor = Executors.newFixedThreadPool(2);

    try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
            file,
            Set.of(StandardOpenOption.READ),
            executor)) {

        ByteBuffer buffer = ByteBuffer.allocate(4096);
        Future<Integer> pending = channel.read(buffer, 0L);

        try {
            int count = pending.get();

            if (count < 0) {
                return new byte[0];
            }
            if (count == 0) {
                throw new IOException("Read received zero bytes");
            }

            buffer.flip();
            byte[] result = new byte[buffer.remaining()];
            buffer.get(result);
            return result;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while waiting for file read", ex);
        } catch (ExecutionException ex) {
            throw new IOException("Asynchronous file read failed", ex.getCause());
        }
    } finally {
        executor.shutdown();
    }
}
~~~

The example reads up to a 4096-byte block from the beginning of the file. A single read can return fewer bytes than buffer capacity; the return value is the actual bytes read. A negative value indicates end of file. The buffer must be **flip()**ped before reading the received data.

Understand that **Future.get()** blocks the calling thread until the operation completes. Thus, using Future only prevents the calling thread from waiting when submitting the request; calling get immediately on a UI thread or event loop still blocks the application.

You can use **get(timeout, unit)** to bound wait time. Timing out does not mean the I/O operation was canceled or can no longer finish. Handle Future state and channel lifecycle carefully.

### 5.1. Handling Future Results

Cases to handle:

- **ExecutionException:** asynchronous operation failed; underlying cause is in **getCause()**.
- **InterruptedException:** waiting thread was interrupted; typically restore the interrupt flag via **Thread.currentThread().interrupt()** and propagate the error.
- **CancellationException:** the Future was canceled.
- **TimeoutException:** timeout expired when calling timed get.

Do not treat a timeout as proof that the operation stopped. If the operation may have written partial data, determine file state and run recovery before retrying.

## 6. Asynchronous Reading with CompletionHandler

With **CompletionHandler**, the application does not need to call get to retrieve results. The provider invokes one of two methods:

- **completed(result, attachment):** operation completed successfully.
- **failed(exception, attachment):** operation failed.

Example of reading a data block at a specific offset:

~~~java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;

static void readBlock(AsynchronousFileChannel channel, long position) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);

    channel.read(buffer, position, position,
        new CompletionHandler<Integer, Long>() {
            @Override
            public void completed(Integer count, Long offset) {
                if (count == -1) {
                    System.out.println("Reached end of file at offset " + offset);
                    return;
                }
                if (count == 0) {
                    reportReadFailure(
                        offset,
                        new IllegalStateException("Read made no progress")
                    );
                    return;
                }

                buffer.flip();
                processBytes(buffer, count, offset);
            }

            @Override
            public void failed(Throwable error, Long offset) {
                reportReadFailure(offset, error);
            }
        });
}
~~~

In the example, **processBytes** and **reportReadFailure** are application-defined handlers. The callback receives the byte count read and the initial offset. To read an entire record, check whether enough bytes have arrived and submit the next request at the updated offset.

Never assume a single read fills the buffer. Reading large files or fixed-size records typically requires repeating the operation until expected bytes arrive or EOF is reached. If EOF occurs before enough bytes arrive, data may be truncated and the application should report a format error or incomplete record.

Callbacks typically execute on a thread belonging to the provider's executor or thread pool. Therefore, keep callbacks brief: inspect results, update state, and dispatch follow-up work. Offload heavy business processing to a dedicated executor.

## 7. Asynchronous Writing and Handling Partial Writes

Like reading, **write** takes a ByteBuffer and a byte position. A single write may consume only part of the buffer. When that happens, the application must continue submitting the remainder at the updated offset.

~~~java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.CompletionHandler;

static void writeBuffer(
        AsynchronousFileChannel channel,
        ByteBuffer buffer,
        long initialPosition) {

    if (!buffer.hasRemaining()) {
        reportWriteComplete(initialPosition, initialPosition);
        return;
    }

    channel.write(buffer, initialPosition, initialPosition,
        new CompletionHandler<Integer, Long>() {
            @Override
            public void completed(Integer count, Long currentPosition) {
                if (count <= 0) {
                    reportWriteFailure(
                        currentPosition,
                        new IllegalStateException("Write made no progress")
                    );
                    return;
                }

                long nextPosition = currentPosition + count;

                if (buffer.hasRemaining()) {
                    channel.write(buffer, nextPosition, nextPosition, this);
                } else {
                    reportWriteComplete(initialPosition, nextPosition);
                }
            }

            @Override
            public void failed(Throwable error, Long currentPosition) {
                reportWriteFailure(currentPosition, error);
            }
        });
}
~~~

In the example, **reportWriteFailure** and **reportWriteComplete** are application-supplied handlers. The buffer is reused across continuation writes; keep the buffer untouched between submissions until the corresponding callback finishes.

The next offset is calculated as current offset plus bytes just written. This is critical because **AsynchronousFileChannel** does not maintain or update a shared position across operations. Submitting the same offset again overwrites previously written data.

When handling multiple records, assign distinct byte regions to each record. If two operations write to the same region, results depend on completion ordering and should not be relied upon as a safe update mechanism.

## 8. When Is Asynchronous Access Useful?

Asynchronous access is useful when I/O wait time can overlap with other work or when an application has many independent file requests.

Suitable scenarios:

- Servers handling many file read/write requests while avoiding dedicating a blocked thread per request.
- Applications needing to read multiple independent regions of a large file.
- Services processing multiple files or records at different offsets.
- Desktop applications needing to keep the UI responsive while reading or writing large files.
- Import/export tasks that can split into chunks and process concurrently.
- Pipelines that decode, validate, or process data while the next I/O request is pending.

For instance, a service can read a file header to locate an index, then issue read requests for different data regions. While those requests are in flight, the service can validate metadata or serve other independent requests.

However, performance gains must be measured in the real environment. If a disk is already saturated, issuing more concurrent requests may only increase queueing, head movement, or cache contention. On SSD/NVMe drives, concurrency can help more, yet load still needs bounding.

## 9. When Should Asynchronous Access Be Avoided?

Asynchronous access is not the default choice for every file.

Cases where it is usually unnecessary:

- Reading a small config file at startup.
- Writing a small report inside a background task that already has its own thread.
- Sequential work where each step strictly depends on the previous step.
- Simple command-line tools that do not serve other requests during I/O.
- Tasks where callback, executor, and state-management overhead outweighs wait-time savings.

If a small file is read once and processed immediately, **Files.readString** or **Files.readAllBytes** is usually easier to maintain. If positional access is needed without asynchronous execution, **FileChannel.read(buffer, position)** offers a simpler synchronous model.

Choose asynchronous access because of responsiveness requirements or many concurrent pending I/Os, not merely because the API is newer.

## 10. Asynchronous Does Not Mean Parallel or Strictly Non-Blocking

Three concepts must be separated:

- **Asynchronous:** an operation is submitted and its result is reported later.
- **Parallel:** multiple operations genuinely execute simultaneously across processing or device resources.
- **Non-blocking:** the calling thread does not wait for the operation to finish.

An API can be asynchronous while the provider still uses a thread pool running synchronous operations underneath. An API can also accept many pending operations while the storage device handles only a fraction of them at once.

Therefore, never infer from using **AsynchronousFileChannel** that:

- Every operation is executed directly by hardware.
- Completion time is guaranteed to be shorter than synchronous operations.
- Every storage device or filesystem offers the same parallelism.
- No thread ever blocks during execution.
- Increasing operation count always increases throughput.

Measure latency, throughput, CPU, thread count, queue depth, and device utilization on the target deployment system.

## 11. Concurrent Access to the Same File

**AsynchronousFileChannel** allows multiple in-flight operations, yet the application must still design data-region ownership.

Concurrent reads of non-overlapping regions are generally straightforward to coordinate. Concurrent writes to non-overlapping regions can also work if the file format and metadata are designed for it.

Exercise special care in these cases:

- Two writers writing to the same offset.
- One writer modifying a header while a reader reads an index.
- A multi-step record update where a reader reads mid-update.
- One process truncating the file while another reads or writes.
- Two independent processes not using the same locking convention.

Positional access does not automatically create transactions. If a record spans multiple fields or byte regions, readers can observe intermediate state if writers update in place. Use temporary files with atomic replacement, versioning, or checksums alongside proper locking.

When multiple processes share access, **FileLock** can help coordinate provided all processes obey the protocol. Locking is cooperative and filesystem-dependent; do not treat it as mandatory enforcement against uncooperative writers.

## 12. ByteBuffer Lifecycle

A buffer passed to an asynchronous operation must remain untouched until that operation finishes. Do not clear, overwrite, read, or reuse the buffer while the provider is still using it.

For read buffers:

1. Create a buffer ready to receive data.
2. Submit the read operation.
3. Wait for the callback or Future to signal completion.
4. Call **flip()** to switch to reading mode.
5. Process the actual bytes received.
6. Call **clear()** before reusing for a new read, if appropriate.

For write buffers:

1. Put data into the buffer.
2. Call **flip()** to prepare the byte range to send.
3. Submit the write operation.
4. Wait for completion.
5. If bytes remain in the buffer, submit the rest at the updated offset.
6. Reuse the buffer only once no operation references it.

If a callback processes a buffer after it was reused for another request, data can be mixed or altered unexpectedly.

## 13. Errors, Cancellation, and Closing Channels

With asynchronous APIs, errors can surface after the submission method returns. Handle both submission errors and completion errors.

With **Future**, handle:

- **ExecutionException** to extract the I/O failure cause.
- **InterruptedException** when the waiting thread is interrupted.
- **CancellationException** when the operation is canceled.
- **TimeoutException** when performing a timed wait.

With **CompletionHandler**, implement both **completed** and **failed**. Never swallow errors inside callbacks, or callers may falsely assume the operation succeeded.

Canceling a Future is not a rollback. If a write already transferred some bytes before cancellation, the file may contain partial new data. After cancellation or failure, assess record state before retrying.

Do not close a channel while operations are still pending if the application needs their results. Closing the channel can cause pending operations to fail or cancel depending on provider behavior. Track pending operations and close only once work is complete or when shutdown policy explicitly decides to cancel them.

## 14. Asynchronous Does Not Guarantee Durability

A **completed** callback or a completed Future indicates the I/O operation finished per the API contract. It does not automatically mean data has been synchronized to stable storage.

If durability is required:

1. Submit all necessary write requests.
2. Wait for all write operations to complete successfully.
3. Verify no buffers remain in use by the provider.
4. Call **AsynchronousFileChannel.force(true)** to request syncing file contents and metadata.
5. Close the channel after mandatory operations finish.
6. Acknowledge record persistence only according to the guarantees supported by the deployment system.

Despite the channel's asynchronous name, **force(boolean)** is a synchronous operation and may block the calling thread. To keep I/O callbacks short, dispatch the force step to a background management executor after all writes complete.

Syncing file contents also does not automatically sync directory metadata after creation or renaming. When strict power-loss recovery is required, design a temporary-file and rename workflow, test on real filesystems, and evaluate platform-specific mechanisms.

## 15. Coordinating Multiple Operations

When submitting multiple independent reads, the application needs to know when all finish so it can close the channel or advance to the next step. Use **CountDownLatch**, **CompletableFuture**, or a counter protected by proper synchronization.

Conceptual example:

~~~text
Submit read request A -----> Complete A ----\
                                            \
Submit read request B -----> Complete B ------> All ready -> Proceed
                                            /
Submit read request C -----> Complete C ----/
~~~

Do not update an ordinary counter variable from multiple callbacks without synchronization. Callbacks may run on different threads. Use an atomic counter, lock, or thread-safe coordinator.

If operations depend on one another, build explicit completion chains. For example, read data regions only after reading and validating the header. Never submit all operations together if offsets or region sizes depend on an earlier result.

Also cap concurrent in-flight operations. A large file can split into thousands of blocks, yet submitting them all at once consumes excessive buffers, callbacks, and queue entries. Use a bounded window—allowing only a fixed number of pending blocks and submitting the next block as one completes.

## 16. Testing and Benchmarking

Never choose asynchronous I/O based on guesswork. Measure the same workload using synchronous and asynchronous APIs on the storage device and filesystem the application will use.

| Test Group | Scenario | What to Verify |
|---|---|---|
| Single region read | Read a block at a fixed offset | Byte count, contents, and EOF match |
| Partial read | Read a record larger than one buffer block | Continuation reads follow exact offsets without dropping bytes |
| Partial write | Write a large buffer at a specific offset | Offset advances by bytes written, final content is accurate |
| Multiple independent regions | Submit multiple non-overlapping read requests | Each result matches its region |
| Overlapping writes | Two writers target the same byte range | Application enforces locks or rejects conflict |
| Cancellation | Cancel while I/O is pending | Buffer state and potential partial writes are accounted for |
| Channel close | Close while requests remain pending | Failures or cancellations handled; no false success acknowledgment |
| Executor overload | Raise request rate beyond pool capacity | Queue bounded and backpressure applied |
| Storage errors | Disk full, permission loss, or disconnected share | Callback/Future reports error and business state updates |
| Durability | Wait for writes to finish, then force and simulate crash | Recovery meets defined guarantees |
| Performance | Compare latency and throughput under representative load | Use async only when measurable benefits exist |

When benchmarking, record both average latency and high percentiles such as p95 or p99. High throughput with poor tail latency may be unsuitable for services requiring steady responsiveness.

Testing must include failure scenarios and abrupt termination. A single successful callback never proves an entire write workflow can recover after power loss.

## 17. Selection Criteria in File Storage Systems

Use these questions to decide:

- Are there many independent I/O requests pending simultaneously?
- Must the calling thread continue serving other requests while I/O is pending?
- Can data be partitioned into independent byte regions?
- Does the application have proper management for executors, buffers, callbacks, and errors?
- Can pending operations be bounded with backpressure applied?
- Can unintended overlapping writes across writers be prevented?
- Are dedicated force calls, locks, versioning, checksums, and recovery workflows in place?
- Do benchmarks on the target filesystem prove a benefit?

If most answers are no, synchronous access is usually easier to maintain and sufficiently efficient. If the application has many independent I/Os and must keep serving threads responsive, **AsynchronousFileChannel** can be a fitting choice.

## 18. Principles to Maintain in Source Code

- Use **AsynchronousFileChannel** when there is a need to handle multiple pending I/O operations or keep calling threads responsive.
- Remember that channel reads and writes use explicit byte offsets.
- Never assume a single read or write processes the entire buffer.
- Continue operations at the updated offset based on actual completed bytes.
- Never reuse a ByteBuffer before its callback or Future signals completion.
- Keep callbacks brief and offload CPU-heavy work to a suitable executor.
- Manage executors according to service lifecycle; never shut down a shared pool from a component that does not own it.
- Bound pending operations and allocated buffers.
- Avoid overlapping writes without locking or data-partitioning protocols.
- Handle Future and CompletionHandler errors, cancellation, and channel closing thoroughly.
- Never treat operation completion as proof that data is durable.
- Wait for all required writes to finish before calling force(true).
- Benchmark on the real filesystem and workload before committing to asynchronous I/O.

Asynchronous file access has a clear role when an application needs responsiveness and coordination across many independent I/O requests. Its value lies in organizing wait time and concurrency; data correctness and durability must still be guaranteed through record formats, byte-range control, locking, file synchronization, and recovery procedures.
