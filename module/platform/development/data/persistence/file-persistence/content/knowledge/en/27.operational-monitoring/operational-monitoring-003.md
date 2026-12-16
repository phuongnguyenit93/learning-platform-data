# Measuring Read, Write, Sync, and Lock Wait Times

A file store can be slow for many different reasons: requests waiting in a queue, threads waiting for a lock, the filesystem processing reads/writes, the storage device completing a sync, or the application encoding and validating data. If you measure only the total duration of a storage call, you cannot tell whether to optimize queuing, contention, batch size, or storage.

Operational monitoring must separately measure read, write, sync, and lock wait times while keeping an end-to-end measurement for the full request. These intervals must use a monotonic clock, have explicit units, be aggregated into histograms and percentiles, and be cross-referenced with throughput, byte counts, I/O errors, and queue state.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, measurements must accurately reflect Java NIO operations such as `Path`/`Files`, `FileChannel`, `force`, `FileLock`, append-only logs, atomic replacement, backup, and recovery. This lesson covers where to place measurement points, how to implement instrumentation in Java, how to choose metrics, and how to interpret data to pinpoint bottlenecks.

## 1. Which operational questions should measurements answer?

A useful measurement suite must answer:

- How long does a read take, and how many bytes does it read?
- How long does a write take, how many bytes does it write, and how many partial writes occur?
- How much of total write latency is spent in `force`?
- How long do threads wait for a lock before entering the critical section?
- Once acquired, how long is the critical section held?
- How long do requests wait in the queue before a writer processes them?
- How many records and bytes are in a commit batch?
- How do p95/p99 latencies change as load increases?
- Do I/O errors, force failures, and lock timeouts rise alongside latency?

Do not use a single metric to answer every question. Total latency evaluates the caller's experience; per-stage metrics pinpoint the cause.

## 2. Breaking down request latency

A write request may pass through these stages:

~~~text
Request arrives
      |
      v
Queue wait
      |
      v
Lock wait
      |
      v
Encode / validate
      |
      v
File write
      |
      v
Force / sync
      |
      v
Commit bookkeeping
      |
      v
ACK caller
~~~

End-to-end latency is the duration from when a request is received until the caller receives the result. Stage timers are sub-intervals of the processing flow. Some stages may run concurrently or overlap; do not sum all stage histograms to infer end-to-end latency.

For read requests, measure queue wait, lock wait, file open/lookup, read call, decode, and total time to return the result. For backups, separately measure snapshot pinning, copying, verification, and publishing.

## 3. Distinguishing latency, throughput, and wait time

| Concept | Common unit | Meaning |
|---|---|---|
| Latency | ms or s | Time for one request to complete |
| Throughput | request/s or byte/s | Amount of work completed in an interval |
| Queue wait | ms or s | Time a request waits before being processed |
| Lock wait | ms or s | Time a thread waits to acquire a lock |
| Lock hold | ms or s | Time a thread holds a lock |
| I/O service time | ms or s | Time a read/write call runs |
| Sync time | ms or s | Time for force or durability operations |
| Queue depth | requests or bytes | Pending work |

High latency does not necessarily mean slow storage. If queue wait or lock wait rises while read/write service time stays stable, the bottleneck may lie in contention or writer processing capacity.

## 4. Using System.nanoTime to measure duration

Measure duration within the same JVM using `System.nanoTime()`:

~~~java
long started = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - started;
~~~

`nanoTime` provides a monotonic time source suitable for measuring elapsed time between two points. Do not use `System.currentTimeMillis()` to measure latency because wall clocks can jump due to NTP synchronization, manual adjustments, or system configuration changes.

Use the difference between two `nanoTime` values only within the same process. Do not write `nanoTime` to files to compare across processes or after restarts. If you need log timestamps, use `Instant` or wall clock separately; if you need duration, use `nanoTime`.

## 5. Measuring with try/finally

Timers must record both successes and failures:

~~~java
long started = System.nanoTime();
boolean success = false;
try {
    performRead();
    success = true;
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.readDuration.record(elapsed);
    if (success) {
        metrics.readSuccess.increment();
    } else {
        metrics.readFailure.increment();
    }
}
~~~

