# Performance Impact of Checkpointing and State Storage

## 1. What Is a Checkpoint and Why Does It Affect Performance?

A dataflow job often runs continuously over data arriving from brokers, files, databases, or APIs. Operators may maintain keyed state, windows, aggregates, timers, or processing progress. If a process or worker stops unexpectedly, the runtime needs to know which state was saved and where the source should resume reading.

A **checkpoint** is a consistent recovery point for a job at a processing boundary. It typically includes operator state, source positions, and metadata needed to resume the graph. Once completed, the runtime can use it to recover from failures according to the system's supported semantics.

Checkpointing has costs:

- Capturing snapshots of state and source positions;
- Serializing data;
- Writing data to storage;
- Synchronizing or aligning barriers across inputs;
- Competing for CPU, memory, disk, and network with the primary workload;
- Creating metadata and committing the checkpoint;
- Restoring state and replaying data during recovery.

Overly frequent checkpoints can cut throughput and increase latency. Overly infrequent checkpoints cut runtime overhead, yet lengthen recovery and increase data volume to replay. Optimization balances normal performance against RTO/RPO targets.

```mermaid
flowchart TD
    S["Source + offsets"] --> G["Dataflow graph"]
    G --> O["Operator state"]
    G --> K["Sink / commit"]
    G --> B["Checkpoint barrier"]
    B --> C["Capture consistent state"]
    C --> Z["Serialize / snapshot"]
    Z --> R["Remote or durable storage"]
    R --> F["Checkpoint complete"]
    F --> X["Recovery point"]
```

This lesson belongs to the **Performance** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers the dataflow programming model, where tasks execute along data streams and dependencies are modeled as graphs, along with pipelines, scheduling, backpressure, distributed execution, and implementations with CompletableFuture or Reactive Streams. This lesson focuses on how checkpointing and state storage affect throughput, latency, resource usage, and recovery.

After this lesson, you will be able to:

- Describe the checkpoint lifecycle and consistency boundary between state and source positions.
- Distinguish synchronous snapshots, asynchronous snapshots, and incremental checkpoints.
- Understand state backends, serialization, snapshot sizes, and storage I/O.
- Analyze barrier alignment, backpressure, and in-flight data.
- Select checkpoint intervals based on overhead, recovery time, and RPO.
- Read checkpoint duration, size, alignment time, failure rate, and restore metrics.
- Optimize state size, key distribution, TTL, compaction, and concurrency.
- Evaluate effects on sink transactions and exactly-once semantics.

## 2. Checkpoint Lifecycle

A checkpoint typically passes through multiple stages. Exact names and mechanics vary by runtime, but the general flow includes:

1. **Trigger:** coordinator requests a checkpoint per interval or operational command.
2. **Barrier injection:** sources inject checkpoint barriers alongside source positions.
3. **Barrier propagation:** barriers travel across the graph to downstream operators.
4. **Alignment/capture:** operators capture state at a consistent boundary.
5. **Snapshot:** state is serialized or referenced via state files/segments.
6. **Persistence:** data is written to durable storage.
7. **Acknowledgement:** tasks confirm their portion of the snapshot is ready.
8. **Completion:** coordinator confirms checkpoint completion and commits related metadata/transactions.

### 2.1. An Incomplete Checkpoint Is Not a Recovery Point

A snapshot may be partially written without coordinator confirmation. The runtime must not treat it as a valid restore point if the protocol requires all tasks and metadata to finish.

If a task fails during checkpointing, the checkpoint may abort. Track triggered counts, completed counts, aborted counts, and failure reasons.

### 2.2. Source Position and Operator State Must Be Consistent

Suppose a source has read up to offset 500 while operator state has applied events up to 499. The checkpoint must persist source position and state reflecting the same consistent cut. Saving offset 500 with state only up to 498 could skip event 499. Saving state including event 500 while the offset re-reads event 500 could apply it twice.

### 2.3. Sink Transactions

For sinks integrated with checkpoint transactions, outputs may be prepared during checkpointing and committed only upon checkpoint completion. This coordinates state/source with the sink within the protocol's scope. It can increase commit latency, transaction duration, and retained resources.

### 2.4. Checkpoints vs. Savepoints

Checkpoints are typically triggered automatically by the runtime for recovery with job-managed retention/lifecycle. Savepoints are typically operator-initiated snapshots for upgrades, migrations, or job modifications. Savepoints may require portability and longer retention, giving them different storage and operational costs than regular checkpoints.

