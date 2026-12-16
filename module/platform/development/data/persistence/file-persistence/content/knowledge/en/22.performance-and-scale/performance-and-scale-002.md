# Distinguishing Sequential, Random, and Mixed Workloads

File-based storage performance depends heavily on how an application accesses data. A program reading or writing contiguous byte regions produces a **sequential** workload. A program jumping across scattered offsets produces a **random** workload. Many real-world applications combine both: reading a log in order, looking up an index at arbitrary offsets, updating certain records, and appending new events. This is a **mixed** workload.

These three workload types may use the exact same Java APIs while placing very different pressures on the filesystem, page cache, storage device, and data structures. Choosing the wrong access layout can result in a design that runs fast in a sequential benchmark yet becomes slow when serving random queries, or achieves high append throughput while latency spikes under simultaneous reads and writes.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based storage in Java using `Path`, `Files`, record formats, and directory organization. Understanding sequential, random, and mixed workloads is essential for choosing appropriate file layouts, buffers, indexes, concurrency levels, sync policies, and benchmarking methodologies.

## 1. Where Do the Three Workload Types Differ?

The primary difference is **the relationship between the current I/O position and the next I/O position**.

- **Sequential:** reads/writes advance through adjacent or nearby data regions. Examples: reading a log from start to end, writing a new snapshot, copying a large file.
- **Random:** each operation may access a different offset that is hard to predict from the previous operation. Examples: looking up a record by ID via an index, reading an arbitrary block, or updating a fixed slot.
- **Mixed:** a workload containing operations with different patterns, or mixing reads and writes over the same dataset. Examples: 80% random reads, 15% random writes, and 5% sequential scans.

| Workload Type | Application Examples | Key Metrics of Interest |
|---|---|---|
| Sequential | Log append, log replay, export, backup, snapshot | Throughput MB/s, completion time, per-batch latency |
| Random | Index lookup, read record by ID, slot update | IOPS, p95/p99 latency, queue depth |
| Mixed | Index read, record update, event append, background scan | Total throughput, per-operation latency, fairness, and tail latency |

No single type is always fastest. Performance also depends on the device, filesystem, request size, buffers, queue depth, concurrency, cache, and durability requirements.

## 2. Sequential Workloads

### 2.1. How It Works

With sequential I/O, the application processes contiguous data regions:

~~~text
Offset:
0       4 KiB   8 KiB   12 KiB  16 KiB
|--------|--------|--------|--------|
   Read 1  Read 2  Read 3  Read 4
       -----> -----> -----> ----->
~~~

For example, an append-only log writes the next frame at the end of the file. At startup, recovery reads from the beginning of the log or from a checkpoint to the end. A backup job may read files in 256 KiB or 1 MiB blocks.

Devices and operating systems can often predict the next region, coalesce adjacent requests, and perform read-ahead. On HDDs, sequential access reduces read-head movement (seek). On SSDs/NVMe, sequential access can still improve transfer efficiency and lower per-byte processing overhead, even though SSDs lack mechanical seek latency like HDDs.

### 2.2. Suitable Examples

- Writing an append-only log.
- Reading a journal to replay transactions.
- Writing a snapshot or export file.
- Computing whole-file checksums.
- Copying or backing up data.
- Scanning records in sequence order.
- Compaction: reading old segments and writing new segments.

### 2.3. Java FileChannel: Sequential Write

`FileChannel` allows writing a `ByteBuffer` at the channel's current position. A single `write` call may write fewer bytes than remain in the buffer, so you must loop until the buffer is exhausted.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new IOException("Channel ended while writing");
        }
        if (written == 0) {
            throw new IOException("Write made no progress");
        }
    }
}

static long writeSequential(Path file, byte[] data)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(data);
        writeFully(channel, buffer);

        return channel.size();
    }
}
~~~

This example writes an already-allocated byte array. For large files, avoid loading all data onto the heap. Split data into fixed-size blocks and reuse a `ByteBuffer`.

If the file must survive power loss under the application's durability contract, call `channel.force(false)` or `force(true)` after writing according to the chosen policy. Closing the channel normally does not substitute for `force`.

