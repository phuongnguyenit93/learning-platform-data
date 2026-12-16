# Late or Out-of-Order Data and Result Update Policies

Stream processing systems receive data continuously, often from many devices, services, or partitions. Events can arrive late or out of chronological occurrence order: a transaction occurring at 10:02 may arrive after a transaction occurring at 10:04. If the engine closes windows too early or the sink only knows how to append, aggregate results can miss data or produce multiple indistinguishable versions.

To handle this properly, a pipeline must distinguish **event time** (when the event occurred), **ingestion time** (when the system received it), and **processing time** (when the operator processes it). The engine uses watermarks to estimate event-time progress, retains state for an appropriate duration, and decides when to emit or update results. The sink needs an explicit contract: emit only final results, upsert new results, or emit retractions to replace old results.

This lesson focuses on late/out-of-order data and result update policies. Event time and processing time are foundational to understanding why an event is considered late; watermarks, windows, triggers, and allowed lateness govern whether the event is still accepted; output modes, replay, and idempotency determine how results are revised and persisted.

## 1. Three Common Time Milestones

An event can pass through multiple timestamps:

1. **Event time:** when the event actually occurred according to the business clock or source.
2. **Ingestion time:** when the system accepted the event into the pipeline or broker/connector.
3. **Processing time:** when the operator actually processes the event.

For example, a sensor measures temperature at 10:00:03, sends the data over the network, and the broker receives it at 10:00:08. Because the consumer is busy, the operator processes it at 10:00:15.

| Time domain | Example value | Meaning |
| --- | --- | --- |
| Event time | 10:00:03 | Sensor recorded the temperature. |
| Ingestion time | 10:00:08 | System received the record. |
| Processing time | 10:00:15 | Operator started processing the record. |

Network and queueing delays create gaps among the three milestones. If the system aggregates temperatures by measurement time, event time is usually the right domain. If measuring consumer load or pipeline queueing time, processing time or ingestion time may be more suitable.

### 1.1. Event time

Event time is tied to data meaning: when a transaction was created, a sensor sampled, a user clicked, or an order was delivered. This time is normally carried in the event payload or metadata.

Event time fits when the business question is:

- How many transactions occurred per minute?
- What was the average temperature in each measurement interval?
- Which session was the user active in?
- Which event occurred before another in business time?

Event time can arrive late, drift, or be invalid if source clocks are inaccurate. The engine cannot automatically repair timestamp quality without correction rules.

### 1.2. Ingestion time

Ingestion time is when the system accepts the event. It is useful for knowing when data entered the platform, measuring source-to-broker latency, or generating reports by arrival time.

Ingestion time does not necessarily reflect when the event occurred. An event re-sent after a disconnect may have a recent ingestion time despite an old event time.

### 1.3. Processing time

Processing time is the clock where the operator executes. It depends on processing speed, queues, resources, backpressure, and scheduling.

Processing time is useful for:

- System monitoring and processing latency.
- Timeouts, periodic schedules, and operational tasks.
- Near-real-time windows when exact business-time reconstruction is unnecessary.
- Measuring how long a task waited or held resources.

If the system stops for 20 minutes and then drains its backlog, processing-time windows can lump old events into the current interval. That may be accurate for measuring consumer load, but wrong for reporting sales by transaction time.

## 2. Choosing the Time Domain by Question

No single time domain fits every problem. Start from the meaning of the result.

| Question | Typically suitable time domain | Reason |
| --- | --- | --- |
| Sales occurring per minute | Event time | Transactions are grouped by occurrence time. |
| How many records per second does the consumer process | Processing time | Measures consumer execution throughput. |
| How long did data take from send to broker receipt | Event time and ingestion time | The difference indicates transmission/ingestion latency. |
| How many users were active in the last 5 minutes by actions | Event time | Reflects actual user behavior. |
| How long did a worker wait for a task | Processing time or monotonic elapsed time | Measures worker operational duration. |
| Event report by gateway receipt time | Ingestion time | The gateway is the source of truth. |

For example, an order is created at 09:58, yet the broker receives it only at 10:04. Sales reporting by event time places the order in 09:55–10:00; intake volume reporting places the order in 10:00–10:05. Both can be right, answering two different questions.