## 3. Components of Checkpoint Cost

Do not treat checkpoint duration as one opaque number. Break it down:

| Component | Work Performed | Performance Impact |
|---|---|---|
| Trigger/scheduling | Coordinating checkpoints | Coordinator CPU, metadata |
| Barrier alignment | Waiting for barriers across inputs | Inputs blocked, latency rises |
| Synchronous snapshot | Capturing/freezing consistent state | Short pause or lock on task |
| Serialization | Encoding state into bytes/segments | CPU and allocations |
| Snapshot upload | Writing local/remote storage | Disk/network bandwidth |
| Incremental diff | Identifying new/changed state files | Metadata, reference tracking |
| Acknowledgement | Tasks reporting completion | Network and coordinator load |
| Commit | Finalizing checkpoint/sink transactions | Commit latency, transaction resources |
| Cleanup | Deleting expired snapshots | Storage I/O and metadata churn |

### 3.1. Duration Does Not Equal Pause Time

A 20-second checkpoint does not necessarily pause operators for 20 seconds. With asynchronous snapshots, tasks can resume processing after a brief capture phase while data uploads in the background. Even so, uploads still compete with the primary workload for CPU, memory, disk, and network.

### 3.2. Checkpoint Size vs. Checkpoint Duration

Larger snapshots generally take longer to serialize and write, though the relationship is not always linear. Incremental snapshots, compression, parallel uploads, storage latency, and caching can alter total time.

### 3.3. Tail Latency

One partition with large state or slow storage can dictate checkpoint completion across the entire job. Average task duration can mask the slowest task. Track p95/p99 and max per operator/partition.

## 4. Synchronous vs. Asynchronous Snapshots

Snapshotting can split into a synchronous phase to establish a consistent view and an asynchronous phase to serialize/upload data.

### 4.1. Synchronous Phase

During the synchronous phase, the runtime may:

- Briefly pause processing to capture state;
- Freeze/copy state structures;
- Create immutable handles or snapshot views;
- Record source positions, timers, and metadata;
- Establish a boundary so subsequent updates do not mutate the snapshot.

This phase must stay short because it directly impacts processing latency.

### 4.2. Asynchronous Phase

Once a consistent snapshot view exists, the runtime can serialize and upload in the background. This trims operator pauses, though it can:

- Increase memory by retaining both active state and the snapshot;
- Increase CPU for serialization/compression;
- Consume disk/network bandwidth;
- Increase GC pressure;
- Compete with the primary workload and overlapping checkpoints.

### 4.3. Copy-on-Write and Snapshot Isolation

Some state backends use copy-on-write, immutable structures, or versioned pages to snapshot while state keeps changing. This trims pauses at the cost of version management, page copying, and retaining older data until the snapshot finishes.

If a snapshot merely holds references to mutable objects still being updated by the operator, the snapshot becomes inconsistent. The backend must uphold snapshot isolation per contract.

### 4.4. When Asynchronous Snapshots Do Not Help

If the bottleneck is CPU serialization or remote storage bandwidth, moving uploads to the background merely shifts where resources contend. If state capture must copy massive data during the synchronous phase, pauses can still be long.

## 5. State Backends and Storage Layouts

The state backend dictates where state lives, how it is organized, and how snapshots work.

| Storage Type | Strengths | Costs/Risks |
|---|---|---|
| In-memory state | Fast access, minimal processing I/O | Memory pressure; snapshots still require persistence for recovery |
| Embedded key-value store | Supports state larger than heap, keyed lookups | Serialization, compaction, disk I/O, and native memory |
| Remote state service | Independent storage scaling/sharing | Network latency, quotas, dependency availability |
| Local disk + remote checkpoint | Fast local access, remote durability | Local restore is node-bound; remote upload still costs I/O |
| Object storage snapshot | Retention and durability fit long-lived snapshots | Upload/list/metadata latency, request costs |

### 5.1. Heap and Garbage Collection

Heap-resident state can bloat heap size, raise allocations, and lengthen GC. Snapshot copies can trigger allocation bursts. When GC pauses spike alongside checkpoints, distinguish capture/copy pauses from GC pauses.

### 5.2. Off-Heap and Embedded Storage

Off-heap or embedded key-value stores relieve heap pressure yet still consume RAM, page cache, native memory, and disk. Never assume a state backend exerts zero memory pressure merely because heap usage looks small.

### 5.3. Remote State

Remote state reduces local storage needs, yet every lookup/update may cross the network. If an operator performs many small accesses, network round trips can become the bottleneck. Batching, caching, and locality can matter more than widening checkpoint intervals.

