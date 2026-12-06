# Monitoring Watermarks, Backlogs, and Pending State

## 1. Why Are These Three Signals Important?

In the **DATA_PROCESSING** module, learners design pipelines through normalization, filtering, transformation, grouping, joins, and aggregation using Java Collections, the Stream API, or batch, streaming, and distributed processing engines. A job may still be running with moderate CPU and zero exceptions, yet aggregated outputs arrive late because one source has not advanced its event-time progress, a queue is steadily growing, or state is still waiting for data to complete.

To operate pipelines reliably, monitor all three concurrently:

1. **Watermark:** up to what *event time* milestone the system believes it has progressed and how long it still waits for older events.
2. **Backlog:** the amount of work that has appeared but is not yet finished at sources, queues, operators, or sinks.
3. **Pending/in-flight state:** data, windows, joins, asynchronous tasks, or transactions still awaiting a next condition before completing.

These three signals are related but not interchangeable. A stalled watermark **is not sufficient proof** that a pipeline is congested; a backlog of 0 **is not sufficient proof** that all windows have emitted results; open state **is not necessarily a bug**, because it may simply be waiting on a watermark or the other side of a join.

Lesson objectives:

- Explain watermarks, processing time, event time, backlogs, and types of pending state.
- Identify metrics suited to batch, streaming, and distributed pipelines.
- Combine throughput, lag, watermarks, state, checkpoints, and sinks to locate the true bottleneck.
- Design verifiable dashboards, alerts, and incident workflows.
- Write Java measurements and tests with controlled time, avoiding false conclusions from clocks or idle partitions.

## 2. Distinguishing Time Types and Progress

Suppose a record describes a transaction that occurred at 10:00:05, entered the broker at 10:00:08, and was processed at 10:00:21:

| Concept | In the example | What is it used for? |
| --- | --- | --- |
| **Event time** | 10:00:05 | Grouping data by when the business event actually occurred |
| **Ingestion time** | 10:00:08 | Observing delay prior to entering the source/broker |
| **Processing time** | 10:00:21 | Measuring actual worker processing speed |
| **Watermark** | e.g., 10:00:00 | Event-time progress signal driving timers/windows |
| **Wall-clock time** | Current system time | Measuring wait times, backlog age, checkpoint age |

A watermark is an estimate or progress commitment emitted by a source/operator under an event-time strategy. In many engines, once the watermark passes a window's end time, the system triggers computation and cleans up state per policy. Watermarks **do not strictly guarantee no older event will ever arrive later**: late data can still appear due to partitions, network delays, replays, or mis-timestamped sources.

### Watermarks Across Multiple Partitions

With two partitions maintaining separate watermarks:

~~~text
Partition P0: ... -> 10:00:40 ---\
                                 +--> Window operator: 10:00:10
Partition P1: ... -> 10:00:10 ---/
~~~

In many parallel event-time pipelines, the watermark at an operator receiving multiple inputs is bounded by the **minimum watermark across active inputs**. Hence, a single slow partition can hold the entire operator back at an old timestamp. Some frameworks support marking sources *idle* to exclude dataless partitions from the min calculation; exact behavior depends on the engine in use.

For example, the window [10:00:00, 10:00:30) remains open if the effective watermark is only at 10:00:10. When P1 is properly identified as idle, the effective watermark can advance to 10:00:40, allowing the window to fire. However, if P1 suddenly sends an older record after being marked idle, that record may become late data. **Falsely marking partitions idle just to force watermarks forward risks losing valid results.**

> Never arbitrarily use current wall-clock time as a watermark. Explicitly define monotonicity, maximum tolerated lateness, idleness policy, and late-data handling.

## 3. How Does Backlog Differ from Latency?

**Backlog** is the quantity of work ready at a boundary that has not yet been consumed or finished under the measurement definition. In distributed pipelines, backlog can accumulate in several places:

- **Source:** unread messages in Kafka/topics, streams, database change logs, or unscanned files.
- **Internal queues:** records waiting for operator CPU, deserialization, dispatch, or network shuffles.
- **Sink:** unflushed batches, requests awaiting acknowledgment, uncommitted transactions, retry queues.
- **Specialized tasks:** asynchronous join/lookup queries awaiting responses or tasks under backpressure.

