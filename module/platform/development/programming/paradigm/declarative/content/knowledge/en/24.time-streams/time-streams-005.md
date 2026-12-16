# Event Time, Processing Time, and Window Aggregation Semantics

## Objectives

After this lesson, you will be able to:

- Distinguish event time, processing time, and ingestion time in a streaming system.
- Explain why events can arrive late or out of timestamp order.
- Choose the timestamp that matches the meaning of the business question.
- Distinguish tumbling windows, sliding windows, session windows, and global windows.
- Explain how events are assigned to windows and how to determine when a window can emit results.
- Understand watermarks, triggers, allowed lateness, and late events.
- Distinguish provisional results, updated results, and final results of a window.
- Manage state, retention, and costs when windows are kept open for a long time.
- Design time-based aggregations and joins.
- Handle clock skew, time zones, daylight saving time, and invalid timestamps.
- Test late data, out-of-order data, and window behavior.

## 1. Why Does Time Matter in Stream Processing?

A streaming system receives continuous events: clicks, payments, sensor readings, logs, order state transitions, or transactions. Each event usually carries a timestamp, yet that timestamp can refer to different moments.

For example, a sensor records temperature at 10:00:05, sends data over the network, and the processing system receives it at 10:00:12. These two times differ by seven seconds.

If the question is "what was the average temperature measured during the minute from 10:00 to 10:01?", the measurement time matters. If the question is "how many messages did the system receive during the minute from 10:00 to 10:01?", the arrival time matters.

A stream engine needs to know which kind of time it is grouping and computing by. Choosing the wrong one can produce technically valid results that answer the wrong business question.

~~~text
Event occurs            Event reaches broker       Operator processes
10:00:05                10:00:12                   10:00:14
    |                         |                          |
    v                         v                          v
Event time              Ingestion time              Processing time
~~~

Time is not merely a field for sorting. It determines which window an event belongs to, when a window emits results, whether late data is accepted, and when state can be released.

## 2. Three Common Time Domains

### 2.1. Event time

Event time is when the event actually occurred according to the emitting source or business domain.

Examples:

- When a customer clicked the purchase button.
- When a sensor recorded a temperature reading.
- When a bank confirmed a transaction.
- When an order transitioned to `PAID`.

Event time is typically carried in the event's payload or metadata. It suits analytics by business occurrence time, but depends on source clocks and how timestamps are assigned.

An event can be generated on an offline device and uploaded minutes later. Event time still reflects when the event occurred, while ingestion time reflects when the system learned about it.

### 2.2. Processing time

Processing time is when the operator or stream processor actually processes the event.

Processing time depends on:

- When the message reaches the worker.
- Network latency.
- Broker backlog.
- Consumer speed.
- Runtime scheduling and load.
- Pauses, retries, or incident recovery.

Processing time is easy to obtain and often suits system monitoring, throughput, or processing SLAs. However, it can change window outputs when the same event is processed at different times due to replays or backlogs.

### 2.3. Ingestion time

Ingestion time is when the event is accepted into an ingestion layer, such as a broker or connector.

Depending on the architecture, ingestion time may be assigned at a gateway, broker, or source connector. It generally falls between event time and processing time, though not necessarily if clocks differ.

Ingestion time is useful for measuring latency from system intake to downstream stages. It can also serve as a fallback when producers do not supply reliable event timestamps.

### 2.4. Comparison table

| Time type | Represents | Suitable for | Limitations |
|---|---|---|---|
| Event time | When the event occurred | Business reporting, historical analysis | Can arrive late, have clock skew, or lack timestamps |
| Ingestion time | When the system received it | Tracking ingestion, measuring intake latency | Does not accurately reflect business occurrence time |
| Processing time | When the operator processes it | Runtime monitoring, near-real-time processing | Depends on load and processing order |

No single time type is best for all pipelines. Choose based on the meaning of the measurement.

## 3. An Event Can Arrive Late or Out of Order

Streams generally do not guarantee events are processed in event-time order.

