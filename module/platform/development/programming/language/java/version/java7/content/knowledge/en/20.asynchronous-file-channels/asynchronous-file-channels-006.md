# Asynchronous File Channels in Java: Organizing Multiple Independent Operations and Controlling Buffers

## 1. Lesson Objectives

Suppose a program processes a large data file consisting of multiple independent blocks: reading segments at different positions to compute results, or writing four output segments into designated regions of the same file. Using `AsynchronousFileChannel`, the program can **initiate multiple I/O operations without waiting for each operation to finish before submitting the next**.

However, "asynchronous" does not mean "submit as many operations concurrently as you like". Three sets of concerns determine correctness:

1. **Clear I/O positions:** every `read`/`write` specifies a concrete file offset. Independent operations must not write over one another without coordination.
2. **`ByteBuffer` ownership:** a buffer is the data source/destination of one asynchronous request. While I/O is pending, do not modify, `clear`, `flip`, change `position/limit`, or reuse that buffer's memory for another task.
3. **Managing *in-flight* task count and lifecycle:** enforce resource bounds, receive completions/failures, handle partial reads/writes, EOF, timeouts, cancellation, and close the channel only once tasks requiring completion have been handled.

The focus is **`java.nio.channels.AsynchronousFileChannel`**, the NIO.2 API introduced in Java 7 and **still applicable in Java 17+**. The complete example uses Java 17+ for `record`, `Set.of`, and modern utilities. Outdated/legacy techniques are not used as primary guidance.

### 1.1. Illustrative problem

The source file contains 20 ASCII bytes:

```text
Offset:  0    4    8    12   16
         |    |    |     |    |
Data:    ABCD EFGH IJKL MNOP QRST
```

Independent read operations:

| Task | File Offset | ByteBuffer Capacity | Expected Result |
| --- | ---: | ---: | --- |
| R0 | 0 | 4 | `ABCD` |
| R1 | 4 | 4 | `EFGH` |
| R2 | 8 | 4 | `IJKL` |
| R3 | 12 | 4 | `MNOP` |
| R4 | 16 | 4 | `QRST` |

In the write phase, four tasks populate the target file:

```text
Offset:  0    4    8    12
Data:    WXYZ 1234 mnop QRST
Result:  WXYZ1234mnopQRST
```

Crucial point: **completion order does not necessarily match submission order**. We restore logical order via offsets and task metadata, not by relying on which thread finishes first.

## 2. `AsynchronousFileChannel` Operates by Explicit File Position

### 2.1. Opening an asynchronous channel

```java
Path source = Path.of("source.bin");

try (AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(
                source,
                Set.of(StandardOpenOption.READ),
                executor)) {

    // Submit read requests at different positions.
}
```

This is an **illustrative in-method snippet**, with `executor` being an already-created `ExecutorService`, requiring imports `java.nio.channels.AsynchronousFileChannel`, `java.nio.file.*`, `java.util.Set`.

The `open(Path, Set<? extends OpenOption>, ExecutorService, FileAttribute<?>...)` overload accepts open options and an executor used according to the asynchronous file channel implementation. The `executor` parameter can be `null` for the provider's default thread pool, though in this lesson we supply a clearly bounded pool.

A read-only channel typically uses `READ`; a write-only channel uses `WRITE` with `CREATE_NEW` or `CREATE` per contract. Do not assume write permission when the channel was opened only with `READ`.

### 2.2. Two read/write API styles

Methods returning `Future<Integer>`:

```java
Future<Integer> pendingRead = channel.read(dst, 0L);
Future<Integer> pendingWrite = channel.write(src, 4096L);
```

Methods using `CompletionHandler`:

```java
channel.read(dst, 0L, request, handler);
channel.write(src, 4096L, request, handler);
```

This is illustrative code: `dst`/`src` are `ByteBuffer`s, `request` is the attachment, and `handler` has matching generic types for result and attachment.

Both styles work with a **file `position` in bytes** as a `long` argument. `AsynchronousFileChannel` **has no shared file cursor that auto-advances like some usages of `FileChannel.position()`**. Each request explicitly states which offset to start at. This is the foundation for issuing multiple independent requests.

### 2.3. File offset differs from buffer position

Do not confuse:

- **`filePosition`:** starting position for read/write in the file, in bytes from the start of the file.
- **`buffer.position()`:** number of bytes placed into / taken from the `ByteBuffer` per its current state.
- **`buffer.limit()`:** read/write boundary of the buffer.
- **`buffer.capacity()`:** allocated capacity of the buffer, usually fixed.

Example:

```java
ByteBuffer dst = ByteBuffer.allocate(4);
channel.read(dst, 12L);
```

This command requests reading from **file offset 12**, writing received data into the buffer starting at **current `dst.position()`**. If all 4 bytes are read, `dst.position()` advances to 4. For the file, this does not mean "the channel is now at offset 16" for other requests; the next read must specify a new offset.

## 3. What Does "Multiple Independent Operations" Mean?

### 3.1. Independence of byte ranges in the file

When four write requests target **non-overlapping** regions:

```text
write A: [0, 4)
write B: [4, 8)
write C: [8, 12)
write D: [12, 16)
```

the content of each region is determined by that region's task. Half-open intervals `[start, end)` help prevent off-by-one errors. You do not need to force writes to happen in R0 → R1 → R2 → R3 order if the application only requires the final file to contain the right data at the right positions.

**Caution:** If operations write to the **same byte range** or one operation reads concurrently from a region being written, do not assume deterministic ordering or results without dedicated synchronization/protocols. Using one `AsynchronousFileChannel` does not create transactions or write-order guarantees for overlapping requests.

### 3.2. Independence of `ByteBuffer` memory

Each request needs a buffer that will not be overwritten or mutated by another request while pending. Correct example:

```java
ByteBuffer first = ByteBuffer.allocate(4);
ByteBuffer second = ByteBuffer.allocate(4);

channel.read(first, 0L);
channel.read(second, 4L);
```

If pooling buffers for reuse, **return a buffer to the pool only after the associated operation has genuinely completed** and no callback is still using it.

Wrong:

```java
ByteBuffer shared = ByteBuffer.allocate(4096);

channel.read(shared, 0L);
shared.clear();              // Wrong: I/O may not be finished!
channel.read(shared, 4096L); // Wrong: two requests contend on same buffer.
```

