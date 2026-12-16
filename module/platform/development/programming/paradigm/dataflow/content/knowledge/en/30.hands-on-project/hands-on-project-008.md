# Keyed Counting with Windows and Out-of-Order Data

In this project, we build a pipeline that counts page views keyed by campaign in one-minute time windows. Events may arrive late or out of order relative to their occurrence timestamp; the pipeline must still assign events to the proper event-time window, update results when late events arrive within the allowed limit, and finalize results once the watermark passes the final deadline.

This is a hands-on exercise in the **Hands-on Projects** chapter of the **DATAFLOW_PROGRAMMING** module. The exercise connects dataflow graphs, key-based state, windowing, event time, watermarks, late events, idempotency, state cleanup, and output corrections into a Java 17 program testable with a deterministic timeline.

We use a small, framework-independent implementation to make semantics clear. In production, this same contract can be implemented with a stream processor having keyed state/checkpoints or with Reactive Streams operators backed by a dedicated state store. A bare Publisher does not inherently provide event-time windows, watermarks, or durable recovery.

## 1. Objectives and Deliverables

After completing this project, you can:

- Define event-time tumbling windows using half-open intervals [start, end);
- Count events per key and window;
- Distinguish event time from processing time;
- Generate watermarks from an allowed out-of-order bound;
- Combine watermarks across multiple source partitions;
- Handle events arriving after a window has fired but before allowed lateness expires;
- Emit revisioned corrections and a final result;
- Deduplicate by event ID within a retention horizon;
- Reclaim window state and dedup state at the right time;
- Write reproducible tests for out-of-order, late, too-late, duplicate, and watermark scenarios.

<badge>Deliverable</badge>

A Java 17 EventTimeWindowCounter, timeline-based tests, expected output tables, and a checklist for migrating the in-memory implementation to a pipeline with checkpoints and a durable sink.

## 2. Business Problem

A website runs multiple campaigns. Each time a user views a page, the source emits an event:

```json
{
  "eventId": "evt-1001",
  "campaignId": "summer-sale",
  "eventTime": "2026-12-06T10:00:12Z"
}
```

A dashboard needs view counts per campaign for every minute. The source may deliver events delayed due to networking, batching, retries, or partitions running at different speeds. For example, an event occurring at 10:00:12 may arrive after an event occurring at 10:00:45.

Count in this project is the number of unique PageView events by eventId, not unique users. If unique users are required, state must store userId sets or an approximate distinct structure like HyperLogLog per window; that is a different problem regarding memory and accuracy.

If processing time is used to assign windows, delayed events get counted in the minute they arrive rather than the minute they occurred. Therefore the problem uses event time.

### Business Requirements

1. Every valid event is counted in its correct campaign and event-time window.
2. Windows are one minute long, aligned to the UTC epoch.
3. Out-of-order events are still accepted if the window has not passed its acceptance deadline.
4. After initial emission, late events within allowed lateness recalculate the count and emit a correction.
5. When the watermark passes cleanup time, the result is marked final and state is removed.
6. Duplicate eventIds must not increment the count a second time within the deduplication horizon.
7. Too-late events are routed to quarantine/metrics rather than silently added to a finalized window.

In this project, eventId is globally unique across the source within the deduplication horizon. If it is only unique per producer, combine producerId into the dedup key.

## 3. Locking Down Semantics Before Writing Code

To avoid interpreting watermarks differently, the project defines an explicit contract:

| Concept | Project contract |
| --- | --- |
| Window | Half-open interval [start, end), start epoch-aligned |
| Event time | Occurrence timestamp inside payload |
| Watermark W | System expects no more events with eventTime < W |
| Window firing | Emit initial result when W >= end |
| Allowed lateness L | Retain state for L after end |
| Cleanup | Mark final and delete state when W >= end + L |
| Late update | Event for an already-fired window while W < end + L |
| Too late | Event for a window where W >= end + L |
| Duplicate | Event ID already accepted within the retention horizon |

This is the exercise's convention. Some frameworks represent windows using maxTimestamp = end - 1 millisecond and trigger when the watermark reaches maxTimestamp; when implementing on a specific framework, map boundaries to that framework's API.

### Why Use [start, end)?

Two consecutive windows do not overlap:

- First window: [10:00:00, 10:01:00)
- Second window: [10:01:00, 10:02:00)

An event at exactly 10:01:00 belongs to the second window. No event is ever counted in both windows.

## 4. Distinguishing Event Time and Processing Time

