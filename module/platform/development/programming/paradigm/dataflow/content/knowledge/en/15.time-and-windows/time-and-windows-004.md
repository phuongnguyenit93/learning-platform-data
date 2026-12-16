# Fixed, Sliding, and Session Windows

## Learning Objectives

After this lesson, learners can:

- Explain windows in stream processing and the roles of keys, timestamps, window assigners, triggers, and state.
- Distinguish **fixed (tumbling)**, **sliding**, and **session** windows by their event-grouping rules.
- Compute which windows an event belongs to, handle time boundaries, and identify cases where an event appears in multiple sliding windows.
- Design per-key sessions with an inactivity gap, understanding how late-arriving events can extend or merge sessions.
- Distinguish event time, ingestion time, and processing time when assigning events to windows.
- Explain watermarks, allowed lateness, early/late triggers, and window state lifecycle.
- Choose a window type based on business requirements, latency, freshness, memory, and result accuracy.
- Implement Java 17 examples to assign fixed/sliding windows and group sessions by key.

In **Dataflow Programming**, data often arrives continuously with no natural endpoint. To compute total revenue per minute, requests over the last 5 minutes, or a user's continuous activity duration, the system must determine **which events belong to the same computation scope**. A window creates that scope by grouping events by time, by key, or by an activity rule.

Three common types offer different perspectives:

- **Fixed/tumbling window:** divides the timeline into fixed, non-overlapping intervals.
- **Sliding window:** fixed-length intervals advancing by a step smaller than the length, allowing overlap.
- **Session window:** groups activity into sessions based on inactivity gaps between events; end times shift as data arrives.

The window type determines which events are grouped together, when results can be emitted, and how long state must be retained.

## 1. Windows in Stream Processing

A window typically consists of:

- **Timestamp:** the point in time used to assign the event to a window.
- **Key:** the partitioning/grouping key, such as `userId`, `deviceId`, or `accountId`.
- **Window assigner:** the rule determining which window(s) an event belongs to.
- **Window state:** the data or aggregate currently retained for the window.
- **Trigger:** the condition to emit results, such as a watermark passing window end or a timer firing.
- **Evict/cleanup:** the rule to release state once late events no longer need to be handled.

```mermaid
flowchart LR
    E["Incoming events"] --> TS["Extract timestamp + key"]
    TS --> ASSIGN["Window assigner"]
    ASSIGN --> STATE["Window state / aggregate"]
    STATE --> TRIGGER["Trigger"]
    TRIGGER --> OUT["Window result"]
    OUT --> CLEAN["Cleanup state"]
```

For example, with purchase events, `key=customerId`, timestamp is the transaction time, and the aggregate is total amount. A 10:00–10:05 window for a customer groups transactions whose timestamps fall in that interval.

### 1.1. Interval Convention

In this lesson, windows use half-open intervals:

\[
[start,end)
\]

This means `start` is inclusive and `end` is exclusive. An event with timestamp equal to `end` belongs to the next window when two windows are adjacent. This convention prevents an event from falling into two adjacent fixed windows simultaneously.

Example:

```text
[10:00, 10:01) contains events from 10:00:00.000 up to before 10:01:00.000
[10:01, 10:02) begins at exactly 10:01:00.000
```

Frameworks may represent window boundaries using different internal timestamps or APIs; verify the specific engine semantics when integrating.

### 1.2. A Window Is Not a Trigger

A window defines **which events belong to a group**. A trigger defines **when to emit the group's result**. A 1-minute window can emit provisional results multiple times during that minute, and then emit a final result once the watermark passes window end and allowed lateness expires.

Therefore, "the window has events" does not mean "the window is complete"; and "the window emitted a result" does not necessarily mean its state has been deleted.

## 2. Fixed / Tumbling Windows

A fixed window divides the timeline into intervals of equal length `W`, usually starting from an alignment `offset`. Adjacent windows do not overlap and cover the timeline continuously.

