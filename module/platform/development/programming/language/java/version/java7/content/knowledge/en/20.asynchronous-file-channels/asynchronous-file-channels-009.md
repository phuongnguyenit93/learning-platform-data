# Measuring Benefits by Workload Instead of Assuming Asynchronous Is Always Faster

## 1. Problem Statement and Core Message

In Java, developers can read/write files using **`FileChannel`** or **`AsynchronousFileChannel`**. Upon seeing the word *asynchronous*, an easy assumption often appears:

> "Asynchronous read/write is definitely faster than synchronous read/write."

That assumption is **false as a general rule**.

Asynchrony primarily changes **how an application initiates operations and receives results**, thereby enabling work overlap, allowing multiple requests awaiting I/O, or avoiding blocking a coordinator thread. This can increase throughput or reduce thread demand for certain workloads, yet it also adds overhead from `Future`s, callbacks, thread pools, context switching, buffer management, and queue coordination.

Actual benefit depends on the **workload**, I/O platform, concurrent request count, block size, threading model, filesystem cache state, queue depth, and application goals. A small cached workload can show **synchronous being faster**, whereas a high-latency I/O workload with many independent operations can benefit when enough requests are outstanding.

This lesson belongs to **Asynchronous File Channels** in Java 7 and focuses on methods for **measuring, comparing, and making architectural decisions**, rather than turning API study into an unverified speed claim.

After this lesson, you will be able to:

1. Distinguish "the API does not force the caller to wait" from "the operation finishes faster".
2. Select read/write workloads reflecting real production, including sequential, random, and multiple concurrent requests.
3. Properly define **latency, throughput, IOPS, queue depth, CPU, memory, and p95/p99**.
4. Design a fair comparison between `FileChannel` and `AsynchronousFileChannel`.
5. Read results without confusing **cache/JIT/test harness** performance with storage device performance.
6. Run a **Java 17+** program verifying correctness and measuring multiple configurations.
7. Identify cases favoring async, cases where simple sync is better, and cases needing further measurement.
8. Design production-like experiments before deciding to migrate a system from sync to async.

**Guiding principle:** Never choose `AsynchronousFileChannel` just for its name. First state clearly "which workload, what size, how much concurrency, what CPU budget, what SLA, which storage"; then measure the **exact same work** and verify results.

## 2. Where Do Synchronous and Asynchronous APIs Actually Differ?

### 2.1. `FileChannel`: caller waits until the read call completes

An absolute-position read:

```java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data.bin");

try (FileChannel channel =
        FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    int bytesRead = channel.read(buffer, 0L);
    System.out.println(bytesRead);
}
```

This is an **illustrative in-method snippet with `IOException` handling**; the file must exist, actual length may be under 4096, and `bytesRead` may be `-1` at EOF. `FileChannel.read(buffer,position)` may **block the calling thread** while reading. In exchange, control flow is typically straightforward.

`FileChannel` also has **absolute-position** I/O, so comparisons must not falsely label sync as forced to mutate a shared file cursor. The `read(dst,position)` API does not update the channel's current position.

### 2.2. `AsynchronousFileChannel`: initiating I/O and receiving results later

Pattern using `Future<Integer>`:

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Future;

Path path = Path.of("data.bin");

try (AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    Future<Integer> pending = channel.read(buffer, 0L);

    // The thread can do work NOT depending on buffer here.
    int bytesRead = pending.get();
    System.out.println(bytesRead);
}
```

This is an **illustrative in-method snippet handling `IOException`, `InterruptedException`, and `ExecutionException`**, along with potential I/O initiation errors. `channel.read(buffer,position)` **initiates the request** and returns a `Future`; `pending.get()` may **block the calling thread until completion**.

If code calls `future.get()` immediately after **every** submit, it rarely creates many outstanding operations. That adds an asynchronous/coordination layer without achieving meaningful work overlap.

### 2.3. Overload using `CompletionHandler`

```java
channel.read(buffer, position, requestId,
        new CompletionHandler<Integer, String>() {
            @Override
            public void completed(Integer count, String id) {
                // Handle completion state; inspect count and buffer.
            }

            @Override
            public void failed(Throwable failure, String id) {
                // Report error to owner/caller via thread-safe mechanism.
            }
        });
```

This is **non-standalone illustrative code** because `channel`, `buffer`, `position`, `requestId`, and `CompletionHandler` imports must be declared in the application. Completion handlers receive results from the async channel's thread pool; do not assume callbacks run on the initiating thread, nor assume callbacks complete in submission order.

### 2.4. "Async" does not mean "native kernel non-blocking on every OS"

Per Java contract, `AsynchronousFileChannel` is associated with a **thread pool** to handle events/dispatch completions. Providers may implement it using different OS mechanisms; the API does not promise every operation uses a pure native async syscall or consumes zero threads in the implementation layer.

Therefore, the overhead of:

- `Future`/`CompletionHandler`,
- dispatching tasks onto the thread pool,
- scheduling and context switching,
- callback management,
- data synchronization and ownership,
- provider queue-depth limits,

can become substantial when file data already sits in the page cache or I/O operations are tiny.

**Async's advantage is structuring concurrency and avoiding blocking the caller, not guaranteeing each read takes fewer nanoseconds.**

## 3. Before Benchmarking: Define the Question to Answer

Do not start with "which API is faster?". Replace it with a measurable question:

- "Reading 4 KiB from thousands of random offsets on an SSD with 32 concurrent requests, how do throughput and p99 latency change?"
- "Workers currently wait on `FileChannel.read` without doing other work; if switched to async, does total elapsed time for a realistic batch drop?"
- "For a 1 GiB file read sequentially, does async pipelining beat sync reading with a 1 MiB buffer?"
- "If one service thread serves many read sessions, can we reduce blocked threads while still meeting SLA?"
- "With high-latency remote storage, what `inFlight` level strikes the balance between throughput and p99?"
- "When checksumming/parsing after each block read, can computation overlap I/O, or does it become the new bottleneck?"

### 3.1. Identify the priority goal

| Goal | What to Measure | What Not to Infer |
| --- | --- | --- |
| Increase completed requests per second | Operations/s or IOPS with correctness | Async always raises throughput |
| Transfer more bytes | MiB/s or GiB/s | Fast reads from page cache equal real SSD speed |
| Reduce user-facing latency | End-to-end p50/p95/p99 and timeouts | Simply reducing `read` time suffices |
| Reduce blocked threads | Thread count, blocked time, scheduler activity | Fewer threads means less CPU |
| Keep CPU low | CPU time/%, context switches, GC | Async uses no CPU |
| Protect memory | Bounded queue, buffer count × bytes, allocation rate | Increasing `inFlight` infinitely is good |
| Finish before deadline | Deadline violations/error rate | High throughput always improves p99 |
| Correctness and durability | Byte count, checksum, errors/partial I/O, `force` on write | Fast benchmark with wrong bytes is valid |

A good design may trade slightly lower throughput for better p99 and lower variance. Conversely, batch applications may accept higher single-task latency to maximize total throughput. **No single metric is optimal for every scenario.**

## 4. How Does Workload Shape Async's Benefit?

| Workload | Characteristics | Why Measure Separately |
| --- | --- | --- |
| Sequential read of one large file | Increasing offsets, relatively large blocks | Read-ahead/page cache may already make simple sync highly effective |
| Random read of small blocks | Each request at a different offset | IOPS/queue depth matters; multiple outstanding ops can help some storage |
| Many tiny files | Open/close/metadata can dominate cost | Bottleneck may not be in `read` |
| Many independent files read | Multiple requests can run concurrently | Async helps structure concurrency, though sync worker pool is also a baseline |
| Read then parse/decompress | I/O interleaved with CPU | Can overlap independent work; CPU may become the bottleneck |
| Sequential write | Large byte stream, OS write cache | Must separate write-accept speed from true durability |
| Random write, overwrites | Multiple offsets, potential conflicts | Must handle ordering/ownership, checksums, flush |
| Mechanical HDD | High seek latency on random access | Deep queues can increase seeking, not guarantee speedup |
| NVMe SSD | Supports many outstanding requests | Can exploit concurrency if stack/provider/hardware support it |
| Network filesystem | Latency, caching, network limits | Pools, round trips, tail latency, and contention become critical |
| Hot data in page cache | Almost zero device waiting | Async overhead can represent a large fraction |
| Data exceeding RAM/cache | Many real device reads | Completely different results from warm cache |
| Mostly small requests, occasional large ones | Skewed size distribution | p99 and fairness can degrade under deep queues |

**Never let a single workload speak for all workloads.** Measuring 4 KiB random reads cannot support conclusions for 1 MiB sequential backups; measuring a 4 MiB temp file read repeatedly certainly cannot substitute for a cold-cache benchmark on a dataset larger than RAM.

### 4.1. Pending request depth — `inFlight`

Suppose an application submits independent async reads:

```text
depth=1:
submit A -> wait A -> submit B -> wait B -> submit C -> wait C

