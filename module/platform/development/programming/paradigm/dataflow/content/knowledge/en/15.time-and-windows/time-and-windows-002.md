# Timestamps and Out-of-Order Data

## 1. Why Does Data Arrive Out of Order?

In **DATAFLOW_PROGRAMMING**, the order in which events are received by the system does not necessarily match the order in which they actually occurred. Slow networks, retries, delayed batches, partitions processing at different speeds, and clock skew across machines can all cause an older event to arrive after a newer event.

For example, a device sends E1 at 10:00:01, E2 at 10:00:03, and E3 at 10:00:02. The broker may receive them in the order E1, E2, E3. If the pipeline only relies on arrival order, time-based computations or windowed event correlations may produce incorrect results.

To handle this problem, the system must define what timestamps mean, which time basis to use for analysis, and how long to wait before treating a time interval as reasonably complete. A watermark represents event-time progress; allowed lateness specifies how long the system continues accepting result updates after a window has become due.

## 2. Three Common Types of Time

| Time notion | Meaning | Example |
|---|---|---|
| **Event time** | When the event actually occurred according to the source or business domain | Sensor measures temperature at 10:00:01 |
| **Ingestion time** | When the system ingests the event at a defined boundary | Broker records the message at 10:00:02 |
| **Processing time** | When an operator actually processes the event | Worker starts processing at 10:00:05 |

Event time is suitable when results must reflect when things happened. Ingestion time is suitable for measuring latency from the source to the system. Processing time is suitable for operational timeouts and measuring processing duration. An order created at 09:59:59 that reaches the broker at 10:00:07 falls into different hours depending on which time basis is chosen.

To measure the duration of an operation within the same Java process, use a monotonic clock such as `System.nanoTime()`. To store historical points in time or exchange timestamps across systems, use a UTC timestamp such as `Instant`. Never compare `System.nanoTime()` across two machines as a global timestamp.

## 3. Normalizing Timestamps

Prefer ISO-8601 with a `Z` suffix or an explicit offset. `LocalDateTime` in Java carries no timezone and is therefore insufficient to identify an absolute instant without additional context. Always specify whether units are seconds, milliseconds, microseconds, or nanoseconds; confusing epoch seconds with epoch milliseconds causes massive time shifts.

Device clocks can run fast or slow due to misconfiguration, lost NTP sync, long device sleep, or resets. A timestamp too far in the future can push the watermark ahead prematurely and cause many valid events to be treated as late. Validate timestamps against ingestion time, monitor clock skew per source, record source ID and sequence number, and route invalid timestamps to a quarantine branch. If timestamps must be adjusted, store the original value, normalized value, and adjustment reason.

## 4. Out-of-Order Events

An out-of-order event is one that arrives later yet carries an earlier event time than an event already observed within the same processing scope. Causes include unstable networks, retries, producer batching, partitions advancing at different rates, devices resending stored data, and clock skew.

An arrival sequence of E1, E3, E2 may correspond to event times E1=10:00:01, E2=10:00:02, E3=10:00:03. If downstream requires chronological order, the pipeline must buffer or sort within a bounded scope. You cannot always wait until you are certain no older event remains if the source is an unbounded stream.

In distributed systems, many problems only require ordering per `deviceId`, `accountId`, or partition rather than a single global order. If timestamps collide, the tuple `(eventTime, sourceId, sequenceNumber)` can serve as a stable tie-breaker; this does not prove actual physical causality between two events.

## 5. Bounded Out-of-Orderness and Watermarks

Bounded out-of-orderness assumes data typically arrives late or reordered within a bound. If the largest event time seen is 10:00:20 and the bound is 5 seconds, a heuristic watermark is 10:00:15.

A watermark is an event-time progress marker that the runtime uses to decide how far back it can emit results for older time intervals. It is not the timestamp of the next event, not the current wall-clock time of the processing machine, and not an absolute proof that no older event remains.

