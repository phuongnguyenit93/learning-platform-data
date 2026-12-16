# Watermarks and Assumptions About Data Progress

In an event-processing pipeline, the order in which data arrives does not necessarily match the order in which events occurred. A transaction may occur at 10:00:02 yet arrive at the system at 10:00:08 due to slow networks, retries, or a congested partition. If the system only uses receipt time to close windows, time-based aggregations may diverge from business semantics.

A **watermark** is a signal of event-time progress. It informs downstream that the system believes data belonging to earlier timestamps has largely been received, so windows can be triggered, results emitted, and state cleaned up. Watermarks help process out-of-order data, yet they rely on assumptions about source latency and progress. They are not absolute proof that an older event will never appear.

This lesson belongs to the **Time and Windows** chapter of the **DATAFLOW_PROGRAMMING** module, focusing on event time, watermarks, late data, multiple partitions, time windows, and operating distributed pipelines.

## 1. Three Types of Time to Distinguish

An event can carry multiple timestamps:

| Time type | Meaning | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred per business domain or source timestamp | Transaction created at 10:00:02 |
| **Ingestion time** | When the system ingested the event into the pipeline | Broker receives record at 10:00:05 |
| **Processing time** | When an operator actually processes the record | Worker processes record at 10:00:08 |

The three milestones can differ:

```text
Event occurred:     10:00:02
Broker received:    10:00:05
Worker processed:   10:00:08
```

If the goal is to compute revenue per minute in which transactions occurred, use event time. If the goal is to measure service load by when machines processed work, processing time may be more suitable. Ingestion time is useful for observing platform intake latency.

Event-time timestamps need clear provenance. If taken from device or emitter clocks, clocks may drift; if reassigned at a gateway, the timestamp may reflect receipt time rather than business occurrence time. Clock synchronization reduces drift but does not eliminate network delays, retries, or late events.

## 2. Why Are Watermarks Needed?

Suppose you need to sum transactions in one-minute windows:

```text
Window: [10:00:00, 10:01:00)

Event A: eventTime 10:00:10, arrives 10:00:11
Event B: eventTime 10:00:50, arrives 10:00:52
Event C: eventTime 10:00:35, arrives 10:01:08
```

Event C occurred before the window ended yet arrived after Event B. Relying purely on arrival order could cause the system to emit the window result before receiving C. A watermark provides a rule for deciding when the pipeline can consider event time sufficiently advanced to trigger the window.

Without a watermark or appropriate window-closing policy, the system faces an undesirable choice:

- Wait indefinitely because an older event could always still arrive;
- Emit results too early with no way to handle late-arriving data.

Watermarks enable bounded decisions based on a configured and monitored progress assumption.

## 3. What Does a Watermark Represent?

A watermark is usually represented as an event-time point W. Under common stream processing framework semantics, when downstream receives watermark W, it considers event time to have reached W and **does not expect further events with timestamps less than or equal to W**. Windows whose end time has been passed by the watermark become eligible to trigger.

Example:

```text
Current watermark = 10:01:00

Window [10:00:00, 10:01:00) -> eligible to trigger
Window [10:01:00, 10:02:00) -> not yet eligible
```

A watermark is a signal about **event-time progress**, not the current time on the machine clock. A watermark of 10:01:00 does not mean the system clock is 10:01:00; it means the operator is permitted to advance processing for event times already passed under the watermark contract.

### A Watermark Is a Violable Assumption

If an event with timestamp 10:00:40 arrives after the watermark has passed 10:01:00, that event is a **late event** under the semantics above. This can happen due to:

- A slow partition or producer;
- Retries or replay of historical data;
- Network outage followed by catch-up transmission;
- An offline device syncing data later;
- Erroneous source timestamps or clock skew;
- A source experiencing latency beyond the configured bound.

Thus, a watermark does not guarantee old data will never arrive. It expresses the progress policy the system accepts to balance timely results against accommodating late data.