```mermaid
flowchart LR
    W1["10:00–10:01"] --> W2["10:01–10:02"]
    W2 --> W3["10:02–10:03"]
    W3 --> W4["10:03–10:04"]
```

Example of total revenue per minute:

| Event time | Amount | Window |
| --- | ---: | --- |
| 10:00:05 | 100 | 10:00–10:01 |
| 10:00:48 | 250 | 10:00–10:01 |
| 10:01:00 | 80 | 10:01–10:02 |
| 10:02:15 | 120 | 10:02–10:03 |

### 2.1. Fixed Window Assignment Formula

Let:

- `t`: event timestamp.
- `W`: window size, must be greater than 0.
- `o`: offset/alignment origin.
- `k`: integer window index.

The window starts at:

\[
start=o+\left\lfloor\frac{t-o}{W}\right\rfloor W
\]

and ends at:

\[
end=start+W
\]

The event belongs to window `[start,end)`. Using floor division is important for pre-epoch timestamps or negative offsets; integer division truncating toward zero can produce wrong results in negative ranges.

### 2.2. Advantages and Limitations

**Advantages:**

- Easy to understand, compute, and reconcile across fixed time intervals.
- Each event belongs to exactly one fixed window for a given key and timestamp.
- State can be grouped and cleaned up along clear boundaries.
- Suitable for per-minute/hour/day reporting, request bucketing, and periodic statistics.

**Limitations:**

- Events on opposite sides of a boundary can be counted in different reports even if separated by only a few milliseconds.
- Final results typically wait for window closure via triggers/watermarks.
- If the business asks for "the last 5 minutes at all times," fixed windows do not represent this accurately because they do not slide continuously.

### 2.3. Boundaries and Offsets

For a 1-hour window, specify whether alignment uses UTC, a business timezone, or a specific offset. For example, daily reports in Vietnam time need alignment to start-of-day in `Asia/Ho_Chi_Minh`; using UTC epochs without timezone conversion shifts the business day to start at 07:00 local time.

Store normalized timestamps and apply timezone conversion only at the window-assignment or presentation layer under an explicit contract. Account for Daylight Saving Time transitions in regions with DST; Vietnam currently does not observe DST, though multinational datasets may.

## 3. Sliding Windows

A sliding window has length `W` and slide step `S` (*slide/advance*). When `S < W`, windows overlap; an event can belong to multiple windows. When `S = W`, the partitioning is equivalent to tumbling windows given the same alignment.

Example of a 10-minute window sliding every 5 minutes:

```mermaid
flowchart LR
    W1["10:00–10:10"]
    W2["10:05–10:15"]
    W3["10:10–10:20"]
    W4["10:15–10:25"]
```

An event at 10:07 belongs to both `[10:00,10:10)` and `[10:05,10:15)`. This is the desired behavior when computing "the last 10 minutes, updated every 5 minutes."

### 3.1. Sliding Window Assignment Formula

Let `W` be the window size, `S` the slide, and `o` the offset. Windows have start times:

\[
start_k=o+kS
\]

An event timestamp `t` belongs to every window satisfying:

\[
start_k\leq t < start_k+W
\]

Thus, one event can be assigned to multiple windows. With fixed size and slide, the maximum number of windows per event is approximately:

\[
N_{windows}=\left\lceil\frac{W}{S}\right\rceil
\]

For example, with `W=10 minutes` and `S=3 minutes`, an event can belong to up to 4 windows.

### 3.2. Concrete Example

With `W=10 minutes`, `S=5 minutes`, offset 00:00:

| Event time | Windows containing the event |
| --- | --- |
| 10:02 | 10:00–10:10, 09:55–10:05? |
| 10:07 | 10:00–10:10, 10:05–10:15 |
| 10:12 | 10:05–10:15, 10:10–10:20 |

In the 10:02 row, window `[09:55,10:05)` also contains the event because windows start at multiples of 5 minutes and end after 10:02. This shows why windows starting earlier than the event must also be checked; taking only the nearest starting window misses overlapping windows.

### 3.3. Cost of Overlap

