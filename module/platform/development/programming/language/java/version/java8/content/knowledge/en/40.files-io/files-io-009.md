# Large Files, Application-Level Backpressure, and Memory Limits (Java 8+)

> **Parent topic:** Files and I/O. Processing large files is not merely "being able to read multi-GB files": the pipeline must also **read in chunks, cap pending work, avoid holding all data in heap, and slow down the producer when processing or writing falls behind**. That is *application-level backpressure*. This lesson focuses on Java NIO/I/O/concurrency APIs that remain supported, while distinguishing features that appeared only in JDKs newer than Java 8.

## 1. Learning Objectives

You will learn:
1. Why `Files.readAllBytes`, `Files.readAllLines`, `collect(toList())`, and unbounded queues can trigger OOM on large files.
2. How to use `InputStream`, `BufferedInputStream`, `Files.lines`, and `FileChannel` for the right problem, closing resources and bounding chunks.
3. How to avoid buffer-reuse bugs when reader and workers operate asynchronously.
4. How to design a `reader → bounded queue → workers → downstream` pipeline and reason about `parallelism`, queue capacity, and payload bytes.
5. How to use `ArrayBlockingQueue`, `CallerRunsPolicy`, or `Semaphore` to create backpressure instead of accumulating backlogs.
6. How to distinguish **task count** limits from **total bytes** limits, and handle long records and multi-byte UTF-8 characters.
7. How to manage errors, timeouts, cancellation, slow output, checkpoints, and memory resources.
8. How to test a Java 8 program processing a 1 MiB sample file in 8 KiB chunks with a 2-worker executor and queue capacity 2, including a deterministic `CallerRunsPolicy` saturation proof.

## 2. Problem: File Size Cannot Dictate RAM Requirements

A 10 GiB file cannot fit intact inside a `byte[]` in an application with a 512 MiB heap. Even when a file is numerically smaller than the heap, data multiplies when decoded into `String`s, parsed into objects, and retained in lists, futures, queues, and caches.

### 2.1. Whole-File Reading APIs Are Not Meant for Huge Files

```java
byte[] all = Files.readAllBytes(path);
List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
```

The Javadoc explicitly states `readAllBytes` and `readAllLines` are convenience methods, **not intended for large files**. `readAllBytes` can throw `OutOfMemoryError` if it cannot allocate a large enough array. Never cast `Files.size(path)` (which returns `long`) to `int` and allocate an array of the entire file size.

**Using a Stream yet collecting without bounds is equally wrong:**

```java
try (Stream<String> stream = Files.lines(path, StandardCharsets.UTF_8)) {
    List<String> everything = stream.collect(Collectors.toList());
    // Source is lazy, yet the List still retains every line in RAM.
}
```

`Files.lines` reads lazily; the terminal operation `collect(toList())` turns the entire content into retained data. Structures like a `ByteArrayOutputStream` buffering the whole file, a `StringBuilder` concatenating all lines, or a `List<Future<?>>` per chunk suffer similar RAM growth.

### 2.2. Large Sizes and Counting with `long`

`Files.size(path)` and `FileChannel` offsets use `long`; byte and record totals for very large files should also use `long`. A single array or `ByteBuffer` still has an `int` size limit: the solution is **reading many small chunks**, not allocating a buffer the size of the file. Counting bytes or totals with `int` risks overflow.

## 3. Streaming with a Fixed Buffer

Single-threaded pattern (snippet inside a method that may throw `IOException`):

```java
byte[] buffer = new byte[8 * 1024];
long totalBytes = 0L;
try (InputStream in = new BufferedInputStream(Files.newInputStream(path))) {
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n == 0) continue;
        // Process exactly buffer[0..n-1].
        totalBytes += n;
    }
}
```

Never assume `read(buffer)` always fills all 8 KiB: it may return fewer bytes. For custom sources that can return 0 repeatedly, avoid busy-spin loops; standard file streams reading into non-empty buffers normally return data or EOF. Use `try-with-resources` to close the file even when parsing fails.

### 3.1. Handing Data to Workers Requires Copying the Chunk

Wrong pattern:

```java
byte[] reuse = new byte[8192];
while ((n = in.read(reuse)) != -1) {
    executor.execute(() -> process(reuse));
    // Reader will overwrite reuse before the worker may have finished processing.
}
```