No single backlog number reflects every layer. For example, source lag may be 0 while the sink holds thousands of requests awaiting ACK, or the source log end advances faster than consumers, growing backlog while internal operator queues remain empty.

For a log partition with consistently defined **exclusive end offset** and **next processed offset**:

\[
\text{sourceBacklogRecords} = \max(0, \text{endOffset} - \text{nextProcessedOffset})
\]

For instance, if end offset is 24,000 and processing has reached next offset 22,500, that partition's backlog is 1,500 records. For other sources such as files or offsetless event streams, measure unprocessed files/bytes or oldest queued record age, provided units and semantics are documented.

**Be careful with offsets:** *fetched*, *processed*, *committed*, and checkpointed offsets can all differ. Metrics built on committed offsets reflect recovery progress and do not necessarily match records processed in RAM. Never subtract two offsets with different semantics and treat the difference as an accurate metric.

### Backlog Records, Backlog Age, and Throughput

To evaluate operational pressure, also measure:

| Metric | Meaning | When can it mislead? |
| --- | --- | --- |
| Backlog records/bytes | Count or size waiting | Records vary in size and processing cost |
| Oldest backlog age | Age of the oldest waiting item | Can climb even with tiny record counts, e.g., poison message |
| Input rate | Events/second entering the boundary | Source bursts can inflate backlog temporarily |
| Processed/output rate | Events or results/second completed | Filtering or grouping legitimately makes output smaller than input |
| Retry rate | Number of retries required | Can spike due to sink timeouts even while CPU stays low |
| Queue fill ratio | Fraction of queue capacity used | Large queues do not automatically mean stale data |
| Backpressure/busy time | Degree to which workers stall on slow downstream | Not every engine exposes identical metrics |

Estimating time to drain a backlog is meaningful only if the drain rate **exceeds the incoming arrival rate** and remains reasonably stable:

\[
\text{drainRate} = \text{processedRate} - \text{incomingRate}
\]
\[
\text{estimatedDrainSeconds} \approx
\frac{\text{backlogRecords}}{\text{drainRate}}
\qquad \text{when } \text{drainRate} > 0
\]

If incoming is 2,000 records/s and processing is 1,500 records/s, backlog will keep growing. With uneven event sizes, large batches, retries, or transactional sinks, this is only an **approximation**; rely on multi-interval trends and actual observed numbers.

## 4. What Types of Pending State Exist?

A stateful pipeline has multiple kinds of "not done yet," each with its own cause and completion condition.

| State type | Data retained | Common completion condition | Additional signals to watch |
| --- | --- | --- | --- |
| **Open windows** | Aggregates by key and event-time interval | Watermark reaches trigger time, allowed lateness/cleanup rules | Open window count, oldest window, pending timers |
| **Unmatched joins** | One-sided records awaiting the opposite side | Matching partner arrives, timeout, or expiration policy | Pending records per side, oldest waiting record age |
| **In-flight async lookups** | ID/request, future, callback | Lookup returns, times out, or cancels | In-flight requests, latency, timeouts, and errors |
| **Buffers/shuffles** | Data queued for processing or sending | Downstream gains capacity | Queue length, queue age, backpressure |
| **Retry/DLQ** | Payloads and retry metadata | Retry succeeds, expires, or moves to exception handling | Attempt count, retry age, DLQ count |
| **In-progress checkpoints** | Operator snapshots and metadata | Checkpoint completes or fails | Duration, last success timestamp, failed checkpoints |
| **Uncommitted sink** | Batches/transactions or requests awaiting ACK | ACK/commit, abort, or timeout | Pending commit count/age, commit latency |

**Open window state** can be completely normal even when source backlog is 0: windows still need the watermark to cross their end time. **Waiting joins** can stem from delayed partner data even while overall watermarks advance. **In-progress checkpoints** persist recovery state and differ from incomplete window business state.

Separate two concepts:

- **Event-time completeness:** sufficient time signals arrived to compute/finalize results per rules.
- **Delivery/commit completeness:** results are acknowledged by the sink or committed in a transaction.

Once a window closes and computes its sum, if the sink has not yet ACKed, event-time processing may be complete while delivery is not. Reporting "pending = 0" on a dashboard based only on open windows causes operations to miss sink queues.

### Windows and Late-Arriving Data