Sliding windows increase overhead compared to tumbling windows:

- A single event can update multiple window states.
- The number of aggregations and emitted results increases.
- State must be retained longer, especially for large window sizes.
- A late-arriving event can update multiple windows still within allowed lateness.

If `W=60 minutes` and `S=1 minute`, one event can participate in up to 60 windows. Evaluate CPU, state, and output costs before picking too small a slide.

### 3.4. When to Use Sliding Windows?

- Counting requests in the last 5 minutes, updated every 30 seconds.
- Monitoring revenue over the last 15 minutes, refreshed every minute.
- Detecting bursts or anomalies over a moving time range.
- Computing rolling averages or rolling sums for telemetry.

If the requirement is "compute a separate total for each minute," tumbling windows are simpler and use less state. If the requirement is "always look back over the past N minutes," sliding windows fit better.

## 4. Session Windows

A session window groups events sharing the same key into an activity session. A session continues as long as new events arrive before the **inactivity gap** expires. When no new event arrives within the gap, the session is considered ended in event time.

Example by `userId` with a 30-minute inactivity gap:

```mermaid
flowchart LR
    E1["09:00 login"] --> E2["09:05 view"]
    E2 --> E3["09:22 click"]
    E3 --> GAP["No event > 30 minutes"]
    GAP --> E4["10:10 login: new session"]
```

Events at 09:00, 09:05, and 09:22 belong to the same session because gaps between consecutive events are under 30 minutes. Event 10:10 starts a new session because the gap from 09:22 exceeds the threshold.

### 4.1. Sessions Are Defined Per Key

Session windows are typically computed independently per key:

```text
user-1: 09:00, 09:05, 09:22, 10:10
user-2: 09:02, 09:40, 09:45
```

With a 30-minute gap:

- `user-1`: sessions `[09:00,09:52)` and `[10:10,10:40)`.
- `user-2`: sessions `[09:02,09:32)` and `[09:40,10:15)`.

Here, end is illustrated as `lastEventTime + gap`. This lesson's session-merging convention puts two events in the same session when the gap between them is **strictly less than** the gap threshold; a distance equal to or greater than the gap opens a new session. Some engines have different boundary details or representations, so confirm semantics when implementing.

### 4.2. Sessions Have Dynamic Length

Unlike fixed/sliding windows, sessions have no predetermined length. A session can last minutes or many hours if events keep arriving within the gap. Therefore:

- The final end time cannot be determined from the first event alone.
- State must be retained until the session is eligible to close.
- A continuously active key can create a very long session.
- Late-arriving events can extend an already formed session or bridge two prior sessions.

### 4.3. Late Events Can Merge Sessions

Suppose the gap is 10 minutes and the same user has events:

```text
10:00, 10:18
```

Given the current data, there are two sessions because the gap is 18 minutes. If a late event arrives at 10:09, the consecutive gaps become 9 minutes and 9 minutes; all three events can form a single session. An engine supporting session merging must merge the state of the two prior sessions and update previously emitted results if needed.

This is why session windows require an explicit late-data policy. If an earlier session result was already emitted externally and cannot be overwritten, the system needs corrections/retractions, result versioning, or to discard overly late events.

## 5. Comparing the Three Window Types

| Criterion | Fixed/tumbling | Sliding | Session |
| --- | --- | --- | --- |
| Definition | Fixed, non-overlapping time intervals | Fixed intervals advancing by slide | Activity periods separated by inactivity gaps |
| Size | Fixed | Fixed | Varies with events |
| Overlap | No | Yes if `slide < size` | Can merge when late events bridge sessions |
| Windows per event | One window per key/assigner | Potentially multiple windows | One active session for the key, extendable/mergeable |
| State lifecycle | Predictable by boundaries | More state due to overlap | Depends on last event time and gap |
| Example | Revenue per minute | Requests in last 5 minutes, updated every 30s | User activity session |
| Main risk | Boundary effects | Increased state/compute cost | Long sessions, merges, and late events |

