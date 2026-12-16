# Event Time and Processing Time

In **dataflow programming**, data is typically processed as a stream of events. An event may be generated on a device, travel over a network, sit in a broker, and wait in a queue before reaching an operator. Therefore, the time when an event actually occurred and the time when the system processes it are often different.

Two key concepts are **event time** and **processing time**:

- **Event time** is the point in time when an event occurred according to the timestamp attached to the data or the emitting source.
- **Processing time** is the point in time when an operator actually processes the event on the system.

In addition, many pipelines also have **ingestion time** — the point in time when the system ingests the event. Distinguishing these three timestamps helps design windows, compute latency, handle out-of-order events, and decide when aggregated results can be finalized.

This lesson explains how different time notions affect data windows, watermarks, late events, replay, and result reproducibility, with Java illustrations.

## 1. Why Does an Event Have Multiple Timestamps?

Suppose a sensor records temperature at 10:00:04. The device loses connectivity for a few seconds and sends the data to the gateway at 10:00:14. The broker receives the event at 10:00:15, and the operator processes it at 10:00:18.

| Milestone | Timestamp | Meaning |
| --- | --- | --- |
| Event time | 10:00:04 | The sensor measures the temperature |
| Ingestion time | 10:00:15 | The system ingests the event |
| Processing time | 10:00:18 | The operator performs processing |

If the system groups by processing time, the event may fall into the 10:00:10–10:00:20 window. However, if the goal is to report actual temperature by measurement time, the event must belong to the 10:00:00–10:00:10 window.

```mermaid
flowchart LR
    E["Event occurs<br/>10:00:04"] --> N["Network / buffer delay"]
    N --> I["Ingested<br/>10:00:15"]
    I --> Q["Queue / scheduling delay"]
    Q --> P["Processed<br/>10:00:18"]
```

Network delay, brokers, queues, backpressure, and the scheduler pull these timestamps apart. A pipeline needs to choose the right time notion for each business objective.

## 2. Event Time

**Event time** describes when an event occurred in the business domain. The timestamp is usually generated at the source or determined at the point where the event originated.

Examples:

- The time a customer clicks the place-order button.
- The time a sensor records a temperature reading.
- The time a transaction is confirmed in a payment system.
- The time a device detects motion.

Event time is useful when answering the question: "What happened during time interval X?" rather than "How many events did the system process during interval X?"

### Advantages

- Closely reflects the actual business occurrence time.
- Window results depend little on network latency and processing speed.
- Well suited for historical analysis, occurrence-time reporting, reconciliation, and trend detection.
- Historical data can be reprocessed by original timestamps to recreate windows, provided processing rules and input data remain stable.

### Challenges

- Events may arrive late or out of timestamp order.
- Clocks across devices may drift from one another.
- Timestamps may be missing, malformed, or untrustworthy.
- The pipeline needs a mechanism to estimate when data for a time interval has arrived sufficiently completely.

Event time does not by itself guarantee causal ordering. Two systems may have skewed clocks; identical timestamps do not determine which event occurred first. If business ordering is required, include a sequence number, version, or ordering key from the source.

## 3. Processing Time

**Processing time** is the time when an operator or worker actually processes an event. This timestamp is usually taken from the clock of the machine running the pipeline.

Examples:

- A message sits in a queue for 5 seconds before a consumer picks it up.
- A task is delayed because downstream is applying backpressure.
- A worker is granted CPU by the scheduler after a task waits in a queue.

### Advantages

- Easy to implement because the runtime can read the current system clock.
- Suitable for operational monitoring, timeouts, processing SLAs, and measuring system capacity.
- No need to wait for watermarks or old events before closing a window.
- Results can be updated quickly based on what the system is currently processing.

### Challenges

- Results depend on load, queue depth, network delay, and the scheduler.
- Replaying the same data at a different time may place events into different windows.
- Backpressure or retries can push an event into the next processing-time window.
- Difficult to use for accurately describing when business events occurred.

Processing time is suitable when the question is "how did the system process data during this interval?", such as requests served per minute, operator errors over 5 minutes, or consumer message consumption rate.

## 4. Ingestion Time: The Data Intake Milestone

**Ingestion time** is the point in time when an event enters the processing system or is recorded at the intake boundary. It sits between event time and processing time in many architectures, though not necessarily always in clock order due to clock skew.

Example:

```text
Event time:       10:00:04  (measured by device)
Ingestion time:   10:00:15  (received by gateway/broker)
Processing time:  10:00:18  (executed by operator)
```

Ingestion time is useful for:

