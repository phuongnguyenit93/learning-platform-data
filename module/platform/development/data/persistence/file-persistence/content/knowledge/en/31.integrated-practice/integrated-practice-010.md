# Measuring Performance Across Different Sync Policies and Dataset Sizes

The performance of a file repository depends on more than disk speed. It also depends on when the application acknowledges a write as complete, how many records are batched before syncing, record size, total dataset size, working set, OS caching, and the number of concurrent writers. A benchmark measuring only `FileChannel.write()` call time can report very high numbers yet fail to reflect the latency of a durable commit.

This lab designs a controlled benchmark comparing sync policies: no `force`, `force` after every record, `force` after a batch, and forcing both data and metadata. We vary record size and total data volume to observe when the workload stays inside the page cache, when the working set grows, and when the filesystem must handle many files or metadata operations. Results must capture throughput, latency percentiles, sync cost, and the actual data-protection guarantees each policy provides.

This lesson belongs to the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, focusing on durable file persistence using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, fsync, inter-process locking, integrity control, crash recovery, backups, and testing to protect data on failure. Examples use Java 11 or newer.

## Objectives

After this lesson, you can:

- Distinguish `write`, `flush`, and `force` in the storage pipeline.
- Describe the durability level and data-loss window of each sync policy.
- Design benchmarks varying record size, dataset size, working set, and access pattern.
- Measure throughput, P50/P95/P99 latency, bytes written, `force` latency, and lock wait.
- Distinguish JVM microbenchmarks from end-to-end repository benchmarks.
- Use JMH to measure write and `force` cost in a controlled workload.
- Design group commit by record count, byte count, or max wait time.
- Recognize the effects of page cache, metadata cache, GC, and write amplification.
- Interpret results without equating high throughput with strong durability.
- Choose a policy matching maximum data-loss tolerances and application SLOs.

## 1. What Should We Measure?

A single write traverses multiple layers:

~~~text
Application
    |
    | serialize / checksum
    v
Java buffer
    |
    | write()
    v
Kernel page cache
    |
    | force() / fsync request
    v
Filesystem / block layer
    |
    v
Device or storage server cache
    |
    v
Persistent media
~~~

The duration of `write()` usually reflects only copying data across the top layers. `flush()` on a buffered stream pushes data from the application buffer down to the underlying stream/channel; it does not implicitly force persistent storage durability. `FileChannel.force()` requests syncing file data to storage according to provider and OS semantics.

Therefore, measure separately:

- **Serialization time**: building record bytes, encoding, and computing checksums.
- **Write time**: writing bytes through Java APIs.
- **Force time**: time spent requesting data/metadata synchronization.
- **Commit latency**: from when the caller submits an update until the API is allowed to acknowledge success.
- **Queueing time**: time a request waits for a writer or group commit.
- **Recovery time**: startup time to verify/replay data after a restart.

The key metric depends on the API contract. If the API returns success only after `force` completes, the benchmark must include `force` in commit latency. If the API returns immediately after `write` and forces in the background, throughput may look higher, yet callers receive a weaker durability guarantee.

## 2. Distinguishing write, flush, and force

| Operation | Meaning | Guarantees Durable Commit? |
|---|---|---|
| Write to Java buffer | Bytes reside only in application buffer | No |
| `BufferedOutputStream.flush()` / `Writer.flush()` | Pushes app buffer down to underlying stream | Does not guarantee by itself |
| `FileChannel.write()` | Writes bytes through channel; data may remain in page cache | Does not guarantee by itself |
| `FileChannel.force(false)` | Requests forcing file content; metadata not fully requested | Depends on contract and provider; do not assume metadata is durable |
| `FileChannel.force(true)` | Requests forcing file content and metadata | Stronger request, still depends on OS/provider/storage |
| Closing stream/channel | Releases resources and executes close semantics | Not a portable replacement for `force` |