Do not record timers only when operations succeed. If slow failures, timeouts, or permission failures are excluded from histograms, dashboards will portray latency as better than reality.

Metric recording in `finally` must be lightweight, thread-safe, and must not throw exceptions that mask the original I/O error. A failing metrics system must never alter data write outcomes.

## 6. Setting read measurement boundaries

For a read request, distinguish:

1. Queue wait time before a worker picks up the request.
2. Lock wait time if synchronization with writers or recovery is needed.
3. Time to open the channel or resolve the file if on the request path.
4. Time spent in read calls, including partial reads.
5. Time to decode, verify checksums, and validate the record.
6. Total time from receiving the request to returning the result.

Do not include file open time in read-call duration if your goal is to isolate syscall/channel I/O. Measure open duration as a separate metric and keep total request latency to assess real-world impact.

## 7. Example measuring a read loop and byte count

The example below measures the total duration of a read loop and total bytes read:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;

static long readFullyMeasured(
        ReadableByteChannel channel,
        ByteBuffer target,
        StorageMetrics metrics) throws IOException {

    long started = System.nanoTime();
    long bytesRead = 0;
    boolean success = false;
    try {
        while (target.hasRemaining()) {
            int count = channel.read(target);
            if (count < 0) {
                throw new EOFException("Truncated record");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
            bytesRead += count;
        }
        success = true;
        return bytesRead;
    } finally {
        metrics.readLoopNanos.record(System.nanoTime() - started);
        metrics.readBytes.add(bytesRead);
        metrics.readOperations.increment();
        if (success) {
            metrics.readSuccess.increment();
        } else {
            metrics.readFailure.increment();
        }
    }
}
~~~

This snippet assumes `StorageMetrics` is an application-defined metrics adapter. It measures the entire read loop rather than each individual `channel.read`. If you need call counts or partial reads, add counters for read calls and short reads. Do not attach paths, record IDs, or transaction IDs as metric labels.

## 8. Measuring individual reads and partial reads

To identify providers or workloads causing many partial reads, measure each call:

~~~java
long callStarted = System.nanoTime();
int count;
try {
    count = channel.read(buffer);
} finally {
    metrics.readCallNanos.record(System.nanoTime() - callStarted);
}

metrics.readCalls.increment();
if (count > 0) {
    metrics.readBytes.add(count);
    if (buffer.hasRemaining()) {
        metrics.partialReadCalls.increment();
    }
}
~~~

In this example, ensure `count` is used only after the call returns normally. Production code can use a `success` flag or separate error handling. Count partial reads consistently: for example, a positive read that did not fill the requested buffer.

Partial reads are not errors. This counter helps characterize I/O behavior and verify that the read loop works properly.

## 9. Setting write measurement boundaries

A write request may include:

- Queue wait.
- Lock wait.
- Encoding and checksum calculation.
- `FileChannel.write` calls.
- File force.
- Journal/manifest updates.
- Caller ACK.

Measure the write loop and `force` separately. If only the entire write method is measured, slow `force` calls can be mistaken for slow writes. If group commit is used, one `force` call can serve multiple requests; record batch size to interpret per-request cost accurately.

## 10. Example measuring a write loop

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static long writeFullyMeasured(
        FileChannel channel,
        ByteBuffer source,
        long position,
        StorageMetrics metrics) throws IOException {

    long started = System.nanoTime();
    long bytesWritten = 0;
    boolean success = false;
    try {
        while (source.hasRemaining()) {
            int count = channel.write(source, position);
            if (count < 0) {
                throw new IOException("Write returned negative value");
            }
            if (count == 0) {
                throw new IOException("Write made no progress");
            }
            position += count;
            bytesWritten += count;
        }
        success = true;
        return position;
    } finally {
        metrics.writeLoopNanos.record(System.nanoTime() - started);
        metrics.writeBytes.add(bytesWritten);
        metrics.writeOperations.increment();
        if (success) {
            metrics.writeSuccess.increment();
        } else {
            metrics.writeFailure.increment();
        }
    }
}
~~~

This is a positional write. If a shared channel position is used, ensure a single writer owns the channel or synchronization is in place. If a write fails partway through, `bytesWritten` indicates the bytes reported as accepted by write calls; it does not prove those bytes are durable.

## 11. Measuring force separately

`force` is a crucial durability boundary. Measure `force` duration and success/failure outcome:

~~~java
static void forceMeasured(
        FileChannel channel,
        boolean metadata,
        StorageMetrics metrics) throws IOException {

    long started = System.nanoTime();
    boolean success = false;
    try {
        channel.force(metadata);
        success = true;
    } finally {
        metrics.forceNanos.record(System.nanoTime() - started);
        metrics.forceCalls.increment();
        if (success) {
            metrics.forceSuccess.increment();
        } else {
            metrics.forceFailure.increment();
        }
    }
}
~~~

`force(true)` requests synchronizing both file content and metadata per the `FileChannel` contract. `force(false)` requests synchronizing content only; choose the mode according to durability policy. Metrics should record the mode using a low-cardinality label, such as `metadata=true/false`.

Force duration can fluctuate sharply depending on filesystem, cache, device, byte volume, and other pending requests. A low average does not rule out a very high p99.

## 12. Measuring lock wait and lock hold separately

Lock wait is the time from requesting a lock until acquiring it. Lock hold is the time from acquiring the lock until releasing it.

These two metrics answer different questions:

- High wait: contention, long critical sections, or too many workers competing for the same lock.
- High hold: code holds the lock too long, blocking other threads.

Do not merge these two intervals into a single lock duration. If a lock is acquired before I/O and held across `force`, hold time includes I/O and sync; evaluate whether that is intentional design or an overly broad critical section.

## 13. Example measuring FileLock wait and hold

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runWithMeasuredLock(
        Path lockPath,
        StorageMetrics metrics,
        RunnableWithIo action) throws IOException {

    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        long waitStarted = System.nanoTime();
        final FileLock lock;
        try {
            lock = channel.lock();
        } catch (IOException | RuntimeException acquisitionFailure) {
            metrics.lockWaitFailureNanos.record(
                    System.nanoTime() - waitStarted);
            metrics.lockAcquisitionFailure.increment();
            throw acquisitionFailure;
        }
        long acquiredAt = System.nanoTime();
        metrics.lockWaitNanos.record(acquiredAt - waitStarted);

        try (lock) {
            action.run();
        } finally {
            metrics.lockHoldNanos.record(System.nanoTime() - acquiredAt);
        }
    }
}