### 5.4. State Backends Must Fit Access Patterns

Keyed lookups, append-only event state, window aggregates, and large maps have different characteristics. Pick backends based on read/write patterns, state size, snapshot mechanics, latency SLOs, and recovery requirements.

## 6. State Size, Cardinality, and State Growth

Checkpointing costs climb as the state to snapshot grows. State can grow because:

- Key count/cardinality grows;
- Each key holds many fields or large collections;
- Windows retain data too long;
- Timers go uncleaned;
- Caches/state lack TTLs;
- Duplicate keys or stale entries are never removed;
- A hot key accumulates huge state;
- Serializers write redundant payloads.

### 6.1. State Bytes Matter More Than Raw Key Count

Two partitions with 100,000 keys each can have vastly different state sizes if keys store different numbers of items. Track key counts, serialized bytes, native bytes, state entry counts, and snapshot sizes.

### 6.2. State Growth Rate

Measure state growth rate:

\[
StateGrowthRate=\frac{StateBytes(t_2)-StateBytes(t_1)}{t_2-t_1}
\]

If state grows continuously without bound, checkpoints get steadily larger and recovery gets slower. Forecast when memory/storage budgets will be exceeded instead of waiting for checkpoint timeouts.

### 6.3. TTL and Cleanup

TTLs expire old state, yet cleanup itself can trigger CPU or I/O bursts. Some backends clean up lazily on key access; others scan/compact in batches. Choose TTLs aligned with data semantics and monitor cleanup backlogs.

### 6.4. Window and Timer State

Longer windows or larger allowed lateness retain state longer. Rising timer counts bloat checkpoints and slow down restores. Inspect window cleanup, watermark progress, and timer cancellation.

## 7. How Serialization and Schemas Affect Performance

Checkpoints typically serialize state or metadata for durable persistence and recovery.

Factors:

- Payload size;
- Serializer speed;
- Object graphs and small-object counts;
- Compression ratio and CPU cost;
- Schema/version metadata;
- Allocations and temporary buffers;
- Restore compatibility.

### 7.1. Efficient Serializers

Prefer compact representations and avoid serializing large object graphs or unused fields. Use explicit schemas with well-performing serializers. Measure CPU and bytes before switching serializers.

### 7.2. Compression

Compression cuts bytes written to network/storage while consuming CPU and potentially adding latency. On CPU-bound workloads, heavy compression can slow checkpoints down. On storage/network-bound workloads, compression can cut total duration.

### 7.3. Schema Evolution

Changing fields, types, or serializers can break restores. Test restoring older snapshots with newer code, migrations, and compatibility before rollout. A tiny snapshot that fails to restore has no operational value.

### 7.4. Buffers and Allocations

Serializing many small objects can cause allocation and GC pressure. Buffer pooling can trim allocations, though pools must be bounded and large buffers should not be held longer than necessary.

## 8. Full vs. Incremental Checkpoints

### 8.1. Full Checkpoints

Full checkpoints write all required state into a fresh snapshot. Conceptually simple, this can generate heavy I/O and storage usage when state is large.

### 8.2. Incremental Checkpoints

Incremental checkpoints persist only changed state or new files/segments while referencing unchanged data from earlier snapshots. This can cut uploaded bytes when changes are small relative to total state.

### 8.3. Incremental Trade-Offs

- Must track references across snapshots;
- Cleanup must retain files still referenced by active snapshots;
- Compaction can create large new files despite small logical changes;
- Metadata and object-store request counts increase;
- Restores may need to fetch many segments/references;
- Snapshot chains or manifests become more complex.

### 8.4. When Incremental Helps Less

If most state changes every checkpoint, written bytes approach a full snapshot. If compaction frequently rewrites many files, incremental uploads may not stay small. Measure changed bytes/total state bytes and storage request counts to evaluate.

## 9. Barrier Alignment and Unaligned Checkpoints

In multi-input graphs, checkpoint barriers traverse multiple channels. How the runtime handles barriers affects checkpoint duration and in-flight data volume.

### 9.1. Aligned Checkpoints

With aligned checkpoints, an operator waits for barriers from all inputs before snapshotting. Inputs whose barrier already arrived may be buffered/paused while waiting for remaining inputs.

If one input lags, barrier alignment time rises. Data on faster inputs may wait, increasing latency and queues.

### 9.2. Unaligned Checkpoints