### 2.4. Java FileChannel: Block-Based Sequential Read

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long readSequential(Path file) throws IOException {
    long total = 0;
    ByteBuffer buffer = ByteBuffer.allocateDirect(256 * 1024);

    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ)) {

        int count;
        while ((count = channel.read(buffer)) != -1) {
            if (count == 0) {
                throw new IOException("Read made no progress");
            }

            total += count;
            buffer.clear();
        }
    }

    return total;
}
~~~

This example only counts bytes to illustrate the pattern. When parsing records, preserve leftover incomplete-frame bytes across reads; do not assume one `read` call returns exactly one record.

`allocateDirect` creates a direct buffer, which can reduce some copies between the heap and native I/O on certain paths. It is **not equivalent** to direct I/O bypassing the page cache, and is not guaranteed to be faster in every case. Measure in your target environment.

## 3. Random Workloads

### 3.1. How It Works

Random workloads access non-contiguous offsets:

~~~text
File:
0       4 KiB   8 KiB   12 KiB  16 KiB  20 KiB
|--------|--------|--------|--------|--------|
    ^                       ^       ^
    |                       |       |
  Read A                  Read B  Read C
~~~

An application may use an index to locate a record's offset by ID, then read the frame directly at that offset instead of scanning from the start of the file.

On HDDs, each long jump can trigger a seek and increase latency substantially. On SSDs, there is no mechanical seek, but random I/O still incurs request handling overhead, flash mapping, queueing, filesystem metadata lookups, and accesses across distinct blocks. NVMe supports multiple queues and concurrent requests, so concurrency and queue depth noticeably affect results.

### 3.2. Suitable Examples

- Reading a record by primary key via an index.
- Looking up a block by offset.
- Updating a record at a fixed slot.
- Reading a header or metadata at a known position.
- Serving multiple independent queries to different regions.
- Reading pages in structured files such as B-trees or hash indexes.

### 3.3. Java FileChannel: Positional Read

`FileChannel` provides the `read(ByteBuffer, long position)` overload. This operation reads at the specified offset without altering the channel's current position.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(
        FileChannel channel, ByteBuffer buffer, long position)
        throws IOException {
    long cursor = position;

    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, cursor);

        if (count < 0) {
            throw new EOFException("Insufficient bytes at offset " + position);
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }

        cursor += count;
    }

    buffer.flip();
}

static ByteBuffer readRecord(
        FileChannel channel, long offset, int recordSize)
        throws IOException {
    if (offset < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid offset or size");
    }
    if (offset > Long.MAX_VALUE - recordSize) {
        throw new IllegalArgumentException("Offset exceeds long range");
    }

    ByteBuffer buffer = ByteBuffer.allocate(recordSize);
    readFullyAt(channel, buffer, offset);
    return buffer;
}
~~~

Before allocating a buffer, verify `recordSize` is within the format's bounds and `offset` does not exceed the file size under application rules. For variable-length records, read the fixed header first, validate the length, and then read the remaining bytes.

Positional reads are useful when multiple threads read different regions on the same `FileChannel`. However, buffers must not be shared concurrently without synchronization, and files still require snapshots or a locking protocol if writers can modify content during reads.

### 3.4. Java FileChannel: Positional Write

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFullyAt(
        FileChannel channel, ByteBuffer buffer, long position)
        throws IOException {
    long cursor = position;

    while (buffer.hasRemaining()) {
        int count = channel.write(buffer, cursor);
        if (count < 0) {
            throw new IOException("Channel ended while writing");
        }
        if (count == 0) {
            throw new IOException("Write made no progress");
        }
        cursor += count;
    }
}
~~~

If records are fixed-size, offsets can be calculated from record index:

~~~java
static long offsetOf(long recordIndex, int recordSize) {
    if (recordIndex < 0 || recordSize <= 0) {
        throw new IllegalArgumentException();
    }
    return Math.multiplyExact(recordIndex, (long) recordSize);
}
~~~