### 5.1. Choosing by Business Question

| Question | Appropriate window |
| --- | --- |
| "How many orders per minute?" | Fixed 1 minute |
| "In the last 10 minutes, updated once per minute?" | Sliding size 10 minutes, slide 1 minute |
| "During which sessions was a user active?" | Session by `userId` with inactivity gap |
| "Devices send data in 5-second cycles, aggregate each cycle?" | Fixed 5 seconds if disjoint buckets are needed |
| "Detect abnormal request spikes over the last 2 minutes?" | Sliding 2 minutes with slide matching sensitivity |

## 6. Event Time, Ingestion Time, and Processing Time

A window is only meaningful once you know which timestamp assigns events.

- **Event time:** when the event actually occurred per the timestamp in the data.
- **Ingestion time:** when the system ingested the event at the intake boundary.
- **Processing time:** when an operator processes the event on a worker.

For example, a device records a temperature at 10:00:00, network connectivity drops, it arrives at 10:02:00, and is processed at 10:02:05. Three timestamps differ:

| Time type | Value |
| --- | --- |
| Event time | 10:00:00 |
| Ingestion time | 10:02:00 |
| Processing time | 10:02:05 |

With event-time windowing, the event belongs to the interval containing 10:00. With processing-time windowing, it belongs to the interval containing 10:02:05. The two results can diverge substantially during network delays or data replay.

### 6.1. When to Use Each Time Notion?

| Time basis | Best suited when | Limitations |
| --- | --- | --- |
| Event time | Reporting by business occurrence time; data can arrive late/out of order | Requires watermarks and late-event handling |
| Ingestion time | Analyzing when the system receives data | Does not precisely reflect when the event occurred |
| Processing time | Monitoring load and responsiveness by worker clocks | Results are sensitive to scheduling, queues, and machine speed |

For business analytics, event time is usually more important because late-arriving events should still count toward their actual occurrence time. For system operations, processing time and ingestion time matter for measuring queue lag and pipeline health.

### 6.2. Clock Skew and Untrustworthy Timestamps

Event time can be wrong if device clocks drift, timestamps lack timezones, or producers emit future timestamps. Establish:

- Whether timestamps are normalized to UTC or retain source timezones.
- Whether bounds exist for future/past event times.
- Which sources are trusted to generate timestamps.
- Which error branch handles missing or invalid timestamps.
- Whether both `eventTime` and `ingestionTime` should be stored for investigation.

Do not silently replace broken timestamps with processing time if doing so corrupts business reports; explicitly document fallbacks and track metrics.

## 7. Watermarks and Late-Arriving Data

With event time, events can arrive out of order. A watermark is an estimate of a source or operator's event-time progress, used to decide when a window is eligible to emit results under policy.

Example:

```mermaid
flowchart LR
    E["Events by event time"] --> W["Window state"]
    WM["Watermark advances"] --> TRIGGER["Window trigger"]
    W --> TRIGGER
    TRIGGER --> RESULT["Emit result"]
    LATE["Late event"] --> POLICY["Allowed lateness / side output"]
    POLICY --> RESULT
```

A watermark does not strictly prove no older event remains. It is progress inferred from source characteristics, partitions, and runtime configuration. An event with an event time earlier than the watermark can still arrive later.

### 7.1. Allowed Lateness

After the watermark passes `windowEnd`, the engine can emit the main result. **Allowed lateness** specifies how long state continues to be retained to accept late events and update the window.

Example:

- Window: `[10:00,10:01)`.
- Watermark passes 10:01; initial result is emitted.
- Allowed lateness: 30 seconds.
- Event with timestamp 10:00:50 arrives when watermark is 10:01:20: can be accepted and update the result if engine/policy allows.
- After the configured cleanup time, events arriving even later can be dropped or routed to a late-data stream.

Exact cleanup timing and boundary-event behavior depend on the engine. Verify actual semantics rather than relying solely on configuration parameter names.

### 7.2. Early, On-Time, and Late Triggers

A window can emit multiple results:

- **Early firing:** emits provisional results before the watermark reaches window end, e.g., on a processing-time timer or event count.
- **On-time firing:** emits when the watermark indicates the window has reached completion per policy.
- **Late firing:** emits corrections/updates when late events arrive within allowed lateness.

Downstream must know whether a result is provisional or final. If a sink is append-only and cannot modify old records, emit versions carrying `windowId` and `revision`, or send correction events.

### 7.3. Late Events Across Window Types

| Window | Potential impact |
| --- | --- |
| Fixed | Updates the old bucket's aggregate if state is still retained |
| Sliding | Updates multiple overlapping windows simultaneously |
| Session | Extends a session or merges two sessions if the event bridges the gap |

Late events in sliding windows can be more expensive because one event already belongs to multiple windows even when on time. In session windows, merging can change the boundaries and identities of previously emitted sessions.

## 8. Triggers, Aggregation, and State Lifecycle

A window assigner only assigns events. To produce results, the engine needs an aggregation function and a trigger.

### 8.1. Aggregation Types

- **Count:** counts events.
- **Sum:** adds numeric values.
- **Min/Max:** tracks extrema.
- **Average:** usually keeps sum and count instead of storing every event.
- **Distinct count:** requires an appropriate state structure, which can consume substantial memory.
- **Custom process:** maintains business state and emits multiple results per trigger.

Incremental aggregates usually keep state much smaller than buffering every event. However, if corrections are required on late events, the aggregate must support updates after results have been emitted.

### 8.2. Window Lifecycle

A window can pass through:

1. **Created:** the first event initializes window state.
2. **Accumulating:** subsequent events are added.
3. **Early emitted:** provisional result emitted if requested by a trigger.
4. **On-time emitted:** watermark/trigger condition satisfied.
5. **Late update:** events within allowed lateness update state and may emit corrections.
6. **Cleaned up:** state is deleted when retention expires.

Not every engine implements every stage or uses identical names. This is a conceptual lifecycle model for designing state and sinks.

### 8.3. State and Memory

Window state can grow with:

- Number of active keys.
- Number of open windows per key.
- Window size and allowed lateness.
- Number of events or aggregate state size.
- Overlap factor of sliding windows.
- Number of unclosed sessions and abnormally long sessions.

Control measures:

- Use incremental aggregation rather than storing raw events whenever possible.
- Set retention/allowed lateness aligned with late-data requirements.
- Monitor key cardinality and hot keys.
- Bound session gaps or detect abnormally long sessions per business rules.
- Partition by key and avoid one hot key bottlenecking a worker.
- Configure checkpointing/recovery for large state and open windows.

## 9. Java 17: Assigning Fixed and Sliding Windows

The example below uses epoch milliseconds and half-open intervals `[start,end)`. `fixedWindow` returns a single window; `slidingWindows` returns all overlapping windows containing the timestamp.

```java
import java.util.ArrayList;
import java.util.List;

public class TimeWindowAssignment {
    record Window(long startInclusive, long endExclusive) {}

    static Window fixedWindow(long timestamp, long size, long offset) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        long index = Math.floorDiv(timestamp - offset, size);
        long start = Math.addExact(offset, Math.multiplyExact(index, size));
        long end = Math.addExact(start, size);
        return new Window(start, end);
    }

    static List<Window> slidingWindows(
        long timestamp,
        long size,
        long slide,
        long offset
    ) {
        if (size <= 0 || slide <= 0) {
            throw new IllegalArgumentException("size and slide must be positive");
        }

        long latestStart = Math.addExact(
            offset,
            Math.multiplyExact(Math.floorDiv(timestamp - offset, slide), slide)
        );

        List<Window> result = new ArrayList<>();
        for (long start = latestStart; ; start = Math.subtractExact(start, slide)) {
            long end = Math.addExact(start, size);
            if (timestamp >= end) {
                break;
            }
            if (timestamp >= start) {
                result.add(new Window(start, end));
            }
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        long minute = 60_000L;
        long timestamp = 10 * minute + 7_000L;

        System.out.println("Fixed: " + fixedWindow(timestamp, minute, 0));
        System.out.println("Sliding: " + slidingWindows(
            timestamp, 10 * minute, 5 * minute, 0));
    }
}
```

