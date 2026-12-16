# Early Results, On-Time Results, and Late Updates

In **event-time** stream processing, data frequently arrives out of occurrence order. An event from 10:00:15 may arrive before an event from 10:00:05 due to slow networks, retries, or source retransmission. When a pipeline aggregates over time windows, the system must decide when to emit provisional results, when to emit on-time results according to event-time progress, and whether to continue updating when late events arrive.

Three common result types are:

- **Early result:** a provisional result emitted before the window reaches its on-time mark, typically to reduce latency or show progress.
- **On-time result:** the result emitted when the watermark indicates the window is due under runtime policy.
- **Late update:** an update emitted after the on-time firing when late-arriving data is still accepted within the allowed window.

These results can belong to the same window and carry different values depending on when they were emitted. Early does not mean wrong; it is a snapshot over data seen so far. On-time does not strictly mean final; watermarks are progress estimates. Late updates can revise or supplement earlier results. Therefore, downstream must distinguish snapshots, revisions, and final results.

This lesson belongs to the **Time and Windows** chapter of the `DATAFLOW_PROGRAMMING` module. We examine event time, processing time, watermarks, early/on-time/late triggers, allowed lateness, pane accumulation, retraction/upsert, state retention, and how to implement a simple window in Java.

## Learning Objectives

After this lesson, you can:

1. Distinguish event time, processing time, and when an event actually arrives at the pipeline.
2. Explain the role of watermarks and why watermarks do not strictly prove no late events remain.
3. Distinguish early results, on-time results, late updates, and finalization.
4. Choose allowed lateness, state retention, and policies for overly late events.
5. Distinguish accumulating panes, discarding panes, and downstream update patterns.
6. Design sinks supporting upserts/retractions or append-only output consistently.
7. Implement a simple event-time window and identify the example's limitations relative to a production stream processor.

## 1. Three Timestamps of an Event

An event typically has at least three milestones to distinguish:

| Milestone | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the business/actual event occurred, usually inside the payload | Sensor records temperature at 10:00:05. |
| **Ingestion time** | When the system ingested the event at a specific boundary | Gateway receives the event at 10:00:08. |
| **Processing time** | When the operator actually processes the event | Worker processes the event at 10:00:12. |

These three points in time can differ. Event time fits reports keyed by when events occurred; processing time fits measuring load and operational latency. Ingestion time helps analyze delays between sources and the system.

### Example of Out-of-Order Events

```text
Event time       Arrival at processor
10:00:05         10:00:08   event A
10:00:15         10:00:16   event C
10:00:10         10:00:22   event B (late)
```

If grouped by processing time, event B may fall into a different bucket than when grouped by event time. If the business requires revenue by the minute transactions occurred, use event time with a policy for late B.

### Event-Time Windows

Suppose a one-minute tumbling window:

```text
[10:00:00, 10:01:00)  -> window W1
[10:01:00, 10:02:00)  -> window W2
[10:02:00, 10:03:00)  -> window W3
```

The intervals are half-open: an event at exactly `10:01:00` belongs to W2, not W1. This boundary rule places every event into exactly one adjacent tumbling window.

## 2. Watermarks: Estimating Event-Time Progress

A **watermark** is an event-time progress signal used by the runtime to decide that events prior to a given timestamp have likely been sufficiently observed under the source's assumptions and policy. Once the watermark reaches or crosses window end, the runtime can fire the on-time trigger for that window.

```mermaid
flowchart LR
    E["Events with event time"] --> P["Stream processor"]
    P --> W["Watermark progress"]
    W --> T{"Watermark >= window end?"}
    T -->|"No"| H["Window remains open"]
    T -->|"Yes"| O["On-time trigger"]
    O --> L["Keep state for allowed lateness"]
```

A watermark is **not the current wall clock** and not a mathematical guarantee that no older events remain. An event can arrive after the watermark due to slow emitters, partition lag, retries, network delays, or bad timestamps. Watermarks trade off latency against the completeness level accepted by the system.