`force(false)` is often suitable when file content is what needs syncing and metadata can be rebuilt or does not need syncing at the exact same moment. For appends, updating file size or metadata can matter; verify filesystem semantics and consider `force(true)`.

Java APIs do not promise that calling `force` on a network filesystem has identical semantics to a local device. On network storage, server acknowledgements, controller caches, replication, and failover policies affect durability. Benchmarks must document the storage provider and configuration.

## 3. Sync Policies to Compare

### Policy A: No Force Per Write

The application writes records and may return success before calling `force`. The OS usually flushes data to storage later.

- Throughput can be high because multiple writes coalesce in the kernel/storage layer.
- API-measured latency is low, yet this is not durable commit latency.
- Process crashes, host crashes, or power loss can lose un-synced data.
- Better suited to rebuildable caches, temporary data, or workloads explicitly accepting a data-loss window.

Never call this policy a durable commit merely because `write()` or `close()` returned.

### Policy B: Force After Every Record

After each record, the writer calls `force(false)` or `force(true)` before acknowledging the record as committed.

- Clear commit boundary.
- Each record pays its own synchronization cost.
- Throughput drops sharply when `force` latency dominates.
- P99 latency is often sensitive to storage queues, cache flushes, and slow devices.

This is a solid baseline for strong per-record durability. Document whether metadata is forced.

For appends or file growth, file size and related metadata may also need durability so recovery can locate the trailing record. `force(false)` does not request full metadata forcing; use it for durable acknowledgements only when provider contract and format prove required metadata remains protected. If unproven, use `force(true)` as the stricter baseline.

### Policy C: Group Commit by Batch

The writer writes multiple records and calls `force` once. Only after `force` does it acknowledge the batch's records as committed.

- `force` cost is amortized across multiple records.
- Throughput typically rises when storage has significant fixed `force` overhead.
- Individual records may wait for the batch to fill or time out.
- Larger batches reduce `force` calls but increase queueing delay and uncommitted in-flight data.

Group commit can batch by record count, byte count, or max delay. For example, `force` upon reaching 64 records, 1 MiB, or 5 ms since the first record. These are experimental values, not universal defaults.

### Policy D: Periodic Force

The writer writes continuously and forces on a timer, such as every 100 ms or every second.

There are two ways to define semantics:

1. **Ack after force**: requests wait until the next periodic batch finishes forcing. Durability of acknowledged requests holds under the `force` contract, while latency depends on arrival phase within the cycle.
2. **Ack before force**: requests report success right after `write`; data can be lost within the window between ack and the next `force`.

These two are not equivalent. Benchmarks must measure at the exact point callers receive acknowledgement and document the maximum acknowledged-data-loss window.

### Policy E: Force on Close or Checkpoint

The application forces when closing the repository, rotating segments, or writing a snapshot checkpoint. This suits data recoverable from other sources or workloads with explicit batch lifecycles. It does not guarantee that every acknowledged request survives an unexpected crash.

## 4. Durability and Performance Are Separate Axes

| Policy | Ack Timing | Acknowledged-Data-Loss Window | Force Cost |
|---|---|---|---|
| No `force` | After write/buffer flush | No portable durability bound; ACKed writes can be lost | Low on request path |
| Per-record `force` | After record's `force` | Bounded by `force`/provider durability contract | One `force` per record |
| Group commit | After batch's `force` | ACKed records belong to forced batches; un-ACKed batch may be lost | One `force` per batch |
| Periodic `force`, ack after `force` | After periodic `force` | ACKed records precede the latest successful `force` | Periodic `force` |
| Periodic `force`, ack before `force` | After `write` | Bounded by cycle and crash timing; not a durable ack | Background `force`, loss window exists |
| `force` on close/checkpoint | Usually after workload ends or checkpoint | Updates since last checkpoint can be lost if crash precedes `force` | Fewer forces, weaker durability between checkpoints |

Never compare throughput between two policies while ignoring differing ack semantics. If one policy acknowledges before `force` and another only after `force`, requests/second do not measure equivalent work.

