# Count-Based and Time-Based Windows

## Lesson Objectives

In **Dataflow Programming**, many computations aggregate data over clearly bounded groups. A **window** determines which set of records participates together in a computation, such as total revenue over the last 5 minutes, error count per 1,000 consecutive requests, or average temperature per minute.

Two common ways to define windows are:

- **Count-based window:** groups records by record count in the order received by the operator.
- **Time-based window:** groups records by timestamp intervals, typically event time or processing time.

These two types answer different questions. A count window guarantees each group has a fixed number of records; a time window guarantees each group represents a fixed time span. When data rates fluctuate, the number of records in a time window varies; when a source falls silent, a count window may lack enough data to emit a new result.

After this lesson, learners can:

- Explain boundaries and how records are assigned to count windows and time windows.
- Distinguish tumbling, sliding, and session windows.
- Calculate record counts and overlap across windows.
- Distinguish event time, processing time, and ingestion time.
- Explain watermarks, late events, allowed lateness, and window cleanup.
- Choose windows matching business and latency requirements.
- Implement sliding count windows and time windows in Java 17.
- Design state, checkpoints, and boundary-case tests for windows.

## 1. What Are Windows Used For?

A stream can contain continuously arriving events:

~~~text
order-1, order-2, order-3, order-4, ...
~~~

To compute total order value per group, the operator must determine which events belong together. Windows create boundaries so the aggregation knows when to update or emit results.

~~~mermaid
flowchart LR
    S["Event stream"] --> W["Window assigner"]
    W --> A["Window state / aggregate"]
    A --> O["Window result"]
~~~

Examples:

- Every 100 orders, compute the average value of that batch.
- Every 1 minute, compute total requests.
- Every 10 minutes, count unique active users.
- Over the last 5 minutes, count errors per service.

Windows do not necessarily create physical copies of every event. The runtime can maintain aggregated state, references, or buffers depending on the operator and result-update requirements.

### How Do Windows Differ from Micro-Batches?

Micro-batches group data to decide **when to process a batch**. Windows define **which records belong to the same computation group**. One micro-batch may contain multiple windows or portions of multiple windows; an event-time window may also receive events across multiple micro-batches.

For example, a micro-batch running every second may contain events belonging to event-time windows 10:00–10:05 and 10:05–10:10. Micro-batch boundaries do not replace business window boundaries.

## 2. Count-Based Windows

A count window groups data by the order in which records are observed by the operator. It needs no clock to decide when a group has enough data.

### Tumbling Count Window

A **tumbling count window** has size N and slide equal to N. Windows do not overlap:

~~~text
N = 3

Window 1: [r1, r2, r3]
Window 2: [r4, r5, r6]
Window 3: [r7, r8, r9]
~~~

Each record belongs to exactly one window if the stream is processed continuously without a record-dropping policy. Once N records arrive, the operator can emit the result and start the next group.

### Sliding Count Window

A **sliding count window** has size N and slide step S:

~~~text
N = 4, S = 2

Window 1: [r1, r2, r3, r4]
Window 2:       [r3, r4, r5, r6]
Window 3:             [r5, r6, r7, r8]
~~~

When S is smaller than N, windows overlap. A single record can appear in multiple windows. When S equals N, a sliding count window becomes a tumbling count window. When S is greater than N, gaps of records exist between windows that belong to no window.

### Window Index Formulas

Numbering records starting at 1, with window size N and slide S, the k-th window begins at:

\[
start_k = 1 + (k-1)S
\]

and contains records:

\[
[start_k,\; start_k + N - 1]
\]

The first window is emitted once N records are received. Subsequent windows are emitted after every S additional records.

### Size and Slide Examples

| Size N | Slide S | Behavior |
|---:|---:|---|
| 5 | 5 | Tumbling: non-overlapping groups of 5 records |
| 5 | 1 | Sliding: each new record produces a window of the latest 5 records |
| 5 | 2 | Sliding: two consecutive windows share 3 records |
| 3 | 5 | Gapped: some records belong to no window |

### Keyed Count Windows

In multi-customer or multi-partition pipelines, windows are often maintained independently per key:

~~~text
key = customerId
size = 3

customer-A: [A1, A2, A3] -> window A-1
customer-B: [B1, B2, B3] -> window B-1
customer-A: [A4, A5, A6] -> window A-2
~~~