| Time type | Source | Used for |
| --- | --- | --- |
| Event time | Timestamp inside event | Assigning windows by business occurrence time |
| Ingestion time | Time source/collector received event | Measuring lag from producer to system |
| Processing time | Worker clock during processing | Timeouts, operations, and scheduling |

Example:

| Event | Event time | Processing time |
| --- | --- | --- |
| E1 | 10:00:12 | 10:00:13 |
| E2 | 10:00:45 | 10:00:46 |
| E3 | 10:00:20 | 10:01:05 |

E3 arrives after E2 yet still belongs to window 10:00–10:01. If windows were assigned by processing time, E3 would be miscounted into minute 10:01.

Do not trust client timestamps blindly. Validate timezones, clock skew, anomalous future timestamps, and timestamp origin. If producer clocks are wrong, event-time windows will be wrong too.

The implementation converts Instant to epoch milliseconds, so sub-millisecond precision timestamps are truncated when computing windows. If business rules require microsecond/nanosecond precision, use the corresponding time unit consistently across window arithmetic and storage.

## 5. Dataflow Graph Design

```mermaid
flowchart LR
    S["Event source"] --> V["Validate schema"]
    V --> D["Deduplicate eventId"]
    D --> K["Key by campaignId"]
    K --> A["Keyed window state / count"]
    S -. "event-time progress" .-> T["Watermark / timers"]
    T --> A
    A --> O["Revisioned output"]
    O --> DB["Upsert sink"]
    D -. "invalid / too-late" .-> DLQ["Quarantine"]
    D -. "duplicate" .-> M["Duplicate metric"]
```

Each stage has one responsibility:

- Validate: check eventId, campaignId, and eventTime;
- Deduplicate: block duplicate deliveries within the chosen horizon;
- Key/window: define state key as campaignId + window start;
- Count state: update counter;
- Watermark/timer: emit provisional results, corrections, and final results;
- Sink: write results by revision so out-of-order updates do not overwrite newer data.

In the small implementation, stages are grouped into one class for easy execution. In a distributed runtime, each stage can be a separate operator.

When distributed, two different state keys apply: deduplication partitions by eventId, while aggregation partitions by campaignId + window. The graph may need repartitioning/shuffling between the two operators; do not assume one partitioning strategy is optimal for both.

## 6. Event and Output Models

Input record:

```java
public record PageView(
    String eventId,
    String campaignId,
    Instant eventTime
) {}
```

State key:

```text
(campaignId, windowStart, windowEnd)
```

Output record:

```java
public record CountResult(
    WindowKey window,
    long count,
    long revision,
    boolean finalResult
) {}
```

revision increments on every emission for the same window. The sink can key on (campaignId, windowStart) and accept an update only if the incoming revision is greater than the stored revision. This protects against two async writes completing out of order.

## 7. Computing the Window for Each Event

With window size S milliseconds and event timestamp t:

\[
start = \left\lfloor \frac{t}{S} \right\rfloor \times S
\]

\[
end = start + S
\]

In Java, use Math.floorDiv instead of regular integer division to handle pre-epoch timestamps properly:

```java
long start = Math.multiplyExact(
    Math.floorDiv(eventTimeMillis, windowSizeMillis),
    windowSizeMillis
);
long end = Math.addExact(start, windowSizeMillis);
```

Example with S = 60,000 ms:

| Event time | Window start | Window end |
| --- | --- | --- |
| 10:00:00.000 | 10:00:00 | 10:01:00 |
| 10:00:59.999 | 10:00:00 | 10:01:00 |
| 10:01:00.000 | 10:01:00 | 10:02:00 |

## 8. Watermarks Represent Event-Time Progress

A watermark is a progress signal for event time. Under this project's contract, watermark W indicates that the source/runtime expects no further events with timestamps smaller than W. This is an expectation based on source behavior and an out-of-order bound; a watermark is not a mathematical guarantee that older events will never arrive.

### Watermark from Maximum Observed Timestamp

A common strategy per partition:

\[
W_p = maxEventTimeSeen_p - maxOutOfOrderness
\]

Watermarks must be monotonic: a new value must never be smaller than a previously emitted value.

For example, if the maximum observed event time is 10:01:20 and the max out-of-order bound is 20 seconds:

\[
W_p = 10{:}01{:}00
\]

Late events with timestamp 10:00:50 can still appear. The watermark simply indicates the system has reached 10:01:00 per policy; allowed lateness determines how long the window retains state to accept corrections.

