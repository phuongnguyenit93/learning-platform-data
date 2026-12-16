# Measuring Latency, Throughput, and I/O Operation Counts

## Lesson Objectives

A file-based storage system may run correctly yet still be slow as the number of records, number of readers, or write rate increases. To improve performance, you first need to measure accurately. A single average duration or bytes-per-second figure is usually insufficient to explain where users are waiting, whether writers are stalled on force, or whether readers are performing too many small reads.

The three foundational metric groups are:

- **Latency:** the time it takes for an operation or request to complete.
- **Throughput:** the number of operations or amount of data completed per unit of time.
- **I/O operation counts:** the number of logical requests, application-level I/O calls, and I/O operations actually performed by the OS/device.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, you need to measure paths going through `Path`, `Files`, `FileChannel`, buffers, checksums, indexes, locks, appends, force, and recovery. Measurement must be tied to realistic workloads, be repeatable, and not alter data merely by observing it.

This lesson covers how to define metrics, measure latency by percentiles, calculate throughput, count reads/writes, separate lock wait and force time, build benchmarks, and interpret results.

## 1. Which Questions Are We Measuring to Answer?

Before adding counters or running a benchmark, write down the exact questions you need to answer:

- How long does a single key lookup take?
- Does p99 latency increase when there are many readers or when the writer calls force?
- How many `FileChannel.read` calls does a read request generate?
- How many bytes written and how many force calls does a record append cause?
- At what concurrency level does throughput drop?
- What percentage of latency is spent waiting for locks?
- How much slower are random reads than sequential reads?
- Does an index reduce the number of data file reads?
- Group commit improves throughput, but how does it change p99 commit latency?
- After the cache warms up, do bytes read from the device decrease, or does only the number of Java API calls remain unchanged?

A metric is only useful when tied to a question and an engineering decision. Do not collect hundreds of numbers without knowing what they will be used to evaluate.

## 2. Distinguishing Latency, Throughput, and I/O Count

| Group | Common Units | Question |
|---|---|---|
| Latency | ns, µs, ms | How long does one operation take? |
| Throughput | ops/s, records/s, MiB/s | How much work does the system complete? |
| Logical I/O count | request, record lookup, append | How many operations does the application request? |
| Java I/O call count | read/write calls, force calls | How many times does the code call the API? |
| OS/device I/O | syscalls, block requests, IOPS | How much I/O do the OS and device perform? |
| Amplification | calls/op, bytes/op | How much underlying work does one logical operation trigger? |

Do not sum counts from different layers into a single metric. One logical read may use multiple `FileChannel.read` calls; one `FileChannel.read` call may be served from the page cache without generating device I/O.

## 3. Define Measurement Units Before Counting

A logical operation needs a stable definition. For example:

- Lookup: one request to find a key and return a record or not-found.
- Append: one record accepted into the log.
- Transaction: one group of changes committed together.
- Batch: one group of records processed in a single submission.
- Recovery: one startup scan or replay of a log range.

If an internal lookup API calls three segment readers, count one logical lookup and three segment probes. Without defining these layers, comparing two versions can be misleading simply because helper decomposition changed.

Name metrics with units included, such as `logical_lookup_total`, `filechannel_read_calls_total`, `bytes_read_total`, and `force_calls_total`.

## 4. Latency Must Be Measured as a Distribution

Do not report only average latency. A system may have most requests completing very quickly while a few requests are delayed by lock contention, page faults, GC, force, or large scans.

Commonly used percentiles:

| Metric | Meaning |
|---|---|
| p50 | Half of operations complete no slower than this value |
| p90 | 90% of operations complete no slower than this value |
| p95 | 95% of operations complete no slower than this value |
| p99 | 99% of operations complete no slower than this value |
| p99.9 | Reveals the very slow tail more clearly |
| max | Maximum value observed within the measurement window |

Illustrative example:

| Metric | Value |
|---|---:|
| p50 lookup | 0.4 ms |
| p95 lookup | 2.8 ms |
| p99 lookup | 24 ms |
| max lookup | 190 ms |