Each key has its own counter and state. Never mix records across keys when the computation requires independent per-key aggregation.

Count windows also depend on the order in which the operator receives records. If multiple producers or partitions are merged concurrently, arrival order may vary across runs. If business order matters, sort or serialize by key/sequence before applying a count window.

## 3. Time-Based Windows

A time window assigns records to a time interval based on timestamps. Unlike count windows, the number of records in each window depends on data arrival rate.

### Tumbling Time Window

A **tumbling time window** has duration T and slide equal to T. Windows are contiguous and non-overlapping:

~~~text
T = 5 minutes

[10:00, 10:05)
[10:05, 10:10)
[10:10, 10:15)
~~~

The notation `[start, end)` means inclusive of the start time and exclusive of the end time. An event timestamped at exactly 10:05 belongs to `[10:05, 10:10)`, not `[10:00, 10:05)`.

Windows are usually aligned to a reference origin (such as the epoch or start of a minute/hour), rather than starting when the first event arrives.

### Sliding Time Window

A **sliding time window** has duration T and slide S:

~~~text
T = 10 minutes, S = 5 minutes

[10:00, 10:10)
       [10:05, 10:15)
              [10:10, 10:20)
~~~

One event can belong to multiple windows. With T=10 minutes and S=5 minutes, an event at 10:07 belongs to both `[10:00, 10:10)` and `[10:05, 10:15)`.

When S is smaller than T, windows overlap. When S equals T, they become tumbling windows. When S is larger than T, time gaps remain uncovered by any window.

If T/S is not an integer ratio, the number of windows an event belongs to can vary depending on the event's position relative to boundaries; use an explicit assigner algorithm rather than estimating visually.

### Session Window

A **session window** groups closely spaced events separated by at most a maximum inactivity gap G. A session ends when no new event arrives within the configured gap:

~~~text
gap G = 5 minutes

Events: 10:00, 10:01, 10:03, 10:12, 10:14

Session 1: [10:00, 10:03]  (next gap 9 minutes > 5 minutes)
Session 2: [10:12, 10:14]  (session still waiting for gap to close)
~~~

Session windows have dynamic boundaries. Late events can bridge two earlier sessions into a single longer session if timestamps and the late-data policy allow.

### Comparing Time Window Types

| Type | Boundaries | Overlaps? | Example |
|---|---|---|---|
| Tumbling | Fixed time intervals, slide = T | No | Total requests per minute |
| Sliding | Duration T, slide S | Yes if S < T | 10-minute average updated every minute |
| Session | Inactivity gap between events | Sessions can merge | User activity session |

## 4. Event Time, Processing Time, and Ingestion Time

Time windows need to know which timestamp assigns events.

| Concept | Timestamp | Meaning |
|---|---|---|
| **Event time** | When the event actually occurred per source data | Suitable for business-time analysis |
| **Processing time** | When the operator processes the event | Easy to implement, reflects runtime observation time |
| **Ingestion time** | When the system ingests the event | Useful for measuring intake latency and operations |

For example, a transaction occurs at 10:04:58 but arrives at the pipeline at 10:06:10 due to network delay:

- An event-time window 10:00–10:05 assigns the transaction to 10:00–10:05.
- A processing-time window may assign it to 10:05–10:10.
- An ingestion-time window may likewise use receipt time 10:06:10.

If reporting revenue by transaction occurrence time, event time reflects the business more accurately. If measuring the load workers actually handled, processing time may be more suitable.

### Clocks and Timezones

Minute/hour windows are usually aligned to UTC or a specified timezone. For calendar day/month windows in local time, note:

- A local day can be 23 or 25 hours long across Daylight Saving Time transitions in DST-observing timezones.
- Store timestamps as instants/UTC; use timezones only to determine business calendar boundaries.
- Week/month boundaries must specify start day and timezone.
- Do not use offset-less local time strings as sole timestamps when data spans multiple regions.

## 5. Watermarks and Late-Arriving Events

Event time does not guarantee events arrive in timestamp order. An older event may arrive after a newer event due to networks, retries, partitions, or offline devices.

A **watermark** is an event-time progress mark used by the runtime to estimate that events prior to that point have mostly been observed. Watermarks help decide when a window can emit results, though they are not absolute proof no late events remain.