### Watermarks Are Not Wall-Clock Timers

If no new events arrive, the maximum observed timestamp may not advance and the watermark can stall. A system needing windows to close even when a source is idle must adopt an appropriate idle/periodic watermark strategy, without advancing the watermark past data that may still arrive.

## 9. Combining Watermarks Across Multiple Partitions

Suppose a source has three partitions P0, P1, P2. The source-wide watermark is usually constrained by the slowest active partition:

\[
W_{global} = \min(W_{P0}, W_{P1}, W_{P2})
\]

Example:

| Partition | Watermark |
| --- | --- |
| P0 | 10:05:00 |
| P1 | 10:04:20 |
| P2 | 10:05:10 |
| Global | 10:04:20 |

P1 holds back the global watermark. This is why one low-traffic or stalled partition can prevent windows across the entire graph from closing.

### Idle Partitions

The runtime may mark a partition idle after a period with no data and exclude it from the minimum calculation. When the partition becomes active again, old events may fall behind the global watermark and must go through the late-data policy.

Do not mark partitions idle too aggressively if the source still has in-flight data. Define:

- Idle timeout;
- How partitions resume;
- Handling of old events when a partition resumes;
- Idle partition count metric;
- Late-event and replay policy.

## 10. Allowed Lateness and Window Lifecycle

Let E be the window end and L be allowed lateness:

\[
cleanupTime = E + L
\]

Lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Collecting
    Collecting --> Provisional: watermark >= end
    Provisional --> Provisional: late event before cleanup
    Provisional --> Final: watermark >= end + lateness
    Collecting --> Final: watermark jumps beyond cleanup
    Final --> [*]