### Watermarks Are Typically Non-Decreasing

Within a stream, watermarks are usually monotonic: a new value is never smaller than the previous one. Once watermark 10:01:00 has been emitted, the system cannot step back to 10:00:30 to declare old windows still open under the same contract.

Late events can be handled by updating results, emitting adjusted outputs, or routing to a separate stream. Doing so does not mean moving the watermark backward.

Boundary details—such as exactly when a timestamp equal to the watermark is deemed late—can depend on the API and operator. When implementing, read the framework's window/trigger contract and test exact boundary values.

## 4. Generating Watermarks from a Lateness Bound

A common strategy is **bounded out-of-orderness**: assuming events may arrive out of order by at most an interval Δ.

Let:

- M: the maximum event-time timestamp observed so far;
- Δ: the maximum out-of-order lag the system chooses to allow;
- W: the generated watermark.

Simple estimate:

\[
W = M - \Delta
\]

For example, if the largest timestamp seen is 10:00:10 and 5 seconds of out-of-orderness is allowed:

\[
W = 10{:}00{:}10 - 5s = 10{:}00{:}05
\]

The system assumes subsequent incoming events will not carry timestamps earlier than 10:00:05. If a 10:00:03 event appears afterward, the assumption is violated and the event must follow the late-event policy.

### Why Use the Maximum Observed Timestamp?

If you used the timestamp of the most recently arrived event, a late older event would pull the watermark backward. Using the maximum observed value estimates progress monotonically. When emitting watermarks periodically, maintain:

\[
W_{\text{new}} = \max(W_{\text{previous}}, M-\Delta)
\]

This ensures the watermark does not decrease when data arrives out of order.

Because common semantics treat timestamps less than or equal to the watermark as already passed, some generators subtract an extra unit of time resolution (such as 1 ms) when deriving the watermark from M and Δ. This lets an event right at the out-of-order boundary be processed before the watermark passes it. Boundary handling varies across frameworks and timestamp resolutions; follow the runtime's conventions rather than mechanically adding an extra subtraction.

### Choosing Δ Is an Operational Decision

- Small Δ: watermarks advance quickly, results are emitted sooner, window state is held shorter; in exchange, more late events occur if sources actually lag.
- Large Δ: more time for late data to arrive, fewer late events; in exchange, windows close slower, state lives longer, and latency increases.

Do not pick Δ based solely on the single slowest event ever observed. Base it on actual latency distributions, business requirements, state capacity, and whether emitted results can be updated.

### Periodic vs. Punctuated Watermarks

Two common emission approaches:

| Emission mode | Mechanism | Considerations |
| --- | --- | --- |
| **Periodic** | Runtime or source emits watermarks on a time interval | Easy to implement; progress update delay is bounded by emission period |
| **Punctuated** | A special record or marker triggers a watermark | Can reflect source-provided progress signals; producer must emit markers per contract |

Periodic watermarks do not mean the watermark automatically advances by one second every second. If the source has no new data, a generator based on max observed timestamp may not advance. Advancing watermarks without data requires a dedicated source guarantee, heartbeats, or a justified idleness policy.

## 5. Watermark Calculation Example

Suppose a source receives events in the following arrival order, with Δ = 5 seconds:

| Arrival order | Event time | Max seen M | Estimated watermark M-Δ |
| ---: | --- | --- | --- |
| 1 | 10:00:10 | 10:00:10 | 10:00:05 |
| 2 | 10:00:14 | 10:00:14 | 10:00:09 |
| 3 | 10:00:12 | 10:00:14 | 10:00:09 |
| 4 | 10:00:20 | 10:00:20 | 10:00:15 |
| 5 | 10:00:08 | 10:00:20 | 10:00:15 |

At step 3, event time 10:00:12 arrives after 10:00:14 yet remains within the allowed out-of-order bound. At step 5, event time 10:00:08 arrives after the watermark has reached 10:00:15; this is a late event relative to the watermark.