Unaligned checkpoints can snapshot in-flight data in channels/buffers to avoid long alignment waits. This reduces backpressure's impact on alignment time in some workloads, though snapshots can grow larger by storing queued/in-flight records.

### 9.3. Choosing by Workload

| Condition | Direction to Consider |
|---|---|
| Balanced inputs, low backpressure | Aligned typically yields smaller snapshots |
| One slow input, long alignment | Evaluate unaligned if supported by runtime |
| Huge queues/in-flight data | Unaligned can inflate snapshot sizes sharply |
| Storage/network already saturated | Avoid inflating snapshot bytes before fixing bottlenecks |
| Strict latency targets | Measure pauses, alignment, snapshot size, and downstream effects |

Neither mode is universally faster. Measure against actual topology, state size, and backpressure.

## 10. Checkpoint Intervals and Overhead

Checkpoint intervals govern snapshot frequency. Shorter intervals shrink the replay window after failures at the cost of more snapshots.

Let:

- T: time interval between triggers;
- S: actual synchronous pause per checkpoint;
- C: background resource cost during snapshot/upload.

When S is much smaller than T, approximate direct pause overhead is:

\[
Overhead_{pause}\approx\frac{S}{T}
\]

Example with an 80 ms or 100 ms pause: for a 100 ms synchronous pause every 30 seconds:

\[
\frac{0.1}{30}\times100\%\approx0.33\%
\]

This estimates direct pause only. It excludes CPU, memory, disk/network contention, barrier alignment, sink transactions, and cleanup.

### 10.1. Short Intervals

Benefits:

- Recovery typically replays less data;
- Latest checkpoints stay closer to current state;
- Can meet tighter RPOs.

Costs:

- Frequent snapshots/metadata/commits;
- Higher storage requests and network traffic;
- Checkpoints may overlap or contend;
- Sink transactions open/commit frequently.

### 10.2. Long Intervals

Benefits:

- Fewer snapshots;
- Lower I/O and metadata churn;
- Reduced checkpoint interference with the main workload.

Costs:

- Larger replay windows;
- Longer recovery;
- More state diverges between checkpoints;
- May miss RPO targets.

### 10.3. Recovery Windows

If checkpoints complete steadily every T seconds and a failure hits uniformly between checkpoints, average replay volume spans roughly T/2. Worst case approaches T plus checkpoint duration and scheduling/commit factors. Base this on actual checkpoint completion times, not merely configured intervals.

### 10.4. Choosing Intervals from SLOs

Do not pick intervals purely from throughput. Enforce bounds for:

- Maximum recovery point age/RPO;
- Maximum restore + replay time/RTO;
- Checkpoint duration and failure rate;
- Storage/network budgets;
- End-to-end latency budgets.

## 11. Concurrent Checkpoints, Timeouts, and Minimum Pause

Some runtimes allow overlapping checkpoints. This can maintain progress when an earlier checkpoint runs slow, though it increases resource consumption.

### 11.1. Concurrent Checkpoints

Multiple simultaneous snapshots serialize state, retain buffers, upload, and write metadata concurrently. If storage is already saturated, high concurrency slows checkpoints down further and hits the main workload harder.

### 11.2. Timeouts

Checkpoint timeouts should exceed normal durations with a safety margin. Too short causes repeated aborts; too long holds resources and masks hung checkpoints.

### 11.3. Minimum Pause

A minimum pause between checkpoints prevents triggering a new checkpoint the instant the previous one finishes, giving the workload breathing room. However, overly long pauses can push checkpoint age past RPO.

### 11.4. Max Concurrent and Queueing

If the runtime allows only one active checkpoint, the next trigger may wait or be skipped per policy. Track scheduled times, actual starts, completions, and skipped/declined counts to verify checkpoints run at the expected cadence.

## 12. Storage I/O and Network Contention

Snapshots typically write to local disks, distributed filesystems, or object storage. Performance depends on:

- Write throughput and request latency;
- File/object counts and individual object sizes;
- Network bandwidth and packet loss;
- Storage throttling/quotas;
- Concurrent uploads;
- Metadata/list/delete operations;
- Encryption and compression.

### 12.1. Many Small Files

Incremental snapshots can produce many small files/segments. Total bytes may be low while high request counts bottleneck metadata services or object stores. Track object counts, request rates, and per-request latency.

### 12.2. Single Very Large File

Large files cut request counts but can be difficult to partially retry if the upload protocol lacks solid multipart/resume support. Measure upload duration, retried bytes, and tail latency.

