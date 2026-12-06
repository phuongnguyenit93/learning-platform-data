# Grace Periods and Handling Late-Arriving Events

In event streaming systems, the order in which records are processed does not always match the order in which events occurred in business reality. Network delays, retries, consumer lag, multiple partitions, and diverse data sources can cause older events to arrive after newer events. Kafka Streams handles this using event-time, stream-time, and window/join **grace periods**.

A grace period defines the extra time after a window ends during which Kafka Streams still accepts out-of-order records to update results. Grace does not make a consumer wait a fixed wall-clock duration before processing records; it extends the point at which a window is considered closed. Using it properly requires distinguishing event-time from processing-time, out-of-order from late, grace from retention, and knowing how to handle records arriving after grace expires.

## 1. Why Can Events Arrive Late?

Suppose an order emits two events:

- `OrderCreated` occurs at 10:00.
- `PaymentAuthorized` occurs at 10:02.

Due to network issues or retries, a consumer may receive `PaymentAuthorized` at 10:03 yet only receive `OrderCreated` at 10:07. Relying solely on record arrival time would wrongly conclude that payment happened before the order was created.

Common causes:

- Producer retries after timeouts or lost connections.
- One partition reading/writing slower than another partition.
- Consumers paused, rebalancing, or stalled on a slow record.
- CDC connectors reading transaction logs behind database commits.
- Events passing through multiple services, queues, or retry topics.
- Skewed server clocks or incorrectly generated business timestamps.
- Batching/buffering causing older records to be published after newer ones.

For time-based aggregations, if an event arrives after a window's result was already treated as complete, Kafka Streams needs a rule to decide whether to update the result. The grace period is part of that rule.

## 2. Event-Time, Processing-Time, and Stream-Time

These three time concepts are distinct:

| Time Type | Meaning | Example |
|---|---|---|
| Event-time | When the event actually happened according to business data | `occurredAt=10:02` in payload |
| Processing-time | When the application actually processes the record | Consumer processes record at 10:07 |
| Stream-time | Time progression driven by record timestamps Kafka Streams has observed in a task | Task has seen a max record timestamp of 10:08 |

Kafka Streams uses record timestamps to drive windows and joins. These timestamps are supplied via `TimestampExtractor`, which by default reads the Kafka record timestamp. If producers use `CreateTime`, timestamps are typically set by producers; if topics use `LogAppendTime`, brokers attach append times. Both can differ from business event-time.

Stream-time is a logical stream-processing concept, not a wall-clock timer. It advances when a task processes a record with a higher timestamp than before. Without new records, stream-time stands still even while real time continues passing.

For tasks processing multiple input partitions, timestamps from one partition can affect the task's shared stream-time. A partition with rapidly advancing timestamps can push the task's windows to close while another partition still holds unread older events.

## 3. How Do Out-of-Order and Late Events Differ?

An **out-of-order event** is an event whose event-time is earlier than another event already processed. It is not necessarily discarded. If the corresponding window is still within its grace period, Kafka Streams can still accept it.

A **late event** in windowed operations is an event arriving once stream-time has passed the window end plus grace period. When the window closes per stream-time, the record can no longer update that window and may be dropped from the windowed operator branch.

Example 5-minute window from 10:00 to 10:05, 1-minute grace:

- Event timestamp 10:04 arriving when stream-time is 10:05:30: can still be accepted.
- Event timestamp 10:03 arriving when stream-time has passed 10:06: the window's grace has expired; the event is too late for that window.

The deciding factor is stream-time, not merely the machine's current wall clock. A record with a timestamp lower than stream-time is out-of-order yet still within grace; a record arriving long after wall-clock time is not necessarily late if stream-time has not advanced far enough.

## 4. How Does the Grace Period Work?

For a window ending at `windowEnd`, the grace period permits late-arriving records for an interval past `windowEnd`. A window is only considered closed once stream-time crosses the `windowEnd + grace` boundary according to the windowed operator's semantics.

```text
Window:       10:00 ---------------- 10:05
                                      |
                                      +---- 1 min Grace ----+
                                                           10:06

Stream-time: 10:04       10:05:30       10:06:30
               |             |              |
               |             |              +-- Window closed
               |             +-- Events within grace can be accepted
               +-- Window still open
```