A low p50 but high p99 may indicate that a subset of requests is waiting on locks, cache misses, or slow I/O. This is a signal to analyze tail latency rather than optimizing only the average path.

## 5. Why Can Averages Hide Problems?

Suppose 99 requests take 1 ms and one request takes 1,000 ms. The average is about 11 ms. That number hides the fact that most requests are very fast while one request stalled for a full second.

Furthermore, percentiles cannot be accurately computed by averaging percentiles across multiple workers or multiple windows. To obtain global percentiles, merge compatible histograms or compute over an appropriate set of observations.

When reporting, specify clearly:

- Sample count.
- Measurement window.
- Request scope.
- Histogram/percentile calculation method.
- Whether warm-up or timeout errors were excluded.

With only a few dozen samples, p99 is nearly unstable. Enough samples are needed for high percentiles to be meaningful.

## 6. Measure Duration with a Monotonic Clock

In Java, use `System.nanoTime()` to measure elapsed time intervals. Do not use `System.currentTimeMillis()` to compute durations because the system wall clock can be adjusted.

Basic pattern:

~~~java
long started = System.nanoTime();
try {
    performLookup();
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.recordLatency(elapsed);
}
~~~

Place start and end points around the exact scope you intend to measure. If measuring an end-to-end API, latency should include queue wait, lock wait, I/O, and decoding. To diagnose causes, measure sub-stages as well.

Do not take a start time on one thread and subtract a timestamp from a clock in a different domain. `nanoTime` is suitable for durations within a single process; do not use `nanoTime` values as persistent timestamps or compare them across processes/machines.

## 7. Measure End-to-End Latency and Per-Stage Latency

A lookup may consist of:

~~~text
Request arrives
    |
    v
Queue wait
    |
    v
Acquire lock
    |
    v
Read index
    |
    v
Read data
    |
    v
Decode + checksum
    |
    v
Return result
~~~

You should have one histogram for end-to-end lookup and histograms for key stages:

- `queue_wait`
- `lock_wait`
- `index_read`
- `data_read`
- `decode`
- `checksum`
- `total_lookup`

Do not sum stage percentiles to infer the end-to-end percentile. The p99 of queue wait and the p99 of data read may belong to different requests. Measure end-to-end directly per request, while using sub-stages to pinpoint root causes.

## 8. Measure Lock Wait Separately from Lock Hold Time

Locks can increase latency even when I/O is very fast. Measure two distinct intervals:

- Lock wait: from starting the lock request until acquiring the lock.
- Lock hold: from acquiring the lock until releasing it.

Example:

~~~java
long waitStarted = System.nanoTime();
lock.lock();
long acquiredAt = System.nanoTime();

metrics.recordLockWait(acquiredAt - waitStarted);
try {
    performCriticalSection();
} finally {
    metrics.recordLockHold(System.nanoTime() - acquiredAt);
    lock.unlock();
}
~~~

If lock wait is high while hold is low, there are many contenders or the concurrency policy is too restrictive. If hold is high, inspect whether the critical section performs scans, forces, or large encodings.

For `FileLock`, measure both acquisition wait time and lock hold duration. Do not sample by skipping locks, as doing so changes the semantics of the workload.

## 9. Measure Force/Fsync Separately

In durable storage, `force` often has a major impact on commit latency. Do not lump `force` into a generic write metric.

You should count:

- Number of `FileChannel.force` calls.
- Total force duration.
- p50/p95/p99 force latency.
- Bytes written prior to each force.
- Number of records/transactions covered by one force.
- Number of failed force calls.

Example:

~~~java
long started = System.nanoTime();
channel.force(true);
metrics.recordForce(System.nanoTime() - started);
~~~

`force(true)` requests synchronization of file content and metadata according to the provider's capabilities. It is not portably equivalent to synchronizing every directory entry or every file in a transaction. Measure and test on the actual target filesystem.