`Math.multiplyExact` detects overflow instead of silently producing negative or wrong offsets. Ensure the file is pre-sized or suitably allocated before writing into a slot. Writing at an offset does not automatically make a record atomic: a crash mid-write can leave a partial record. Use checksums, versions/sequences, copy-on-write, or a journal to detect and recover.

If the offset is beyond EOF, writing may extend the file and create a sparse region depending on the filesystem; it does not guarantee physical blocks were preallocated. If the format uses fixed slots, initialize/size the file under an explicit protocol and validate that writes stay within valid bounds.

If two threads overwrite the same region, positional writes do not resolve business conflicts. Use per-record or per-partition locks, version checks, or a single coordinating writer.

## 4. Mixed Workloads

### 4.1. What Is a Mixed Workload?

A mixed workload combines multiple operation types over the same time window. For example:

- 70% random reads by ID.
- 20% random writes updating records.
- 10% sequential appends of events into a journal.

~~~text
                    +---------------------+
Random lookups ---->|                     |
Random updates ---->|   File store        |----> Index / data files
Sequential append ->|                     |----> Append-only journal
                    +---------------------+
~~~

Another workload might sequentially read a segment while serving random application queries and writing a background snapshot. Competing I/O activities can increase foreground operation latency even when aggregate throughput remains high.

### 4.2. Describe Workloads with Proportions

Do not merely say "mixed workload." Specify:

- Read/write ratio.
- Sequential/random ratio.
- Request size per operation type.
- Number of concurrent operations.
- Target queue depth.
- Dataset size and hot data regions.
- Expected cache hit rate or cache state.
- Force/sync policy.
- Duration and iteration count.

Example:

| Parameter | Illustrative Value |
|---|---|
| Random read | 70% of operations |
| Random write | 20% of operations |
| Sequential append | 10% of operations |
| Read size | 4 KiB |
| Update size | 4 KiB |
| Append batch | 64 KiB |
| Worker threads | 8 |
| Hot set | 20% of total records |
| Durability | Group commit per batch |
| Dataset | Larger than process heap |

This is an example workload, not a universally optimal configuration. Changing ratios or request sizes produces a different workload and can invert benchmark results.

### 4.3. Hot Sets and Access Distributions

Not every random workload picks offsets uniformly. Real applications often exhibit skewed distributions:

- A subset of records is accessed frequently.
- Newly created keys are read heavily shortly after creation.
- Older data is rarely read.
- Certain partitions receive most requests.

If a benchmark uses uniform random offsets while production has a hot set, results will not reflect real cache hits or contention.

Specify the distribution:
- Uniform: every record has roughly equal probability.
- Hot set: a small region receives most requests.
- Zipf-like: a few keys are markedly more popular.
- Sequential locality: the next request is often near the previous request.

When testing random I/O, run multiple distributions to see how the system behaves when caching is effective versus ineffective.

## 5. Comparing Impact Across Storage Devices

| Characteristic | HDD | SATA SSD | NVMe SSD |
|---|---|---|---|
| Sequential I/O | Often highly beneficial by avoiding seeks | Usually achieves good throughput | Can achieve very high throughput |
| Random I/O | Sensitive to seeks and locality | Much faster than HDD, but still IOPS-limited | Capable of processing many requests in parallel |
| Queue depth | Deep queues can increase wait and seek time | Can improve utilization up to a point | Leverages multiple queues, though overly deep queues still raise latency |
| Mixed workload | Random I/O can severely degrade sequential throughput | Reads/writes compete for controller and flash | Multiple queues increase parallelism, though contention remains |
| Durability sync | Can be slow due to cache flush/seeks | Depends on firmware, cache, and flush semantics | Depends on controller, power-loss protection, and filesystem |

This table shows general trends only. Actual results depend on device model, filesystem, driver, firmware, cache, temperature, capacity state, and workload.

Do not assume an NVMe device is always faster for every operation. A small synchronous workload with lock contention or frequent `force` calls can be bottlenecked by the application and filesystem rather than device bandwidth.

## 6. Metrics to Measure

### 6.1. Throughput

Throughput measures completed data volume per unit time:

\[
Throughput = \frac{BytesCompleted}{ElapsedTime}
\]

Commonly reported in MB/s or MiB/s. Always specify whether decimal MB or binary MiB is used.

Throughput is useful for scans, backups, copies, sequential reads/writes, and compaction.

### 6.2. IOPS

IOPS is the number of I/O operations completed per second:

\[
IOPS = \frac{OperationsCompleted}{ElapsedTime}
\]

A 4 KiB random benchmark usually focuses more on IOPS and latency than MB/s. At the same 10,000 IOPS, 4 KiB requests and 256 KiB requests yield vastly different byte throughput.

### 6.3. Latency

Latency is the time from issuing an operation to completion within defined boundaries. Measure percentiles:

- p50: half of operations complete faster than or equal to this value.
- p95: 95% of operations complete within this value.
- p99: 99% of operations complete within this value.
- p99.9: used when tail latency is critical.

Average latency can mask a few very slow operations. A system with high throughput but high p99 can cause API timeouts and caller retries.

### 6.4. Queue Depth and Concurrency

Queue depth is the number of I/O requests pending or in flight at a given moment as measured by the tool. Concurrency is the number of operations the application can execute simultaneously.

Increasing queue depth can help the device parallelize work, but can also increase wait times and tail latency. Do not increase thread counts unboundedly to chase peak throughput.

## 7. Request Size and Buffer Size

Request size strongly impacts outcomes:

- Small requests: more API calls for the same byte count; syscall and scheduling overhead can dominate.
- Large requests: improve sequential throughput, but may increase per-request latency and memory usage.
- Small random reads: IOPS and latency are usually the focus.
- Small random writes: pay attention to read-modify-write, write amplification, and synchronization.
- Large batches: reduce force or syscall counts, but callers wait longer.

Test a range of sizes rather than picking one default value:

| Test Group | Example Sizes |
|---|---|
| Random record/page | 4 KiB, 8 KiB, 16 KiB |
| Sequential block | 64 KiB, 256 KiB, 1 MiB |
| Large streaming | 1 MiB, 4 MiB |
| Append batch | 16 KiB, 64 KiB, 256 KiB |

These sizes are starting points for measurement, not universal alignment requirements for all devices. Application record and block structures may require different sizes.

## 8. Page Cache and Device Cache

A file read can be served from the OS page cache instead of reading the device. Consequently:

- The first run may be cold (cold cache).
- Subsequent runs may be warm (warm cache).
- A dataset smaller than RAM can be mostly cached.
- Sequential reads may trigger read-ahead.
- Random reads on a hot set can see high cache hit rates.

If the goal is to measure the storage device, control cache state via a proper benchmark environment. Java provides no portable API to flush the entire OS page cache. Do not assume closing a `FileChannel` clears the cache.

If the goal is to measure production application performance, cache hits are part of real performance and should be measured and reported. Report cold-start scans and warm steady-state separately.

`DirectByteBuffer` does not mean bypassing the page cache. Direct I/O depends on APIs, providers, and OS configuration; do not infer it solely from calling `allocateDirect`.

## 9. Durability Alters Benchmark Results

Writing data into a buffer or page cache is much faster than waiting for data to be synchronized per durability requirements. Benchmarks must therefore use the same durability policy as production.

| Policy | Behavior | Measurable Impact |
|---|---|---|
| Write only | Writes bytes to channel without per-op force | Throughput can be high; data is not confirmed durable |
| Force per record | Calls force after each record | Per-record latency increases, IOPS can drop |
| Group commit | Writes a batch then forces once | Increases throughput, callers wait for batch |
| Checkpoint-based force | Forces every N records or time interval | Balances throughput and data-loss window |
| Force metadata | `force(true)` | May incur additional metadata sync cost |

Java stream `flush()` is not equivalent to `FileChannel.force()`. If an API promises durable acknowledgement, the benchmark must measure time until `force` finishes and the ack is issued—not merely `write` time.

For append-only logs, group commit is typically better suited than per-record force when high throughput is needed while preserving durability guarantees. For random updates, consider a journal or copy-on-write protocol to protect records and associated metadata.