depth=4:
submit A,B,C,D -> collect completions -> submit next batch
```

`depth=4` keeps multiple I/O operations outstanding, yet also requires multiple independent buffers and can raise queue/thread-pool pressure. Once storage or CPU is saturated, increasing depth only increases **queue wait time** and p99.

Test levels such as `1, 2, 4, 8, 16, 32` within environment limits; do not assume `32` is inherently better than `8`.

### 4.2. Never compare serial sync against async depth=32 and conclude "the API is faster"

If sync runs one thread with one request at a time while async has 32 simultaneous requests, the test changed **both the API and the concurrency**. Seeing higher async throughput cannot separate the effect of asynchrony from the effect of multiple outstanding requests.

Include a third baseline:

- **Sync serial:** one `FileChannel`, one worker.
- **Sync concurrent:** multiple workers using `FileChannel.read(ByteBuffer,position)` or an equivalent concurrent sync design.
- **Async concurrent:** `AsynchronousFileChannel`, same outstanding request count and same resource limits.

Only when comparing at equal concurrency, identical data, and equivalent conditions can you speak about **API cost/benefit** separate from concurrency.

## 5. Key Metrics and Formulas

### 5.1. Byte throughput

If a batch successfully reads `B` bytes in `T` seconds:

\[
\text{Throughput (MiB/s)}=\frac{B}{1024^2 \times T}
\]

Use **MiB** (1 MiB = 1,048,576 bytes) when dividing by `1024²`; if reporting decimal `MB/s`, divide by `1,000,000`. Do not mix the two units when comparing.

For instance, 40 MiB in 2 seconds gives **20 MiB/s**. Yet if those 40 MiB were read from cache, the figure is not the disk's physical bandwidth.

### 5.2. IOPS and operations/s

\[
\text{Operations/s}=\frac{\text{Completed operations}}{\text{Measurement duration (seconds)}}
\]

When every operation is a single 4 KiB read, operations/s approximates **application-call-layer IOPS**. However, **do not automatically equate it** with actual I/Os sent to the SSD: page cache, read-ahead, and providers may coalesce/split requests.

If one logical request comprises multiple `read` calls due to partial completions, decide whether to count **logical requests** or **physical/API read calls**, and stick to a consistent definition.

### 5.3. Latency of a single request

Suppose a request starts at `t0` and finishes at `t1`:

\[
L=t_1-t_0
\]

State **boundaries** explicitly:

- **Submission-to-completion latency:** from when the application submits `read` until the callback/`Future` completes.
- **Queue + I/O + validation latency:** from when the request enters the application queue until bytes are verified and ready for the next step.
- **End-to-end user latency:** from receiving the user task until returning the response, including queueing, I/O, CPU, serialization, network, and other steps.

A benchmark that only times `Future.get()` **after the operation has already been running for a while** misses the portion of operation time prior to `get()`. Use a consistent start timestamp to measure full latency.

### 5.4. p50, p95, and p99

Given `N` durations **of individual requests**, sort them and compute percentiles:

- **p50:** 50% of requests have latency no greater than roughly this percentile.
- **p95:** level not exceeded by roughly 95% of requests.
- **p99:** reflects the latency tail, critical under strict SLAs.

**Never take "the median of five whole-batch run times" and call it "p50 request latency".** They are different statistical quantities: one is **run-level elapsed time**, while the other is the **request-level latency distribution**.

With few observations, p99 estimates are unstable. Serious p99 measurement requires enough requests, controlled repetition, and tracking outliers/retries.

### 5.5. CPU, GC, threads, and context switches

Wall-clock time alone cannot explain costs:

- `ThreadMXBean`/profilers can measure per-thread CPU time where supported.
- JFR (Java Flight Recorder), GC logs, and OS metrics help observe allocation, GC pauses, thread scheduling, and file I/O per platform support.
- Track **live thread counts**, blocked threads, pool queues, callback latency, contention, and outstanding buffer counts.
- Higher throughput paired with surging CPU or heavier GC may not be worthwhile for a service needing stable resources.

**Never claim "async uses less CPU" merely because application threads aren't waiting in `Future.get()`**; work may simply shift onto the provider's thread pool.

### 5.6. Error rate and completeness

A valid performance benchmark must verify:

- Expected logical operation count == actually completed count.
- Bytes read/written, EOF, and partial completions were handled correctly.
- ByteBuffers were never mutated or reused while I/O was outstanding.
- Received data matches expected offsets/bytes via appropriate checksum/validation.
- Timeouts, cancellations, interrupted waits, and channel closes were handled transparently.
- Failed requests were never silently dropped to inflate throughput.

**Fast but reading wrong data is not a performance victory.**

## 6. Queueing: Why Does Concurrency Have a Saturation Point?

Consider a system where every I/O passes through an application queue, the async provider's thread pool, the filesystem cache, and the storage device.

At low load, increasing concurrent requests can **keep the device busy**. Once arrival rate exceeds sustainable completion capacity, backlog grows:

```text
incoming requests
       |
       v