## 3. Timestamps Are Part of the Data Contract

To use event time reliably, the system must specify where the timestamp lives and how it is interpreted.

An event schema might contain:

```json
{
  "event_id": "evt-1042",
  "device_id": "sensor-17",
  "event_time": "2026-12-09T10:00:03.250Z",
  "temperature": 24.8
}
```

The timestamp contract must specify:

- Which field is event time.
- Numeric units if transmitted as numbers: seconds, milliseconds, microseconds, or nanoseconds.
- Time zone and representation format.
- Precision and rounding rules.
- How missing or malformed values are handled.
- Clock source and acceptable skew.
- Whether future or very old timestamps are allowed.

### 3.1. Use Instant/UTC for absolute points in time

In distributed systems, represent absolute instants using timestamps with offsets or UTC. For example, `2026-12-09T10:00:03.250Z` represents an unambiguous instant.

`LocalDateTime` does not inherently contain a time zone or offset. The string `2026-12-09 10:00` can denote different instants without knowing the region. For local business logic, preserve both `ZoneId` or relevant region info.

### 3.2. Daylight Saving Time and local time

Some time zones have daylight saving transitions. A local time can occur twice or not exist at all on transition days. If windows follow local days, define which time zone is used and how shorter/longer days are handled.

Do not blindly add 24 hours to represent "next day" across all time zones. A calendar day can be 23 or 25 hours long in DST regions.

### 3.3. Source clocks and clock skew

Event time is often generated by source devices or services. If a source clock runs fast or slow, timestamps can land in the wrong position on the timeline.

Mitigations:

- Synchronize clocks via NTP or suitable mechanisms.
- Record timestamp provenance and estimated drift.
- Detect timestamps too far in the future or past.
- Do not silently substitute processing time for event time on parse errors.
- Store both event time and ingestion time to investigate skew.

### 3.4. Event time is not a duration clock

To measure elapsed duration within the same process, use a monotonic clock instead of subtracting two wall-clock timestamps that could jump. Event time is usually needed for cross-system alignment or long-term storage; monotonic clocks measure elapsed time within a specific execution scope and do not replace business timestamps.

## 4. Out-of-Order Events

In distributed systems, send order, receipt order, and processing order can differ.

Example event times:

```text
10:00:01  Event A
10:00:04  Event B
10:00:02  Event C
10:00:07  Event D
```

Arrival order is A, B, C, D; event C arrives after B despite occurring before B. This is an **out-of-order event**.

Common causes:

- Multiple producers sending concurrently.
- Network delays or retries.
- Multi-partition brokers.
- Parallel consumers.
- Offline devices catching up on buffered data.
- Events replayed from a log.

If the engine uses only processing time, event C is processed after B and may be counted in a different time window. Event-time processing needs a way to estimate when data for a time interval is reasonably complete.

## 5. Watermarks: Estimating Event-Time Progress

A watermark is an event-time progress signal. A watermark `W` can be understood as the engine assuming that mostly, or per contract, no further events with event time less than or equal to `W` will arrive.

A watermark is not absolute proof that no older events exist. It is a progress mechanism based on assumptions about latency or source characteristics. Events arriving after the watermark can still appear and require a handling policy.

### 5.1. Bounded-out-of-orderness watermarks

A common strategy tracks the maximum observed timestamp minus an allowed out-of-orderness interval:

\[
W = T_{max} - \Delta
\]

Where:

- `T_max`: maximum observed event time.
- `Δ`: expected maximum skew or configured lateness threshold.
- `W`: estimated watermark.

For example, if event time 10:10 has been seen and 2 minutes of out-of-orderness is allowed, the watermark can advance to 10:08.

### 5.2. Watermarks are not equivalent to processing time

Watermarks represent event-time progress, even though the engine may emit watermarks based on processing clocks or received data. When no new events arrive, the watermark may stop advancing. How engines handle idle sources differs by framework and configuration.

### 5.3. Multiple partitions and combined watermarks

If a pipeline consumes from multiple partitions, one partition may race ahead while another lags. Some engines set the combined watermark by the slowest active partition to avoid closing windows prematurely.

This means an idle or stuck partition can stall the entire pipeline's watermark. Some engines support idle-source detection or watermark alignment; exact semantics depend on the framework.

