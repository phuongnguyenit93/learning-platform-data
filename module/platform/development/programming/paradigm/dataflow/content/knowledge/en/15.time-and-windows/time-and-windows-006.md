# Grouping by Key Within Each Window

In **dataflow programming**, data is commonly analyzed along two dimensions: one is the **key** identifying the business entity or group, and the other is the **time window** defining the aggregation interval. For example, an IoT system computes each device's average temperature per minute; an e-commerce platform counts each store's orders every 5 minutes; a payment service totals each account's transactions per hour.

This operation is commonly called **keyed window aggregation**: assign each event to a window by timestamp, extract the event's key, and maintain separate aggregation state for each **(key, window)** pair.

Crucially, device A's state in window 10:00–10:01 must be independent of device B's state in the same window, and also independent of device A's state in window 10:01–10:02. When a window becomes eligible to emit results, the pipeline outputs results for each key/window pair according to the defined policy.

## 1. The Keyed Window Grouping Problem

Suppose sensors emit events:

| Device | Event time | Temperature |
| --- | --- | ---: |
| sensor-A | 10:00:01 | 20°C |
| sensor-B | 10:00:02 | 30°C |
| sensor-A | 10:00:08 | 22°C |
| sensor-A | 10:00:12 | 24°C |
| sensor-B | 10:00:15 | 32°C |

With a 10-second tumbling window, we need separate averages per device in each window:

| Window | Key | Count | Sum | Average |
| --- | --- | ---: | ---: | ---: |
| 10:00:00–10:00:10 | sensor-A | 2 | 42 | 21°C |
| 10:00:00–10:00:10 | sensor-B | 1 | 30 | 30°C |
| 10:00:10–10:00:20 | sensor-A | 1 | 24 | 24°C |
| 10:00:10–10:00:20 | sensor-B | 1 | 32 | 32°C |

Grouping solely by key would collapse all of sensor-A's events across all times into one group, losing window boundaries. Grouping solely by window would mix sensor-A and sensor-B data within the same window. Therefore, the actual aggregation key is the **(key, window) pair**.

```mermaid
flowchart LR
    S["Event stream"] --> T["Assign window by event time"]
    T --> K["Extract key"]
    K --> G["Group by (key, window)"]
    G --> A["Aggregate state"]
    A --> O["Emit result per key/window"]
```

In many streaming frameworks, `keyBy` and `window` are expressed as two distinct steps. Logically, both together define state scope: each key has its own state, and each window of that key owns a corresponding slice of state.

## 2. Keys Identify Business Groups

A key is the value used to decide which events belong to the same group. Keys are typically extracted from the payload:

- `deviceId` for sensor telemetry.
- `customerId` for customer behavior.
- `merchantId` for per-store transactions.
- `accountId` for account balances or activity.
- `productId` for per-product statistics.
- `tenantId` for multi-tenant systems.

Two events sharing the same key enter the same aggregation scope, provided they also belong to the same window and processing configuration version.

### 2.1. Choosing the Right Key

The key must reflect the business question. Examples:

| Question | Appropriate key |
| --- | --- |
| What is the average temperature per device? | `deviceId` |
| How many orders does each customer place? | `customerId` |
| What is the revenue per store? | `storeId` |
| How many failed logins per account? | `accountId` |
| How many error requests per API route? | `routeId` |

Choosing too coarse a key mixes distinct groups; choosing too fine-grained a key creates excessive groups, increasing cardinality and state. For instance, using `eventId` as the key effectively puts nearly every event into its own group, which is rarely useful for per-device or per-customer reporting.

### 2.2. Keys Must Be Stable and Partitionable

In distributed systems, keys typically determine which partition or worker owns the state. The same key must be routed consistently to the owner managing its state; otherwise, two workers could update two independent copies of state for the same group.

Keys should:

- Have an explicit data type and normalization rules.
- Not change arbitrarily across events for the same entity.
- Distribute well enough to avoid overloading a single partition.
- Avoid sensitive data if keys appear in logs, metrics, or state names.
- Define handling rules when missing or invalid.