```

| Watermark | Event belonging to window | Behavior |
| --- | --- | --- |
| W < E | In-order or out-of-order | Increment count, do not emit yet |
| E <= W < E + L | Window already fired | Increment count and emit correction |
| W >= E + L | Window already cleaned up | Mark too late, do not update count |

If the watermark jumps from before E to past E+L in a single step, the project emits one final result with the current state. There is no need to emit provisional and immediately emit final.

## 11. Expected Timeline Example

Window: [10:00:00, 10:01:00), allowed lateness: 30 seconds.

| Arrival order | Event time | Event ID | Watermark after action | Result |
| ---: | --- | --- | --- | --- |
| 1 | 10:00:10 | e1 | 09:59:50 | Count = 1 |
| 2 | 10:00:40 | e2 | 10:00:20 | Count = 2 |
| 3 | 10:00:15 | e3 | 10:00:20 | Count = 3, still accepted despite timestamp below watermark |
| 4 | — | — | Advances to 10:01:00 | Emits provisional count = 3 |
| 5 | 10:00:55 | e4 | 10:01:00 | Late update, correction count = 4 |
| 6 | — | — | Advances to 10:01:30 | Emits final count = 4 |
| 7 | 10:00:50 | e5 | 10:01:30 | Too late, count unchanged |

Key point: event e3 has a timestamp below the current watermark, yet the window had not fired at arrival time (W < end). Event e4 arrives after firing but before cleanup, so it is accepted and updates the result. Event e5 arrives right after cleanup, so it is rejected per contract.

## 12. Initializing the Java 17 Project

Create a simple Java 17 project with one main class. No framework is required to run the model; the aim is to verify semantics before moving to a distributed runtime.

Data types and imports:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class EventTimeWindowCounter {
    public enum Disposition {
        ACCEPTED,
        DUPLICATE,
        TOO_LATE
    }

    public record PageView(
        String eventId,
        String campaignId,
        Instant eventTime
    ) {
        public PageView {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is required");
            }
            if (campaignId == null || campaignId.isBlank()) {
                throw new IllegalArgumentException("campaignId is required");
            }
            Objects.requireNonNull(eventTime, "eventTime");
        }
    }

    public record WindowKey(
        String campaignId,
        long startMillis,
        long endMillis
    ) {}

    public record CountResult(
        WindowKey window,
        long count,
        long revision,
        boolean finalResult
    ) {}

    public record EventOutcome(
        Disposition disposition,
        List<CountResult> emitted
    ) {
        public EventOutcome {
            emitted = List.copyOf(emitted);
        }
    }

    private static final class WindowState {
        private long count;
        private long revision;
        private boolean fired;
    }

    private final long windowSizeMillis;
    private final long allowedLatenessMillis;
    private final long dedupRetentionMillis;
    private final Map<WindowKey, WindowState> windows = new HashMap<>();
    private final Map<String, Long> seenEventIdsUntil = new HashMap<>();
    private long watermarkMillis = Long.MIN_VALUE;

    public EventTimeWindowCounter(
        long windowSizeMillis,
        long allowedLatenessMillis,
        long dedupRetentionMillis
    ) {
        if (windowSizeMillis <= 0) {
            throw new IllegalArgumentException("window size must be positive");
        }
        if (allowedLatenessMillis < 0) {
            throw new IllegalArgumentException("allowed lateness cannot be negative");
        }

        long minimumDedupRetention =
            Math.addExact(windowSizeMillis, allowedLatenessMillis);
        if (dedupRetentionMillis < minimumDedupRetention) {
            throw new IllegalArgumentException(
                "dedup retention must cover window size + allowed lateness"
            );
        }

        this.windowSizeMillis = windowSizeMillis;
        this.allowedLatenessMillis = allowedLatenessMillis;
        this.dedupRetentionMillis = dedupRetentionMillis;
    }

    public EventOutcome onEvent(PageView event) {
        Objects.requireNonNull(event, "event");
        long eventMillis = event.eventTime().toEpochMilli();

        long start = Math.multiplyExact(
            Math.floorDiv(eventMillis, windowSizeMillis),
            windowSizeMillis
        );
        long end = Math.addExact(start, windowSizeMillis);
        long cleanupTime = Math.addExact(end, allowedLatenessMillis);

        if (watermarkMillis >= cleanupTime) {
            return new EventOutcome(Disposition.TOO_LATE, List.of());
        }

        Long previousExpiry = seenEventIdsUntil.get(event.eventId());
        if (previousExpiry != null && previousExpiry > watermarkMillis) {
            return new EventOutcome(Disposition.DUPLICATE, List.of());
        }

        long dedupExpiry = Math.addExact(eventMillis, dedupRetentionMillis);
        seenEventIdsUntil.put(event.eventId(), dedupExpiry);

        WindowKey key = new WindowKey(event.campaignId(), start, end);
        WindowState state = windows.computeIfAbsent(
            key,
            ignored -> new WindowState()
        );
        state.count = Math.addExact(state.count, 1);

        if (!state.fired && watermarkMillis >= end) {
            // First event for this key/window can itself arrive after firing.
            state.fired = true;
        }

        if (state.fired) {
            return new EventOutcome(
                Disposition.ACCEPTED,
                List.of(snapshot(key, state, false))
            );
        }
        return new EventOutcome(Disposition.ACCEPTED, List.of());
    }

    public List<CountResult> onWatermark(Instant newWatermark) {
        Objects.requireNonNull(newWatermark, "newWatermark");
        long next = newWatermark.toEpochMilli();
        if (next < watermarkMillis) {
            throw new IllegalArgumentException("watermark must be monotonic");
        }
        watermarkMillis = next;

        List<CountResult> emitted = new ArrayList<>();
        Iterator<Map.Entry<WindowKey, WindowState>> iterator =
            windows.entrySet().iterator();

        while (iterator.hasNext()) {
            Map.Entry<WindowKey, WindowState> entry = iterator.next();
            WindowKey key = entry.getKey();
            WindowState state = entry.getValue();
            long cleanupTime = Math.addExact(
                key.endMillis(),
                allowedLatenessMillis
            );

            if (watermarkMillis >= cleanupTime) {
                emitted.add(snapshot(key, state, true));
                iterator.remove();
            } else if (!state.fired && watermarkMillis >= key.endMillis()) {
                state.fired = true;
                emitted.add(snapshot(key, state, false));
            }
        }

        seenEventIdsUntil.entrySet().removeIf(
            entry -> entry.getValue() <= watermarkMillis
        );
        sortResults(emitted);
        return List.copyOf(emitted);
    }

    public List<CountResult> finish() {
        List<CountResult> emitted = new ArrayList<>();
        for (Map.Entry<WindowKey, WindowState> entry : windows.entrySet()) {
            emitted.add(snapshot(entry.getKey(), entry.getValue(), true));
        }
        windows.clear();
        seenEventIdsUntil.clear();
        sortResults(emitted);
        return List.copyOf(emitted);
    }

    private static CountResult snapshot(
        WindowKey key,
        WindowState state,
        boolean finalResult
    ) {
        state.revision = Math.addExact(state.revision, 1);
        return new CountResult(
            key,
            state.count,
            state.revision,
            finalResult
        );
    }

    private static void sortResults(List<CountResult> results) {
        results.sort(
            Comparator
                .comparing((CountResult result) ->
                    result.window().campaignId())
                .thenComparingLong(result -> result.window().startMillis())
        );
    }
}
```