- Measuring latency from when an event occurs to when the system receives it.
- Analyzing connectivity, data transmission health, and input backlog.
- Providing an intake timestamp when the source does not supply a trustworthy event timestamp.

Some systems use ingestion time as a fallback timestamp when event time is unavailable. In such cases, document the semantics clearly: reports reflect when data was received, not when the event occurred.

## 5. Comparing the Three Time Notions

| Criterion | Event time | Ingestion time | Processing time |
| --- | --- | --- | --- |
| Description | When the event occurred | When the system received the data | When the operator processed it |
| Timestamp source | Producer/device/business domain | Ingress/broker/runtime | Worker/operator clock |
| Impact of network delay | Original timestamp rarely changes | Reflects delay prior to receipt | Affected indirectly |
| Impact of queue/backpressure | Does not change original timestamp | Does not change after receipt | Can change processing time |
| Late events | Can occur | Can arrive late relative to event time | Processed at the current time |
| Replay | Can preserve original timestamp | Can preserve initial receipt timestamp if stored | Usually differs from initial processing time |
| Best suited for | Business-time reporting | Measuring intake/ingress | Runtime and SLA monitoring |

A system can store all three timestamps. Do not overwrite event time with processing time, because doing so loses information about when the business event occurred.

## 6. Out-of-Order Events

In streaming, the order in which events arrive at an operator can differ from event-time order.

Example:

| Arrival order | Event ID | Event time |
| ---: | --- | --- |
| 1 | E1 | 10:00:01 |
| 2 | E2 | 10:00:08 |
| 3 | E4 | 10:00:15 |
| 4 | E3 | 10:00:04 |

E3 occurred before E4 but arrived afterward. Possible causes include:

- Device E3 lost connectivity and later sent buffered data.
- Partitions experience different latencies.
- Retries cause an older message to be redelivered.
- One producer processes slower than another producer.
- Network routes or broker consumers distribute data unevenly.

If processed by event time, E3 belongs to the 10:00:00–10:00:10 interval even though it arrived after E4. If processed by processing time, E3 may fall into the 10:00:10–10:00:20 window.

**Arriving out of order does not necessarily mean the data is wrong.** The pipeline must define which ordering matters: arrival order, source order, per-key order, or event-time order.

## 7. Windows by Event Time and Processing Time

Windows group events into time intervals to compute metrics such as count, sum, average, or joins.

### 7.1. Tumbling Window

A tumbling window has a fixed size and does not overlap. For a 10-second window:

```text
[10:00:00, 10:00:10)
[10:00:10, 10:00:20)
[10:00:20, 10:00:30)
```

The notation `[start, end)` means inclusive of the start time and exclusive of the end time. An event at exactly 10:00:10 belongs to the second window.

### 7.2. Sliding Window

A sliding window has a separate length and slide step. For example, a 10-second window sliding every 5 seconds:

```text
[10:00:00, 10:00:10)
     [10:00:05, 10:00:15)
          [10:00:10, 10:00:20)
```

A single event can belong to multiple windows.

### 7.3. Session Window

A session window groups events with closely spaced activity; an inactivity gap exceeding a threshold ends the session. For example, with a 5-minute gap threshold: events less than 5 minutes apart can belong to the same session, whereas an event arriving after a longer break opens a new session. Late events can alter session boundaries depending on engine semantics.

### 7.4. Same Window Definition, Different Timestamps

Suppose we use a 10-second tumbling window with the events from Section 6:

| Event | Event time | Processing time | Event-time window | Processing-time window |
| --- | --- | --- | --- | --- |
| E1 | 10:00:01 | 10:00:03 | 10:00:00–10:00:10 | 10:00:00–10:00:10 |
| E2 | 10:00:08 | 10:00:09 | 10:00:00–10:00:10 | 10:00:00–10:00:10 |
| E4 | 10:00:15 | 10:00:13 | 10:00:10–10:00:20 | 10:00:10–10:00:20 |
| E3 | 10:00:04 | 10:00:15 | 10:00:00–10:00:10 | 10:00:10–10:00:20 |

E3 is the clearest example: event time places it in the first window, while processing time places it in the next window. If the report measures how many events actually occurred in each interval, an event-time window is usually more appropriate. If the report measures the load an operator had to process in each interval, a processing-time window may be more appropriate.

## 8. Watermark: Estimating Event-Time Progress

With event-time windows, the system needs to know when a window can be considered reasonably complete. However, sources can keep sending old events at any time; processing time alone cannot tell you that no smaller event timestamps remain.

A **watermark** is a signal or estimate of event-time progress: the runtime indicates that it believes events with timestamps earlier than a given point will no longer arrive under the defined operating assumptions.