### 2.3. Null Keys and Invalid Data

If `deviceId` is missing, do not silently group all such events under a shared `null` key, as that group can become a hot key and produce meaningless results. Options include:

- Rejecting the event if the key is required.
- Routing the event to a quarantine/dead-letter branch for inspection.
- Using a well-defined fallback key if explicitly specified by the business.
- Recording a missing-key metric and excluding it from the main aggregate.

Do not generate a random key for each keyless event when the goal is aggregation; that avoids accidental merging but inflates cardinality and produces meaningless groups.

## 3. Windows Define the Time Scope

Windows group events over a time interval. The window type determines whether one event can belong to one or multiple time groups.

### 3.1. Tumbling Window

A tumbling window has fixed size and does not overlap. Example of 10 seconds:

```text
[10:00:00, 10:00:10)
[10:00:10, 10:00:20)
[10:00:20, 10:00:30)
```

Each timestamp belongs to exactly one window. The `[start, end)` convention includes the start time and excludes the end time; an event at exactly 10:00:10 belongs to the second window.

Combined with keys, each device gets its own aggregate in each tumbling window:

```text
(sensor-A, 10:00:00–10:00:10)
(sensor-B, 10:00:00–10:00:10)
(sensor-A, 10:00:10–10:00:20)
(sensor-B, 10:00:10–10:00:20)
```

### 3.2. Sliding Window

A sliding window has separate length and slide step. For example, a 10-second window sliding every 5 seconds:

```text
[10:00:00, 10:00:10)
     [10:00:05, 10:00:15)
          [10:00:10, 10:00:20)
```

An event can belong to multiple windows. Thus, each key can have multiple open window states simultaneously. Sliding windows are useful for continuous recent statistics, such as a 10-second moving average updated every 5 seconds.

### 3.3. Session Window

A session window groups events by per-key activity. An inactivity gap exceeding a threshold closes the session.

Example with a 5-minute gap:

```text
customer-A:
10:00:00 -- 10:02:00 -- 10:04:00       10:15:00
|----------- session 1 -----------|    | session 2 |
```

Sessions must be computed **independently per key**. Activity by `customer-B` must not extend `customer-A`'s session. Late-arriving events can bridge two sessions or alter session boundaries depending on engine semantics and update support.

### 3.4. Comparing Window Types

| Window type | Boundaries | Windows per event | Use case |
| --- | --- | --- | --- |
| Tumbling | Fixed size, non-overlapping | One | Per-minute/hour reporting |
| Sliding | Length and slide step | Potentially multiple | Moving averages, recent monitoring |
| Session | Inactivity gaps between per-key events | One active session at a time; boundaries can change on late events | User sessions, transaction sessions |

Window type and key are orthogonal dimensions: the same window type can apply across many keys, and a single key can have multiple active windows.

## 4. Identifying State by (Key, Window)

Logically, aggregate state is identified by:

\[
\text{StateId}=(\text{key},\text{windowStart},\text{windowEnd})
\]

For session windows, a session boundary or session identifier may also be needed since the end time can extend as new events arrive.

Example:

```text
State(sensor-A, [10:00:00, 10:00:10))
State(sensor-B, [10:00:00, 10:00:10))
State(sensor-A, [10:00:10, 10:00:20))
```

These three states are independent. When a `sensor-A` event with event time 10:00:08 arrives, only the first state is updated. When a `sensor-A` event with event time 10:00:12 arrives, the third state is updated.

### 4.1. What Should Aggregate State Store?

For an average, you do not need to retain every raw event. You can maintain:

\[
\text{count},\qquad \text{sum}
\]

Result:

\[
\text{average}=\frac{\text{sum}}{\text{count}}
\]

For other operations:

| Aggregate | Potential state required |
| --- | --- |
| Count | Counter |
| Sum | Running sum |
| Average | Count and sum (or equivalent sum/count state) |
| Min/Max | Current extremum |
| Variance | Count, sum, and sum of squares, or numerically stable algorithm |
| Exact distinct count | Set of seen values, potentially memory-heavy |
| Approximate distinct | Sketch such as HyperLogLog |
| Top-K | Structure holding K candidates and update metadata |