## 10. Throughput Is Completed Work Over a Time Interval

Basic formula:

\[
Throughput = \frac{CompletedOperations}{ElapsedTime}
\]

If in 30 seconds the system completes 150,000 lookups:

\[
Throughput = \frac{150000}{30} = 5000\ lookups/s
\]

For data volume, you can additionally report:

\[
ByteThroughput = \frac{BytesReadOrWritten}{ElapsedTime}
\]

Do not confuse submitted requests with completed requests. Requests still sitting in a queue or timed out do not count as successful throughput.

## 11. Distinguish Throughput by Unit

A benchmark may report multiple throughput metrics:

- `requests/s`: completed API requests.
- `records/s`: records read/written.
- `transactions/s`: committed transactions.
- `batches/s`: completed batches.
- `MiB/s` read/write: bytes processed by the application.
- `bytes/s` device: bytes actually read/written by the device if OS metrics are available.

A transaction containing 100 records can increase `records/s` while `transactions/s` remains unchanged. Therefore, report both business units and I/O units.

## 12. Little's Law Helps Understand Concurrency

In a stable system:

\[
L = \lambda \times W
\]

Where:

- L is the average number of requests in the system.
- λ is the average throughput.
- W is the average time a request spends in the system.

For example, if throughput is 2,000 requests/s and the average time in the system is 5 ms:

\[
L = 2000 \times 0.005 = 10
\]

On average, around 10 requests are actively processing or waiting. Little's Law is useful for sanity-checking consistency between concurrency, throughput, and latency. It assumes a steady-state system and quantities measured over the same scope.

## 13. Count Logical Reads and Logical Writes

Logical reads/writes are requests at the business or storage API layer:

- `lookup(key)`
- `scan(range)`
- `append(record)`
- `replace(file)`
- `commit(transaction)`

For example, a lookup request might:

1. Check a Bloom filter.
2. Read a sparse index.
3. Probe three segments.
4. Read one data record.
5. Verify a checksum.

That is still one logical lookup, though it performs multiple sub-operations. Counting logical operations helps detect when an API's internal cost changes over time.

## 14. Count Java I/O Calls and Bytes

Count `FileChannel.read`/`write` calls at the call site:

~~~java
int read = channel.read(buffer, position);
metrics.fileReadCalls.increment();

if (read > 0) {
    metrics.bytesRead.add(read);
}
~~~

For writes:

~~~java
int written = channel.write(buffer, position);
metrics.fileWriteCalls.increment();

if (written > 0) {
    metrics.bytesWritten.add(written);
}
~~~

A single call may read/write fewer bytes than requested. If a helper loops until the buffer is exhausted, count each individual call separately while also counting the completed logical frame/record.

EOF returning -1 must not increment `bytesRead`. A read returning 0 makes no progress; if it happens in a blocking loop, avoid busy-spinning and handle it according to channel semantics.

## 15. Java API Calls Are Not Device IOPS

`FileChannel.read` may be served from the OS page cache. `FileChannel.write` may only dirty pages in the cache, with data written to the device later. `force` can trigger a flush, but the exact mapping depends on the OS, filesystem, and device.

Therefore:

| Metric | Where Can It Be Measured? | What Does It Not Prove? |
|---|---|---|
| `FileChannel.read` calls | Instrumented in Java | Does not prove device read count |
| Bytes returned by read | Java wrapper | Not necessarily bytes from disk |
| Syscall count | OS tracing/monitoring | Not necessarily physical IOPS |
| Block I/O requests | OS/device metrics | May be merged/split by the I/O stack |
| Device IOPS | System/device tools | Does not tell which logical request caused it |

When you need device IOPS, use appropriate OS tools and align the measurement window with the benchmark. Never rename a `FileChannel` counter to `disk_read_iops`.

## 16. Measure Operation Amplification

Amplification describes the amount of lower-layer work per logical operation.

Examples:

\[
ReadCallAmplification =
\frac{FileChannelReadCalls}{LogicalLookups}
\]