@FunctionalInterface
interface RunnableWithIo {
    void run() throws IOException;
}
~~~

This example measures wait time to acquire the lock and duration from acquisition until the scope ends. It assumes nothing releases the lock early inside `action`. If `channel.lock()` throws an `IOException` or runtime error before acquiring the lock, the example records `lockWaitFailure` and `lockAcquisitionFailure` separately; it does not record the attempt as a successful acquisition. Using try-with-resources with an existing resource variable requires Java 9 or newer.

`FileLock` is advisory on many platforms: all processes must adhere to the same protocol. Measuring wait time does not prove the lock provides correct semantics on network filesystems.

## 14. Measuring tryLock and lock timeouts

With `tryLock`, total wait time includes retry attempts and backoff intervals:

~~~text
start wait
  |
  +--> tryLock -> unavailable -> backoff
  |
  +--> tryLock -> unavailable -> backoff
  |
  +--> tryLock -> acquired
  |
record wait duration and attempts
~~~

Record all of:

- Total lock wait duration.
- Attempt count.
- Acquisition success/failure.
- Timeout count.
- Lock hold duration.

Do not spin continuously when a lock is busy. Use bounded backoff or a blocking lock API per policy. Timeouts must be computed using a `nanoTime` deadline so wall-clock adjustments do not affect them.

## 15. Measuring queue wait

Record the enqueue timestamp and compute duration when a worker picks up the request:

~~~java
record QueuedWrite(WriteRequest request, long enqueuedAtNanos) {}

static QueuedWrite enqueue(WriteRequest request) {
    return new QueuedWrite(request, System.nanoTime());
}