Even when two file offsets do not overlap, **buffer offsets can collide**, corrupting contents and breaking `position/limit` state.

### 3.3. Independence of outcomes and errors

A read request on region A can succeed while a write request on region B fails. When using a `CompletableFuture` per task:

- One task yields a completion value.
- Another task yields an exception.
- The coordinating job can fail and clean up per policy.
- Do not mark the whole job successful simply because "all requests were submitted".

Similarly, `CompletionHandler.completed(...)` only reports **one I/O operation** completing; it does not mean the **entire logical block** has been read/written. Check byte count and remaining buffer space.

## 4. `ByteBuffer` Lifecycle Before, During, and After I/O

A `ByteBuffer` has four concepts:

- `capacity`: total allocated byte capacity.
- `position`: index of the next element to be read/written.
- `limit`: index of the first element not permitted to be read/written.
- `mark`: optional bookmark inside the buffer.

Freshly created via `ByteBuffer.allocate(4)`:

```text
position = 0, limit = 4, capacity = 4
        v
[ _ ][ _ ][ _ ][ _ ]
                    ^
                  limit
```

### 4.1. Reading from file into buffer

```java
ByteBuffer destination = ByteBuffer.allocate(4);
Future<Integer> f = channel.read(destination, 8L);

// On coordinator thread, wait for this request to complete.
int bytesRead = f.get();

// Only after completion do we read/flip the buffer.
destination.flip();
```

This is an illustrative example inside a method handling `ExecutionException`/`InterruptedException`, and `bytesRead` must be checked. `flip()` sets `limit` to the current `position` and resets `position=0` to switch from **writing data into the buffer** to **reading data out of the buffer**.

If `read` returns fewer bytes than requested, calling `flip()` immediately only exposes partial contents. To read a complete block, **continue reading** (or record EOF/partial) before flipping.

### 4.2. Writing buffer to file

```java
ByteBuffer sourceBuffer = ByteBuffer.wrap(
        "DATA".getBytes(StandardCharsets.US_ASCII));

Future<Integer> f = channel.write(sourceBuffer, 0L);
int bytesWritten = f.get();

// Only once completion is confirmed may the buffer be reused.
```

This is illustrative code. The buffer is already in read-ready state: `position=0, limit=4`. `write` consumes bytes from the buffer, advancing `position` by bytes written.

If the buffer was filled via `put(...)`:

```java
ByteBuffer sourceBuffer = ByteBuffer.allocate(4);
sourceBuffer.put(new byte[]{'D', 'A', 'T', 'A'});
sourceBuffer.flip(); // Switch to mode where channel reads out.
```

**Do not call `clear()` immediately after submitting an asynchronous write** just because the `write` method returned; the method may only have **initiated** the operation.

### 4.3. Roles of `clear()`, `flip()`, `rewind()`, `compact()`

| Method | State Transformation | When Used |
| --- | --- | --- |
| `flip()` | `limit=position`, `position=0` | Preparing to **read data just written into buffer** or send a `put`-filled buffer to file |
| `clear()` | `position=0`, `limit=capacity` | Preparing to write fresh data into the entire buffer |
| `rewind()` | `position=0`, keeps `limit` | Re-reading the current data region |
| `compact()` | Shifts unread data to front, puts position after remainder | Reusing buffer while preserving unconsumed data |

**None of the methods in this table zero-clear physical buffer bytes or wait for I/O to complete.** They mutate `position/limit` state, and `compact` also moves contents. Use them only when no asynchronous task owns the memory region being manipulated.

### 4.4. Are `duplicate()` and `slice()` truly independent?

`ByteBuffer.duplicate()` creates a view with its own `position/limit/mark`, yet **shares the same underlying byte region**. `slice()` likewise creates a view sharing contents over a subrange.

Example:

```java
ByteBuffer root = ByteBuffer.allocate(8);
ByteBuffer view = root.duplicate();

// Even though root and view have separate positions,
// they still share the underlying byte storage.
```

If one request writes into `root` and another writes into an **overlapping** part through `view`, a data race still exists. Slices may be used for **genuinely disjoint regions** under strict ownership contracts, but do not interpret `duplicate` as copying data.

To obtain a buffer with an **independent copy of bytes**, copy the contents into another allocated buffer.

### 4.5. Heap buffers vs direct buffers

`ByteBuffer.allocate(...)` creates a heap buffer, whereas `ByteBuffer.allocateDirect(...)` creates a direct buffer. Direct buffers can be advantageous with some I/O providers, yet:

- Not guaranteed to be faster across every workload.
- Allocation/reclamation cost of direct memory can be high.
- Many pending direct buffers can exhaust off-heap memory.
- Does not change the rule **never reuse a buffer before completion**.
- The provider may still perform internal staging/copying; zero-copy is not automatically promised.

Choose based on benchmarks, lifetimes, and memory budgets, not solely from the name "direct".

## 5. Partial Read/Write: Returned `Integer` Is Not a "Full Block" Promise

### 5.1. A single `read` can return fewer bytes than `remaining()`

`AsynchronousFileChannel.read(dst, offset)` returns `Future<Integer>`; the completion count is the bytes **actually read**. With room left in the buffer, the call can still return less than the desired count.

Specifically:

- `n > 0`: buffer received `n` bytes; `position` advanced by `n`.
- `n == -1`: EOF reached before reading any bytes for that operation.
- `n == 0`: can occur in certain situations; must not be treated as "block complete".
- `n < -1`: not a normal read result for this API.

If reading an exact 4 bytes from offset 8 is mandatory, loop:

```java
ByteBuffer dst = ByteBuffer.allocate(4);
long start = 8L;

while (dst.hasRemaining()) {
    Future<Integer> step = channel.read(
            dst, start + dst.position());

    int n = step.get();

    if (n < 0) {
        throw new EOFException("Not enough input bytes");
    }
    if (n == 0) {
        throw new IOException("Read made no progress");
    }
}

dst.flip();
```

This illustrative code assumes **initial buffer position 0** and requires importing `EOFException`, `ByteBuffer`. The policy of throwing on `n==0` suits demos wanting to avoid non-progressing loops; production may choose bounded retries/timeouts and cancellation instead of busy-looping.

**Key to computing the next position:** `start + dst.position()`, because `position` has advanced by total bytes received. Re-reading from `start` would duplicate bytes and corrupt block assembly.