For example, events generated in order:

~~~text
Event A: eventTime = 10:00:01
Event B: eventTime = 10:00:03
Event C: eventTime = 10:00:02
~~~

Due to networks, partitions, retries, or producers, the processor may receive:

~~~text
A (10:00:01)
B (10:00:03)
C (10:00:02)
~~~

`C` arrives after `B` even though its timestamp is earlier. This is an out-of-order event.

An event with event time 10:00 that reaches the processor only at 10:07 is a late event from the perspective of a pipeline that has already processed past that time.

### 3.1. Causes of out-of-order arrival

- Varying network delays across producers.
- Multiple partitions consumed in parallel.
- Producers resending after timeouts.
- Offline devices syncing historical data.
- Consumer retries or checkpoint recovery.
- Unsynchronized clocks across sources.
- Events traversing multiple intermediate systems.

### 3.2. Broker order does not mean event-time order

A broker may guarantee ordering within a partition by offset, but that does not guarantee monotonically increasing business timestamps. When data is spread across multiple partitions, there is no natural global order unless the system builds an explicit ordering mechanism.

Do not rely on message arrival order to compute event-time windows if business logic requires grouping by occurrence time.

### 3.3. Clock skew

If a producer's clock runs fast or slow relative to real time, event time may fall far in the future or past.

You need to determine:

- How source clocks are synchronized.
- Whether timestamps carry time zones or offsets.
- What maximum acceptable drift is allowed.
- Whether future timestamps are rejected or quarantined.
- Whether both source timestamp and receive timestamp are stored for investigation.

Do not silently replace event time with processing time when timestamps are wrong. Maintain clear provenance and data-correction policies.

## 4. Choosing a Timestamp by Business Question

Before creating a window, identify what the timestamp represents.

For example, a payment system may have:

- `orderCreatedAt`: when the order was created.
- `paymentAuthorizedAt`: when the payment gateway authorized it.
- `paymentCapturedAt`: when funds were captured.
- `eventPublishedAt`: when the producer emitted the message.
- `brokerReceivedAt`: when the broker received the message.
- `processedAt`: when the consumer processed it.

These timestamps are not interchangeable.

If reporting revenue by payment date, use `paymentCapturedAt`. If measuring duration from order creation to payment, both `orderCreatedAt` and `paymentCapturedAt` are needed. If measuring pipeline latency, compare `eventPublishedAt` or `brokerReceivedAt` against `processedAt`.

### 4.1. An event can carry multiple timestamps

Multiple timestamps can be kept with explicit names:

~~~json
{
  "eventId": "evt-901",
  "eventType": "PaymentCaptured",
  "occurredAt": "2026-12-09T10:00:05Z",
  "publishedAt": "2026-12-09T10:00:07Z",
  "receivedAt": "2026-12-09T10:00:12Z"
}
~~~

Avoid naming a generic field `time` if consumers could interpret it in multiple ways. Timestamps require contracts specifying meaning, time zone, precision, and assignment source.

### 4.2. Event time is not commit time

When a business event occurs may differ from when the database transaction commits. For example, a system might record an event with `occurredAt` supplied by the producer, yet commit to the database later.

For auditing, store both business occurrence time and system record time, along with correlation IDs or event IDs.

## 5. What Is a Window?

A window splits an unbounded stream into finite subsets by time or other rules. Each event is assigned to one or more windows so that `count`, `sum`, `average`, `min/max`, or another aggregation can be computed.

For example, counting paid orders per minute:

~~~text
Stream of PaymentCaptured events
             |
             v
       Assign event time
             |
             v
       Group into 1-minute windows
             |
             v
       Count per window
             |
             v
       Emit window results
~~~

Windows allow a continuous stream to be processed using operations over bounded datasets.

### 5.1. Windows have boundaries

A window typically has:

- Start time.
- End time.
- Boundary rules, such as the half-open interval `[start, end)`.
- A key or group if it is a keyed aggregation.
- Aggregate state.
- Trigger and cleanup rules.