With a 1-minute tumbling window [10:00, 10:01), a system may emit its initial result when the watermark reaches/passes 10:01; some frameworks allow updating the result during an **allowed lateness** grace period before purging state. Distinguish accordingly:

1. Windows that have not yet emitted an initial result.
2. Windows that already emitted results yet retain state for late events.
3. Windows that expired and had state cleaned up.

An "open windows" metric must specify which state it counts. A window keeping state for allowed lateness should not be flagged as stalled if working as designed. Likewise, state TTL can depend on processing time, event time, or engine cleanup mechanics.

## 5. Minimum Metric Set for Monitoring

The table below suggests **framework-agnostic semantic metrics**. Concrete names in Prometheus, JMX, OpenTelemetry, Flink, Spark Structured Streaming, or Kafka Streams may vary.

| Group | Suggested metric | Interpretation / unit |
| --- | --- | --- |
| Watermark | `processing_watermark_seconds` | Effective watermark as epoch seconds, per operator/input |
| Watermark | `processing_partition_watermark_seconds` | Per-partition/task watermark; detects slow branches |
| Watermark | `processing_watermark_progress_seconds_per_minute` | Event-time advance per wall-clock minute |
| Source | `processing_source_backlog_records` | Unprocessed records under agreed offset semantics |
| Source | `processing_source_oldest_backlog_age_seconds` | Age of oldest waiting record, if measurable by source |
| Throughput | `processing_input_records_total` / `processing_processed_records_total` | Received/processed counters; view via rate over adequate window |
| Backpressure | `processing_queue_items` / `processing_queue_capacity_items` | Queued item count and queue limit |
| State | `processing_window_open_count` | Windows waiting to fire for the first time |
| State | `processing_join_pending_records` | Records awaiting match/timeout per input |
| Async | `processing_async_inflight_requests` | Unfinished requests |
| Sink | `processing_sink_pending_commits` | Unacknowledged commits/batches |
| Correctness | `processing_late_events_total` | Late event counter per application policy |
| Checkpoint | `processing_checkpoint_last_success_seconds` | Unix timestamp of latest successful checkpoint |
| Checkpoint | `processing_checkpoint_failures_total` | Failed checkpoint counter |

**Metrics are measurements, not authoritative engine state.** Writing queue size to a gauge does not synchronize it with offset checkpoints or transactions; testing instrumentation and updating counters/gauges at the exact right moments is mandatory.

### Reference Formulas

When processing near real time, you can compute:

\[
\text{watermarkWallLag} =
\text{nowEpochSeconds} - \text{watermarkEpochSeconds}
\]

This metric helps detect slowdowns in real-time pipelines, **but is not the exact processing latency of individual events**. During historical replays or backfills, watermarks far in the past are normal. If a source carries future event times due to clock skew, subtraction can even yield negative numbers. Always annotate the job's operating mode.

Other useful calculations:

\[
\text{watermarkSkew} = \max(\text{activeInputWatermarks})
 - \min(\text{activeInputWatermarks})
\]

\[
\text{lateEventRatio} =
\frac{\Delta\text{lateEvents}}{\Delta\text{inputEvents}}
\quad \text{when denominator} > 0
\]

Watermark skew identifies a branch holding back progress; late event ratio helps catch bad source timestamps, overly aggressive idleness, or changed allowed-lateness settings. When input is 0, the ratio is undefined; do not emit bogus errors or treat it as 100%.

### Metric Label Granularity

Labels should reflect stable operational entities: `pipeline`, `operator`, `source`, `partition` (when count is bounded), `environment`, `deployment_version`. Avoid labeling by `customerId`, `eventId`, request ID, or per-event timestamps, as this causes massive cardinality and risks leaking personal data into metrics backends.

Use uniform time units (seconds or milliseconds) and encode the unit clearly in metric names. Aggregate carefully: watermarks across partitions typically take the **minimum**, not the sum; backlogs can be summed across non-overlapping partitions; throughput uses counter rates.

## 6. Reading a Multi-Partition Scenario

Suppose a pipeline reads two partitions and aggregates over 30-second windows:

| Signal at 12:01:00 | P0 | P1 |
| --- | ---: | ---: |
| Watermark | 12:00:40 | 12:00:10 |
| Source backlog | 0 | 15,000 records |
| Processed rate | 800 records/s | 150 records/s |
| Queued items | 4 | 9,000 items |