### 5.2. A single `write` can also write less than the full buffer

```java
ByteBuffer src = ByteBuffer.wrap(
        "WXYZ".getBytes(StandardCharsets.US_ASCII));
long start = 0L;

while (src.hasRemaining()) {
    Future<Integer> step = channel.write(
            src, start + src.position());

    int n = step.get();

    if (n <= 0) {
        throw new IOException("Write made no progress");
    }
}
```

Also an illustrative snippet; treating `n==0` as an error is a demo choice rather than a promise the API never returns 0.

After each completion:

- `src.position()` advances accordingly.
- `start + src.position()` is the file offset for the remainder.
- Only when `!src.hasRemaining()` has the **entire buffer been consumed**.

Inspecting only the first `write` result and declaring all 4 bytes written can leave files with missing contents during short writes.

### 5.3. Computing offset in complex producer–consumer flows

In small examples, buffers start at `position=0`, so `base + buffer.position()` works. If a buffer has a non-zero initial `position` or is a view, compute offset as:

```java
long nextFilePosition =
        baseFilePosition + (buffer.position() - initialPosition);
```

That is why a real task should **store the base offset and initial position** in its attachment rather than inferring them from a mutable global variable.

Likewise, offset/length additions should check for overflow and negative offsets when values originate from untrusted input.

## 6. `CompletionHandler` and Attachments: Keeping Each Request's State Straight

### 6.1. Callback receiving completion of one operation

```java
channel.read(buffer, offset, task,
        new CompletionHandler<Integer, Task>() {
            @Override
            public void completed(Integer n, Task t) {
                // Receive bytes read and this task's own state.
            }

            @Override
            public void failed(Throwable error, Task t) {
                // Request I/O error.
            }
        });
```

This is illustrative code; `Task` is an application-created type, not a JDK API. `CompletionHandler<V,A>` has two type parameters: result type and **attachment** type.

A well-designed attachment typically holds:

- `baseFileOffset` and `initialBufferPosition`.
- Request's dedicated `ByteBuffer`.
- `CompletableFuture` or business callback.
- Expected byte count and completed byte count.
- Request ID/index and cancellation state if needed.
- Deadline or coordination token managed outside I/O.

As a result, when callbacks arrive **out of submission order**, they still handle the exact buffer and offset of their own request.

### 6.2. Why not share a single `ByteBuffer` variable in a lambda?

Incorrect example:

```java
ByteBuffer shared = ByteBuffer.allocate(4096);

for (int i = 0; i < 4; i++) {
    channel.read(shared, (long) i * 4096L);
}
```

Multiple pending I/Os reference `shared`; this can corrupt data and positions. Instead, allocate a buffer per iteration or acquire one **that has already been returned to a pool after completion**.

### 6.3. Callbacks should not perform long CPU/I/O work

The provider may use an executor/pool to perform I/O and invoke completion handlers. If inside `completed(...)` you decompress a 1 GiB file, make blocking network calls, or hold locks for a long time, other completions can be delayed.

A usually better design:

1. Callback records byte count and task state.
2. If bytes remain, submit the next I/O request.
3. Upon completion, hand off data/heavy work to a separate business executor.
4. Complete the `CompletableFuture` / release the semaphore permit.
5. Do not perform a blocking `get()` on another operation on the same pool needed to run completions.

Depending on provider, callbacks may execute on different managed threads; **do not rely on thread names or callback order as a contract**.

## 7. `Future<Integer>`: Explicitly Waiting or Polling Status

### 7.1. When is `Future` simpler?

`Future<Integer> pending = channel.read(dst, position)` works well when coordinator code can do other work and then wait:

```java
Future<Integer> pending = channel.read(dst, 100L);

// Perform other independent work on the coordinator thread.

int n = pending.get(5, TimeUnit.SECONDS);
```

This illustrative snippet must handle `InterruptedException`, `ExecutionException`, and `TimeoutException`; `get(timeout)` prevents the **waiting thread** from blocking indefinitely past that limit.

However, `Future.get()` is blocking. Calling it immediately after every submission **serializes the workflow back to sequential** and forfeits much of the benefit of submitting independent requests.

### 7.2. Submitting multiple requests first, then collecting

```java
List<Future<Integer>> pending = new ArrayList<>();
List<ByteBuffer> buffers = new ArrayList<>();

for (int i = 0; i < 4; i++) {
    ByteBuffer dst = ByteBuffer.allocate(4096);
    buffers.add(dst);
    pending.add(channel.read(dst, (long) i * 4096L));
}

for (int i = 0; i < pending.size(); i++) {
    int n = pending.get(i).get();
    // Check n; only now process buffer i.
}
```

This is **illustrative code, not `readFully`**: a request may return fewer bytes than `buffer.remaining()`. If full reads are required, add a partial-read loop, EOF checks, and a bound on concurrent requests. Do not use this pattern verbatim to queue millions of buffers.

### 7.3. Timeouts and cancellation do not always mean I/O has stopped completely

If `pending.get(timeout)` throws `TimeoutException`, **the I/O operation is not automatically cancelled**. When `Future.cancel(...)` is called, cancellation behavior may be provider-dependent; do not assume bytes were not written or that the buffer can be reused immediately.

In applications needing cancellation, distinguish:

- The waiting thread stopped waiting.
- The `Future` reports cancelled.
- Whether actual I/O is still touching the file/buffer or is quiescent.
- Whether related tasks and callbacks have safely finished.

**Do not return a buffer for reuse solely upon timeout**, unless a mechanism confirms the asynchronous operation is no longer using that buffer.

## 8. Bounding In-Flight Tasks with `Semaphore`

Submitting too many tasks at once can cause:

- Thousands of `ByteBuffer`s consuming heap/direct memory.
- Thousands of live requests/attachments/`CompletableFuture`s.
- Overly long executor queues.
- Pressure on filesystem, disk, and page cache.
- Loss of control during mass errors or shutdown.

`Semaphore` provides permits to cap the number of **active logical requests**.

### 8.1. Acquire before, release after completion pattern

```java
Semaphore permits = new Semaphore(2);

for (Request request : requests) {
    permits.acquire(); // Coordinator thread waits; not callback worker.
    CompletableFuture<Result> task = startAsync(request);

    task.whenComplete((result, error) -> {
        permits.release();
    });
}
```