Explicitly define which window an event exactly on a boundary belongs to. With half-open window `[10:00, 10:01)`, an event with timestamp `10:01` belongs to the next window.

### 5.2. Event-time windows vs. processing-time windows

Windows can be based on event time or processing time. For the same one-minute length, results differ:

- Event-time windows group events occurring within the same business minute.
- Processing-time windows group events processed by the processor within the same runtime minute.

When consumers accumulate a backlog, processing-time windows can lump many old events into the current minute. Event-time windows still place them in the minute they occurred, provided timestamps are valid and the window is still accepted.

## 6. Tumbling Windows

Tumbling windows are fixed-size, non-overlapping, consecutive windows.

Example one-minute windows:

~~~text
10:00:00       10:01:00       10:02:00       10:03:00
    |--------------|--------------|--------------|
       Window 1       Window 2       Window 3
~~~

Each event belongs to exactly one window when using the same timestamp and boundary rules.

Suitable for:

- Revenue per minute or per hour.
- Requests per minute.
- Daily transaction counts.
- Aggregating telemetry over fixed intervals.

### 6.1. Summing over tumbling windows

Example events:

| Event time | Amount |
|---|---:|
| 10:00:10 | 20 |
| 10:00:35 | 30 |
| 10:01:05 | 15 |
| 10:01:45 | 25 |

With 1-minute tumbling windows:

| Window | Total |
|---|---:|
| `[10:00, 10:01)` | 50 |
| `[10:01, 10:02)` | 40 |

Tumbling windows are easy to explain because each event contributes to only one bucket.

### 6.2. Alignment and offset

Windows can be aligned to epoch, time zone, or a configured offset. If a 5-minute window starts at 10:02 rather than 10:00, results will differ.

The system must publish how windows are aligned. Especially for daily or local-hour reports, handle time zones and daylight saving time.

## 7. Sliding Windows

Sliding windows have a fixed duration but shift by a step smaller than the duration, causing windows to overlap.

Example 10-minute length, 5-minute slide:

~~~text
10:00             10:10
   |-----------------|
          Window A

10:05             10:15
       |-----------------|
              Window B

10:10             10:20
           |-----------------|
                  Window C
~~~

A single event can belong to multiple windows.

Suitable for:

- 10-minute moving average updated every minute.
- Counting activity in the last 5 minutes, emitted every 30 seconds.
- Detecting spikes over sliding intervals.

### 7.1. Cost of overlap

If window duration is 10 minutes and slide is 1 minute, one event can participate in roughly 10 windows. This increases state updates and storage cost.

The smaller the slide relative to the duration, the more frequently results update, though work and state increase.

### 7.2. Sliding windows differ from session windows

Sliding windows are based on fixed duration and step. Session windows are based on gaps between a key's events and can vary in length.

## 8. Session Windows

Session windows group nearby events according to an inactivity gap. When no new event arrives within the gap, the session is considered ended per engine rules.

Example 5-minute gap:

~~~text
User A:
10:00  10:02  10:04              10:15  10:17
  |------ Session 1 ends --------|  |-- Session 2

User B:
10:01  10:03  10:06
  |--------- Session 1
~~~

Session windows are usually keyed by fields such as `userId`, `deviceId`, or `accountId`.

Suitable for:

- Website browsing sessions.
- User activity sequences.
- Device usage sessions.
- Continuous bursts of service interaction.

### 8.1. Sessions can be merged

Suppose two groups of events are initially separated by more than the inactivity gap, forming two sessions. A late event with a timestamp in between can connect the two groups into one longer session.

This makes session windows more complex than tumbling windows: `start`/`end` can change when late events are accepted.

### 8.2. Session gap is a domain rule

A 5-minute gap is not universal. For a news reader app, 30 minutes of inactivity may be reasonable; for a device emitting heartbeats every few seconds, the gap must be shorter.

Choose the gap based on how the business defines a session, then measure the impact of late events and session fragmentation.

## 9. Global Windows and Non-Time Windows