### 5.4. Watermarks trade off latency against completeness

A small out-of-order threshold emits results early but increases the chance of late events. A large threshold waits longer and retains state longer, in exchange for capturing more in-window events before results are considered complete.

| Allowed threshold | Advantage | Cost/risk |
| --- | --- | --- |
| Small | Early results, state can be cleaned up early | Many late events must be dropped or results revised. |
| Large | Covers more delayed events | Increases latency, state, and memory cost. |
| Unbounded | Can wait very long for old data | Cannot clean up bounded state without another policy. |

No single threshold fits every source. Measure the actual lateness distribution and choose per business needs.

## 6. Windows: Grouping Events by Time Intervals

Windows split an unbounded stream into finite groups to compute sums, counts, averages, or detect patterns.

### 6.1. Tumbling windows

Tumbling windows have fixed duration and do not overlap.

Example 5-minute windows:

```text
09:00 ├────────────┤ 09:05
09:05 ├────────────┤ 09:10
09:10 ├────────────┤ 09:15
```

Each event belongs to at most one event-time window (given a specific boundary rule). Suitable for aggregating revenue every 5 minutes or event counts per minute.

### 6.2. Sliding windows

Sliding windows have a separate size and slide interval. Windows can overlap.

Example 10-minute window sliding every 5 minutes:

```text
09:00 ├────────────────────┤ 09:10
09:05           ├────────────────────┤ 09:15
09:10                     ├────────────────────┤ 09:20
```

An event can belong to multiple windows. Suitable for "last 10 minutes, updated every 5 minutes" metrics. State and computation costs can be higher than tumbling windows.

### 6.3. Session windows

Session windows group a key's events as long as the gap between consecutive events does not exceed an inactivity gap. If the user resumes activity within the gap, the session can be extended or merged.

Example 30-minute gap:

```text
User A: 09:00 -- 09:12 -- 09:35       11:00
        <------ session 1 ------>      session 2
```

Session windows have dynamic boundaries. A late event can bridge two sessions that appeared separate, depending on watermarks and allowed lateness.

### 6.4. Window boundaries

DSL/API documentation must clarify whether windows use closed or half-open intervals, e.g., `[start, end)`. With `[09:00, 09:05)`, an event exactly at 09:05 belongs to the next window. Boundary rules must be consistent across engine, sink, and reports.

## 7. Triggers and Result Emission Timing

Windows define which events belong to an interval; triggers define when the engine emits a window's result.

Common trigger types:

- **Event-time trigger:** fires when the watermark passes the window end time.
- **Processing-time trigger:** fires on a processing clock schedule.
- **Count trigger:** fires when enough events arrive.
- **Early trigger:** fires provisional results before the window completes.
- **Late trigger:** fires updates when late events arrive within the allowed interval.

Different engines support different sets of triggers; names and semantics are not identical across frameworks.

### 7.1. Provisional results and final results

With event-time windows, the engine can emit a result when the watermark passes the window end. If allowed lateness remains, a late event can alter the aggregate and trigger another emission. For example, window `[10:00, 10:05)` emitted `count = 2`; later an event with event time 10:03 arrives late and is accepted, making the new true result `count = 3`.

The sink must know whether the second emission replaces or supplements the first. If using append-only writes, two rows `count = 2` and `count = 3` could be misread as two independent results.

The sink needs to know whether the output is:

- **Append-only:** only adds results. Typically fits when emitting once after a window is considered complete and later data is dropped or routed elsewhere.
- **Update/upsert:** emits a new version of the same result, identified by a key such as `(group_key, window_start, window_end)`. The sink replaces the old value with the new value.
- **Retract/changelog:** emits cancellation or reversal information for the previous result, followed by the replacement value. Downstream must understand change record types.
- **Recompute/backfill:** recalculates a time range and overwrites target partitions/records via a separate data-repair workflow.

Output contracts must state the result identifying key, how newer versions are determined, the possibility of duplicates due to retries, and semantics when a window no longer has data. With upsert, sinks should be idempotent by key and version/sequence; with changelogs, downstream must apply retracts in order. If delivery order cannot be guaranteed, appropriate versioning or transactions are needed.

Example changelog for the same window:

```text
UPSERT key=(NORTH, 10:00, 10:05) value={count: 2} revision=1
UPSERT key=(NORTH, 10:00, 10:05) value={count: 3} revision=2
```

Or with a retract model:

```text
RETRACT key=(NORTH, 10:00, 10:05) value={count: 2}
INSERT  key=(NORTH, 10:00, 10:05) value={count: 3}
```

This is illustrative. Actual operation names, keys, and record ordering depend on the framework and sink.

### 7.2. Early results are not completed results

Early triggers are helpful for dashboards needing fast feedback, yet users must know figures can change. UIs and downstream consumers should distinguish provisional from final.

## 8. Late Events and Allowed Lateness

An event is considered late when it arrives after the relevant progress point of its window or after the engine has already emitted results. Exact definitions depend on the engine, watermark, and window lifecycle.

**Allowed lateness** is the period during which the engine continues retaining state or accepting late events after the watermark passes the window end.

Example:

- Window ends at 10:05.
- Watermark has passed 10:05.
- Allowed lateness is 2 minutes.
- The engine keeps retaining state until the cleanup threshold per framework rules.

An event with event time 10:03 arriving at processing time 10:06 may still be accepted to update the window. An event arriving after cleanup may be dropped or routed to a side output.

### 8.1. Late-event policies

| Policy | Behavior | When suitable |
| --- | --- | --- |
| Drop | Discard events that are too late | Old data has little value or state must be bounded. |
| Update | Update already-emitted aggregates | Dashboards or reports accepting changing numbers. |
| Side output/quarantine | Route late events to a separate stream | Need investigation, data repair, or batch processing. |
| Recompute | Recalculate affected windows/partitions | System supports recomputation and sink supports updates. |
| Fail | Reject pipeline or raise error | Lateness violates a strict contract. |

Do not silently drop late events if they affect business outcomes. Measure late-event count and alert when rates exceed thresholds.

### 8.2. Choosing update policies by user requirements

Late-event policy and result-emission policy are closely related, yet separate decisions. A pipeline can accept late events without emitting updates; it can route events to side output for backfill. Conversely, a pipeline can emit early updates before the watermark and emit a final version afterward.

| Need | Suggested approach | What downstream must know |
| --- | --- | --- |
| Closed books, no altering finalized numbers | Wait for watermark, then append final; drop/quarantine late events | Final results do not auto-change; quarantined data needs reconciliation. |
| Near-real-time dashboard | Emit early updates and keep updating on late events | Values are provisional until final point; use stable upsert keys. |
| Report needing accuracy after bounded delay | Retain state for allowed lateness, emit updates/retracts | Sink must support changelogs or upserts and handle idempotent retries. |
| Historical ledger needing fixes for very old data | Route late events to backfill/recompute | Backfill process needs versioning, auditing, and partition replacement. |

Do not pick update mode merely because the framework supports it. Determine whether consumers can handle mutations or only read immutable results.

### 8.3. Allowed lateness incurs state cost

Keeping windows open longer increases state, checkpoint size, and reprocessing overhead. Balance data latency, completeness, and resources.

### 8.4. Late events are not duplicates

A late event can be a valid event never processed before. A duplicate is the same event sent or processed multiple times. The two issues need separate mechanisms: watermarks/lateness for arrival time; event IDs/deduplication for duplicates.

## 9. State in Stream Processing

To compute aggregates per window or key, the engine must store state across events.

Example counting transactions by window and customer:

```text
key = customer_id
window = [10:00, 10:05)
state = { count: 12, total: 850000 }
```

State can include:

- Aggregate accumulators.
- Events buffered to compute results.
- Event-time or processing-time timers.
- Metadata for duplicate detection.
- Versions or cleanup watermarks.

### 9.1. Keyed state

Keyed state isolates state by keys such as `customer_id`, `device_id`, or `account_id`. This lets the engine distribute state and process events of the same key with consistent logic.

### 9.2. Window state

Window state is tied to a specific key and window. Once a window completes and allowed lateness expires, the engine can clean up state. Without cleanup rules, state can grow indefinitely.

### 9.3. State backends and checkpoints

Engines can store state in memory, embedded databases, or remote state stores. Checkpoints save snapshots for failure recovery. State size, checkpoint frequency, and restore duration affect operational performance.