## 10. Choose File Organization by Access Pattern

Access patterns should directly shape data layout:

| Need | Suitable Layout | Reason |
|---|---|---|
| Sequential event logging | Append-only segment | Sequential writes, ordered replay |
| Reading records by ID | Data file + index | Index maps keys to offsets |
| Full data scans | Contiguous record files/segments | Improves locality and reduces file-open overhead |
| Frequent updates | Fixed pages/slots or journal + snapshot | Controls random writes and recovery |
| Large, rarely changing data | Immutable segments + manifest | Stable reads, easy checksums and backups |
| Multi-tenant/partitioned | Per-partition files or segments | Bounds scan scope and locking |

A common design combines:
- An append-only journal for new changes.
- An index for fast key lookups.
- Periodic snapshots to bound replay time.
- Compaction to merge data and purge old versions by policy.

With such designs, benchmarks must measure the full business path, not just isolated `FileChannel` calls.

## 11. Combining Sequential Scans with Random Lookups

For example, an application needs to read all records for one customer:

1. Random lookup of customer ID in an index.
2. Retrieve the list of offsets or pages.
3. Read the corresponding records.
4. Potentially read sequentially within each segment once positioned.
5. Update access state or cache.

A good index can turn a full-file scan into a few random lookups and contiguous reads. However, if the index grows too large or becomes fragmented, random I/O increases.

Indexes can use B-trees, sorted indexes, hash indexes, or sparse indexes as needed. File persistence designs must specify how derived indexes are rebuilt.

## 12. Mixed Workloads and Resource Contention

A background compaction can sequentially read several segments and write a new segment while the foreground serves random lookups. If compaction saturates bandwidth or queues, lookup p99 can spike.

Mitigations include:

- Throttling background scan/compaction rate.
- Using separate queues for foreground and background tasks.
- Capping concurrency per workload class.
- Choosing suitable batch sizes.
- Prioritizing requests with latency objectives.
- Measuring p95/p99 separately per operation type.
- Avoiding long tasks holding store-wide locks.
- Scheduling compaction according to load.

Do not track only aggregate throughput. If background scans raise total throughput while pushing foreground requests past SLA, the system is still underperforming.

## 13. Concurrent Reads/Writes with Positional I/O

Positional reads/writes let threads operate at independent offsets without contending on the channel's current position. Still, the application must control:

- Whether two writes overwrite the same record.
- Whether readers can read mid-update while a writer modifies a record.
- Whether records are protected by checksums/versions.
- How indexes and data files are updated together by protocol.
- Whether per-key, per-page, or per-partition locks are needed.
- How partial crashes across multiple writes are recovered.

Never assume a large positional write is written as a single atomic unit. `FileChannel` may write only part of a buffer. Use write-fully loops, framing, checksums, and transaction protocols.

Across multiple processes, `synchronized` or `ReentrantLock` only coordinates within one JVM. Use `FileLock` or another inter-process mechanism for shared regions, keeping in mind that `FileLock` scope and behavior depend on the OS and provider.

## 14. Queues and Backpressure

If producers submit I/O faster than writers or devices can process it, queues grow. Unbounded queues can grow the heap until the application runs out of memory.

A writer service should have:
- Bounded queues.
- Batching by record count or byte count.
- A batch-collection time threshold.
- Backpressure when the queue nears capacity.
- Clear rejection or timeout contracts on overload.
- Metrics for queue depth, wait time, and batch size.

Under mixed workloads, separate queues can serve sequential appends, random updates, and background scans. Prevent starvation: one workload class must not wait indefinitely because another class keeps claiming slots.

## 15. Designing Fair Benchmarks

A meaningful benchmark must accurately specify the workload and environment.

Factors to fix or record:

1. Storage device and filesystem.
2. OS, Java runtime, and application version.
3. Dataset size and cache state.
4. Request size and sequential/random ratio.
5. Read/write ratio.
6. Thread count and queue depth.
7. Force/sync policy.
8. Warm-up duration and measurement duration.
9. Number of repeated runs.
10. Offset generation method and access distribution.

