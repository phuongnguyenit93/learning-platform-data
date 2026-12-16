# Choosing a Single Writer and a Write Request Queue

When multiple threads within the same application want to update a file concurrently, letting every thread open the file, move the file pointer, and write data on its own easily leads to contention. Two threads may compute the same offset, overwrite each other, or interleave the fields of two records. A simple way to organize this is to **designate a single writer thread** (*single writer*) and funnel requests from the remaining threads into a **write queue**.

In this model, producer threads only create immutable requests and submit them to the queue. A consumer/writer thread dequeues requests in order, serializes the data, writes to the file, and completes the result for each caller. Because only one thread owns the channel and write position, the application significantly reduces pointer synchronization and prevents multiple writers within the same JVM from mutating the same data region concurrently.

The single-writer model is especially well-suited for append-only logs, sequential record files, journals, or a local data store handling many small write requests. It does not by itself create transactions, does not replace inter-process locks, and does not make an in-RAM queue durable. The design must explicitly define queue bounds, backpressure behavior, success acknowledgment timing, error handling, and shutdown.

## Why Choose a Single Writer?

Suppose three threads concurrently write records to a `RandomAccessFile`. If each thread calls `seek(length)` in turn and then writes a header and payload, an execution schedule like the following can occur:

```text
Thread A: read length = 100
Thread B: read length = 100
Thread A: seek(100), write header A
Thread B: seek(100), write header B
Thread A: write payload A
Thread B: write payload B
```

The two records can overwrite the same byte region. If the threads share a single file pointer, a `seek()` call by one thread can also move the position another thread is about to read from or write to. Putting `synchronized` around each individual statement is still insufficient; the entire sequence of computing the offset, writing the header, writing the payload, and updating state must be coordinated as a single unit.

A single writer centralizes coordination in one place:

```text
Producer A ----+
Producer B ----+       bounded queue       single writer
Producer C ----+  ---------------------->  1. take request
                                          2. assign sequence/offset
                                          3. write frame
                                          4. force per policy
                                          5. complete result
```

Producers do not interact directly with `FileChannel`, `RandomAccessFile`, or file pointers. The writer is the sole owner of write state within the process.

### Benefits

- **Serialized updates:** only one thread decides offsets and write ordering.
- **Fewer locks:** producers only need to coordinate on enqueue; they do not hold locks during disk writes.
- **Simpler state management:** the writer can own sequence numbers, the file channel, checksums, journals, and batches.
- **Easier write batching:** multiple requests can be written consecutively and forced once under a group commit policy.
- **Easier testing:** there is one primary write execution path to verify ordering, errors, and recovery.

### Limitations

- **Throughput bounded by one writer:** if the sustained request rate exceeds the sustained write rate, the queue will fill up.
- **Queue wait latency:** a request must wait behind preceding requests.
- **Centralized failure point:** when the writer encounters an I/O error, pending requests must be completed with an error or transitioned into recovery.
- **Serialized only within an instance:** two writer instances or two different processes can still write to the file concurrently without a shared coordination protocol.
- **In-RAM queue is not durable:** process termination can lose requests that were newly enqueued but not yet committed.

## Distinguishing Producer, Queue, and Writer

A clean design separates three roles:

| Component | Responsibilities | What it must not do |
|---|---|---|
| Producer | Validate input, create request ID, serialize or prepare immutable payload, submit request | Open the file directly and write to the same file |
| Write queue | Hold pending requests, enforce capacity limits and admission order | Grow unboundedly or silently drop requests |
| Single writer | Take requests, assign sequence/offset, write frame, force/commit, complete future | Share the write pointer with producers |

A `WriteRequest` should contain everything the writer needs to process it independently: a request ID, an already serialized payload or immutable object, write options, and a result completion handle. If the payload is a `byte[]`, copy the array upon receiving the request or define clear ownership so the producer cannot mutate the bytes after enqueuing.