## 5. How Record Size Affects Behavior

Record size governs API call counts, framing overhead, checksums, bytes per `force`, and metadata-to-payload ratio.

A representative starting set:

| Tier | Sample Record Size | What to Observe |
|---|---:|---|
| Very small | 128 B | Call overhead, framing, and `force` dominate |
| Small | 1 KiB | Common record workload, many records per MiB |
| Medium | 16 KiB | Balance between call frequency and payload |
| Large | 256 KiB | Byte throughput, buffer copying, and write batching |
| Very large | 1 MiB | Large writes, allocations, GC, and batch byte limits |

These are sampling points, not sizing standards. Substitute your application's actual record size distribution when available.

Do not benchmark only a fixed record size. Real workloads often have skewed distributions: many small records and occasional large payloads. Use an anonymized size histogram from real data or a seeded synthetic distribution.

## 6. Total Dataset and Working Set

Record size and dataset size are independent variables. Holding record size constant while increasing record count alters:

- File counts and directory entries under file-per-record.
- Log length and scan/recovery duration under append-only logs.
- Snapshot size and serialization/rewrite duration.
- Likelihood that data fits in page cache.
- Index size and cache hit rate.
- Staging, backup, and compaction space needs.

Measure at least three dataset tiers:

1. **Small**: entire dataset and working set fit comfortably in RAM.
2. **Near cache limit**: dataset or working set approaches available cache memory.
3. **Larger than RAM**: working set exceeds page cache, exposing storage I/O.

For example, on a machine with 16 GiB RAM, you might test 128 MiB, 4 GiB, and 32 GiB if storage permits. Choose sizes per test host; never treat these as universal thresholds.

Distinguish **dataset size** from **working-set size**. A 100 GiB dataset where the workload repeatedly reads 1 GiB of hot data may remain nearly cache-resident. Conversely, a 4 GiB dataset accessed uniformly at random can produce heavy cache misses.

For file-per-record layouts, include file count and files-per-directory axes. For single-file logs/snapshots, total bytes and access patterns usually matter more than file count.

## 7. Access Patterns and Read Workloads

Benchmarks should include:

- **Sequential append**: appending records continuously to a log.
- **Sequential read**: scanning a log or snapshot.
- **Random lookup**: reading records by random ID.
- **Hot-set lookup**: most requests targeting a small subset of records.
- **Random update**: updating scattered records.
- **Mixed read/write**: readers and writers running concurrently.
- **Metadata-heavy**: creating/statting/opening/renaming/deleting many small files.

Sync policies primarily affect the write path, yet the read path can suffer indirectly from writeback pressure, lock contention, page-cache pressure, and metadata updates. Measure read latency while writers are active, not only read-only and write-only runs.

## 8. Benchmark Matrix

You do not have to run the full Cartesian product of every variable. Start with a compact matrix and expand around anomalies:

| Axis | Test Values |
|---|---|
| Sync policy | `NONE`, per-record `force(false)`, per-record `force(true)`, group commit, periodic `force` |
| Record size | 128 B, 1 KiB, 16 KiB, 256 KiB; add 1 MiB if relevant |
| Batch size | 1, 16, 64, 256 records or byte limit |
| Batch delay | 0, 1, 5, 20 ms; measure queueing and commit latency |
| Dataset | Smaller than RAM, near cache limit, larger than RAM |
| Access pattern | Sequential, random, hot-set, and mixed |
| Concurrency | 1 writer, multiple producers/1 writer, multiple processes if supported |
| Storage | Local filesystem and target deployment volume/provider |

For fair comparisons, hold record content, checksums, serialization, directory layout, and request counts fixed. Vary only the dimension under study. If one policy enables compression or checksums while another skips them, results no longer isolate sync cost.