This is **pseudocode**: `Request`, `Result`, and `startAsync` are application abstractions. When real code can throw an exception **at submit time**, release the permit in every failure path. If a task is cancelled while underlying I/O is not yet quiescent, do not rely solely on the `CompletableFuture` wrapper state to decide if a buffer can be reused.

In the complete example, `readAsync`/`writeAsync` route initiation errors into the `CompletableFuture`; `whenComplete` runs on success or failure and releases the permit. **The demo does not perform cancellation**, so each future completes only after the entire logical block finishes or fails.

### 8.2. Do not block the executor serving I/O completions

An architectural mistake:

```java
// Do not submit many Runnables like this onto the I/O pool itself:
// executor.submit(() -> {
//     permits.acquire();
//     channel.read(...).get();  // Can stall/slow down the pool.
// });
```

If all threads in the pool block waiting for permits or `Future.get()`, no resources may remain to run work/completions needed to make progress, depending on the provider.

**Better approach:** let an independent coordinator thread apply backpressure, or use a bounded asynchronous queue with non-blocking callbacks. The I/O executor should stay focused on I/O/completions; offload heavy business tasks to another pool when needed.

### 8.3. Semaphore bounds logical requests, not necessarily OS operations

One logical task reading 1 MiB may require multiple sequential small `read`s. Holding a permit until the task **gets all its bytes** bounds active logical tasks; releasing and re-acquiring per partial read yields different accounting and policy behavior.

Name and track metrics clearly: `logicalRequestsInFlight`, `pendingIoOperations`, `allocatedBufferBytes`. One permit does not promise "one native OS request" across all providers.

### 8.4. Need to preserve exact result order?

Yes. You can store `CompletableFuture`s in **request/index order** and wait with `CompletableFuture.allOf(...)` before assembling results:

```java
CompletableFuture.allOf(
        tasks.toArray(new CompletableFuture<?>[0]))
        .get(10, TimeUnit.SECONDS);
```

This is an illustrative snippet; `tasks` is a list of created futures. `allOf` **does not merge values itself**; after waiting, read each future by index or offset map to assemble.

**Completion order** remains unconstrained: logical result order is guaranteed by preserving indices/offsets, not by hoping callbacks finish in order.

## 9. Parallel Writes and Avoiding Overlapping Byte Ranges

### 9.1. Disjoint file intervals

Example with four write buffers:

```text
Task W0: offset  0, bytes WXYZ, range [0,4)
Task W1: offset  4, bytes 1234, range [4,8)
Task W2: offset  8, bytes mnop, range [8,12)
Task W3: offset 12, bytes QRST, range [12,16)
```

If each task owns its own buffer and handles short writes, final file contents after all completions can be verified via `Files.readAllBytes` or `Files.mismatch`.

### 9.2. Overlapping writes: require synchronization policy or rejection

```text
W0: write 8 bytes at offset 0 => [0,8)
W1: write 8 bytes at offset 4 => [4,12)
                                    [4,8) overlap
```

Without ordering/locking, the overlapping portion depends on timing. Do not call this "multiple independent tasks". To modify the same region, serialize edits or use a write protocol with versioning and conflict resolution.

### 9.3. Reading a file being updated concurrently

A batch reading multiple regions may run concurrently with another process writing/deleting/truncating the file. Reads may see **states from different points in time**, not a uniform snapshot. When consistency is required, use snapshots, locks, or copy-on-write/versioned storage appropriate to the environment.

### 9.4. Choosing block size

Blocks too small produce excessive completions and overhead; blocks too large consume too much RAM and can hurt fairness. Optimal size depends on media, provider, workload, and latency/throughput goals. No "4 KB block" or "direct buffer" is universally optimal.

Benchmark with realistic sizes, in-flight request counts, filesystem types, and CPU loads; set memory budgets based on `bufferBytes * maxInFlight` plus auxiliary overhead.

## 10. Errors, EOF, Closing, and Failure Handling

### 10.1. Errors to distinguish

| Symptom | Where Detected | How to React |
| --- | --- | --- |
| Read returns `-1` before block complete | `read` result | Unexpected EOF; fail/partial per contract |
| `read`/`write` returns fewer bytes | Completion result | Submit remainder at new offset |
| Returns 0 bytes, no progress | Completion result | Bounded retry/backoff or fail; never spin forever |
| I/O throws `IOException` | `failed` callback or `ExecutionException` | Record failure, cleanup/reconcile |
| File closed while I/O pending | Pending I/O may fail with `AsynchronousCloseException` | Do not close channel before contractually needed tasks finish |
| Thread interrupted during `get`/`acquire` | `InterruptedException` | Respect cancellation; typically restore interrupt flag |
| `Future.get(timeout)` expires | `TimeoutException` | Manage timed-out operation separately; do not blindly reuse buffer |
| Request submitted after channel closed | `ClosedChannelException` or API error | Do not submit after close |
| Writing to overlapping regions | File outcome depends on execution order | Partition offsets or synchronize |
| Insufficient permissions/quota/disk | Provider error | Do not report success; clean owned output/staging |

### 10.2. `failed(Throwable,A)` is a failed completion of the request

`CompletionHandler.failed(...)` must propagate the error to the request's future/collector:

```java
@Override
public void failed(Throwable error, ReadTask task) {
    task.done().completeExceptionally(error);
}
```

This is a snippet inside a `CompletionHandler` with attachment `ReadTask`. Do not just `System.err.println(error)` without completing the business future/callback, as the coordinator thread may wait forever.

### 10.3. Do not close `AsynchronousFileChannel` while tasks still need results

`AsynchronousFileChannel` implements `AutoCloseable` and must be closed. Yet merely reaching the end of a `try-with-resources` block does not mean recently submitted operations have finished.

Safe sequence:

1. Submit requests permitted by business rules.
2. Stop accepting new requests when preparing to shut down.
3. Wait for/reconcile all futures or callbacks within deadlines.
4. Handle failures, timeouts, cancellation, and buffer states.
5. Close the channel.
6. Shut down/await the executor per application ownership.

If you close the channel with pending I/O, the provider can complete them with failure (e.g., `AsynchronousCloseException`) and partial output is not guaranteed complete. For durable output, also consider `force(metaData)`/close and real storage guarantees.

### 10.4. `force(boolean metaData)` is not a transaction commit