For a single source, you can compute:

\[
W_t=maxObservedEventTime_t-\Delta
\]

and ensure the watermark is monotonically non-decreasing:

\[
W_{t+1}=max(W_t,maxObservedEventTime_{t+1}-\Delta).
\]

If a source stops emitting, max event time stops increasing and the watermark may stall. The runtime can mark the partition idle or advance the watermark via processing time, though when the partition resumes with older events, those events may be classified as late.

With multiple partitions, the combined watermark is typically the minimum across active partitions:

\[
W_{global}=min(W_1,W_2,\ldots,W_n).
\]

The slowest partition can hold back the global watermark. Excluding an idle partition lets progress continue, but increases the chance that older events from that partition arrive after the new watermark.

## 6. Allowed Lateness and Late-Event Policies

Allowed lateness defines how long the system continues retaining state and accepting late events after a window has reached its result-emission deadline. For example, window `[10:00,10:05)` emitted a result once the watermark passed 10:05; an event at 10:04:30 arriving at 10:06 can update the result if allowed lateness is still active.

| Policy | Behavior |
|---|---|
| Drop | Discard the late event |
| Side output / dead-letter | Route the late event to a separate stream for auditing or backfill |
| Update / retraction | Update the previously emitted window result if the sink supports it |
| Recompute | Recompute the affected window or partition |
| Accept within lateness | Retain state for an extra duration to accept late events |

Allowed lateness is not the same as a reorder buffer. A reorder buffer holds events before emitting them in order; allowed lateness governs accepting data after a window has become due. An append-only sink needs a version/key or a correction event so consumers understand updated results.

## 7. Windows and Event Time

| Window type | Grouping rule | Impact of late-arriving events |
|---|---|---|
| Tumbling | Fixed, non-overlapping intervals | Can update an old window if state is still retained |
| Sliding | Sliding intervals that may overlap | One event can affect multiple windows |
| Session | Groups activity separated by inactivity gaps | A late event can bridge two sessions or extend an existing session |

With a 5-minute window using half-open intervals, event time 10:04:59 belongs to `[10:00,10:05)`, while 10:05:00 belongs to `[10:05,10:10)`. Boundary rules must be defined consistently. With a 5-minute session gap, a late event at 10:04 can merge events at 10:00 and 10:09 into a single session depending on runtime semantics.

## 8. Reorder Buffer

If downstream needs to receive events in event-time order, a priority queue ordered by timestamp can be used. As the watermark advances, emit events whose timestamp does not exceed the watermark. A reorder buffer introduces intentional waiting; it cannot guarantee perfect ordering on an unbounded stream without a latency bound or an end-of-input signal.

### 8.1. Java 17: Watermark-Based Reorder Buffer

The following example assumes a single source with a fixed out-of-orderness bound. Events are ordered by event time, source ID, and sequence to establish a stable order when timestamps collide.

```java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;
import java.util.function.Consumer;

public final class EventTimeReorderBuffer {
    public record Event(long eventTimeMillis, String sourceId,
                        long sequence, String payload) {}

    private static final Comparator<Event> ORDER =
            Comparator.comparingLong(Event::eventTimeMillis)
                    .thenComparing(Event::sourceId)
                    .thenComparingLong(Event::sequence);

    private final long allowedOutOfOrdernessMillis;
    private final Queue<Event> pending = new PriorityQueue<>(ORDER);
    private final Consumer<Event> onTime;
    private final Consumer<Event> onLate;
    private long maxSeenEventTime = Long.MIN_VALUE;
    private long watermark = Long.MIN_VALUE;

    public EventTimeReorderBuffer(long allowedOutOfOrdernessMillis,
            Consumer<Event> onTime, Consumer<Event> onLate) {
        if (allowedOutOfOrdernessMillis < 0) {
            throw new IllegalArgumentException("lateness must be non-negative");
        }
        this.allowedOutOfOrdernessMillis = allowedOutOfOrdernessMillis;
        this.onTime = onTime;
        this.onLate = onLate;
    }

    public void onEvent(Event event) {
        // Example policy: timestamp <= watermark is treated as late.
        if (event.eventTimeMillis() <= watermark) {
            onLate.accept(event);
            return;
        }
        pending.add(event);
        maxSeenEventTime = Math.max(maxSeenEventTime, event.eventTimeMillis());
        long candidate = maxSeenEventTime - allowedOutOfOrdernessMillis;
        watermark = Math.max(watermark, candidate);
        emitThroughWatermark();
    }

    private void emitThroughWatermark() {
        while (!pending.isEmpty()
                && pending.peek().eventTimeMillis() <= watermark) {
            onTime.accept(pending.remove());
        }
    }

    public void onComplete() {
        while (!pending.isEmpty()) {
            onTime.accept(pending.remove());
        }
        watermark = Long.MAX_VALUE;
    }

    public long currentWatermark() {
        return watermark;
    }
}
```