Example of a simple strategy:

\[
W = \text{maxEventTimeObserved} - \text{allowedOutOfOrderness}
\]

Where:

- `maxEventTimeObserved` is the largest timestamp observed so far.
- `allowedOutOfOrderness` is the out-of-order bound the system expects to tolerate.
- `W` is the estimated watermark.

Suppose event time 10:00:15 has been observed and 5 seconds of out-of-orderness is allowed:

\[
W=10{:}00{:}15-5s=10{:}00{:}10.
\]

The watermark has reached 10:00:10. An event with event time 10:00:04 arriving afterward is considered late relative to the watermark. The exact definition of "late" and when a window closes depend on the framework, operator, and configured allowed lateness.

### Watermarks Are Not Absolute Proof

Watermarks are usually based on assumptions about maximum latency, timestamp progression, or partition progress. A very old event can still arrive after the watermark due to a long-offline device, replay, or system failure.

Therefore:

- A watermark is a progress signal, not an event timestamp.
- A watermark does not mean the source has ended.
- A watermark does not strictly guarantee no late events remain.
- The late-event policy decides how late-arriving data is handled.

### Multiple Inputs and the Slowest Watermark

When an operator receives data from multiple inputs or partitions, the combined watermark typically must consider the slowest active input. If one partition emits no data, the combined watermark can stall and windows may never close.

Some runtimes support marking an input as idle after a timeout so it does not hold back the global watermark indefinitely. However, if an idle partition later emits older data, events arriving after it was marked idle must follow the late-event policy.

## 9. Late Events and Allowed Lateness

A **late event** is an event whose event time falls in a time region that the watermark has already passed, or whose window the runtime already considers eligible to close, yet the event arrives afterward.

Common policies:

| Policy | Behavior | When suitable |
| --- | --- | --- |
| Drop late event | Discard the late-arriving event | Late data has no value or can be dropped by contract |
| Side output / late stream | Route to a separate branch | Auditing, inspection, or exception handling is needed |
| Update window result | Reopen or update already emitted results | The sink supports updates or upserts |
| Allowed lateness | Retain window state for an extra duration | Late events should be accepted within a bound |
| Recompute | Recompute results from stored data | Batch correction or reports requiring high accuracy |

**Allowed lateness** is the additional period after a window is considered ended according to the watermark during which the runtime still retains state to accept late events. After that period expires, state can be purged; events arriving even later may be dropped or routed to a separate branch. Exact calculations and behaviors vary across frameworks.

If a sink has already sent an email or triggered a payment based on a window result, updating the result upon a late event does not automatically undo that side effect. Distinguish updatable results (dashboards, DB aggregates) from irreversible actions.

## 10. Replay and Result Reproducibility

Replay means re-reading stored data to recover, fix bugs, or recompute reports.

With **event time**, if source timestamps are preserved, the same data and the same window/late-event rules can reproduce nearly identical business results. However, code version, schema, timezone, watermark strategy, and initial state must still be held constant.

With **processing time**, replay usually happens at a different wall-clock time and a different speed. Events may fall into different windows, so processing-time window results may differ from the previous run.

| Factor | Impact during replay |
| --- | --- |
| Original event timestamp | Places events back into the right event-time window |
| New processing timestamp | May place events into different windows |
| Watermark strategy | Affects window closing time and late-event classification |
| Allowed lateness | Affects state retention duration and acceptance of older data |
| Schema/code version | May alter parsing or calculation logic |
| Initial state/checkpoint | Affects stateful operator results |

Event-time processing improves reproducibility, though it does not automatically guarantee end-to-end determinism. Other sources of non-determinism such as join order, randomness, external APIs, and side effects still need to be controlled.

## 11. Clock Skew, Timezones, and Low-Quality Timestamps

Event time often originates from devices or distributed systems. Clocks can drift due to:

- Devices not synchronized via NTP/PTP.
- Hardware clocks running fast or slow.
- Devices losing power and rebooting with the wrong time.
- Timestamps generated at a gateway instead of where the event actually occurred.
- Incorrect timezone conversions or parsing format errors.

Guidelines:

1. Prefer timestamps normalized to UTC, such as ISO-8601 with a `Z` suffix.
2. Store the timezone or offset if the source supplies local timestamps.
3. Document where the timestamp was generated: device, gateway, broker, or service.
4. Validate that timestamps fall within a reasonable range; detect values too far in the future or too old.
5. Never silently alter timestamps; if adjustments are required, store both the original and adjusted values.
6. Use sequence numbers or versions when stable ordering is needed within the same source or key.