Larger state increases memory, checkpoint, and recovery costs. Prefer incremental aggregates over retaining all raw events unless business rules require per-record traceability in state.

### 4.2. Output per Key/Window

When a window is finalized per trigger/watermark, the runtime emits results carrying group identity:

```json
{
  "key": "sensor-A",
  "windowStart": "2026-12-06T10:00:00Z",
  "windowEnd": "2026-12-06T10:00:10Z",
  "count": 2,
  "sum": 42.0,
  "average": 21.0
}
```

Results should include the key and window boundaries so downstream can upsert, reconcile, or display the right group. Never emit only the bare average value, because downstream will no longer know which device or time range it belongs to.

## 5. Keyed Window Aggregation Workflow

A general pipeline:

1. Receive event and validate schema.
2. Read the event timestamp per chosen time semantics.
3. Extract and normalize the key.
4. Assign the event to one or more windows.
5. Look up state corresponding to each key/window pair.
6. Update aggregate state.
7. Decide when to emit results based on triggers/watermarks.
8. Retain state further if late events are allowed; clean up expired state.
9. Write results with key and window boundaries to the sink.

```mermaid
flowchart TD
    E["Incoming event"] --> V["Validate / normalize"]
    V --> T["Read event timestamp"]
    T --> K["Extract key"]
    K --> W["Assign one or more windows"]
    W --> S["Lookup state by (key, window)"]
    S --> A["Update aggregate"]
    A --> R{"Trigger / watermark"}
    R -->|"Not yet ready"| S
    R -->|"Eligible"| O["Emit keyed window result"]
    O --> L["Retain for lateness or clean state"]
```

In practice, state lookup and updates must be safe when multiple events for the same key are processed concurrently. Many frameworks solve this by partitioning by key and ensuring one owner per key at a time; specifics depend on the runtime.

## 6. Event Time, Watermarks, and Per-Key Late Events

Keyed windows typically need event time when aggregating by business occurrence time. Events can arrive out of order; watermarks help the runtime estimate event-time progress.

A simple watermark strategy:

\[
W=\text{maxEventTimeObserved}-\text{allowedOutOfOrderness}
\]

For example, max observed event time is 10:00:20 and out-of-order bound is 5 seconds:

\[
W=10{:}00{:}15.
\]

A window ending at 10:00:10 may become eligible to emit per the watermark strategy, depending on the framework's trigger conventions. An event with event time 10:00:08 arriving afterward is late relative to the watermark.

### 6.1. Which State Does a Late Event Update?

Suppose a `sensor-A` event with event time 10:00:08 arrives after window 10:00:00–10:00:10 has emitted a result. If state is still retained under allowed lateness, the runtime can update the state of:

\[
(\text{sensor-A},[10{:}00{:}00,10{:}00{:}10))
\]

It does not update `sensor-B`'s state or the next window. If state has already been cleaned up, the event may be dropped, sent to a late-event stream, or handled via a correction/recompute mechanism.

### 6.2. Allowed Lateness and Cleanup

Allowed lateness specifies how long window state is retained after the watermark passes the end boundary. Retention duration is a trade-off:

- Longer retention: accepts more late events, at higher memory/state-backend cost.
- Shorter retention: frees resources sooner, but more late events cannot update the main result.

State must be cleaned up by **both key and window**. Cleaning only window metadata while leaving per-key state intact allows key count to grow unbounded. Conversely, too short a TTL can delete state for keys that still have valid incoming events.

### 6.3. Multi-Partition Watermarks

If an operator consumes from multiple input partitions, each partition may advance event time differently. The combined watermark is typically governed by the slowest active input. Idle-partition detection is needed if a partition emits no data; however, older events from a resuming idle partition must still follow the late-event policy.

## 7. Key Partitioning and Distributed Execution

To process in parallel, systems typically hash keys to select partitions:

\[
\text{partition}=\text{hash(key)}\bmod P
\]