Grace is not a consumer sleep duration. Kafka Streams still processes records immediately upon fetching them; grace solely governs whether window state accepts updates or has closed.

Grace periods are configured per window/join operation. Two operations within the same topology can have different grace periods due to differing latencies and business requirements.

## 5. Example Calculating Results with Windows and Grace

Suppose an application counts orders by key in 5-minute tumbling windows with a 1-minute grace. The first window is `[10:00, 10:05)`.

| Processing Order | Record Event-Time | Stream-Time After Processing | Outcome |
|---:|---|---|---|
| 1 | 10:01 | 10:01 | Updates window 10:00–10:05 |
| 2 | 10:04 | 10:04 | Updates same window |
| 3 | 10:05:30 | 10:05:30 | Previous window still within grace |
| 4 | 10:03 | 10:05:30 | Out-of-order yet accepted within grace |
| 5 | 10:06:30 | 10:06:30 | Stream-time passes window closure mark 10:06 |
| 6 | 10:02 | 10:06:30 | Too late for window 10:00–10:05; does not update it |

Record 4 arrives after the 10:05:30 record yet is still accepted because the window has not closed. Record 6 carries a timestamp inside the old window but is processed after stream-time exceeded grace, so it is excluded from that window's result.

This example illustrates tumbling windows. For hopping, session, and join windows, window boundaries and how records map to one or more windows differ.

## 6. Configuring Grace for `TimeWindows`

In the modern Kafka Streams DSL, size and grace can be declared directly with `TimeWindows.ofSizeAndGrace()`:

```java
KTable<Windowed<String>, Long> orderCounts = orders
        .groupByKey(Grouped.with(Serdes.String(), orderSerde))
        .windowedBy(TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)))
        .count(Materialized.as("orders-count-by-window"));
```

In this example:

- Window size is 5 minutes.
- Grace is 1 minute after window end.
- Records arriving within grace can update the aggregate.
- Records arriving after window closure are excluded from that aggregate.
- The result is a `KTable` keyed by `Windowed<String>` because each key spans multiple windows.

Window APIs evolved across Kafka Streams versions. Older releases used different builder APIs or separate no-grace methods. Use the Javadoc matching your exact dependency; do not mix legacy `TimeWindows` examples with modern APIs.

### Tumbling Windows

Tumbling windows are contiguous, non-overlapping intervals. Each event timestamp maps to one window based on size boundaries.

```text
10:00       10:05       10:10       10:15
  |-----------|-----------|-----------|
   Window 1    Window 2    Window 3
```

Grace is measured after each window ends. An event at 10:04 belongs to Window 1, yet if it arrives after stream-time has closed Window 1, it does not update Window 1's aggregate.

### Hopping Windows

Hopping windows have separate size and advance parameters, so one event can belong to multiple windows. Grace applies independently to each window the event belongs to. An event may still be valid for a newer window while already too late for an older window.

Example 10-minute window size, 5-minute advance:

```text
10:00             10:10
  |-----------------|
       10:05             10:15
         |-----------------|
              10:10             10:20
                |-----------------|
```

When handling late events, do not assume a record maps to only one window when using hopping windows.

## 7. Grace for KStream-KStream Joins

A KStream-KStream join pairs two records with the same key when their timestamps satisfy the join window condition. Grace allows out-of-order records to participate for a period after the join window closes.

Example:

```java
KStream<String, OrderPlaced> orders = builder.stream(
        "orders",
        Consumed.with(Serdes.String(), orderSerde));

KStream<String, PaymentAuthorized> payments = builder.stream(
        "payments",
        Consumed.with(Serdes.String(), paymentSerde));

KStream<String, OrderPayment> joined = orders.join(
        payments,
        (order, payment) -> new OrderPayment(
                order.orderId(), payment.paymentId()),
        JoinWindows.ofTimeDifferenceAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)),
        StreamJoined.with(Serdes.String(), orderSerde, paymentSerde));
```

Here:

- The join window allows two events with the same key to have timestamps differing by up to 5 minutes.
- A 1-minute grace permits late records while the window remains open.
- Both inputs must still be co-partitioned so same-key records execute in the same task.
- Records outside the time difference or arriving past grace do not produce join matches for that window.

Grace does not extend the business time distance between two events. If an order occurs at 10:00 and payment at 10:20, a 1-minute grace does not make them a valid match in a 5-minute join window. Grace handles arrival order; the join window handles event-time separation.

### Left/Outer Joins and Unmatched Emission Timing

In left/outer KStream joins, unmatched results must wait long enough to give the opposite side a chance to arrive. Grace affects when windows close and when unmatched results can be emitted. Increasing grace delays unmatched emissions in exchange for giving late records more time to pair.

Do not set overly long grace if downstream consumers need fast responses. Balance actual event delays against how long the system waits before declaring an event unmatched.

## 8. Grace for `SessionWindows`

Session windows group same-key events into a session based on an inactivity gap. If no idle period between two events exceeds the gap, they belong to the same session. When a late event arrives, it can bridge or extend an existing session—even merging two earlier sessions.

In Kafka Streams versions that support it, inactivity gap and grace can be configured using APIs such as `SessionWindows.ofInactivityGapAndGrace(...)`. Exact API names and availability depend on the Kafka Streams version.

Logic example:

```text
Inactivity gap = 10 minutes
Grace          = 6 minutes

Event A: 10:00
Event B: 10:08  -> same session as A
Event X: 10:12  -> another record advances stream-time
Event D: 10:11  -> arrives out-of-order; session A-B still within grace
Event C: 10:20  -> 9 minutes after D, can extend the same session
```

Session windows have dynamic boundaries because new events can extend or merge sessions. Therefore, do not mechanically apply fixed `windowEnd` math like tumbling windows; verify session close/grace semantics for your API version.

## 9. Grace Period vs. State Store Retention

Grace dictates how long a windowed operation accepts late events. Retention dictates how long window state stays in the store for processing and queries.

These two concepts are related yet distinct:

| Property | Purpose | If Set Too Low |
|---|---|---|
| Grace period | Defines accepted lateness after window end | Records arriving past boundary are dropped from window |
| Window store retention | Keeps state/window data in the store | Needed state can expire or configuration becomes invalid |
| Changelog retention | Keeps state store recovery data in Kafka | Can impair state restoration if retention is inadequate |

For window stores, retention must cover at least window size plus grace per Kafka Streams requirements. You can configure retention explicitly via `Materialized.withRetention(...)`:

```java
KTable<Windowed<String>, Long> counts = orders
        .groupByKey(Grouped.with(Serdes.String(), orderSerde))
        .windowedBy(TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5),
                Duration.ofMinutes(1)))
        .count(Materialized.<String, Long, WindowStore<Bytes, byte[]>>as(
                        "orders-count-store")
                .withRetention(Duration.ofHours(1)));
```

One-hour retention in this snippet is illustrative only. Do not set unlimited retention to "compensate" for a small grace period; large state increases disk usage, changelog traffic, and restore times. Choose retention based on query requirements, recovery time, and store semantics.

## 10. `TimestampExtractor` Determines Event-Time

Grace is meaningful only when input timestamps are accurate. If producers send publish time instead of business time, Kafka Streams computes windows by publish time and may fail to recognize genuinely late events.

Example event with an `occurredAt` field:

```java
public final class OrderTimestampExtractor implements TimestampExtractor {

    @Override
    public long extract(ConsumerRecord<Object, Object> record,
                        long partitionTime) {
        if (record.value() instanceof OrderEvent event
                && event.occurredAt() != null) {
            return event.occurredAt().toEpochMilli();
        }

        // Fallback policy must be chosen explicitly per data contract.
        return record.timestamp();
    }
}
```

Configuration:

```java
props.put(
        StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
        OrderTimestampExtractor.class.getName());
```

Falling back to the Kafka record timestamp is an illustrative choice only. If business timestamps are mandatory, reject or quarantine records with missing/invalid timestamps rather than falling back silently. Do not use `Instant.now()` for bad events, as every retry generates a new timestamp and makes old records look brand new.