A common watermark strategy takes the maximum event timestamp observed on a source/partition minus a configured out-of-order bound. For example, if max observed event time is `10:00:50` and the source permits ~10 seconds of reordering, the estimated watermark sits around `10:00:40`. This assumes a source latency/reordering bound; if an older event still arrives afterward, it is handled as a late event per policy.

### Monotonic and Multi-Partition Watermarks

Many runtimes require an input or partition watermark to advance forward without moving backward. Across multiple partitions, global progress is typically governed by the slowest active partition. A silent or stuck partition can stall the global watermark, preventing windows from finalizing on time.

Runtimes can use idle-partition detection to temporarily exclude inactive partitions from watermark calculation, though doing so increases the chance that events from that partition become late when it resumes. Idle marking must align with source behavior and completeness policies.

### Watermarks Do Not Mean Allowed Lateness

- **Watermark** determines when a window is considered due for its on-time milestone.
- **Allowed lateness** specifies how long the runtime keeps retaining state and accepting events for that window past the on-time mark.

These two parameters answer separate questions: when to emit progress-based results and when to stop accepting updates for a window.

## 3. Early Results: Emitting Snapshots Before On-Time

An early trigger emits results while the window is still open relative to the watermark. Triggers can be based on event count, processing time, time elapsed since the last emission, or business conditions.

For example, revenue window `[10:00, 10:01)` receives transactions:

```text
10:00:05  +100
10:00:12  +200
10:00:35  +150
```

If the early trigger fires every two events, the first snapshot sums to `300`; after the third event, another trigger can emit `450`. These snapshots reflect prefixes of seen data, not the window's final total.

### Why Emit Early Results?

- Dashboards need to show trends before the minute ends.
- Alerts must react quickly when totals or error counts cross a provisional threshold.
- Operators need visibility into progress for long batches or windows.
- Downstream can start preparatory work before the window finalizes.

### Risks of Early Results

- Results can change as subsequent events arrive.
- Consumers might mistake a provisional snapshot for a final result.
- Firing too often increases write volume, network cost, and sink load.
- If a sink is append-only and consumers ignore versions, snapshots can be summed repeatedly into wrong totals.

Accordingly, early outputs should carry `windowId`, `paneIndex`/version, and an `EARLY` or `provisional` status. If downstream cannot handle updates, emit previews to a separate channel rather than mixing them into the final results table.

## 4. On-Time Results: Emitting When the Watermark Reaches Window End

For window `[start, end)`, the runtime typically fires the on-time trigger once the watermark reaches or passes `end` per framework rules. The on-time result reflects state accumulated when the trigger fires.

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Window state
    participant M as Watermark
    participant O as Output
    S->>W: event 10:00:05 (+100)
    S->>W: event 10:00:35 (+150)
    M->>W: watermark = 10:01:00
    W->>O: ON_TIME result = 250
    Note over W: Retain state if allowed lateness > 0
```

On-time means the window reached its event-time progress mark, **not that data is strictly 100% complete**. If an event timestamped 10:00:50 arrives after the watermark passed 10:01:00, it can still be accepted as a late event if window state is still retained.

### Empty Windows

Some runtimes create window state only upon the first event; empty windows may emit nothing. If the business requires emitting `0` for every window, configure or design empty-window emission or emit tick/control events. Do not assume every framework emits empty windows automatically.

### On-Time and Final Are Different States

When allowed lateness is greater than 0, the runtime retains state after on-time. On-time results can therefore still be updated. Only once state is closed/cleaned up under the lateness policy can that scope stop accepting normal updates in the current pipeline. Even then, external sources can emit very late events, which must follow the expired-data policy.

A window with no events may have no state to emit an on-time pane. If `0` must be emitted for every time interval, configure empty-window emission or tick/control events; never assume this behavior by default.

## 5. Late Updates: Updating After On-Time

An event is late for a window when it arrives after the watermark has passed window end, while window state remains within the allowed late-data period. The runtime updates state and can emit a new pane.

Example:

```text
Window: [10:00:00, 10:01:00)
Allowed lateness: 2 minutes