~~~mermaid
flowchart LR
    E["Out-of-order events"] --> A["Assign event-time window"]
    A --> W["Watermark"]
    W --> T["Trigger window"]
    T --> O["Emit / update result"]
    O --> L["Late event policy"]
~~~

### Example of Out-of-Order Events

Window `[10:00, 10:05)`:

| Event | Event time | Arrival processing time |
|---|---|---|
| e1 | 10:01 | 10:01:02 |
| e2 | 10:04 | 10:04:03 |
| e3 | 10:02 | 10:06:00 |

e3 arrives after e2 yet still belongs to window 10:00–10:05 in event time. If the window already emitted a result, the runtime needs a late-event handling policy.

### Allowed Lateness

**Allowed lateness** is the duration for which the system keeps retaining state to accept late events after the watermark passes window end.

Example:

~~~text
Window end:       10:05
Allowed lateness: 30 seconds
Cleanup time:     10:05:30
~~~

From watermark 10:05 until before 10:05:30, events belonging to the window can still be accepted and change the result. After cleanup time, state may be deleted and subsequent events are usually dropped or routed to a late-data branch.

Runtimes can emit an on-time result at 10:05 and then emit corrections on late events, or wait until allowed lateness expires before emitting a final result. This is a trigger/output-semantics choice; document it clearly so downstream knows whether a result can be updated.

### Late-Data Policies

| Policy | Behavior | When suitable |
|---|---|---|
| Drop | Discard events arriving after cleanup | Acceptable to drop data outside SLA |
| Side output | Route late events to a separate branch | Auditing or manual handling needed |
| Update window | Update previously emitted results | Sink supports upserts/corrections |
| Reopen window | Reopen window state | State and revised outputs can be managed |
| Replay | Re-run from checkpoint/source log | Exact results required after incidents or very late data |

Do not set allowed lateness excessively high without accounting for state retention. Retaining many windows and keys long-term increases memory and state-backend storage usage.

## 6. Triggers and Window Lifecycle

A window assigner determines which window an event belongs to. A trigger decides when the runtime emits results; these two responsibilities are distinct.

A window can go through these stages:

1. **Create:** the first event initializes window state.
2. **Early firing:** emits provisional results before the watermark reaches window end.
3. **On-time firing:** emits results when the watermark passes end per runtime rules.
4. **Late firing:** emits updates when late events arrive within allowed lateness.
5. **Cleanup:** deletes state once retention expires.

~~~mermaid
flowchart LR
    C["Create window"] --> E["Optional early result"]
    E --> O["On-time result"]
    O --> L["Optional late updates"]
    L --> X["Cleanup state"]
~~~

Not every framework uses these exact names or has all these phases. However, when designing a pipeline, explicitly define whether results emit once or multiple times and when state is disposed.

### Outputs Can Be Updated

If a window already emitted total revenue of 1,000,000 VND and a late event worth 200,000 VND is accepted:

~~~text
on-time result: 1.000.000
late update:    1.200.000
~~~

The sink must know whether this update replaces the previous result or adds 200,000. If it blindly adds while the runtime sends the new total, results will be double-counted. Use `window key + version/revision` or upsert by window identity.

## 7. Count Windows vs. Time Windows: Choosing by Requirement

| Requirement | Count window | Time window |
|---|---|---|
| Exactly N records per group | Suitable | Not guaranteed |
| Aggregations per minute/hour/day | Does not reflect time | Suitable |
| Source with highly variable rate | Group duration varies | Group size varies |
| Source pauses emission | Without N records, no new group emits | Time windows continue advancing |
| Emit results every S records | Sliding count | Needs no clock |
| Revenue by transaction occurrence time | Unsuitable if based purely on arrival order | Event-time window |
| Latest N samples | Sliding count | Sliding time if a time span is needed |
| Activity within a user session | May not capture inactivity gaps | Session window |

### Questions to Guide Selection

- Does the business require N records or a fixed time duration?
- Which timestamp is the source of truth: event time, ingestion time, or processing time?
- How late or out of order can events arrive?
- Should results emit immediately, periodically, or once the window finalizes?
- Can one event belong to multiple windows?
- How long must window state be retained, and can results be updated after emission?
- Must windows be isolated per key, tenant, or partition?

Count and time can be combined in a flush trigger policy, such as flushing at 500 records or 200 ms. However, that is a flush/micro-batch policy; distinguish it from assigning events into event-time windows.