A global window places all events into a single logical scope (or per key) without automatically splitting them into finite time buckets.

Global windows are useful when keeping cumulative state or using custom triggers. Because the window does not naturally end, the engine needs clear trigger and cleanup rules.

Some systems also support count windows, batch windows, or event-count session windows. These are not necessarily based on event time.

Do not use a global window on an unbounded stream without a state-bounding strategy; otherwise memory or the state store can grow without bound.

## 10. Comparing Window Types

| Type | How formed | An event can belong to | Example |
|---|---|---|---|
| Tumbling | Fixed duration, non-overlapping | One window | Total revenue per minute |
| Sliding | Fixed duration, shifted by step | Multiple windows | 10-minute rolling average |
| Session | Gap between events of same key | One session, mergeable | User activity session |
| Global | Single non-terminating logical scope | One global window | Cumulative state with custom trigger |

Choose the window from the business question:

- Need disjoint buckets? Tumbling.
- Need frequent rolling views? Sliding.
- Need to group activity by idle gaps? Session.
- Need custom control over when results emit? Global or custom window/trigger.

## 11. What Is a Watermark?

In event-time processing, the engine must decide when it has received enough data to emit a window's result. However, a stream has no natural signal announcing "no more old events."

A watermark is a time-progress signal, usually indicating the engine believes events with timestamps less than or equal to a threshold will no longer arrive under assumed operating conditions.

For example, `watermark = 10:05` can be understood as the engine considering data up to around 10:05 to have progressed enough to process windows ending before that point under the current policy.

A watermark is not absolute proof that no older events remain. It is an estimation/coordination mechanism based on assumptions about source latency and progress.

### 11.1. Why are watermarks needed?

If the engine waits forever to be certain no late events arrive, it never knows when to emit final results.

If it emits immediately upon seeing the first event of a window, results may miss subsequent events.

Watermarks strike a trade-off among:

- Result latency.
- Data completeness.
- State retention cost.
- Ability to revise results when late events arrive.

### 11.2. Watermarks are not processing time

Processing time is the runtime's current processing clock. A watermark is the event-time progress marker tracked by the engine.

A worker may be running at 10:10 processing time while the watermark is still at 10:03 due to a slow partition. Conversely, the watermark can jump ahead if a source emits data with future timestamps.

### 11.3. Watermarks across multiple partitions

When an operator receives data from multiple partitions or upstream sources, the combined watermark is usually bounded by the slowest source or governed by the engine's watermark alignment/combination policy.

An idle partition can stall the watermark if the engine lacks idle-input detection. Idle timeouts or watermark alignment mechanisms can help, though exact behavior varies by engine.

Monitor watermark lag per partition to detect slow sources or partitions that have stopped emitting events.

## 12. Allowed Lateness and Late Events

Allowed lateness is the period during which the engine continues retaining state or accepting late events after a window's completion threshold has been reached per the watermark.

Example:

- Window: `[10:00, 10:01)`.
- Watermark has passed `10:01`.
- Allowed lateness: 2 minutes.

An event with event time `10:00:45` arriving when the watermark is `10:02` may still be accepted if within the engine's lateness policy.

Once past the allowed period, the event may be:

- Dropped.
- Routed to a side output or dead-letter stream.
- Recorded for offline processing.
- Handled by a separate correction pipeline.

Specific behavior depends on the framework and configuration. Publish this clearly so consumers know whether emitted window results can still change.

### 12.1. Watermarks and allowed lateness do two different jobs

- Watermarks indicate how far the engine has progressed in event time.
- Allowed lateness determines how much longer state is retained and to what extent results can be updated after the watermark.

Watermarks enable windows to begin emitting results. Allowed lateness creates an interval to accept late data and update results.

### 12.2. Late events must be observable

Measure:

- Number of events arriving after the watermark.
- Event-time lag relative to processing time.
- Number of events accepted within allowed lateness.
- Number of events dropped or routed to side output.
- Number of windows updated after initial emission.
- Watermark lag and slow partitions.