Usage example:

```java
public class ReorderBufferDemo {
    public static void main(String[] args) {
        var buffer = new EventTimeReorderBuffer(
                3_000,
                event -> System.out.println("ON_TIME " + event),
                event -> System.out.println("LATE " + event));

        buffer.onEvent(new EventTimeReorderBuffer.Event(
                10_000, "sensor-A", 1, "first"));
        buffer.onEvent(new EventTimeReorderBuffer.Event(
                8_000, "sensor-A", 2, "arrived within bound"));
        buffer.onEvent(new EventTimeReorderBuffer.Event(
                13_000, "sensor-A", 3, "advance watermark"));
        buffer.onEvent(new EventTimeReorderBuffer.Event(
                9_000, "sensor-A", 4, "older than watermark"));
        buffer.onComplete();
    }
}
```

Save both classes as `EventTimeReorderBuffer.java` and `ReorderBufferDemo.java` in the same package, then compile with JDK 17:

```bash
javac EventTimeReorderBuffer.java ReorderBufferDemo.java
java ReorderBufferDemo
```

With an `allowedOutOfOrderness` of 3,000 ms, the 10,000 ms event produces a watermark of 7,000 ms so it is not emitted yet. The 8,000 ms event is buffered. When the 13,000 ms event arrives, the watermark advances to 10,000 ms and the two events at 8,000 and 10,000 ms are emitted in order. The 9,000 ms event arrives after the 10,000 ms watermark and is routed to `onLate`. When the source finishes, `onComplete` flushes the remaining 13,000 ms event.

This is an illustrative single-source reorder buffer, not a production watermark generator. If the source stops emitting, the watermark does not advance on its own; buffered events may remain in the queue until a new event or end-of-input arrives. Production systems require periodic watermarks/idle policies, bounded buffer capacity, callback error handling, and multi-partition management. The `<= watermark` rule is a choice of this example; other runtimes may define late-event boundaries differently.

## 9. Multiple Sources and Combined Watermarks

An operator can receive events from multiple partitions. If a single global `maxSeen` were used, a fast partition could push the watermark far ahead of a slow partition, causing valid data from the slow partition to be marked late.

| Partition | Max event time | Local watermark with 5s lag |
|---|---|---|
| P1 | 10:10 | 10:05 |
| P2 | 10:04 | 09:59 |
| P3 | 10:08 | 10:03 |

If all three partitions are active, the combined watermark is typically 09:59. If P2 goes idle and is excluded from the calculation, the watermark can advance to 10:03. When P2 resumes, events older than the global watermark must go through the late-event policy. Idle is not end-of-input.

Combined watermarks assume timestamps across sources share the same standard and are sufficiently trustworthy. If P1's clock is 2 minutes fast while P2 is accurate, P1's watermark can advance too early. Check for clock skew and bound future event times.

## 10. Event-Time Joins