Note: this table illustrates the formula. Actual generators typically emit watermarks periodically rather than immediately after every single event.

## 6. Watermarks Across Multiple Partitions

In distributed systems, data is often split across multiple partitions. Each partition may receive events at different rates and maintain its own watermark progress.

Suppose three partitions have watermarks:

| Partition | Watermark |
| --- | --- |
| P0 | 10:05:00 |
| P1 | 10:04:30 |
| P2 | 10:03:50 |

The downstream watermark is typically computed as the **minimum across active partitions**:

\[
W_{\text{downstream}} = \min(W_0,W_1,\ldots,W_n)
\]

In this example, the downstream watermark is 10:03:50. P2 is the slowest and therefore determines overall safe progress. Using the maximum watermark could cause downstream to close a window while another partition still holds events belonging to that window.

### Why Can One Slow Partition Stall the Entire Pipeline?

If P2 has no new data, its watermark can stall. Because downstream takes the minimum, faster partitions cannot advance the shared watermark on their own. This is intentional behavior to avoid declaring progress past an active input.

Some runtimes support **idle source/partition detection**. Once a partition is determined to be idle, the runtime temporarily excludes its watermark from the minimum calculation:

```text
Active partitions:
P0 = 10:05:00
P1 = 10:04:30
P2 = idle

Downstream watermark = min(P0, P1) = 10:04:30
```

Idleness must rely on timeouts/heartbeats or trustworthy source signals. Marking a partition idle too early can cause it to resume with event times older than the shared watermark; those events become late events. Not marking idle partitions can cause a genuinely quiet partition to hold back the watermark and window state indefinitely.

### When an Idle Partition Resumes

When an idle partition starts emitting again, a clear policy is needed:

- Continue under the current global watermark and treat older events as late events;
- Allow result updates within allowed lateness;
- Route overly late items to a side output or store them for reconciliation;
- Where possible, require the source to emit watermarks/heartbeats to rejoin under the progress contract.

Do not automatically roll back the shared watermark when the partition resumes, as downstream operators may have already closed windows and cleaned up state.

## 7. Watermarks When an Operator Has Multiple Inputs

An operator can receive data from multiple upstream inputs. For example, a join combines a transaction stream and an exchange-rate stream. Each input has its own watermark; the operator typically uses the smallest watermark among active inputs to determine how far shared event time has progressed.

```mermaid
flowchart LR
    A["Transaction stream<br/>W = 10:05"] --> J["Join operator"]
    B["Exchange-rate stream<br/>W = 10:02"] --> J
    J --> O["Output<br/>W <= 10:02"]
```

If the exchange-rate stream lags behind, the join must retain state longer to wait for rates matching older transactions. This is a consequence of preserving event-time join capability.

Some platforms offer **watermark alignment** to prevent one input from advancing too far ahead of another. Alignment can reduce state held on the fast branch, though it may throttle fast sources and affect throughput/latency. This is a runtime-dependent feature, not mandatory behavior in every dataflow model.

## 8. Watermarks and Time Windows

A window operator groups events along an event-time domain. With a one-minute tumbling window:

```text
[10:00:00, 10:01:00)
[10:01:00, 10:02:00)
[10:02:00, 10:03:00)
```

When the watermark reaches or passes a window's end time, the operator can trigger computation for that window. For example, watermark 10:01:00 enables triggering window `[10:00:00, 10:01:00)` under standard windowing rules.

A watermark does not compute sums or pick window types by itself. It provides the progress signal so triggers/window operators know when to proceed.

### Tumbling, Sliding, and Session Windows

| Window type | Grouping rule | Role of watermark |
| --- | --- | --- |
| **Tumbling** | Fixed, non-overlapping windows | Triggers each window as the watermark passes its end time |
| **Sliding** | Windows that may overlap | One event can belong to multiple windows; watermark triggers each respective window |
| **Session** | Groups activity separated by no more than a gap | Watermark helps determine when a session can close if no extending event arrives |