Correct pattern for asynchronous processing:

```java
byte[] ownedChunk = Arrays.copyOf(reuse, n);
executor.execute(() -> process(ownedChunk));
```

These **snippets require defining `in`, `n`, `executor`, and `process`**; the complete example below is self-contained. `Arrays.copyOf` gives each task its own slice, preventing races with the reader. Still, copying millions of chunks into an unbounded queue will exhaust RAM: **proper buffer ownership** must be paired with **bounding the number of live chunks**.

### 3.2. There Is No "Magic" Chunk Size

Chunks that are too small trigger excessive I/O calls and tasks; chunks that are too large increase per-item memory, copying cost, and latency. Start with a representative size (a few KiB to a few hundred KiB depending on workload) and benchmark in the real environment. `8192` in this lesson is an illustrative size, not a mandatory recommendation for all disks or services.

## 4. Backpressure: Stopping Backlog Growth

Suppose the reader produces 50,000 chunks/s while downstream consumes only 10,000 chunks/s. With an unbounded queue, the backlog grows by 40,000 chunks/s, reaching 2.4 million chunks in one minute. Each item holds a `byte[]`, a `Runnable`/lambda, and metadata. Even though **reading chunk by chunk**, the pipeline can still OOM.

```text
File reader (producer) -> [bounded queue Q items] -> W workers -> output/DB
                             |
                             +-- queue full:
                                 producer waits / executes itself / explicitly rejects
```

*Backpressure* pushes pressure from slow processing stages **back to the producer** so pending work does not grow without bound. It must extend to the **true bottleneck**: if the queue before workers is bounded yet workers dump into an HTTP client with an unbounded queue, memory bloat simply moves downstream.

### 4.1. Queue Capacity Counts Items, Not Bytes

`new ArrayBlockingQueue<>(10)` holds at most 10 **items**, regardless of whether each item takes 1 KiB or 100 MiB. Simultaneously enforce:
- `MAX_CHUNK_BYTES` or `MAX_RECORD_BYTES`;
- Bounds on queued + running + producer-held items;
- Total in-flight byte limits when payload sizes vary.

A single huge CSV/JSON line or an object with vast fields can cause OOM even when the item count is tiny.

## 5. Ways to Create Backpressure in Java 8

### 5.1. `BlockingQueue.put` / `offer(timeout)`

```java
BlockingQueue<byte[]> queue = new ArrayBlockingQueue<>(4);

// Producer waits if queue is full:
queue.put(ownedChunk);

// Consumer waits if queue is empty:
byte[] item = queue.take();
```

`ArrayBlockingQueue` has a fixed capacity. `put` blocks until space is available; `offer(x,time,unit)` waits up to a timeout and returns `false` on overload. For cancellation, handle interrupts, consumer failure states, and shutdown procedures; never let a producer block forever in `put` if all consumers have died.

### 5.2. Bounded `ThreadPoolExecutor` + `CallerRunsPolicy`

```java
ThreadPoolExecutor workers = new ThreadPoolExecutor(
        2, 2, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(2),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

This executor has two workers and at most two queued tasks. When all workers are busy and the queue is full, `CallerRunsPolicy` executes the rejected task directly on the **thread calling `execute`**. If that thread is the producer, it does the work before reading further: natural backpressure.

**Two important caveats:**

- `CallerRunsPolicy` runs inline, so the callback can block the producer and raise latency for the submitting thread/request; choose it only when that behavior is desired.
- Once the executor **is shut down**, this policy **discards tasks instead of running them**, so it is not a "never lose tasks" promise. Stop intake before shutting down, never submit after shutdown, and define explicit handling for rejected tasks.

`AbortPolicy` is another option: it throws `RejectedExecutionException` when a task cannot be accepted, letting the caller apply timeouts, retries, or spill to a persistent queue. `DiscardPolicy` and `DiscardOldestPolicy` drop data and are rarely appropriate when every record must be processed.

### 5.3. `Semaphore` Limiting Total In-Flight Tasks

A semaphore with N permits can block the producer **before submitting** the next task, covering both running and queued work:

```java
Semaphore limit = new Semaphore(4);
limit.acquire();
try {
    executor.execute(() -> {
        try {
            process(ownedChunk);
        } finally {
            limit.release();
        }
    });
} catch (RejectedExecutionException ex) {
    limit.release();
    throw ex;
}
```

The snippet above **assumes the executor uses a rejection handler that throws `RejectedExecutionException`**, not one that silently discards. Handle task exceptions and cancellation carefully, and never release a permit **twice**. If a policy runs the callback inline and then throws, logic must verify permit ownership properly. A semaphore counts **tasks**; for widely varying payloads, you may need a separate weighted byte budget.

## 6. Estimating Memory Budgets

With `W` workers, maximum queue size `Q`, maximum chunk size `B` bytes, `CallerRuns` running at most one extra task on the producer, and the reader holding one reusable buffer:

```text
payload (estimate) ~ (W + Q + 1 caller task + 1 reader buffer) * B
                     + other library/runtime metadata and buffers