10:00:05 event +100       -> state sum=100
10:00:35 event +150       -> state sum=250
Watermark 10:01:00        -> ON_TIME sum=250
10:00:50 event +80 arrives at processing time 10:01:20
                           -> LATE update sum=330
Watermark 10:03:00        -> cleanup/finalize window
```

The `+80` event has an event time inside the old window yet arrives after on-time. Because allowed lateness is still active, state updates from `250` to `330` and the sink must recognize this as an update for the same window.

### Late Events After State Cleanup

When the watermark passes the cleanup threshold (`window end + allowed lateness` in this example policy), the runtime frees state. Events arriving afterward are usually considered **too late**. Options include:

- Drop and increment metric `too_late_events_total`.
- Write to a side output / dead-letter stream for separate handling.
- Route to a correction pipeline with longer retention.
- Raise an alert if the too-late rate exceeds a threshold.

You cannot update an already cleaned aggregate without retained state or historical data. If business reports must be revised days later, use a separate historical store or recomputation path rather than increasing allowed lateness indefinitely.

## 6. Allowed Lateness and State Lifecycle

Allowed lateness is the duration the runtime keeps retaining window state past the on-time milestone to accept late events. In the tumbling window example, if `end = 10:01:00` and allowed lateness is 2 minutes, the cleanup threshold can be defined as `10:03:00`.

```mermaid
flowchart LR
    A["Window open"] -->|"Early trigger"| E["Early pane"]
    E --> A
    A -->|"Watermark >= end"| O["On-time pane"]
    O -->|"Late event before cleanup"| L["Update state + late pane"]
    L --> O
    O -->|"Watermark >= end + lateness"| C["Cleanup state"]
    C --> X["Too-late event: side output/drop"]