bounded application queue
       |
       v
in-flight budget / semaphore
       |
       v
AsynchronousFileChannel + provider thread pool
       |
       v
OS/filesystem/cache/storage
       |
       v
completion -> validation -> response
```

If the application keeps submitting unboundedly once the device is saturated:

- Throughput may **stop increasing**.
- p95/p99 typically risk rising due to long queues.
- Memory grows with buffer counts and Future/request state.
- The callback/worker pool can become a bottleneck.
- Timeouts may rise; cancellations can add extra overhead.
- Closing/shutdown leaves more unfinished work.

### 6.1. Little's Law for guidance, not blind application

In a stable system, a commonly used relationship is:

\[
L=\lambda W
\]

Here `L` is the average number of requests in the system, `λ` is the arrival/completion rate (requests/second), and `W` is the average time a request spends in the system.

For example, at 500 requests/second with an average residence time of 0.02 seconds, average concurrency is roughly `10` requests. This is a **steady-state estimate**, not a promise that setting queue depth=10 is always optimal.

With bursts, unstable backlogs, heavy p99 tails, or saturation, measure the actual distribution and backpressure policy. Never substitute averages for tail-latency SLAs.

### 6.2. Bounded in-flight and buffer budgets

If each async request uses its own 64 KiB `ByteBuffer` and the application permits 128 outstanding requests, **the payload capacity of those buffers alone** is 8 MiB, excluding Futures, metadata, caches, pools, and helper objects. With larger buffers or unbounded requests, memory usage can spike rapidly.

Enforce **buffer ownership**: reuse a buffer only after its associated request has genuinely completed, not right after submission or when a waiter times out.

## 7. Process for Designing a Fair Benchmark

### 7.1. State a hypothesis, don't just collect numbers

A testable hypothesis:

> For 1,000 independent 4 KiB read requests on a dataset larger than RAM and storage supporting multiple concurrent requests, async depth=8 may improve throughput over sync serial; however, attributing the gain to async requires comparing against sync concurrent depth=8.

Words like **"may"**, "when", and explicit conditions matter: outcomes are not predetermined.

### 7.2. Ensure the exact same amount of work

Across variants:

- Same file content and same total bytes.
- Same offset list, sequential/random order using a fixed seed when controlling that factor.
- Same block size and partial-read handling.
- Same verification of result bytes.
- Same concurrency level when comparing "API vs API"; if varying queue depth, document it clearly.
- Same intended cache state (warm or cold) and specified pool/resource lifecycle.
- Same output/logging behavior (ideally no logging inside the timed region).
- Do not change block size, checksum algorithm, and thread count simultaneously and credit the entire difference to async.

### 7.3. Separate setup from the timed section

A microbenchmark intending to measure reads alone should **exclude** from the timed region:

- Creating fixtures and writing the initial file.
- Generating random offset lists.
- Reading environment configuration or starting the JVM.
- Printing per-request logs.
- Creating a temp directory per read.
- Opening/closing channels, **unless open/close lifecycle is specifically what you intend to measure**.

If production opens and closes a file per task, an end-to-end benchmark **must include open/close**. If production keeps channels open long-term, steady-state benchmarks should open channels before the timed section. Those two tests answer two different questions.

### 7.4. JIT warmup and execution order

An initial run can include class loading, JVM/JIT compilation, and thread pool initialization overhead. You must:

1. Warm up every variant.
2. Run multiple measurement rounds after warmup.
3. Rotate or alternate variant execution order to limit one mode from always benefiting from cache/JIT at the end.
4. Report the distribution across runs rather than cherry-picking one pretty sample.
5. For serious microbenchmarking, consider JMH, forked JVMs, and proper blackholes/dead-code-elimination guards; **file read/write still requires caution regarding page cache and I/O environment**.

In the runnable example below, there is a warmup and **five measurement rounds**, rotating the three modes' order. This is a **methodology demo**, not a conclusive production performance suite.

### 7.5. Caching: warm-cache and cold-cache are two distinct workloads

If you create a 4 MiB file and read it repeatedly in a JVM, the data very likely stays in the **OS page cache**. Then measured MiB/s may primarily reflect:

- Copying from cache and API overhead;
- Callback/Future/scheduler costs;
- CPU caches and OS optimizations;
- JIT/allocators and short-duration timing.

That is **not wrong** if production also routinely reads hot cached data. Yet never use it to publish NVMe drive throughput or draw conclusions about cold data on a network share.

Measuring cold-cache requires **defining and controlling data state** per environment: sufficiently large datasets, preparation methods, filesystem/OS behavior, and appropriate permissions. Flushing system-wide caches on shared machines just for benchmarking is discouraged, and creating a new filename does not guarantee 100% cold-cache reads.

### 7.6. Record the system environment

At minimum record:

- JDK version/build/vendor, OS, and Java runtime options.
- Filesystem type and actual storage (SSD/HDD/NAS/network mount).
- Fixture size and its ratio to RAM/page cache.
- CPU cores, memory, and cgroup/VM/container limits if any.
- External load / antivirus / indexing and concurrent tasks.
- Thread pool configuration, worker count, `inFlight`, and buffer memory.
- Read/write pattern, block size, offset distribution, dataset, and seed.
- Warmup rounds, measurement rounds, and wall-clock vs CPU timing.
- Errors, timeouts, and completion rate.

Never use benchmark numbers from a laptop as a performance specification for a production server without validating on the target environment.

## 8. Java 17+ Test Suite — Comparing Identical Data Without Hardcoded Conclusions

The example **`WorkloadDrivenIoBenchmark.java`** performs:

1. Creates a **4 MiB** temp file consisting of **1,024 blocks × 4,096 bytes**, containing markers tied to block index.
2. Prepares two workloads: **sequential** reads and **fixed-seed shuffled** reads.
3. Opens **`FileChannel`** and **`AsynchronousFileChannel`** on the same file in READ mode.
4. Compares three approaches: **sync serial**, **async depth=1**, and **async depth=8**.
5. For each workload, runs each approach once for warmup and correctness verification.
6. Runs **5 measurement rounds**, rotating the order of the three modes.
7. Uses `System.nanoTime()` to compute **elapsed time of the entire read batch**, not individual request latencies.
8. Checks marker bytes at block start/near-start/end, an overall fingerprint, and total bytes read.
9. Prints the **median of the five batch times** in milliseconds; this result is **not per-request p50 latency**.
10. Closes both channels and deletes the temp file.

This is a **small educational benchmark**: good for seeing results contradict the "async is always faster" slogan, yet insufficient for claiming an API is universally faster or that the storage device achieves the throughput measured on a cached dataset.

### 8.1. Complete code: `WorkloadDrivenIoBenchmark.java`

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Random;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class WorkloadDrivenIoBenchmark {
    private static final int BLOCK_BYTES = 4096;
    private static final int BLOCKS = 1024;
    private static final int DEPTH = 8;
    private static final int ROUNDS = 5;

    record Sample(long nanos, long bytes, long fingerprint) {}
    record Pending(int index, long offset,
                   ByteBuffer buffer, Future<Integer> future) {}

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    private static void createFixture(Path file) throws IOException {
        try (FileChannel ch = FileChannel.open(file, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.allocate(BLOCK_BYTES);
            for (int index = 0; index < BLOCKS; index++) {
                buffer.clear();
                for (int j = 0; j < BLOCK_BYTES; j++) {
                    buffer.put((byte) (index + j));
                }
                buffer.putInt(0, index);
                buffer.flip();
                long offset = (long) index * BLOCK_BYTES;
                while (buffer.hasRemaining()) {
                    int wrote = ch.write(buffer, offset + buffer.position());
                    if (wrote <= 0) {
                        throw new IOException("Could not populate fixture");
                    }
                }
            }
        }
    }

    private static int[] order(boolean random) {
        int[] indices = new int[BLOCKS];
        for (int i = 0; i < BLOCKS; i++) indices[i] = i;
        if (random) {
            Random generator = new Random(1_234_567L);
            for (int i = indices.length - 1; i > 0; i--) {
                int j = generator.nextInt(i + 1);
                int temp = indices[i];
                indices[i] = indices[j];
                indices[j] = temp;
            }
        }
        return indices;
    }

    private static long validateAndFingerprint(ByteBuffer data, int index) {
        check(data.remaining() == BLOCK_BYTES,
                "Incomplete block " + index);
        check(data.getInt(0) == index,
                "Wrong marker at " + index);
        check(data.get(4) == (byte) (index + 4),
                "Wrong sample at " + index);
        check(data.get(BLOCK_BYTES - 1) ==
                (byte) (index + BLOCK_BYTES - 1),
                "Wrong end marker at " + index);
        return (long) index * 1_000_003L
                + Byte.toUnsignedInt(data.get(4)) * 257L
                + Byte.toUnsignedInt(data.get(BLOCK_BYTES - 1));
    }

    private static long expectedFingerprint(int[] indices) {
        long sum = 0;
        for (int index : indices) {
            sum += (long) index * 1_000_003L
                    + Byte.toUnsignedInt((byte) (index + 4)) * 257L
                    + Byte.toUnsignedInt(
                            (byte) (index + BLOCK_BYTES - 1));
        }
        return sum;
    }

    private static Sample synchronous(FileChannel ch, int[] indices)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(BLOCK_BYTES);
        long fingerprint = 0;
        long begin = System.nanoTime();
        for (int index : indices) {
            buffer.clear();
            long offset = (long) index * BLOCK_BYTES;
            while (buffer.hasRemaining()) {
                int read = ch.read(buffer, offset + buffer.position());
                if (read <= 0) {
                    throw new IOException("Unexpected EOF/no progress");
                }
            }
            buffer.flip();
            fingerprint += validateAndFingerprint(buffer, index);
        }
        return new Sample(System.nanoTime() - begin,
                (long) indices.length * BLOCK_BYTES, fingerprint);
    }

    private static Sample asynchronous(
            AsynchronousFileChannel ch,
            int[] indices, int depth) throws Exception {
        ByteBuffer[] buffers = new ByteBuffer[depth];
        for (int i = 0; i < depth; i++) {
            buffers[i] = ByteBuffer.allocate(BLOCK_BYTES);
        }
        long fingerprint = 0;
        long begin = System.nanoTime();
        for (int base = 0; base < indices.length; base += depth) {
            List<Pending> pending = new ArrayList<>(depth);
            for (int slot = 0;
                 slot < depth && base + slot < indices.length;
                 slot++) {
                int index = indices[base + slot];
                ByteBuffer buffer = buffers[slot];
                buffer.clear();
                long offset = (long) index * BLOCK_BYTES;
                pending.add(new Pending(
                        index, offset, buffer, ch.read(buffer, offset)));
            }
            for (Pending request : pending) {
                int read = request.future().get(10, TimeUnit.SECONDS);
                if (read <= 0) {
                    throw new IOException("Unexpected EOF/no progress");
                }
                ByteBuffer buffer = request.buffer();
                while (buffer.hasRemaining()) {
                    Future<Integer> more = ch.read(
                            buffer, request.offset() + buffer.position());
                    int additional = more.get(10, TimeUnit.SECONDS);
                    if (additional <= 0) {
                        throw new IOException("Unexpected EOF/no progress");
                    }
                }
                buffer.flip();
                fingerprint += validateAndFingerprint(
                        buffer, request.index());
            }
        }
        return new Sample(System.nanoTime() - begin,
                (long) indices.length * BLOCK_BYTES, fingerprint);
    }

    private static void verify(
            Sample s, int[] indices, long expected) {
        check(s.bytes() ==
                (long) indices.length * BLOCK_BYTES, "byte count");
        check(s.fingerprint() == expected, "data fingerprint");
        check(s.nanos() > 0, "nonpositive elapsed time");
    }

    private static double medianMillis(long[] samples) {
        long[] ordered = samples.clone();
        Arrays.sort(ordered);
        return ordered[ordered.length / 2] / 1_000_000.0;
    }

    private static void runCase(
            String label, FileChannel sync,
            AsynchronousFileChannel async,
            int[] indices) throws Exception {
        long expected = expectedFingerprint(indices);

        verify(synchronous(sync, indices), indices, expected);
        verify(asynchronous(async, indices, 1), indices, expected);
        verify(asynchronous(async, indices, DEPTH), indices, expected);

        long[][] trials = new long[3][ROUNDS];
        for (int round = 0; round < ROUNDS; round++) {
            for (int turn = 0; turn < 3; turn++) {
                int mode = (round + turn) % 3;
                Sample s = switch (mode) {
                    case 0 -> synchronous(sync, indices);
                    case 1 -> asynchronous(async, indices, 1);
                    default -> asynchronous(async, indices, DEPTH);
                };
                verify(s, indices, expected);
                trials[mode][round] = s.nanos();
            }
        }

        System.out.println("workload = " + label
                + ", ops = " + indices.length
                + ", blockBytes = " + BLOCK_BYTES);
        System.out.printf(Locale.ROOT,
                "sync serial median = %.3f ms%n",
                medianMillis(trials[0]));
        System.out.printf(Locale.ROOT,
                "async depth=1 median = %.3f ms%n",
                medianMillis(trials[1]));
        System.out.printf(Locale.ROOT,
                "async depth=" + DEPTH + " median = %.3f ms%n",
                medianMillis(trials[2]));
        System.out.println("fingerprint verified = true");
    }

    public static void main(String[] args) throws Exception {
        Path fixture = Files.createTempFile(
                "java-async-workload-", ".bin");
        try {
            createFixture(fixture);
            check(Files.size(fixture) ==
                    (long) BLOCKS * BLOCK_BYTES, "fixture size");
            System.out.println("fixture bytes = "
                    + Files.size(fixture));
            try (FileChannel sync =
                         FileChannel.open(
                                 fixture, StandardOpenOption.READ);
                 AsynchronousFileChannel async =
                         AsynchronousFileChannel.open(
                                 fixture, StandardOpenOption.READ)) {
                runCase("sequential", sync, async, order(false));
                runCase("shuffled", sync, async, order(true));
            }
            System.out.println("checks = PASS");
        } finally {
            Files.deleteIfExists(fixture);
        }
        System.out.println("cleanup = done");
    }
}
```