where \(P\) is the number of logical partitions. All events with the same key go to the same partition, giving each key's state a single logical owner and eliminating cross-machine synchronization per event.

```mermaid
flowchart TD
    I["Events"] --> H["Partition by hash(key)"]
    H --> P0["Partition 0"]
    H --> P1["Partition 1"]
    H --> P2["Partition 2"]
    P0 --> W0["Worker 0: keyed state"]
    P1 --> W1["Worker 1: keyed state"]
    P2 --> W2["Worker 2: keyed state"]
    W0 --> O["Window results"]
    W1 --> O
    W2 --> O
```

Hash partitioning keeps keyed state local, though it does not guarantee balanced load across partitions. If one key receives most of the traffic, the worker owning that key can become a bottleneck.

### 7.1. Key Locality and State Ownership

When keys are routed stably, workers can maintain aggregate state locally, reducing state transfer across machines. During rebalances or scale-outs, partitions may migrate between workers; the runtime must restore corresponding state and checkpoints before resuming processing.

Aspects to manage:

- Key/partition/worker mapping.
- Checkpointing state per key/window.
- Processed source offsets or positions.
- Rebalance and state-recovery procedures.
- Preventing two workers from concurrently updating the same state during handoff.

### 7.2. Hot Keys and Data Skew

Suppose a device-monitoring system sees:

```text
sensor-A: 10.000 events/s
sensor-B:     20 events/s
sensor-C:     15 events/s
sensor-D:     10 events/s
```

If hash partitioning sends `sensor-A` to worker 0, that worker may overload while other workers sit idle. This is a **hot key**.

Mitigation strategies:

| Approach | Idea | Trade-off |
| --- | --- | --- |
| Add partitions | Spread more keys across more workers | Cannot split a single key if the key stays unchanged |
| Key salting | Split one hot key into sub-keys | Requires a step to merge partial aggregates |
| Two-stage aggregation | Aggregate locally first, then merge by original key | Adds stages and intermediate state |
| Separate hot-key path | Process hot keys on dedicated resources | Increases operational complexity |
| Rate limit | Cap ingestion rate of the hot source | Can delay or reject data |

With salting—e.g., `sensor-A#0`, `sensor-A#1`—sub-keys must be merged back into `sensor-A` for the same window before emitting the final result. For sum/count, partial aggregates merge by summing sums and counts. For min/max, take the extremum across partials. For distinct count or percentiles, use algorithms/sketches with proper merge operations.

## 8. Cardinality and State Lifecycle

Keyed window aggregation creates state per active key/window pair. Approximate active state count scales as:

\[
\text{active state count}
\approx
\text{active keys}\times\text{active windows per key}.
\]

With tumbling windows, each key usually has only a few windows open or awaiting cleanup. With overlapping sliding windows, one event updates multiple windows and active state grows. With session windows, session count depends on each key's activity and gap.

### 8.1. Factors Driving State Growth

- High key cardinality, such as user IDs or request IDs.
- Long windows or large allowed lateness.
- Sliding windows with a small slide relative to window length.
- Many one-off keys whose state is never cleaned up.
- Aggregations storing raw events rather than summary state.
- Session windows with too many unclosed sessions.

### 8.2. TTL and Cleanup

TTL (time-to-live) or cleanup timers delete unneeded state. Choose TTL based on:

- Window end.
- Watermark and allowed lateness.
- Maximum duration events can arrive late.
- Replay/correction requirements.
- Whether the sink has committed results.

Do not pick TTL solely from average processing time. If sources can go offline long-term and resend data, specify whether data past TTL is dropped, quarantined, or recomputed.

### 8.3. State Backends and Checkpoints

In large pipelines, state may reside on the heap, in an embedded database, or in a durable state backend. Checkpoints usually persist state together with processed source positions for consistent recovery. Consider:

- State size per key and window.
- State read/write throughput.
- Snapshot/checkpoint cost.
- Restore time upon worker restart.
- State schema evolution across application upgrades.
- Cleanup and compaction mechanisms.

