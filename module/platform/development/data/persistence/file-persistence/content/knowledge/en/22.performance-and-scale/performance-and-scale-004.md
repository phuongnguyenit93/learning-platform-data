# Choosing Block Size and Segment Size Through Measurement

Block size and segment size directly impact read/write speed, OS call counts, metadata footprint, memory usage, recovery time, and compaction cost in a file store. Choosing blocks that are too small can generate excessive I/O and checksum operations; choosing blocks that are too large can increase read amplification, buffer memory, and the scope that must be reprocessed on errors. Segments that are too small inflate file counts and management overhead; segments that are too large prolong recovery, compaction, and resource retention times.

There is no single optimal pair of sizes for every application. Suitable sizes depend on record size, sequential/random read ratio, required durability, storage device, filesystem, concurrency, caching, and latency targets. The reliable approach is to define representative workloads, build a configuration matrix, measure in an environment close to production, and evaluate both performance and operational costs.

## Distinguishing Record, Block, Buffer, and Segment

These terms are often conflated but play distinct roles:

| Concept | Meaning | Example |
|---|---|---|
| Record | Logical unit stored or queried by the application | An event, a customer, a transaction |
| Block/chunk | Unit of data checksummed, compressed, encrypted, read, or repaired as a group | 64 KiB payload with CRC |
| I/O buffer | RAM region batching bytes before calling read/write | 64 KiB `ByteBuffer` |
| Filesystem block/page | Internal management unit of the OS or device | Page cache, allocation unit |
| Segment | A file or log region with an independent lifecycle, usually rolled over at a threshold | `log-000042.dat` |

A record may be smaller than a block, equal to a block, or span multiple blocks. A block may reside inside a segment; a segment typically contains many blocks and many records. An I/O buffer may be larger or smaller than a logical block. Never assume all these sizes must be equal.

For example, an application might have records averaging 700 bytes, group multiple records into 64 KiB blocks for CRC calculation, use a 256 KiB I/O buffer for sequential writes, and roll over segments every 256 MiB. These are four distinct units chosen for different objectives.

## How Does Block Size Affect Behavior?

### Small Blocks

Advantages:

- Random reads of small regions avoid excessive over-reading.
- Checksums isolate errors more precisely.
- A corrupted block usually affects less data.
- Easier to re-fetch or repair a chunk from a replica.
- Well-suited to small records and random I/O workloads.

Costs:

- More headers, checksums, and metadata entries.
- More block processing iterations, loops, and I/O calls if buffers are also small.
- Compression can be less effective because each block has less repetitive data to exploit.
- Block indexes grow larger and can consume more RAM.
- A large request may have to open and verify many blocks.

### Large Blocks

Advantages:

- Fewer headers/checksums/metadata entries per MiB.
- Favorable for sequential reads/writes and batching.
- Can improve compression ratios.
- Fewer index entries when indexing by block.

Costs:

- Reading a small record can pull in many unnecessary bytes.
- A single checksum failure can force re-reading or recovering a larger region.
- Larger buffers and working sets increase heap/direct memory and cache pressure.
- Decompressing or decrypting a block can cause latency spikes.
- If a block must be rewritten on updates, write amplification can rise.

Block size should match how the application reads and verifies data. If most queries fetch a small record by key, large blocks cause read amplification. If the system primarily scans logs sequentially, larger blocks can cut overhead and raise throughput.

## How Does Segment Size Affect Behavior?

A segment is the rollover unit of a log or data file. In an append-only log, the writer appends to the active segment until reaching a threshold, then seals it and opens a new segment.

### Small Segments

- Recovery scans smaller individual files; easier to skip or isolate a corrupt segment.
- Compaction and upload/backup can process smaller units.
- Bounds lock or resource hold durations per segment.
- Easier to distribute work across workers when segments are independent.

However, small segments create more files, manifest entries, file descriptor turnover, directory operations, metadata, and cleanup tasks. Indexes may need more mappings. Too many small segments force startup to open and scan numerous files and increase scheduling overhead.

### Large Segments

- Fewer files and less management metadata.
- Longer sequential writes to a single file, reducing rollover frequency.
- Can favor backups, scans, and sequential compression.
- Fewer segments to open and track.

However, large segments prolong scan/recovery times, extend the scope pinned by readers, make compaction more I/O-intensive, and can lengthen locking or cleanup windows. If a segment is corrupted mid-file, the volume of data needing isolation or rebuilding can be large.

Segment size is not merely a throughput parameter. It is also a natural boundary for recovery time, retention, compaction scheduling, backup granularity, and failure blast radius.

## Workloads to Measure

Before selecting sizes, specify realistic workloads:

| Workload | Characteristics | What to Observe |
|---|---|---|
| Sequential log append | Contiguous writes, minimal seeks | MiB/s, write latency, rollover cost |
| Sequential read | Replay, backup, export, scrub | MiB/s, CPU/checksums, page cache |
| Random read | Record lookup by key/offset | p95/p99 latency, read amplification |
| Small updates | Index or small record updates | Write amplification, lock contention |
| Snapshot | Read many blocks and write new generation | Throughput, peak memory, pause time |
| Compaction | Read multiple segments, rewrite live data | Total I/O, CPU, temp space, duration |
| Recovery | Scan segments and replay records | Startup time, bytes scanned, replay rate |
| Scrubbing | Read all cold/infrequently used data | Full-sweep duration, I/O budget |

Do not benchmark only a sequential write loop and conclude the configuration works for the entire system. A configuration with high write throughput may cause slow random reads or violate recovery SLOs.

## Define Objectives Before Running Benchmarks

Set measurable targets:

- Minimum append or scan throughput.
- Maximum p95/p99 latency for record reads and commits.
- Maximum startup/recovery time after a crash.
- Maximum compaction duration and I/O budget.
- Maximum RAM/direct memory for buffers and indexes.
- Maximum write/read amplification.
- Maximum time for a full-data scrub.
- Maximum file/segment count that startup and catalogs can manage.

For example, a service might require 150 MiB/s append throughput, p99 random read under 8 ms, single-node recovery under 90 seconds, and compaction increasing p99 by no more than 20%. These numbers illustrate how to write SLOs; use targets from your actual system.

Without clear objectives, benchmarking easily degenerates into picking whichever configuration achieves the highest throughput in a single test, even if it fails latency or recovery requirements.

## Building a Test Configuration Matrix

Select a candidate set broad enough to explore tradeoffs yet tractable to repeat. Example starting point:

| Parameter | Illustrative Test Values |
|---|---|
| Block/chunk | 4 KiB, 16 KiB, 64 KiB, 256 KiB, 1 MiB |
| I/O buffer | 16 KiB, 64 KiB, 256 KiB, 1 MiB |
| Segment | 64 MiB, 256 MiB, 1 GiB |
| Record size | Realistic distribution: small, medium, large |
| Concurrency | 1, typical workers, peak workers |
| Durability cadence | Per transaction or fixed byte/record group |

These are exploration points, not optimal defaults. You can narrow or expand them after the initial round. Ensure block size, segment size, and durability cadence are compatible if the benchmark requires divisibility; otherwise, explicitly handle partial tails at block/segment boundaries.

Do not change block size, segment size, compression, checksum algorithm, thread count, and force cadence simultaneously and attribute results to one parameter. Hold other factors constant when testing one variable, then test top combined candidates for interaction effects.

### Two Testing Phases

1. **Screening:** test a wider range of block and segment sizes against core workloads to eliminate clearly inferior options.
2. **Validation:** rerun top candidates with mixed workloads, real durability, restarts, recovery, compaction, and peak load.

If block and segment sizes interact, use a factorial matrix on the narrowed candidates—for example, 16/64/256 KiB blocks paired with 64/256/1024 MiB segments under a fixed I/O buffer and force policy.

## Designing Fair Benchmarks

A meaningful benchmark must resemble how the real system uses files:

- Use the same record format, framing, checksums, and compression as production.
- Test data must have realistic size and entropy distributions.
- Dataset must exceed cache if measuring the device, or deliberately fit in cache if measuring cache-hit workloads.
- Identical `FileStore`, filesystem mount options, JVM, heap, direct memory, and CPU quotas.
- Identical writer/reader counts, concurrency, and read/write ratios.
- Identical commit policy and force cadence.
- Use a fresh test directory or reset properly between runs.
- Prevent antivirus, backups, scrubbers, or background jobs from adding uncontrolled load to specific runs.

Measure both warm-cache and cold-cache runs. Warm-cache reflects data already resident in the page cache; cold-cache approximates device reads. You cannot assume a restart always clears the page cache. In shared environments, document limitations when cache state cannot be controlled.

## Metrics That Must Be Recorded

Do not record only MiB/s. A results table should include:

| Group | Metrics |
|---|---|
| Throughput | records/s, MiB/s, transactions/s |
| Latency | p50, p95, p99, max; separately for read, append, commit, force |
| I/O | bytes read/written, IOPS, queue depth, read/write amplification |
| CPU | CPU time, utilization, cycles if available, checksum/compression cost |
| Memory | heap, direct buffers, allocation rate, GC pauses, page cache if observable |
| File layout | segment count, average size, file descriptors, manifest/index size |
| Recovery | scan time, bytes replayed, records replayed, total startup |
| Maintenance | compaction duration, temporary bytes, scrub duration |
| Correctness | checksum mismatches, record counts, invariants, data loss/duplicates |