A spike in late events may indicate offline producers, broker backlogs, or skewed source clocks.

## 13. Triggers and Multiple Emissions

Window assignment alone does not decide every emission point. A trigger is the rule deciding when a window emits results.

Triggers can be based on:

- Watermark passing end time.
- Processing-time timers.
- Event counts.
- A custom condition or signal.
- Combinations of multiple triggers.

A window can fire multiple times:

1. Early firing: emits provisional results before the window is considered complete.
2. On-time firing: emits when the watermark meets the condition.
3. Late firing: re-emits when accepted late events arrive.

### 13.1. Accumulating and discarding panes

If a window fires multiple times, define what each output means.

**Accumulating mode:** subsequent panes contain the cumulative result of all accepted events in the window.

**Discarding mode:** each pane contains only new data since the previous firing, depending on engine semantics.

Example sum of amounts:

~~~text
Early pane:  total = 100
Late event:  +20

Accumulating:
  Next pane total = 120

Discarding:
  Next pane delta = 20
~~~

Consumers must know whether output is a cumulative total or an incremental delta. If a consumer adds an accumulating pane as a delta, the total will be double-counted.

### 13.2. Outputs need identifiers and versions

If a window can emit multiple times, attach metadata:

- Window start/end.
- Key.
- Pane or revision number.
- Firing type.
- Event-time watermark or processing timestamp.
- Whether the result is final per the contract.

Consumers can use keys and revisions to upsert instead of adding every message as an independent result.

## 14. Example Event-Time Aggregation with Tumbling Windows

Suppose we count `PaymentCaptured` events per minute.

Events:

| Event | Event time | Processing time |
|---|---|---|
| A | 10:00:10 | 10:00:11 |
| B | 10:00:40 | 10:00:45 |
| C | 10:00:30 | 10:02:10 |
| D | 10:01:15 | 10:01:18 |

`C` arrives after `D` in processing time, yet belongs to window `[10:00, 10:01)` in event time.

If the engine only uses processing-time windows, `C` may be placed in the 10:02 bucket. Using event-time windows and an allowed late-event policy, `C` is counted in the 10:00 bucket.

### 14.1. Illustrative progression

~~~text
10:00 window receives A, B
       |
       v
Watermark passes 10:01
       |
       v
Emit on-time count = 2
       |
       v
C arrives with eventTime 10:00:30
       |
       v
Allowed lateness still active
       |
       v
Emit updated count = 3
~~~

Once allowed lateness expires and state is cleaned up, `C` may be dropped or routed to a side output. Hence, an on-time result is not necessarily the final result.

## 15. Window State and Cleanup Lifecycle

Window aggregation requires state to store aggregates per key and window.

Example counting by user and window:

~~~text
State key = (userId, windowStart, windowEnd)
Value     = count
~~~

Each event updates the corresponding state.

### 15.1. State grows with cardinality

State can grow with:

- Number of distinct keys.
- Number of open windows.
- Window overlap.
- Allowed lateness.
- Aggregate size.
- Number of events that must be buffered for computation.
- Number of unclosed sessions.

Sliding windows with high overlap can produce many more state entries than tumbling windows. Session windows can retain state for a long time if keys remain continuously active.

### 15.2. Cleanup

Once a window passes the watermark plus allowed lateness, the engine can clean up state per policy.

Cleaning up too early prevents late events from updating results. Retaining state too long increases storage and memory consumption.

Balance completeness against state cost.

### 15.3. State backends and checkpoints

Stream processors may store state on heap, in local state stores, or in durable storage. Checkpoints/snapshots capture state and source positions for failure recovery.

Checkpointing recovers processing state, but does not automatically solve external side-effect problems. When outputs go to external services, sink semantics, transaction integration, or idempotency are required to avoid duplicates on replay.

## 16. Time-Based Joins

Stream joins must determine which events can match which events and within what time interval.

For example, matching `Click` with `Purchase` for the same user within 30 minutes:

~~~text
Click(user=42, time=10:00)
Purchase(user=42, time=10:18)
       |
       v
Join if same user and within 30-minute interval
~~~

Without a time bound, state might have to hold events indefinitely waiting for a match.

### 16.1. Window join

Window joins only pair events falling in the same window or compatible windows per engine semantics.

Suitable when two streams are aggregated over common time buckets.

### 16.2. Interval join

An interval join specifies a temporal relationship between two events, such as event B occurring between 5 minutes before and 10 minutes after event A.

You must specify:

- Join key.
- Lower/upper time bounds.
- Event time or processing time.
- Late-event handling.
- When state can be cleaned up because no valid match remains possible.

### 16.3. Temporal table join

A stream can be joined with a time-varying dimension table, such as fetching the product price effective at the time an order was created.

If only the current price is read, replaying historical events can produce different results. Temporal joins need versions or validity intervals for dimension data.

## 17. Time Zones, UTC, and Daylight Saving Time

An absolute timestamp and a local calendar time are two distinct concepts.

An instant such as `2026-12-09T10:00:00Z` denotes a unique point in time. A local time such as 17:00 in a region depends on the time-zone rules at that instant.

### 17.1. Store instants, display in time zones

For event streams, generally store absolute timestamps or epoch times under a clear contract. When displaying or generating calendar-based reports, convert to the business time zone.

Example:

- Store `occurredAt` in UTC.
- Report daily revenue in `Asia/Ho_Chi_Minh`.
- Global systems may need per-store or per-customer time zones.

Do not store local date-times without a time zone when a unique instant must be identified.

### 17.2. Daylight saving time

In regions with daylight saving time, a local day may not be exactly 24 hours long:

- Clocks may skip forward over an interval.
- A local hour interval may occur twice.

Consequently, a calendar "day" does not necessarily equal 24 continuous hours. Calendar-day windows should use proper time-zone and calendar boundaries rather than blindly adding 24 hours.

### 17.3. Missing or invalid timestamps

Define rules for when:

- Timestamps fail to parse.
- Timestamps are too far in the future.
- Timestamps are older than retention.
- Timestamps lack time zones.
- Producers send timestamps with different precisions.
- Sources change clocks or schemas.

You can reject, mark quarantined, or apply a published fallback timestamp. Never silently substitute timestamps, as it destroys result explainability.

## 18. Processing-Time Windows Still Have a Place

Processing-time windows fit when the question concerns system behavior at the time data is processed.

Examples:

- How many messages does a worker process per minute?
- What is the actual consumer throughput?
- How many API requests arrive at the gateway during a runtime interval?
- How much backlog is drained each minute?

Processing-time windows are simpler and often emit faster because they do not wait for watermarks or late-event policies.

However, if a consumer stops and restarts, the same event may be processed in a different processing-time window. Therefore, processing-time aggregations do not necessarily reproduce identical results on replay.

## 19. Testing Windows and Time

Time-based tests need control over clocks and event order. Avoid relying on real sleeps, which make tests slow and flaky.

### 19.1. Boundary tests

For window `[10:00, 10:01)`, test events at:

- `09:59:59.999`.
- `10:00:00.000`.
- `10:00:59.999`.
- `10:01:00.000`.

Verify events are assigned to the right window per boundary rules.

### 19.2. Out-of-order and late-event tests

Generate events with processing order differing from event time:

~~~text
A eventTime 10:00:10
B eventTime 10:00:50
C eventTime 10:00:30, arrives after watermark progress
~~~

Verify:

- Whether `C` is accepted or rejected.
- Whether window state is updated.
- Whether output is re-emitted.
- Whether consumers handle revisions properly.
- When state is cleaned up.

### 19.3. Watermark tests

Verify:

- Watermarks advance as sources emit increasing timestamps.
- How a slow partition affects the aggregate watermark.
- How idle partitions are detected.
- Whether future-timestamp events cause watermarks to jump erroneously.
- Whether replay or restore properly recovers watermarks.