```

For W=2, Q=2, B=8192: the **primary payload** in the demo design is roughly `(2+2+1+1)*8192 = 49152` bytes—**not an exact heap limit**. There are also `BufferedInputStream`, `Runnable` objects, queue internals, JVM/GC overhead, output buffers, OS page cache, and other structures. Verify with a heap profiler and peak-memory measurements rather than treating the formula as an SLA.

The formula holds only when tasks truly retain at most B bytes, the queue is bounded, and no `Future` lists, caches, log buffers, or output staging structures grow without bound.

### 6.1. A Large File May Contain One Huge Record

`BufferedReader.readLine()` can build a massive `String` **before your code ever checks `line.length()`**. For untrusted input, enforce byte/character limits **while the parser consumes incrementally**, rather than checking only after assembling the whole line. For example, a single-line 1 GiB CSV can cause OOM even when processing "line by line".

## 7. Text, UTF-8, and Chunk Boundaries

When a file is **text**, you cannot arbitrarily convert each raw chunk into an independent `String` and concatenate them without accounting for encoding. A UTF-8 character can span multiple bytes, and a chunk boundary can split that code point in half. Calling `new String(chunk, UTF_8)` per block can emit replacement characters or decode errors at boundaries.

### 7.1. Two Proper Choices

**Read line by line** when records have trusted size bounds:

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process each line without holding all lines in a List.
    }
}
```

**`Files.lines` (Java 8)** gives a lazy pipeline, yet **you must close the Stream**:

```java
try (Stream<String> lines = Files.lines(
        path, StandardCharsets.UTF_8)) {
    long count = lines.filter(s -> !s.isEmpty()).count();
}
```

`Files.lines` does not automatically bound single-line length and provides no backpressure if downstream calls `collect(toList())`. If reading a file while a writer modifies it, result semantics can become undefined; use immutable/versioned input files or coordinate writes.

If inputs may contain untrusted long records, use an incremental parser over `Reader`/`CharsetDecoder` enforcing a byte/character cap **before allocating a huge `String`**. `CharsetDecoder` maintains state across byte-buffer boundaries; explicitly handle `underflow`, `overflow`, and malformed input per policy (reject/replace/report).

### 7.2. Binary Files Need No Text Decoding

The complete program in section 11 simply counts ASCII `'A'` bytes; therefore splitting the binary file into 8192-byte chunks does not alter semantics. It **does not pretend to be a CSV/JSON parser**. To parse protobuf, JSON lines, or structured records, carry incomplete record fragments across chunk boundaries and cap the size of that accumulation buffer.

### 7.3. Even a Multi-GB File Can Change While Being Processed

If a file is truncated, appended, or replaced during reading, an upfront `Files.size` is no longer guaranteed to match actual bytes read. Use checksums, versioning/atomic renames, immutable object storage, or a "closed file" contract depending on your system. Never treat file size as a single source of truth when inputs can mutate concurrently.

## 8. `FileChannel`, Transfers, and Memory-Mapped Files

`FileChannel` works well for positional reads, `ByteBuffer` operations, random access, or channel-to-channel transfers. `FileChannel.transferTo` can efficiently copy/transfer files using OS capabilities, yet **never assume it transfers the entire requested amount in a single call**.

```java
long position = 0L;
long size = source.size();
while (position < size) {
    long moved = source.transferTo(position, size - position, target);
    if (moved <= 0L) {
        throw new IOException("Transfer made no progress");
    }
    position += moved;
}
```