### 12.3. Storage Shared with the Primary Workload

If state backends and checkpoint uploads share disks/networks with sources/sinks, snapshots can raise pipeline I/O latency. Consider separating storage paths/bandwidth or capping upload concurrency.

### 12.4. Local Recovery vs. Remote Durability

Local state enables fast restores on the same node, yet fails when a node is lost. Remote checkpoints enable recovery on other workers at the cost of upload/download overhead. Local recovery can serve as a secondary optimization while remote checkpoints remain the durable recovery point.

## 13. State Cleanup, Compaction, and Write Amplification

Embedded state stores often use log-structured storage or SSTables. Updates/deletes write new records and leave tombstones/obsolete files until compaction runs.

### 13.1. Compaction

Compaction merges files and purges stale data, lowering read amplification at the expense of I/O/CPU bursts. If compaction runs concurrently with checkpoints, both tasks compete for disk bandwidth.

### 13.2. Write Amplification

One logical update can trigger many physical bytes written across WALs, flushes, compaction, and snapshots. Track logical bytes vs. physical bytes; tiny state updates do not guarantee tiny checkpoint/storage costs.

### 13.3. TTL Cleanup

TTLs expire state, yet cleanup takes CPU and I/O. If cleanup clusters at one moment, checkpoint durations can spike. Spread cleanup out or tune compaction policies without expiring state before business retention ends.

### 13.4. Hot Keys and Partition State

Partitions containing hot keys can accumulate larger state, snapshot slower, and restore slower. Track state size and checkpoint duration per partition, not only operator totals.

## 14. Checkpoints and Backpressure

Checkpoints can generate backpressure from several angles:

- Barrier alignment waiting on slow inputs;
- Snapshot copying/serialization consuming CPU;
- Uploads contending on network bandwidth;
- Slow storage stretching async phases;
- Buffers holding in-flight data raising memory pressure;
- Checkpoint concurrency loading multiple tasks simultaneously.

### 14.1. Symptoms

- Queue depth/age rises during checkpoints;
- Input rate drops or sources pause;
- Checkpoint alignment duration rises;
- Task busy time rises while output rate drops;
- Sink commit latency increases;
- Checkpoint timeouts/declines increase.

### 14.2. Isolating Causes

If alignment time is high while async upload is fast, suspect input skew/backpressure. If alignment is low while async duration is high, suspect serialization or storage. If snapshot duration spikes on only one partition, inspect that partition's state size and host.

### 14.3. Do Not Only Enlarge Buffers

Enlarging buffers may cut short-term blocking yet inflates in-flight snapshots and memory usage. Fix upstream/downstream root causes and cap queues before adding capacity.

## 15. Metrics for Observing Checkpoints and State

Track metrics by job, operator, and subtask/partition. Put specific checkpoint IDs in logs/traces or exemplars for debugging; never use monotonically increasing IDs as metric labels since that creates unbounded time series.

| Metric | Meaning | Detects |
|---|---|---|
| Checkpoint duration | Trigger to completion | Slow snapshots |
| Synchronous duration | Capture/pause duration | Direct latency impact |
| Alignment duration | Time waiting for barriers | Input skew/backpressure |
| Async duration | Background serialize/upload/commit | CPU/storage/network bottlenecks |
| Checkpoint size | Snapshot bytes | State growth or in-flight data |
| Checkpoint failures/aborts | Incomplete attempts | Timeouts, task failures, storage issues |
| Checkpoint age | Age of latest completed checkpoint | RPO and recovery exposure |
| State bytes/entries | State scale | State growth and partition skew |
| Restore duration | Time to load snapshots | Storage/read/deserialize bottlenecks |
| Replay duration/records | Time to catch up on input | Recovery throughput |
| Storage write/read latency | I/O latency | Backend bottlenecks |
| GC pauses/allocations | Memory pressure | Snapshot copying/serialization |
| Sink commit latency | Transaction commits | Exactly-once sink overhead |

### 15.1. Measure by Percentile and Partition

A checkpoint completes only when all required tasks acknowledge. One slow partition delays the entire checkpoint. Track max/p95/p99 across subtasks and partitions to spot outliers.

### 15.2. Correlate with Workload

Plot checkpoint events on the same timeline as throughput, end-to-end latency, queues, GC, storage I/O, and sink commits. If latency spikes align strictly with checkpoints, inspect synchronous pauses/alignment. If slowness persists afterward, inspect background upload contention.

### 15.3. Checkpoint Age Matters More Than Trigger Count