If both P0 and P1 are active, the effective input watermark may only be **12:00:10**. The window [12:00:00, 12:00:30) does not yet qualify to emit by watermark. There are at least two issues to investigate: P1 has a large backlog and low throughput, and P1 is pinning the watermark in the past.

Do not jump to concluding the watermark logic is broken. Check in order:

1. Is P1 genuinely receiving older events, or simply failing to emit newer watermarks?
2. Is P1's consumer facing backpressure from shuffle, aggregation, or the sink?
3. Did ingress into P1 spike, or are there read/deserialization/retry errors?
4. Is there partition skew, a hot key, or an under-provisioned worker?
5. Is window state open because the watermark hasn't arrived yet, or because timers/sink writes are stalled?

If P1 were **truly idle** and the framework properly excluded P1 from the min watermark, the effective watermark could follow P0. In this example, however, P1 still has 15,000 backlogged records; marking it idle merely because new records temporarily stopped arriving would turn valid events into late data. Distinguish an empty source from a congested one.

## 7. Java 17 Instrumentation for Watermark Progress and Window State

The plain Java example below illustrates tracking per-partition watermarks, explicit idle marking, unclosed windows, and late-event counts. This is a **controlled learning model**, not a full checkpointing or streaming engine implementation.

Conventions:

- 30-second windows: intervals of form [start, end).
- When `windowEnd <= globalWatermark`, the window becomes eligible to close initially.
- Partitions must be registered; per-partition and global watermarks never regress.
- Do not derive watermarks from wall clock; callers supply watermarks per source policy.
- Data outside already-closed windows counts as late; this model omits allowed lateness, sink transactions, and state recovery.

~~~java
import java.util.*;

public final class WatermarkWindowMonitor {
    private static final long WINDOW_SECONDS = 30L;

    public record Event(String partition, long eventTimeSeconds, String key) {}

    public record Snapshot(
            long globalWatermarkSeconds,
            int activePartitions,
            int openWindows,
            long pendingEvents,
            long lateEvents,
            long eventsInClosedWindows) {}

    private final Map<String, Long> partitionWm = new HashMap<>();
    private final Set<String> idle = new HashSet<>();
    private final TreeMap<Long, Map<String, Long>> open = new TreeMap<>();
    private long globalWm = Long.MIN_VALUE;
    private long lateEvents;
    private long eventsInClosedWindows;

    public void registerPartition(String partition) {
        Objects.requireNonNull(partition);
        if (partitionWm.putIfAbsent(partition, Long.MIN_VALUE) != null) {
            throw new IllegalArgumentException("Duplicate partition");
        }
    }

    public void advancePartitionWatermark(String partition, long candidate) {
        requireKnown(partition);
        partitionWm.merge(partition, candidate, Math::max);
        idle.remove(partition); // Signal received: partition is active.
        recalculateGlobal();
    }

    public void setIdle(String partition, boolean isIdle) {
        requireKnown(partition);
        if (isIdle) {
            idle.add(partition);
        } else {
            idle.remove(partition);
        }
        recalculateGlobal();
    }

    public void onEvent(Event event) {
        requireKnown(event.partition());
        Objects.requireNonNull(event.key());
        long end = Math.addExact(
                Math.multiplyExact(
                        Math.floorDiv(event.eventTimeSeconds(), WINDOW_SECONDS),
                        WINDOW_SECONDS),
                WINDOW_SECONDS);

        if (end <= globalWm) {
            lateEvents++;
            return;
        }
        open.computeIfAbsent(end, ignored -> new HashMap<>())
                .merge(event.key(), 1L, Long::sum);
    }

    private void recalculateGlobal() {
        OptionalLong minActive = partitionWm.entrySet().stream()
                .filter(entry -> !idle.contains(entry.getKey()))
                .mapToLong(Map.Entry::getValue)
                .min();

        if (minActive.isEmpty() || minActive.getAsLong() <= globalWm) {
            return; // Never regress watermark, even when a partition becomes active again.
        }
        globalWm = minActive.getAsLong();
        while (!open.isEmpty() && open.firstKey() <= globalWm) {
            Map<String, Long> closed = open.pollFirstEntry().getValue();
            eventsInClosedWindows += closed.values().stream()
                    .mapToLong(Long::longValue).sum();
        }
    }