```

### Choosing Allowed Lateness

Too short an allowed lateness increases rejected events when sources have high delay. Too long an allowed lateness keeps state alive longer, increasing memory, checkpoint size, and recovery cost.

Start by analyzing the event-latency distribution:

| Event-time delay relative to watermark | Example cumulative share |
| --- | ---: |
| Arrives before on-time | 97.0% |
| Late under 30 seconds | 99.0% |
| Late under 2 minutes | 99.8% |
| Late under 15 minutes | 99.95% |
| Later than 15 minutes | 0.05% |

These numbers merely illustrate how to read a distribution, not universal thresholds. Pick lateness based on SLAs, state costs, and business correction capabilities. For financial data, out-of-band reconciliation may be needed for very late adjustments.

### State Retention Depends on More Than Lateness

Open window count also depends on window length, slide, key count, event rate, and partition count. With overlapping sliding windows, one event can update many windows; state can be far larger than for tumbling windows of the same length. Measure actual key/window counts and bound cardinality/state size.

## 7. Panes: Cumulative Snapshot or Incremental Delta?

A window can emit multiple times: early, on-time, and late. Each emission is called a **pane** or a firing depending on framework terminology. Crucially, does a pane's output contain the entire state seen so far or only new contributions since the previous emission?

### Accumulating Panes

An accumulating pane contains the aggregated result from window start up to the current emission time.

```text
Events: +100, +150, +80
Early pane:  sum=250   (100 + 150)
On-time:     sum=250   (current snapshot)
Late pane:   sum=330   (100 + 150 + 80)
```

Each pane is a more complete snapshot of the same window. If a sink appends `250`, `250`, and `330` and sums them all, the total becomes `830`, which is wrong. The sink should upsert/replace by `windowId` or receive a retraction for the old snapshot before the new one.

### Discarding Panes

A discarding pane contains only new data since the previous firing (or the state flushed per operator semantics).

```text
Events: +100, +150, +80
Early pane:  +250  (100 + 150)
On-time:       +0  (if runtime emits empty panes; some drop empty panes)
Late pane:    +80
```

A sink can sum deltas if each pane is delivered exactly once per contract with no duplicates. With retries/replays, a pane ID or sequence/version is needed for deduplication. For complex aggregates lacking clean inverses or additive deltas, discarding panes can be harder to use than cumulative snapshots.

### Comparison

| Mode | Pane content | Typical sink handling | Main risk |
| --- | --- | --- | --- |
| **Accumulating** | Aggregate from window start to now | Upsert/replace by `windowId` or retract old snapshot | Appending and summing snapshots double-counts. |
| **Discarding** | New data since previous firing | Append/add deltas keyed by `paneId` | Dropped or duplicate panes corrupt totals. |
| **Retracting** | Emits deletions/retractions alongside replacements | Apply retraction then versioned update | Sink must support ordered changelogs/retractions. |

Pane mode names and details vary across frameworks. Verify whether an operator emits snapshots, deltas, or changelogs; never infer semantics merely from multiple firings.

## 8. Sink Updates: Append, Upsert, and Retraction

When a window emits multiple results, downstream requires a matching storage contract.

### Upsert by Window Key

With accumulating panes, an output record can carry:

```text
WindowResult(
    windowId = "sales-10:00",
    paneIndex = 3,
    kind = LATE,
    sum = 330,
    count = 3,
    isFinal = false
)
```

The sink uses `windowId` as the key to replace the current snapshot. `paneIndex` or version rejects stale updates arriving after newer ones. Upon receiving `FINAL`, the sink marks the window finalized under this pipeline.

### Append-Only with Pane Deltas

If a sink only appends, each pane must carry a non-overlapping delta—for example, `+250`, then `+80`, yielding sink sum `330`. On retries, `paneId=(windowId, paneIndex)` or an idempotency key prevents the same delta from being added twice.

### Retraction and Changelogs

Some aggregations or joins must withdraw previously emitted results and emit replacements. A changelog sink may receive:

```text
INSERT window-10:00 sum=250
UPDATE_BEFORE window-10:00 sum=250
UPDATE_AFTER  window-10:00 sum=330
```

Or express changes as deltas `-250`, `+330` if both aggregate and sink support valid inversion. Not every aggregate retracts easily; medians or approximate sketches may require separate state or recomputation.

### Idempotency and Update Ordering

Runtime exactly-once delivery does not automatically make external side effects exactly-once. Sinks need transaction/checkpoint integration or idempotent operations. For upserts, monotonic versions prevent old panes from overwriting newer ones. For deltas, deduplication by pane ID is essential.

If two partitions emit updates for the same window/key, define state ownership, merging, and version ordering. Do not rely on network arrival order if it is not part of the contract.

## 9. Complete Timeline Example for One Window

Consider a one-minute tumbling window `[10:00, 10:01)`, early trigger every two events, on-time when watermark reaches `10:01`, allowed lateness of two minutes, and cleanup when watermark reaches `10:03`.

| Processing time | Event time / watermark | Action | Output |
| --- | --- | --- | --- |
| 10:00:08 | Event A: 10:00:05, `+100` | Update state | Early trigger not yet met. |
| 10:00:18 | Event B: 10:00:12, `+150` | Early trigger | EARLY snapshot `250`. |
| 10:01:04 | Watermark `10:01:00` | Window due | ON_TIME snapshot `250`. |
| 10:01:20 | Late event C: 10:00:35, `+80` | State still retained | LATE snapshot `330`. |
| 10:02:10 | Late event D: 10:00:50, `+20` | Update again | LATE snapshot `350`. |
| 10:03:00 | Watermark `10:03:00` | Cleanup threshold | FINAL snapshot `350`, release state. |
| 10:04:00 | Event E: 10:00:55, `+10` | Past cleanup | Too-late: drop/side output/correction. |

```mermaid
flowchart TD
    A["Window open: sum=100"] --> E["Early pane: sum=250"]
    E --> O["On-time pane: sum=250"]
    O --> L1["Late pane: sum=330"]
    L1 --> L2["Late pane: sum=350"]
    L2 --> F["Final pane: sum=350; cleanup"]
    F --> X["Later event: too late"]