Large state slows down checkpoints, lengthens recovery time, and hurts throughput. Designing compact aggregate state is therefore an important performance decision.

## 9. Triggers and Result Emission

A window can emit results at various points:

- **Event-time trigger:** when the watermark passes the required mark.
- **Processing-time trigger:** emits periodically on the runtime clock.
- **Count trigger:** emits after enough elements arrive.
- **Early trigger:** emits provisional results before the window completes.
- **Late trigger:** emits updates when late events arrive.

For example, a dashboard may need provisional results every 2 seconds, then a final result once the watermark passes window end. When late events arrive within allowed lateness, the system can emit an update.

Sinks must understand result semantics:

| Emission pattern | Sink requirement |
| --- | --- |
| Append-only final result | Insert one final result per key/window |
| Early + final | Distinguish provisional versions from final versions |
| Update/retract | Support upserts or deleting old results before writing new ones |
| Late correction | Carry idempotency keys to prevent duplicate correction writes |

A result write key typically includes `key + windowStart + windowEnd` and optionally `revision` or `triggerId`. If a sink is append-only, multiple emissions for the same key/window create duplicate records; downstream must know how to select the latest version.

## 10. Java Example: Grouping by `deviceId` in a Tumbling Window

The Java 17 example below processes a list of timestamped events. Each event is assigned to a 10-second tumbling window by event time, then grouped by `deviceId` and window start to compute count, sum, and average.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class KeyedWindowAggregationDemo {
    record SensorEvent(
            String eventId,
            String deviceId,
            Instant eventTime,
            double temperature
    ) {}

    record KeyWindow(String key, Instant windowStart) {}

    static final class Aggregate {
        private long count;
        private double sum;

        void add(double value) {
            count++;
            sum += value;
        }

        long count() {
            return count;
        }

        double sum() {
            return sum;
        }

        double average() {
            return count == 0 ? 0.0 : sum / count;
        }
    }

    static Instant tumblingWindowStart(
            Instant eventTime, long windowSeconds) {
        long start = Math.floorDiv(
                eventTime.getEpochSecond(), windowSeconds)
                * windowSeconds;
        return Instant.ofEpochSecond(start);
    }

    public static void main(String[] args) {
        List<SensorEvent> events = List.of(
                new SensorEvent("E1", "sensor-A",
                        Instant.parse("2026-12-06T10:00:01Z"), 20.0),
                new SensorEvent("E2", "sensor-B",
                        Instant.parse("2026-12-06T10:00:02Z"), 30.0),
                new SensorEvent("E3", "sensor-A",
                        Instant.parse("2026-12-06T10:00:08Z"), 22.0),
                new SensorEvent("E4", "sensor-A",
                        Instant.parse("2026-12-06T10:00:12Z"), 24.0),
                new SensorEvent("E5", "sensor-B",
                        Instant.parse("2026-12-06T10:00:15Z"), 32.0)
        );

        long windowSeconds = 10;
        Comparator<KeyWindow> order =
                Comparator.comparing(KeyWindow::windowStart)
                        .thenComparing(KeyWindow::key);
        Map<KeyWindow, Aggregate> state = new TreeMap<>(order);

        for (SensorEvent event : events) {
            if (event.deviceId() == null || event.deviceId().isBlank()) {
                throw new IllegalArgumentException(
                        "deviceId is required: " + event.eventId());
            }

            Instant windowStart = tumblingWindowStart(
                    event.eventTime(), windowSeconds);
            KeyWindow keyWindow =
                    new KeyWindow(event.deviceId(), windowStart);

            state.computeIfAbsent(keyWindow, ignored -> new Aggregate())
                    .add(event.temperature());
        }

        state.forEach((keyWindow, aggregate) -> {
            Instant windowEnd =
                    keyWindow.windowStart().plusSeconds(windowSeconds);
            System.out.printf(
                    "key=%s window=[%s,%s) count=%d sum=%.1f avg=%.1f%n",
                    keyWindow.key(),
                    keyWindow.windowStart(),
                    windowEnd,
                    aggregate.count(),
                    aggregate.sum(),
                    aggregate.average());
        });
    }
}
```

Save as `KeyedWindowAggregationDemo.java`, compile, and run on JDK 17+:

```text
javac KeyedWindowAggregationDemo.java
java KeyedWindowAggregationDemo
```

Output:

```text
key=sensor-A window=[2026-12-06T10:00:00Z,2026-12-06T10:00:10Z) count=2 sum=42.0 avg=21.0
key=sensor-B window=[2026-12-06T10:00:00Z,2026-12-06T10:00:10Z) count=1 sum=30.0 avg=30.0
key=sensor-A window=[2026-12-06T10:00:10Z,2026-12-06T10:00:20Z) count=1 sum=24.0 avg=24.0
key=sensor-B window=[2026-12-06T10:00:10Z,2026-12-06T10:00:20Z) count=1 sum=32.0 avg=32.0
```

### Example Analysis

- `tumblingWindowStart` determines the 10-second window from event time, not when the loop runs.
- `KeyWindow` combines `deviceId` and `windowStart`; this serves as the state identifier.
- `computeIfAbsent` creates an independent aggregate for each key/window pair.
- `Aggregate` stores count and sum rather than retaining every event.
- `TreeMap` sorts output by window start then key for easy inspection.
- Events missing `deviceId` are rejected rather than grouped under a null group.

This example illustrates grouping logic over a finite dataset in a single JVM. It is not yet a streaming runtime: there are no watermarks, triggers, allowed lateness, checkpoints, state TTL, or concurrency handling. In a real stream, window state must be retained and cleaned up according to the runtime lifecycle.

## 11. Two-Stage Aggregation for Hot Keys

If a key is too hot, aggregation can be split into two stages:

```mermaid
flowchart LR
    E["Events for hot key"] --> S["Salt / sub-key"]
    S --> P["Partial aggregates"]
    P --> M["Merge by original key + window"]
    M --> F["Final aggregate"]