### Why Must Dedup Retention Be Long Enough?

An event near the beginning of a window may need its event ID kept until the window's cleanup time. Thus the minimum setting in the project is:

\[
dedupRetention \ge windowSize + allowedLateness
\]

Production may require longer retention to cover the source replay/retry horizon. If the dedup store expires before window cleanup, duplicates can wrongly inflate counts.

The implementation above uses in-memory HashMaps for illustration. State and dedup maps are not durable; process restart loses them. Do not use this class as a production exactly-once processor without adding checkpoints/state backend and sink idempotency.

The demo class assumes all calls to onEvent, onWatermark, and finish are serialized on a single operator thread. HashMap is not thread-safe; if multiple workers update concurrently, partition by campaignId and maintain one owner per key, or use a mailbox/single-thread executor. Merely adding synchronized does not replace ordering design between events and watermarks.

## 13. Running a Deterministic Timeline

Create a helper to construct events and display outputs:

```java
import java.time.Instant;

static EventTimeWindowCounter.PageView event(
    String id,
    String campaign,
    Instant base,
    long offsetSeconds
) {
    return new EventTimeWindowCounter.PageView(
        id,
        campaign,
        base.plusSeconds(offsetSeconds)
    );
}
```

Driver example:

```java
Instant base = Instant.parse("2026-12-06T10:00:00Z");
long minute = 60_000L;
long lateness = 30_000L;

var counter = new EventTimeWindowCounter(
    minute,
    lateness,
    5 * minute
);

counter.onEvent(event("e1", "summer-sale", base, 10));
counter.onEvent(event("e2", "summer-sale", base, 40));

var outOfOrder = counter.onEvent(
    event("e3", "summer-sale", base, 15)
);
if (outOfOrder.disposition()
        != EventTimeWindowCounter.Disposition.ACCEPTED) {
    throw new AssertionError("out-of-order event should be accepted");
}

var duplicate = counter.onEvent(
    event("e2", "summer-sale", base, 40)
);
if (duplicate.disposition()
        != EventTimeWindowCounter.Disposition.DUPLICATE) {
    throw new AssertionError("duplicate must not increase the count");
}

var firstFire = counter.onWatermark(base.plusSeconds(60));
System.out.println(firstFire);

var late = counter.onEvent(
    event("e4", "summer-sale", base, 55)
);
System.out.println(late.emitted());

var finalResult = counter.onWatermark(base.plusSeconds(90));
System.out.println(finalResult);

var tooLate = counter.onEvent(
    event("e5", "summer-sale", base, 50)
);
if (tooLate.disposition()
        != EventTimeWindowCounter.Disposition.TOO_LATE) {
    throw new AssertionError("event after cleanup must be too late");
}
```

The driver uses the same class and helper declared above. All can be placed in one demo file or the helper moved into a test fixture.

The caller must route Disposition.TOO_LATE to quarantine/side output and increment metrics; Disposition.DUPLICATE should only increment a duplicate metric or log selectively. Do not turn these two cases into general exceptions that halt the entire graph.

## 14. Expected Output

With window [10:00:00, 10:01:00) and allowed lateness of 30 seconds:

| Processing point | Action | Count | Revision | Final |
| --- | --- | ---: | ---: | --- |
| Before watermark 10:01:00 | e1, e2, e3 received | 3 | Not yet emitted | — |
| Watermark = 10:01:00 | Initial firing | 3 | 1 | false |
| Receive e4 at watermark 10:01:00 | Correction | 4 | 2 | false |
| Watermark = 10:01:30 | Cleanup/final | 4 | 3 | true |
| Receive e5 after cleanup | Too late | 4 | Unchanged | true |

If the sink receives revision 3 before revision 2 due to network/async scheduling, the sink must keep revision 3 and ignore the late revision 2 update.

## 15. Writing Tests for Window Boundaries

Test boundaries to verify an event at exactly end belongs to the next window:

```java
Instant base = Instant.parse("2026-12-06T10:00:00Z");
var counter = new EventTimeWindowCounter(60_000, 30_000, 300_000);

counter.onEvent(event("a", "campaign-A", base, 59));
counter.onEvent(event("b", "campaign-A", base, 60));

var first = counter.onWatermark(base.plusSeconds(60));
var second = counter.onWatermark(base.plusSeconds(120));

// First result belongs to [10:00, 10:01).
// The event at exactly 10:01 belongs to [10:01, 10:02).
assertTrue(first.stream().anyMatch(r ->
    r.window().startMillis() == base.toEpochMilli()
));
assertTrue(second.stream().anyMatch(r ->
    r.window().startMillis() == base.plusSeconds(60).toEpochMilli()
));
```

This snippet is the body of a JUnit 5 test with static import assertTrue. The second window fires only when the watermark reaches end = 10:02:00; watermark 10:01:30 only finalizes the first window.

## 16. Testing Out-of-Order, Late, and Too-Late Events

Minimum test cases:

| Case | Setup | Expectation |
| --- | --- | --- |
| Out-of-order before firing | Event timestamps 40s then 20s, W < end | Both are counted |
| Late after firing | W = end, event for old window | Count increments, new revision |
| First event for key arrives after firing | No state yet for key/window, W >= end and W < end + L | Creates state, emits provisional immediately |
| Too late | W >= end + L | Disposition TOO_LATE |
| Duplicate | Resend same eventId within retention | Disposition DUPLICATE, count unchanged |
| Repeated watermark | Resend same watermark | Does not re-emit provisional/final |
| Regressing watermark | Send watermark smaller than current | Throws IllegalArgumentException |
| Watermark jumps past cleanup | From before end to past end + L | Emits final once |
| Zero allowed lateness | L = 0, W >= end | Emits final immediately, later events too late |

Duplicate tests must confirm both count and revision are unchanged. Late tests must confirm corrections have a higher revision than provisional, and final has a higher revision than corrections.

JUnit 5 example for when a key/window has no state prior to firing:

```java
@Test
void firstEventForKeyAfterFiringEmitsProvisionalResult() {
    Instant base = Instant.parse("2026-12-06T10:00:00Z");
    var counter = new EventTimeWindowCounter(60_000, 30_000, 300_000);

    counter.onWatermark(base.plusSeconds(60));
    var outcome = counter.onEvent(
        event("late-first", "new-campaign", base, 20)
    );

    assertEquals(EventTimeWindowCounter.Disposition.ACCEPTED,
        outcome.disposition());
    assertEquals(1, outcome.emitted().size());
    assertEquals(1, outcome.emitted().get(0).count());
    assertEquals(1, outcome.emitted().get(0).revision());
    assertFalse(outcome.emitted().get(0).finalResult());
}
```

This test catches a common bug where code only emits a correction if state already existed and had previously been marked fired.

Place the snippet in a JUnit 5 test class importing Test and static imports assertEquals, assertFalse; the event helper is declared as in the driver section.

## 17. Generating Watermarks from Source Partitions

The counter above receives watermarks externally. The source adapter is responsible for generating watermarks.

Pseudocode for one partition:

```java
long maxSeenEventTime = Long.MIN_VALUE;
long lastWatermark = Long.MIN_VALUE;
long outOfOrderMillis = 20_000L;

void onSourceEvent(PageView event) {
    long ts = event.eventTime().toEpochMilli();
    maxSeenEventTime = Math.max(maxSeenEventTime, ts);
    emitEvent(event);

    if (maxSeenEventTime != Long.MIN_VALUE) {
        long candidate = maxSeenEventTime - outOfOrderMillis;
        lastWatermark = Math.max(lastWatermark, candidate);
        emitWatermark(Instant.ofEpochMilli(lastWatermark));
    }
}
```

This is simplified pseudocode; in production, handle underflow/overflow, emit watermarks at a cadence, and ensure events are delivered to operators before new watermarks on the same ordered channel (or use equivalent barriers). If a watermark overtakes an in-flight event, the operator can misclassify that event as late/too-late.

### Global Watermark

Track the latest watermark of each active partition and take the minimum. If a partition goes idle, the runtime can exclude it after an idle timeout. When the partition resumes, events older than the global watermark follow the late-data policy.

Do not compute the global watermark as the maximum across partitions; doing so can close windows while slow partitions still hold valid events.

## 18. Sink Must Support Corrections and Upserts

A window may emit multiple results:

1. Provisional result;
2. One or more corrections;
3. Final result.

The sink should upsert by key:

```text
(campaignId, windowStart)
```

And apply updates only if the incoming revision is newer than the stored revision:

```sql
INSERT INTO campaign_window_count (
    campaign_id,
    window_start,
    window_end,
    event_count,
    revision,
    is_final
)
VALUES (?, ?, ?, ?, ?, ?)
ON CONFLICT (campaign_id, window_start)
DO UPDATE SET
    event_count = EXCLUDED.event_count,
    revision = EXCLUDED.revision,
    is_final = EXCLUDED.is_final
WHERE EXCLUDED.revision > campaign_window_count.revision;
```

This is PostgreSQL syntax for illustration. Other databases have corresponding upsert syntax. If the sink cannot perform conditional upserts, serialize writes per window key or apply an equivalent version check.

Revisions protect against out-of-order updates, but do not by themselves guarantee an exactly-once transaction between source offsets and the sink. If duplicate-free crash recovery is needed, use transactional sinks, idempotent writes, and coordinated checkpoints/source offsets per the runtime's guarantees.

## 19. State Management and Cleanup

State grows with keys and open windows. With high campaign cardinality, many windows may exist concurrently.

State estimate:

\[
N_{windows} \approx activeKeys \times activeWindowsPerKey
\]

Beyond counters, the dedup map also holds event IDs for the retention horizon. Monitor:

- Number of open window states;
- Number of active keys;
- Number of event IDs in dedup state;
- Estimated state bytes;
- Counts of corrections and too-late events;
- Time from window end to cleanup.

In the demo class, HashMaps run in one process and only clean up as the watermark advances. If the watermark stalls, state is not reclaimed either. Production needs watermark progress monitoring, state TTL with clear semantics, and a durable state backend.

The demo emits counts only for key/windows that received events. If a dashboard needs zero-count windows displayed, maintain a catalog of tracked keys and a mechanism to create windows/timers even without events.

## 20. Handling Idle Partitions and Stuck Watermarks

A partition emitting no new events can pin the global watermark at an old timestamp. Distinguish among:

- A genuinely idle partition;
- A partition slowed by backlog;
- A disconnected partition;
- A partition receiving events whose timestamps do not advance;
- A partition replaying historical data.

Do not mark every quiet partition idle immediately. Idle detection should rely on source heartbeats/partition activity and have a configurable timeout.

When a partition resumes:

- The watermark must never move backward;
- Old events may be classified as late/too-late;
- Route to side output or reconciliation if that data matters;
- Record metrics for events arriving from newly resumed partitions.

## 21. Testing Recovery and Duplicates After Restart

The in-memory project implementation does not persist state across restarts. For production, consistently store:

- Window count state;
- Window lifecycle/fired flag and revision;
- Deduplication state;
- Watermark or source progress;
- Source offset/partition position;
- Sink commit/revision.

finish() must be called only after the source has completed and all events have passed through the operator (no in-flight events remaining). Calling finish before draining completes causes later events to be dropped because state has been cleared.

### Crash Scenario

1. Source emits e1, e2; state count = 2.
2. Runtime emits provisional count = 2.
3. Sink commits revision 1.
4. Runtime crashes before checkpointing source position.
5. Source replays e1, e2.
6. Dedup/checkpoints and sink idempotency must prevent count from becoming 4 or overwriting a newer revision with stale results.

This guarantee cannot be achieved solely with HashMaps and an in-heap revision counter. You must define checkpoint boundaries and a transactional/idempotent sink.

## 22. Metrics and Operations

| Metric | Meaning |
| --- | --- |
| input_events_total | Number of received events |
| accepted_events_total | Number of counted events |
| duplicate_events_total | Number of deduplicated events |
| late_updates_total | Number of events updating already-fired windows |
| too_late_events_total | Number of events arriving after cleanup |
| current_watermark | Event-time progress |
| watermark_lag | Lag of watermark behind max event time |
| open_windows | Number of window states retained |
| dedup_entries | Number of event IDs still in retention |
| corrections_total | Number of emitted corrections |
| final_windows_total | Number of finalized windows |
| partition_idle_count | Number of partitions marked idle |

Never attach eventId or userId as metric labels because cardinality grows unboundedly. Use controlled traces/logs to trace individual events.

## 23. Extending the Project

Once tumbling windows are complete, you can extend to:

- **Sliding windows:** an event belongs to multiple windows; account for increased state and fan-out;
- **Session windows:** windows grouped by inactivity gaps that can merge;
- **Multiple keys:** add region/deviceType and measure key skew;
- **Side outputs:** separate malformed and too-late events;
- **Reactive Streams:** build Publisher/Subscriber, requesting events by processing capacity while keeping event-time window state separate;
- **Distributed state:** partition by campaignId and checkpoint keyed state;
- **Correction sink:** emit deltas instead of full count snapshots;
- **Late-event reconciliation:** store too-late events in a durable topic for backfills.