### 19.4. Window-type tests

- Tumbling: an event belongs to only one bucket.
- Sliding: an event can belong to multiple buckets.
- Session: gaps create new sessions, and late events can merge sessions.
- Global: state is emitted/cleaned up only according to triggers and policies.

### 19.5. Time-zone tests

Test month/year rollovers, leap days, time-zone offsets, and DST gaps and overlaps if the system serves DST regions.

Use a clock abstraction or the stream engine's test harness to control simulated time.

## 20. Operational Observability

A stream pipeline should monitor:

- Event-time lag relative to processing time.
- Watermark lag per source/partition.
- Late event count and their lateness distribution.
- Number of open windows.
- Window state size.
- State cleanup rate.
- Trigger/firing frequency.
- Output updates after on-time firing.
- Events dropped or routed to side output.
- Checkpoint duration and restore duration.
- Backpressure and source backlog.

These metrics help distinguish late-arriving data issues from slow processors or growing state.

## 21. Common Misconceptions

**"Event time and processing time are the same."** False. Event time refers to when the event occurred; processing time refers to when the runtime processes it.

**"If a message arrives first, the event occurred first."** False. Networks, retries, and partitions can make arrival order differ from event time.

**"A watermark proves no older events remain."** False. A watermark is a progress signal based on engine assumptions and policies.

**"Once a window emits, the result is final."** Not necessarily. Late events can update results within allowed lateness.

**"Tumbling and sliding windows are the same."** False. Tumbling windows do not overlap; sliding windows can place one event in multiple windows.

**"Session windows have fixed duration."** False. Sessions are formed from gaps between events and can change when late events arrive.

**"Allowed lateness automatically handles arbitrarily late events."** False. It has a limit, and the engine may drop or redirect events afterward.

**"Processing-time windows reproduce identically on replay."** Not guaranteed. Processing time depends on actual execution timing.

**"A day is always 24 hours."** False for calendar windows in regions with daylight saving time.

**"Checkpoints guarantee external side effects happen once."** False. Sinks and external side effects require transaction integration or idempotency.

## 22. Window Design Process

When designing a time-based aggregation, follow this sequence:

1. **Write the business question**: group by occurrence time, ingestion time, or processing time?
2. **Choose the timestamp**: define source, time zone, precision, and fallback.
3. **Identify the key**: whole stream, user, account, device, or tenant?
4. **Select window type**: tumbling, sliding, session, or global.
5. **Define boundaries**: start/end, offset, and exact-boundary rules.
6. **Choose aggregate**: count, sum, average, distinct, or custom state.
7. **Define watermarks**: watermark source and slow-partition policy.
8. **Select triggers**: early, on-time, late, or custom.
9. **Set allowed lateness**: based on latency distribution and completeness needs.
10. **Specify output semantics**: accumulating, discarding, revisions, and finality.
11. **Manage state**: retention, cleanup, checkpoints, and memory budget.
12. **Define late-event path**: update, drop, side output, or correction pipeline.
13. **Test concurrency/replay**: duplicates, out-of-order, restarts, and restores.
14. **Monitor operations**: watermark lag, late rate, state size, and output corrections.

## Conclusion

Event time, ingestion time, and processing time describe different points in an event's lifecycle. Choosing the right timestamp is a prerequisite for stream results to answer the right business question. Because events can arrive late or out of order, event-time processing requires watermarks and late-data policies rather than assuming messages always arrive in occurrence order.

Tumbling windows divide time into disjoint buckets; sliding windows create overlapping intervals; session windows group activity by idle gaps; global windows need custom triggers and cleanup. Triggers decide when to emit results, allowed lateness decides how long to keep accepting late events, and accumulation mode decides whether outputs are cumulative totals or incremental deltas.

A reliable window design must clarify timestamps, time zones, window boundaries, watermarks, lateness, state retention, and output semantics. Test boundary events, out-of-order events, late events, replay, and recovery; monitor watermark lag alongside state size to balance completeness, latency, and execution cost.