Do not assume event-time timestamps are perfectly synchronized across machines. If two events from two devices have timestamps 2 ms apart while clock skew can be 100 ms, you cannot determine which event happened first from those timestamps alone.

## 12. Java Example: Grouping by Event Time vs. Processing Time

The Java 17 example below uses the same list of events and groups them twice: once by event time and once by recorded processing time. Both use a 10-second tumbling window aligned to the UTC epoch.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class EventTimeVsProcessingTimeDemo {
    record Event(
            String id,
            Instant eventTime,
            Instant processedAt
    ) {}

    static Instant windowStart(Instant timestamp, long sizeSeconds) {
        long startEpochSecond =
                Math.floorDiv(timestamp.getEpochSecond(), sizeSeconds)
                        * sizeSeconds;
        return Instant.ofEpochSecond(startEpochSecond);
    }

    static Map<Instant, List<String>> groupByWindow(
            List<Event> events,
            long sizeSeconds,
            boolean useEventTime) {
        Map<Instant, List<String>> windows = new TreeMap<>();

        for (Event event : events) {
            Instant timestamp = useEventTime
                    ? event.eventTime()
                    : event.processedAt();
            Instant start = windowStart(timestamp, sizeSeconds);
            windows.computeIfAbsent(start, ignored -> new ArrayList<>())
                    .add(event.id());
        }
        return windows;
    }

    public static void main(String[] args) {
        List<Event> events = List.of(
                new Event("E1",
                        Instant.parse("2026-12-06T10:00:01Z"),
                        Instant.parse("2026-12-06T10:00:03Z")),
                new Event("E2",
                        Instant.parse("2026-12-06T10:00:08Z"),
                        Instant.parse("2026-12-06T10:00:09Z")),
                new Event("E4",
                        Instant.parse("2026-12-06T10:00:15Z"),
                        Instant.parse("2026-12-06T10:00:13Z")),
                new Event("E3",
                        Instant.parse("2026-12-06T10:00:04Z"),
                        Instant.parse("2026-12-06T10:00:15Z"))
        );

        Map<Instant, List<String>> byEventTime =
                groupByWindow(events, 10, true);
        Map<Instant, List<String>> byProcessingTime =
                groupByWindow(events, 10, false);

        System.out.println("event-time windows:");
        byEventTime.forEach((window, ids) ->
                System.out.println(window + " -> " + ids));

        System.out.println("processing-time windows:");
        byProcessingTime.forEach((window, ids) ->
                System.out.println(window + " -> " + ids));
    }
}
```

Save as `EventTimeVsProcessingTimeDemo.java`, compile, and run:

```text
javac EventTimeVsProcessingTimeDemo.java
java EventTimeVsProcessingTimeDemo
```

Output:

```text
event-time windows:
2026-12-06T10:00:00Z -> [E1, E2, E3]
2026-12-06T10:00:10Z -> [E4]
processing-time windows:
2026-12-06T10:00:00Z -> [E1, E2]
2026-12-06T10:00:10Z -> [E4, E3]
```

### Explanation

- `windowStart` floors the timestamp to the start of a 10-second window.
- `groupByWindow(..., true)` uses `eventTime`.
- `groupByWindow(..., false)` uses `processedAt`.
- E3 has event time 10:00:04 but was processed at 10:00:15, so it falls into different windows depending on semantics.
- `TreeMap` prints the windows in chronological order.

This example groups an already-timestamped dataset. It is **not a streaming engine**: there are no watermarks, open window state, allowed lateness, triggers, or cancellation. In a real pipeline, the runtime must manage all of those as data arrives continuously.

## 13. Measuring Latency Using Multiple Timestamps

If event time, ingestion time, and processing time are all stored, latency components can be separated:

\[
\text{ingestion delay} =
t_{\text{ingestion}}-t_{\text{event}}
\]

\[
\text{queue/processing delay} =
t_{\text{processing}}-t_{\text{ingestion}}
\]

\[
\text{end-to-end delay} =
t_{\text{processing}}-t_{\text{event}}
\]

Example:

| Timestamp | Value |
| --- | --- |
| Event time | 10:00:04 |
| Ingestion time | 10:00:15 |
| Processing time | 10:00:18 |
| Ingestion delay | 11 seconds |
| Processing delay after ingestion | 3 seconds |
| End-to-end delay | 14 seconds |

These subtractions are only meaningful if timestamps are sufficiently synchronized and follow the same timezone/clock conventions. Clock skew between device and server can produce negative or distorted ingestion delay; check clock quality before interpreting metrics.

## 14. Choosing the Time Notion Based on Requirements

| Business/operational question | Appropriate time notion |
| --- | --- |
| How many transactions actually occurred per minute? | Event time |
| How many messages did consumers process per minute? | Processing time |
| How long does an event take to travel from device into the system? | Event time and ingestion time |
| How much latency do the queue and scheduler add? | Ingestion time and processing time |
| Historical reports requiring consistent replay? | Event time, with a fixed replay policy |
| Dashboard monitoring runtime load per minute? | Processing time |
| Detecting devices sending delayed data? | Event time compared with ingestion time |

Many systems need both perspectives. For example, an operational dashboard may display throughput by processing time, while business reporting aggregates by event time.

## 15. Common Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Using processing time for business-time reports | Late events fall into the wrong interval | Use event time and watermarks |
| Treating ingestion time as event time | Network delay distorts occurrence time | Store both timestamps separately |
| Assuming event time always matches arrival order | Late events get misassigned or dropped | Define an out-of-order policy |
| Treating watermarks as a guarantee of no older events | Very late data can be lost | Configure allowed lateness and late side outputs |
| Closing windows based solely on the processing clock | Event-time windows close too early or too late | Use watermarks according to engine semantics |
| Ignoring idle inputs | Combined watermark can stall | Use idle detection with a late-event policy |
| Replaying with processing time and comparing to past results | Windows may differ due to replay time | Preserve event timestamps and fix the policy |
| Trusting device timestamps blindly | Clock skew corrupts ordering and latency | Sync clocks, validate timestamps, and use sequences |
| Emitting side effects when a window tentatively closes | Late events can change results afterward | Choose appropriate triggers, finalization, and compensation |

## 16. Practice Exercises

### Exercise 1 — Choosing a Window

A system needs to count actual button clicks per minute. Devices may go offline for 30 seconds and then send buffered events. Should you use event time or processing time?

**Hint:** Event time reflects the minute when users actually clicked the button. Watermarks and a late-event policy are needed to handle buffered data.

### Exercise 2 — Measuring Queue Delay

A message is created at 09:00:00, received by the broker at 09:00:02, and processed by the consumer at 09:00:12. What are the ingestion delay and post-ingestion processing delay?

**Hint:** Ingestion delay is 2 seconds; time from ingestion to processing is 10 seconds. Total event-to-processing delay is 12 seconds.

### Exercise 3 — Out-of-Order Event

The event-time window `[10:00:00, 10:00:10)` has been passed by the watermark. An event with timestamp 10:00:04 arrives afterward. What should happen?

**Hint:** Handle it according to allowed lateness: update the window if state is still retained and the sink supports updates, or route the late event to a side output / drop it per contract. Do not silently treat its timestamp as processing time.

### Exercise 4 — Replay

A processing-time window report is recomputed the next day from the same dataset. Why might the results differ?

**Hint:** The different replay time places events into different processing-time windows. Preserving original event-time timestamps helps reproduce occurrence-time grouping.

### Exercise 5 — Clock Skew

Two devices emit events with timestamps 5 ms apart, but their clocks can drift by up to 100 ms. Can you determine which event happened first?

**Hint:** You cannot rely on those timestamps alone. Better clock synchronization or an authoritative sequence/version from the source is required.

## 17. Time Semantics Design Checklist

Before implementing windows or time-based computations, determine:

1. Which timestamp represents the business occurrence time?
2. Is the timestamp generated at the device, gateway, broker, or operator?
3. Are event time, ingestion time, and processing time stored separately?
4. Are clocks UTC-synchronized and trustworthy?
5. Can data arrive out of order or be replayed?
6. Is the window tumbling, sliding, or session, and which time notion does it use?
7. Which sources/partitions generate watermarks and how are they combined?
8. How are idle inputs handled?
9. What are the allowed lateness and late-event policy?
10. Does the sink support updates/retractions or idempotent upserts?
11. Should replay reproduce event-time results or simulate processing time?
12. Which metrics measure ingestion delay, queue delay, and end-to-end delay?

## 18. Summary

**Event time** answers when an event occurred; **processing time** answers when the system processed it; **ingestion time** indicates when the system received the data. These three timestamps can diverge significantly due to networks, queues, backpressure, and the scheduler.

Event-time windows are well suited for business-time analysis but require handling out-of-order events, watermarks, and lateness. Processing-time windows are simple and reflect runtime behavior, though results depend on processing time and can change during replay. Ingestion time is useful for measuring intake latency and observing source quality.

Store timestamps with clear semantics, choose the right time notion for each computation, define a late-event policy, and check for clock skew. Doing so lets a pipeline both accurately represent business occurrence times and monitor operational latency while controlling window finalization.
