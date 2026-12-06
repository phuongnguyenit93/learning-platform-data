# Event Time, Processing Time, and Stream Time

In an event streaming system, an event can be generated at a device, arrive at Kafka several seconds later, and be processed by an application even later. Those three timestamps answer three different questions: when did the event actually happen, when did the broker receive the data, and when did the application process it. Kafka Streams also has the concept of **stream time** to drive windows, joins, and time-dependent operations.

Using the wrong time type can misclassify transactions into the wrong hour in an hourly revenue report, delay real-time alerts, or close an aggregation window before late-arriving events are processed. This lesson explains how to choose timestamps, how Kafka stores timestamps in records, and how Kafka Streams advances stream time.

## 1. Four Time Concepts

| Concept | Answers the Question | Example |
| --- | --- | --- |
| **Event time** | When did the event actually happen at the source? | Sensor records temperature at 10:00:02. |
| **Ingestion time** | When did the Kafka broker append the record to the partition? | Broker receives and appends record at 10:00:08. |
| **Processing time** | When did the application process the record? | Kafka Streams processes record at 10:00:09. |
| **Stream time** | To what timestamp has Kafka Streams observed data so far? | Task has processed a record with a maximum timestamp of 10:00:12. |

Event time, ingestion time, and processing time are milestones tied to the data lifecycle. Stream time is an internal Kafka Streams concept: how data time progresses inside a task, computed from timestamps provided by `TimestampExtractor`. Do not treat stream time as the server's real wall clock.

```mermaid
flowchart LR
    A["Event source"] -->|"Event time"| B["Producer sends record"]
    B --> C["Kafka broker append"]
    C -->|"Ingestion time"| D["Topic partition"]
    D --> E["Kafka Streams receives and processes"]
    E -->|"Processing time"| F["Stream task updates stream time"]
```

For example, a sensor records temperature at 10:00:02 but loses network connectivity. The record only reaches the broker at 10:00:08 and the application reads it at 10:00:09. Event time remains 10:00:02; ingestion time is 10:00:08; processing time is 10:00:09. If a report needs temperature statistics at the time the sensor measured them, event time must be used. If you want to measure latency from broker to application, ingestion time and processing time are the two points to compare.

## 2. Timestamps in Kafka Records

Since Kafka 0.10, records store a timestamp alongside data. This timestamp is usually assigned by the producer and stored by the broker, or replaced by the broker with the append timestamp depending on configuration. Kafka provides two timestamp types:

- `CreateTime`: timestamp sent by the producer in the record. This is the default. If the application does not pass an explicit timestamp, the producer typically uses the send time as the timestamp. Only when the producer sets the timestamp from when the event occurred does `CreateTime` truly represent event time.
- `LogAppendTime`: broker assigns the timestamp when appending the record to the log. This is ingestion time at the broker. The broker overwrites the timestamp sent by the producer.

The broker config `log.message.timestamp.type` accepts `CreateTime` or `LogAppendTime`; topics have `message.timestamp.type` to override the broker default. [Kafka 4.4 Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/) and [Kafka 4.4 Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/).

Default configuration example to keep producer timestamps:

```properties
# server.properties
log.message.timestamp.type=CreateTime
```

Or set per topic:

```properties
message.timestamp.type=CreateTime
```

If you want timestamps assigned by the broker at append time:

```properties
message.timestamp.type=LogAppendTime
```

### 2.1. Producers Must Send Explicit Event Time

Suppose a payload contains `occurredAt`, the time the event occurred at the source system. The producer should set the Kafka record timestamp to that value, converted to UTC epoch milliseconds:

```java
Instant occurredAt = event.occurredAt();

ProducerRecord<String, OrderEvent> record = new ProducerRecord<>(
    "orders",
    null,
    occurredAt.toEpochMilli(),
    event.orderId(),
    event
);

producer.send(record);
```