This snippet assumes `source` is a readable `FileChannel`, `target` is an appropriate `WritableByteChannel`, and the method can throw `IOException`; when a transfer makes no progress, production code can fall back to buffered copying. Use `long` for offsets. Do not think of `transferTo` as "reading the whole file into the Java heap".

`MappedByteBuffer` provides access to file data via mapped memory, yet mapping **is not free of resource costs**: it involves virtual address space, OS page cache, file lifecycle, unmapping, and mapping size. Never assume `mmap` uses minimal memory or fits every file, especially for a single sequential scan.

`ByteBuffer.allocateDirect` uses off-heap/direct memory, so heap metrics alone may look low while the process runs out of physical memory. Monitor **heap, direct/native memory, and OS page cache** as needed.

## 9. What If Output or DB Is Slow?

If the reader and CPU workers are fast yet each result is sent to a low-throughput DB or network service, memory can pile up **after** the workers:

```text
Disk -> parser -> bounded worker queue -> CPU workers -> [unbounded DB requests]
                                                     -> OOM shifts to downstream layer
```

Backpressure must reach the true sink: bounded output queues, capped in-flight connections/requests, semaphores with byte/task budgets, and timeouts. When writing files, use `BufferedOutputStream`/`BufferedWriter` and write in chunks; do not accumulate the whole output in a `ByteArrayOutputStream` just to write once.

Bounds to consider: batch size, pending write batches, per-operation deadlines, downstream concurrency, disk quotas for spill-to-disk, and reject/quarantine/retry policies with idempotency. Backpressure **does not speed up the destination service**; it stops the system from killing itself when the destination is slow.

## 10. Errors and Lifecycle Are Part of Memory Limits

### 10.1. Do Not Forget to Check Worker Errors

In the demo, workers only count bytes and have virtually no business errors. In production, tasks submitted via `execute` can throw unchecked exceptions on workers; `awaitTermination` **does not rethrow** those exceptions to the reader. Collect errors via `Future`, `CompletionService`, a shared `AtomicReference<Throwable>`, or an explicit error channel.

**Avoid creating another memory bug:** do not store a `List<Future>` for every chunk in a file of hundreds of millions of chunks. Bound pending futures, drain completed futures regularly, or use a shared error signal plus completion counters that do not grow with file size.

### 10.2. What Happens on Mid-File Failure?

If 70% of the file is processed and downstream fails, stop the producer, stop/wait for workers cleanly, decide whether to cancel or finish in-flight tasks, close I/O, and save state/checkpoints at appropriate record boundaries. If rerunning from the beginning after a failure, completed side effects may **duplicate**: you need idempotency/deduplication/checkpoints rather than assuming "reading the file once" equals exactly-once.

For UTF-8 files or long records, a checkpoint at an arbitrary byte offset might land mid-character or mid-record; define how resumption aligns to data boundaries.

### 10.3. Interruption and Timeouts

`BlockingQueue.put/take`, `Semaphore.acquire`, `Future.get`, and `awaitTermination` can be interrupted; never ignore `InterruptedException`. When the current layer cannot propagate it, typically restore the interrupt flag via `Thread.currentThread().interrupt()` and exit per policy. A `Future.get(timeout)` timeout does not automatically cancel underlying I/O or release sockets/files; close sources and cancel tasks explicitly.

`shutdown()` rejects new tasks while letting prior tasks finish; `shutdownNow()` only **requests** interruption and does not guarantee terminating all I/O. Never call `shutdown` before submitting all chunks when using `CallerRunsPolicy`, because tasks submitted after shutdown may be discarded.

## 11. Complete Java 8 Program with Real Backpressure

The example uses a **1,048,576-byte temporary file** (128 chunks × 8192 bytes), generated via `Files.newOutputStream` with pattern `'A','B','A','B'...`. The reader reads and processes chunk by chunk, **copying exact byte counts** before submitting.

The executor has **2 workers**, a queue of at most **2 `Runnable`s**, and `CallerRunsPolicy` upon saturation. After the reader finishes, the program calls `shutdown`/`awaitTermination` and verifies total bytes and `'A'` byte count without assuming processing order. The temp file is deleted in `finally`.

A second test proves **`CallerRuns` truly activates**, independent of random timing: a pool with 1 worker and queue capacity 1; the first worker waits on a latch, the second task fills the queue, and the third task is forced onto the producer thread. Then the latch is released and the pool terminates. This fixed test demonstrates the mechanism rather than measuring throughput.