\[
WriteCallAmplification =
\frac{FileChannelWriteCalls}{CommittedRecords}
\]

\[
ReadByteAmplification =
\frac{BytesRead}{UsefulPayloadBytesReturned}
\]

\[
ForcePerTransaction =
\frac{ForceCalls}{CommittedTransactions}
\]

If a lookup increases from 1.2 to 8 read calls after the segment count grows, that indicates lookup fan-out or an index layout that needs review.

High amplification is not always bad. A full scan has many read calls, yet good MiB/s throughput can still be efficient. Read amplification together with latency, bytes, and workload.

## 17. Count File Opens and Metadata Operations

File-based storage incurs costs from both data I/O and metadata operations:

- open/close channel.
- stat/readAttributes.
- exists checks.
- directory listing.
- create directories.
- move/rename.
- delete.
- lock acquire/release.

A request can be slow due to opening files repeatedly even when few bytes are read. Caching channels or metadata can reduce overhead, but you must handle file rotation, descriptor limits, and invalidation.

Counting open/close and metadata calls helps spot code paths executing too many small operations.

## 18. Measure Operation Sizes

Call counts alone are not enough. Measure size distributions:

- Bytes per read call.
- Bytes per write call.
- Records per batch.
- Bytes per force interval.
- Records per transaction.
- File/segment sizes.
- Index probes per lookup.

One million 4 KiB reads differ greatly from one million 1 MiB reads. Report counts alongside total bytes and size histograms.

## 19. Count Cache Hits and Misses

If storage has an application-level cache, measure:

- Cache lookup count.
- Cache hit count.
- Cache miss count.
- Eviction count.
- Cache load duration.
- Bytes/entries in cache.
- Hit ratio.

\[
HitRatio = \frac{CacheHits}{CacheHits + CacheMisses}
\]

A high hit ratio alone does not prove good latency. The cache might hold hot data while lock contention inside the cache is high. Measure cache lookup latency and the miss path separately.

The OS page cache is a separate layer from the application cache. Do not combine hits from both layers into a single hit ratio.

## 20. Histograms Without Keeping Every Sample on the Heap

A histogram can use latency-range buckets. For example:

| Bucket Upper Bound | Meaning |
|---:|---|
| 1 µs | Very fast |
| 10 µs | Fast |
| 100 µs | Under 0.1 ms |
| 1 ms | Under 1 ms |
| 10 ms | Under 10 ms |
| 100 ms | Under 100 ms |
| 1 s | Under 1 second |
| Overflow | Greater than the last bucket |

Narrower buckets yield more accurate percentiles at higher memory/CPU overhead. Logarithmic histograms usually balance accuracy well for latencies spanning multiple orders of magnitude.

When using bucketed histograms, percentiles are approximations based on bucket boundaries. Report the resolution clearly. If finer percentile precision is needed, use a proven histogram library configured appropriately.

## 21. Java: Low-Overhead Accumulative Counters

`LongAdder` fits counters updated concurrently by multiple threads. A snapshot across multiple `LongAdder` instances is not an atomic transaction; it works well for approximate telemetry, while benchmarks can stop workers and take a final snapshot.

~~~java
import java.util.concurrent.atomic.LongAdder;

final class IoCounters {
    final LongAdder logicalLookups = new LongAdder();
    final LongAdder logicalAppends = new LongAdder();

    final LongAdder fileReadCalls = new LongAdder();
    final LongAdder fileWriteCalls = new LongAdder();
    final LongAdder forceCalls = new LongAdder();

    final LongAdder bytesRead = new LongAdder();
    final LongAdder bytesWritten = new LongAdder();

    final LongAdder recordsRead = new LongAdder();
    final LongAdder recordsWritten = new LongAdder();

    void recordReadCall(int bytes) {
        fileReadCalls.increment();
        if (bytes > 0) {
            bytesRead.add(bytes);
        }
    }