## 24. Common Pitfalls in the Project

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using processing time as window key | Delayed events counted in wrong minute | Use event timestamp |
| Treating watermark as a wall clock | Windows close wrongly when source is idle | Generate watermarks from source progress |
| Taking max watermark across partitions | Closes windows before slow partitions emit events | Use minimum of active partitions |
| No allowed lateness | Late events after firing are lost from counts | Retain state for lateness horizon |
| No cleanup | Window/dedup state grows forever | Clean up by watermark/TTL |
| Counting duplicate events | Counts are inflated | Dedup by stable event ID |
| Emitting corrections without revisions | Sink may be overwritten by stale updates | Conditional upsert by revision |
| Calling provisional final | Downstream consumers lock in numbers too early | Distinguish provisional/final |
| Assuming in-memory state is durable | Restart loses counts | Checkpoint/state backend |
| Ignoring idle partitions | Global watermark stalls | Idle detection and late policy on resume |

## 25. Completion Checklist

### Semantics

- [ ] Window is [start, end) and boundaries are tested.
- [ ] Event time is distinguished from processing time.
- [ ] Watermark is monotonic with a clear contract.
- [ ] Global watermark takes minimum across active partitions.
- [ ] Allowed lateness and cleanup time are defined.
- [ ] Too-late events have a dedicated policy.

### Correctness

- [ ] Out-of-order events are assigned to the proper window.
- [ ] Duplicate eventId does not increment count.
- [ ] Late updates emit a new revision.
- [ ] Final result is emitted only at cleanup.
- [ ] Sink upsert prevents older revisions from overwriting newer revisions.
- [ ] Finish runs only after source completes and in-flight events have drained.

### State and Operations

- [ ] Window state and dedup state have cleanup.
- [ ] Watermark lag and idle partitions are observable.
- [ ] State size/key skew have bounds and alerts.
- [ ] Recovery/checkpoints/source offsets are defined.
- [ ] Too-late/quarantine and replay have retention policies.

## 26. Self-Check Exercises

**Question 1.** Does an event with timestamp exactly 10:01:00 belong to window [10:00:00, 10:01:00) or the next window?

*Answer:* The next window [10:01:00, 10:02:00), because end is exclusive.

**Question 2.** Watermark is 10:01:00, window ends at 10:01:00, and allowed lateness is 30 seconds. How is an event for that window arriving at watermark 10:01:10 handled?

*Answer:* The window has fired but has not yet cleaned up. The event is counted and a correction is emitted.

**Question 3.** What if the same event arrives when the watermark is already 10:01:30?

*Answer:* W >= end + lateness, so the event is too late and does not update finalized state.

**Question 4.** Why does the global watermark use the minimum of active partitions?

*Answer:* A window can close only once all active partitions have progressed past end; taking the maximum could drop valid events from slower partitions.

**Question 5.** Why must event ID dedup retention cover at least window size + allowed lateness?

*Answer:* An event at the beginning of a window may be retried up until near cleanup time. If dedup state expires before then, a duplicate could wrongly increment the count.

**Question 6.** Why do outputs need revisions?

*Answer:* Provisional, correction, and final results may travel through async sinks and complete out of order. The sink applies only newer revisions.

**Question 7.** Does the HashMap in the demo guarantee recovery after restart?

*Answer:* No. Coordinated durable keyed state/checkpoints, source positions, and sink commits/idempotency are required.

**Question 8.** If a partition is idle for a long time and then resumes with old events, what must happen?

*Answer:* The watermark must not regress; events must follow the late/too-late policy, side output, or reconciliation.

## Key Takeaways

Keyed counting with event-time windows requires three coordinated mechanisms: key/window determines where counts live, watermarks decide when results are emitted, and allowed lateness decides how long state is retained for late events. Out-of-order data is not an error if the window has not yet cleaned up.

Clearly define [start, end), watermark conventions, partition aggregation, idle behavior, and cleanup boundaries. Emit provisional/correction/final results with revisions so sink upserts remain safe; deduplicate by event ID within the retention horizon; clean up state by watermark. The in-memory demo verifies semantics, while production needs checkpoints, durable state, source offsets, and sink idempotency to recover from crashes.
