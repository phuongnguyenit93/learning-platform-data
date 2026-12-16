# Measuring Performance During Snapshots, Backups, and Merges

Snapshots, backups, and merges help file storage systems recover rapidly, safeguard data, and keep file or log-segment counts bounded. However, these operations consume CPU, RAM, I/O capacity, and bandwidth; they can also contend for locks with writers and inflate foreground request latency. A snapshot that finishes fast yet stalls writers for seconds, or a backup achieving high throughput while multiplying p99 latency several-fold, is rarely a good design.

Measuring background maintenance requires tracking both completion time and impact on the primary workload. For snapshots, separate consistent-cut pause time, copy/serialization, `force`, and publication. For backups, measure source bytes read, bytes transferred, compression, checksumming, and restore duration. For merges, track bytes read/written, write amplification, I/O contention, and how long stale data remains unmerged.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based persistence in Java via `Path`, `Files`, record formats, and directory organization. Measuring snapshots, backups, and merges must work together with atomic writes, `fsync`, inter-process locking, integrity verification, recovery, and testing to optimize performance while preserving durability and consistency.

After this lesson, learners can:

- Establish foreground read/write baselines before enabling background jobs.
- Measure each individual stage of snapshots, backups, and merges.
- Distinguish pause time, total duration, throughput, and tail latency.
- Measure logical bytes, physical bytes read/written, and write amplification.
- Evaluate snapshot/backup impacts on active writers and readers.
- Compare full backups, incremental backups, and snapshot-based backups.
- Measure checksum, compression, encryption, and transfer costs.
- Evaluate merges by segment counts, duplicate data, bytes rewritten, and space reclaimed.
- Design controlled cold/warm cache and concurrency benchmarks.
- Use Java instrumentation to capture latencies, byte counts, and errors.
- Set operational thresholds anchored to SLAs, RPO, RTO, and resource budgets.

## 1. Measure Both Background Tasks and the Primary Workload

A snapshot may finish in 12 seconds, yet if it holds a write lock for 8 seconds, write requests block through most of that window. A backup may stream at 400 MiB/s while saturating disk queues enough to spike random read latency. Timing only the background task misses the most critical effect.

Every benchmark run should collect two metric sets:

**Background Task Metrics**

- Total duration and per-stage durations.
- Bytes/files/records read, written, compressed, hashed, and transferred.
- CPU time, peak memory, and temporary disk usage.
- Lock wait time and lock hold time.
- Retry counts, I/O errors, and cleanup duration.

**Primary Workload Metrics**

- Request throughput before, during, and after the background task.
- Latency p50, p95, p99, and maximum.
- Timeout/error rates.
- Request lock wait times.
- Queue depth or backlog if queues exist.
- Durable read/write latency, including `force` if required by the commit path.

Results must answer two questions: how many resources did the background task consume, and how did users/consumers experience the impact while it ran?

## 2. Establish a Baseline Before Measuring

Before running snapshots, backups, or merges, measure the identical workload with background tasks disabled. This baseline quantifies degradation introduced by maintenance.

Hold constant:

- Same dataset and data state.
- Same read/write ratios and record sizes.
- Same thread/process counts and concurrency.
- Same buffer sizes, cache policy, and durability policy.
- Same filesystem, mount options, storage device, and JDK.
- Same warm-up and measurement durations.

Never compare a warm page-cache baseline against a backup run immediately after reboot. Where cache states differ, document them and run matching scenarios.

A thorough baseline covers both normal load and near-saturation regimes: moderate load, high load, write bursts, random reads, and forced commits.

## 3. Milestones to Distinguish

Do not collapse an entire operation into one duration number. A typical snapshot pipeline might look like:

    request snapshot
       |
       v
    wait for lock/barrier
       |
       v
    capture consistent state
       |
       v
    serialize/copy data
       |
       v
    write temporary files
       |
       v
    force and validate
       |
       v
    publish generation/pointer
       |
       v
    cleanup old artifacts

Measure separately:

| Metric | Meaning |
| --- | --- |
| Queue delay | Time waiting for the background job to start |
| Lock wait | Time waiting to acquire locks |
| Capture/pause time | Time writers are blocked or state is frozen |
| Copy/serialize time | Time generating snapshot payload |
| Write time | Time writing temporary files |
| Force time | Time spent forcing data synchronization |
| Validate time | Time verifying checksums/manifests/invariants |
| Publish time | Time publishing generation or pointer |
| Cleanup time | Time removing old/temp files |
| End-to-end duration | Total elapsed time from request to completion |