The runtime might trigger every 30 seconds while many checkpoints abort. In that case, the latest completed checkpoint grows stale. Monitor the age of the latest completed checkpoint, not merely the trigger interval.

### 15.4. Illustrative Metric Queries

Assuming instrumentation exports a duration histogram and a gauge timestamp for the latest completed checkpoint:

```promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(dataflow_checkpoint_duration_seconds_bucket[15m])
  )
)
```

Age of latest completed checkpoint:

```promql
time() - dataflow_checkpoint_last_completed_timestamp_seconds
```

State growth rate:

```promql
deriv(dataflow_state_bytes[1h])
```

These metric names are illustrative conventions. Use bounded-cardinality labels like job, operator, subtask, or backend; never attach event IDs, checkpoint IDs, or raw keys to every time series.

## 16. Tuning by Symptom

| Symptom | Investigation/Tuning Direction | Trade-Off |
|---|---|---|
| High sync duration | Shrink captured state, optimize copy/serializer, distribute state | Can shift work to async |
| High alignment duration | Fix input skew, backpressure, balance source partitions; evaluate unaligned | In-flight snapshots can grow |
| High async duration | Optimize storage/network, compression, upload concurrency | CPU/memory contention |
| Growing snapshot size | Inspect state growth, TTL, timers, incremental snapshots | Cleanup/compaction carries cost |
| Checkpoint aborts | Identify timeouts, task failures, storage errors | Raising timeouts can mask bugs |
| Slow restores | Optimize file counts, locality, parallel restores, state formats | Higher resource usage during restore |
| Periodic latency spikes | Measure sync pauses, alignment, and upload contention | Lower frequency can widen RPO |
| Rising checkpoint age | Cut duration/failures, check concurrency and storage | Higher checkpoint load |
| Slow sink commits | Inspect transactions, batching, and sink capacity | Long transactions hold resources |
| One huge partition snapshot | Check hot keys, state size, and assignment | Repartitioning can change ordering |

### 16.1. Tune One Variable at a Time

Vary one factor per iteration: interval, timeout, concurrency, backend, incremental mode, compression, or alignment mode. Run the same workload and compare correctness, throughput, latency, checkpoint success, and recovery.

### 16.2. Do Not Optimize Solely for Fast Checkpoints

A fast snapshot that cannot restore, drops state, or breaks semantics is not an improvement. Always run restore tests and verify outputs post-recovery.

## 17. Trade-Off Formulas and Quantitative Examples

### 17.1. Pause Overhead

Suppose average synchronous pause S = 80 ms and interval T = 40 s:

\[
Overhead_{pause}\approx\frac{0.08}{40}\times100\%=0.2\%
\]

This estimates direct pauses only, excluding background resource usage.

### 17.2. Replay Window

If checkpoints complete every 40 seconds and failures strike uniformly between completions, the average replay window is near 20 seconds. Worst case approaches 40 seconds plus checkpoint duration and scheduling/commit overhead.

### 17.3. Recovery Time

Recovery time breaks down roughly into sequential phases:

\[
T_{recovery}\approx T_{restore}+T_{replay}+T_{catchup}
\]

Where T_restore is state loading time, T_replay is time to process records from the recovery point, and T_catchup is time to process remaining live backlog. If replay and live input execute concurrently sharing processing capacity C, backlog drains only at spare capacity C - λ_live; drain time approaches N_replay/(C - λ_live), provided C exceeds λ_live. In that case use net drain time instead of adding T_replay and T_catchup separately.

### 17.4. Interval Selection Example

Suppose:

- Average synchronous pause 80 ms;
- Interval 40 s;
- Average recovery replay window 20 s;
- Checkpoint storage contention trims throughput another 1.5% during uploads.

If allowable RPO is 50 seconds, a 40-second interval is viable only if spacing between completed checkpoints plus related checkpoint/scheduling time stays within that bound; RTO must also cover restoring and processing the corresponding worst-case replay. If RPO is 10 seconds, a 40-second interval fails the limit; use a shorter interval or another mechanism to shrink exposure. Validate this against real checkpoint completions and restore tests.

## 18. Java 17: Async Snapshot Capture and Upload

The following example separates consistent capture from serialization/upload. Interfaces are application abstractions, not standard Java or specific dataflow framework APIs.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

interface SnapshotView {
    // Immutable or versioned view of state at the checkpoint boundary.
}

interface StateStore {
    SnapshotView captureConsistentView(long checkpointId);
    byte[] serialize(SnapshotView view);
}