When joining two streams, a key condition is often not enough; the system also needs a time condition. For example, joining `OrderCreated` and `PaymentReceived` when they share `orderId` and payment occurs within 30 minutes after order creation:

\[
match(o,p)\iff o.orderId=p.orderId
\land 0\le p.eventTime-o.eventTime\le30\text{ minutes}.
\]

If payment arrives late in processing time but its event time is still within the valid range, it can be matched provided the order's state is still retained. If state has already been evicted after the watermark/TTL, the payment may become unmatched or late.

A join must retain one or both sides while waiting for counterparts. Once the watermark passes the match horizon, the runtime can finalize unmatched records and clean up state. A processing-time TTL may delete state prematurely when a source is slow; state retention should be tied to event time, watermarks, and lateness policies when the business requires event-time guarantees.

## 11. Common Limitations and Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Unintentionally using processing time instead of event time | Events assigned to the wrong business day/hour | Choose explicit time semantics |
| Timestamps missing timezone | Sources skew by multiple hours | Use UTC or explicit offsets |
| Confusing seconds with milliseconds | Windows and watermarks break severely | Normalize units at the ingest boundary |
| Treating watermarks as an absolute guarantee | Valid late-arriving events get dropped | Define lateness policies and corrections |
| Using a global max timestamp across partitions | Slow partitions get marked late en masse | Compute per-partition watermarks, then combine |
| Ignoring idle partitions | Watermark stalls and state is never cleaned | Controlled idle detection |
| Watermark jumping due to erroneous future timestamps | Windows close prematurely | Validate timestamps and clock skew |
| Unbounded reorder buffer | Memory grows when event time stops advancing | Capacity limits, timeouts, spill, and late policies |
| Sorting only by timestamp | Unstable order when timestamps collide | Tie-break by source/sequence |
| Cleaning up state too early | Valid late-arriving events fail to join | Align TTL with watermark and allowed lateness |

There is no way to guarantee perfect sorting on an unbounded stream with finite memory if sources can emit arbitrarily old events in the future. To bound waiting, a system must rely on lateness assumptions, end-of-input signals, or policies accepting provisional results.

## 12. Testing and Observability

An event-time test suite should cover:

1. In-order: events arrive in event-time order; results and watermark advance properly.
2. Out-of-order within bound: older events arrive before the watermark passes their timestamp; events are sorted properly.
3. Late beyond bound: events arrive after the watermark; routed properly per side-output/drop/update policy.
4. Colliding timestamps: tie-breaker yields deterministic ordering.
5. Anomalous future timestamps: do not push the watermark beyond allowed bounds.
6. Clock skew: one fast/slow partition clock does not corrupt the entire computation.
7. Idle partition: watermark follows the idle policy; when the partition resumes, late events are managed.
8. End-of-input: reorder buffer flushes remaining buffered data.
9. Window correction: late events within allowed lateness update results accurately.
10. Late past allowed lateness: dropped or routed to side output per contract.
11. Joins: events arriving skewed across both sides still match within the time range.
12. Restart/replay: watermarks, offsets, and state restore consistently from checkpoints.

Useful metrics:

| Metric | Meaning |
|---|---|
| `current_watermark` | Current event-time mark of the operator |
| `watermark_lag` | Difference between latest observed event time and watermark |
| `event_time_lag` | Difference between processing/ingestion time and event time |
| `late_event_count` | Number of events classified as late |
| `late_event_age` | How late events arrive relative to watermark/window |
| `reorder_buffer_depth` | Number of events waiting to be emitted in order |
| `oldest_buffered_event_age` | Age of the oldest buffered event waiting |
| `partition_watermark` | Progress of each partition |
| `idle_partition_count` | Number of partitions currently marked idle |
| `window_state_size` | State retained for open windows |

Monitoring only the late-event count is insufficient. Break it down by source/partition/device to pinpoint sources with clock skew or slow networks, and monitor watermark lag to detect operators unable to close windows.