Read amplification can be computed as:

`read amplification = actual bytes read / useful payload bytes returned`

Write amplification can be computed as:

`write amplification = physical bytes written through storage layer / logical data bytes written by application`

If physical bytes cannot be measured, specify the proxy used—such as bytes written via `FileChannel` or OS-reported bytes. Never label single-layer metrics as physical write amplification without measuring at the device layer.

## Measuring Latency Properly

Average throughput can hide long pauses. In particular, p99 can spike when:

- Large buffers trigger allocations or GC.
- Segment rollover requires file creation, manifest updates, and `force`.
- Compaction competes for I/O with foreground requests.
- Checksums/compression run synchronously on the writer.
- `force` waits for device completion.
- Multiple threads wait on locks or queues.

Measure individual phases separately:

- Record serialization time.
- Channel append time.
- Force/commit time.
- Segment rollover time.
- Block read and checksum verification time.
- Segment open/scan time during recovery.

Record histograms or raw latency samples with clear units. Do not average per-worker p99 values to estimate system-wide p99; merge histograms or raw samples properly.

## Java Example: Sequential Write Benchmark by Block and Segment

The snippet below is a simple harness to compare batching and rollover costs. It uses a direct `ByteBuffer`, writes sequentially, forces content at a fixed cadence, and returns throughput along with segment and force counts. For fair comparison, choose values so `blockBytes` divides `forceEveryBytes`, `forceEveryBytes` divides `segmentBytes`, and `segmentBytes` divides `totalBytes`.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

record RunResult(
    long bytesWritten,
    long elapsedNanos,
    long segmentCount,
    long forceCount
) {
    double mibPerSecond() {
        return bytesWritten * 1_000_000_000.0
            / elapsedNanos / (1024.0 * 1024.0);
    }
}

final class SegmentBenchmark {
    static RunResult run(
            Path emptyOutputDirectory,
            int blockBytes,
            long segmentBytes,
            long totalBytes,
            long forceEveryBytes) throws IOException {

        if (blockBytes <= 0 || segmentBytes <= 0 || totalBytes <= 0
                || forceEveryBytes <= 0
                || segmentBytes % blockBytes != 0
                || forceEveryBytes % blockBytes != 0
                || segmentBytes % forceEveryBytes != 0
                || totalBytes % segmentBytes != 0) {
            throw new IllegalArgumentException(
                "Sizes must be positive and evenly divisible for the benchmark");
        }

        Files.createDirectories(emptyOutputDirectory);
        ByteBuffer buffer = ByteBuffer.allocateDirect(blockBytes);
        long writtenTotal = 0;
        long writtenInSegment = 0;
        long bytesSinceForce = 0;
        long segmentCount = 0;
        long forceCount = 0;
        FileChannel channel = null;
        long start = System.nanoTime();

        try {
            while (writtenTotal < totalBytes) {
                if (channel == null) {
                    Path segment = emptyOutputDirectory.resolve(
                        "segment-" + segmentCount + ".dat");
                    channel = FileChannel.open(
                        segment,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE);
                    writtenInSegment = 0;
                }

                int count = (int) Math.min(
                    blockBytes, segmentBytes - writtenInSegment);
                buffer.clear();
                buffer.limit(count);
                while (buffer.hasRemaining()) {
                    buffer.put((byte) 0x5A);
                }
                buffer.flip();

                while (buffer.hasRemaining()) {
                    int n = channel.write(buffer);
                    if (n == 0) {
                        Thread.yield();
                    }
                }

                writtenTotal += count;
                writtenInSegment += count;
                bytesSinceForce += count;

                if (bytesSinceForce == forceEveryBytes) {
                    channel.force(false);
                    forceCount++;
                    bytesSinceForce = 0;
                }

                if (writtenInSegment == segmentBytes) {
                    channel.close();
                    channel = null;
                    segmentCount++;
                }
            }
        } finally {
            if (channel != null) {
                channel.close();
            }
        }

        long elapsed = System.nanoTime() - start;
        return new RunResult(
            writtenTotal, elapsed, segmentCount, forceCount);
    }
}
~~~

Each run requires a dedicated empty output directory. This example only measures sequential writes with repeated byte content to compare overhead; it does not reflect production entropy, record encoding, checksums, or compression. In real benchmarks, fill the buffer with realistic payloads/records and verify data after writing.