**Save to file `LargeFileBackpressureDemo.java`.** This is standalone Java source requiring no libraries outside the JDK:

```java
import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.LongAdder;

public class LargeFileBackpressureDemo {
    private static final int CHUNK_BYTES = 8 * 1024;
    private static final int CHUNK_COUNT = 128;

    private static void createSample(Path file) throws IOException {
        byte[] chunk = new byte[CHUNK_BYTES];
        for (int i = 0; i < chunk.length; i++) {
            chunk[i] = (byte) (i % 2 == 0 ? 'A' : 'B');
        }
        try (OutputStream out = Files.newOutputStream(file)) {
            for (int i = 0; i < CHUNK_COUNT; i++) {
                out.write(chunk);
            }
        }
    }

    private static boolean proveCallerRuns() throws InterruptedException {
        CountDownLatch workerStarted = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);
        AtomicBoolean ranOnCaller = new AtomicBoolean(false);
        Thread producerThread = Thread.currentThread();
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(1),
                new ThreadPoolExecutor.CallerRunsPolicy());
        try {
            pool.execute(() -> {
                workerStarted.countDown();
                try {
                    releaseWorker.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });
            if (!workerStarted.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Worker did not start");
            }
            pool.execute(() -> { }); // Occupies the sole slot in the queue.
            pool.execute(() -> ranOnCaller.set(
                    Thread.currentThread() == producerThread));
            releaseWorker.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Proof pool did not terminate");
            }
            return ranOnCaller.get();
        } finally {
            releaseWorker.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("streaming-backpressure-", ".bin");
        try {
            createSample(file);
            LongAdder processedBytes = new LongAdder();
            LongAdder countedA = new LongAdder();
            LongAdder submittedChunks = new LongAdder();

            ThreadPoolExecutor workers = new ThreadPoolExecutor(
                    2, 2, 0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<Runnable>(2),
                    new ThreadPoolExecutor.CallerRunsPolicy());
            try {
                try (InputStream in = new BufferedInputStream(
                        Files.newInputStream(file))) {
                    byte[] reusableBuffer = new byte[CHUNK_BYTES];
                    int size;
                    while ((size = in.read(reusableBuffer)) != -1) {
                        if (size == 0) {
                            continue;
                        }
                        byte[] ownedChunk = Arrays.copyOf(
                                reusableBuffer, size);
                        workers.execute(() -> {
                            long localA = 0L;
                            for (byte value : ownedChunk) {
                                if (value == 'A') {
                                    localA++;
                                }
                            }
                            countedA.add(localA);
                            processedBytes.add(ownedChunk.length);
                        });
                        submittedChunks.increment();
                    }
                }
                workers.shutdown();
                if (!workers.awaitTermination(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Workers did not finish");
                }
            } finally {
                workers.shutdownNow();
            }

            boolean queueEmpty = workers.getQueue().isEmpty();
            boolean callerRunsProof = proveCallerRuns();
            long fileBytes = Files.size(file);
            long processed = processedBytes.sum();
            long countA = countedA.sum();
            long chunks = submittedChunks.sum();

            System.out.println("Input file size: " + fileBytes);
            System.out.println("Chunk bytes: " + CHUNK_BYTES);
            System.out.println("Worker count: 2");
            System.out.println("Queue capacity: 2");
            System.out.println("Submitted chunks: " + chunks);
            System.out.println("Processed bytes: " + processed);
            System.out.println("Count of A: " + countA);
            System.out.println("Queue empty after shutdown: " + queueEmpty);
            System.out.println("CallerRuns at saturation: " + callerRunsProof);

            if (fileBytes != 1_048_576L || chunks != 128L
                    || processed != fileBytes || countA != 524_288L
                    || !queueEmpty || !callerRunsProof) {
                throw new AssertionError("Backpressure demo mismatch");
            }
            System.out.println("Checks passed.");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile on JDK 17+ targeting Java 8 APIs/language, or use JDK 8's `javac`:

```bash
javac --release 8 LargeFileBackpressureDemo.java
java LargeFileBackpressureDemo
```

**Verified stdout on OpenJDK 24:**

```text
Input file size: 1048576
Chunk bytes: 8192
Worker count: 2
Queue capacity: 2
Submitted chunks: 128
Processed bytes: 1048576
Count of A: 524288
Queue empty after shutdown: true
CallerRuns at saturation: true
Checks passed.
```

### 11.1. Program Analysis

- The sample file is **written in 128 iterations** using the same 8 KiB array, never allocating a 1 MiB array upfront. It is just a demo file, not a disk-speed benchmark.
- The reader holds one reusable buffer and creates an `ownedChunk` of exact length `size` for each task. Workers never see the buffer overwritten by the producer.
- The executor uses 2 workers and queue capacity 2. At saturation, `CallerRuns` runs a chunk directly on the producer, preventing unbounded task accumulation.
- `LongAdder` tracks total bytes and `'A'` byte count; updates come from multiple threads, yet the program reads `sum()` **only after all tasks finish**, yielding an exact final result for the static sample file.
- Half the bytes are `'A'` (524,288 of 1,048,576 bytes), and total chunks is 128. Thread names and chunk order are not printed because scheduling order is not guaranteed.
- `proveCallerRuns` uses latches to **ensure** the worker is busy and the queue is full, proving the third task executes on the producer thread. It does not imply every real-world request will run on the caller.
- After all tasks finish, the queue is empty; the temporary file is deleted in `finally` even if checks fail.

**Demo limitation:** workers only count bytes, with no business errors or DB writes. If workers can genuinely fail, include an error-reporting channel and a stop/cancel policy; never treat `awaitTermination` as automatically collecting `Throwable`s from `execute`. When replacing counting with text parsing, manage encoding, record boundaries, and max record size separately.

## 12. Test Matrix Required for Real Data

| Test | What to verify |
| --- | --- |
| File many times larger than heap | Peak memory does not grow linearly with file size |
| Producer faster than consumer | Queue never exceeds capacity; producer slows or rejects per policy |
| Extremely long record or line | Capped **before** allocating a massive object |
| Multi-byte UTF-8 char split across chunk boundary | Decoder preserves state without corrupting characters |
| File ends on partial chunk | Only actual `size` bytes read are processed |
| Input changes mid-read | Snapshot/versioning policy is enforced |
| Worker throws exception | Reader sees error, stops/cleans up, no "false success" |
| Queue full during cancellation | Both producer and consumers have clean exit paths |
| Downstream DB/HTTP writes slowly | No hidden unbounded queue growing downstream |
| Retry after partial processing | Checkpoints/idempotency avoid double counting |
| Process shuts down mid-run | No submissions after shutdown; no silent discards |
| Direct/mapped buffers | Measure native/direct memory too, not just Java heap |

Monitor byte/s throughput, queue depth, producer block duration, running/rejected task counts, GC pauses, heap usage, direct/native memory, I/O time, and downstream p95/p99 latency. Tune batch sizes, queue capacity, worker counts, and timeouts from real workload measurements rather than file size alone.

## 13. API Choices on Newer JDKs

**Java 9+:** `java.util.concurrent.Flow` defines `Publisher`/`Subscriber`/`Subscription`; `Subscription.request(n)` lets consumers **request** `n` more items in a demand-driven model. Still, the API only provides the contract: a buggy producer can still buffer without bound. `Flow` does not exist in Java 8, so **never** copy `Flow` code into a Java 8 restricted project.

**Java 11+:** `HttpClient.sendAsync` provides an asynchronous HTTP API; it also does not automatically bound how many requests you create. If a file reader spawns unbounded HTTP futures, you still need semaphores, rate limits, and backpressure.

**Java 21+:** virtual threads fit many blocking I/O tasks well, yet **do not by themselves bound retained tasks or bytes**. Virtual threads do not replace bounded queues, record-size caps, connection limits, or cancellation policies. For CPU-bound workloads, analyze pooling/parallelism separately.

**In Java 8:** `InputStream`, `BufferedInputStream`, `Files.lines`, `FileChannel`, `ArrayBlockingQueue`, `ThreadPoolExecutor`, and `Semaphore` are sufficient to build memory-bounded streaming pipelines without obsolete APIs.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Files.readAllBytes` on multi-GB files | OOM or array-size limit | Read in buffered chunks |
| `Files.lines` then `collect(toList())` | Still holds whole file in RAM | Process sequentially/streaming without accumulation |
| Forgetting to close `Files.lines` | File-handle leak | Try-with-resources |
| Many tasks with unbounded queue | Backlog and heap grow endlessly | Bounded queue + backpressure |
| Bounded queue with huge items | Memory still overflows | Cap max record/chunk bytes |
| Sharing reusable `byte[]` with workers | Race, overwritten data | `Arrays.copyOf(buffer,n)` |
| Assuming `read` always fills the buffer | Drops/corrupts trailing chunk | Use exact `n` |
| Decoding UTF-8 independently per chunk | Corrupts multi-byte characters | Stateful decoder or proper `Reader` |
| Calling `readLine` then checking line length | Too late for huge lines | Cap size in incremental parser |
| Using `CallerRunsPolicy` after executor shutdown | Tasks are discarded | Stop intake first, check lifecycle |
| Using `DiscardPolicy` for lossless workflows | Silent record loss | Abort/retry/persistent staging |
| Retaining every `Future` in a list | O(N) memory per chunk | Bounded in-flight / drain completions |
| Thinking `awaitTermination` rethrows worker errors | Errors are hidden | Collect errors explicitly |
| Bounding queue before CPU while leaving output queue unbounded | Moves OOM downstream | End-to-end backpressure |
| Calling `transferTo` once assuming full copy | May transfer only part | Loop / fallback on zero progress |
| Using `int` for total file byte count | Overflow | `long` |
| Thinking virtual threads solve memory bounds | Spawning unbounded tasks still OOMs | Explicit byte/task budgets |