## 8. State and Aggregation Optimization

Window operators usually need state to compute results. How state is stored depends on the aggregation:

| Operation | Typical minimal state | Update on adding an event |
|---|---|---|
| Count | count | Increment by 1 |
| Sum | sum | Add new value |
| Average | sum and count | Add value, increment count |
| Min/Max | Ordered data structure or multiset | Update extremum and evict expired items |
| Distinct count | Set or probabilistic structure | Add seen key |
| Percentile | Sketch/histogram or ordered data | Update statistical structure |

With sliding windows, older events exit the window. Sum and count can be updated by subtracting outgoing events; min/max require a structure supporting deletion of expired items or recomputation.

### Rolling Average Example

Window of the latest 3 values:

~~~text
Input:  10, 20, 30, 40

Window 1: [10, 20, 30] -> average = 20
Window 2: [20, 30, 40] -> average = 30
~~~

You can maintain sum:

~~~text
initial sum = 10 + 20 + 30 = 60
receive 40, evict 10:
new sum = 60 - 10 + 40 = 90
average = 90 / 3 = 30
~~~

There is no need to recompute from scratch if the operator knows the exact entering and exiting elements.

### Keyed Windows and State Cardinality

With 1 million customer keys and multiple open time windows per key, state can become huge. You should:

- Bound active keys/windows.
- Delete state upon cleanup.
- Align TTL with allowed lateness and replay requirements.
- Monitor open windows, state bytes, and late events.
- Choose keys with manageable cardinality; avoid partitioning by near-unique fields unnecessarily.

## 9. Java 17: Sliding Count Window

The example below creates a sliding count window with size N and slide S. Whenever enough records arrive for a new window, the program emits a snapshot of the records in that window.

~~~java
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

record Event(long id, Instant eventTime, long amount) {}

class SlidingCountWindow {
    private final int size;
    private final int slide;
    private long seen;
    private final Deque<Event> records = new ArrayDeque<>();

    SlidingCountWindow(int size, int slide) {
        if (size <= 0 || slide <= 0) {
            throw new IllegalArgumentException("size and slide must be positive");
        }
        this.size = size;
        this.slide = slide;
    }

    void accept(Event event) {
        seen++;
        records.addLast(event);

        while (records.size() > size) {
            records.removeFirst();
        }

        if (seen >= size && (seen - size) % slide == 0) {
            emit(List.copyOf(records));
        }
    }

    private void emit(List<Event> window) {
        long sum = window.stream().mapToLong(Event::amount).sum();
        System.out.printf(
            "count window: ids=%s, sum=%d%n",
            window.stream().map(Event::id).toList(),
            sum
        );
    }
}

public class CountWindowDemo {
    public static void main(String[] args) {
        SlidingCountWindow window = new SlidingCountWindow(3, 1);
        for (int i = 1; i <= 5; i++) {
            window.accept(new Event(
                i, Instant.now(), i * 10L
            ));
        }
    }
}
~~~

With `size=3, slide=1`, the windows contain `[1,2,3]`, `[2,3,4]`, and `[3,4,5]` respectively. Changing `slide=3` produces tumbling count windows. Changing `slide=2` emits the first window at 3 records and then emits again every 2 records.

This example uses a single sequential stream. In distributed systems, a global count window requires defining ordering and cross-partition coordination; otherwise, each partition or key typically maintains its own count window.

## 10. Java 17: Tumbling Event-Time Window with Allowed Lateness

The example below sums values over fixed-length event-time windows. The watermark increases monotonically; late events are still accepted before cleanup time. Only when the watermark passes `end + allowedLateness` does the window emit its final result and remove state.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;

record TimedValue(Instant eventTime, long amount) {}

class EventTimeTumblingSum {
    private final long windowMillis;
    private final long allowedLatenessMillis;
    private final Map<Long, Long> sums = new HashMap<>();
    private long watermarkMillis = Long.MIN_VALUE;

    EventTimeTumblingSum(Duration window, Duration allowedLateness) {
        this.windowMillis = window.toMillis();
        this.allowedLatenessMillis = allowedLateness.toMillis();
        if (windowMillis <= 0 || allowedLatenessMillis < 0) {
            throw new IllegalArgumentException("Invalid window configuration");
        }
    }