`AsynchronousFileChannel.force(boolean)` requests flushing data (and optionally metadata) updates to the storage device per contract and provider capability. It **does not make multiple writes an atomic transaction**. Consider calling it only after required writes have completed; if strong durability is needed, carefully review filesystem/network storage limits.

### 10.5. Do not delete user files during failure handling

A demo may create a temp file and delete the entire workspace it owns. In real applications, only roll back/delete outputs the job truly owns; never delete source files or shared directories just because one request failed. When replacing an existing file, use separate staging, verify, and publish per contract.

## 11. Designing a Real Processing Flow

### 11.1. Separating the I/O executor and business executor

```text
Request planner
      |
Partition file offsets into independent regions, verify non-overlapping
      |
Bounded dispatcher (Semaphore / queue)
      |
AsynchronousFileChannel.read/write
      |
CompletionHandler receives n / error
      |
+-----+---------------------------------+
| n insufficient: submit remainder       |
| n complete: complete task / release    |
| error: fail task / release permit      |
+-----+---------------------------------+
      |
Aggregate by index/offset
      |
Verify bytes + critical metadata
      |
Publish result / report error / cleanup
```

Offload heavy CPU/JSON parsing/compression work to a business pool if needed. FileChannel callbacks should stay fast and avoid blocking on futures that might need to run on the same executor.

### 11.2. Buffer ownership model

A task progresses through states:

```text
ALLOCATED
    |
BUFFER_PREPARED
    |
SUBMITTED  --- buffer must not be modified or reused ---
    |
+---+--------------------------------+
| COMPLETED full / PARTIAL / FAILED  |
+---+--------------------------------+
    |
PARTIAL -> resubmit remainder (task still owns buffer)
    |
COMPLETE/ERROR once I/O is quiescent
    |
BUFFER_CAN_BE_CONSUMED / RETURNED_TO_POOL
```

**Do not treat `Future.cancel(true)` or a timeout as universal proof that actual I/O is no longer touching the buffer**. If using a buffer pool, enforce explicit cancellation and quiescence confirmation policies.

### 11.3. Task metadata

A data type can be:

```java
record IoChunk(
        int index,
        long fileOffset,
        int expectedBytes,
        ByteBuffer buffer) {}
```

`record` is available since Java 16 and usable in Java 17+ examples. Production may also require `initialPosition`, deadline, status, destination file, retry count, and cancellation token.

Do not store mutable variables like `currentOffset` in a singleton shared across requests. When completions arrive out of order, that singleton causes tasks to interfere with each other.

## 12. Tested Standalone Java 17+ Program

The program creates a dedicated temporary workspace it owns:

1. Writes source file `ABCDEFGHIJKLMNOPQRST` (20 ASCII bytes).
2. Opens a read `AsynchronousFileChannel` with a 3-thread `ExecutorService`.
3. Submits 4 logical read tasks via `CompletionHandler`; each task has its **own ByteBuffer** at offsets 0/4/8/12.
4. Acquires `Semaphore(2)` before submitting and releases when the corresponding future completes; verifies in-flight logical reads never exceed 2.
5. Also illustrates reading the final block `QRST` via `Future<Integer>` with a short-read loop.
6. Waits for all 4 read tasks, assembling by **list index order**, independent of callback order.
7. Opens a write channel on a new file, submits four tasks at non-overlapping byte regions with dedicated buffers, also capped at 2 in-flight writes.
8. Verifies final content `WXYZ1234mnopQRST` and exact byte equality.
9. Closes channels, shuts down the executor, and deletes only the owned temporary workspace.

**Example limitations:** To prevent infinite no-progress loops, `n==0` is treated as an error per demo policy; production may use retry/backoff/deadlines. The demo does not perform cancellation and never uses one `ByteBuffer` for two concurrent requests. Whether the provider executes I/O genuinely in parallel or via worker threads is implementation-dependent; max in-flight counts reflect logical requests, **not** concurrent native OS operations.