## 15. Exercises and Answers

**1.** You have a 6 GiB file with a 512 MiB heap; should you call `Files.readAllBytes`? — No. Read in small chunks and process streaming.

**2.** Is `Files.lines(path).collect(toList())` still memory-bounded? — No. The stream is lazy, yet results are collected without bound.

**3.** The producer reads an 8192-byte buffer, submits to a worker, and keeps reading into the same array; what is wrong? — The worker may read an overwritten array. Copy each chunk or use pooled buffers with safe ownership.

**4.** Queue capacity is 3, and each record can be 200 MiB long. Is the queue truly "small"? — No. You must cap payload size and total bytes.

**5.** When a 2-worker pool and 2-slot queue are full, what does `CallerRunsPolicy` do? — Executes the new task on the thread calling `execute` **if the executor has not shut down**; if already shut down, the policy discards the task.

**6.** How do you make the producer wait until queue space opens instead of rejecting? — `ArrayBlockingQueue.put`; if a deadline is needed, `offer(timeout)`.

**7.** Can a UTF-8 chunk split mid-character be safely decoded into a `String` independently? — No. Use a stateful decoder or a `Reader`.

**8.** Once `ThreadPoolExecutor.awaitTermination` returns `true`, are all workers guaranteed to have succeeded? — No. Check an independent error/result channel.