Checkpointing/recovery alone does not solve all external side effects. Sinks require transactions, idempotency, or proper commit mechanisms to prevent duplicate writes during replay.

## 10. How Do Processing-Time Windows and Event-Time Windows Differ?

Suppose an event has event time 09:58 yet arrives at the system at 10:04.

- Event-time window 09:55–10:00 can receive the event if watermark/lateness policy still permits.
- Processing-time window 10:00–10:05 can receive the event based on when the operator processed it.

When a consumer lags, processing-time windows reflect backlog-processing time rather than when business events occurred.

| Property | Event-time window | Processing-time window |
| --- | --- | --- |
| Based on | Event timestamp | Operator processing clock |
| Sensitive to network delay | Yes, needs watermarks/lateness | Less for window assignment, though processing latency still affects it |
| Replay | Reproducible if timestamps and logic are stable | Results can vary with replay speed |
| Late-arriving results | Needs late-event policy | Can be lumped into current window |
| Suitable for | Business reporting by occurrence time | Monitoring, operational tasks, or processing-time needs |

## 11. Java Example with Event-Time Windows

Streaming frameworks have different APIs. The following example illustrates the approach in Apache Flink's DataStream API: extracting timestamps from events, declaring watermarks for bounded out-of-orderness, then grouping by key and tumbling event-time window.

```java
DataStream<SensorEvent> events = env
    .fromSource(source, WatermarkStrategy.noWatermarks(), "sensor-source")
    .assignTimestampsAndWatermarks(
        WatermarkStrategy
            .<SensorEvent>forBoundedOutOfOrderness(Duration.ofSeconds(20))
            .withTimestampAssigner(
                (event, previousTimestamp) -> event.eventTime().toEpochMilli()
            )
    );

DataStream<TemperatureSummary> summaries = events
    .keyBy(SensorEvent::deviceId)
    .window(TumblingEventTimeWindows.of(Time.minutes(5)))
    .aggregate(new AverageTemperatureAggregate());
```

Meaning:

1. `eventTime()` provides the business timestamp of each event.
2. `forBoundedOutOfOrderness` configures the skew bound for the watermark strategy.
3. `withTimestampAssigner` specifies the timestamp field used.
4. `keyBy` partitions state by device.
5. Tumbling event-time windows group events into 5-minute event-time intervals.
6. `aggregate` computes results per device and window.

This code illustrates a common API; exact imports, source setup, accumulator types, triggers, and allowed-lateness settings depend on the Flink version. Check documentation for your version before applying directly.

### 11.1. Do not use receipt time in place of event time

If `withTimestampAssigner` takes the time the consumer received the record, the pipeline is using ingestion/processing-related time instead of the payload's event time. That changes semantics even though the code still compiles.

### 11.2. Handling invalid timestamps

If an event lacks a timestamp or has an out-of-bounds timestamp, pick an explicit policy: reject, side output, quarantine, or audited fallback. Do not substitute `System.currentTimeMillis()` silently, because replays will produce different results.

## 12. Streaming SQL Example by Event Time

Some streaming SQL engines support windowing on an event-time column. Exact syntax depends on the engine.

Example in the style of Spark Structured Streaming:

```java
Dataset<Row> windowedCounts = events
    .withWatermark("event_time", "10 minutes")
    .groupBy(
        functions.window(col("event_time"), "5 minutes"),
        col("device_id")
    )
    .count();
```

Here:

- `event_time` is the business timestamp column.
- `withWatermark` declares the lateness threshold for the engine to manage progress and state.
- `window` groups records into 5-minute intervals.
- `device_id` creates separate groups per device.

A 10-minute watermark does not mean every event more than 10 minutes late is treated identically across all output modes. How late data is dropped, state is cleaned up, and results are emitted depends on Spark version, output mode, and query plan. Follow the semantics of the specific engine.

### 12.1. Tumbling and sliding windows in SQL

An engine may allow declaring:

```sql
SELECT
    window(event_time, '10 minutes', '5 minutes') AS w,
    device_id,
    AVG(temperature) AS avg_temperature
FROM sensor_events
GROUP BY window(event_time, '10 minutes', '5 minutes'), device_id;
```