Create file **`AsyncIndependentBuffersDemo.java`**:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.channels.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class AsyncIndependentBuffersDemo {
    private static final int CHUNK = 4;

    record ReadTask(
            long base,
            ByteBuffer buffer,
            CompletableFuture<String> done) {}

    record WriteTask(
            long base,
            ByteBuffer buffer,
            CompletableFuture<Void> done) {}

    static CompletableFuture<String> readAsync(
            AsynchronousFileChannel channel, long offset, int length) {

        CompletableFuture<String> result = new CompletableFuture<>();

        ReadTask task = new ReadTask(
                offset, ByteBuffer.allocate(length), result);

        CompletionHandler<Integer, ReadTask> handler =
                new CompletionHandler<Integer, ReadTask>() {

            @Override
            public void completed(Integer count, ReadTask t) {
                if (count == null || count < 0) {
                    t.done().completeExceptionally(
                            new EOFException("Not enough bytes"));
                    return;
                }

                if (count == 0) {
                    t.done().completeExceptionally(
                            new IOException("Read made no progress"));
                    return;
                }

                if (t.buffer().hasRemaining()) {
                    try {
                        channel.read(
                                t.buffer(),
                                t.base() + t.buffer().position(),
                                t, this);
                    } catch (RuntimeException e) {
                        t.done().completeExceptionally(e);
                    }
                } else {
                    t.buffer().flip();

                    byte[] bytes = new byte[
                            t.buffer().remaining()];

                    t.buffer().get(bytes);

                    t.done().complete(
                            new String(bytes,
                                    StandardCharsets.US_ASCII));
                }
            }

            @Override
            public void failed(Throwable error, ReadTask t) {
                t.done().completeExceptionally(error);
            }
        };

        try {
            channel.read(task.buffer(), offset, task, handler);
        } catch (RuntimeException e) {
            result.completeExceptionally(e);
        }

        return result;
    }

    static CompletableFuture<Void> writeAsync(
            AsynchronousFileChannel channel, long offset, String value) {

        CompletableFuture<Void> result = new CompletableFuture<>();

        WriteTask task = new WriteTask(
                offset,
                ByteBuffer.wrap(
                        value.getBytes(StandardCharsets.US_ASCII)),
                result);

        CompletionHandler<Integer, WriteTask> handler =
                new CompletionHandler<Integer, WriteTask>() {

            @Override
            public void completed(Integer count, WriteTask t) {
                if (count == null || count <= 0) {
                    t.done().completeExceptionally(
                            new IOException("Write made no progress"));
                    return;
                }

                if (t.buffer().hasRemaining()) {
                    try {
                        channel.write(
                                t.buffer(),
                                t.base() + t.buffer().position(),
                                t, this);
                    } catch (RuntimeException e) {
                        t.done().completeExceptionally(e);
                    }
                } else {
                    t.done().complete(null);
                }
            }

            @Override
            public void failed(Throwable error, WriteTask t) {
                t.done().completeExceptionally(error);
            }
        };

        try {
            channel.write(task.buffer(), offset, task, handler);
        } catch (RuntimeException e) {
            result.completeExceptionally(e);
        }

        return result;
    }

    static String readWithFutures(
            AsynchronousFileChannel channel,
            long offset, int length) throws Exception {

        ByteBuffer buffer = ByteBuffer.allocate(length);

        while (buffer.hasRemaining()) {
            Future<Integer> step = channel.read(
                    buffer, offset + buffer.position());

            int n = step.get(5, TimeUnit.SECONDS);

            if (n < 0) {
                throw new EOFException("Unexpected EOF");
            }

            if (n == 0) {
                throw new IOException("Read made no progress");
            }
        }

        buffer.flip();
        return StandardCharsets.US_ASCII.decode(buffer).toString();
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error) throws IOException {
                if (error != null) throw error;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws Exception {
        Path work =
                Files.createTempDirectory("async-buffers-");

        try {
            Path source = work.resolve("source.bin");
            Path target = work.resolve("target.bin");

            Files.writeString(
                    source, "ABCDEFGHIJKLMNOPQRST",
                    StandardCharsets.US_ASCII);

            ExecutorService pool =
                    Executors.newFixedThreadPool(3);

            try {
                List<CompletableFuture<String>> reads =
                        new ArrayList<>();

                Semaphore readPermits = new Semaphore(2);
                AtomicInteger activeReads = new AtomicInteger();
                AtomicInteger maxReads = new AtomicInteger();

                try (AsynchronousFileChannel in =
                        AsynchronousFileChannel.open(
                                source,
                                Set.of(StandardOpenOption.READ),
                                pool)) {

                    for (int i = 0; i < 4; i++) {
                        readPermits.acquire();

                        int n = activeReads.incrementAndGet();
                        maxReads.accumulateAndGet(n, Math::max);

                        CompletableFuture<String> f =
                                readAsync(in,
                                        (long) i * CHUNK,
                                        CHUNK);

                        f.whenComplete((value, error) -> {
                            activeReads.decrementAndGet();
                            readPermits.release();
                        });

                        reads.add(f);
                    }

                    String byFuture =
                            readWithFutures(in, 16, CHUNK);

                    CompletableFuture.allOf(
                            reads.toArray(
                                    new CompletableFuture<?>[0]))
                            .get(10, TimeUnit.SECONDS);

                    List<String> values = new ArrayList<>();

                    for (CompletableFuture<String> f : reads) {
                        values.add(f.join());
                    }

                    String blocks = String.join("|", values);

                    boolean bounded = maxReads.get() <= 2
                            && activeReads.get() == 0;

                    System.out.println("read.blocks=" + blocks);
                    System.out.println("read.future=" + byFuture);
                    System.out.println(
                            "read.maxInFlightAtMost2=" + bounded);

                    check(blocks.equals("ABCD|EFGH|IJKL|MNOP")
                            && byFuture.equals("QRST")
                            && bounded,
                            "independent reads");
                }

                String[] pieces = {
                        "WXYZ", "1234", "mnop", "QRST"
                };

                List<CompletableFuture<Void>> writes =
                        new ArrayList<>();

                Semaphore writePermits = new Semaphore(2);
                AtomicInteger activeWrites = new AtomicInteger();
                AtomicInteger maxWrites = new AtomicInteger();

                try (AsynchronousFileChannel out =
                        AsynchronousFileChannel.open(
                                target,
                                Set.of(
                                        StandardOpenOption.CREATE_NEW,
                                        StandardOpenOption.WRITE),
                                pool)) {

                    for (int i = 0; i < pieces.length; i++) {
                        writePermits.acquire();

                        int n = activeWrites.incrementAndGet();
                        maxWrites.accumulateAndGet(n, Math::max);

                        CompletableFuture<Void> f =
                                writeAsync(
                                        out,
                                        (long) i * CHUNK,
                                        pieces[i]);

                        f.whenComplete((value, error) -> {
                            activeWrites.decrementAndGet();
                            writePermits.release();
                        });

                        writes.add(f);
                    }

                    CompletableFuture.allOf(
                            writes.toArray(
                                    new CompletableFuture<?>[0]))
                            .get(10, TimeUnit.SECONDS);
                }

                String written = Files.readString(
                        target, StandardCharsets.US_ASCII);

                boolean writesBounded =
                        maxWrites.get() <= 2
                        && activeWrites.get() == 0;

                boolean bytesEqual = Arrays.equals(
                        Files.readAllBytes(target),
                        "WXYZ1234mnopQRST".getBytes(
                                StandardCharsets.US_ASCII));

                System.out.println("write.result=" + written);
                System.out.println(
                        "write.maxInFlightAtMost2=" + writesBounded);
                System.out.println(
                        "write.bytesEqual=" + bytesEqual);

                check(written.equals("WXYZ1234mnopQRST")
                        && bytesEqual
                        && writesBounded,
                        "independent writes");

                System.out.println("checks=PASS");
            } finally {
                pool.shutdown();

                if (!pool.awaitTermination(
                        5, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                }
            }
        } finally {
            deleteTree(work);
        }

        System.out.println(
                "workspace.cleaned=" + !Files.exists(work));
    }
}
```

Run command:

```bash
javac -encoding UTF-8 AsyncIndependentBuffersDemo.java
java AsyncIndependentBuffersDemo
```

**Actually verified stdout via `javac`/`java` on JDK 17+:**

```text
read.blocks=ABCD|EFGH|IJKL|MNOP
read.future=QRST
read.maxInFlightAtMost2=true
write.result=WXYZ1234mnopQRST
write.maxInFlightAtMost2=true
write.bytesEqual=true
checks=PASS
workspace.cleaned=true
```

### 12.1. Meaning of `read.blocks=ABCD|EFGH|IJKL|MNOP`

Four read tasks are submitted at offsets `0`, `4`, `8`, and `12`, each with its own `ByteBuffer.allocate(4)` and `CompletableFuture<String>`. Even though callbacks can complete in any order, the program stores futures in **submission index order**, waits for all, and retrieves values in that exact order.

### 12.2. Meaning of `read.future=QRST`

This is the fifth block at file offset `16`, read via the `Future<Integer>` API. `readWithFutures` loops using `ByteBuffer.position()` to ensure all 4 bytes are received or an error is thrown, rather than assuming one `read` always suffices.

### 12.3. Meaning of `read.maxInFlightAtMost2=true`

`Semaphore(2)` forces the coordinator thread to acquire a permit before submitting a new logical read task. `AtomicInteger` tracks logical tasks awaiting results; when a future finishes, a brief callback releases the permit.

The condition `maxReads.get() <= 2 && activeReads.get() == 0` verifies the cap of two was never exceeded and no tasks remain active after waiting. **It does not claim exactly two native OS reads ran simultaneously**: the observed peak may be 1 or 2 depending on real I/O scheduling.

### 12.4. Meaning of the `write` group

Four independent buffers contain `WXYZ`, `1234`, `mnop`, and `QRST`, written at offsets `0`, `4`, `8`, and `12`. Each task has a callback handling short writes by resubmitting at `base + buffer.position()`.

Once all futures complete, the program closes the channel, reads the target file back, and verifies bytes with `Arrays.equals`. Because regions are **disjoint**, the final file does not depend on request execution order.

### 12.5. Why didn't the program use `CountDownLatch` or `Thread.sleep`?

**The program does not need those two techniques.** `CompletableFuture.allOf` ensures the coordinator proceeds only once the corresponding logical tasks complete, while `Semaphore` bounds in-flight tasks. `Thread.sleep` is not a reliable mechanism for determining whether asynchronous I/O has finished.

### 12.6. Limitations to remember for production

The program uses a temporary directory, a small file, disjoint write regions, and performs no cancellation. A real pipeline must manage:

- Fail-fast or collect-all error strategies.
- Timeouts, cancellation, and when buffers are genuinely returned to a pool.
- Maximum buffer/queue memory capacity.
- Permission/quota checks and file mutations during reads.
- Consistency/atomic publishing checks when replacing important files.
- Partial/zero-progress operations under a bounded-retry policy.
- Whether the channel was closed while tasks were pending.
- Final output guarantees per contract, rather than relying solely on done futures.

## 13. Unit and Integration Testing for Multiple I/O Requests

### 13.1. Correctness cases

| Test Case | Expectation |
| --- | --- |
| Single chunk at offset 0 | Correct bytes read/written |
| Multiple non-overlapping chunks | Reassembled content matches even with out-of-order callbacks |
| Buffer with non-zero initial position | Offset advances accurately by `position-initialPosition` |
| Short read | Task continues with remaining buffer space |
| EOF before full block | Task reports EOF/partial per contract |
| Short write | Task continues at exact offset without duplicate writes |
| `n==0` | Bounded retry/backoff or fail, no spin |
| One request fails | Logical future completes exceptionally |
| Many requests, `Semaphore(2)` | Never exceeds 2 logical tasks in-flight |
| Target file exists with `CREATE_NEW` | No accidental overwrite |
| Callbacks arrive in reverse order | Results still assembled by index/offset |
| Channel closed mid-way | Tasks report error per provider, no false success |
| Early buffer reuse (ownership monitor test) | Rejected or bug detected |
| Executor shutdown after finish | No leaked threads or resources |

### 13.2. Do not depend on completion order

In integration tests, do not assert "task at offset 0 always completes before task at offset 4". Assert **output bytes** and per-task results mapped by metadata, independent of scheduling.

Nor should you assert "running in parallel must be 4x faster": OS, cache, storage device, executor, filesystem provider, and data size differences can cause throughput to increase, decrease, or remain similar.

### 13.3. Resource stress testing

Test with:

- Many small chunks and large chunks.
- In-flight caps of 1, 2, 4, 8 under the same workload.
- Heap vs direct buffers.
- Simulated slow I/O/providers.
- Cancellation right while I/O is pending.
- One task callback failing while others remain active.
- Network/file store disconnect (where provider applies).
- Small pool with large business queue to test deadlock/backpressure.
- File resized mid-read.

Do not fill disks or corrupt user files; create isolated test data and inject faults at the abstraction layer.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one `ByteBuffer` for multiple asynchronous operations | Data race, corrupted position/limit | One buffer per task or pool with ownership |
| Calling `clear()` right after submit | Mutates buffer position while I/O pending | Only clear after true completion |
| Treating `duplicate/slice` as copying content | Views still share storage | Enforce non-overlapping regions or copy bytes |
| Writing a buffer without `flip()` after `put()` | Writes wrong range or 0 bytes | Flip before channel consumes |
| Forgetting `flip()` after reading completely | Reads from end of buffer, yielding empty | Flip after completion and full data |
| Assuming one `read` satisfies `remaining()` | Missing bytes | Loop at updated offset |
| Assuming one `write` writes everything | File missing contents | Handle short writes |
| Repeating the same file offset on partial read | Reads duplicate region | `base + buffer.position()` when initial position is 0 |
| Uncoordinated writes to overlapping regions | Result depends on timing | Disjoint partitioning or serialization |
| Submitting millions of tasks at once | Exhausts memory/queues | Bounded in-flight via Semaphore/dispatcher |
| Calling `Future.get` right after each submit | Serializes workflow | Controlled batch submit first, collect after |
| Blocking I/O executor with many `get/acquire` calls | Risk of deadlock/slowdown | Coordinate on another thread, keep callbacks light |
| Reading buffer before completion | Unreliable contents | Consume only after done |
| Ignoring `failed(Throwable)` | Business future can wait forever | Complete exceptionally and clean up |
| Treating timeout as cancelled I/O | Wrong buffer/file reuse | Manage cancellation and quiescence |
| Closing channel while tasks remain pending | Tasks can fail | Wait or intentionally cancel before closing |
| Assuming reads form a whole-file snapshot | Source can change mid-read | Snapshots/locking/versioning if needed |
| Assuming direct buffers are always optimal | Can waste native memory, be slower | Benchmark realistically |
| Assuming `AsynchronousFileChannel` guarantees native non-blocking I/O | Provider may use worker threads | Measure behavior on platform |
| Cleaning entire input directory on error | Loss of unowned data | Clean only job-owned staging |

## 15. Review Questions

**Q1.** Why is `AsynchronousFileChannel` suited for multiple read requests across different parts of a file?  
**Answer:** Each `read` specifies an explicit file offset and has its own asynchronous result. No shared file cursor is required.

**Q2.** Can two read tasks at different offsets use the same `ByteBuffer`?  
**Answer:** Not while pending. Independent buffers/memory regions are needed to prevent contention over contents and position/limit.

**Q3.** Right after `channel.read(dst, offset)` returns a `Future`, can you call `dst.flip()`?  
**Answer:** Not yet. Wait for the request to complete, handle short reads/EOF, and flip only when ready to consume data.

**Q4.** Does `ByteBuffer.duplicate()` create an independent byte copy?  
**Answer:** No. It creates a view with its own state while **sharing the underlying storage**.

**Q5.** A `write` reports 2 bytes written for a 4-byte buffer; what is the next step?  
**Answer:** Submit the remaining 2 bytes at `base + bytesWritten` (or `base + buffer.position()` when initial position is 0).

**Q6.** Is `Future.get()` a non-blocking API?  
**Answer:** No. `get()` waits for the result; it is the `read/write` call itself that returns early so the coordinator can do other work.

**Q7.** Why is `Semaphore(2)` helpful?  
**Answer:** It limits in-flight logical requests, reducing pressure on memory, the thread pool, and I/O queues.

**Q8.** Does `Semaphore` automatically guarantee exactly two OS I/O operations are running?  
**Answer:** No. It limits according to how the application acquires/releases permits; the provider executes I/O via its own mechanisms.

**Q9.** Does completion of offset 8 arriving before offset 0 corrupt the file?  
**Answer:** No, provided writes are non-overlapping and each task manages its own offset/buffer; read results are assembled by index/offset.

**Q10.** If a `CompletableFuture` is cancelled, can the `ByteBuffer` be returned to the pool right away?  
**Answer:** Do not assume so automatically. You must know the underlying I/O has genuinely ceased/stopped accessing the buffer per provider/policy.

**Q11.** Should a `CompletionHandler` parse a huge file directly?  
**Answer:** Do not block I/O completion threads for long; offload heavy work to another worker when needed.

**Q12.** Why check `n==0` in partial read/write loops?  
**Answer:** Looping immediately on zero progress can spin infinitely. You need bounded retries/backoff/timeouts or failure.

**Q13.** Does `AsynchronousFileChannel` automatically provide a consistent snapshot when a file is modified concurrently?  
**Answer:** No. Chunks can be read from different states; storage snapshots or dedicated coordination are needed if required by business rules.

**Q14.** In the example, why does `read.blocks` output in a stable order?  
**Answer:** Because the list of futures is kept in submission/index order and assembled in that order, not because completion callbacks always arrive in order.

**Q15.** When is it safe to close the channel and shut down the pool?  
**Answer:** Once the status/output of requests requiring completion has been processed (or cancellation/quiescence policy satisfied) and no new requests will be submitted.

## 16. Pre-Production Checklist

- [ ] Partitioned the file into clear byte regions without unintended overlapping writes.
- [ ] Each logical task has its own id/index, file offset, buffer, and completion handle.
- [ ] Never allow two pending I/Os to mutate or consume shared buffer memory.
- [ ] For pooled buffers, return them only after I/O is genuinely quiescent.
- [ ] Distinguished file offset from `ByteBuffer.position()/limit()`.
- [ ] Before writing, buffer holds bytes to write with accurate `position/limit`.
- [ ] After reading, verified actual byte count and called `flip()` only when ready to consume.
- [ ] Handled short reads, EOF, zero progress, and short writes.
- [ ] Bounded in-flight task count, total memory, and queues.
- [ ] Avoided calling `Future.get()` immediately after every submit and accidentally serializing.
- [ ] Avoided blocking the I/O/completion pool with heavy work or indefinite waits.
- [ ] Propagated errors to callers; never leave business futures waiting forever.
- [ ] Enforced timeout and cancellation policies that do not reuse buffers before quiescence.
- [ ] Verified all task completions before closing channels or publishing files.
- [ ] Shut down/awaited `ExecutorService` according to ownership.
- [ ] Defined consistency policies when reading files being modified.
- [ ] Used staging/verify/publish and recovery when updating critical files.
- [ ] Wrote unit tests for partial transfers, EOF, offsets, buffer ownership, and in-flight bounds.
- [ ] Wrote integration tests on real target filesystems/providers.
- [ ] Made no claims that asynchronous is always faster or natively non-blocking on all machines.

## 17. Conclusion and Applicable Official Documentation

**Organizing multiple independent operations with `AsynchronousFileChannel` requires building three layers of guarantees yourself:**

1. **File-offset correctness:** each request reads/writes the right byte region; writes do not overlap or are coordinated.
2. **`ByteBuffer` correctness:** each request has clearly owned buffer memory; never `flip/clear/reuse` while I/O is pending; handle short reads/writes and EOF.
3. **Resource/lifecycle management:** bound in-flight requests, handle completions/failures, manage pools, cancellation, `close/force`, and verify output.

`CompletionHandler` fits pipelines that must not block the coordinator thread; `Future<Integer>` fits holding handles to wait/inspect later. Use `Semaphore` or bounded dispatchers to avoid unbounded queues. Asynchronous results may complete out of order, so **index/offset** and byte verification are the source of truth, not callback order.

### Official Documentation Java SE 17

- [Oracle Java SE 17 — `AsynchronousFileChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): opening channels, `Future`-returning or `CompletionHandler`-accepting `read`/`write`, file position, `force`, limitations.
- [Oracle Java SE 17 — `CompletionHandler`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed(V,A)`, `failed(Throwable,A)`.
- [Oracle Java SE 17 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, `flip`, `clear`, `duplicate`, `slice`, heap/direct.
- [Oracle Java SE 17 — `Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get`, timeout, and cancellation.
- [Oracle Java SE 17 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): aggregation, `allOf`, exceptional completion.
- [Oracle Java SE 17 — `Semaphore`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Semaphore.html): bounded concurrency.
- [Oracle Java SE 17 — `ExecutorService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): thread pool management and shutdown.
- [Oracle Java SE 17 — `Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): creating test data, readback, file verification.