With filesystem-level copy-on-write snapshots, capture time can be tiny while physical copy overhead manifests gradually as source data keeps changing. Monitor post-snapshot costs over time too.

## 4. Latency, Throughput, and Pause Time

Three metrics answer distinct questions:

- **Latency:** how long an operation or stage takes.
- **Throughput:** how many bytes/records complete per unit time.
- **Pause time:** how long writers or readers are stalled/blocked by snapshot/backup/merge work.

Example:

    backup throughput = 600 MiB / 20 s = 30 MiB/s
    writer pause       = 120 ms
    end-to-end backup  = 20 s

Here the backup ran for 20 seconds, yet writers paused for only 120 ms during capture. Reporting only "snapshot took 20 seconds" can mislead operators into thinking writers stalled for 20 seconds.

For latencies, report percentiles instead of averages alone. A merge task may leave average latency barely changed while creating bursts of I/O saturation that spike p99.

## 5. Measuring Lock Wait and Lock Hold

Snapshots typically require a consistent cut. Some designs hold a lock while copying state; others hold the lock only long enough to capture an immutable view and serialize outside the lock.

Measure at minimum:

- Time waiting for lock acquisition.
- Lock hold duration.
- Number of blocked writers.
- Total request block time.
- Timeout/retry counts.

Instrumentation example:

    long waitStart = System.nanoTime();
    lock.lock();
    long acquiredAt = System.nanoTime();
    try {
        SnapshotInput input = captureImmutableState();
        metrics.recordLockWait(acquiredAt - waitStart);
        metrics.recordLockHold(System.nanoTime() - acquiredAt);
        enqueueSerialization(input);
    } finally {
        lock.unlock();
    }

Measure intervals with `System.nanoTime()` because it is a monotonic clock suited for elapsed durations. Never subtract `Instant.now()` timestamps if system clocks can be adjusted.

This pattern is valid only if `captureImmutableState()` returns a genuinely immutable copy unaffected by subsequent writer mutations. If it merely returns references to mutable collections, serializing after releasing the lock can yield an inconsistent snapshot.

## 6. Measuring Sizes and Write Amplification

An operation may touch modest logical data while reading/writing large physical volumes due to copies, merges, rewrites, metadata, checksums, and compression.

Quantities:

- Logical bytes: useful data size per format.
- Bytes read: total bytes read by the application from files.
- Bytes written: total bytes written by the application to files.
- Temporary bytes: scratch space used during execution.
- Physical I/O bytes: actual storage reads/writes if OS/device telemetry is available.

A simple ratio:

    writeAmplification = bytesWritten / logicalBytesChanged

If 100 MiB of logical changes trigger 900 MiB of merge writes, write amplification is 9x. Define the denominator clearly: modified data, newly committed data, or live data retained after compaction. Never compare ratios across systems with mismatched definitions.

Read amplification is equally informative:

    readAmplification = bytesRead / logicalBytesNeeded

Incremental backups cut network transfer bytes yet may still scan metadata or read many segments to locate changes. Measure both bytes read locally and bytes transmitted.

## 7. Measuring Snapshots by Strategy

Different snapshot approaches exhibit distinct performance profiles:

| Strategy | Primary Cost | Metrics to Monitor |
| --- | --- | --- |
| Serialize state into new file | Serialization CPU and bytes written | Capture pause, serialize CPU, bytes written, `force` |
| Copy files to new generation | Reading/writing entire files | Bytes read/written, copy throughput, temp space |
| Immutable generation + pointer | Building generation and publishing pointer | Prepare duration, validation, pointer commit latency |
| Filesystem/volume snapshot | Snapshot metadata and subsequent COW | Snapshot creation time, COW growth, storage reserve |
| Incremental snapshot | Detecting and writing changed portions | Scan cost, changed bytes, metadata overhead |

Never compare solely by pointer-creation time. A filesystem snapshot creates almost instantaneously while inflating copy-on-write usage for hours afterward. A logical snapshot takes longer to create yet carries steady, predictable ongoing costs.

## 8. Measuring Capture Pause and Serialization Separately

If an application captures an immutable copy under a lock and serializes outside the lock, measure separately:

1. Lock wait.
2. Lock hold / capture pause.
3. In-RAM copy footprint.
4. Serialization CPU time.
5. File writes and `force`.