Compile and run with **JDK 17+**:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 WorkloadDrivenIoBenchmark.java
java WorkloadDrivenIoBenchmark
```

### 8.2. Results of one actual run in the test environment

Below is the **stdout of one verified successful run on Windows/JDK 17, default filesystem**. These millisecond numbers **are not fixed outputs**: they will change across machines, CPU loads, filesystems, JDKs, and even between two runs on the same machine.

```text
fixture bytes = 4194304
workload = sequential, ops = 1024, blockBytes = 4096
sync serial median = 2.574 ms
async depth=1 median = 15.652 ms
async depth=8 median = 5.930 ms
fingerprint verified = true
workload = shuffled, ops = 1024, blockBytes = 4096
sync serial median = 2.849 ms
async depth=1 median = 14.933 ms
async depth=8 median = 5.888 ms
fingerprint verified = true
checks = PASS
cleanup = done
```

Results **in this single run**:

- All three configurations passed data verification.
- Synchronous serial reading had the lowest median batch time across both workloads.
- Async depth=8 beat async depth=1, yet remained slower than sync serial on this **4 MiB** fixture.
- There is no basis to claim this ranking holds on NVMe under heavy load, network filesystems, applications interleaving CPU work, or datasets larger than RAM.
- There is no basis to treat MiB/s derived from these numbers as physical device throughput; the small file may reside in page cache.

**This is the core message of the topic:** without measuring, you do not know which option fits; measuring **once** and ignoring real workloads is still not enough for production decisions.

### 8.3. Why do these three configurations **not** prove async is slower than sync in general?

The comparison is designed to teach methodology, with deliberate limitations that must be stated explicitly:

1. Dataset is only **4 MiB**, very likely **warm-cache**.
2. `FileChannel` runs on **one thread**, whereas async depth=8 has multiple outstanding requests; concurrency levels are not equalized.
3. The async variant calls `Future.get` in **submission order**, risking *head-of-line blocking* if a later request completes before the first.
4. Async depth=8 submits **per batch**, without a continuous sliding window refilling slots the instant a request completes.
5. Neither **per-I/O** p50/p99 nor CPU time, GC, pool queues, or context switches were measured.
6. No sync thread-pool baseline at depth=8 was included.
7. Block size, dataset size, read/write ratio, producer count, and external load were not varied.
8. A freshly created temp file had 4 MiB written right before benchmarking, warming the cache for reads.
9. Median spans only five rounds; data is insufficient for long-term stability conclusions.
10. **Channel open/close** was not benchmarked, as this measures steady-state reads rather than end-to-end request lifecycle.

The experiment remains valid to **verify runnable code, observe relative overhead on a concrete fixture, and teach how to interpret results**. For architectural decisions, expand it using the experiment matrix in later sections.

### 8.4. Why does the code check for partial reads?

Even when a read requests 4096 bytes, the result can transfer **fewer than the available bytes**. Hence both sync and async check `buffer.hasRemaining()` and keep reading at `offset + buffer.position()` until the block is full or an error occurs.

With `AsynchronousFileChannel`, one `Future<Integer>` completing only guarantees **that single read** finished; if bytes remain missing, the code submits the next read after completion. Never use the same `ByteBuffer` for two simultaneously outstanding operations. Each batch slot has its own buffer, reused **only after the entire batch has completed**.

### 8.5. Why use `get(10, TimeUnit.SECONDS)`?

The 10-second timeout is a **test safety bound per Future read**, preventing the demo from hanging forever if the provider/storage stalls. It does not mean async automatically cancels the request after 10 seconds. In production, timeouts must be paired with state machines, cancellation policies, buffer management, and cleanup; do not ignore an operation that might complete late.

### 8.6. Why not take p99 from this program?

The code times **1024 blocks as a batch**, with **five timing samples** per variant. `medianMillis` is the median of **five batch durations**, not p50 request-level latency. For request p95/p99, record timestamps for **each logical I/O** (including queue wait per definition) across many more observations.

### 8.7. Is the fingerprint check sufficient for production integrity?

No. The code checks an `int` marker at block start, one byte near the start, the last byte, and a summed fingerprint — enough to catch many offset/partial-read bugs in the fixture, yet **not a cryptographic digest and does not verify every byte of every block**.

For a critical storage system, benchmarks need stronger checksums or full-payload comparison alongside byte counts and semantic correctness. Never treat the illustrative fingerprint passing as proof no byte could ever be wrong.

## 9. Advanced Benchmark Design: Multi-Worker Synchronous Baseline

To separate **API** impact from **concurrency** impact, include a concurrent sync group with matching `inFlight`.

One design approach:

1. Create an `ExecutorService` with `N` workers.
2. For each index, submit a `Callable` reading one block via positional `FileChannel.read(buffer,offset)`, ensuring each task has its own `ByteBuffer` or a pool buffer with clear ownership.
3. Bounded submission: permit at most `N` or an equivalent limit outstanding.
4. Use `CompletionService`, `Future`, or another mechanism to collect results and replace completed requests with new ones.
5. Do not log inside the timed region; apply equivalent checksum/validation.
6. Run alongside the async depth=`N` group using the same offset list and CPU/storage resources.
7. Compare throughput, p95/p99, CPU, thread count, and memory footprint.

Illustrative skeleton:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorCompletionService;

ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    ExecutorCompletionService<Long> completed =
            new ExecutorCompletionService<>(pool);

    // Submit tasks reading one block via FileChannel positional read,
    // keeping at most 8 tasks outstanding and collecting completed results.
    // Each task must own its own buffer; never write concurrently to one buffer.
} finally {
    pool.shutdown();
}
```