interface CheckpointStorage {
    CompletableFuture<String> upload(
            long checkpointId, byte[] snapshotBytes);
}

final class AsyncCheckpointWriter {
    private final StateStore stateStore;
    private final CheckpointStorage storage;
    private final Executor snapshotExecutor;

    AsyncCheckpointWriter(
            StateStore stateStore,
            CheckpointStorage storage,
            Executor snapshotExecutor) {
        this.stateStore = stateStore;
        this.storage = storage;
        this.snapshotExecutor = snapshotExecutor;
    }

    CompletableFuture<String> write(long checkpointId) {
        // Capture must establish a consistent immutable/versioned view.
        SnapshotView view =
                stateStore.captureConsistentView(checkpointId);

        // Serialize/upload runs off the main processing thread.
        return CompletableFuture
                .supplyAsync(
                        () -> stateStore.serialize(view),
                        snapshotExecutor)
                .thenCompose(bytes ->
                        storage.upload(checkpointId, bytes));
    }
}
```

Key detail: captureConsistentView must establish the consistent boundary before state mutates further. Never return references to mutable state currently updated by the operator. A separate executor isolates serialization from processing threads, though concurrency must still be bounded and CPU/memory/network measured.

### 18.1. Do Not Treat Upload Completion as Checkpoint Completion

Successful file upload does not guarantee checkpoint completion. The runtime may still await task acknowledgements, manifest writes, source position commits, or sink transaction commits. Only the coordinator/protocol declares checkpoint completion.

### 18.2. Bound Snapshot Concurrency

Using an executor with an unbounded queue lets snapshot backlogs consume memory. Use bounded executors/queues, limit active checkpoints, and handle rejections per explicit policy. Never silently drop snapshots while reporting checkpoint success.

## 19. Java 17: Measuring Checkpoint Metrics

Example interface measuring phases and snapshot sizes:

```java
import java.util.function.Supplier;

interface CheckpointMetrics {
    void recordSyncNanos(long nanos);
    void recordAlignmentNanos(long nanos);
    void recordAsyncNanos(long nanos);
    void recordSnapshotBytes(long bytes);
    void recordFailure(String phase, String errorClass);
}

final class CheckpointMeasurement {
    private final CheckpointMetrics metrics;

    CheckpointMeasurement(CheckpointMetrics metrics) {
        this.metrics = metrics;
    }