A fast capture that duplicates the entire heap can induce GC pauses or `OutOfMemoryError`. Monitor heap occupancy, allocation rate, GC pauses, and native memory during snapshots.

With copy-on-write structures, also measure overhead incurred as writers modify data while the snapshot pins older versions. Long-lived snapshots can keep many older pages/segments from being reclaimed.

## 9. Measuring Full and Incremental Backups

**Full backups** read and copy the entire backup set. They simplify restores at higher I/O, duration, and storage costs.

**Incremental backups** store only changes since a prior checkpoint/backup. They shrink transfer and storage volume, but require accurate change detection and restore chains.

Measure:

- Source bytes scanned.
- Logical bytes selected.
- Compressed bytes.
- Transmitted bytes.
- Stored bytes post-compression/deduplication.
- Hash/checksum CPU time.
- Network throughput and retries.
- Backup duration.
- Restore duration.
- Chain dependency length.

Compression ratio:

    compressionRatio = sourceBytes / compressedBytes

Deduplication ratio:

    dedupRatio = uniqueStoredBytes / inputBytes

Define formulas explicitly; compression ratios above denote values greater than 1, while deduplication ratios under the formula above are at most 1. Never apply one vague "backup ratio" label to both.

## 10. Backup Consistency and Application Performance

Backups must capture a consistent state. Copying files one by one while writers mutate the store can mix mismatched versions.

Strategies:

- Briefly quiesce writers, take a consistent snapshot, and copy outside the lock.
- Use filesystem/volume snapshots with verified semantics.
- Use immutable generations and back up already-published generations.
- Back up online using WAL/checkpoints and replay required logs on restore.

Measure writer pause duration separately from copy/transfer time. For online WAL-based backups, measure WAL generated during backup and replay time needed on restore.

A fast backup that leaves a massive WAL backlog can break RTO. Always measure both backup duration and restore/replay duration.

## 11. Measuring Checksums, Compression, and Encryption

Backups often pass through multiple CPU stages:

    read -> checksum -> compress -> encrypt -> transfer -> verify

Measure time and throughput at each stage. If CPU saturates on compression, faster storage will not help much. If encryption or hashing dominates CPU, evaluate algorithms, buffer sizes, and parallelism.

Never drop checksums for speed when integrity is required. Benchmark checksums independently and pick algorithms matching your threat model:

- `CRC32C` detects accidental bit errors cheaply.
- `SHA-256` provides stronger cryptographic integrity digests.
- MACs/signatures authenticate origin or defend against deliberate tampering.

Compression shrinks transfer bytes while adding CPU and latency. On pre-compressed or encrypted payloads, further compression yields little benefit. Measure on representative datasets rather than trivial compressible text files.

## 12. Measuring Merges and Compaction

Merges consolidate multiple files/segments into a new dataset. They may:

- Read multiple segments.
- Sort or merge records.
- Purge superseded records or tombstones.
- Write new segments.
- Update manifests/pointers.
- Delete old segments once readers release them.

Merges reduce file counts and lookup fan-out at high write-amplification cost. Measure:

- Input segment count.
- Total input bytes and records.
- Kept vs. dropped records.
- Output bytes.
- Sort/merge CPU time.
- Bytes read/written.
- Peak temporary disk usage.
- Lock wait/hold and publish duration.
- Reclaimed segments.

When running merges in the background, throttle read/write rates so they do not starve foreground I/O. Measure application latency both during merges and after completion.

## 13. Measuring Data Reduction and Merge Efficiency

Useful ratios:

    retainedRecordRatio = outputRecords / inputRecords
    spaceReduction      = 1 - outputBytes / inputBytes
    mergeWriteAmp       = bytesWritten / logicalBytesRetained

Ratios are meaningful only with consistent input/output definitions. If output is compressed while input was uncompressed, `spaceReduction` captures compression alongside merging.

Also measure stale/tombstone records dropped and index bytes rebuilt. Merges may shrink output yet burn heavy CPU and I/O; justify merges by weighing query gains against merge costs.

## 14. Merges Can Impact Active Readers

With immutable segments, readers keep reading old segments while a merge builds new ones. Once the new manifest publishes, new readers move to the new generation while active old readers finish on prior segments.

Measure:

- New manifest publication time.
- Readers pinning the old generation.
- Time old segments remain retained post-publish.
- Overlapping disk footprint across old and new generations.
- Cleanup duration.

If readers pin generations for long periods, disk usage remains elevated even after merges complete. Do not equate manifest publication with disk space reclamation. Track reclaim lag as well.