Do not compare a 1 MiB sequential benchmark against a 4 KiB random benchmark and conclude solely from MB/s. Report request size, IOPS, throughput, and latency together.

### 15.1. Data Preparation

- Create test files before measurement begins.
- Exclude dataset generation time from read measurements.
- Use a dataset large enough for the test objective.
- To measure cold cache, control caching with an appropriate environment and document how it was done.
- To measure warm cache, run warm-up and record the state.
- Use a fixed seed for reproducible random offsets.
- Ensure random offsets never exceed file size.
- Ensure files are not modified by external writers during the benchmark.

A dataset smaller than RAM may measure the page cache more than the device. This is not an error if that is the benchmark goal, provided it is stated clearly.

### 15.2. Warm-Up and Repeated Runs

A single run can be skewed by JIT compilation, filesystem caching, background tasks, or thermal throttling.

Recommended procedure:
- Run warm-up first.
- Measure multiple independent rounds.
- Record p50/p95/p99 and throughput for each round.
- Report median and spread across runs.
- Do not cherry-pick only the fastest run.

For Java benchmarks, JMH works well for CPU logic or appropriate microbenchmarks. However, end-to-end I/O needs a harness running realistic workloads with controlled files, caches, concurrency, and force policies. Do not let random-number generation or serialization dominate runtime if the goal is measuring storage.

## 16. Generating Reproducible Random Offsets

You can use `SplittableRandom` with a fixed seed to generate offsets:

~~~java
import java.util.SplittableRandom;

static long randomOffset(
        SplittableRandom random,
        long fileSize,
        int requestSize) {
    if (requestSize <= 0 || fileSize < requestSize) {
        throw new IllegalArgumentException("File too small or invalid size");
    }

    long slots = fileSize - requestSize + 1;
    return random.nextLong(slots);
}
~~~

This generates arbitrary offsets without guaranteeing alignment. If the format requires records to start at fixed slots, choose a slot index and compute `index * recordSize` via `Math.multiplyExact`.

Use a fixed seed so runs pick the same offset sequence. With multiple workers, derive deterministic per-worker seeds to avoid all threads reading the exact same sequence.

## 17. Design-Level Mixed Workload Example

Suppose a store contains:
- `records.dat`: fixed-size records looked up by offset.
- `index.dat`: maps record IDs to slots.
- `events.log`: append-only events.
- `snapshot.manifest`: current generation.

A mixed workload might look like:

~~~text
Each cycle:
  70 times:
    Pick ID from hot-set distribution
    Look up index
    Read record at offset

  20 times:
    Select record to update
    Write journal record
    Update slot per protocol
    Submit to group commit

  10 times:
    Append new event to events.log
    Write sequentially in batch

Background:
  Sequentially scan old segments
  Build new snapshot
  Verify counts/checksums
  Publish manifest when complete
~~~

These ratios are illustrative only. In real applications, ratios must come from telemetry or workload requirements. Clarify whether one operation represents one business request or one read/write call; a single business request may trigger multiple I/O operations.

## 18. Analyzing Benchmark Results

When interpreting results, correlate workload characteristics with metrics:

- Low sequential throughput: check request size, buffers, CPU copies, page cache, filesystem, and force.
- Low random IOPS: check device latency, queue depth, index lookups, lock contention, and request size.
- Elevated mixed p99: check background I/O, queue starvation, batch forces, long locks, and hot partitions.
- Fast warm vs. slow cold: caching has major impact; examine cold-start requirements.
- More threads without higher throughput: the device may be saturated, or locks/CPU may be the bottleneck.
- Higher throughput with worse p99: queue depth or batch size may be too large.
- Force dominates latency: consider group commit or revising the durability contract; never drop `force` if callers require durability guarantees.

Never optimize based on a single number. Evaluate throughput, latency, CPU, queue depth, error rate, and data durability together.

## 19. Common Benchmarking Mistakes