Do not put a shared mutable object into the queue and let the producer keep modifying it. The writer could read the payload in a different state than what the caller observed when submitting the request. Serializing before enqueue or making an immutable copy keeps ownership boundaries clear.

## Choosing a Queue Data Structure

For one writer and multiple producers, data structures in `java.util.concurrent` are typically appropriate:

| Structure | Characteristics | When to consider |
|---|---|---|
| `ArrayBlockingQueue` | Fixed-capacity FIFO queue backed by a circular array | Simple choice when bounding request count and memory |
| `LinkedBlockingQueue` | Linked queue; supports capacity, though nodes add allocations | When wanting a linked structure or larger capacity; always set an explicit capacity |
| `SynchronousQueue` | Holds no elements; producer must hand off directly to consumer | When buffering is undesired and callers can wait for the writer to receive immediately |
| `PriorityBlockingQueue` | Orders by priority, unbounded by default | Only when priority matters more than FIFO and a separate bounding mechanism exists |

For file storage, `ArrayBlockingQueue` is usually a predictable starting point: fixed maximum element count, no per-request node allocation, and clear behavior when full. `LinkedBlockingQueue` defaults to a very large capacity if no bound is passed; never leave a queue practically unbounded simply because the default constructor is convenient.

`PriorityBlockingQueue` is unsuitable if commit order must match request admission order. It can starve low-priority requests when high-priority requests arrive continuously. If business logic requires ordering per key or partition, design explicit ordering rules rather than putting arbitrary priorities into the queue.

### Why Must the Queue Be Bounded?

If producers submit faster than the writer writes over an extended period, the queue grows continuously. With large payloads, each request can retain many bytes on the heap. An unbounded queue can lead to GC pressure, `OutOfMemoryError`, unbounded latency growth, and eventually render the entire process unable to serve requests.

Bounding the queue turns overload into a manageable state: producers must wait, receive a rejection error, or retry according to policy. This is **backpressure**.

## Choosing a Backpressure Policy

There are three common ways to respond when the queue is full:

### Block the Producer

`queue.put(request)` waits until the writer drains elements and space opens up. This creates natural backpressure, though it can hold request threads for a long time. Do not call `put()` from an event loop or a request-handling thread with strict latency budgets if waiting could stall the entire system.

### Reject Immediately

`queue.offer(request)` returns `false` if the queue is full. The API can return `RejectedExecutionException`, HTTP 429/503, or a retryable status depending on the application layer. This allows the caller to decide whether to retry, shed load, or report a clear error.

### Wait with a Timeout

`queue.offer(request, timeout, unit)` waits up to a bounded duration. If the timeout expires and the queue is still full, reject the request. This balances brief waiting with latency protection, though `InterruptedException` must be handled and the timeout must be specified in the API contract.

Never silently drop requests when the queue is full. If the data is a business request, the caller must know the request was not accepted. If the system must accept requests even when the process is about to stop, a durable ingress queue or message broker is needed; an in-RAM queue is not enough.

## Estimating Capacity

Capacity should not be chosen by guesswork. Consider:

- Average and maximum payload sizes.
- Number of concurrent producers.
- Arrival rate during bursts.
- Sustained write throughput of the writer.
- Maximum latency acceptable to callers.
- How many bytes the queue is allowed to retain on the heap.

If a queue holds `C` items with an average payload of `S` bytes, payload data alone occupies roughly `C × S` bytes, not counting object headers, futures, request IDs, buffers, and queue overhead. With variable-length payloads, bounding item count does not strictly bound byte count. You may need an additional pending-byte counter or a weighted semaphore based on payload weight.

A large queue can absorb short bursts, but it cannot fix a writer that is persistently slower than producers. If the average arrival rate is \(\lambda\) requests/second and the processing rate is \(\mu\), when \(\lambda > \mu\) over time, any finite capacity will eventually fill up. You must shed load, speed up the writer, batch commits, or partition data across multiple independent per-partition writers.