## 15. How Caching Skews Snapshot, Backup, and Merge Measurements

Snapshots, backups, and merges can warm up or evict the page cache:

- Full backup scans can load cold pages into the page cache.
- Merges reading many segments can evict the foreground application's working set.
- Snapshot copies generate I/O and cache pressure.
- Checksum verification scans can warm pages and artificially speed up subsequent reads.

Measuring foreground reads right after a backup might show lower latency from warmed caches—or worse latency if the working set was evicted. Record cache states before and after, and measure the primary workload independently.

When the OS exposes page faults, cache hits/misses, or memory pressure, capture them alongside benchmark numbers. Never assume the page cache is warm merely because a process has been running long.

## 16. Controlling Concurrency and I/O Budgets

Adding backup or merge workers can raise throughput up to a threshold before degrading total performance:

- Storage queues saturate.
- Random I/O rises.
- Checksums/compression saturate CPU.
- Memory pressure and GC spikes climb.
- Lock contention increases.
- Foreground requests slow down.

Measure across worker counts—such as 1, 2, 4, and 8 workers—against identical datasets and foreground loads. Locate the knee where background throughput flattens while foreground p99 starts climbing steeply.

Throttle background work via:

- Concurrent worker caps.
- Read/write bytes/s rate limits.
- CPU budgets.
- Scheduling outside peak hours.
- Minimum free disk reserves.
- Lock acquisition timeouts.

Sound backpressure keeps background jobs progressing smoothly without knocking the primary service offline.

## 17. Measuring Impact on RPO and RTO

Backup and snapshot performance directly govern recovery targets:

- RPO: maximum acceptable data loss measured by time or checkpoints.
- RTO: target time to restore service.

Measure:

- Age of the newest backup.
- Gap between checkpoint and log tail.
- WAL size requiring replay.
- Snapshot restore duration.
- Log replay duration.
- Verification and cutover duration.

Fast weekly backups can still violate RPO. Frequent snapshots with sluggish restores/replays can still violate RTO. Never optimize single-task duration while ignoring end-to-end recovery targets.

## 18. Designing Representative Benchmark Workloads

A benchmark suite should cover:

| Workload | Purpose |
| --- | --- |
| Snapshot while idle | Measure minimum baseline cost |
| Snapshot under heavy writes | Measure locks/pauses and copy-on-write |
| Full backup under heavy reads | Measure read I/O contention |
| Incremental backup after write bursts | Measure scans and changed-byte detection |
| Merging many small segments | Measure metadata and file-count overhead |
| Merging a few large segments | Measure sequential throughput and memory |
| Concurrent backup + merge | Measure combined contention |
| Restore + replay | Measure realistic RTO |
| Cold-cache | Measure storage path with minimal cache help |
| Warm-cache | Measure steady-state with hot data cached |

Datasets should match production record distributions, update/delete rates, duplication levels, file sizes, and segment counts. All-zero files or repetitive dummy data compress/deduplicate unrealistically and skew results.

## 19. Measuring Cold-Cache and Warm-Cache Properly

Cold-cache does not mean a fresh process or a new `FileChannel`. The OS page cache may still hold data from prior runs.

For benchmarks:

- Warm-cache: pre-read the dataset under the same access pattern before measuring.
- Cold/low-cache: use isolated environments, datasets exceeding usable cache, or controlled cache resets on dedicated test machines.
- Never drop page caches in production just to run a benchmark.
- Explicitly note "uncontrolled cache state" when cache contents cannot be verified.

For incremental backups, a warm cache speeds metadata scans without necessarily reducing bytes transferred over the network. Measure scan time, transfer time, and storage writes separately.

## 20. Java Instrumentation: Measuring Stage Duration

Use `System.nanoTime()` for durations:

    static long timedNanos(Runnable action) {
        long start = System.nanoTime();
        action.run();
        return System.nanoTime() - start;
    }

Production code should record stage names, operation IDs, outcomes, and exceptions rather than returning bare numbers. For checked exceptions, define a dedicated functional interface:

    @FunctionalInterface
    interface IoAction {
        void run() throws IOException;
    }

    static long timedIo(IoAction action) throws IOException {
        long start = System.nanoTime();
        try {
            action.run();
            return System.nanoTime() - start;
        } catch (IOException e) {
            metrics.recordFailure();
            throw e;
        }
    }

This is an instrumentation skeleton. Metrics implementations must be thread-safe and avoid heavy allocations on hot paths.