`force(false)` is invoked at the same byte interval across all configurations. It requests file-content synchronization under the Java contract, but this harness does not sync directory entries and does not prove segment filename durability across power loss. Measure publish/rename and directory sync costs separately on the target platform. Varying force cadence along with segment size mixes segment effects with sync frequency effects.

## Measuring Recovery and Compaction by Segment Size

To choose segment size, prepare a fixed dataset of identical total size split into different segment sizes. Then:

1. Cleanly close the store and measure reopen time.
2. Simulate a crash in a trailing segment, run recovery, and measure bytes/records scanned.
3. Run compaction with the same live-record ratio.
4. Measure temporary space, open file counts, manifest publish time, and cleanup.
5. Run a full scrub and count file opens and metadata operations.

Small segments can make startup spend excessive time opening many files. Large segments can stretch recovery of a single segment. A good configuration satisfies both recovery SLOs and throughput, not merely having the fewest files.

A rough estimate for segment count:

`segment count ≈ ceil(total stored bytes / segment size)`

If each segment requires a manifest entry, index entry, or fixed metadata, metadata cost grows roughly with segment count. However, recovery time also depends on record count, framing, checksums, indexes, and actual read speed; it cannot be inferred from file count alone.

## Estimating Recovery Time

An approximate model:

`recovery time ≈ open/scan overhead + bytes scanned / scan throughput + records replayed / replay rate`

Where:

- Open/scan overhead grows with segment count.
- Bytes scanned depend on checkpointing and the size of segments needing scanning.
- Replay rate depends on apply logic, index updates, checksums, and CPU.

Set a bound on post-crash replay time. If segment size pushes recovery past that bound, reduce segment size or increase checkpoint frequency—while measuring the extra metadata/force overhead those changes introduce.

## Measuring Write Amplification and Compaction Cost

In append-only logs, compaction reads old segments, discards superseded/deleted records, and writes live records anew. If segments are too large:

- One compaction pass may read/write massive amounts of data.
- Substantial temporary space is needed.
- Old files stay pinned for readers longer.
- Compaction work is harder to split if the format only publishes per segment.

If segments are too small:

- Many files must be opened, closed, and scheduled.
- Manifests and indexes hold many entries.
- Compaction can emit many small output segments.
- Cleanup and retention incur heavy metadata operations.

Measure bytes read/written during compaction, live-record ratio, CPU time, temporary space, and how long old files remain pinned. Run at least two workloads: high live ratio and low live ratio. A segment size suited to a nearly append-only log may perform poorly when data is frequently updated or deleted.

## Cache, Alignment, and Memory

Block size must be evaluated alongside caching:

- Overly large blocks can evict other useful data from the page cache.
- Small blocks generate more requests and metadata, yet keep working sets smaller.
- Direct buffers avoid some heap copies but consume native memory; bound total buffer capacity.
- Heap buffers are simpler to manage but can increase allocation/GC if recreated repeatedly.
- Memory-mapped I/O has different page fault and eviction behavior than `FileChannel` read/write; benchmark it separately rather than extrapolating from one API to another.

Alignment with pages or sectors can influence efficiency, though you should not assume the filesystem block size is automatically the optimal application size. The OS and storage device have their own caches, read-ahead, write combining, and translation layers.

If using per-block encryption or compression, measure compressed/encrypted payload sizes, CPU costs, and the ability to read a block independently. Nonces, authentication tags, and checksums must be bound to the block ID/generation so versions cannot be mixed.

## Benchmarking Warm, Cold, and Mixed Workloads

Include at least these modes:

| Mode | How to Run | Question |
|---|---|---|
| Warm cache | Repeatedly read the same dataset | What is cache-hit performance? |
| Cold/large dataset | Dataset larger than cache or controlled cache | What is real device read performance? |
| Sequential | Sequential reads/writes | What is peak throughput? |
| Random | Random offset/record reads | What are p95/p99 and read amplification? |
| Mixed | Production read/write ratios | How do operations compete? |
| Maintenance under load | Run compaction/scrub alongside requests | How much is tail latency impacted? |

If the page cache cannot be cleared in your benchmark environment, never call a second run cold-cache. Use a sufficiently large dataset, explicitly state cache state, or run on a dedicated test machine/volume with proper cache control procedures.

## Execution and Analysis Workflow