```

For example, `sensor-A` is split into four sub-keys:

```text
(sensor-A#0, window-1) -> partial count=100, sum=2.100
(sensor-A#1, window-1) -> partial count=120, sum=2.500
(sensor-A#2, window-1) -> partial count=90,  sum=1.900
(sensor-A#3, window-1) -> partial count=110, sum=2.300
```

When merging by original key and window:

\[
\text{count}=100+120+90+110=420
\]

\[
\text{sum}=2.100+2.500+1.900+2.300=8.800
\]

\[
\text{average}=8.800/420\approx20{,}95
\]

This technique works well for combinable aggregates such as sum, count, min, and max. For aggregates that cannot merge trivially, use appropriate distributed algorithms. For instance, an exact median cannot be obtained by averaging partial medians.

## 12. Common Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Grouping only by key, forgetting windows | State accumulates across all time | Use `(key, window)` identity |
| Grouping only by window, forgetting keys | Data from different entities gets mixed | Extract key before aggregating |
| Using processing time when event time is needed | Late events enter the wrong business window | Use event time and watermarks |
| Leaving null keys undefined | Keyless data is misgrouped or creates uncontrolled state | Validate/quarantine or use a meaningful fallback key |
| Picking a key with excessive cardinality | State grows rapidly and checkpoints bog down | Choose keys per business question and clean up state |
| One key is excessively hot | One partition becomes a bottleneck | Two-stage aggregation, salting, or quotas |
| Cleaning up state too early | Late events cannot update results | Configure allowed lateness and TTL from data |
| Never cleaning up state | Memory/state backend grows continuously | Window cleanup timers and TTL |
| Emitting multiple times to an append-only sink | Duplicate results for the same key/window | Upsert/revision or emit final only |
| Salting keys without merging back | Results remain fragmented into sub-groups | Merge stage by original key and window |
| Replay without fixed semantics | Aggregates differ across runs | Preserve event timestamps, code/schema, and policies |

## 13. Observing Keyed Window Aggregation

Useful metrics:

| Metric | Purpose |
| --- | --- |
| `active_keys` | Number of keys currently holding state |
| `active_windows` | Number of windows open or awaiting cleanup |
| `state_entries` | Number of key/window pairs retained |
| `state_bytes` | State size per operator/partition |
| `events_per_key` | Load distribution across keys |
| `hot_key_processing_time` | Processing time for hot keys |
| `watermark_lag` | Event-time progress lag |
| `late_events_total` | Count of late-arriving events |
| `window_emission_total` | Count of emitted window results |
| `state_cleanup_total` | Count of cleaned-up states |
| `checkpoint_duration` | Time to snapshot state |
| `restore_duration` | Time to restore state |

Never attach every `deviceId` or `customerId` as a metric label when key counts are large. Doing so causes metric cardinality explosion. Use histograms/top-key sampling or logs/traces to investigate specific keys; metrics should prefer bounded-cardinality labels such as operator, partition, or source type.

## 14. Practice Exercises

### Exercise 1 — Identifying State Keys

A system tracks order counts per store every 5 minutes. Which fields should identify the state?

**Hint:** `(storeId, windowStart, windowEnd)`. With 5-minute tumbling windows, each order belongs to one window by event time.

### Exercise 2 — Choosing a Window

A dashboard needs average temperature over the last 10 seconds, updated every 2 seconds. Does a 10-second tumbling window meet the requirement?

**Hint:** Not completely. A 10-second sliding window with a 2-second slide fits better because windows overlap and update frequently.

### Exercise 3 — Late Event

The result for `(sensor-A, [10:00:00, 10:00:10))` has been emitted. A `sensor-A` event with event time 10:00:08 arrives late. State is still retained within allowed lateness. Which group should be updated?

**Hint:** Only `sensor-A`'s state in window 10:00:00–10:00:10; do not modify `sensor-B` or the next window.

### Exercise 4 — Hot Key

One key receives 80% of all events. Does increasing the partition count guarantee spreading this key across multiple workers?

**Hint:** No, if hashing the unchanged raw key; all events for the same key still land in the same partition. Salting/two-stage aggregation or a dedicated path is required.

### Exercise 5 — Cardinality

An operator uses unique request IDs as keys, a 1-hour window, and retains state for 2 extra hours afterward. What is the primary risk?

**Hint:** Very large key/window counts cause state and checkpoints to balloon. Revisit key selection, aggregate state, TTL, and business requirements.

### Exercise 6 — Merging Partial Aggregates

Four sub-keys have partial counts and sums. Can you compute the global average by taking the arithmetic mean of the four partial averages?

**Hint:** Not if the partial counts differ. Sum all sums and all counts, then divide total sum by total count.

## 15. Design Checklist for Keyed Window Grouping

Before implementing, determine:

1. Which entity should the business question group by?
2. How are keys extracted, normalized, and validated?
3. Which timestamp assigns windows: event time, ingestion time, or processing time?
4. Is the window tumbling, sliding, or session, and what are its size, slide, or gap?
5. How is state identified by key/window?
6. Can the aggregate update incrementally or must it retain raw events?
7. What are the watermark, allowed lateness, and late-event policies?
8. Does the trigger emit once or multiple times; does the sink support upserts/revisions?
9. How are state TTL, cleanup, checkpointing, and recovery designed?
10. Does key partitioning create hot keys or data skew?
11. Is two-stage aggregation or salting required?
12. Which metrics track active keys, state bytes, watermark lag, and late events?

## 16. Summary

**Grouping by key within each window** maintains an independent aggregate for every \((key, window)\) pair. The key identifies the business entity; the window defines the time interval; timestamps and watermarks determine which window an event belongs to and when results are eligible to emit.

When implementing, choose stable keys, select the right window type and time semantics, keep state compact, define a late-event policy, and clean up state across its lifecycle. In distributed systems, partitioning by key preserves state locality, though you must watch for hot keys, cardinality, checkpoints, and rebalances.

A reliable keyed-window pipeline ensures every event updates the right **key and window**, results carry enough identity for the sink to write accurately, and state is emitted, retained, and cleaned up under an explicit time contract.