```

This timeline illustrates one specific policy. A framework may use `>` instead of `>=` at watermark/cleanup boundaries, omit a separate final pane, or use different trigger/retention semantics. When implementing, follow the exact rules of the runtime in use.

## 10. Java Example: Early, On-Time, Late, and Cleanup

The Java 17 example below simulates a one-minute tumbling window. The early trigger emits every two events; the on-time trigger fires when the watermark reaches window end; late events are accepted up to the cleanup threshold; thereafter events are counted as too-late. The example uses accumulating snapshots so each pane holds the window's current total.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.function.Consumer;

public class EventTimeWindowDemo {
    private static final Duration WINDOW = Duration.ofMinutes(1);

    record Event(String key, Instant eventTime, long value) {}
    record WindowId(String key, Instant start, Instant end) {}
    enum Kind { EARLY, ON_TIME, LATE, FINAL }
    record Result(WindowId window, long count, long sum, int paneIndex, Kind kind) {}

    static final class WindowState {
        long count;
        long sum;
        int paneIndex;
        boolean onTimeFired;

        void add(Event event) {
            count++;
            sum = Math.addExact(sum, event.value());
        }

        Result snapshot(WindowId id, Kind kind) {
            return new Result(id, count, sum, ++paneIndex, kind);
        }
    }

    private final Map<WindowId, WindowState> states = new HashMap<>();
    private final Duration allowedLateness;
    private final int earlyEvery;
    private final Consumer<Result> sink;
    private Instant watermark = Instant.MIN;
    private long tooLateEvents;

    EventTimeWindowDemo(Duration allowedLateness, int earlyEvery, Consumer<Result> sink) {
        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException("allowedLateness must be >= 0");
        }
        if (earlyEvery <= 0) {
            throw new IllegalArgumentException("earlyEvery must be > 0");
        }
        this.allowedLateness = allowedLateness;
        this.earlyEvery = earlyEvery;
        this.sink = Objects.requireNonNull(sink);
    }

    void process(Event event) {
        WindowId id = windowOf(event);
        Instant cleanupAt = id.end().plus(allowedLateness);

        // Equality is treated as expired by this example's boundary policy.
        if (!watermark.isBefore(cleanupAt)) {
            tooLateEvents++;
            return;
        }

        WindowState state = states.computeIfAbsent(id, ignored -> new WindowState());
        state.add(event);

        if (!watermark.isBefore(id.end())) {
            // A window first observed after its end emits a late pane, not an on-time pane.
            state.onTimeFired = true;
            sink.accept(state.snapshot(id, Kind.LATE));
        } else if (state.count % earlyEvery == 0) {
            sink.accept(state.snapshot(id, Kind.EARLY));
        }
    }

    void advanceWatermark(Instant nextWatermark) {
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("watermark must be monotonic");
        }
        watermark = nextWatermark;

        Iterator<Map.Entry<WindowId, WindowState>> iterator = states.entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<WindowId, WindowState> entry = iterator.next();
            WindowId id = entry.getKey();
            WindowState state = entry.getValue();

            if (!state.onTimeFired && !watermark.isBefore(id.end())) {
                state.onTimeFired = true;
                sink.accept(state.snapshot(id, Kind.ON_TIME));
            }

            if (!watermark.isBefore(id.end().plus(allowedLateness))) {
                sink.accept(state.snapshot(id, Kind.FINAL));
                iterator.remove(); // Release window state.
            }
        }
    }

    long tooLateEvents() {
        return tooLateEvents;
    }

    private static WindowId windowOf(Event event) {
        Objects.requireNonNull(event.key());
        Objects.requireNonNull(event.eventTime());
        long startSeconds = Math.floorDiv(event.eventTime().getEpochSecond(), WINDOW.getSeconds())
                * WINDOW.getSeconds();
        Instant start = Instant.ofEpochSecond(startSeconds);
        return new WindowId(event.key(), start, start.plus(WINDOW));
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-12-06T10:00:00Z");
        Instant end = start.plus(WINDOW);

        EventTimeWindowDemo demo = new EventTimeWindowDemo(
                Duration.ofMinutes(2), 2, System.out::println);

        demo.process(new Event("shop-1", start.plusSeconds(5), 100));
        demo.process(new Event("shop-1", start.plusSeconds(12), 150));
        demo.advanceWatermark(end); // ON_TIME snapshot: sum=250

        demo.process(new Event("shop-1", start.plusSeconds(35), 80));
        // LATE snapshot: sum=330

        demo.advanceWatermark(end.plus(Duration.ofMinutes(2)));
        // FINAL snapshot: sum=330; state is removed.

        demo.process(new Event("shop-1", start.plusSeconds(50), 10));
        System.out.println("tooLate=" + demo.tooLateEvents());
    }
}
```