- Measuring only page-cache writes and calling it durable storage speed.
- Using `flush()` instead of `force()` when production waits for `force()`.
- Comparing different request sizes without disclosing them.
- Testing a random workload on a dataset small enough to sit entirely in cache.
- Skipping warm-up or taking only a single run.
- Letting data/offset generation cost overshadow I/O.
- Allowing antivirus, backup, or indexing tasks to interfere unrecorded.
- Failing to fix seeds or access distributions.
- Using a single thread on NVMe and concluding max throughput.
- Scaling threads unboundedly while ignoring tail latency.
- Reading/writing the same file during benchmarks without a consistency protocol.
- Excluding `force` or readback time from caller-experienced latency.

## 20. Choosing Patterns by Storage Need

| Need | Preferred Pattern | Notes |
|---|---|---|
| Event log | Sequential append | Framing, sequence, checksum, group commit |
| Recovery replay | Sequential read | Checkpoints to avoid scanning from the start |
| Backup/restore | Sequential read/write | Verify digests and manifests |
| Key lookup | Random read | Index, locality, cache, and IOPS |
| Updating fixed records | Random write | Locks, versions, journal, and partial-write recovery |
| Compaction | Sequential read + sequential write | Throttle background bandwidth |
| Database-like workload | Mixed | Measure read/write ratio, hot set, and p99 |
| Snapshot publish | Sequential write + metadata update | Force and commit manifest |

You do not need to force an entire workload into one pattern. Data can be structured so each task uses an appropriate pattern: logs for sequential appends, indexes for random lookups, and immutable snapshots for scans/backups.

## 21. Load Testing and Correctness

A benchmark is only valid if data remains correct afterward. Verify:

- Sequential writes/reads return exact bytes.
- Random reads at written offsets return the right records.
- Random writes do not corrupt neighboring slots.
- Concurrent writes do not overwrite unexpectedly.
- Partial reads/writes are handled.
- Record checksums and versions are valid.
- Mixed workloads neither lose records nor create duplicates.
- Force/group commit satisfies the durability contract.
- Restarts and recovery can read data after simulated crash points.
- Indexes and data files remain consistent.

Never run destructive write benchmarks against production stores. Use test directories and reproducible data.

## 22. Workload Design Checklist

- Identify whether actual operations are sequential, random, or mixed.
- Specify the read/write ratio and proportion of each access pattern.
- Fix request size, batch size, and data range.
- Describe the hot set and offset distribution.
- Choose buffer sizes based on measurements.
- Define concurrency and queue depth.
- Use positional I/O for random access where appropriate.
- Use a single writer or locking protocol for shared write regions.
- Handle partial reads/writes.
- Define durability and force policy prior to benchmarking.
- Measure throughput, IOPS, p50, p95, p99, and queue wait.
- Separate cold-cache and warm-cache tests.
- Use reproducible seeds and datasets.
- Measure background compaction/scans when they run in production.
- Verify correctness and recovery under/after load.

## 23. Principles to Preserve in Source Code

- Organize data according to the dominant access pattern and secondary workloads.
- Append-only logs suit sequential writes and replay.
- Indexes accelerate random reads but must have a rebuild mechanism.
- Positional reads/writes allow independent offset access, but do not solve record atomicity or writer conflicts.
- Random writes must handle partial updates, versions, and checksums.
- Mixed workloads require queues, backpressure, and background I/O throttling.
- Larger buffers are not automatically better; measure both latency and throughput.
- `DirectByteBuffer` does not mean bypassing the page cache.
- `flush()` does not replace `force()` when durability is required.
- Benchmarks must hold request size, concurrency, and durability policy constant when comparing options.
- Measure latency percentiles alongside throughput; never rely solely on averages.
- Use snapshots or locks so benchmarks are unaffected by external writers.
- Validate data after benchmarks and simulate recovery.

Distinguishing sequential, random, and mixed workloads enables selecting the right file layout, access APIs, and I/O coordination. Sequential workloads suit logs, scans, and backups; random workloads suit index lookups and positional updates; mixed workloads reflect applications combining foreground lookups with background appends, snapshots, or compaction. Only when workloads are specified by request size, access ratios, concurrency, caching, and durability policy do benchmarks yield comparable results that meaningfully inform design decisions.