## Defining Write Ordering

A FIFO `BlockingQueue` preserves the order in which items enter the queue. When multiple producers call `offer()`/`put()` concurrently, queue order is the actual enqueue order, not necessarily the chronological order in which business logic created requests on different threads.

If business logic needs ordering per account, customer, or aggregate, ordering must be defined at the business boundary. A common approach is for the writer to assign `sequence` when dequeuing a request. The sequence reflects the order processed by the writer and can be recorded in the frame so recovery can determine commit order.

Do not assign sequence numbers with an `AtomicLong` on the producer side and assume it stays aligned with queue order. One producer can grab a sequence first and get paused, while another producer enqueues first. If the sequence must match write order, assign it in the writer right before writing.

For multiple data types, you can use one writer per file or per partition. Ordering is then guaranteed only within a partition; there is no global order across writers without additional coordination.

## Example Implementation of a Single Writer with a Bounded Queue

The following example uses an `ArrayBlockingQueue`, a single writer thread, and `CompletableFuture` so callers receive results after the frame has been appended and `force(true)` completes. The request ID is written alongside the frame so it can be looked up when a caller times out and retries. The code uses Java 17 or later for `record`.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.zip.CRC32;

public final class SingleFileWriter implements AutoCloseable {
    private static final Object STOP = new Object();
    private static final int MAX_ID_BYTES = 256;
    private static final int MAX_PAYLOAD_BYTES = 1_000_000;

    public record WriteReceipt(
        String requestId,
        long offset,
        int frameLength,
        long sequence
    ) {}

    private static final class WriteRequest {
        final String requestId;
        final byte[] payload;
        final CompletableFuture<WriteReceipt> result = new CompletableFuture<>();

        WriteRequest(String requestId, byte[] payload) {
            this.requestId = requestId;
            this.payload = payload.clone();
        }
    }

    private final BlockingQueue<Object> queue;
    private final FileChannel channel;
    private final Thread writerThread;
    private final Object admissionGate = new Object();
    private boolean accepting = true;
    private boolean stopRequested;
    private volatile Throwable writerFailure;
    private long nextSequence;

    public SingleFileWriter(Path file, int capacity) throws IOException {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be greater than 0");
        }