Output yields panes `EARLY sum=250`, `ON_TIME sum=250`, `LATE sum=330`, `FINAL sum=330`, followed by `tooLate=1`. `paneIndex` increments per emission so the sink can determine version order.

### Limitations of the Example

- This simulates a single event-time tumbling window, not a production stream processor.
- The watermark is advanced manually; the example does not compute watermarks across multiple partitions or detect idle partitions.
- Events arriving after cleanup are merely counted and dropped; no side output or dead-letter implementation is included.
- Only one key and one `count/sum` aggregate are supported; session/sliding windows and distributed state are not handled.
- Cleanup occurs at exactly `end + allowedLateness` per this example's convention; real frameworks may use different boundary rules.
- `FINAL` is a control/result pane defined by this example; not every framework emits a separate final pane.

## 11. Triggers: When to Emit Panes?

Triggers determine when a window emits a pane. A window can combine multiple triggers:

| Trigger | Condition | Used for |
| --- | --- | --- |
| **Early count trigger** | N more events received | Snapshots after every batch of N records. |
| **Early processing-time trigger** | A processing-time interval elapsed | Periodic dashboard updates even with irregular arrivals. |
| **On-time event-time trigger** | Watermark reaches window end | Emitting results aligned with event-time progress. |
| **Late trigger** | Late event accepted after on-time | Revising snapshots or emitting deltas. |
| **Final/cleanup trigger** | Watermark reaches cleanup threshold | Finalizing per policy and freeing state. |

Early triggers can fire repeatedly. On-time triggers are usually tied to watermarks. Late triggers can fire per event, per batch of events, or on a timer; frequency affects pane count and sink load. Final/cleanup is a state lifecycle policy; not every framework emits a distinct `FINAL` pane.

### Firing Too Frequently

If emitting on every event, a window with millions of events can generate millions of panes. Sinks and networks can bottleneck even when in-memory aggregation is cheap. Reduce emission frequency via count triggers, processing-time triggers, debouncing, or coalescing updates; the trade-off is slightly staler snapshots.

## 12. Latency, Completeness, and State Cost

Window design usually balances three factors:

- **Latency:** time from event occurrence to output; early triggers cut wait time.
- **Completeness:** how much late data is accepted; watermarks and allowed lateness set processing boundaries.
- **Resource cost:** state, checkpoints, network updates, and sink writes grow with window/key count and retention duration.

A longer allowed lateness does not make watermarks more accurate. It merely retains state longer to accept late events after on-time. If sources have unbounded event delays, no finite lateness can guarantee accepting every event; an out-of-band correction/reconciliation path outside the window runtime is required.

### Estimating Open State

A rough estimate of windows retaining state is:

```text
activeWindows ≈ activeKeys × windowsPerKey
stateBytes ≈ activeWindows × averageStateBytes
```