For file-per-record, do not inflate file counts unnecessarily when trying only to measure `force` latency. Run a dedicated metadata benchmark at realistic file counts. For logs, test both fresh files and large logs to inspect file-size and storage-capacity effects.

## 9. Preparing the Measurement Environment

Record these details with every result:

- CPU, core count, RAM, and architecture.
- OS, kernel, JVM vendor/version, and JVM flags.
- Filesystem, mount options, volume driver, or network storage protocol.
- Device type, controller/cache policy, and free space.
- Power profile and CPU governor if applicable.
- Whether antivirus/indexer/backup agents scan the benchmark directory.
- Storage encryption, compression, deduplication, and replication settings.
- Number of processes/hosts sharing the storage.

Use a dedicated benchmark directory with ample room for temp files and test data. Never run destructive benchmarks against production repositories. Pause or avoid background workloads when permitted; otherwise record them and repeat runs across multiple windows.

Never compare results from a local SSD with a network share and attribute the whole gap to sync policy. Compare policies on the same storage first, then compare storage providers.

## 10. Warm-Up, Caching, and Run Ordering

The JVM needs warm-up for JIT compilation and code-path stabilization. Storage also maintains multiple caches:

- Java heap and JIT code cache.
- OS page cache.
- Filesystem metadata cache.
- Controller/device cache.
- Network storage server cache.

Run separately:

1. **Warm-cache run**: repeat the workload on the same dataset to measure hot-cache behavior.
2. **Cold/large-working-set run**: use a large enough dataset/working set or clean environment to minimize cache hits.
3. **Steady-state run**: run long enough for writeback, queues, and compaction to reach equilibrium.

Never run arbitrary privileged commands to drop page caches on production hosts. For cold-cache tests, use dedicated test machines and admin-approved procedures. Document how caches were cooled; "restarting the JVM" does not clear the OS page cache.

Run policies in shuffled or alternating order. Always running `NONE` first and `force(true)` last introduces bias from device thermal throttling, cache warming, and background writeback. Repeat runs and report medians/percentiles across trials.

## 11. Metrics to Collect

| Metric | Definition | Helps Understand |
|---|---|---|
| Records/s | Completed records per second | Business throughput |
| MiB/s | Completed payload bytes per second | Data throughput |
| Commit latency | From submit to post-commit ack | Caller experience and durability path |
| P50/P95/P99 | Latency percentiles | Tail latency and outliers |
| Force latency | Isolated duration of `force` | Direct sync cost |
| Queue wait | Time waiting for batch/writer/lock | Batching overhead and contention |
| Bytes written | Actual or device-reported bytes written | Write amplification |
| CPU time | CPU for serialization/checksum/coordination | Non-storage processing cost |
| GC pause/allocation | Pauses and allocated bytes | Buffer/payload overhead |
| Recovery time | Process start to ready | Recoverability |
| Errors/retries | `IOException`, timeouts, checksum/recovery errors | Stability |

Never report mean latency alone. A policy with low mean latency but extreme P99 will cause request timeouts. Use histograms with enough samples and identical percentile calculation across all policies.

For group commit, measure two angles:

- **Batch commit latency**: from batch start until `force` finishes.
- **Per-record end-to-end latency**: from each producer's submission until that record is acked.

The first record in a batch waits longer than the last. Reporting only batch latency hides producer queueing delay.

## 12. Throughput Must Bind to Acknowledgements

Example:

~~~text
Policy A: write -> ack -> force later
Policy B: write -> force -> ack
~~~

Policy A may report higher requests/s because it acknowledges before data is forced. This is not an apples-to-apples comparison if the application requires every success to be durable.

Define throughput as operations **satisfying the acknowledgement contract** per second. If a policy acks before `force`, report acked requests and forced requests as of measurement time separately.

## 13. Group Commit: Batch Count, Bytes, and Time

A writer collects requests from a queue and forces when any threshold triggers:

- `N` records accumulated.
- `B` total payload bytes accumulated.
- `T` time elapsed since the first queued record.
- A shutdown/checkpoint request requires draining the queue.