A 10-minute window with a 5-minute slide. One event can contribute to multiple overlapping windows.

### 12.2. Output mode and sink

With streaming aggregates, the engine can emit append, update, or complete output depending on semantics and sink capabilities. Users must know the window-identifying key, how records are updated, and how the sink handles repeated outputs.

## 13. Replay, Determinism, and Reproducible Results

Replay is re-running stored events to recover state, fix bugs, or recompute results. Event time supports more business-meaningful replay than processing time, though it does not by itself guarantee identical results.

For reproducible replay, you generally need:

- The same set of events and the same event timestamps.
- The same schema version and processing logic.
- Compatible window, time-zone, and watermark rules.
- Deterministic aggregate functions independent of unrecorded environment state.
- Ordering/tie-breaker rules if computations depend on order.
- A sink with appropriate commit or idempotency mechanisms.

### 13.1. Same event time but different arrival order

If the aggregate is pure addition with matching semantics, arrival order may not affect results. If the logic is "take the last event" without a clear tie-breaker, two replays may pick different events when timestamps tie.

Define ordering using event time combined with a sequence number or event ID if business logic requires a total order.

### 13.2. Processing time makes replay hard to reproduce

If windows are based on processing time, a fast replay can lump old events into current windows different from the initial run. Results depend on replay speed and execution time.

### 13.3. Event time and exactly-once are two separate concepts

Event time decides which business time interval an event belongs to. Exactly-once relates to how many times effects are committed during processing and output writes. A pipeline with event-time windows can still write duplicates if the sink or commit protocol lacks the necessary semantics.

## 14. Clock Synchronization, Latency, and Measuring Lateness

Lateness can be measured as the difference between processing/ingestion time and event time, provided units and clocks are aligned.

Example:

\[
Lateness = ProcessingTime - EventTime
\]

This is a practical measurement when both timestamps are normalized to the same timeline. Negative values can indicate a source clock running fast or timestamps in the future.

Useful metrics:

- Event-time lag relative to the watermark.
- Processing latency from ingestion to processing.
- Late event count by window/key/partition.
- Watermark lag and watermark advancement rate.
- Number of windows still holding state and state age.
- Number of records dropped, quarantined, or updated late.

Do not use a single "latency" metric for both event lateness and internal processing time. They need separate names and measurement boundaries.

## 15. Choosing Watermarks and Allowed Lateness Using Data

To select appropriate thresholds:

1. Collect the distribution of differences between event time and ingestion time.
2. Inspect p50, p95, p99, and extreme outliers.
3. Classify sources/partitions with different latency profiles.
4. Determine the acceptable business latency.
5. Estimate additional state and checkpoint overhead from waiting longer.
6. Test drop/update/quarantine on late-event fixtures.
7. Monitor late-event rates and watermark lag after deployment.

For example, if 99% of events arrive within 90 seconds yet one group of devices stays offline for hours, setting a 6-hour watermark for the entire pipeline can retain excessive state. You can split sources, use side outputs, or handle offline data via a separate backfill stream.

## 16. Edge Cases to Specify

A time-streams design must specify behavior for:

- Events without timestamps.
- Malformed timestamps or wrong units.
- Timestamps too far in the future or too old.
- Two events with identical timestamps.
- Events with duplicate IDs.
- Partitions emitting no events for a long time.
- Stalled watermarks.
- Events arriving after window cleanup.
- Sessions bridged by late events.
- DST or local timestamps lacking time zones.
- Replays after logic or schema changes.
- Sinks receiving multiple result versions for the same window.

Each case requires an explicit contract: reject, default, quarantine, update, deduplicate, or handle separately. Do not leave behavior to random scheduling effects.

## 17. Testing Event-Time Pipelines

Streaming time tests must control timestamps and watermarks. Relying solely on `Thread.sleep()` and waiting for real clocks produces slow, unstable tests.

### 17.1. Using simulated time

If the framework provides a test harness or controllable clock, use it to:

- Emit events with deterministic event times.
- Emit watermarks at desired points.
- Control processing time.
- Test timers and triggers.
- Test state cleanup.

### 17.2. Minimum scenario suite