static void onDequeued(QueuedWrite queued, StorageMetrics metrics) {
    long wait = System.nanoTime() - queued.enqueuedAtNanos();
    metrics.queueWaitNanos.record(wait);
}
~~~

This example uses a `record`, requiring Java 16 or newer; on older versions, use an immutable class. `nanoTime` values are valid only within the same JVM. Do not serialize `enqueuedAtNanos` to disk or send it across hosts for comparison. If requests cross IPC boundaries, each process must measure stage durations where it owns them.

Rising queue wait while write/force times stay stable usually indicates producers outpacing writers or limited worker concurrency.

## 16. Histograms and percentiles

Latency usually has a skewed distribution: most requests are fast, while a small fraction are very slow. Averages fail to describe tail latency.

| Statistic | Interpretation |
|---|---|
| p50 | Half of requests complete no slower than this value |
| p90 | 90% of requests complete no slower than this value |
| p95 | 95% of requests complete no slower than this value |
| p99 | 99% of requests complete no slower than this value |
| p99.9 | The very slow tail |
| max | Slowest case in the window |

Histograms maintain distributions across buckets to approximate percentiles. Buckets must be detailed enough around the target SLA and tail of interest. Cumulative histograms in metrics systems normally use monotonically increasing buckets; do not sum or average percentiles across instances to compute a fleet-wide percentile.

## 17. Why averages can mislead

Suppose 990 requests take 2 ms and 10 requests take 500 ms. The average may appear quite low, yet a subset of callers experiences very high latency. Looking only at averages masks tail latency.

Track at least p50, p95, and p99 for read, write, force, lock wait, and end-to-end requests. In low-traffic systems, p99 over a short window can be unstable; combine longer-window histograms, sample counts, and max.

Do not compare percentiles between two windows with vastly different sample counts without inspecting the counts.

## 18. Simple Java histogram example

The following example uses fixed buckets, suitable for illustrating how to record durations without retaining every sample:

~~~java
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

final class NanoHistogram {
    private static final long[] UPPER_BOUNDS = {
            10_000L,
            50_000L,
            100_000L,
            500_000L,
            1_000_000L,
            5_000_000L,
            10_000_000L,
            50_000_000L,
            100_000_000L,
            500_000_000L,
            1_000_000_000L,
            Long.MAX_VALUE
    };

    private final LongAdder[] buckets =
            new LongAdder[UPPER_BOUNDS.length];
    private final LongAdder count = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();
    private final LongAccumulator maxNanos =
            new LongAccumulator(Long::max, 0L);

    NanoHistogram() {
        for (int i = 0; i < buckets.length; i++) {
            buckets[i] = new LongAdder();
        }
    }

    void record(long durationNanos) {
        long value = Math.max(0L, durationNanos);
        count.increment();
        totalNanos.add(value);
        maxNanos.accumulate(value);

        for (int i = 0; i < UPPER_BOUNDS.length; i++) {
            if (value <= UPPER_BOUNDS[i]) {
                buckets[i].increment();
                return;
            }
        }
    }

    long count() {
        return count.sum();
    }

    long totalNanos() {
        return totalNanos.sum();
    }

    long maxNanos() {
        return maxNanos.get();
    }

    long[] bucketCounts() {
        long[] result = new long[buckets.length];
        for (int i = 0; i < buckets.length; i++) {
            result[i] = buckets[i].sum();
        }
        return result;
    }
}
~~~

The buckets in this example are discrete: each sample increments only the first bucket whose upper bound covers it. The last bucket is an overflow bucket. If exporting in a cumulative histogram format like Prometheus, the adapter must compute running sums across discrete buckets in order before exporting; do not emit the discrete bucket array directly as cumulative. Snapshotting `LongAdder`s during concurrent writes is not transactionally consistent; this is a commonly accepted trade-off for telemetry. Production systems should use proven metrics libraries or equivalent adapters rather than building an entire registry, exporter, and percentile engine from scratch.

## 19. Choosing buckets based on SLA

Buckets should cover:

- Normal latency ranges.
- Target p95/p99 thresholds.
- Regions near timeouts.
- Abnormally slow cases.

For example, if the write p99 SLA is 100 ms, you need fine-grained buckets around 50–200 ms. Buckets of only 1 ms, 1 s, and 10 s will not aid diagnosis near the SLA.

Do not reuse the exact same bucket layout across every metric if read, force, and lock wait operate on very different scales. Choose buckets according to units and expected distributions, then tune with real data.

## 20. Metric names and units

Metric names should indicate operation and unit:

| Suggested metric | Type | Meaning |
|---|---|---|
| storage_read_duration_seconds | Histogram | Read request or read loop duration |
| storage_read_call_duration_seconds | Histogram | Single `channel.read` call duration |
| storage_read_bytes_total | Counter | Total bytes read successfully |
| storage_write_duration_seconds | Histogram | Write loop duration |
| storage_write_bytes_total | Counter | Total bytes accepted by write calls |
| storage_force_duration_seconds | Histogram | Force duration |
| storage_force_failures_total | Counter | Force failure count |
| storage_lock_wait_seconds | Histogram | Time waiting to acquire lock |
| storage_lock_hold_seconds | Histogram | Time holding lock |
| storage_lock_acquisition_failures_total | Counter | Failed or interrupted lock acquisitions |
| storage_queue_wait_seconds | Histogram | Time requests wait in queue |
| storage_queue_depth | Gauge | Number of queued requests |
| storage_queue_bytes | Gauge | Total queued bytes |
| storage_partial_reads_total | Counter | Reads returning partial data |
| storage_partial_writes_total | Counter | Writes consuming partial buffers |

In Prometheus-based systems, durations are usually exported in seconds; internally the application can record nanoseconds and convert in the adapter. Never mix milliseconds and seconds in the same metric.

## 21. Counting bytes and operations alongside latency

Latency without data size can be misleading. A 100-byte write and a 20 MiB write have very different profiles.

Track:

- Operations per second.
- Bytes per second.
- Average bytes per operation.
- Batch records and batch bytes.
- Read/write calls per logical request.
- Force calls per committed request.
- Partial read/write ratios.

Throughput can be derived from monotonically increasing counters. When comparing two windows, use identical units and account for counter resets on process restart.

## 22. Measuring group commit properly

In group commit, multiple requests share a single `force` call:

~~~text
Request A ----\
Request B -----+--> Batch write --> force once --> ACK A, B, C
Request C ----/
~~~

Measure:

- Requests per batch.
- Total batch bytes.
- Batch write duration.
- Batch force duration.
- Per-request queue wait.
- Per-request end-to-end latency.
- Requests ACKed after successful force.

Do not attribute a single `force` duration as though each request performed its own `force`. You can compute amortized sync cost for analysis, while keeping the actual `force` call metric separate.

## 23. Measuring lock wait by lock type

A store may have several locks:

- Store-wide writer lock.
- Per-segment lock.
- Snapshot pin/retention lock.
- Recovery lock.
- Index update lock.

Attach a `lock_type` label with a finite set of values. Do not use full lock file paths or transaction IDs as labels because label cardinality will grow over time.

If lock wait rises only on the recovery lock, the problem differs from the writer lock. Dashboards should distinguish operation/lock classes while keeping cardinality low.

## 24. Measuring critical sections and detecting prolonged lock holds

In addition to a lock hold histogram, emit a warning when hold time exceeds a threshold. Diagnostic logs should include:

- Lock type.
- Duration.
- Operation class.
- Process instance ID.
- Thread name or thread ID in logs, not as a metric label.
- Sampled correlation ID if needed.

Do not log every successful lock acquisition under high load. Log threshold breaches or sample a small percentage. When locating the thread holding a lock, use Java Flight Recorder or thread dumps to inspect stacks.

## 25. Measuring queue depth and backpressure

Queue wait and queue depth must be viewed together:

- Queue depth rising, queue wait rising: writers cannot keep up with producers.
- Queue depth low while lock wait high: contention occurs after dequeue.
- Queue depth low, force time high: storage sync may be the bottleneck.
- Queue depth rising alongside batch size: batching may be absorbing bursts, though p99 must be checked.