Rules to standardize:

- Record timestamps in UTC or with explicit timezones.
- Define precision (milliseconds, microseconds) and conversion rules.
- Validate negative, null, far-future, or overly stale timestamps.
- Do not trust untrusted client timestamps if clients could spoof windows.
- Keep `occurredAt`, `publishedAt`, and broker append time separate if latency analysis is required.

## 11. Stream-Time Can Advance Faster Than One Partition

In a task with multiple input partitions, newer timestamps from one partition can advance stream-time. If another partition lags or temporarily has no data, older events from that partition may be treated as late once finally processed.

Example:

- Partition 0 has emitted an event timestamped 11:00.
- Partition 1 holds a record timestamped 10:45 delayed by consumer/network lag.
- The task processes the 11:00 record first, advancing stream-time.
- When the 10:45 record is read, some of its windows may already be past grace.

This is why proper partitioning, producer timestamps, and consumer throughput matter. If events for the same entity require ordering, use stable keys so an entity's events land in the same partition; however, multi-input joins still require co-partitioning and can be affected by other partitions in the same task.

### `max.task.idle.ms` and Waiting on Input Partitions

In supported versions, Kafka Streams provides `max.task.idle.ms` so a task can wait briefly when an input partition temporarily lacks records, reducing the risk of prematurely processing records from another input. This setting can improve multi-input alignment at the cost of increased latency.

`max.task.idle.ms` does not replace the grace period:

- Grace decides whether windows/joins still accept late records.
- `max.task.idle.ms` governs how long a task waits for input data when coordinating multiple partitions.
- Both must be chosen based on latency, skew, and real delays.

Do not set `max.task.idle.ms` infinitely high to hide a lagging partition. Address root causes such as broker/network issues, partition skew, or consumer throughput.

## 12. How Large Should the Grace Period Be?

Grace should be grounded in observed event lateness distributions, not guesswork. You can measure:

```text
lateness = processing_time - event_time
```

This is a simple observability signal; it does not exactly equal stream-time lag relative to event-time, yet it illuminates end-to-end delay distributions. Measure by source, partition, event type, and peak traffic periods.

One selection process:

1. Collect lateness during normal operation and during incidents.
2. Compute p50, p95, p99, and operationally meaningful maxima.
3. Determine the lateness level the business wants to accommodate.
4. Pick a grace covering the target lateness plus margin for variance.
5. Estimate state store, retention, changelog, and result-emission latency costs.
6. Test with replayed/out-of-order events and confirm late-drop rates.
7. Monitor post-deployment and adjust if distributions shift.

Example:

| Lateness Distribution | Reference Grace | Trade-off |
|---|---|---|
| Mostly under 2s, p99 under 10s | Tens of seconds | Fast results, smaller state |
| p99 around 2 minutes | 2–3 minutes per SLA | Accepts most delayed events, delayed window results |
| Batch/retries delayed 30 minutes | May need tens of minutes or backfill strategy | State and latency rise sharply; consider separate correction pipeline |

Numbers are illustrative only. Large grace cannot solve events delayed by hours/days or bad timestamps; those cases require replay/backfill or correction workflows.

## 13. Result Latency and Costs of Large Grace Periods

The larger the grace, the longer Kafka Streams keeps windows eligible for late events. This affects:

- State stores retain more open windows.
- Changelog topics generate more data and require matching retention.
- Final window results are confirmed later.
- Outer/left joins wait longer before emitting unmatched results.
- Suppression until window close holds results longer.
- Restore/rebalances take longer with larger state.

Do not set huge grace periods solely to avoid dropping events. If events can arrive hours late while most results are needed in seconds, split the pipeline:

- A real-time stream using short grace to meet SLAs.
- A reconciliation/backfill stream processing severely delayed data and emitting corrections/upserts.

This design keeps real-time results fast while preserving a correction mechanism for SLA-exceeding late data.

## 14. Suppression and Final Window Results

With aggregations, `KTable` can emit an update whenever state changes. If downstream only needs the final result once a window closes, `Suppressed.untilWindowCloses(...)` can be used in matching topologies:

```java
KTable<Windowed<String>, Long> finalCounts = counts.suppress(
        Suppressed.untilWindowCloses(
                Suppressed.BufferConfig.unbounded()));
```

Suppression holds results until the window closes per stream-time/grace semantics. If grace is long, final results are delayed accordingly.

`BufferConfig.unbounded()` in this snippet has no buffer memory limit and risks memory growth. In production, consider bounded buffers, spill-to-disk if supported by your API/version, and full-buffer policies. Suppression controls final emission timing; it is not a mechanism to catch all late events or forward them to a DLT.

## 15. What to Do with Events Arriving After Grace?

When a record is too late for a windowed operation, Kafka Streams does not automatically create a business DLT record for every late event. The record may be ignored by that window/join operator; other branches earlier in the topology can still process the record depending on topology structure.

Several strategies exist:

### Accept Drops with Observability

If business rules permit discarding overly late events, measure late record counts and ratios, log essential metadata, and alert above thresholds. Never log full sensitive payloads.

### Persist Raw Events Before Window Operations

Write a raw/audit stream copy to an archival topic before windowed aggregation. This topic provides a source for backfills and investigations. Provision suitable retention, ACLs, and storage costs.

### Branch Out Lateness Checks

To route late events to a separate topic, build classification logic matching the exact timestamp/window semantics prior to the window operator—for example, a Processor API node with state/stream-time awareness. Ensure the classification logic mirrors actual windows; comparing against `Instant.now()` is not equivalent to stream-time.

### Correction or Backfill

For late yet business-critical events, run a separate remediation pipeline: read raw events, recompute results, or emit correction/upsert events. Downstream must support idempotency/versioning so corrections do not overwrite newer results.

### State Rebuild

For large historical recalculations, run a Kafka Streams application with a distinct `application.id` to rebuild state/output from archival storage. Write output to a new topic or coordinate a cutover; avoid running two applications writing concurrently into the same business topic without merge rules.

## 16. Replay Does Not Automatically Make Events Non-Late

Replaying an old event into the same topology does not guarantee acceptance. If stream-time has already moved past `windowEnd + grace`, replayed events remain too late.

When replaying/backfilling:

- Decide whether replay uses the same `application.id` or a separate one.
- Decide whether old state stores/changelogs are reused or rebuilt.
- Determine whether output topics will receive duplicates.
- Keep event IDs and source positions stable so downstream can deduplicate.
- For historical recalculations, use a separate topic/output, reconcile, and cut over.
- Never reset production offsets just to test a replay without a state and output recovery plan.

A common pattern runs backfills with a new `application.id` and new output topic, then reconciles and cuts over. This isolates recalculation state from the live real-time application.

## 17. Distinguishing Grace, Window Size, Retention, and Retry

| Concept | Question Answered | Does Not Mean |
|---|---|---|
| Window size | Within what event-time span can two events be grouped/joined? | How long a consumer waits before processing |
| Grace period | How long after window end are late events accepted per stream-time? | Extending the event-time distance between two records |
| State store retention | How long are state/window data retained? | Allowing infinitely late events |
| Retry/backoff | After a processing error, how long and how often to retry? | Making an old event timestamp new |
| `max.task.idle.ms` | How long a task waits for another input partition to align processing? | Replacing grace or fixing partition skew |

Example: 5-minute window, 1-minute grace, 10 retries. If a record's event-time falls in a closed window, retrying the consumer 10 times will not reopen that window. Processing that event requires backfill/correction or raising grace in a controlled deployment.

## 18. Monitoring Late Events and Stream-Time

Metrics to observe:

| Metric/Signal | Purpose |
|---|---|
| Event-time lateness p50/p95/p99 | Understand event delay relative to processing time |
| Dropped/late records | Measure records excluded due to grace or related errors |
| Stream-time per task | Identify how far event-time has progressed per task |
| Input partition lag | Detect slow partitions increasing out-of-order arrivals |
| Processing rate and latency | Detect slow processors or downstream bottlenecks |
| Window store size/changelog traffic | Assess state cost when increasing grace |
| Join unmatched/late results | Detect asymmetric arrival delays between two streams |
| Suppression buffer size | Monitor results awaiting window closure |