    <T> T measureSync(Supplier<T> capture) {
        long started = System.nanoTime();
        try {
            return capture.get();
        } catch (RuntimeException failure) {
            metrics.recordFailure(
                    "sync", failure.getClass().getSimpleName());
            throw failure;
        } finally {
            metrics.recordSyncNanos(
                    System.nanoTime() - started);
        }
    }
}
```

This wrapper times a synchronous capture phase; import java.util.function.Supplier is required. Alignment and async upload phases need separate timers where the runtime executes them. Metric adapters must be non-blocking and must not throw exceptions into checkpoint paths.

## 20. Benchmarking and Verification Workflow

A performance experiment can follow these steps:

1. Pick a representative workload: input rate, key distribution, state size, and windows/timers.
2. Record a baseline with checkpoints off or current settings, if the environment permits and semantics stay safe.
3. Enable checkpoints with selected interval/timeout/concurrency.
4. Measure throughput, end-to-end p95/p99, queues/lag, and resource usage.
5. Measure checkpoint triggers, completions, sync, alignment, async, sizes, and failure rates.
6. Scale up state size/key cardinality to observe trends.
7. Induce controlled backpressure or storage slowdowns to inspect tail behavior.
8. Perform restores from completed checkpoints.
9. Reconcile source offsets, operator state, outputs, and sink side effects.
10. Compare recovery times and replay volumes against RTO/RPO.

### 20.1. Verifying Correctness

Do not compare checkpoint durations alone. Post-restore, verify:

- State and source positions are consistent;
- No lost or duplicate events beyond delivery semantics;
- Timers/windows/watermarks restored accurately;
- Sink transactions and external side effects remain valid;
- Snapshot schemas remain compatible with the job version;
- Cleanup never deletes files referenced by other snapshots.

### 20.2. Benchmarks Must Control Variables

Hold input fixtures, event distributions, worker counts, hardware, storage classes, and workloads constant. Changing multiple variables simultaneously obscures whether improvements came from checkpoint configs or environment changes.

### 20.3. Measure Both Steady State and Failure Recovery

A configuration with high normal throughput that restores too slowly may still miss SLOs. Benchmarks must cover steady-state, checkpointing under load, storage degradation, and restore/replay.

## 21. Self-Practice Exercises

**Exercise 1 — Pause overhead.** A checkpoint has a 120 ms synchronous pause and a 60-second interval. Estimate direct pause overhead as a percentage.

**Exercise 2 — Replay window.** Checkpoints complete every 30 seconds. If a failure happens randomly between completions, roughly how large is the average replay window? What factors can push the worst case higher?

**Exercise 3 — Async snapshots.** Why does moving uploads to the background not guarantee zero impact on throughput?

**Exercise 4 — State growth.** Checkpoint sizes grow steadily by 5 MB/minute. Name three possible causes and metrics to check.

**Exercise 5 — Incremental checkpoints.** Total state is 100 GB, while only 2 GB changes per checkpoint. How do incremental snapshots help? How does this benefit change when compaction rewrites many files?

**Exercise 6 — Barrier alignment.** An operator has three inputs; two barriers arrive quickly while the third arrives slowly. What happens under aligned checkpoints? How do unaligned checkpoints shift the trade-off?

**Exercise 7 — Checkpoint concurrency.** Increasing max concurrent checkpoints from 1 to 3 causes both async duration and storage latency to rise. Explain why and propose checks.

**Exercise 8 — Recovery.** 900,000 records need replay, replay throughput is 15,000 records/s, and live input keeps arriving at 3,000 records/s. Estimate backlog drain time if capacity stays constant.

**Exercise 9 — State backends.** Heap stays flat while native memory and disk I/O surge during checkpoints. Why could the state backend still be the bottleneck?

**Exercise 10 — Choosing intervals.** Max RPO is 10 seconds while the current checkpoint interval is 60 seconds. Outline adjustment options and trade-offs to benchmark.

### Suggested Answers

- **Exercise 1:** 0.12 / 60 × 100% = 0.2% direct pause overhead, excluding background contention.
- **Exercise 2:** Average near 15 seconds. Worst case can approach 30 seconds plus checkpoint duration, scheduling, and commit delays.
- **Exercise 3:** Serialization/upload still consumes CPU, memory, disk, and network; synchronous capture and barrier alignment can still pause/block.
- **Exercise 4:** Growing key cardinality, inactive TTL/window cleanup, accumulating timers/state entries, or larger payloads. Check state bytes/entries per partition, TTL cleanup, timer counts, and snapshot bytes.
- **Exercise 5:** Can cut uploads from nearly 100 GB down to roughly 2 GB of changed state plus metadata/references. Frequent compaction rewrites inflate changed bytes and erode savings.
- **Exercise 6:** Aligned checkpoints wait for the third barrier and may buffer inputs from the two faster channels. Unaligned checkpoints snapshot in-flight buffers to trim alignment waits at the cost of larger snapshots.
- **Exercise 7:** Multiple concurrent snapshots serialize/upload together, contending on bandwidth, CPU, memory, and metadata services. Check bytes/s, request latency, queues, GC, and checkpoint overlap; try reducing concurrency or throttling uploads.
- **Exercise 8:** Spare capacity = 15,000 - 3,000 = 12,000 records/s. Drain time ≈ 900,000 / 12,000 = 75 seconds.
- **Exercise 9:** Backends may use off-heap/native memory, page caches, and disk. Stable heap does not reflect native allocations, compaction, serialization, or disk contention.
- **Exercise 10:** Lower interval below 10 seconds with a safety margin or use another recovery/source mechanism. Benchmark overhead, checkpoint success, storage throughput, replay windows, restore times, and sink commits; verify actual completed checkpoint age meets RPO.

## 22. Summary

Checkpoints safeguard dataflow job recoverability while consuming CPU, memory, disk, network, and synchronization time. Costs arise from barrier alignment, synchronous capture, serialization, snapshot uploads, metadata/commits, and cleanup. State size, cardinality, TTLs, timers, serializers, backends, and partition skew dictate whether checkpoints stay small or which task becomes an outlier.

In **DATAFLOW_PROGRAMMING**, optimize checkpointing as part of the execution graph: pick intervals from RPO/RTO, measure sync/alignment/async durations separately, track snapshot bytes and checkpoint age, and control concurrency, queues, and storage contention. Incremental/unaligned/asynchronous snapshots can reduce one cost while shifting load to metadata, in-flight data, or background resources. Every tuning change must be benchmarked under representative workloads and conclude with restore tests verifying state, source positions, sink outputs, and business semantics.