This is an **in-method outline**, not complete runnable code: tasks, channel, offset list, and result collection/`awaitTermination` must be supplied. It simply sketches how to build the baseline rather than pretending a few lines form a fair comparison.

**Important point:** `FileChannel` supports positional I/O and is thread-safe per contract; however, an implementation might serialize certain operations and storage itself can limit concurrency. Benchmarks must measure **in reality** rather than assuming eight sync threads equal exactly eight concurrent kernel-level I/Os.

## 10. Improving Async Measurement: Collecting by Completion, Not Submission

The full program uses batches of depth=8 and awaits Futures **in submission order**. That design is easy for beginners to follow, yet can introduce *head-of-line blocking* on the collecting thread.

Suppose:

```text
t=0: submit A, B, C, D
t=2: B completes
t=3: C completes
t=4: D completes
t=20: A completes

Ordered Future.get: waits for A until t=20 before collecting B/C/D.
Completion-driven: collects B/C/D at t=2,3,4 and can submit new requests.
```

These timestamps are **hypothetical algorithm illustrations**, not actual measurements of a specific JVM/device.

When an application has many independent requests, try a **completion-driven sliding window** design:

- Pre-allocate up to `depth` buffers/request states.
- Submit the initial `depth` requests.
- Each `completed` callback verifies bytes/partial reads, records the result, and **returns the buffer to the pool** once no longer outstanding.
- When a logical request finishes, submit the next request to keep outstanding count near the target.
- If an operation fails/times out, update state and coordinate cleanup without losing buffer ownership.
- Use `Semaphore`/bounded queues if producers can submit faster than consumers/devices drain.
- Avoid blocking callback threads on heavy CPU work or a `Future.get()` waiting on another callback in the same pool.