## 13. Self-Practice Exercises

**Exercise 1 — Distinguishing Time Notions.** A device generates an event at 10:00:00, the gateway receives it at 10:00:03, and a worker processes it at 10:00:08. Identify event time, ingestion time, and processing time. If counting measurements by the minute they occurred on the device, which timestamp should be used?

**Exercise 2 — Computing Watermarks.** The out-of-orderness bound is 4 seconds. The observed max event times are 10:00:10, 10:00:15, 10:00:13, and 10:00:20 respectively. Compute the monotonic watermark after each update.

**Exercise 3 — Classifying Late Events.** The current watermark is 10:00:16. An event with timestamp 10:00:14 arrives. Under the example policy treating `eventTime <= watermark` as late, where does this event go? If the window's allowed lateness is still active, what can the system do?

**Exercise 4 — Multi-Partition Watermarks.** Three partitions have watermarks 10:10, 10:04, and 10:08 respectively. If all three are active, what is the combined watermark? If the second partition is marked idle and excluded, to what mark can the watermark advance?

**Exercise 5 — Full Buffer.** Events arrive at 2,000 records/second, while the consumer emits in order at 1,500 records/second. The reorder buffer has capacity 10,000 and starts empty. At constant rates, roughly how long until the buffer fills? Name at least two mitigation approaches.

**Exercise 6 — Watermarks and EOF.** A partition emits no events for 10 minutes but has not sent end-of-input. Can you conclude the partition is finished? How can the watermark be affected?

**Exercise 7 — Windows and Late Events.** Window `[10:00,10:05)` emitted its result when the watermark passed 10:05. An event at 10:04:30 arrives 30 seconds later. Explain the role of allowed lateness and one way to emit a correction.

### Suggested Answers

- **Exercise 1:** Event time 10:00:00, ingestion time 10:00:03, processing time 10:00:08. Counting measurements by device occurrence time should use event time.
- **Exercise 2:** Watermark is `maxSeen` minus 4 seconds and never decreases: 10:00:06, 10:00:11, still 10:00:11, then 10:00:16.
- **Exercise 3:** Event 10:00:14 is older than watermark 10:00:16, so it is classified as late under the example policy. If the window is still within allowed lateness, the aggregate can be updated and a new correction/version emitted.
- **Exercise 4:** With all three active, the combined watermark is `min = 10:04`. If the second partition is marked idle, the min of the two remaining active partitions is 10:08.
- **Exercise 5:** Net surplus is 500 records/second; the buffer fills in 10,000 / 500 = 20 seconds. You can scale consumer capacity, throttle the source, spill, bound lateness, or route overly late events to a side output; larger capacity only delays when it fills.
- **Exercise 6:** No. Silence only indicates the partition may be idle. The combined watermark can stall if the partition is still treated as active; heartbeats or policy-based idle detection can be used.
- **Exercise 7:** If allowed lateness is still active, retain window state and update the result. The sink can receive a correction with the same window key and a new version, or a retract/update event. Past allowed lateness, the event follows the side-output/drop policy.

## 14. Summary

Timestamps identify when an event belongs; event time, ingestion time, and processing time answer different questions. Because of networks, retries, partitions, and clock skew, arrival order does not necessarily match event-time order. Watermarks help the runtime estimate event-time progress, bounded out-of-orderness defines the waiting horizon for sorting, and allowed lateness specifies how long events continue to be accepted after a window has become due.

In **DATAFLOW_PROGRAMMING**, normalize timestamps and timezones at the source boundary, define the required ordering scope, monitor per-partition watermarks, and establish clear late-event policies. Reorder buffers must be bounded; windows and joins must retain state long enough for valid data without growing unbounded. A watermark is neither EOF nor an absolute guarantee that no older events remain. To complete processing properly, the system must explicitly document lateness assumptions, result revision behavior, and handling for data arriving past the bound.