With session windows, a late-arriving event may bridge two earlier sessions. The runtime must merge state or emit revised results according to the session operator's contract.

## 9. Late Events and Allowed Lateness

When an event arrives after a window's watermark, the operator can:

1. **Drop:** discard the late event and record a metric.
2. **Side output:** route it to a separate stream for handling or auditing.
3. **Update result:** retain state for an allowed lateness period and emit updated results upon late events.
4. **Reconciliation:** store late data to run separate reconciliation calculations.

**Allowed lateness** is the additional event-time interval during which a window operator retains state after the watermark has passed the end time. Example:

```text
Window:           [10:00:00, 10:01:00)
Watermark:        10:01:00
Allowed lateness: 2 minutes
Cleanup point:    approximately 10:03:00
```

An event timestamped inside the 10:00 window that arrives within allowed lateness can update the result, depending on the framework's trigger and API. Once state is cleaned up, events arriving later usually cannot update that window and must be dropped or routed to a separate handling path.

Exact cleanup timing, boundary comparison conditions, and how updated results are re-emitted depend on the window operator/runtime. Test events arriving right before, right at, and right after the allowed lateness boundary.

### Result Updates Need Clear Semantics

If a window already emitted a sum of 100 and a late event brings the sum to 120, downstream needs to know whether 120 is:

- A replacement value for the prior result;
- A delta of +20;
- A new revision with a higher version;
- Or an independent adjustment record.

Without versions or update keys, a sink might add both 100 and 120 to get 220. Therefore, late updates must be paired with an appropriate output contract and idempotency.

## 10. Writing a Simple Watermark Generator in Java

The snippet below illustrates a bounded out-of-orderness strategy. It tracks the maximum observed timestamp and computes the watermark when invoked periodically. This is standalone illustrative logic, not a specific framework API.

```java
import java.util.OptionalLong;

public final class BoundedOutOfOrdernessWatermark {
    private final long maxOutOfOrdernessMillis;
    private long maxObservedTimestamp = Long.MIN_VALUE;
    private long lastEmittedWatermark = Long.MIN_VALUE;

    public BoundedOutOfOrdernessWatermark(long maxOutOfOrdernessMillis) {
        if (maxOutOfOrdernessMillis < 0) {
            throw new IllegalArgumentException("Bound must be non-negative");
        }
        this.maxOutOfOrdernessMillis = maxOutOfOrdernessMillis;
    }

    public void onEvent(long eventTimestampMillis) {
        maxObservedTimestamp = Math.max(
            maxObservedTimestamp, eventTimestampMillis
        );
    }

    // Call periodically from the source/runtime.
    public OptionalLong onPeriodicEmit() {
        if (maxObservedTimestamp == Long.MIN_VALUE) {
            return OptionalLong.empty();
        }

        long candidate =
            maxObservedTimestamp - maxOutOfOrdernessMillis;
        lastEmittedWatermark = Math.max(
            lastEmittedWatermark, candidate
        );
        return OptionalLong.of(lastEmittedWatermark);
    }

    // Use only when a bounded input has truly reached end-of-input.
    public long onEndOfInput() {
        lastEmittedWatermark = Long.MAX_VALUE;
        return lastEmittedWatermark;
    }
}
```

Example with a 5,000 ms bound:

```java
var generator = new BoundedOutOfOrdernessWatermark(5_000);

generator.onEvent(10_000); // event time 10 seconds
System.out.println(generator.onPeriodicEmit().orElseThrow()); // 5_000

generator.onEvent(14_000); // event time 14 seconds
System.out.println(generator.onPeriodicEmit().orElseThrow()); // 9_000

generator.onEvent(12_000); // arrives out of order
System.out.println(generator.onPeriodicEmit().orElseThrow()); // 9_000
```