An anti-pattern is submitting millions of `channel.read(...)` calls at once just to "leverage async". That consumes large amounts of heap, creates huge queues, and worsens tail latency.

### 10.1. Callback pattern with ownership responsibility

```java
channel.read(buffer, offset, requestId,
        new CompletionHandler<Integer, String>() {
            @Override
            public void completed(Integer count, String id) {
                // Check count; if partial, schedule remainder.
                // Once logical request finishes, safely return buffer to pool.
                // Forward result to application layer via thread-safe mechanism.
            }

            @Override
            public void failed(Throwable error, String id) {
                // Mark error, safely reclaim request state/buffer,
                // notify owner of cause, update in-flight quota.
            }
        });
```

This is a **conceptual skeleton** with undefined variables, not a complete program. Do not release the buffer right after `channel.read` returns; only do so once the operation has definitely completed and no async operation retains a reference.

### 10.2. Completion order is not guaranteed

`AsynchronousFileChannel` can have multiple outstanding requests; **execution order and callback order are not guaranteed** to match initiation order. If an application writes multiple overlapping regions in the same file, coordinate ordering and data correctness explicitly — do not rely on "submitted A then B, so A definitely finishes writing before B".

## 11. Workload-Based Experiment Matrix

A representative test plan can vary dimensions independently:

| Dimension | Example Levels | What to Record |
| --- | --- | --- |
| I/O operation | Read, write, mixed | Ratios, sync/durability policy |
| Access pattern | Sequential, random, clustered, hot set | Seed and offset distribution |
| Block size | 4 KiB, 16 KiB, 64 KiB, 1 MiB | Bytes/read, allocation budget |
| Dataset size | 4 MiB, 1 GiB, larger than cache | Size relative to RAM |
| Concurrency | 1, 2, 4, 8, 16, 32 | Actual in-flight and thread count |
| File count | 1 file, a few files, many small files | Open/close and metadata |
| Storage | Local SSD, HDD, NAS, remote mount | Cache, baseline latency/throughput |
| Cache state | Warm, cold-like, mixed | Data prep and repetition |
| CPU work | I/O only, checksum, parse, transform | Whether CPU and I/O can overlap |
| Runtime config | Default async pool, controlled executor | Worker count and queues |
| Duration | Warmup, steady state, burst | Intervals and outliers |
| Correctness | Byte count, checksum, errors/timeouts | Never discard failed requests |

This is an **experiment-design matrix**, not advice to run the full Cartesian product if resources are limited. Pick combinations reflecting real load and isolate each factor under study.

### 11.1. Priority scenarios

**Scenario A — random small-block reads, large dataset:** evaluate IOPS, queue depth, p99, and CPU. Async may help if storage/pools handle many outstanding requests; yet concurrent sync must still be baselined.

**Scenario B — sequential read of a large file:** evaluate MiB/s, block size, read-ahead/cache, thread count, and CPU. A simple sequential `FileChannel` read may already perform well, or a mapped/transfer strategy (when fitting) may be better.

**Scenario C — many tiny files:** evaluate total open/read/close and metadata time. If file lookup/permission/metadata dominates, swapping read APIs alone may have minimal effect.

**Scenario D — I/O interleaved with CPU:** measure end-to-end time when processing block A while reading B. If CPU dominates runtime, adding I/O concurrency may not raise throughput.

**Scenario E — writes requiring durability:** include proper `force`/flush policy per contract, rather than calling write and declaring success before data is committed as required. Async vs sync comparisons must share the **same durability guarantee**.

**Scenario F — network storage:** measure round-trips, tail-latency variance, queue depth, timeouts, and recovery. Conclusions from cached local files may not apply at all.

### 11.2. Same disk, different offset distributions

A uniform-random benchmark across the whole file differs from a workload with a **10% hot dataset** or 90% of requests hitting a few blocks. Storage caches/I/O schedulers and concurrency behave very differently. If production has skew, reproduce that skew rather than just running one `Collections.shuffle`.

### 11.3. Separating reads vs writes

Writing data involves factors distinct from reading:

- The OS may accept writes into page cache and flush to storage later.
- When a write callback/Future completes does not necessarily match the **durability** level required by the application.
- `AsynchronousFileChannel.force(boolean)` and `FileChannel.force(boolean)` push data/metadata to the device per contract, adding cost with platform-dependent guarantees.
- Overlapping offset writes cause nondeterminism in completion ordering.
- Files may grow during measurement, adding metadata/allocation noise.

Never measure "sync with `force` after every write" against "async without `force`" and claim async is faster — the two runs lack equivalent guarantees.

## 12. Interpreting Results Scientifically

### 12.1. Small differences may just be noise

If two modes have very close medians and heavily overlapping run-to-run distributions, evidence is insufficient to declare a winner. Increase duration, rounds, environmental control, test on target hardware, and evaluate confidence/variance per goal.

Never pick a single lowest sample and label a mode "fastest"; that may just be luck from caching or scheduling.

### 12.2. Amdahl's Law: optimizing I/O cannot fix every bottleneck

If only 20% of real end-to-end time is spent in the I/O you plan to optimize, even shrinking that I/O nearly to zero cannot cut total time by more than 20% under a simple ideal model. CPU, network, serialization, locks, and DB steps remain.

Conceptually:

\[
S_\text{overall}=\frac{1}{(1-f)+f/s}
\]

where `f` is the optimizable fraction of time and `s` is the speedup of that portion. If I/O accounts for a small share, switching to async can add complexity for little overall gain.

### 12.3. Async can aid concurrency even when one operation is not faster

A thread must monitor multiple reads, process other requests, and handle results as I/O completes. There, async helps **avoid blocking the thread** while other work exists, even if single-I/O latency equals or exceeds sync.