    void onEvent(TimedValue event) {
        long timestamp = event.eventTime().toEpochMilli();
        long start = Math.multiplyExact(
            Math.floorDiv(timestamp, windowMillis), windowMillis
        );
        long end = Math.addExact(start, windowMillis);
        long cleanupAt = Math.addExact(end, allowedLatenessMillis);

        if (cleanupAt <= watermarkMillis) {
            System.out.println("Too late: " + event);
            return;
        }

        sums.merge(start, event.amount(),
            (left, right) -> Math.addExact(left, right));
    }

    void advanceWatermark(long newWatermarkMillis) {
        if (newWatermarkMillis < watermarkMillis) {
            throw new IllegalArgumentException("Watermark must not move backwards");
        }
        watermarkMillis = newWatermarkMillis;

        Iterator<Map.Entry<Long, Long>> iterator =
            sums.entrySet().iterator();
        while (iterator.hasNext()) {
            Map.Entry<Long, Long> entry = iterator.next();
            long start = entry.getKey();
            long end = Math.addExact(start, windowMillis);
            long cleanupAt = Math.addExact(end, allowedLatenessMillis);

            if (cleanupAt <= watermarkMillis) {
                System.out.printf(
                    "Final window [%s, %s): sum=%d%n",
                    Instant.ofEpochMilli(start),
                    Instant.ofEpochMilli(end),
                    entry.getValue()
                );
                iterator.remove();
            }
        }
    }
}

public class EventTimeWindowDemo {
    public static void main(String[] args) {
        EventTimeTumblingSum windows = new EventTimeTumblingSum(
            Duration.ofMinutes(5),
            Duration.ofSeconds(30)
        );

        windows.onEvent(new TimedValue(
            Instant.parse("2026-12-06T10:01:00Z"), 100
        ));
        windows.onEvent(new TimedValue(
            Instant.parse("2026-12-06T10:04:00Z"), 200
        ));

        // Watermark passes end 10:05 but not yet cleanup 10:05:30.
        windows.advanceWatermark(
            Instant.parse("2026-12-06T10:05:10Z").toEpochMilli()
        );

        // Event arrives late relative to watermark, yet still within allowed lateness.
        windows.onEvent(new TimedValue(
            Instant.parse("2026-12-06T10:02:00Z"), 50
        ));

        // After cleanup, emit final sum 350 and delete state.
        windows.advanceWatermark(
            Instant.parse("2026-12-06T10:05:30Z").toEpochMilli()
        );
    }
}
~~~

In this example:

- Timestamps are aligned to the epoch and windows are half-open intervals `[start, end)`.
- The 10:02 event arriving after the watermark passed 10:05 is still accepted because cleanup has not arrived.
- When the watermark reaches 10:05:30, the window emits the final sum 350 and removes state.
- The code only emits final results; it does not emit on-time results or corrections before cleanup.

This is an illustrative example for a single simple stream, not a full distributed framework implementation. Production watermarks are typically derived from source/partition progress and require rules for idle partitions, checkpoints, restarts, and out-of-order data.

## 11. Window Testing and Observability

### Cases to Test

1. Count window reaching exact N records and the (N+1)-th record.
2. Sliding count with S=1, S=N, and S>N.
3. Count windows across multiple keys and multiple partitions.
4. Event time at exact `start` and exact `end` of a time window.
5. Events arriving in-order and out-of-order by timestamp.
6. Events arriving before, at, and after cleanup time.
7. Watermarks stalling, advancing steadily, and jumping across multiple windows.
8. Windows receiving no events over a period of time.
9. Session windows bridged by late-arriving events.
10. Restarts before window state emits its final result.
11. Duplicate events redelivered within the same window.
12. Large payloads and growing numbers of keys/windows.

### Invariants to Verify

- Count windows match configured size and slide.
- Tumbling windows do not overlap; sliding windows overlap strictly by slide.
- Time windows use the right timestamp and `[start, end)` convention.
- Watermarks never move backward.
- Post-cleanup events are handled per the late-data policy.
- Window state is only deleted after the defined cleanup time.
- Updated results are not double-counted on retries/replays.
- State and checkpoints restore consistently.

### Metrics to Monitor