    private void requireKnown(String partition) {
        if (!partitionWm.containsKey(partition)) {
            throw new IllegalArgumentException("Unknown partition");
        }
    }

    public Snapshot snapshot() {
        long pending = open.values().stream()
                .flatMap(map -> map.values().stream())
                .mapToLong(Long::longValue).sum();
        return new Snapshot(
                globalWm,
                partitionWm.size() - idle.size(),
                open.size(),
                pending,
                lateEvents,
                eventsInClosedWindows);
    }
}
~~~

A JUnit 5 test demonstrating how a slow/idle partition alters window closing and produces late events once the source resumes:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class WatermarkWindowMonitorTest {
    @Test
    void slowPartitionKeepsWindowOpenAndLateEventsAreVisible() {
        WatermarkWindowMonitor monitor = new WatermarkWindowMonitor();
        monitor.registerPartition("p0");
        monitor.registerPartition("p1");

        monitor.onEvent(new WatermarkWindowMonitor.Event("p0", 5, "A"));
        monitor.onEvent(new WatermarkWindowMonitor.Event("p1", 16, "A"));
        monitor.advancePartitionWatermark("p0", 45);
        monitor.advancePartitionWatermark("p1", 10);

        assertEquals(10, monitor.snapshot().globalWatermarkSeconds());
        assertEquals(1, monitor.snapshot().openWindows());
        assertEquals(2, monitor.snapshot().pendingEvents());

        monitor.setIdle("p1", true);
        assertEquals(45, monitor.snapshot().globalWatermarkSeconds());
        assertEquals(0, monitor.snapshot().openWindows());
        assertEquals(2, monitor.snapshot().eventsInClosedWindows());

        monitor.advancePartitionWatermark("p1", 10); // P1 active again.
        monitor.onEvent(new WatermarkWindowMonitor.Event("p1", 17, "A"));
        assertEquals(45, monitor.snapshot().globalWatermarkSeconds());
        assertEquals(1, monitor.snapshot().lateEvents());
    }
}
~~~

In this model, `pendingEvents` counts only events sitting in **unclosed windows**. It does not measure source backlog, async requests, or pending sink commits. `eventsInClosedWindows` counts only events belonging to triggered windows; **there is no real sink here to confirm delivery**. Such boundaries must be clear on dashboards; calling this sum "successfully delivered" would be wrong.

In a real system, read signals directly from the engine (watermark/partition status, state size, timers, checkpoints) and external systems (broker offsets, sink ACKs). Never invoke `setIdle` manually just to make metrics look pretty; idleness must follow source policy and be verified against late events.

## 8. Designing Dashboards and Alerts

A dashboard should trace the path from cause to effect, avoiding a single "job healthy" indicator:

| Dashboard section | Questions to answer | Metrics |
| --- | --- | --- |
| **Input/Source** | Is the source producing more data than we process? | Ingress rate, backlog records/bytes, oldest backlog age, source errors |
| **Event time** | Is event time advancing? Which partition holds the min? | Global watermark, per-partition watermarks, idle status, late events |
| **Operators/State** | What is queued or awaiting triggers? | Queues, busy/backpressure, open window count/age, join pending, async in-flight |
| **Reliability/Sink** | Are results committed and recoverable? | Pending sink ACKs, commit latency, retries, checkpoint duration/failures |

For metric systems storing epoch seconds, the **reference PromQL expressions** below apply only when the corresponding metrics are properly instrumented:

~~~promql
# Source backlog per pipeline (each partition appears once)
sum by (pipeline) (processing_source_backlog_records)

# 5-minute average processing rate
sum by (pipeline) (rate(processing_processed_records_total[5m]))

# Age of latest successful checkpoint
time() - max by (pipeline) (processing_checkpoint_last_success_seconds)

# Wall-clock minus watermark lag for a real-time job,
# selecting only the final observed operator label.
time() - processing_watermark_seconds{operator="window_aggregate"}
~~~

Do not use the final expression to evaluate backfill jobs: watermarks naturally sit far behind wall clock by design. When a job has no checkpoints because it finished or checkpointing is disabled, checkpoint age is not an automatic failure signal. Alerts must understand **mode**, run schedule, and expected policy.

### Context-Aware Alerts

Combine signals with sustained durations, for example:

- **Growing backlog:** backlog rises continuously, oldest backlog age climbs, and processing rate lags behind input rate for 10 minutes; tune to SLOs, normal bursts, and backfill schedules.
- **Stalled watermark:** watermark stays frozen beyond threshold **while the source still has events to process**, not when all sources have drained; include the min-holding partition and event age.
- **Abnormal pending state:** pending joins or un-emitted windows climb, oldest record age exceeds timeout/SLA, or watermark already passed trigger time while output/sink remains unfinished.
- **Unstable sink/checkpoints:** un-ACKed commits or retries rise, checkpoints fail repeatedly, or last successful checkpoint age exceeds recovery criteria.
- **Spike in late events:** late ratio jumps after partitioning/idleness/watermark policy changes; investigate clocks and sources rather than blindly raising the drop threshold.

The 10-minute mark here is illustrative only. Proper thresholds derive from latency SLOs, window intervals, baseline traffic, allowed lateness, and recovery targets. For an hourly job, alerting on "no events for 5 minutes" is completely wrong.

### Avoiding Data Leaks Through Metrics

Never place customer IDs, record contents, or detailed transaction IDs into metric labels. Investigation logs should contain pipeline/task/partition, timestamps, error categories, and policy-compliant trace IDs. Sample payloads must be scrubbed, access-controlled, and retention-limited. State metrics can leak sensitive activity if labeled too granularly.

## 9. Investigation Workflow When Results Arrive Late

When users report "the window from 10 minutes ago still has no output," proceed in an observable order:

1. **Pinpoint the target:** identify the job, operator, key or partition if applicable, event-time interval, and contractual availability deadline.
2. **Determine where output stopped:** was the result computed yet uncommitted at the sink, or has the window not fired yet? Check pending commits, timers, and emission status.
3. **Compare watermark against window end:** if the watermark hasn't crossed the threshold, find the partition pinning the min. If it has, inspect timers, state, allowed lateness, operator errors, and sink behavior.
4. **Compare source/queue backlogs:** is backlog rising, is data age rising, how did ingress/egress rates change? Locate the first congested boundary.
5. **Check backpressure and errors:** look at queue fill, worker busyness, hot keys, garbage collection, CPU, memory, I/O, network, retries, timeouts, and sink quotas.
6. **Verify idleness and late events:** is the source truly empty or throttled? Was a watermark signal lost because a partition died without signaling idle?
7. **Inspect checkpoints/restarts:** was there a recent restore from an old checkpoint, a rescale, or a state serializer change? After replay, is event time re-traversing historical segments?
8. **Remediate and prove:** after adjusting config/resources/retries/sink, observe backlog draining, watermark advancing, pending state resolving, and outputs ACKed. Reconcile counts/totals so correctness is never traded for latency.

### Quick Diagnostic Matrix

| Backlog | Watermark | Pending state | Primary hypothesis |
| --- | --- | --- | --- |
| Rising | Slow or stalled | Open windows rising | Source/operator falling behind or a partition is congested |
| Low | Stalled | Windows awaiting timer | Missing final watermark, unrecognized idle partition, or source sending old event times |
| Low | Advancing steadily | Join pending rising | Missing partner-side join data, timeout not firing, or join keys mismatching |
| Low | Past window end | Sink pending rising | Slow sink, retries/ACK/transactions; not necessarily a watermark bug |
| High | Advancing steadily | Stable state | Backlog may sit on another branch or output isn't due yet; verify metric units |
| Low | Advancing unusually fast | Late events rising | Timestamp/watermark policy or idle timeout too aggressive |

These are **hypotheses**, not automatic conclusions. A job has multiple operators and sources, so examine metrics alongside operator, partition, timestamps, and deployment version.

## 10. Batch, Streaming, and Distributed Scenarios

### Batch

Traditional batch may not use watermarks because inputs are bounded and stage completion is usually explicit. Corresponding signals are unprocessed files/partitions, unread bytes, active tasks, uncommitted jobs/chunks, and job age. If a batch runs on an engine with event-time windows, watermarks may still be present; never assume all batch jobs lack watermarks.

With plain Java Collections and the Stream API, `groupingBy` and `collect` process bounded datasets without generating watermarks, checkpoints, or pending metrics automatically. For observability, the application must define progress boundaries and update metrics/counters explicitly, or use a processing platform that provides them.

### Streaming