**Do not measure the wrong thing:** If the goal is freeing request-handling threads, metrics must include blocked thread count, end-to-end throughput, and p99 service latency, not solely single-block read duration.

### 12.4. Concurrent sync also has real value

A `FileChannel` + worker pool model using positional reads is often **easier to reason about and debug**. In an application with moderate concurrency, a sync pool can meet SLA with less complexity than async callbacks. Weigh:

- Ease of implementation, cancellation, and exception propagation.
- Clear resource ownership.
- Heap/CPU impact.
- Queue bounds under overload.
- Debugging, tracing, profiling, and p99.
- Stability across OS/JDK/providers.

Never optimize solely for milliseconds on one benchmark while ignoring operability and maintainability.

## 13. Common Performance-Measurement Mistakes

| Mistake | Why It Misleads | Fix |
| --- | --- | --- |
| "Async is faster by default" | API model does not guarantee lower I/O time | Form workload-based hypotheses, measure |
| Comparing sync serial vs async depth=32 | Changed both API and concurrency | Add concurrent sync baseline |
| Calling `Future.get()` right after each submit | Only one request outstanding | Pipeline / CompletionHandler where appropriate |
| Submitting unbounded Futures | Raises memory/queue, tail latency | Bounded in-flight, backpressure |
| Not checking bytes read | Partial read/EOF fakes "fast" benchmark | Read fully or report errors |
| Reusing ByteBuffer before completion | Data race / corruption | One buffer per outstanding request |
| Logging every block inside timed section | Console I/O dwarfs file I/O | Record metrics outside timing |
| Creating fixture inside timed section | Compares setup write cost, not just reads | Separate setup and measurement |
| Skipping warmup | Class loading/JIT/pool startup pollute results | Warm up, run multiple rounds |
| Always running sync before async | Cache/JIT favors whichever runs later | Rotate/randomize execution order |
| 4 MiB dataset labeled "measuring SSD speed" | Likely entirely cached | Label warm-cache; large dataset for cold-like |
| Mixing MB/s with MiB/s | Different byte divisors | State units explicitly |
| Calling batch median p50 I/O latency | Different observation set | Instrument per-request latency |
| Ignoring p99 | High throughput can hide bad tail latency | Capture latency distribution |
| Not measuring CPU/GC | Hidden scheduling/allocation costs | Use JFR / OS metrics |
| Single-run benchmark | Highly sensitive to noise and outliers | Repeat, track median/variance |
| Different bytes/offsets read or written | Different workloads | Same fixture, seed, and data |
| Comparing flushed writes vs unflushed writes | Different durability | Standardize durability policy |
| Calling partial buffer check a full hash | Can miss corrupted bytes | Use full checksum/digest when needed |
| Assuming completion order equals submit order | Async does not guarantee completion order | Use request IDs and coordinator |
| Blocking callbacks with heavy compute | Saturates completion threads | Offload to appropriate pool |
| Dropping errors/timeouts from results | Counts only lucky successes | Report success/error/deadline rates |
| Disabling GC or clearing OS caches recklessly | Unrealistic environment or harmful side effects | Controlled, authorized benchmarking |
| Running with erratic background load | System noise | Isolate / record background load |
| Not testing on production storage | Other environments do not carry over | Benchmark on real target storage |
| Measuring only microseconds | Ignores open/close, parsing, queues, retries | Include end-to-end tests |
| Changing JVM flags/pools unrecorded | Unreproducible results | Record config and versions |
| Closing before async tasks finish | Missing results / cancellations | Manage lifecycle and outstanding work |

## 14. Questions to Analyze Once Data Is Collected

A decision to switch to `AsynchronousFileChannel` should answer:

1. On representative workloads, how much did **throughput** improve? How does it compare to concurrent sync at the **same concurrency**?
2. Did **end-to-end p95/p99** improve or worsen under higher concurrency?
3. How much did CPU/GC/thread-pool overhead grow? Did a new bottleneck appear in the callback executor?
4. When decreasing/increasing block size, does the trend hold?
5. When dataset grows beyond cache, does the conclusion reverse?
6. Under storage background load or network jitter, what is the timeout rate?
7. Are byte correctness, partial reads, buffer ownership, and cleanup verified?
8. On cancellation/shutdown, which requests might complete late? Any buffer/resource leaks?
9. If only part of a workload benefits, can async be applied **selectively** instead of rewriting the whole system?
10. Is operational complexity acceptable relative to the measured performance gain?

**A good decision may be not changing the API.** If `FileChannel` meets SLA with low CPU, simple operations, and async fails to improve representative metrics, keeping sync is completely sound.

## 15. Self-Study Exercises with Answers

### Exercise 1 — Fast cache reads

A demo creates a 4 MiB file, measures 20 consecutive runs, and finds sync faster than async. Can you conclude async is slower on every system?

**Answer:** No. Data is very likely in page cache, making Future/pool overhead stand out. Conclusions hold only for the measured workload/environment; generalizing requires appropriate datasets, storage, concurrency, and metrics.

### Exercise 2 — Future does not create concurrency by itself

A `for` loop calls `channel.read(buffer,offset).get()` on each iteration. Why might there be no meaningful async gain?

**Answer:** Each request is awaited to completion before the next is submitted; only about one request is ever outstanding. Pipelining or coordinating multiple independent requests is needed to test concurrency gains.

### Exercise 3 — Fair comparison

Sync uses one thread while async submits 16 reads in parallel. Async is 2x faster. Can the difference be attributed to the async API itself?

**Answer:** No. Concurrency changed. You need a concurrent sync baseline using multiple workers and equivalent outstanding limits.

### Exercise 4 — Calculating MiB/s

Reading 80 MiB in 4 seconds yields how many MiB/s?

**Answer:** `80 / 4 = 20 MiB/s`. Ensure all 80 MiB actually completed and 4 seconds is the defined measurement window.

### Exercise 5 — Request p50 vs run duration

Running a benchmark five times and taking the median duration of reading 1,024 blocks: do you have p50 I/O latency?

**Answer:** No. That is the median **batch run duration**, not the latency distribution of the 1,024 logical requests. Per-request p50/p99 requires timing individual requests with clear boundaries.

### Exercise 6 — Queue depth

Async depth=16 yields nearly the same throughput as depth=8, while p99 spikes sharply and memory rises. Should you always pick 16 for "more requests"?

**Answer:** No. Higher depth can push the system into saturation/queueing. Pick the balance point across throughput, p99, CPU, and memory per SLA; depth=8 may be better.

### Exercise 7 — Buffer memory

With 64 pending requests each holding a 128 KiB ByteBuffer, what is the buffer payload memory alone?

**Answer:** `64 × 128 KiB = 8,192 KiB = 8 MiB`, excluding objects, queues, Futures, heap overhead, and caching.