| Metric | Meaning |
|---|---|
| `windows_open` | Number of windows currently retaining state |
| `window_records` | Number of records in a window |
| `window_bytes` | State/payload size of windows |
| `window_emit_total` | Number of emitted window results |
| `window_latency_seconds` | Time from event occurrence to window emission |
| `watermark_lag_seconds` | Gap between processing progress and event-time watermark |
| `late_events_total` | Number of late-arriving events |
| `dropped_late_events_total` | Number of dropped late events |
| `window_cleanup_total` | Number of window states cleaned up |
| `duplicate_events_total` | Number of duplicate events detected |

For high-cardinality keyed windows, never use individual keys as metric labels. Use metrics grouped by operator, partition, or outcome; specific keys can be recorded in controlled logs or traces.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using count windows for per-minute reporting | Actual duration of each group shifts with source rate | Use event-time or processing-time windows matching business logic |
| Using time windows when N records are required | Some windows have too few or too many records | Use count windows |
| Confusing event time with processing time | Late events assigned to wrong business windows | Preserve source timestamps and choose time semantics |
| Not specifying timezone | Day/hour reports skew across environments | Align explicitly to UTC or business timezone |
| Treating watermarks as an absolute guarantee | Late events get skipped unexpectedly | Define allowed lateness and a late-data policy |
| Retaining state too long | State backend and memory grow | Cleanup/TTL per contract |
| Emitting corrections while the sink accumulates blindly | Results get double-counted | Upsert by window key/version |
| Copying every record in sliding windows | Memory scales by overlap factor | Incremental aggregation or shared state |
| Not isolating state by key | Customer/tenant data gets mixed | Keyed windows |
| Not checkpointing window state | Restarts lose or miscalculate results | Snapshot state together with source position |

## 13. Applied Exercises

### Exercise 1 — Tumbling Count

There are 17 records and a tumbling count window of size 5. How many complete windows are produced? How many records remain insufficient to form a window? Propose how to handle the remainder when the source ends.

**Hint:** 3 complete windows and 2 remaining records. You can flush a partial window, retain for the next batch, or discard per contract; state the policy explicitly.

### Exercise 2 — Sliding Count

Window size N=4, slide S=2. Write out the first three windows and state how many windows each record belongs to. What changes if S=5?

**Hint:** `[1,2,3,4]`, `[3,4,5,6]`, `[5,6,7,8]`; records in overlapping regions belong to two windows. With S=5, there is a one-record gap between windows.

### Exercise 3 — Tumbling Time

An event has timestamp exactly 12:15:00. With 5-minute `[start,end)` windows, which window does it belong to? If the business timezone is `Asia/Ho_Chi_Minh`, how should the system store timestamps and align windows?

### Exercise 4 — Late Events

A window ends at 10:05, the current watermark is 10:05:10, and allowed lateness is 30 seconds. An event with event time 10:02 arrives at 10:05:20. Is it accepted or rejected? What happens when the watermark reaches 10:05:30?

**Hint:** The event is still within allowed lateness and is accepted; at cleanup, emit the final result per chosen semantics and delete state.

### Exercise 5 — Count or Time?

Design two measurements for an API system: (a) compute the error rate per 1,000 requests, (b) alert if more than 100 errors occur in one minute. Choose the appropriate window type and timestamp for each measurement.

### Exercise 6 — Keyed Windows

A system computes total transactions per `merchantId` every 5 minutes. Identify the key, window type, timestamp, watermark/allowed lateness, sink update semantics, and state cleanup approach. Analyze the impact if the number of merchants grows 10x.

### Pre-Implementation Window Checklist

- Is the window defined by record count or by time?
- Does tumbling, sliding, or session fit the requirement?
- Do size and slide match the business definition?
- Are records assigned by arrival order or by event timestamp?
- Are timezone and `[start,end)` boundaries clear?
- Where do watermarks originate and how are idle partitions handled?
- What are the allowed lateness and late-data policy?
- Are results emitted once or can they be updated?
- Does the sink support upserts/versions to prevent double-counting corrections?
- Is state partitioned by key and cleaned up on schedule?
- Do checkpoints persist window state together with source position?
- Do metrics track open windows, watermark lag, late events, and state size?

Count windows fit when the business defines groups by **record count**. Time windows fit when the business defines groups by **time intervals**. Tumbling, sliding, and session define window shape; event time, processing time, watermarks, and allowed lateness define how real-time data is processed. When these semantics are chosen properly and state is managed across the window lifecycle, a pipeline can aggregate continuous data while controlling latency, memory, and late-arriving results.