## 21. Java Instrumentation: Counting Bytes and Records

Use `LongAdder` for concurrently updated counters:

    final class TransferMetrics {
        final LongAdder bytesRead = new LongAdder();
        final LongAdder bytesWritten = new LongAdder();
        final LongAdder recordsRead = new LongAdder();
        final LongAdder recordsWritten = new LongAdder();

        void onRead(long bytes, long records) {
            bytesRead.add(bytes);
            recordsRead.add(records);
        }

        void onWrite(long bytes, long records) {
            bytesWritten.add(bytes);
            recordsWritten.add(records);
        }
    }

`LongAdder` scales well across concurrent writers, though calling `sum()` across multiple counters does not form an atomic multi-counter snapshot. For transaction-atomic stats, accumulate locally inside the context and emit a single complete event.

Do not count only logical bytes. To measure write amplification, capture actual bytes written to temporary files and segments, including headers and metadata per metric definitions.

## 22. Measuring Latency Distributions

Averages hide occasional very slow forces or lock waits. Use histograms or a metrics library with percentile support:

- p50: typical latency.
- p95: common tail.
- p99: high tail.
- max: slowest event observed in the window.

Never compute percentiles by appending every request duration into an unbounded list. Use bounded histograms or reservoir sampling with well-understood semantics.

Maintain separate histograms for:

- Snapshot capture pause.
- Total snapshot duration.
- Total backup duration.
- Total merge duration.
- Force latency.
- Lock wait/hold.
- Foreground request latency while background tasks run.

Never merge unrelated operation types into one histogram, as their distributions and SLOs differ.

## 23. Java Example: Instrumenting a Snapshot Pipeline

A pipeline can record duration at each stage:

    SnapshotInput input;
    long captureStart = System.nanoTime();
    input = captureConsistentState();
    metrics.recordCaptureNanos(System.nanoTime() - captureStart);

    long serializeStart = System.nanoTime();
    byte[] payload = serialize(input);
    metrics.recordSerializeNanos(System.nanoTime() - serializeStart);

    long writeStart = System.nanoTime();
    writeTempFile(payload);
    metrics.recordWriteNanos(System.nanoTime() - writeStart);

    long forceStart = System.nanoTime();
    forceTempFile();
    metrics.recordForceNanos(System.nanoTime() - forceStart);

    long validateStart = System.nanoTime();
    validateTempFile();
    metrics.recordValidateNanos(System.nanoTime() - validateStart);

    long publishStart = System.nanoTime();
    publishSnapshotPointer();
    metrics.recordPublishNanos(System.nanoTime() - publishStart);

This illustrates stage timing points. Production code requires `try/finally` or event wrappers so durations and outcomes are still captured when stages throw exceptions. Never hold locks merely to aggregate metrics; emit metrics after releasing locks whenever safe.

## 24. Measure Backup Restores, Not Just Backup Writes

A backup is only useful if it restores cleanly. Fast backups built on deep chains of interdependent incrementals can make restores slow and brittle.

Measure:

- Backup creation duration.
- Restore duration from backup storage.
- Files/objects opened during restore.
- Bytes read from backup.
- Number of incrementals applied.
- WAL/log replay duration.
- Integrity verification duration.
- Cutover time before reopening writers.

Run periodic restore drills in isolated environments. Never cite a successful backup job as proof that recovery meets RTO.

## 25. Measure Temporary Disk Usage and Headroom

Snapshots and merges normally keep both old and new datasets until publication or cleanup. Peak disk usage can far exceed final storage size.

Measure:

- New generation size.
- Staging/temp footprint.
- Old generations pinned by readers.
- Backup staging and retry artifacts.
- Lowest free space observed during the run.
- Cleanup failure counts.

Never check free space only at startup. Concurrent jobs can consume reserves together. Enforce quotas/concurrency caps and abort preparation before exhausting filesystem capacity.

## 26. Controlling Benchmark Bias

Factors that distort measurements:

- JIT warm-up and class loading.
- GC pauses or allocation bursts.
- Antivirus/indexers and external backup agents.
- Differing warm/cold page-cache states.
- Unrepresentative or overly compressible datasets.
- Storage device background garbage collection.
- Network congestion during remote backups.
- Unrelated concurrent jobs running on the host.
- Single-run measurements or silently dropping outliers.

Document machine specs, JDK, filesystem, mount options, storage device, cache state, dataset size, worker counts, and foreground load. Run multiple rounds and report medians and percentiles. Investigate anomalies instead of quietly discarding them.