### Exercise 8 — Partial read

`channel.read(buffer,position)` completes with 2,048 bytes when the buffer needs 4,096. Can that count as a completed 4,096-byte block?

**Answer:** No. You must continue reading the remaining bytes or report EOF/error. Never count desired bytes as read bytes when an operation completes only partially.

### Exercise 9 — Callback ordering

Submit write A then write B to the same byte region. Can you be sure callback A arrives before B and the final file contains B's data?

**Answer:** No. Async does not guarantee completion order matches submission order. Coordinate dependent writes and establish clear ownership/ordering.

### Exercise 10 — Cold cache

Can a benchmark run right after writing a 4 MiB temp file claim to measure cold-disk read speed?

**Answer:** No. The newly written fixture is likely already in the OS page cache. Cache/dataset control requires explicit preconditions and stating limitations.

### Exercise 11 — I/O vs CPU bottleneck

An application spends 80% of its time parsing data and only 20% reading files. Cutting file read time in half guarantees doubling total application speed?

**Answer:** No. Under a simple model, total time drops from `0.8+0.2=1` to `0.8+0.1=0.9`, roughly `1/0.9 ≈ 1.11x` faster, not 2x. Real numbers may vary due to overlap/waiting.

### Exercise 12 — Heavy async callback

The `completed()` callback parses a massive file directly on the callback executor. What is the risk?

**Answer:** Occupies completion-handling threads for a long time, potentially blocking other completions and lowering throughput. Keep callbacks lean and hand off tasks to bounded/backpressured workers with clear ownership.

### Exercise 13 — Sampled checksum

A benchmark checks only 3 bytes per block and prints "verified". Does that prove the entire payload is 100% accurate?

**Answer:** No. Sampling spots misses errors in unchecked bytes. When full integrity is required, use full-payload hashing/checksums or full byte comparisons and verify semantics.

### Exercise 14 — Future timeout

`future.get(100,MILLISECONDS)` times out. Is it certain the operation stopped or the buffer can be reused right away?

**Answer:** No. Waiter timeout does not auto-cancel the operation. The buffer may still be in use by I/O; manage completion/cancellation/cleanup per lifecycle.

### Exercise 15 — Channel open cost

The real application opens a file, reads 1 KiB, and closes it per request. Does a benchmark measuring only `read` on an already-open channel represent the full request?

**Answer:** No. You must also measure end-to-end open/read/close, as lifecycle overhead can dominate tiny-file workloads.

### Exercise 16 — Choosing architecture

After multiple representative runs, a sync thread pool of 8 matches async depth=8 in throughput, achieves lower p99, and is easier to operate. Must you still choose async?

**Answer:** No. Keep sync since it meets SLAs better on the real workload. Async is a design tool, not an end in itself.

### Exercise 17 — Device-speed claims

A cached 4 MiB file is read at a computed rate of many GiB/s. Does that prove the physical SSD hits that speed?

**Answer:** No. That is likely memory-copy throughput from OS page cache. Separate cold/warm runs, use datasets exceeding cache, and measure real device I/O when needed.

### Exercise 18 — Choosing the right metric

A service has a p99 SLA under 100 ms. Async boosts total operations/s by 20% while raising p99 from 80 ms to 180 ms. Is this an overall improvement?

**Answer:** No. Despite higher throughput, it **violates the p99 SLA**. You must trade off, lower depth, add backpressure, or choose another configuration.

## 16. Checklist Before Deciding to Use AsynchronousFileChannel

- [ ] Described the real workload: file sizes, offset distribution, block size, read/write mix, concurrency.
- [ ] Distinguished **avoiding caller blocking** from **reducing I/O completion time**.
- [ ] Included a serial `FileChannel` baseline, and a concurrent sync baseline when testing multi-outstanding async.
- [ ] Used identical data, total bytes, offset lists, validation, and resource limits.
- [ ] Bounded `inFlight` / queues and memory buffer budgets.
- [ ] Avoided calling `Future.get()` right after every submit when measuring pipelining benefits.
- [ ] Accounted for Future-order head-of-line blocking vs completion-driven windows.
- [ ] Benchmarked warm-cache and workloads representative of real storage/datasets.
- [ ] Warmed up every variant, rotated order, and ran multiple measurement rounds.
- [ ] Recorded JDK, OS, filesystem, storage, page cache, CPU load, pool config, and runtime flags.
- [ ] Measured throughput in explicit MB/s or MiB/s without mixing units.
- [ ] Measured per-request p50/p95/p99 separately without confusing batch median with request latency.
- [ ] Measured CPU/GC/thread count/context switches/buffer memory and error/timeout rates.
- [ ] Handled partial reads/writes, EOF, and never reused buffers while I/O was pending.
- [ ] Did not discard failed results when computing throughput or comparisons.
- [ ] For writes, enforced identical durability/`force` policies across variants.
- [ ] Did not assume async callbacks complete in submission order.
- [ ] Did not block callback threads with heavy work.
- [ ] Used data verification strong enough for business correctness.
- [ ] Included end-to-end tests with open/close/parse/queue if production does those steps.
- [ ] Tested on the exact storage environment used in production.
- [ ] Framed conclusions conditionally by workload, SLA, maintenance, and reliability, **never claiming async is always faster**.
- [ ] Noted Java NIO.2 API dates from Java 7; full example uses modern Java `record`/`switch` expressions and compiles with `--release 17`.

## 17. Official References

- [Java SE 17 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): Future/CompletionHandler, thread pools, positional I/O, multiple outstanding operations, and lack of guaranteed completion order.
- [Java SE 17 — FileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): positioned read/write, synchronous I/O, and channel structure.
- [Java SE 17 — ByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): position, limit, remaining, flip/clear, and lifecycle responsibility when using buffers.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM code microbenchmarking harness; requires additional filesystem/cache controls when benchmarking real I/O.
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic clock for elapsed durations; do not use as epoch timestamps.

## 18. Conclusion

**`AsynchronousFileChannel` is not automatically faster than `FileChannel`.** It changes the model of **initiating I/O and receiving results**, allowing multiple outstanding operations and helping the caller schedule other work while waiting. Performance benefits appear only when the workload, queue depth, thread pool, storage, and application truly exploit that concurrency; asynchronous overhead can also make a small cached benchmark run slower.

Reliable conclusions come from **representative workloads, fair baselines, accurate byte verification, warmup, and multiple measurement rounds**, examining **throughput, p95/p99, CPU, GC, memory, tail latency, and errors**. The executed Java 17 example demonstrated that in **one specific test environment**, serial sync outperformed async depth=1 and depth=8 on a 4 MiB file; that illustrates measurement methodology, not a universal rule.

Decide based on SLAs, correctness, and operational cost: sometimes async fits serving many independent I/Os or overlapping CPU work; sometimes a simple, stable sync worker pool delivers equal effectiveness. What you should never do is choose an architecture solely for the word "asynchronous".