With a 1-minute tumbling window and 2-minute allowed lateness, one key can simultaneously hold state for several recent windows depending on watermark speed and runtime cleanup. With sliding windows, one event can belong to multiple windows; `windowsPerKey` scales by the ratio of window length to slide interval. This is only an initial estimate; factor in hash map overhead, timers, pane metadata, checkpoints, and key skew.

### Hot Keys and Watermark Stalls

A key receiving vastly more events than others can dominate state and CPU. A slow partition can stall the global watermark, keeping many windows open longer than expected. Monitoring per-partition watermark lag, per-operator state size, and per-key event distribution helps pinpoint the cause.

## 13. Interacting with Stream Processing Systems

Stream processing frameworks share similar concepts, yet naming, boundary rules, and cleanup behaviors vary. When reading APIs, verify:

- Which timestamp watermarks attach to and how they combine across inputs/partitions?
- Whether on-time triggers fire at `window end`, `maxTimestamp`, or another internal mark?
- Whether allowed lateness is measured from window end or the window's max timestamp?
- Whether empty windows emit output?
- How accumulating/discarding panes or changelogs are defined?
- Whether post-cleanup late events are dropped, side-output, or recreate window state?
- Whether checkpoint/recovery restores watermarks, timers, and pane versions consistently?

Never assume two frameworks share identical semantics simply because both have "watermarks" or "allowed lateness." For example, this lesson uses `end` and cleanup `end + allowedLateness` for explanation; when moving to a concrete runtime, map them to that runtime's docs and APIs.

### Event-Time Outputs and Sink Transactions

If a sink writes to a database, upserting by `windowId` and version makes accumulating panes idempotent. If a sink emits external notifications, consumers must know whether an item is a provisional snapshot, update, or final result. Across multiple output systems, checkpoints and commits must coordinate to avoid a state where checkpoints commit without sink writes, or sinks write without committed checkpoints.

## 14. Design Process for Windows with Late Updates

1. **Choose time domain:** event time or processing time; identify timestamp sources and check clock skew/invalid timestamps.
2. **Define windows:** tumbling, sliding, session, or count windows; specify `[start, end)` boundaries.
3. **Define watermarks:** how sources generate watermarks, how partitions combine, and how idle partitions are handled.
4. **Choose early triggers:** by count, processing time, or business condition; decide if previews are needed.
5. **Choose on-time semantics:** trigger mark, empty-window policy, and pane tagging.
6. **Choose allowed lateness:** based on event-delay distribution, SLAs, and state cost.
7. **Define too-late policy:** drop, side output, dead-letter, or correction pipeline.
8. **Choose pane mode:** accumulating, discarding, or retracting; specify sink append/upsert/retraction behavior.
9. **Configure cleanup:** when state, timers, and metadata are released.
10. **Test/recovery:** out-of-order events, watermark jumps, idle partitions, restarts, and duplicate panes.

## 15. Testing and Observability

### Essential Test Cases

- Events arriving in-order before the watermark: verify early triggers and on-time output.
- Events arriving after their event time yet before the watermark: confirm assignment to the right window and not classified as late relative to the watermark.
- Events arriving after on-time yet before cleanup: confirm late updates revise snapshots accurately.
- Events arriving right at and right after the cleanup boundary: verify the runtime's `>=` vs. `>` boundary rule.
- Watermark jumping past both end and cleanup: verify on-time/final/cleanup order.
- Stalled partition watermark: verify window state retention and watermark lag alerts.
- Duplicate events or panes after recovery: verify deduplication/idempotency.
- Erroneous future or overly old event timestamps: verify validation and too-late policies.
- Empty windows: verify output emission/suppression per configuration.
- Late update reaching the sink after a newer pane: verify versions prevent stale updates from overwriting newer data.

### Useful Metrics