Run with JDK 17 or newer:

```bash
javac TimeWindowAssignment.java
java TimeWindowAssignment
```

For an illustrative timestamp 10 minutes and 7 seconds past the epoch, the fixed window is the one-minute bucket containing the timestamp; the sliding windows are the 10-minute intervals starting at multiples of 5 minutes that contain that timestamp. In real applications, `timestamp`, `size`, `slide`, and `offset` must share the same unit; with epoch milliseconds, all durations must also be converted to milliseconds.

**Limitations:** this code illustrates timestamp assignment and does not implement watermarks, triggers, allowed lateness, state backends, or business timezones. Check value ranges to avoid overflow when subtracting timestamp/offset or computing window ends near `long` limits.

## 10. Java 17: Grouping Sessions by Key

The example below groups existing events in a finite collection. Events are grouped by `userId`, sorted by event time, and appended to the current session if the gap from the previous event is strictly less than the inactivity gap. Session end is `lastEventTime + gap` per this lesson's convention.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SessionWindowAssignment {
    record Event(String userId, Instant eventTime, String type) {}
    record Session(String userId, Instant start, Instant end, List<Event> events) {}

    static List<Session> assign(List<Event> input, Duration gap) {
        if (gap.isNegative() || gap.isZero()) {
            throw new IllegalArgumentException("gap must be positive");
        }

        Map<String, List<Event>> byUser = new HashMap<>();
        for (Event event : input) {
            byUser.computeIfAbsent(event.userId(), ignored -> new ArrayList<>())
                .add(event);
        }

        List<Session> sessions = new ArrayList<>();
        for (var entry : byUser.entrySet()) {
            List<Event> events = entry.getValue();
            events.sort(Comparator.comparing(Event::eventTime));

            List<Event> current = new ArrayList<>();
            Instant start = null;
            Instant last = null;

            for (Event event : events) {
                if (current.isEmpty()) {
                    current.add(event);
                    start = event.eventTime();
                    last = event.eventTime();
                    continue;
                }

                Duration idle = Duration.between(last, event.eventTime());
                if (idle.compareTo(gap) < 0) {
                    current.add(event);
                    last = event.eventTime();
                } else {
                    sessions.add(new Session(entry.getKey(), start,
                        last.plus(gap), List.copyOf(current)));
                    current = new ArrayList<>();
                    current.add(event);
                    start = event.eventTime();
                    last = event.eventTime();
                }
            }

            if (!current.isEmpty()) {
                sessions.add(new Session(entry.getKey(), start,
                    last.plus(gap), List.copyOf(current)));
            }
        }

        sessions.sort(Comparator.comparing(Session::start));
        return List.copyOf(sessions);
    }

    public static void main(String[] args) {
        List<Event> events = List.of(
            new Event("u-1", Instant.parse("2026-12-06T02:00:00Z"), "login"),
            new Event("u-1", Instant.parse("2026-12-06T02:05:00Z"), "view"),
            new Event("u-1", Instant.parse("2026-12-06T02:22:00Z"), "click"),
            new Event("u-1", Instant.parse("2026-12-06T03:10:00Z"), "login")
        );

        assign(events, Duration.ofMinutes(30)).forEach(System.out::println);
    }
}
```

Run with JDK 17 or newer:

```bash
javac SessionWindowAssignment.java
java SessionWindowAssignment
```

With a 30-minute gap, the first three events form one session; the event at 03:10Z starts a new session. Because the code sorts the entire input list, it is only suitable for illustrating a finite dataset or an already finalized batch.

**Limitations:** this is not a streaming session window engine. A real runtime must manage late-arriving events, watermarks, session merging, timers, checkpoints, state TTL, and already emitted results. If an event arrives after a session has been cleaned up, it may be handled under the late-data policy rather than modifying the old session.

## 11. Choosing a Window Based on System Requirements

Before choosing, answer:

1. Does the business question require disjoint buckets, a rolling horizon, or activity sessions?
2. Which timestamp is the source of truth: event time, ingestion time, or processing time?
3. Should results be emitted once when the window closes, or updated continuously as provisional results?
4. How late can data arrive, and can previously emitted results be revised?
5. How many concurrent active keys exist, and which keys could become hot keys?
6. By what factor does sliding overlap multiply state and compute?
7. Does the session gap accurately reflect the business concept of "inactivity"?
8. Upon restart, how are window state and timers recovered?

### 11.1. Decision Examples

| Requirement | Starting choice | Rationale |
| --- | --- | --- |
| Total transactions per minute | Tumbling 1 minute | Disjoint buckets, easy to reconcile |
| Average temperature over last 10 minutes, updated every minute | Sliding 10 minutes / 1 minute | Rolling horizon with overlap |
| Continuous active time of a user in an app | Session per user, business-defined gap | Sessions depend on inactivity intervals |
| Count requests in last 60 seconds to alert on bursts | Sliding or rolling counter | Must reflect a moving window |
| Aggregate events by local calendar day | Fixed 1 day with explicit timezone | Boundaries follow the business calendar |

## 12. Common Mistakes

| Mistake | Consequence | Avoidance |
| --- | --- | --- |
| Using processing time for event-time reports | Late events assigned to wrong buckets | Assign windows by event timestamp and handle watermarks |
| Not defining `[start,end)` | Boundary events may be double-counted or missed | Publish clear boundary rules |
| Assigning sliding events only to the nearest window | Missing overlapping windows | Emit every window satisfying `start <= t < end` |
| Choosing too small a slide | Increases state, CPU, and output | Compute overlap `ceil(W/S)` and benchmark |
| Treating session gap as a fixed window size | Session end is wrong when more events arrive | Extend end based on the last event |
| Not handling late events bridging two sessions | Session results split incorrectly | Support merge/correction or define a late policy |
| Deleting state right when emitting on-time result | Cannot revise results during allowed lateness | Retain state until cleanup time |
| Confusing watermarks with a guarantee of no late events | Dropping valid late data | Track late events and allowed lateness |
| Not partitioning state by key | Events from different users get mixed | Use appropriate business keys |
| Leaving key/session state unbounded | Memory grows with many keys or long sessions | TTL, state backend, hot-key handling, and monitoring |

## 13. Window Observability and Testing

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `active_windows` | Number of windows currently retaining state |
| `window_state_bytes` | Memory used by window state |
| `window_events_total` | Number of events assigned to windows |
| `window_firing_total{type}` | Counts of early/on-time/late firings |
| `window_late_events_total` | Number of late-arriving events |
| `watermark_lag_seconds` | Watermark lag as defined by the engine |
| `window_cleanup_total` | Number of window states cleaned up |
| `session_merge_total` | Number of session merges |
| `session_duration_seconds` | Session duration |
| `window_result_revision` | Result revision if the sink supports corrections |

These are illustrative metric names. Never use individual high-cardinality `userId` or `deviceId` values as metric labels; use logs or traces for specific keys.

### 13.1. Test Scenarios

1. Event at exact `windowStart` is included in the window.
2. Event at exact `windowEnd` does not belong to the preceding window under half-open semantics.
3. Sliding events are assigned to all required overlapping windows.
4. Negative/pre-epoch timestamps and non-zero offsets are assigned correctly.
5. Out-of-order events within allowed lateness are handled properly.
6. Events arriving after cleanup are dropped or routed to a late-data branch per policy.
7. Session events spaced closer than the gap are joined; gaps equal to or greater than the threshold create a new session per this lesson's convention.
8. Late events bridging two prior sessions trigger proper merge/correction if supported by the engine.
9. Distinct keys do not share window or session state.
10. Restarts recover window state, watermarks, and timers from checkpoints.

## 14. Practice Exercises

### Exercise 1: Fixed Windows and Boundaries

Fixed window size 5 minutes, offset 00:00, convention `[start,end)`. Determine the window for each event:

```text
10:04:59.999
10:05:00.000
10:09:59.999
10:10:00.000
```

### Exercise 2: Sliding Windows

Sliding window size 12 minutes, slide 4 minutes, offset 00:00. An event arrives at 10:10.

1. List all windows containing the event.
2. What is the maximum number of windows an event can belong to?
3. Compare state cost against a 12-minute tumbling window.

### Exercise 3: Session Windows

A user has event times:

```text
09:00, 09:05, 09:22, 10:10, 10:25
```

Inactivity gap is 30 minutes. Determine the sessions and end times using the convention `end = last event + gap`, where a distance equal to the gap opens a new session.

### Exercise 4: Late Event Merging Sessions

The gap is 10 minutes. A user has two events at 10:00 and 10:18, initially assigned to two sessions. An event at 10:09 arrives late within allowed lateness.

1. After receiving the late event, how many sessions do the events belong to?
2. Why might the engine need to merge state?
3. If earlier session results were already emitted, what must the sink support?

### Exercise 5: Choosing the Time Basis

An event occurs at 10:00, is ingested at 10:03, and is processed at 10:03:02.

1. Which window does the event belong to under event time?
2. What changes under processing time?
3. Which time basis is better suited for revenue reporting by transaction occurrence time, and why?

### Exercise 6: Watermarks and Allowed Lateness

Window `[10:00,10:01)` emitted an on-time result when the watermark passed 10:01. Allowed lateness is 20 seconds. An event with timestamp 10:00:50 arrives when the watermark is 10:01:15.

1. Can the event be accepted?
2. How can the window result change?
3. What happens if the event arrives after cleanup time?

### Reference Answers

- **Exercise 1:** 10:04:59.999 belongs to `[10:00,10:05)`; 10:05:00.000 belongs to `[10:05,10:10)`; 10:09:59.999 belongs to `[10:05,10:10)`; 10:10:00.000 belongs to `[10:10,10:15)`.
- **Exercise 2:** Windows starting at 09:... on multiples of 4 minutes containing 10:10 are `[10:00,10:12)`, `[10:04,10:16)`, `[10:08,10:20)`. An event belongs to at most `ceil(12/4)=3` windows. Sliding updates more state than tumbling; one event contributes to three aggregates instead of one.
- **Exercise 3:** Session 1 includes 09:00, 09:05, 09:22; end = 09:52. Session 2 includes 10:10, 10:25; end = 10:55. The gap 09:22→10:10 is 48 minutes, opening a new session; 10:10→10:25 is 15 minutes, remaining in the same session.
- **Exercise 4:** Event 10:09 is 9 minutes from 10:00 and 9 minutes from 10:18; all three can merge into one session `[10:00,10:28)`. The engine must merge state from the two old sessions. The sink must support correction/retraction, revisions, or upserts by session identity.
- **Exercise 5:** Under event time, the event belongs to the window containing 10:00. Under processing time, it belongs to the window containing 10:03:02. Revenue reporting by transaction time should use event time, paired with watermarks and a late-event policy.
- **Exercise 6:** The event arrives 15 seconds past 10:01, within the 20-second allowed lateness, so it can be accepted per policy. The aggregate can emit a late update/correction. After cleanup, state may already be deleted; the event is dropped, side-output, or compensated per contract.

## Summary

Fixed/tumbling windows partition the timeline into fixed, non-overlapping buckets; sliding windows create overlapping intervals to express a rolling horizon; session windows group events by activity and inactivity gaps, giving them dynamic lengths and allowing merges on late events. Window selection must align with the chosen timestamp, boundary conventions, keys, triggers, watermarks, allowed lateness, and state lifecycle. Windows define which events belong to a group; triggers decide when to emit results. Designing both properly lets a pipeline balance result freshness, data completeness, state overhead, and out-of-order event handling.