Bound queues by both count and bytes. When a queue is full, count rejects/blocks/timeouts and record producer wait latency if the API applies backpressure.

## 26. Measuring encoding, checksums, and decoding

CPU can be a bottleneck even when I/O durations are low. Separate stages:

- Payload encoding.
- Header/length serialization.
- Checksum computation.
- Compression/encryption.
- Decoding and validation.

If total write latency is high while `FileChannel` write and force times are low, inspect encode/checksum or queue wait. Do not blame the disk for every delay simply because the module handles data persistence.

## 27. Distinguishing application latency from device latency

Timers around `FileChannel.read`/`write` measure how long the Java call takes to return. They do not directly measure physical device time per request.

Kernel caches, page caches, filesystem journaling, writeback, remote filesystems, and device queues all affect results. `force` typically waits for work to be flushed to storage per the contract, though details vary by provider and platform.

Combine application metrics with:

- OS disk utilization and queue depth.
- Volume IOPS and throughput.
- Filesystem errors.
- CPU, GC pauses, and thread scheduling.
- Network latency when using remote filesystems.
- Java Flight Recorder to observe thread blocking.

## 28. Correlation and tracing

When a request passes through multiple stages, traces or structured logs can link:

~~~text
request received
queue entered / dequeued
lock requested / acquired
write started / completed
force started / completed
commit recorded
ACK sent
~~~

There is no need to create a separate span for every syscall under all workloads. You can create a span per request and events for key stages, or sample slow requests. Put correlation IDs in traces/logs, not in metric labels.

## 29. Cardinality and sensitive data

Metric labels must have bounded value sets. Avoid labels such as:

- Absolute file paths.
- User IDs or customer IDs.
- Transaction IDs.
- Record keys.
- Request UUIDs.
- Raw exception messages.

These values cause cardinality explosions and can expose sensitive data. Use operation type, result class, lock type, storage tier, or format version with bounded values.

## 30. Instrumentation overhead

Measurement also consumes CPU and memory. To limit overhead:

- Use low-cost thread-safe histograms/counters.
- Avoid per-syscall object allocations unless necessary.
- Do not log every operation under high load.
- Sample traces and detailed logs.
- Do not compute percentiles per request on the hot path.
- Export metrics periodically on a dedicated thread.
- Benchmark overhead with instrumentation enabled vs. disabled.

Never sacrifice durability correctness to lower metrics overhead. If telemetry recording fails, the I/O operation must still return its true outcome.

## 31. Setting alerts based on SLOs and baselines

Alerts should combine latency with error rates and saturation:

| Signal | May indicate |
|---|---|
| Read p99 rises, read errors rise | Filesystem/source file issues |
| Write p99 rises, force p99 stable | Queue, lock, encode, or write path |
| Force p99 rises | Storage sync, filesystem, or device pressure |
| Lock wait p99 rises, hold p99 rises | Prolonged critical section |
| Queue depth and queue wait rise | Writers falling behind producers |
| Force failures rise | Durability risk; needs high-priority alert |
| Bytes/s drops while queue grows | Throughput bottleneck |

Specific thresholds must be grounded in SLOs, baselines, and environment. Avoid alerting on a single high max sample; use windows, minimum sample counts, and sustained periods to curb false positives.

## 32. Procedure for diagnosing a slowdown

1. Identify which operation shows elevated end-to-end p95/p99.
2. Compare queue wait, lock wait, read/write, and force durations.
3. Inspect throughput, bytes/op, batch size, and queue depth.
4. Check error counters, timeouts, and force failures.
5. Correlate CPU, GC, thread dumps/JFR, and OS storage metrics.
6. Break down by storage tier or filesystem class if multiple backends exist.
7. Check recent changes: batch policy, segment size, backup, compaction, or retention.
8. Run controlled benchmarks before altering configurations.

Do not immediately increase thread counts when latency climbs. If the bottleneck is `force` or a lock, adding threads can worsen contention.

## 33. Recommended operational dashboard

A dashboard can be organized into four sections:

**Request experience:** end-to-end read/write latency p50/p95/p99, error rates, timeouts, and ACK rates.

**I/O stages:** read/write call durations, force duration, bytes/op, operations/s, partial I/O counts.

**Contention and queues:** lock wait/hold, queue depth/bytes, queue wait, rejected requests, batch size.

**Storage health:** disk utilization, IOPS, throughput, filesystem errors, free space, backup/compaction activity.

Display sample counts alongside percentiles so operators know whether sample sizes are sufficient. Use consistent time ranges and timezones across dashboards and traces.

## 34. Testing instrumentation

Tests should verify:

1. Timers record on successful operations.
2. Timers also record when operations throw `IOException`.
3. Byte counters increase only by the bytes the operation reports processed.
4. Partial read/write counters increment per definition.
5. Force success and failure have separate counters.
6. Lock wait and lock hold measure two distinct intervals.
7. Queue wait uses `nanoTime` within the same process.
8. Metric recording failures do not mask the original I/O exception.
9. Histogram buckets increment the proper bucket.
10. Snapshotting histograms does not significantly block writers.
11. Labels do not contain paths or transaction IDs.
12. Group commit records one `force` call per batch rather than multiplying `force` calls by request count.
13. Wall-clock adjustments do not produce negative durations.
14. Instrumentation overhead is benchmarked under representative load.

## 35. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `currentTimeMillis` for duration | Wall-clock changes skew results | Use `nanoTime` |
| Measuring only total request latency | Cannot identify which stage is slow | Measure queue, lock, I/O, and force separately |
| Combining write and force | Mistaking slow sync for slow write | Separate timers |
| Recording timer only on success | Ignores slow failures | Record in `finally` |
| Looking only at averages | Masks tail latency | Histograms and p95/p99 |
| Summing/averaging percentiles across instances | Incorrect results | Merge histogram buckets or use backend support |
| Not counting bytes | Comparing differently sized operations | Measure bytes/op and throughput |
| Using path/transaction ID as labels | Cardinality explosion and data leaks | Use bounded labels |
| Logging every syscall | Creates load and noise | Metrics, sampling, and slow-operation logs |
| Treating `FileChannel` timers as device latency | Misdiagnosing the layer | Combine OS/JFR/storage metrics |
| Treating force failure merely as latency | Overlooking durability risk | Dedicated alert for force failures |

## 36. Implementation checklist

- [ ] Use `System.nanoTime` for durations.
- [ ] Measure end-to-end latency and individual stages.
- [ ] Measure read loop, write loop, and force separately.
- [ ] Count operations, bytes, and partial I/O.
- [ ] Measure lock wait and lock hold separately.
- [ ] Measure queue wait, queue depth, and queued bytes.
- [ ] Record timers even when operations fail.
- [ ] Use histograms and track p50/p95/p99.
- [ ] Include explicit units in metric names.
- [ ] Keep metric labels low cardinality.
- [ ] Separate batch force count from request count.
- [ ] Combine app metrics with OS/JFR/storage metrics.
- [ ] Set alerts based on SLOs and error/saturation signals.
- [ ] Test overhead and metric correctness.

## 37. Self-check

1. Why is `System.nanoTime` better suited for measuring duration than `currentTimeMillis`?
2. How does queue wait differ from lock wait?
3. Why must `force` be measured separately from the write loop?
4. Which two distinct problems do lock wait and lock hold help uncover?
5. Why can average latency hide p99?
6. How do histograms enable percentile aggregation?
7. Why should file paths or transaction IDs not be used as metric labels?
8. How does group commit change how `force` duration is interpreted?
9. Is a timer around `FileChannel.read` equivalent to device latency?
10. Which OS signals should be combined with application metrics during diagnosis?

Good operational measurement separates the time a request spends waiting in queues, waiting for locks, reading/writing, and syncing, while retaining end-to-end latency to evaluate caller experience. Use `nanoTime` for durations, histograms for tail latency, counters for bytes/operations/errors, and low-cardinality labels. When latency rises, compare stage timings against queues, contention, batch size, and OS storage signals to locate the exact bottleneck.