This constructor accepts a timestamp in milliseconds since the Unix epoch. Using `Instant` represents an absolute point in time; avoid manually converting a local time without a timezone into epoch milliseconds. If the broker/topic uses `LogAppendTime`, the broker will replace the record timestamp with the append time, though the payload can still retain the original `occurredAt`.

Do not assume a Kafka record timestamp is always event time. Clearly identify who creates the timestamp, whether source clocks are synchronized, whether producers pass timestamps, and whether the topic uses `CreateTime` or `LogAppendTime`.

## 3. Event Time and Out-of-Order Data

In distributed systems, records may arrive at Kafka in a different order than the events occurred. Common causes include:

- Devices or source apps going offline and backfilling data later.
- Multiple producers sending events from geographic regions with varying latencies.
- Retries causing an older event to be resent after newer events.
- Skewed or unsynchronized device clocks.
- Consumers replaying historical data after the application has already processed newer events.

Kafka guarantees append order within a partition by offset. That does not guarantee event-time timestamps increase monotonically with offsets. A partition can contain a record with timestamp 10:00:03, followed by 10:00:01, and then 10:00:05. This is out-of-order data, even though log storage order by offset remains well-defined.

Example:

| Record | Event time | Ingestion time | Processing time |
| --- | --- | --- | --- |
| A | 10:00:02 | 10:00:08 | 10:00:09 |
| B | 10:00:01 | 10:00:09 | 10:00:10 |
| C | 10:00:08 | 10:00:10 | 10:00:11 |

Record B arrives after A but describes an event that occurred before A. If counting events per minute using processing time, B would be placed at 10:00:10. Using event time, both A and B fall into the 10:00 minute, matching when the source generated the data.

## 4. Processing Time

Processing time is when the application actually processes the record. In Kafka Streams, you can choose `WallclockTimestampExtractor` to assign timestamps from the system clock when a record is processed:

```java
Properties props = new Properties();
props.put(
    StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
    WallclockTimestampExtractor.class
);
```

With this extractor, stream processing relies on processing time rather than event occurrence time. This is useful when business logic cares about when the system receives and processes work—for example, measuring current processing load or building stats by worker execution time.

Processing time has an important characteristic: if a record sits in Kafka for hours before a consumer reads it, the record receives the current processing time. Replaying the same data at another time places records into different windows. Therefore, processing-time aggregations generally do not reproduce historical results the way event-time aggregations do.

Processing time is also not ingestion time. `WallclockTimestampExtractor` reads the time when Streams processes the record; `LogAppendTime` is recorded by the broker when appending the record. These two timestamps can be far apart if the consumer lags.

## 5. Stream Time in Kafka Streams

Kafka Streams assigns a timestamp to each record via the `TimestampExtractor` interface. That timestamp drives time-dependent operations such as windows and joins.

**Stream time is the maximum timestamp a task has observed across processed records**, including the current record. It is tracked per stream task, not as a global clock shared across the entire application. Stream time can be viewed as a task's internal high-watermark.

For example, a task processes timestamps in sequence:

```text
Record A: 10:00:02  -> stream time = 10:00:02
Record B: 10:00:01  -> stream time = 10:00:02
Record C: 10:00:08  -> stream time = 10:00:08
Record D: 10:00:05  -> stream time = 10:00:08
```

Stream time never moves backward when receiving a record with an older timestamp. Older records can still be processed, but they do not lower stream time. Windows decide whether to accept such late-arriving records based on their grace period.

### 5.1. Stream Time Is Not Wall-Clock Time

Stream time advances according to processed records. If no new records arrive, stream time does not advance on its own with real time. If a task is waiting for data or idle, operations driven by stream time may also pause advancing.

This creates a common point of confusion:

| Mechanism | Driving Clock | When No New Records Arrive |
| --- | --- | --- |
| Stream-time window | Record timestamp from `TimestampExtractor` | Stream time stands still; windows do not close solely because the machine clock advances. |
| `STREAM_TIME` punctuation | Task's stream time | Callback is not invoked until stream time advances. |
| `WALL_CLOCK_TIME` punctuation | System clock | Callback can still be invoked on schedule even without new records. |