Streaming has no natural endpoint. Distinguish "no new data yet" from "stopped processing existing data"; monitor late events and open windows. For bounded sources running on streaming engines, an *end-of-input/final watermark* or equivalent termination handling is needed to flush final windows per engine contract.

### Distributed Processing and Parallelism Changes

An operator can have multiple tasks/subtasks, each handling multiple partitions. Effective watermarks can be affected by the slowest active input, while backlogs must aggregate properly across partitions without double-counting after rescales. During partition reassignment, old and new metrics can coexist briefly; dashboards must handle label lifecycles, offset progress, and restarts.

Hot keys can give one worker huge state/queues even when total pipeline backlog appears modest. Inspect per-partition/task distributions and histograms/p95 where available alongside totals. Increasing parallelism when keys are skewed rarely fixes the bottleneck.

## 11. Testing Observability Correctness

Do not test only processing algorithms; **buggy instrumentation leads to bad operational decisions**. Tests need controllable event time and processing time, avoiding real-time sleeps and waits.

| Test scenario | Measurable expectation |
| --- | --- |
| Two partitions advancing unevenly | Global watermark follows slowest active input policy |
| Partition truly stops emitting and is marked idle | Watermark progress is not blocked indefinitely by that partition |
| Congested partition marked idle prematurely | Late events rise; test catches correctness policy violation |
| Events arriving near window boundary | Windows emit/retain state strictly per [start, end) and watermark rules |
| Late events past watermark | Late counter and side-output/drop/update match configuration |
| Delayed one-sided join | Pending join count/age rises; timeout works properly |
| Sink timeouts and retries | Pending commits/ACKs, retries, success/failure reflect accurately; output not marked committed early |
| Failed checkpoints | Failure metrics, last successful checkpoint age, and recovery state are accurate |
| Rescale/restart | Partition metrics do not double count; state/windows/timers restore consistently |
| Historical data backfill | Does not false-alert on watermark lagging behind wall clock |

For unit tests on metric counters, assert increments occur once per **logical event** or per attempt **according to the stated definition**. For example, `lateEventsTotal` must specify whether it counts events deemed late in the current processing pass or unique logical events after deduplication; replays can change counters unless conventions are explicit.

In integration tests, inject controlled faults and cross-check **metrics + business output**: final backlog returns to expected levels, watermarks cross required thresholds, join/window states finalize, and sinks contain no extra records beyond commitments. Metrics never substitute for output verification.

## 12. Operations Checklist

Before promoting a pipeline to production, verify:

- [ ] Clear definitions exist for event time, watermark handling, allowed lateness, and idle detection.
- [ ] Dashboards separate source backlog, internal queues, sink pending, and business state.
- [ ] Watermarks are exposed on the right operators and per partition/task, with visibility into the min-holding input.
- [ ] Metrics document units, offset semantics, and behavior across restarts/rescales.
- [ ] Charts exist for ingress/processed rates, backlog age, backpressure, retries, and checkpoints.
- [ ] Metrics track open windows, pending joins, async in-flight calls, and pending commits when used by the pipeline.
- [ ] Alerts account for SLOs and realtime/backfill/batch modes, and handle all-sources-idle conditions.
- [ ] Metric labels and logs avoid sensitive data or high cardinality.
- [ ] Tests cover late events, slow/idle partitions, slow sinks, restarts, and rescales.
- [ ] Runbooks document how to prove recovery of both **progress** and **correct output**.

## 13. Self-Check Questions

1. Why is the global watermark at 12:00:10 even though one partition reached 12:00:40? What change lets the watermark advance, and what is the risk of misusing idle marking?
2. A source has backlog = 0, yet a window still has no output. Which signals do you inspect first?
3. If source processed rate is high yet sink pending commits grow continuously, will merely adding consumers solve the issue? Why or why not?
4. When replaying one day of historical data in 15 minutes, does `now - watermark` indicate a broken pipeline?
5. What is the difference between a window retaining state for late events and a window that has never emitted output?
6. Why should backlog alerts monitor oldest waiting record age instead of total record count alone?

The three signals—**watermarks, backlogs, and pending state**—are truly useful only when anchored to concrete processing boundaries and clear output commitments. Monitoring event-time progress, queued work, window/join/async state, and sink/checkpoint progress together enables operations teams to spot where a system is slowing down, avoid falsely treating valid data as late, and verify that pipelines continue producing accurate results after incidents.