Pseudo-flow:

~~~text
Producers
   |
   v
Bounded queue
   |
   v
Single writer
   |
   +-- collect until count/bytes/deadline
   |
   v
Write every record in batch
   |
   v
force(false or true)
   |
   v
Complete all batch acknowledgements
~~~

Complete request futures/responses only after `force` succeeds if the contract requires durable acknowledgements. If `force` fails, fail the entire batch or transition the repository into a reconciliation-needed state; never mark part of a batch successful without a commit protocol identifying which records committed.

If batching uses `force(false)`, the same metadata/file-length caveats still apply; batching `force` does not make metadata durable on its own.

The queue must be bounded. If producers outpace storage, an unbounded queue turns backlog into memory exhaustion. Choose a backpressure policy such as block, reject, or timeout; measure both queue depth and rejected requests.

As batch size grows, per-record `force` cost falls while queueing delay rises. Find the balance satisfying both latency SLOs and data-loss bounds. Never optimize records/s by enlarging batches without measuring P99.

## 14. JMH Example: Measuring Batched Write and Force

JMH is well suited for measuring tight repeated loops in the JVM, such as writing pre-serialized payloads and calling `force`. The example below measures synchronous batches on one dedicated channel per benchmark thread. Each invocation is one batch; JMH throughput is thus batches/second. Multiply by batch size to estimate records/second.

This example requires JMH on the test/benchmark classpath. Payloads are pre-built before measurement to isolate write/`force` from serialization cost. This benchmark does not model multi-producer contention on a shared writer.

`benchmarkDirectory` must point to a directory on the filesystem/volume under evaluation. When running JMH, pass `-p benchmarkDirectory=<path-on-target-storage>`; do not leave the default if your working directory resides on a different volume. Use a dedicated test directory with sufficient free space.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.TearDown;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode({Mode.Throughput, Mode.SampleTime})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 5)
@Measurement(iterations = 5, time = 5)
@Fork(3)
public class FileSyncBenchmark {
    @Param({"128", "1024", "16384", "262144"})
    public int recordSize;

    @Param({"1", "16", "128"})
    public int batchSize;

    @Param({"NONE", "DATA", "DATA_AND_METADATA"})
    public String syncPolicy;

    @Param({"./benchmark-data"})
    public String benchmarkDirectory;

    private Path file;
    private FileChannel channel;
    private ByteBuffer payload;