1. **Lock down the workload:** obtain traces or statistics on record sizes, read/write ratio, random/sequential ratio, and concurrency.
2. **Lock down SLOs:** throughput, p99, recovery, compaction, scrub, and memory.
3. **Fix the environment:** device, filesystem, JVM, heap, CPU, cache, and force policy.
4. **Pick candidates:** construct a matrix of block, buffer, and segment sizes.
5. **Warm-up:** run long enough for JIT, caches, and devices to stabilize; exclude warm-up from results.
6. **Repeat runs:** randomize configuration order to reduce bias from thermal effects, cache, and background load.
7. **Collect histograms:** retain p50/p95/p99 and necessary raw data.
8. **Test durability:** run with identical force policy, measure force latency, and verify data after restarts.
9. **Test maintenance:** run recovery, compaction, scrubbing, and backup.
10. **Compare against SLOs:** eliminate configurations violating correctness or recovery before comparing throughput.
11. **Pick a configuration with headroom:** do not pick a point barely passing in an ideal benchmark environment.
12. **Validate with a canary:** deploy to real workloads with observability and configuration rollback capability.

A benchmark pass must run long enough to observe multiple segment rollovers. If the dataset fits in a single segment, you have not measured segment rotation overhead. If only one segment exists, you have not exercised the file counts and metadata startup must manage.

## How to Read Results

Suppose a benchmark yields:

| Block | Segment | Sequential Write | Random Read p99 | Recovery | Segments |
|---:|---:|---:|---:|---:|---:|
| 16 KiB | 64 MiB | 180 MiB/s | 5.1 ms | 42 s | 64 |
| 64 KiB | 256 MiB | 225 MiB/s | 5.8 ms | 55 s | 16 |
| 256 KiB | 1 GiB | 238 MiB/s | 12.4 ms | 132 s | 4 |

This is hypothetical data illustrating how to evaluate results. The 256 KiB / 1 GiB configuration has the highest throughput, yet worse random-read p99 and recovery time. If random-read or recovery SLOs are strict, the middle configuration may be better. If the workload is mostly sequential scans and longer recovery is acceptable, the larger configuration may fit.

Do not combine metrics with different units into an arbitrary weighted score. First disqualify configurations failing hard SLOs; then compare headroom, operational cost, memory, and recoverability.

## Common Benchmarking Mistakes

- Using a dataset smaller than RAM and drawing conclusions about device speed.
- Measuring once and picking the best result.
- Comparing configurations with different force cadences.
- Using all-zero payloads or overly compressible data when production stores different entropy.
- Missing segment rollover because the test was too short.
- Measuring only throughput without p99, recovery, and compaction.
- Reusing the same output directory so leftover files skew results.
- Letting antivirus, backups, or scrubbers run intermittently unrecorded.
- Failing to verify data after benchmarks; a fast yet corrupting configuration looks good.
- Benchmarking `FileChannel` and extrapolating to `mmap` or another filesystem.
- Comparing across different devices/drivers without controlling environmental variables.
- Picking a configuration right at the SLO edge with no headroom for peak load or device degradation.

## Post-Selection Implementation Recommendations

Once block and segment sizes are chosen:

- Record sizes in the format version or manifest if they affect layout.
- Enforce min/max bounds when reading lengths from files; never blindly trust file-supplied sizes.
- Apply identical rules in writers, readers, scrubbers, backups, and recovery.
- Support reading older segments if segment size changes without altering record format.
- Version the format if block framing or checksums change.
- Emit metrics for segment count, average segment size, block reads/writes, and rollovers.
- Include benchmarks in regression checks before changing critical settings.
- Test recovery and compaction at the largest expected data scale.

Block size and segment size do not have to remain immutable forever. A manifest can record the layout per generation so the system can transition smoothly to a new generation. Readers must follow the generation's metadata rather than a hardcoded global constant.

## Decision Checklist

Before finalizing configuration, answer:

- Is block size used for checksums, compression, indexing, I/O, or all of them?
- How are record sizes distributed; can records exceed block size?
- Are random reads an important workload?
- Was buffer size measured separately from block size?
- How does segment size change file count, startup, and compaction?
- Does recovery meet RTO when scanning trailing segments?
- Do force cadence and directory publish policies match production?
- Do memory/direct buffers and the page cache have enough headroom?
- Can full scrubs and backups complete within their allowed windows?
- Was the configuration tested under peak concurrency and mixed workloads?
- Were results repeated and correctness verified after restarts?

## Conclusion

Block size governs the granularity of reading, checksumming, compression, and repair; segment size governs rollover units, file management, recovery, compaction, and retention. Select them by benchmarking representative workloads and devices, keeping logical blocks, I/O buffers, and segments distinct, and holding force policies constant across comparisons. Measure throughput, p95/p99, read/write amplification, memory, file counts, recovery, compaction, and scrubbing; run warm/cold tests alongside mixed workloads. The best configuration is one that meets every SLO with verified headroom and correctness—not simply the highest MiB/s in an isolated test.