    void recordWriteCall(int bytes) {
        fileWriteCalls.increment();
        if (bytes > 0) {
            bytesWritten.add(bytes);
        }
    }
}
~~~

Do not allocate a new counter object per record. Reuse the metric registry and keep names stable. If counter contention becomes significant, use per-thread counters and merge periodically.

## 22. Java: Bucketed Latency Histogram

The following example uses upper-bound buckets for illustration. It is not a nanosecond-exact histogram.

~~~java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

final class LatencyHistogram {
    private static final long[] UPPER_BOUNDS_NANOS = {
        1_000L,
        5_000L,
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
        5_000_000_000L,
        Long.MAX_VALUE
    };

    private final LongAdder[] buckets =
        new LongAdder[UPPER_BOUNDS_NANOS.length];

    private final LongAdder count = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();
    private final AtomicLong maxNanos = new AtomicLong();

    LatencyHistogram() {
        for (int i = 0; i < buckets.length; i++) {
            buckets[i] = new LongAdder();
        }
    }

    void record(long elapsedNanos) {
        long value = Math.max(0L, elapsedNanos);
        count.increment();
        totalNanos.add(value);

        maxNanos.accumulateAndGet(value, Math::max);

        for (int i = 0; i < UPPER_BOUNDS_NANOS.length; i++) {
            if (value <= UPPER_BOUNDS_NANOS[i]) {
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

    long bucketCount(int index) {
        return buckets[index].sum();
    }

    long bucketUpperBoundNanos(int index) {
        return UPPER_BOUNDS_NANOS[index];
    }

    long percentileUpperBoundNanos(double percentile) {
        if (!(percentile > 0.0 && percentile <= 1.0)) {
            throw new IllegalArgumentException("Percentile must be in (0, 1]");
        }

        long samples = count.sum();
        if (samples == 0) {
            return -1L;
        }

        long targetRank = (long) Math.ceil(percentile * samples);
        long cumulative = 0L;
        for (int i = 0; i < buckets.length; i++) {
            cumulative += buckets[i].sum();
            if (cumulative >= targetRank) {
                return UPPER_BOUNDS_NANOS[i];
            }
        }
        return UPPER_BOUNDS_NANOS[UPPER_BOUNDS_NANOS.length - 1];
    }
}
~~~

To compute a percentile, determine the target rank, accumulate bucket counts, and select the first bucket reaching that rank. The result is the bucket's upper bound, not the exact latency of the sample at that rank. While the histogram is actively being updated, snapshots can skew slightly across counters; capture after stopping the workload for exact reporting.

## 23. Java: Measuring an Operation's Latency

~~~java
long started = System.nanoTime();
boolean success = false;

try {
    Record record = store.lookup(key);
    success = true;
    return record;
} finally {
    long elapsed = System.nanoTime() - started;
    lookupLatency.record(elapsed);

    if (success) {
        successfulLookups.increment();
    } else {
        failedLookups.increment();
    }
}
~~~

In this example, exceptions are still included in latency and failure counts. To separate timeouts, not-found responses, and I/O errors, maintain separate outcome counters. Do not exclude slow or failed requests from the histogram because they are part of real-world behavior.

## 24. Measure Throughput Over a Time Window

A benchmark can use:

~~~java
long start = System.nanoTime();
long completedBefore = completedOperations.sum();

runWorkloadForConfiguredDuration();

long elapsed = System.nanoTime() - start;
long completedAfter = completedOperations.sum();

long completed = completedAfter - completedBefore;
double seconds = elapsed / 1_000_000_000.0;
double throughput = completed / seconds;
~~~

Measure the steady-state window separately from warm-up. If the workload finishes before the configured duration, use the actual elapsed time. If timeouts or errors occur, report successful, failed, and still-pending counts separately.

Do not estimate elapsed time by summing individual request latencies to derive throughput; concurrent requests overlap in time.

## 25. Open-Loop vs. Closed-Loop Workloads

The two benchmark models behave differently:

- **Closed-loop:** a worker sends the next request only after the previous request finishes. When the system slows down, the submission rate drops automatically.
- **Open-loop:** a generator emits requests on a schedule independent of completion time. When the system slows down, the queue/backlog grows or requests are dropped.

Closed-loop workloads easily cause coordinated omission: when the system stalls, the generator waits too and fails to emit the requests that would have arrived during that period. Latency reports can understate tail latency under load.

Open-loop reflects external arrival load better, but requires bounded queues and tracking dropped/late requests. Never create an unbounded queue and label the submitted request count as throughput.

## 26. Coordinated Omission

Suppose a benchmark intends to send one request every 1 ms. The system experiences a 100 ms pause. With closed-loop execution, a worker only sends the next request after the current one completes; 100 intended requests were never generated.

The resulting histogram records only a single 100 ms request, whereas a real workload would have had many requests waiting in line. This is coordinated omission.

To mitigate this issue:

- Use an open-loop generator when modeling a fixed arrival rate.
- Record both intended arrival time and actual start time.
- Record queue wait separately.
- Record dropped or delayed requests.
- Use histogram tools with correction support if you understand their assumptions.
- State the load model explicitly in results.

Do not blindly apply correction to workloads that genuinely have closed-loop semantics, such as a client that only issues the next request after receiving a response.

## 27. Designing a Representative Workload

A benchmark workload should specify:

- Read/write ratio.
- Random or sequential access.
- Uniform key distribution or skew/hot keys.
- Record size and payload distribution.
- Batch size.
- Transaction size.
- Reader/writer concurrency.
- Number of segments and segment size.
- Index density and cache size.
- Force/checkpoint/rotation frequency.
- Not-found, update, and delete rates.
- Run duration and iteration count.

A sequential-read-only benchmark does not represent random lookup workloads across multiple segments. An append-in-RAM-cache benchmark does not represent commits that require forcing to the device.

## 28. Dataset and Cache State

Distinguish at least:

- Warm application cache.
- Warm OS page cache.
- Cold-ish cache with a dataset larger than RAM.
- Startup/recovery scan.
- Steady-state operation.

Closing a `FileChannel` does not mean the OS page cache has been cleared. Do not run uncontrolled cache-clearing commands on shared machines. More practical approaches are using a dataset larger than RAM, an isolated benchmark environment, or OS tools authorized by an administrator.

Document dataset size, RAM, cache policy, and how the cache was prepared for each run.

## 29. Concurrency and Saturation Point

Run across multiple concurrency levels, such as 1, 2, 4, 8, 16, and 32 workers. At each level record:

- Throughput.
- p50/p95/p99 latency.
- Error/timeout rate.
- Queue depth.
- Lock wait.
- CPU utilization.
- I/O wait.
- Bytes and I/O calls.
- GC pauses.
- Disk utilization/latency if available.

Typically throughput increases with concurrency up to a point and then plateaus or drops. At that point latency can spike rapidly due to queueing, lock contention, memory pressure, or storage saturation.

The saturation point is where adding more concurrency no longer yields proportional throughput and degrades tail latency.

## 30. Batching and Group Commit

Batching reduces call counts and fixed per-record overhead. Group commit combines multiple transactions into a single `force`.

Measure these metrics:

- Records per batch.
- Bytes per write call.
- Transactions per force.
- Force latency.
- Commit latency.
- Batch wait time.
- Queue delay.
- Throughput and p99.

Large batches can boost throughput while increasing the wait time for a batch to fill. If the batch timeout is too long, p99 commit latency can degrade even though I/O calls drop.

Do not optimize only `force_calls/transaction`. Evaluate both the durability contract and caller-visible latency.

## 31. Read Patterns and Index Effectiveness

For lookups, measure:

- Bloom filter checks.
- Bloom false-positive count if determinable.
- Index probes.
- Segment probes.
- Data reads.
- Bytes read.
- Records decoded.
- Checksum verifications.
- Cache hits/misses.

A lookup needing 1,000 payload bytes that reads 64 KiB of index/data has a byte read amplification of roughly 64x. Define useful bytes and overhead bytes consistently before calculating.

After compaction or an index rebuild, compare using the same dataset/workload to verify whether segment probes and data reads decreased.

## 32. Write Path and Durability Cost

For appends/updates, measure:

- Encode time.
- Checksum time.
- Lock wait/hold.
- Log append calls.
- Data write calls.
- Bytes written.
- Force count/time.
- Rotation time.
- Manifest publication time.
- Commit ACK latency.

Separate writing to the page cache from force completion. A benchmark measuring only `FileChannel.write` without `force` may be measuring cache copy speed rather than the durable commit time the application requires.

If the protocol forces per transaction, the benchmark must preserve that behavior. If production uses group commit, the benchmark must use the same group size and timeout.

## 33. Recovery and Maintenance Must Also Be Measured

Background tasks can impact foreground request latency:

- Startup scan and recovery.
- Checksum verification.
- Index rebuild.
- Segment rotation.
- Snapshot creation.
- Compaction/merge.
- Backup.
- Retention cleanup.

Measure duration, bytes scanned, throughput, and lock hold for each task. Also measure the impact on foreground workloads: do p99 lookup/commit latencies rise while compaction runs?

Do not measure maintenance duration only when idle. Check contention when maintenance and foreground requests execute concurrently.

## 34. Warm-Up, Steady-State, and Repetitions

A Java benchmark should separate:

1. Startup/JVM initialization.
2. JIT warm-up.
3. Cache warm-up.
4. Steady-state measurement.
5. Cooldown or cleanup.

Run multiple independent iterations with the same configuration and seed. Report the median and dispersion across runs. If one run differs significantly, investigate the cause rather than automatically discarding it.

JMH is suited for microbenchmarks like encode/decode, checksums, comparators, or buffer copies. For end-to-end storage measurements, use a macro harness whose process, filesystem, concurrency, and durability behavior closely match production.

## 35. Avoid Benchmarks That Skew Results

Common pitfalls:

- Dataset smaller than RAM yet drawing conclusions about disk throughput.
- Not calling force while reporting durable write latency.
- Skipping JVM warm-up.
- Running only once.
- Using closed-loop execution while interpreting results as a fixed arrival rate.
- Excluding timed-out requests from histograms.
- Not counting dropped/pending requests.
- Creating unbounded queues.
- Logging every operation and slowing the benchmark via console I/O.
- Using counters with excessive contention.
- Comparing two versions with different datasets, caches, or filesystems.
- Running benchmarks on a machine with uncontrolled concurrent workloads.
- Using wall-clock time to compute durations.

A benchmark is an experiment. Any unintended variable can invalidate the conclusion.

## 36. Reproducible Benchmark Reports

A report should capture:

~~~text
benchmarkId=store-io-2026-12-09-01
applicationVersion=3.4.1
formatVersion=2
javaVersion=21
os=Windows
filesystem=NTFS
storageDevice=...
datasetBytes=...
recordCount=...
recordSizeDistribution=...
readWriteRatio=90:10
accessPattern=random
concurrency=16
durationSeconds=300
warmupSeconds=60
forcePolicy=group-commit-5ms
results:
  lookupP50Ms=...
  lookupP95Ms=...
  lookupP99Ms=...
  throughputOpsPerSecond=...
  fileReadCallsPerSecond=...
  fileWriteCallsPerSecond=...
  bytesReadPerSecond=...
  bytesWrittenPerSecond=...
  forceCallsPerSecond=...
  errors=...
  dropped=...
~~~

Do not set unmeasured fields to `0`. Record `NA` or `unknown` and document the data source. Store scripts/configs/seeds alongside the report so others can reproduce the experiment.

## 37. Java: Measuring Read/Write Calls on FileChannel

You can wrap call sites with helpers:

~~~java
static int measuredRead(
        FileChannel channel,
        ByteBuffer buffer,
        long position,
        IoCounters counters) throws IOException {

    int read = channel.read(buffer, position);
    counters.recordReadCall(read);
    return read;
}

static int measuredWrite(
        FileChannel channel,
        ByteBuffer buffer,
        long position,
        IoCounters counters) throws IOException {

    int written = channel.write(buffer, position);
    counters.recordWriteCall(written);
    return written;
}
~~~

If a `readFully` helper loops 4 times, the counter increments 4 times. At the logical record layer, increment `recordsRead` only after the full frame is read and verified. Do not increment the logical count on each partial call.

Count errors and EOF in separate counters if they are operationally meaningful.

## 38. Java: Measuring Force and Locks

~~~java
static void measuredForce(
        FileChannel channel,
        IoCounters counters,
        LatencyHistogram forceLatency) throws IOException {

    long started = System.nanoTime();
    try {
        channel.force(true);
        counters.forceCalls.increment();
    } finally {
        forceLatency.record(System.nanoTime() - started);
    }
}
~~~

In production code, if `force` fails, record it in a separate failure counter. Do not count only successful forces. Similarly, lock wait and lock hold require two separate histograms.

Do not record metrics via synchronous I/O directly on the commit path. Use in-memory counters or an asynchronous exporter so telemetry does not inject extra latency.

## 39. Interpreting Results Through Hypotheses

When p99 rises, form testable hypotheses:

| Observation | Hypothesis to Test |
|---|---|
| High p99, high lock wait | Lock contention |
| High p99, high force latency | Storage flush or force batching |
| Read calls/op grow with segment count | Lookup fan-out |
| Bytes/op rise while useful payload stays flat | Read amplification |
| Throughput plateaus, low CPU, high I/O wait | Storage bottleneck |
| Throughput plateaus, high CPU | Encode/checksum/serialization or CPU saturation |
| Stable p50, rising p99 at high concurrency | Queueing or tail contention |
| Startup slows with log size | Recovery scan/checkpoint policy |
| Write calls drop while commit latency rises | Batch wait or group commit delay |
| Sharp rise in open/close | Channel lifecycle/metadata overhead |

These are hypotheses, not conclusions. Confirm with profiling, OS metrics, traces, or an isolated benchmark.

## 40. Checklist Before Publishing Metrics

- Are logical operations and throughput units defined?
- Is latency measured with `nanoTime`?
- Are p50/p95/p99 and sample counts included?
- Are failed, timed-out, and dropped requests accounted for?
- Are queue wait, lock wait, I/O, and force separated?
- Are logical operations, Java I/O calls, and bytes counted separately?
- Have you avoided calling `FileChannel` calls device IOPS?
- Is operation amplification reported?
- Are dataset, cache state, and access pattern described?
- Did the benchmark include warm-up and multiple repetitions?
- Was open-loop used when a fixed arrival rate was needed?
- Is the force/durability policy explicitly documented?
- Was maintenance measured while foreground workloads ran?
- Are version, OS, filesystem, config, and seed saved?
- Was data correctness verified after the benchmark?

## Conclusion

Measuring storage performance requires three complementary perspectives. Latency tells how long an operation takes and must be viewed by percentiles; throughput tells how many operations finish in a time interval; I/O counts reveal how many calls, bytes, and lower-layer operations each logical operation triggers.

Distinguish logical reads/writes, Java `FileChannel` calls, syscalls, and device IOPS. A Java read may be served from the page cache; a write may not reach the device until `force`. Therefore, benchmarks must preserve the exact durability policy, workload, dataset, and cache state of the scenario being evaluated.

Use `System.nanoTime` for durations, histograms for tail latency, low-overhead counters for operation counts, and reproducible benchmarks. Measure end-to-end alongside sub-stages, account for timeouts/dropped requests, and verify data integrity after runs. When metrics are tied to concrete hypotheses, engineering teams can pinpoint bottlenecks and evaluate changes with evidence rather than guesswork.