| Metric | Meaning |
| --- | --- |
| `watermark_lag_seconds{source}` | Gap between processing progress and event-time watermark as defined by the system. |
| `window_state_count{operator}` | Number of windows retaining state. |
| `window_state_bytes{operator}` | Estimated or measured state size. |
| `early_panes_total{operator}` | Number of early panes emitted. |
| `on_time_panes_total{operator}` | Number of on-time panes emitted. |
| `late_updates_total{operator}` | Number of late panes/updates emitted. |
| `too_late_events_total{operator}` | Number of events rejected after cleanup. |
| `window_cleanup_delay_seconds{operator}` | Delay from on-time to actual cleanup. |
| `pane_sink_write_seconds{sink}` | Latency writing panes to the sink. |

Never use `windowId`, `eventId`, `userId`, or high-cardinality keys as metric labels. Use bounded operator/source/sink names and reason categories; per-window details belong in logs or traces with appropriate retention.

## 16. Self-Check Exercises

**Question 1.** An event has event time 10:00:10 yet reaches the processor at 10:01:20. Does it definitely belong to window 10:01?

**Answer:** No. Windows are determined by event time, so with `[10:00, 10:01)` tumbling windows, the event still belongs to the 10:00 window. Arrival time only determines whether it is treated as late relative to the watermark.

**Question 2.** The watermark has passed window end. Can you conclude no further events belonging to that window will arrive?

**Answer:** Not strictly. Watermarks estimate progress under runtime policy; events can still arrive late. Allowed lateness governs how long state is retained to accept those events.

**Question 3.** An early pane emits sum `250`, the on-time pane also emits `250`, and a late pane emits `330`. If the sink sums all three accumulating snapshots, is the result right?

**Answer:** No. It double-counts prior elements. The sink should upsert/replace by `windowId`, or use delta/retraction panes with matching semantics.

**Question 4.** Allowed lateness is 2 minutes and the window ends at 10:01. Under the example convention, when is the cleanup threshold?

**Answer:** 10:03. The example uses `windowEnd + allowedLateness` and treats a watermark equal to the cleanup threshold as expired.

**Question 5.** An event arrives after the cleanup threshold. Can already deleted window state be updated?

**Answer:** Not using the runtime state that was cleaned up. You need drop, side output/dead-letter, or a correction/recomputation path backed by historical storage.

**Question 6.** Why can overly long allowed lateness cause memory pressure?

**Answer:** Window state, timers, and metadata must live longer; concurrent open windows/keys increase, enlarging memory and checkpoint sizes.

**Question 7.** One partition stops emitting events and the global watermark stalls. What can happen?

**Answer:** Windows fail to reach on-time/cleanup thresholds, keeping state retained longer and altering early/late pane behavior. Idle-partition detection can advance the watermark, though it increases the chance that resuming events from that partition become late.

**Question 8.** An append-only sink wants to sum panes. Which pane mode should be chosen and what else is needed to guard against retries?

**Answer:** Use discarding/delta panes and a `paneId` or sequence/version to deduplicate. With accumulating snapshots, appending and summing will double-count.

## Key Takeaways

- **Event time** determines which window an event belongs to; processing time determines when the runtime executes work.
- **Watermarks** express event-time progress and drive on-time behavior; they do not strictly prove no late events remain.
- **Early results** are provisional snapshots before on-time; **on-time results** emit when the watermark reaches the mark; **late updates** revise/supplement state after on-time within allowed lateness.
- **Allowed lateness** retains state past on-time; after cleanup, overly late events need drops, side outputs, or a correction path.
- **Accumulating panes** hold full window-to-date snapshots and usually need upserts/retractions; **discarding panes** hold deltas and need pane IDs/idempotency.
- **Finalization** is a state-closing policy; not every framework emits a separate final pane.
- **Latency, completeness, and resource cost** trade off against one another: early triggers reduce latency, while lateness increases late-event acceptance at higher state cost.
- **Watermark lag, hot keys, and idle partitions** can prolong state retention; metrics and recovery tests are essential.

When designing windows, explicitly define **when snapshots emit, when results are considered on-time, how late events are accepted, and how sinks apply updates**. Those four decisions form a coherent contract across event-time processing, state retention, and downstream output.