| Scenario | What to verify |
| --- | --- |
| In-order events | Window and aggregate results are correct. |
| Out-of-order events within bound | Events still land in the correct event-time window. |
| Events after watermark within allowed lateness | Results are updated or handled per policy. |
| Too-late events | Dropped, side-outputted, or failed per contract. |
| Duplicate timestamps | Deterministic ordering/tie-breaker and aggregate. |
| Idle partition | Watermark is not stalled indefinitely unexpectedly. |
| Replay | Event-time results reproduce for same input/logic. |
| Checkpoint/restore | State and timers are properly restored. |
| Sink retries | No unintended duplicate side effects beyond contract. |

### 17.3. Property-based testing

For associative, order-independent aggregates, you can shuffle the arrival order of the same event set and verify the final result matches. For aggregates with ordering semantics, generate tied-timestamp cases and check tie-breakers.

### 17.4. Time-zone testing

Include timestamps near midnight, DST transitions, differing offsets, and shorter/longer calendar days. Verify both window construction and result formatting.

## 18. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| Event time is when the consumer receives the event. | That is usually ingestion time; event time represents when the event occurred. |
| Processing time always reflects business time. | It reflects when the operator processed it and is affected by queues/backpressure. |
| A watermark proves no older events remain. | A watermark is progress/an assumption per contract; late events can still arrive. |
| Event time automatically orders all events. | The engine still needs watermarks, state, and out-of-order policies. |
| Allowed lateness is the wait time before processing an event. | It usually specifies how long to keep accepting/updating after the watermark; details depend on the engine. |
| Late events are duplicates. | Late means arriving behind schedule; duplicate means sent/processed repeatedly. |
| A window naturally emits results once. | Triggers, update modes, replay, and sink semantics govern output. |
| Event time guarantees exactly-once. | Exactly-once requires separate state/commit/sink mechanisms. |
| Fast replay matches original processing-time results. | Processing-time windows can shift with replay speed. |
| Increasing watermark delay is always better. | It reduces late events but increases latency and state. |

## 19. Process for Designing an Event-Time Pipeline

1. **Identify the business question:** group by occurrence, receipt, or processing time?
2. **Lock down the timestamp contract:** field, units, time zone, precision, and clock source.
3. **Measure actual lateness:** by source and partition.
4. **Choose windows:** tumbling, sliding, or session; define window boundaries.
5. **Choose watermark strategy:** state assumptions about out-of-orderness and idle sources.
6. **Choose triggers:** event-time, processing-time, early, or late as needed.
7. **Define late-event policy:** drop, update, side output, recompute, or fail.
8. **Design state:** keys, accumulators, TTL/cleanup, checkpoints, and restore.
9. **Define output semantics:** append, update, retract, keys, and idempotency.
10. **Test replay and ordering:** identical inputs must produce results per contract.
11. **Monitor operations:** watermark lag, event lateness, processing latency, state size, and backpressure.
12. **Document limits:** clock skew, maximum lateness, time zones, and behavior when exceeded.

## 20. Connection to Declarative Programming

In declarative stream processing, the author describes how events are grouped, filtering conditions, and time-based aggregations. The engine is responsible for distribution, retaining state, tracking watermarks, and emitting results.

Simply stating "sum every 5 minutes of event time" is not enough to specify all operational behavior. The contract must also specify:

- Which field provides event time and how it is normalized.
- What progress the watermark represents.
- How long late-arriving events are accepted.
- Whether windows emit provisional or final results.
- How the sink handles updates/retracts and replays.
- Under what conditions state is retained and cleaned up.

When these decisions are clearly specified, the engine can optimize execution while preserving the time semantics the application intends.

## Conclusion

Event time represents when an event occurred; ingestion time represents when the system received it; processing time represents when the operator processed it. Choosing the right time domain depends on the business question. For event-time processing, watermarks estimate progress, windows group events, triggers decide emission timing, and allowed lateness governs late data handling.

Watermarks do not provide an absolute guarantee against older events. Timestamps need contracts covering time zones, clock skew, and units; state needs bounds and cleanup; sinks need explicit semantics for updates, replays, and duplicates. Test arrival order, watermarks, late events, checkpoints, and replay using simulated time. When these rules are made explicit, pipelines can process asynchronous data while still producing results faithful to business time.