        Path absolute = file.toAbsolutePath();
        Path parent = absolute.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        this.channel = FileChannel.open(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE
        );
        this.channel.position(this.channel.size());
        this.queue = new ArrayBlockingQueue<>(capacity);
        this.writerThread = new Thread(this::runWriter, "single-file-writer");
        this.writerThread.start();
    }

    public CompletableFuture<WriteReceipt> submit(
            String requestId, byte[] payload) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId must not be blank");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload is null or too large");
        }
        if (requestId.getBytes(StandardCharsets.UTF_8).length > MAX_ID_BYTES) {
            throw new IllegalArgumentException("requestId is too long");
        }

        WriteRequest request = new WriteRequest(requestId, payload);
        synchronized (admissionGate) {
            if (!accepting) {
                throw new RejectedExecutionException("writer is closing");
            }
            if (!queue.offer(request)) {
                throw new RejectedExecutionException("write queue is full");
            }
        }
        return request.result;
    }

    private void runWriter() {
        Throwable failure = null;
        try {
            while (true) {
                Object item = queue.take();
                if (item == STOP) {
                    break;
                }

                WriteRequest request = (WriteRequest) item;
                try {
                    WriteReceipt receipt = appendAndForce(request);
                    request.result.complete(receipt);
                } catch (IOException | RuntimeException e) {
                    request.result.completeExceptionally(e);
                    failure = e;
                    break;
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            failure = e;
        } finally {
            if (failure != null) {
                failQueued(failure);
            }
            try {
                channel.close();
            } catch (IOException closeFailure) {
                if (failure == null) {
                    failure = closeFailure;
                } else {
                    failure.addSuppressed(closeFailure);
                }
            }
            writerFailure = failure;
        }
    }

    private WriteReceipt appendAndForce(WriteRequest request)
            throws IOException {
        byte[] id = request.requestId.getBytes(StandardCharsets.UTF_8);
        long sequence = Math.addExact(nextSequence, 1L);
        byte[] sequenceBytes = ByteBuffer.allocate(Long.BYTES)
            .order(ByteOrder.BIG_ENDIAN)
            .putLong(sequence)
            .array();
        CRC32 crc = new CRC32();
        crc.update(sequenceBytes);
        crc.update(id);
        crc.update(request.payload);

        int frameLength = Long.BYTES + Integer.BYTES + id.length
            + Integer.BYTES + request.payload.length + Integer.BYTES;
        ByteBuffer frame = ByteBuffer.allocate(frameLength)
            .order(ByteOrder.BIG_ENDIAN);
        frame.putLong(sequence);
        frame.putInt(id.length).put(id);
        frame.putInt(request.payload.length).put(request.payload);
        frame.putInt((int) crc.getValue());
        frame.flip();

        long offset = channel.size();
        channel.position(offset);
        while (frame.hasRemaining()) {
            channel.write(frame);
        }
        channel.force(true);
        nextSequence = sequence;
        return new WriteReceipt(
            request.requestId, offset, frameLength, sequence);
    }

    private void failQueued(Throwable failure) {
        Object item;
        while ((item = queue.poll()) != null) {
            if (item instanceof WriteRequest request) {
                request.result.completeExceptionally(failure);
            }
        }
    }

    @Override
    public void close() throws IOException {
        boolean enqueueStop;
        synchronized (admissionGate) {
            accepting = false;
            enqueueStop = !stopRequested;
            stopRequested = true;
        }

        boolean interrupted = false;
        if (enqueueStop) {
            while (true) {
                try {
                    queue.put(STOP);
                    break;
                } catch (InterruptedException e) {
                    interrupted = true;
                }
            }
        }

        while (writerThread.isAlive()) {
            try {
                writerThread.join();
            } catch (InterruptedException e) {
                interrupted = true;
            }
        }

        if (interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while waiting for writer to stop");
        }
        if (writerFailure != null) {
            throw new IOException("Writer stopped due to error", writerFailure);
        }
    }
}
```

The example demonstrates key design decisions: bounded queue capacity, producers not writing directly, cloned payload, admission and shutdown sharing the same gate, sequential appends by the writer, and future completion only after `force`. When the queue is full, the request is rejected immediately; callers must not interpret a rejected request as saved.

This is an illustrative skeleton to explain the model, not a complete storage engine. In production code, you must add a reader/recovery step to reconstruct `nextSequence` from valid frames before accepting new requests, check the trailing frame, handle duplicate request IDs, cap total pending bytes, define a retry policy, and monitor writer errors. The sequence is recorded in the frame alongside the checksum so recovery can determine order after a restart; do not reset the sequence to 0 when continuing to append to an existing log.

The example assumes a single `SingleFileWriter` is the sole writer to the file throughout its lifetime. If another process can also write to the same file, this queue cannot coordinate that process. Delegate writing to a single service or add `FileLock` with an inter-process protocol; when multiple processes are involved, reading/issuing sequences, computing offsets, appending, and forcing must lie inside the same locked region. `FileLock` only coordinates compliant processes; overlapping locked regions within the same JVM can throw `OverlappingFileLockException`, so do not create multiple writer instances for the same file within a single process either.

If `channel.write()` or `force()` fails, a partial frame may have been written. The current request's future completes exceptionally and the writer stops; remaining requests in the queue are also failed. Callers must treat the outcome of a request that failed during write/force as **indeterminate**, because the frame might already exist partially or might even have been persisted before the error was observed. The request ID in the frame allows recovery to check whether the operation committed.

## Do Not Unthinkingly Use an Unbounded Queue

`Executors.newSingleThreadExecutor()` creates an executor with one worker thread, yet its default task queue is effectively unbounded. When the writer is slower than producers, `Runnable` instances and payloads can accumulate until the heap is exhausted. If using `ThreadPoolExecutor`, configure a bounded queue and an explicit rejection policy:

```java
ThreadPoolExecutor writer = new ThreadPoolExecutor(
    1,
    1,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy()
);
```

`AbortPolicy` throws `RejectedExecutionException` when the queue is full. Do not use `DiscardPolicy` or `DiscardOldestPolicy` for critical data-persistence requests unless losing requests is permitted by business requirements. `CallerRunsPolicy` can apply backpressure by having the submitting thread run the task itself, but then producers can execute I/O directly and break the single-writer invariant; only use it if the task does not touch the file or the design explicitly permits it.

When using an executor, ensure all write tasks go through the same executor and no direct bypass write paths exist. `shutdown()` stops accepting new tasks while still processing already accepted ones; `shutdownNow()` attempts to interrupt tasks and returns unstarted tasks, making it unsuitable if you want to drain the queue gracefully without a procedure to handle canceled results.

## When Should Success Be Acknowledged?

A queue introduces multiple state milestones that must be distinguished:

| Milestone | Meaning | What can the caller conclude? |
|---|---|---|
| Before enqueue | Request has not been accepted by the writer | No save commitment yet |
| Enqueue succeeded | Request is in the in-RAM queue | Accepted for processing, but may be lost on process crash |
| Writer dequeued request | Request is being processed | Bytes may not have been written yet |
| `write()` completed | Frame has been written to the channel | Data may not be durable across power loss yet |
| `force(true)` completed | Synchronization of file content and metadata requested | Can ACK durable per the defined contract, subject to platform limits |
| Future completed | Caller receives receipt | Meaningful only per the milestone at which the writer completes the future |

If the future is completed right after `queue.offer()`, it only confirms `ACCEPTED`. If the future is completed after `force(true)`, it can represent `DURABLE` per policy. Do not call both cases "write succeeded" if the caller cannot distinguish them.

For a system that must survive power loss, the writer can append the frame, call `force(true)`, and then complete the future. With group commit, the writer can write multiple frames and call `force` once; only after `force` succeeds are the futures in the batch completed. If `force` fails, none of the futures in the batch are reported as durable.

## Group Commit and Batching

A single writer can batch multiple requests before forcing:

```text
Queue: [A] [B] [C] [D]
          |
          v
Writer: append A -> append B -> append C -> append D
          |
          v
       force(true)
          |
          v
       complete A, B, C, D as DURABLE
```

Group commit reduces `force` calls per record and typically increases throughput. In return, the first request in the batch has to wait longer for the batch to fill or time out. You must specify:

- Maximum number of requests in a batch.
- Maximum total bytes in a batch.
- Maximum wait time before forcing.
- Sequence order and byte position of each frame.
- Behavior when a frame is invalid or a write fails mid-batch.
- Completing futures only after the batch's `force` succeeds.

Do not batch indefinitely. A malformed or overly large payload should not make the writer hold all other requests indefinitely. Payload and batch byte limits keep memory and latency under control.

## Handling Writer Errors

Because the writer is a single thread, an I/O error can affect all pending requests. Errors should be classified:

- **Request error:** invalid input data, oversized payload, or serialization failure. Can reject the individual request while keeping the writer alive.
- **Transient I/O error:** disk full, device busy, or access error. Must decide whether the writer can retry safely or must stop.
- **Structural error:** invalid frame or inconsistent file state. Stop writing to avoid corrupting more data.
- **Force error:** durability outcome may be indeterminate. Do not ACK durable; recovery must inspect request IDs and frames.
- **Channel close error:** report shutdown failure and do not claim the writer stopped cleanly if resources were not closed as expected.

Do not catch `IOException` and unconditionally keep writing the next request. If an error occurs mid-frame, the writer may be left at an improper offset. You must determine whether recovery can truncate the incomplete tail, append a marker, or reopen the file after recovery.

Futures of pending requests must always be completed: either successfully per contract, or exceptionally. If the writer dies while futures remain pending indefinitely, callers can hang forever and cannot retry in a controlled manner.

## Proper Shutdown Ordering

When the application shuts down, do not close the channel while the queue still holds unprocessed requests. A graceful shutdown sequence typically looks like this:

1. Stop accepting new requests.
2. Enqueue a stop sentinel after all already-accepted requests.
3. The writer processes all requests preceding the stop sentinel.
4. The writer forces according to policy and completes remaining futures.
5. The writer closes the channel.
6. The managing thread waits for the writer to finish and checks for shutdown errors.

The stop sentinel must be placed into the queue after admission is closed. If a producer can still enqueue after the sentinel, the writer might stop before processing an accepted request. Therefore, closing admission and enqueuing requests must be coordinated under the same gate or state protocol.

Do not use `Thread.stop()` or arbitrarily interrupt the writer mid-write. `interrupt()` can cause the channel to close due to interruption and leave a partial frame. If an emergency stop is needed, treat the in-flight request as indeterminate and run recovery before resuming writes.

## An In-RAM Queue Is Not a Durable Queue

An enqueued request can still be lost if the process crashes before the writer writes it. Therefore, `ACCEPTED` only means the request has been received into process memory.

If callers require a guarantee that every accepted request survives a crash, requests must be persisted to a durable inbox before acknowledging—for example:

- Writing the request to a journal/append-only log and forcing before returning durable `ACCEPTED`.
- Using a message broker with persistent messages and appropriate acknowledgements.
- Storing pending state in a database or another durable store.

On restart, the system reads the durable inbox, finds uncommitted requests, and re-submits them to the writer queue. The request ID helps avoid duplicate execution if a crash occurs after commit but before marking the inbox entry complete.

## Idempotency and Retries

A caller may time out while the writer is still processing. A retry without an identifier can create a duplicate record. Use a stable `requestId` for a logical operation and record that ID in the frame or journal.

When receiving a request:

1. Check whether the request ID has already committed.
2. If already committed, return the previous receipt.
3. If not committed, enqueue the request.
4. The writer records the request ID alongside the payload and forces per contract.
5. After restart, recovery rebuilds the set of committed request IDs from the log.

In-RAM duplicate checking only accelerates lookups. The source of truth must reside in durable data or a rebuildable index. Checking the request ID and enqueuing must also be coordinated so two producers submitting the same ID concurrently do not create two records. You can use a pending-state map under a lock, removing or updating it once the future completes.

## One Writer per File or Multiple Sharded Writers?

A single writer gives clear ordering but has a throughput ceiling. When one writer cannot keep up with load, data can be partitioned across multiple independent files or shards, assigning each shard its own writer:

```text
hash(key) -> shard 0 -> writer 0 -> file-0.log
          -> shard 1 -> writer 1 -> file-1.log
          -> shard 2 -> writer 2 -> file-2.log
          -> shard 3 -> writer 3 -> file-3.log
```

Each shard has its own queue and writer. Requests with the same key always route to the same shard to preserve ordering for that entity. This increases parallelism but drops global ordering across shards. If a transaction updates multiple shards, a separate commit protocol is needed; successful `force` calls by individual writers do not constitute a shared transaction.

Add writers only when data can be partitioned independently. If all requests update the same file and the same index region, adding threads increases contention rather than throughput.

## Single Writer Within One JVM vs. Multiple Processes

An in-JVM queue only coordinates threads sharing that instance. If two Java processes open the same file, each process may have its own single writer; the two writers will still compete over the same file.

When multi-process access is required, one of these designs is needed:

- A single service process owns the file; other processes send requests over IPC or network.
- Use `FileLock` with a unified protocol across all cooperating writers.
- Partition data into files/shards with clear ownership, where each shard has only one writer process.
- Move to a database if multiple writers, transactions, and complex queries are needed.

`FileLock` does not replace an in-JVM queue: it coordinates processes at the filesystem level and may not provide fair ordering among processes. Within one JVM, overlapping locked regions can trigger `OverlappingFileLockException`; an in-process locking mechanism or a single writer instance is still required.

## Monitoring the Write Queue

A single-writer system needs observability over both the queue and the writer. Useful metrics:

- Current queue depth and capacity.
- Queue-full rate and number of rejected requests.
- Wait time from enqueue until the writer begins processing.
- Separate serialization, write, and force durations.
- Request and byte throughput per second.
- Average, p95, and max payload sizes.
- Pending request count and longest pending duration.
- Counts of I/O errors, force errors, writer restarts, and requests requiring recovery.
- Records per group commit when batching is enabled.

If the queue is frequently near full, find the root cause: producer spikes, slow writer forces, overloaded storage device, large payloads, or external locks. Increasing capacity only absorbs bursts longer; it does not fix sustained throughput shortfalls.

## Correctness and Stress Testing

Tests should cover:

1. Multiple producers concurrently enqueue thousands of requests; verify each request is written exactly once.
2. Each frame contains a request ID and checksum; read back the log to verify no interleaved bytes or missing frames.
3. Full queue; verify requests are rejected or producers are blocked per policy without silent drops.
4. Producer mutates byte array after enqueue; verify the writer still writes the copy of the payload it received.
5. Writer fails mid-frame; verify the current future and all pending futures are completed with the appropriate error state.
6. Force fails or response is lost; verify caller retry with the same request ID does not produce a duplicate record.
7. Shutdown while the queue still has items; verify all accepted requests are drained or failed without hanging.
8. Multiple writer instances open the same file; verify the application rejects misconfiguration or coordinates locking properly.
9. Abrupt process stop followed by restart; verify recovery finds complete frames and handles incomplete tails.
10. Push load beyond writer throughput; measure queue depth, rejection rate, latency, and memory.

Do not check only that submitted requests equal successful futures. Distinguish requests rejected before enqueue, requests accepted but uncommitted, requests committed where the caller lost the response, and durable requests. These are distinct states.

## Decision Checklist

Before implementing, answer:

1. **Which file needs a single writer?** One log file, one snapshot, or one file per partition?
2. **In what form do producers submit payloads?** Immutable bytes, serialized records, or objects for the writer to serialize?
3. **What bounds the queue?** Request count, total bytes, or both?
4. **What happens when the queue is full?** Block, reject immediately, or wait with a timeout?
5. **What ordering must be guaranteed?** Enqueue FIFO, writer-assigned sequence, or per-aggregate-key order?
6. **When does the future complete?** After enqueue, write, force, or publish/commit?
7. **What if the writer fails?** Fail pending requests, retry safely, or stop for recovery?
8. **How does shutdown drain?** Close admission first, insert sentinel after accepted requests, and wait for writer termination.
9. **Are there writers outside the JVM?** If so, process ownership, `FileLock`, or shard ownership is needed.
10. **When to scale?** Monitor queue and throughput; split writers only when data can be partitioned independently.

## Conclusion

A single writer lets multiple producers update the same file in order, avoiding pointer contention and centralizing commit logic. The queue must be bounded with an explicit backpressure policy; requests should be immutable, carry an ID for idempotent retries, and be acknowledged strictly at the `ACCEPTED`, `WRITTEN`, or `DURABLE` milestone. The writer must handle errors for both the active request and pending requests, drain the queue in order on shutdown, and coordinate separately if multiple processes are involved. When load exceeds one writer's capacity, scale to multiple writers only after partitioning data into independent shards with well-defined ordering and commit rules.