Exact Kafka Streams metric names vary by version and sensor scope. Check the metric catalog for your exact release and exporter. Do not anchor dashboards on guessed metric names; add application metrics recording `eventTime`, `processingTime`, `taskId`, topic/partition, and accept/drop decisions.

Logs should contain event ID, event timestamp, record timestamp, topic, partition, offset, task/application ID, and disposition. Avoid high-cardinality metric labels like event ID or customer ID.

## 19. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Old event fails to update aggregate | Stream-time passed `windowEnd + grace` | Check stream-time and grace; use correction/backfill if critical |
| Events still dropped after raising grace | Bad timestamps, delays beyond new grace, or task stream-time advancing fast | Check `TimestampExtractor`, lateness distribution, and partition skew |
| Consumer lag is low yet window outputs are delayed | Long grace or suppression waiting for window close | Review window/grace/suppression and output SLAs |
| Windows never close | No new records advancing stream-time | Understand stream-time is not wall-clock; consider wall-clock punctuation or custom logic if real-time emission is needed |
| Events from slow partition marked late | Another partition in the task advanced stream-time first | Inspect partition lag/skew, keying, and `max.task.idle.ms` |
| Raising grace spikes disk/memory | More windows retained longer | Size store/retention, cap grace near p99, and split backfills |
| Join produces no pairs despite matching keys | Event-time difference exceeds join window | Inspect timestamps, join window, and grace separately |
| Outer join emits unmatched too late | Long grace or stream-time not reaching closure mark | Evaluate latency and stream-time progression |
| Replayed events still dropped | Replay runs against already-advanced state/stream-time | Use new application ID/state or backfill workflow |
| Data corrupted by falling back to current time | Old events turned into new events | Use valid business timestamps or quarantine bad timestamps |

## 20. Checklist for Choosing Grace and Handling Late Events

**Timestamps and Partitions:**

- Define which timestamp is event-time and who generates it.
- Use explicit UTC/timezones and standardize precision.
- Validate null, negative, overly old, or anomalous future timestamps.
- Keep keys stable so events for the same entity hit the same partition.
- Monitor partition lag and skew across inputs.

**Windows and Grace:**

- Choose window size according to business time intervals.
- Measure p95/p99 lateness before choosing grace.
- Explicitly configure grace for every window/join.
- Remember grace handles arrival order, not expanding join time differences.
- Set state store retention to cover window plus grace.
- Evaluate suppression and final-result emission latency.

**Late-Event Policy:**

- Decide whether post-grace events are dropped, audited, quarantined/DLT, or corrected.
- Retain raw events if backfill capability is required.
- Never assume retries make old events valid again.
- Use isolated application IDs/state/outputs for historical rebuilds when appropriate.
- Ensure downstream consumers are idempotent and handle versioned corrections.

**Operations:**

- Monitor lateness, late/drop counts, stream-time, and partition lag.
- Monitor state stores, changelogs, suppression buffers, and restore times.
- Test out-of-order, late-within-grace, late-past-grace, and idle-partition scenarios.
- Test replay/rebuilds and reconcile outputs against sources.
- Verify APIs/metrics against your exact Kafka Streams version.

## 21. Key Takeaways

Event-time describes when a business event occurred; processing-time is when the application processed it; stream-time advances with record timestamps observed by a task. Out-of-order events are not automatically dropped: as long as the window remains within grace, they can update results. Events become too late for a window only after stream-time crosses the `windowEnd + grace` boundary.

A grace period is not a pre-processing wait timer, nor does it widen join timestamp distances. Window size determines which events belong to a window/join; grace permits delayed events; retention preserves state; retries handle execution failures. Choose grace based on lateness distributions and SLAs while sizing state stores and changelogs accordingly. For post-grace events, establish clear policies—observable drops, raw archival, corrections, or backfills; replaying onto already-advanced state will not automatically accept old events. Designing timestamps, partitioning, windows, grace, and late-event policies together ensures Kafka Streams delivers accurate results under out-of-order delivery.