The watermark does not decrease when event time 12,000 arrives after 14,000. In production code, handle timestamp subtraction safely to prevent numeric boundary overflow, validate anomalous timestamps, and enforce consistent time units.

Never call `onEndOfInput()` simply because a source temporarily has no data. `Long.MAX_VALUE` is only appropriate when a finite source has genuinely ended and will emit no more events. On an unbounded stream, such a final watermark closes all windows and turns all subsequent data into late events.

## 11. Watermarks When Combining Multiple Partitions

A downstream operator can only advance its combined watermark according to the progress of active inputs. Pseudocode:

```java
record PartitionProgress(long watermark, boolean idle) {}

static long combinedWatermark(
    java.util.List<PartitionProgress> partitions,
    long previousWatermark
) {
    return partitions.stream()
        .filter(partition -> !partition.idle())
        .mapToLong(PartitionProgress::watermark)
        .min()
        .stream()
        .map(value -> Math.max(previousWatermark, value))
        .findFirst()
        .orElse(previousWatermark);
}
```

This illustrative function takes the minimum across active partitions and never lets the watermark move backward. If no partition is active, it preserves the previous watermark rather than advancing it artificially. Real runtimes may represent idle/no-active-input states through dedicated APIs.

If an idle partition resumes with a watermark lower than what downstream has already emitted, downstream does not move backward. Older events from that partition must follow the late-event policy.

## 12. Assumptions Required for Reliable Watermarks

Watermarks are only useful if the assumptions producing them match the data source:

| Assumption | What happens if violated? | Control |
| --- | --- | --- |
| Event-time timestamps reflect business time | Events placed into wrong windows | Verify timestamp provenance, timezone, and clock skew |
| Out-of-order bound covers typical latency | Many late events | Measure lateness distribution, tune bound |
| Timestamps do not jump far into the future | Watermark jumps suddenly; normal data becomes late | Validate timestamps, bound future skew, quarantine outliers |
| Partitions advance watermarks reliably | One partition stalls the shared watermark | Heartbeats, idleness detection, partition monitoring |
| Joined inputs have compatible progress | Join holds state long or emits prematurely | Min watermark, alignment when appropriate |
| Checkpoints restore both state and progress | Restarts can close windows wrongly or duplicate work | Consistently checkpoint source offsets, operator state, and watermark progress |
| Late-event policy fits business requirements | Data loss or invalid updates at sink | Allowed lateness, side output, revision/idempotency |

### Future Timestamps Can Cause Watermark Jumps

Because generators typically track the maximum observed timestamp, a single corrupted record with a future timestamp can push the watermark far ahead. Subsequent valid events may then be treated as late en masse.

Validate timestamps against reasonable bounds relative to ingestion time or source metadata. However, do not silently replace event time with processing time when the business requires event time; quarantine, flag, or apply auditable timestamp correction rules instead.

### Watermarks and System Clocks

Watermarks rely on data event times and progress policies. They do not require every worker to have identical wall-clock time. Nevertheless, if event timestamps come from multiple device clocks, clock skew among devices can increase lateness and produce erratic watermarks.

Synchronize source clocks when possible, specify timezone/timestamp units clearly, and monitor the offset between event time and ingestion/processing time.

## 13. Observing and Tuning Watermarks in Production

Key metrics:

- Current watermark per source, partition, and operator;
- Gap between watermark and maximum observed event timestamp;
- Lateness distribution: how late event time arrives relative to processing/ingestion time;
- Counts of late events, dropped events, and side-output events;
- Idle partition count, idle duration, and partition resume times;
- Number of open windows, keyed/window state size, and cleanup rate;
- Window trigger duration and result emission latency;
- Checkpoint duration, restore progress, and watermark after recovery.

Tuning process:

1. Measure lateness per source/partition rather than only taking a system-wide average.
2. Choose the out-of-order bound based on percentiles and business needs; handle the distribution tail via a late-event policy.
3. Set the watermark emission interval to balance desired latency and overhead.
4. Check whether idle partitions are stalling the watermark.
5. Observe state/window retention when increasing the bound or allowed lateness.
6. Verify late updates at the sink are idempotent and have clear revision semantics.
7. Test restarts, replays, partition recovery, and anomalous timestamps.

Increasing both the out-of-order bound and allowed lateness simultaneously can make state persist significantly longer. Account for key count, window count, state size, and checkpoint cost.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating watermark as current wall clock | Closing windows against the wrong time reference | Use watermark as an event-time progress signal |
| Treating watermark as an absolute guarantee of no older events | Dropping or mishandling late events | Treat watermark as an assumption; add a late-event policy |
| Using processing time instead of event time for business logic | Events grouped by receipt time | Pick timestamps according to business meaning |
| Setting out-of-order bound too small | Late events spike and results are incomplete | Measure actual lateness and tune the bound |
| Setting bound too large | Windows close slowly; state grows | Balance latency against late-event rate |
| Taking max watermark across multiple partitions | Closing windows before slow partitions send data | Use min watermark across active inputs |
| Ignoring idle partitions | Shared watermark held indefinitely | Idleness detection with timeout/heartbeat |
| Marking idle too early | Resuming partition produces many late events | Pick an appropriate idle timeout and monitor resumes |
| Trusting future timestamps without validation | Watermark jumps forward | Validate, bound skew, and quarantine |
| Late updates without revision/idempotency | Sink double-counts results | Define replace/delta/version semantics and idempotency |
| Emitting final watermark on an unbounded stream | All subsequent events become late | Emit end-of-input watermark only when a bounded source truly ends |

## 15. Self-Check Exercises

**Question 1.** An event occurs at 10:00:10 yet a worker processes it at 10:00:18. If computing revenue by the minute the transaction occurred, which time basis should be used?

*Answer:* Event time 10:00:10. Processing time reflects when the worker processed the event and may place the transaction into the wrong business window.

**Question 2.** The maximum observed event timestamp is 12:00:20, and the out-of-order bound is 8 seconds. What is the estimated watermark?

*Answer:* 12:00:12, by the formula W = M - Δ.

**Question 3.** Three active partitions have watermarks 12:05, 12:03, and 12:04. What is the downstream watermark typically?

*Answer:* 12:03, because downstream takes the minimum of active inputs.

**Question 4.** One partition stays silent for a long time and stalls the shared watermark. Should it be excluded automatically right away?

*Answer:* It should not be excluded immediately. An idleness policy based on an appropriate timeout/heartbeat is needed. When the partition resumes with older events, they must follow the late-event policy.

**Question 5.** The watermark has passed a window's end time, and an event belonging to that window arrives afterward. What can be done?

*Answer:* Drop, side output, update within allowed lateness, or run separate reconciliation, depending on the business contract and framework.

**Question 6.** Why shouldn't you emit watermark `Long.MAX_VALUE` when a source merely has no data temporarily?

*Answer:* That mark signals that all event time has ended. If the source keeps emitting, subsequent events will be treated as late. Use it only when a bounded source actually ends.

## Key Takeaways

**A watermark represents the event-time progress a pipeline believes it has reached**, based on assumptions about arrival order and source latency. It helps window/join operators decide when to trigger and clean up state. For out-of-order data, watermarks are typically estimated from the max observed timestamp minus an out-of-order bound; across multiple partitions or inputs, downstream typically takes the minimum watermark among active inputs.

Watermarks do not eliminate late events and are not wall-clock clocks. Choose bounds from real data, handle idle partitions, specify allowed lateness/side outputs, validate anomalous timestamps, and ensure sinks understand updated results. When progress assumptions are clearly measured and operated, a pipeline can emit timely results while keeping state and late data under control.