**9.** What if `FileChannel.transferTo` returns fewer bytes than requested? — Track position and loop/fallback rather than dropping the remainder.

**10.** Do Java 21 virtual threads make an unbounded-byte queue safe? — No. You still need bounds on counts/bytes, downstream, and lifecycle.

## 16. Official Documentation Still Applicable

- [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `readAllBytes`, `readAllLines`, `lines`, `newInputStream`, and resource closing.
- [Oracle Java SE 26 — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): fixed capacity, `put/take/offer`.
- [Oracle Java SE 26 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queues, saturation, thread management, rejection.
- [Oracle Java SE 26 — CallerRunsPolicy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.CallerRunsPolicy.html): caller execution on saturation, discard after shutdown.
- [Oracle Java SE 26 — FileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html): channel read/write, `transferTo`.
- [Oracle Java SE 26 — Flow.Subscription](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.Subscription.html): `request(n)` and consumer demand, **Java 9+ only**.
- [Oracle Java SE 8 — Files](https://docs.oracle.com/javase/8/docs/api/java/nio/file/Files.html), [ThreadPoolExecutor](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.html): runnable Java 8 compatible APIs.

**Conclusion:** To process large files safely, you must **read in bounded chunks or records**, **avoid accumulating all tasks/results**, **apply backpressure at the slowest downstream point**, and budget by **in-flight bytes**, not just item counts. Streaming + bounded queues + proper lifecycle/error handling form a complete design; simply switching `readAllBytes` to `Files.lines` or `supplyAsync` is not enough.