The Kafka Streams Processor API supports both `PunctuationType.STREAM_TIME` and `PunctuationType.WALL_CLOCK_TIME`. Use stream-time punctuation for work that should progress with data timestamps; use wall-clock punctuation for periodic wall-clock tasks such as emitting heartbeats or checking status. [Kafka Streams Processor API](https://kafka.apache.org/44/streams/developer-guide/processor-api/) and [ProcessingContext Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/processor/api/ProcessingContext.html).

Illustrative example registering both punctuation types in `Processor#init()`:

```java
context.schedule(
    Duration.ofSeconds(10),
    PunctuationType.STREAM_TIME,
    timestamp -> emitEventTimeSummary(timestamp)
);

context.schedule(
    Duration.ofSeconds(10),
    PunctuationType.WALL_CLOCK_TIME,
    timestamp -> emitOperationalHeartbeat(timestamp)
);
```

The stream-time callback only runs when records advance stream time to the next mark. The wall-clock callback triggers independently of new records. However, callbacks still execute within the Kafka Streams runtime; it is not an external OS scheduler.

### 5.2. `TimestampExtractor` Determines the Meaning of Stream Time

With the default extractor `FailOnInvalidTimestamp`, Kafka Streams reads the timestamp stored in the Kafka record. Thus, if the topic uses `CreateTime` and producers send event time, stream time carries event-time semantics. If the topic uses `LogAppendTime`, stream time defaults to advancing with ingestion time.

If you want to use an event time embedded inside the payload, write an extractor to read that field. The example below assumes the deserializer has converted the value to `OrderEvent`:

```java
public record OrderEvent(
    String orderId,
    String customerId,
    Instant occurredAt
) {}

public final class OrderEventTimestampExtractor
        implements TimestampExtractor {

    @Override
    public long extract(
            ConsumerRecord<Object, Object> record,
            long partitionTime) {
        if (!(record.value() instanceof OrderEvent event)
                || event.occurredAt() == null) {
            throw new IllegalArgumentException(
                "OrderEvent must contain occurredAt"
            );
        }

        long timestamp = event.occurredAt().toEpochMilli();
        if (timestamp <= 0) {
            throw new IllegalArgumentException(
                "occurredAt must be a valid positive epoch timestamp"
            );
        }
        return timestamp;
    }
}
```

Registering the extractor:

```java
props.put(
    StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
    OrderEventTimestampExtractor.class
);
```

`TimestampExtractor` must be stateless. Returned timestamps must be milliseconds since 00:00:00 UTC on January 1, 1970. Per Kafka 4.4 Javadoc, returning a negative timestamp causes the record to be skipped without processing; if an invalid timestamp is a severe error, the extractor can throw a `RuntimeException` to stop the application for investigation. [TimestampExtractor Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/processor/TimestampExtractor.html).

Do not automatically substitute missing timestamps with `System.currentTimeMillis()` when the application requires event-time semantics. Doing so silently mixes event time and processing time, making window results hard to explain. Choose a clear policy: reject the record, route to a dead-letter topic, or use a monitored fallback approved by the business.

## 6. Windows and Grace Periods for Late Events

A window is a time interval used to group records—for instance, counting orders every 5 minutes. With event-time windows, Kafka Streams uses the extracted record timestamp to determine which window a record belongs to.

Example creating a 5-minute tumbling window allowing late records for 2 minutes:

```java
KTable<Windowed<String>, Long> ordersPerCustomer = events
    .selectKey((key, event) -> event.customerId())
    .groupByKey(Grouped.with(Serdes.String(), orderEventSerde))
    .windowedBy(
        TimeWindows.ofSizeAndGrace(
            Duration.ofMinutes(5),
            Duration.ofMinutes(2)
        )
    )
    .count();
```

Suppose a window spans `[10:00, 10:05)` with a 2-minute grace period. The window continues accepting out-of-order records until stream time reaches `10:07`. Once `stream_time >= window_end + grace_period`, the window closes; records arriving after that point whose timestamps fall into the old window are excluded from the window calculation.

The grace period is the allowed lateness measured in stream time, not a two-minute wall-clock timer starting when the first record arrives. If stream time stalls due to no new records, the window does not automatically close just because two real minutes elapsed. Conversely, if a record with a future timestamp causes stream time to jump ahead, many older windows can close immediately.

### 6.1. Late Event Example

For window `[10:00, 10:05)` and 2-minute grace:

| Scenario | Stream time before record arrives | Record timestamp | Outcome |
| --- | --- | --- | --- |
| Record arrives when stream time is 10:06:30 | 10:06:30 | 10:04:50 | Accepted because the window is not closed yet. |
| Record arrives when stream time is 10:07:00 | 10:07:00 | 10:04:50 | Closure threshold reached; record is excluded from the window. |
| Record arrives when stream time is 10:08:20 | 10:08:20 | 10:04:50 | Past grace period; record is excluded from the window. |

A longer grace period accepts more late data, but window state must be retained longer and final results may be emitted later. If using `Suppressed.untilWindowCloses(...)`, final results are only emitted when the window closes; balance grace period against latency and buffer memory requirements. [Kafka Streams DSL API — Windowing](https://kafka.apache.org/44/streams/developer-guide/dsl-api/) and [Windows Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/kstream/Windows.html).

## 7. Choosing Semantics by Business Need

| Use Case | Time to Consider | Why |
| --- | --- | --- |
| Hourly revenue by transaction time | Event time | Transactions should be recorded at the business occurrence time, even if sent late. |
| Tracking when the broker received events | Ingestion time | Needed to measure source-to-Kafka latency or audit broker append times. |
| Measuring consumer processing latency | Processing time combined with ingestion time | Compare broker receive time against app processing time to measure queue/consumer delay. |
| Telemetry reports from offline devices | Event time + grace period | Backfilled data must be bucketed at the time devices took measurements. |
| Periodic heartbeats even without messages | Wall-clock punctuation or external scheduler | Task must run in real time, independent of stream activity. |
| Aggregations by worker execution time | Processing time | Business cares about processing system load or behavior. |

No single time type fits every pipeline. An application can use event time for analytical windows while also recording ingestion timestamps to measure latency. Store all three timestamps in payloads/headers or metrics for investigation: `occurredAt`, `brokerTimestamp`, and `processedAt`.

## 8. Example Kafka Streams Configuration Using Event Time

Suppose topic `orders` contains `OrderEvent` with field `occurredAt`. Producers set the Kafka record timestamp from this field, the topic uses `CreateTime`, and Streams uses the default or a matching custom extractor.

```java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-event-time");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(
    StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
    OrderEventTimestampExtractor.class
);

StreamsBuilder builder = new StreamsBuilder();
KStream<String, OrderEvent> events = builder.stream(
    "orders",
    Consumed.with(Serdes.String(), orderEventSerde)
);

KTable<Windowed<String>, Long> counts = events
    .selectKey((key, event) -> event.customerId())
    .groupByKey(Grouped.with(Serdes.String(), orderEventSerde))
    .windowedBy(TimeWindows.ofSizeAndGrace(
        Duration.ofMinutes(5),
        Duration.ofMinutes(2)
    ))
    .count();
```

The snippet assumes `orderEventSerde` is configured and required Kafka Streams imports are present. For multi-partition topics, windowed aggregations run per key and task; stream time is tracked per task, so partitions assigned to different tasks may advance time differently.

## 9. Common Time Pitfalls

| Symptom | Possible Cause | Troubleshooting Step |
| --- | --- | --- |
| Transactions placed in consumer processing hour | Producer did not set event timestamp; record uses send time or `LogAppendTime`. | Check `ProducerRecord` timestamp and `message.timestamp.type`. |
| Windows close too early | Grace period too short or stream time pushed forward by future timestamps. | Inspect timestamp extractor, source clocks, and task stream time. |
| Windows never close despite long wait | No new records arriving to advance stream time. | Check whether waiting on stream-time window closure in an idle stream; consider wall-clock punctuation if business requires real time. |
| Old records dropped | Timestamp belongs to a window past its grace period. | Check event time, stream time, and grace period; measure late-record rate. |
| Replay produces different results | Pipeline uses processing time or input record timestamps changed. | Compare extractor and record timestamps between runs. |
| Stream time jumps abnormally | A record carries a future timestamp or source clock is skewed. | Inspect input timestamps, NTP sync, and timestamp validation rules. |
| Invalid or missing timestamp | Producer/serializer assigns incorrect timestamp or custom extractor reads wrong field. | Verify millisecond units, timezone, and invalid-record policy. |

Pay special attention to time units. `Instant.toEpochMilli()` returns milliseconds; if a producer accidentally sends epoch seconds, timestamps will land near the year 1970. If microseconds or nanoseconds are sent as milliseconds, timestamps can jump far into the future and skew stream time progression.

## 10. Design Checklist

Before deploying a time-dependent pipeline, confirm:

1. Where does event time originate and are source clocks synchronized?
2. Does the producer set the Kafka record timestamp, or only store the timestamp inside the payload?
3. Does the topic/broker use `CreateTime` or `LogAppendTime`?
4. Is the default `TimestampExtractor` sufficient, or must it read an event-time field from the payload?
5. Are timestamps in UTC epoch milliseconds, valid, and within acceptable bounds?
6. What is the typical maximum late arrival delay, and what metrics back the chosen grace period?
7. Are final results only needed after window close, or are continuous updates acceptable?
8. Should periodic tasks progress with stream time or run on wall-clock time even when the stream is idle?
9. Do metrics measure late records, processing lag, and timestamp skew?

## 11. Key Takeaways

- Event time is when an event occurred at the source; ingestion time is when the broker appended the record; processing time is when the application processed the record.
- Kafka records carry `CreateTime` or `LogAppendTime` timestamps. `CreateTime` only represents event time if the producer explicitly supplies the source timestamp.
- Kafka Streams extracts timestamps via `TimestampExtractor`; the extractor determines the time semantics used by windows and joins.
- Stream time is the highest timestamp observed within each task. It advances with records, does not advance on its own when streams are idle, and is not wall-clock time.
- Grace periods permit out-of-order records up to a defined stream-time threshold; records arriving after the window closes are excluded from that window.
- `STREAM_TIME` punctuation depends on data; `WALL_CLOCK_TIME` punctuation depends on the system clock and can fire without new records.
- Record and monitor event time, ingestion time, and processing time when measuring latency and investigating late-arriving data.

## References

- [Apache Kafka 4.4 Streams Core Concepts](https://kafka.apache.org/44/streams/core-concepts/) — event time, processing time, ingestion time, and stream time.
- [Apache Kafka 4.4 Streams Config](https://kafka.apache.org/44/streams/developer-guide/config-streams/) — default timestamp extractor and `WallclockTimestampExtractor`.
- [Apache Kafka 4.4 Processor API](https://kafka.apache.org/44/streams/developer-guide/processor-api/) — stream-time and wall-clock punctuation.
- [Apache Kafka 4.4 Streams DSL API](https://kafka.apache.org/44/streams/developer-guide/dsl-api/) — windows, grace period, and late records.
- [TimestampExtractor Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/processor/TimestampExtractor.html) — timestamp extractor contract.
- [ProcessingContext Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/streams/processor/api/ProcessingContext.html) — `currentStreamTimeMs` and `currentSystemTimeMs`.
- [Kafka 4.4 Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/) — `log.message.timestamp.type`.
- [Kafka 4.4 Topic Configs](https://kafka.apache.org/44/configuration/topic-configs/) — `message.timestamp.type`.