    @Setup(Level.Trial)
    public void setupTrial() throws IOException {
        Path directory = Paths.get(benchmarkDirectory);
        Files.createDirectories(directory);
        file = Files.createTempFile(directory, "file-sync-bench-", ".dat");
        channel = FileChannel.open(
                file,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING);

        byte[] bytes = new byte[recordSize];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) (i * 31);
        }
        payload = ByteBuffer.wrap(bytes);
    }

    @Setup(Level.Iteration)
    public void resetIteration() throws IOException {
        channel.truncate(0);
        channel.position(0);
    }

    @Benchmark
    public void appendAndCommitBatch() throws IOException {
        for (int record = 0; record < batchSize; record++) {
            payload.clear();
            while (payload.hasRemaining()) {
                int written = channel.write(payload);
                if (written == 0) {
                    throw new IOException("File write made no progress");
                }
            }
        }

        if ("DATA".equals(syncPolicy)) {
            channel.force(false);
        } else if ("DATA_AND_METADATA".equals(syncPolicy)) {
            channel.force(true);
        } else if (!"NONE".equals(syncPolicy)) {
            throw new IllegalArgumentException(
                    "Unknown sync policy: " + syncPolicy);
        }
    }

    @TearDown(Level.Trial)
    public void tearDownTrial() throws IOException {
        if (channel != null) {
            channel.close();
        }
        if (file != null) {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Interpretation:

- `batchSize=1` with `DATA`/`DATA_AND_METADATA` approximates per-record `force`.
- `batchSize>1` measures batched writes followed by a single `force`.
- `NONE` measures the unforced write path; do not treat it as durable commit.
- `DATA` calls `force(false)`; `DATA_AND_METADATA` calls `force(true)`.
- Each thread owns a separate file, so this benchmark does not measure lock contention or multi-writer coordination.
- Payloads are fixed, excluding framing, checksums, serialization, and indexing.
- The file truncates between iterations; this is primarily a warm-cache microbenchmark rather than a cold-storage benchmark.

Run a separate serialization/checksum benchmark to quantify CPU cost. Then run macrobenchmarks against the real repository to measure locks, directory layouts, indexes, group queues, and multi-process contention.

## 15. Measuring Group Commit with Multiple Producers

The JMH benchmark above batches inside one thread. To measure a real group-commit system, use at least one writer thread and multiple producers:

1. Producer builds request and records monotonic submit timestamp.
2. Producer submits request to bounded queue.
3. Writer takes the first request and collects up to count/byte/deadline bounds.
4. Writer writes all records in the batch.
5. Writer calls `force` per policy.
6. Writer completes each request's future after `force`.
7. Producer records completion timestamp upon receiving result.

Per-record latency runs from step 1 to step 7. It includes queue wait, batch wait, write, and `force`. Measure these segments separately to determine whether larger batches actually save `force` overhead or merely shift latency into queue waiting.

Never compute latencies from timestamps across unsynchronized hosts. Within the same JVM benchmark, use `System.nanoTime()` for elapsed durations; never use wall-clock time to measure durations.

## 16. Isolating Serialization, Checksum, and Sync Costs

Run separate measurements:

| Run | Work Measured | Purpose |
|---|---|---|
| CPU-only | Serialize payload into byte array | Encoding cost |
| Checksum-only | Hash existing payload | Integrity cost |
| Write-only | `FileChannel.write`, no `force` | Write path and page cache |
| Force-only | `force` previously written data | Sync cost on existing file |
| Write + force | Write then `force` per policy | Commit path |
| End-to-end | Repository API, locks, indexes, and ack | Real user performance |

Never simply subtract CPU time from total time to infer `force` time if steps overlap or experience cache/queue effects. Measure separately to observe trends, while still reporting end-to-end metrics.

## 17. Impact of Record Count and Layout

Two datasets of identical total size can exhibit vastly different performance depending on layout:

| Layout | Variables to Inspect |
|---|---|
| Single large snapshot | Serialization/rewrite bytes, sequential I/O, temp space, and atomic replace |
| One file per record | File count, directory fan-out, open/stat/close overhead, and backup metadata |
| Append-only log | File length, append position, scan/replay, and tail recovery |
| Segmented log | Segment size, rotation frequency, manifest, and retention |
| Snapshot + WAL | WAL growth, checkpoint frequency, replay length, and `force` cadence |
| Immutable generations | Copy-on-write ratio, retained generation count, pointer publication, and GC |

When comparing layouts, use identical logical datasets and workloads. If a layout includes indexes, build and update indexes under the same consistency contract; never omit indexes from one model just to lighten its benchmark.

## 18. Caching and Writeback Can Skew Conclusions

A short write-only benchmark may measure only the speed of copying into the page cache rather than sustainable storage speed. Once the kernel triggers writeback, throughput can drop and latency can spike.

To detect this:

- Run long enough for written data to substantially exceed cache budgets.
- Monitor dirty pages/writeback and device utilization with appropriate OS tools.
- Measure both warm-cache and large-working-set regimes.
- Inspect throughput across time windows rather than only an overall average.
- Re-run after storage drains pending writes.

Never drop entire OS caches via privileged operations on production hosts. Use a dedicated benchmark environment and document cache-reset methods.

## 19. Force Latency and Tail Latency

`force` latency can fluctuate widely due to:

- Storage flush queues.
- Controller cache policies.
- Device garbage collection or internal compaction.
- Network round trips and server queues.
- Filesystem journal/metadata updates.
- Other processes writing to the same storage.

Therefore, record histograms of `force` and commit latency. If P50 is low yet P99 is high, check whether outliers align with queue depth, device busy periods, checkpoints, backups, or network retransmissions.

Never take a single fast `force` call as proof of consistent durability or performance. Run many iterations, multiple forks/processes, and sustained durations.

## 20. Throughput, Batch Size, and Trade-Offs

With group commit, total `force` time amortizes across records while batches wait to accumulate. Roughly:

~~~text
effective record cost
  = write cost per record
  + force cost per batch / records per batch
  + queueing and coordination cost
~~~

As batch size increases:

- `force` calls per record drop.
- Throughput tends to rise until storage bandwidth or CPU saturates.
- Queue wait and commit latency can increase.
- Memory queues and batch buffers consume more capacity.
- A single `force` failure affects more requests in the batch.

Find a batch size meeting throughput targets, P99 latency, and the durability contract simultaneously. Use a byte threshold instead of record count when record sizes vary widely.

## 21. Measuring Recovery and Operational Costs

A policy optimized for fast writes may accumulate large WALs or pending data, making recovery expensive. Measure:

- Process start until repository readiness.
- Bytes/records scanned or replayed.
- Checksum verification time.
- Index rebuild time.
- Number of temp/staging files to clean up.
- Checkpoint/compaction duration.
- Backup and restore duration.

Set recovery targets before benchmarking. If readiness is required within 60 seconds, a design requiring 30 minutes of log replay fails regardless of high write throughput.

## 22. Testing Crashes and Durability Separately from Benchmarks

Performance benchmarks do not prove data survives power loss. Design separate fault-injection tests:

- Kill process before write.
- Kill process mid-record.
- Kill process after write, before `force`.
- Kill process after `force`, before ack.
- Kill process after ack.
- Reboot host or storage service in an appropriate test environment.

After each run, scan record framing, sequences, checksums, and operation IDs. Count:

- ACKed records still present.
- Un-ACKed records partially or completely present.
- Corrupted or duplicate records.
- Whether indexes/manifests reference valid data.

Never run power-cut tests on devices holding critical data. If the durability contract covers power loss, use a hardware lab and approved test procedures. The `force` API is only part of the contract; controllers and storage servers must also comply.

## 23. Common Benchmarking Mistakes

### Comparing Write-Only Against Durable Commit

Unforced writes return quickly because they do less work. Compare commit latency under identical ack contracts.

### Using flush Instead of force

`flush` only pushes application buffers. It does not inherently synchronize to persistent media.

### Measuring Too Few Records

Short workloads can stay entirely inside the page cache. Run longer and scale up dataset/working-set sizes.

### Using Only One Record Size

Small records expose call/metadata/`force` overhead; large records expose byte throughput and memory copying. Measure multiple tiers.

### Ignoring P99

Means hide tail latency. Record P50/P95/P99 along with timeouts/errors.

### Ignoring Group-Commit Queue Wait

`force` cost drops, yet producers still wait on batches. Measure end-to-end from submit to ack.

### Including Serialization in One Policy but Omitting in Another

Keep payloads and framing identical or measure components separately.

### Running Policies in a Fixed Order

Caches and devices drift over time. Shuffle execution order, repeat runs, and document the environment.

### Drawing Multi-Process Conclusions from Microbenchmarks

A thread writing its own file models neither lock contention, shared directories, nor cross-process coordination. Run macrobenchmarks matching real topology.

### Treating Successful force as Power-Loss Proof

Real outcomes depend on OS, filesystem, controller, server, and media. Run appropriate fault injection.

## 24. Benchmark Report Template

Every result should record:

| Field | Example Contents |
|---|---|
| Environment ID | Host, OS, JVM, filesystem/provider, and storage device |
| Dataset | Total bytes, record count, record size distribution |
| Working set | Percentage of dataset accessed frequently |
| Access pattern | Sequential append, random lookup, mixed |
| Sync policy | `NONE`, `force(false)`, `force(true)`, group commit count/bytes/time |
| Ack contract | Ack before `force` or after `force` |
| Concurrency | Producer, writer, process, and host counts |
| Throughput | Records/s, MiB/s, and batches/s |
| Latency | P50/P95/P99 commit, `force`, and queue wait |
| Resources | CPU, GC, memory, device utilization, and queue depth |
| Recovery | Startup, replay, verification, and index rebuild times |
| Correctness | Record loss/corruption/duplicates after fault injection |
| Repetitions | Warm-up, measurement iterations, forks, and test order |

Never merge runs with differing datasets, cache states, or ack semantics into a single average.

## 25. Interpreting Results and Choosing a Policy

Common patterns:

- If `NONE` is vastly faster than per-record `force`, storage has high sync overhead; evaluate group commit.
- If group commit raises throughput yet P99 breaches SLO, lower batch delay or batch size.
- If `force(true)` is slower than `force(false)`, identify which metadata genuinely requires durability and check the contract before choosing.
- If small records yield low throughput, profile framing, checksum, syscall, and metadata overhead.
- If large datasets raise latency, inspect page-cache hit rates, index size, directory fan-out, and storage queues.
- If read latency rises during writes, inspect writeback pressure, lock scope, and shared-device contention.
- If local benchmarks shine while shared volumes lag, measure network round trips, server caches, locks, and metadata ops separately.

No single policy is universally optimal. Rebuildable data can use write-behind with an accepted loss window. Critical business data generally demands durable acknowledgements. Group commit is often a strong compromise when per-record `force` is too costly yet callers must wait for commit.

## 26. End-to-End Practice Workflow

1. Write the durability contract: which operations are ACKed, what data may be lost, and for what max window.
2. Choose a fixed record format with length, sequence/ID, and checksum.
3. Generate datasets across multiple record sizes and total dataset sizes.
4. Define working set, random/sequential access, and concurrency.
5. Run an unforced write-only baseline; label it clearly as non-durable commit.
6. Run `force(false)` and `force(true)` per record.
7. Run group commit varying batch count, bytes, and delay.
8. Run periodic `force` with both ack-after-force and ack-before-force if evaluating those semantics.
9. Measure throughput, P50/P95/P99, `force` latency, queue wait, CPU/GC, and storage metrics.
10. Repeat on warm-cache and large-working-set datasets.
11. Run read workloads concurrently with active writers.
12. Measure restart, recovery, backup, and restore.
13. Run fault injection to verify ACKed records.
14. Select a policy matching the correctness contract and SLOs, documenting trade-offs.

## Hands-On Exercise

Build a Java 11 program writing fixed records to a log file. Each record includes magic, version, length, sequence, payload, and checksum. Use the same payload generator across all runs. Compare four policies: no `force`, per-record `force(false)`, per-record `force(true)`, and group commit. For group commit, test batches of 1, 16, 64, and 256 records; add byte and timeout thresholds.

Test record sizes of 128 B, 1 KiB, 16 KiB, and 256 KiB. Create datasets smaller than RAM, near cache capacity, and larger than RAM on your test host. For file-per-record layouts, also vary file counts and files per directory. For append logs, run sequential appends and recovery scans. Keep record content, checksums, operation counts, and ack semantics identical.

Collect records/s, MiB/s, P50/P95/P99 commit latency, `force` latency, queue wait, bytes written, CPU, GC, recovery time, and error counts. Run multiple repetitions after warm-up and shuffle policy order. Then kill the process before `force`, after `force`, and after ack; restart, scan checksums, and verify zero ACKed records are lost per contract. Write a report stating which policy meets SLOs, which provides suitable durability, which batch size balances trade-offs best, and the limitations of results on the tested filesystem.