## 27. Interpreting Results and Locating Bottlenecks

| Symptom | Likely Cause to Investigate |
| --- | --- |
| High capture pause, low copy time | Overly broad lock scope or copying too much state under lock |
| High serialization CPU | Format/serializer overhead, object allocations, compression |
| High write time, low force time | Storage throughput limits or write amplification |
| High force latency | Flush/writeback stalls, device limits, or remote filesystem |
| High backup scan time, low bytes transferred | Metadata traversal, checksums, or change detection |
| High transfer alongside high CPU | Compression/encryption/checksum bottlenecks |
| High merge reads/writes | Write amplification, segment overlap, or compaction policy |
| Foreground p99 rises during merge | I/O saturation, queue depth, or lock contention |
| High peak disk usage | Generation overlap, temp files, or long reader pins |
| Slow restores | Deep backup chains, many small files, or replay backlog |

These are hypotheses for investigation, never conclusions drawn from a single metric. Cross-check CPU, I/O, locks, and application telemetry before changing algorithms.

## 28. Operational Thresholds and Scheduling

Set thresholds aligned with SLAs and resource budgets:

- Maximum capture pause.
- Maximum p99 foreground request latency while background tasks run.
- I/O bandwidth budget for backups/merges.
- CPU budget for checksums/compression.
- Minimum free disk reserve.
- Maximum WAL backlog.
- Maximum restore time.
- Maximum backup/checkpoint age per RPO.

Reduce concurrency or pause merges when foreground latency breaches thresholds. Defer non-urgent backups when storage nears capacity while safeguarding RPO. Every pause/resume policy must emit metrics and logs so operators know why tasks are deferred.

## 29. Performance and Correctness Test Matrix

| Scenario | Primary Metrics | Correctness Criteria |
| --- | --- | --- |
| Snapshot while writers idle | Total/capture/force | Snapshot passes checksums and applied position |
| Snapshot under heavy write load | Pause, lock wait, p99 | Zero lost records; readers see consistent generation |
| Full backup | Read/write/transfer bytes | Restorable with matching hashes |
| Incremental backup | Scan time, changed bytes | Complete chain and accurate replay |
| Multi-segment merge | Write amplification, temp peak | No live records dropped |
| Merge with old reader pins | Reclaim lag, disk peak | Active readers finish before cleanup |
| Concurrent backup and merge | I/O contention, foreground p99 | Within disk reserves and timeouts |
| Slow `force` | Force latency, queue depth | Commits acknowledged only after durability point |
| Crash during publish | Recovery time | Old or new pointer valid, no mixed state |
| Restore + replay | RTO, log bytes | Final state and invariants match expectations |

Benchmarks are valid only when every run verifies outputs. A fast background task that drops records or corrupts snapshots is a failed run.

## 30. Snapshot, Backup, and Merge Measurement Checklist

- [ ] Measure primary workload baseline before enabling background tasks.
- [ ] Document dataset, access patterns, JDK, OS, and filesystem.
- [ ] Separate queue delay, lock wait, capture pause, and total duration.
- [ ] Measure serialize/copy, write, `force`, validate, publish, and cleanup.
- [ ] Count logical bytes, bytes read/written, and temporary bytes.
- [ ] Calculate read/write amplification with clear definitions.
- [ ] Monitor CPU, peak memory, GC, page faults, and I/O.
- [ ] Measure foreground throughput and p95/p99 during background runs.
- [ ] Compare full vs. incremental backups.
- [ ] Measure checksums, compression, encryption, and network separately.
- [ ] Measure merges by input/output records, segments, and reclaim lag.
- [ ] Measure restores and WAL replay to validate RTO.
- [ ] Test cold-cache, warm-cache, and document uncontrolled cache states.
- [ ] Sweep concurrency levels and test backpressure.
- [ ] Monitor temporary disk peak and free-space reserves.
- [ ] Inject faults at `force`/publish/cleanup points.
- [ ] Verify checksums, checkpoints, and invariants after every run.

Measuring snapshot, backup, and merge performance requires pairing background task duration with primary-workload impact. By separating stage latencies, pauses, lock contention, bytes read/written, write amplification, cache state, and restore duration, teams pinpoint real bottlenecks and tune concurrency or storage layouts effectively. Every throughput gain must be evaluated alongside checksums, commit points, durability, RPO, and RTO so data stays protected during failures.
