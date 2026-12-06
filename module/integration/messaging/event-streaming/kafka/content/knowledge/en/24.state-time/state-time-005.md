# TimestampExtractor and Data with Invalid Timestamps

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understanding topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event streams, handling retries, ordering, and transactions; and integrate Kafka Connect/Streams before monitoring, tuning, and recovering clusters. This lesson explains how Kafka Streams selects record timestamps using **TimestampExtractor**, how to handle missing or invalid timestamps, and how that decision impacts event-time processing, windows, joins, and stateful aggregations.

Kafka Streams uses record timestamps to determine processing time within a topology. If a timestamp is invalid, the application can halt, skip the record, or apply a fallback. This choice directly affects business outcomes: a timestamp with the wrong unit can place events into the wrong window, while a future timestamp can advance stream-time too far and cause valid late-arriving events to be treated as expired.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between event time, ingestion time, and processing time.
- Explain built-in Kafka record timestamps and how brokers assign timestamps.
- Describe the role and method signature of `TimestampExtractor`.
- Understand the meaning of the `partitionTime` parameter.
- Choose between default extractors and custom extractors.
- Classify missing, negative, malformed, wrong-unit, and out-of-range timestamps.
- Select a controlled fail, skip, or fallback policy.
- Write a custom `TimestampExtractor` reading `eventTime` from payloads.
- Configure extractors at the Kafka Streams application level or per source.
- Explain how timestamps impact stream-time, windows, grace periods, and late events.
- Test valid, invalid, and out-of-order timestamps using `TopologyTestDriver`.
- Monitor skipped record rates, timestamp skew, and time-processing errors.

## 2. Timestamps in Kafka Records

Every Kafka record can carry a timestamp alongside its key, value, headers, topic, partition, and offset. Producers can supply a timestamp when creating a record; brokers can also overwrite the timestamp based on the timestamp type configuration.

Two common timestamp types:

- **CreateTime:** the timestamp supplied by the producer or assigned by the client when creating the record.
- **LogAppendTime:** the timestamp assigned by the broker when appending the record to the log.

The `message.timestamp.type` topic config or `log.message.timestamp.type` broker config, depending on configuration and version, determines whether timestamps are stored as `CreateTime` or `LogAppendTime`.

### 2.1. CreateTime

With `CreateTime`, the timestamp typically reflects when the event occurred or when the producer created the record.

~~~text
Event occurred at 10:00:00.000
Producer processed event at 10:00:00.150
Producer sent record to Kafka
Record timestamp = 10:00:00.000 if producer sets event time
~~~

`CreateTime` is suitable when the system needs analysis by actual business occurrence time. However, producer clocks can drift, data can be replayed, or events can arrive late.

### 2.2. LogAppendTime

With `LogAppendTime`, the broker assigns the timestamp when appending the record to the log.

~~~text
Event occurred at 10:00:00.000
Producer sent record at 10:00:02.000
Broker appended record at 10:00:02.030
Record timestamp = 10:00:02.030
~~~

`LogAppendTime` is useful when you need the time Kafka ingested the record. It does not accurately represent when the event happened in the source system.

### 2.3. A Timestamp Is Not an Offset

An offset is a record's position within a partition. A timestamp is time metadata attached to a record.

- Offsets increase monotonically in append order within a partition.
- Timestamps can increase, stay constant, or decrease across records.
- Two records in different partitions share no global offset ordering.
- Timestamps do not guarantee global ordering across partitions.

Example:

| Partition | Offset | Timestamp |
|---|---:|---|
| orders-0 | 100 | 10:00:05 |
| orders-0 | 101 | 10:00:03 |
| orders-1 | 50 | 10:00:04 |

Offset 101 appears after offset 100 in the log, yet its timestamp is earlier. This could be a late-arriving event or skewed source clock.

## 3. Event Time, Ingestion Time, and Processing Time

In streaming systems, distinguish three time concepts:

| Time Type | Meaning | Example |
|---|---|---|
| Event time | When the business action or event actually happened | User paid at 10:00 |
| Ingestion time | When the record was ingested into Kafka or the streaming system | Broker appended at 10:00:02 |
| Processing time | When the application actually processed the record | Kafka Streams processed at 10:00:03 |

No single timestamp type fits every problem.

- Revenue reports by payment time typically require event time.
- Measuring producer-to-Kafka latency typically requires ingestion time.
- Measuring CPU time or application processing latency requires processing time.

Using ingestion time for hourly business revenue can place delayed events into the wrong hour. Using event time to measure system latency can distort metrics if source clocks are skewed.

### 3.1. Event Time in Kafka Streams

Kafka Streams uses the timestamp provided by `TimestampExtractor` as the record's timestamp inside the topology. This timestamp is used by time-based operations such as windowed aggregations, stream-stream joins, and certain stateful processors.

`TimestampExtractor` does not reorder records by event time. It only determines the timestamp a record carries into the topology. Records are still read in partition log order.

### 3.2. Processing Time

If business logic requires processing by the application's current clock, you can use `WallclockTimestampExtractor` or explicitly read the system clock inside a processor. This is a different choice from event time.

Do not swap event time for processing time merely to avoid bad timestamps if business results must reflect when events occurred. Changing time semantics alters windows, joins, and aggregations.

## 4. What Is `TimestampExtractor`?

`TimestampExtractor` is a Kafka Streams interface used to extract a timestamp for each input record.

Method signature:

~~~java
long extract(
    ConsumerRecord<Object, Object> record,
    long partitionTime
);
~~~

Two parameters:

- `record`: the Kafka record after being read and deserialized by the consumer per source configuration.
- `partitionTime`: the time marker Kafka Streams maintains for the current partition; it can be negative if no valid record has been processed yet.

The return value is a timestamp in milliseconds since the Unix epoch.

### 4.1. What Does `TimestampExtractor` Decide?

An extractor can:

1. Use the existing Kafka record timestamp.
2. Extract event time from the payload.
3. Read a timestamp from headers if the application establishes a convention.
4. Use `partitionTime` when the record timestamp is invalid.
5. Return a negative value to skip the record.
6. Throw an exception if the record violates data policy.

An extractor does not:

- Sort records by timestamp.
- Modify timestamps already stored in the Kafka log.
- Automatically send invalid records to a dead-letter topic.
- Synchronize clocks between producers and brokers.
- Guarantee business-valid event time if source data is already wrong.

### 4.2. What Does `partitionTime` Mean?

`partitionTime` is the observed timestamp marker that Kafka Streams maintains for the same partition. An extractor can use it to:

- Fall back when the current timestamp is missing.
- Detect abnormal timestamp regressions.
- Check whether a timestamp exceeds business lateness limits.
- Enforce a non-decreasing time rule per partition if required by business logic.

Do not interpret `partitionTime` as the maximum timestamp across the entire topic or entire application. It does not establish a global clock across partitions. Depending on version and implementation, it is the observed partition time/high-watermark and should not be assumed to always equal the immediately preceding record's timestamp.

## 5. Default Extractor and Built-In Policies

If no other extractor is configured, Kafka Streams uses `FailOnInvalidTimestamp` as the default timestamp extractor in common versions.

The default extractor uses the Kafka record's timestamp. If the timestamp is negative or invalid per the extractor's conditions, it throws a `StreamsException`.

Built-in extractors in Kafka Streams:

| Extractor | Behavior |
|---|---|
| `FailOnInvalidTimestamp` | Halts processing with an exception when a record has an invalid timestamp. |
| `LogAndSkipOnInvalidTimestamp` | Logs and skips records with invalid timestamps. |
| `UsePartitionTimeOnInvalidTimestamp` | Uses `partitionTime` as a fallback timestamp when the record timestamp is invalid. |
| `WallclockTimestampExtractor` | Uses the processing machine's wall-clock time instead of the record timestamp. |

Check the API of your Kafka Streams version to confirm exact classes and details, especially when `partitionTime` is not yet set on the first record.

### 5.1. `FailOnInvalidTimestamp`

Suitable when timestamps are mandatory and guessing is unacceptable.

Advantages:

- Detects bad data early.
- Does not silently alter time semantics.
- Fits pipelines with strict data contracts.

Limitations:

- One bad record can cause a stream thread to throw an exception.
- Without a proper error-handling policy, the application may halt or repeatedly recover and hit the same bad record.
- Requires a data remediation or bad-record handling procedure before replay.

### 5.2. `LogAndSkipOnInvalidTimestamp`

Suitable when records with invalid timestamps can be discarded and the system accepts losing those records from topology outputs.

Advantages:

- Bad records do not block subsequent records.
- Produces logs for investigation.
- Easily protects the topology from negative timestamps.

Limitations:

- Skipped records do not automatically land in a DLT.
- Without metrics or alerts, record loss rates can go unnoticed.
- Unsuitable if every event must be audited or processed.

### 5.3. `UsePartitionTimeOnInvalidTimestamp`

Suitable when the application accepts using the previous record's time in the same partition as a fallback.

Example:

~~~text
Partition orders-0:
  record 100 timestamp = 10:00:00
  record 101 timestamp = -1
  partitionTime = 10:00:00

Fallback:
  record 101 timestamp = 10:00:00
~~~

This keeps the record in the topology, but the substitute timestamp is no longer true event time. It can alter window assignment and relative temporal ordering.

If `partitionTime` does not yet have a valid value, explicitly define whether the secondary fallback is to fail or skip. Do not assume timestamp `0` or current time without a business decision.

### 5.4. `WallclockTimestampExtractor`

This extractor uses the system clock at processing time. It is useful for processing-time workloads, but unsuitable when event-time semantics are required.

For example, an event occurred at 09:00 but reached Kafka at 09:10. With the wall-clock extractor, the event gets assigned roughly 09:10 upon processing, no longer representing the 09:00 business time.

## 6. Forms of Invalid Timestamps

Bad timestamps are not limited to negative numbers. In real systems, multiple scenarios must be classified.

| Error Type | Example | Risk |
|---|---|---|
| Missing timestamp | JSON lacks `eventTime` | Extractor has no event time to use. |
| Null | `eventTime` is null | Cannot convert to an instant. |
| Negative timestamp | `-1` | Kafka Streams treats it as an invalid timestamp. |
| Malformed format | `eventTime` is `"yesterday"` | Cannot parse time. |
| Wrong unit | Epoch seconds interpreted as milliseconds | Event lands in the year 1970. |
| Wrong timezone | Local time interpreted as UTC | Event shifts by several hours. |
| Future timestamp | Time many days ahead of now | Stream-time can jump forward and mark other events as too late. |
| Overly old timestamp | Valid event from historical replay | May fall outside window retention or grace. |
| Numeric overflow | Converting epoch to milliseconds overflows `long` | May cause exceptions or corrupted time. |
| Producer clock skew | Producer fast/slow by minutes | Windows and joins produce inconsistent results. |

Not every old timestamp is an error. Replayed historical data may carry event times far in the past while still being completely valid. Distinguish structurally invalid timestamps from late-arriving timestamps governed by business policy.

## 7. Choosing an Invalid Timestamp Policy

Before writing an extractor, define what the application should do when a timestamp is invalid.

| Policy | When to Use | Consequence |
|---|---|---|
| Fail fast | Timestamp is mandatory; bad timestamp is a critical data error | Stops processing to avoid wrong results |
| Skip | Invalid records can be dropped per business rules | Loses records from topology; needs metrics/auditing |
| Fallback to broker timestamp | Event time is bad, but ingestion time is an acceptable substitute | Shifts semantics from event time to ingestion time for that record |
| Fallback to `partitionTime` | Time of prior record in the same partition is acceptable | Keeps record, though timestamp is no longer exact |
| Quarantine/DLT | Must preserve invalid records for investigation and remediation | Requires a separate stream prior to or outside the extractor |
| Normalize at ingestion | Timestamps can be repaired upon data intake | Reduces errors for downstream consumers |

### 7.1. Never Fall Back Silently

If event time is invalid and the extractor switches to the record timestamp, you must:

- Log with rate limiting.
- Increment a `records_timestamp_fallback_total` metric.
- Document the fallback policy in operations runbooks.
- Preserve event IDs for traceability.
- Monitor fallback rates by source and producer version.

Never mix event time and ingestion time unmarked. A dashboard might still look plausible while window results have shifted.

### 7.2. When Should Records Go to a DLT?

`TimestampExtractor` only returns a timestamp or throws an error; it has no API to forward records to another topic. If invalid records must be preserved in a DLT, handle them before Kafka Streams ingests the data:

1. Validate timestamps at the producer or ingestion service.
2. If valid, write to the standard topic.
3. If invalid, write to a quarantine topic with an error code and original payload.
4. Kafka Streams reads only the validated topic or uses a suitable extractor.

Another option is building a dedicated topology/processor to clean raw data ahead of event-time operations, keeping in mind that the extractor is still invoked at the source. You cannot expect a downstream processor to catch records that an extractor already skipped.

## 8. Writing a Custom `TimestampExtractor`

Suppose an order event has a JSON payload:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "eventTime": "2026-11-20T10:15:30Z",
  "amount": 125000
}
~~~

The application wants to use `eventTime` as event time. If the field is missing or unparseable, this example falls back to the Kafka record timestamp when valid. If both are invalid, the extractor returns `-1` so Kafka Streams skips the record.

Illustrative example using Jackson to parse JSON:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.streams.errors.StreamsException;
import org.apache.kafka.streams.processor.TimestampExtractor;

import java.time.Instant;

public class OrderEventTimestampExtractor
        implements TimestampExtractor {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    @Override
    public long extract(
            ConsumerRecord<Object, Object> record,
            long partitionTime) {

        long eventTime = readEventTime(record.value());

        if (isValid(eventTime)) {
            return eventTime;
        }

        long kafkaTimestamp = record.timestamp();

        if (isValid(kafkaTimestamp)) {
            // This fallback changes semantics to ingestion/record time.
            return kafkaTimestamp;
        }

        // Negative timestamp causes Kafka Streams to skip the record.
        return -1L;
    }

    private long readEventTime(Object value) {
        if (!(value instanceof String json)) {
            return -1L;
        }

        try {
            JsonNode root = MAPPER.readTree(json);
            JsonNode field = root.get("eventTime");

            if (field == null || field.isNull()) {
                return -1L;
            }

            if (field.isIntegralNumber()) {
                return field.longValue();
            }

            if (field.isTextual()) {
                return Instant.parse(field.asText()).toEpochMilli();
            }

        } catch (Exception exception) {
            // Production code should record a rate-limited log/metric here.
            return -1L;
        }

        return -1L;
    }

    private boolean isValid(long timestamp) {
        return timestamp >= 0;
    }
}
~~~

This example accepts `eventTime` as epoch milliseconds or an ISO-8601 UTC string such as `2026-11-20T10:15:30Z`. If your system uses other formats, define an explicit parser rather than guessing from values.

### 8.1. Checking Future Timestamps

You can add a future timestamp limit:

~~~java
private static final long MAX_FUTURE_SKEW_MS =
    5 * 60 * 1000L;

private boolean isValid(long timestamp) {
    if (timestamp < 0) {
        return false;
    }

    long latestAllowed =
        System.currentTimeMillis() + MAX_FUTURE_SKEW_MS;

    return timestamp <= latestAllowed;
}
~~~

This limit is only an example. Choose skew bounds based on NTP sync, network delay, upstream processing time, and replay requirements.

Do not enforce a rule rejecting timestamps older than X minutes from now if the application must replay historical data. Old timestamps can be valid; late-event policies belong at the window/grace layer rather than being conflated with invalid timestamps.

### 8.2. Avoid Fallback When Event Time Is Mandatory

If business rules require every record to carry a valid event time, omit the fallback to the record timestamp:

~~~java
@Override
public long extract(
        ConsumerRecord<Object, Object> record,
        long partitionTime) {

    long eventTime = readEventTime(record.value());

    if (eventTime < 0) {
        throw new StreamsException(
            "Missing or invalid eventTime for topic="
            + record.topic()
            + ", partition="
            + record.partition()
            + ", offset="
            + record.offset()
        );
    }

    return eventTime;
}
~~~

The fail-fast approach requires exception handling, alerts, and a quarantine/replay workflow. Otherwise, one bad record can cause the application to recover and repeatedly hit the same record in an error loop.

## 9. Configuring `TimestampExtractor`

There are two common ways to configure an extractor.

### 9.1. Application-Wide Default Configuration

~~~java
Properties properties = new Properties();

properties.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "orders-event-time-v1"
);
properties.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
properties.put(
    StreamsConfig.DEFAULT_TIMESTAMP_EXTRACTOR_CLASS_CONFIG,
    OrderEventTimestampExtractor.class
);
~~~

This configuration applies the default extractor to source nodes that do not specify their own extractor.

### 9.2. Per-Source Configuration

~~~java
Consumed<String, String> consumed =
    Consumed.with(Serdes.String(), Serdes.String())
        .withTimestampExtractor(
            new OrderEventTimestampExtractor()
        );

KStream<String, String> orders =
    builder.stream("orders", consumed);
~~~

This is useful when the same topology reads multiple topics with different timestamp formats.

For example:

- `orders` uses `eventTime` in JSON.
- `audit` uses the Kafka record timestamp.
- `metrics` uses epoch milliseconds in the value.

Do not use a single extractor assuming identical payload structure across all sources if data does not share a contract.

## 10. Standardizing Units and Timezones

This is a very common source of bugs when integrating multiple producers.

### 10.1. Epoch Seconds vs. Epoch Milliseconds

Unix epoch seconds currently have roughly 10 digits. Epoch milliseconds have roughly 13 digits.

Example:

~~~text
Epoch seconds:      1795169730
Epoch milliseconds: 1795169730000
~~~

If a seconds value is interpreted as milliseconds, the timestamp lands near 1970. Conversely, if milliseconds are multiplied by 1000 again, the value can exceed valid bounds.

Establish clear standards:

- Include units in field names, such as `eventTimeMs`.
- Specify type and unit in schemas.
- Producers and consumers use the same standard.
- Validation rejects out-of-range values.

Do not automatically infer units solely from digit count in production. Historical data, small timestamps, or different formats can break heuristic inference.

### 10.2. ISO-8601 and UTC

Transmit timestamps as ISO-8601 strings with explicit timezones:

~~~text
2026-11-20T10:15:30Z
2026-11-20T17:15:30+07:00
~~~

The two strings above represent the same instant given their corresponding offsets.

Avoid local strings without timezone information:

~~~text
2026-11-20 10:15:30
~~~

A unique instant cannot be determined without knowing the source's timezone.

In Java:

~~~java
long timestamp = Instant.parse(
    "2026-11-20T10:15:30Z"
).toEpochMilli();
~~~

If a source sends `LocalDateTime`, a pre-agreed `ZoneId` is required before converting to `Instant`. Do not assume the JVM timezone is the business timezone.

## 11. Invalid Timestamps and Late-Arriving Events

`TimestampExtractor` selects the timestamp, while Kafka Streams uses that timestamp in event-time operations. A record with a valid timestamp can still arrive late.

Distinguish:

- **Invalid timestamp:** cannot be interpreted or violates the timestamp contract.
- **Out-of-order event:** timestamp is smaller than an already-processed event, yet still valid.
- **Late event:** event arriving after stream-time has advanced; in windowed operations, it may arrive after the window acceptance deadline.
- **Future event:** structurally valid timestamp placed too far in the future per source policy.

Do not skip every record whose timestamp is lower than `partitionTime`. Doing so would discard valid late-arriving events.

### 11.1. Out-of-Order Does Not Mean Invalid

Example within the same partition:

~~~text
offset 100: eventTime 10:00:05
offset 101: eventTime 10:00:02
offset 102: eventTime 10:00:07
~~~

Record at offset 101 has a lower timestamp than offset 100. It may still be a valid event delivered late.

If an extractor forces non-decreasing timestamps by always replacing smaller timestamps with `partitionTime`, the application alters true event time. Only do this if business logic defines timestamps as monotonic per partition.

### 11.2. Stream-Time and Windows

Kafka Streams uses record timestamps to advance stream-time per task. In windowed aggregations, stream-time determines which windows still accept records and which have closed per the grace period.

Example 5-minute window, 1-minute grace:

~~~text
Window: 10:00 - 10:05
Grace:  1 minute

Event in window:
  eventTime = 10:04:50 -> belongs to window

Event arriving after stream-time exceeds end + grace:
  eventTime = 10:04:50 -> may be dropped because window closed
~~~

The grace period accommodates delayed data for a window of time. It does not repair timestamps, nor does it guarantee all late events will be accepted.

Modern API example:

~~~java
TimeWindows windows =
    TimeWindows.ofSizeAndGrace(
        Duration.ofMinutes(5),
        Duration.ofMinutes(1)
    );
~~~

API names may differ in older versions. Choose grace based on actual lateness distributions rather than intuition.

### 11.3. Future Timestamps Can Push Stream-Time Too Far

Suppose a corrupted record carries a timestamp in 2099 while all remaining events belong to 2026. The future record can push stream-time sharply upward. Older windows can then close prematurely, causing subsequent valid events to be treated as too late.

Therefore, validate future timestamps at ingestion or in the extractor if sources can emit bad timestamps. Future limits should align with clock synchronization and data contracts.

## 12. `TimestampExtractor` and Joins

Timestamps also affect joins, especially KStream-KStream joins using time windows.

In stream-stream joins:

- Both records must have matching keys.
- Timestamps determine the temporal relationship between the two records.
- The join window specifies the allowed time difference.
- The grace period permits delayed records within bounds.
- Incorrect timestamps can prevent matching record pairs from falling inside the window.

KStream-KTable joins and KStream-GlobalKTable joins do not use time windows the way stream-stream joins do, yet timestamps can still affect downstream operators or other event-time logic in the topology.

If a join produces no output, check keys, partitioning, timestamps, window size, grace, and state update progress.

## 13. Testing `TimestampExtractor`

Do not test only valid record timestamps. Test edge cases:

| Case | Input | Expected Outcome |
|---|---|---|
| Valid ISO-8601 | `2026-11-20T10:15:30Z` | Converts to exact epoch milliseconds |
| Epoch milliseconds | `1795169730000` | Preserved if within valid range |
| Missing `eventTime` | Field absent | Fallback, skip, or fail per policy |
| Null | `eventTime` null | Handled per policy |
| Malformed string | `eventTime` `"tomorrow"` | Skip or fail; no uncontrolled crash |
| Negative timestamp | `-1` | Invalid |
| Wrong unit | Epoch seconds passed in milliseconds field | Caught by validation |
| Future timestamp | Year 2099 | Rejected if exceeding future-skew policy |
| Late-arriving event | Timestamp lower than `partitionTime` | Accepted if event time is valid |
| First record in partition | Negative `partitionTime` | Applies explicit first-record policy |

### 13.1. Unit Tests for the Extractor

Timestamp parsing logic should be isolated into a pure function for easy testing:

~~~java
@Test
void parsesIso8601EventTime() {
    long actual = parser.parse(
        "2026-11-20T10:15:30Z"
    );

    long expected = Instant.parse(
        "2026-11-20T10:15:30Z"
    ).toEpochMilli();

    assertEquals(expected, actual);
}

@Test
void rejectsInvalidTimestamp() {
    assertEquals(-1L, parser.parse("tomorrow"));
}

@Test
void rejectsNegativeEpoch() {
    assertEquals(-1L, parser.parse("-100"));
}
~~~

If a custom extractor relies on the system clock for future-skew checks, inject a `Clock` for deterministic tests rather than calling `System.currentTimeMillis()` directly in every branch.

### 13.2. `TopologyTestDriver`

`TopologyTestDriver` lets you test how timestamps affect a topology without needing a real broker for basic logic tests.

~~~java
Properties properties = new Properties();
properties.put(
    StreamsConfig.APPLICATION_ID_CONFIG,
    "timestamp-test"
);
properties.put(
    StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
    "dummy:9092"
);

try (TopologyTestDriver driver =
         new TopologyTestDriver(topology, properties)) {

    TestInputTopic<String, String> input =
        driver.createInputTopic(
            "orders",
            Serdes.String().serializer(),
            Serdes.String().serializer()
        );

    input.pipeInput(
        "order-1",
        "{\"eventTime\":\"2026-11-20T10:15:30Z\"}",
        Instant.parse("2026-11-20T10:15:31Z")
    );
}
~~~

`TestInputTopic` can supply explicit timestamps for records. Verify outputs, window assignments, and state after piping records in the desired chronological order.

`TopologyTestDriver` does not simulate full broker timestamp policies, multi-host clock skew, network delays, or production rebalances. Those scenarios require integration tests with a Kafka cluster.

## 14. Monitoring Timestamp Quality

Treat timestamp quality as part of data quality monitoring.

Recommended metrics:

| Metric | Meaning |
|---|---|
| `records_timestamp_invalid_total` | Count of records with invalid timestamps |
| `records_timestamp_fallback_total` | Count of records using a fallback timestamp |
| `records_timestamp_skipped_total` | Count of skipped records |
| `records_timestamp_future_total` | Count of records exceeding the future threshold |
| `records_timestamp_past_total` | Count of records older than policy limits, if applicable |
| `event_time_lag_ms` | Difference between processing/ingestion time and event time |
| `partition_timestamp_regression_total` | Count of timestamp regressions within the same partition |
| `window_late_record_drop_total` | Count of records dropped from windows for arriving too late |

Not all of these metrics exist automatically in Kafka Streams. You may need to instrument the extractor, processor, or ingestion layer to emit them.

### 14.1. Log Sufficient Details for Investigation

When a timestamp is invalid, logs should include:

- Topic.
- Partition.
- Offset.
- Event ID, if available.
- Producer/source identifier.
- Raw timestamp.
- Kafka record timestamp.
- Error type or applied policy.
- Connector/producer version, if available.

Do not log full payloads if data contains PII or secrets. Use event IDs and metadata sufficient for tracing.

### 14.2. Alert on Ratios, Not Just Counts

A topic with billions of records might see several invalid timestamps per minute at a tiny ratio. A low-volume topic with 100 invalid timestamps in a minute could indicate a major incident.

Track:

- Error counts.
- Error rate as a percentage of total records.
- Error rate growth.
- Error breakdown by producer/source.
- Counts of fallback or skipped records.
- Event-time lag p95/p99.

## 15. Operations and Recovery for Bad Timestamps

If an application halts or skips records due to invalid timestamps, you need a repeatable remediation workflow:

1. Identify topic, partition, offset, and event ID.
2. Identify the producer/source that generated the record.
3. Inspect the raw payload and Kafka record timestamp.
4. Classify the error: missing field, wrong format, wrong unit, clock skew, or future timestamp.
5. Determine whether the record failed, was skipped, or fell back.
6. Fix the data contract or extractor.
7. If replay is needed, determine the offsets and data scope.
8. Prevent duplicate side effects during replay.
9. Verify windows/aggregations after data is replayed.
10. Record metrics and root cause.

If records were skipped, changing the extractor does not automatically bring those records back into the topology. You must replay from the source or from a quarantine topic holding the original records.

If records fell back to the broker timestamp, emitted outputs may carry different semantics. Replaying after fixing the extractor can yield different results; decide whether to rebuild state or emit correction events.

## 16. Event-Time Topology Example

Simple example reading order events, using a custom extractor, and aggregating event counts in 5-minute windows.

~~~java
import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.TimeWindows;
import org.apache.kafka.streams.kstream.Windowed;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Produced;
import org.apache.kafka.streams.kstream.WindowedSerdes;
import org.apache.kafka.streams.Topology;

import java.time.Duration;
import java.util.Properties;

public class OrderEventTimeApplication {

    public static void main(String[] args) {
        Properties properties = new Properties();

        properties.put(
            StreamsConfig.APPLICATION_ID_CONFIG,
            "order-event-time"
        );
        properties.put(
            StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            StreamsConfig.DEFAULT_KEY_SERDE_CLASS_CONFIG,
            Serdes.String().getClass()
        );
        properties.put(
            StreamsConfig.DEFAULT_VALUE_SERDE_CLASS_CONFIG,
            Serdes.String().getClass()
        );

        StreamsBuilder builder = new StreamsBuilder();

        KStream<String, String> orders = builder.stream(
            "orders",
            Consumed.with(Serdes.String(), Serdes.String())
                .withTimestampExtractor(
                    new OrderEventTimestampExtractor()
                )
        );

        KTable<Windowed<String>, Long> eventCounts = orders
            .groupByKey(
                Grouped.with(Serdes.String(), Serdes.String())
            )
            .windowedBy(
                TimeWindows.ofSizeAndGrace(
                    Duration.ofMinutes(5),
                    Duration.ofMinutes(1)
                )
            )
            .count(
                Materialized.as("order-event-counts")
            );

        eventCounts.toStream().to(
            "order-event-counts",
            Produced.with(
                WindowedSerdes.timeWindowedSerdeFrom(String.class),
                Serdes.Long()
            )
        );

        Topology topology = builder.build();
        System.out.println(topology.describe());

        KafkaStreams streams = new KafkaStreams(topology, properties);
        streams.start();

        Runtime.getRuntime().addShutdownHook(
            new Thread(streams::close)
        );
    }
}
~~~

This is an illustrative skeleton. In a real project, ensure `Produced` and `WindowedSerdes` are imported, select aggregation keys appropriate to business logic, declare explicit schemas, and verify APIs for your Kafka Streams version. If using `groupBy()` to change keys, the topology may create a repartition topic before aggregating.

## 17. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `StreamsException` reporting invalid timestamp | Default extractor encountered negative or invalid timestamp | Inspect Kafka record timestamp and pick fail/skip/fallback policy |
| Record skipped with no output | Extractor returned negative timestamp or `LogAndSkipOnInvalidTimestamp` dropped record | Check logs/metrics and replay if the record must be processed |
| Events land in year 1970 | Epoch seconds interpreted as milliseconds | Standardize timestamp units in producer/schema |
| Windows close too early | A record with a future timestamp jumped stream-time ahead | Inspect future timestamps and enforce skew bounds |
| Windows reject late events | Events arrive after `end + grace` | Adjust grace per lateness distribution or handle late data separately |
| Join produces no output | Timestamps outside join window or keys do not match | Check timestamps, window, grace, keys, and partitioning |
| Timestamps jump forward/backward abnormally | Producer clock skew or out-of-order delivery | Measure clock skew and distinguish valid out-of-order records |
| Extractor fails parsing JSON | Payload violates schema or value is not `String` | Verify Serdes, schema versions, and raw payloads |
| Replay produces different results | Extractor or fallback policy changed | Plan state rebuild/correction and deduplication |
| Many records use broker timestamp | `eventTime` missing or unparseable | Monitor fallback rate and fix producer contract |
| First partition record skipped | Fallback `partitionTime` has no value yet | Define an explicit first-record policy |
| Historical data dropped | Extractor applies inappropriate age limit | Distinguish valid replays from invalid timestamps |

## 18. Production Design Checklist

Before deploying a `TimestampExtractor`, confirm:

1. Have you determined whether business logic needs event time, ingestion time, or processing time?
2. Do producers agree on timestamp format and timezone?
3. Are timestamp units epoch milliseconds or ISO-8601?
4. Does the Kafka topic use `CreateTime` or `LogAppendTime`?
5. Is the default extractor sufficient for source timestamp quality?
6. Is the invalid timestamp policy fail, skip, or fallback?
7. Does fallback mix event time and ingestion time?
8. Do skipped records require quarantine or replay?
9. Is `partitionTime` used strictly within partition scope?
10. Are out-of-order event timestamps accepted?
11. Does future skew have thresholds and metrics?
12. Is window grace based on actual late-event distributions?
13. Have negative, null, malformed, wrong-unit, and future timestamps been tested?
14. Have late-arriving events and first-record-in-partition cases been tested?
15. Do metrics track invalid, fallback, skipped, and event-time lag?
16. Is there a replay or state rebuild procedure when changing extractors?
17. Is logging sensitive payloads avoided during investigations?

## 19. Hands-On Exercises

### Exercise 1: Observing Kafka Record Timestamps

1. Create topic `orders-time-lab`.
2. Send records with producer-supplied timestamps.
3. Read record metadata and print timestamps.
4. Configure the topic with `CreateTime` and retry.
5. Configure the lab environment with `LogAppendTime` if the broker permits.
6. Compare producer timestamps against broker-stored timestamps.

### Exercise 2: Using the Default Extractor

1. Create a Kafka Streams application reading a topic with valid timestamps.
2. Do not configure a custom extractor.
3. Verify the topology uses record timestamps.
4. Inject a record without a valid timestamp via test input.
5. Observe `FailOnInvalidTimestamp` and its error behavior.

### Exercise 3: Comparing Fail and Skip

1. Run the topology with `FailOnInvalidTimestamp`.
2. Send one valid record and one invalid record.
3. Observe the application and logs.
4. Switch to `LogAndSkipOnInvalidTimestamp`.
5. Resend the same data in the lab topic.
6. Compare output records and needed metrics.

### Exercise 4: Custom Event-Time Extractor

1. Create payloads containing ISO-8601 `eventTime`.
2. Implement `OrderEventTimestampExtractor`.
3. Send records with valid `eventTime`, missing field, and invalid format.
4. Test falling back to the Kafka record timestamp.
5. Check event-time lag and fallback counters.
6. Remove fallback to test fail/skip policies.

### Exercise 5: Out-of-Order and Grace Periods

1. Create a 5-minute window with a 1-minute grace period.
2. Send an event with timestamp 10:00:10.
3. Send an event with timestamp 10:00:05 afterward.
4. Send a record advancing stream-time past `end + grace`.
5. Resend an event belonging to the old window.
6. Observe which records are accepted or dropped.

### Exercise 6: Future Timestamps

1. Send a record with a timestamp many years in the future.
2. Observe stream-time and window behavior in the lab environment.
3. Add future-skew validation.
4. Resend the record and confirm the fail/skip/fallback policy.
5. Evaluate impact if a future record had already been processed earlier.

## 20. Self-Check Questions

1. How does event time differ from ingestion time and processing time?
2. How do `CreateTime` and `LogAppendTime` differ?
3. Can offsets be used instead of timestamps?
4. What is the method signature of `TimestampExtractor`?
5. Which record's time does `partitionTime` represent?
6. How does `FailOnInvalidTimestamp` handle negative timestamps?
7. When is `LogAndSkipOnInvalidTimestamp` appropriate?
8. What risks come with `UsePartitionTimeOnInvalidTimestamp`?
9. Why is `WallclockTimestampExtractor` unsuitable for event-time analytics?
10. Are missing timestamps and old timestamps always errors?
11. What happens when epoch seconds are interpreted as milliseconds?
12. Why is an explicit timezone needed in payloads?
13. Can `TimestampExtractor` send invalid records directly to a DLT?
14. How do out-of-order events differ from invalid timestamps?
15. How does stream-time affect windows?
16. How does a grace period help handle late events?
17. How can one record with a future timestamp affect other records?
18. Why should you not force timestamps to always increase per partition if business logic allows late events?
19. Which metrics are needed to monitor timestamp quality?
20. What should be kept in mind when changing extractors and replaying data?

## Conclusion

`TimestampExtractor` determines the timestamp Kafka Streams uses for records inside a topology. Timestamps can come from Kafka records, payloads, headers, or the processing clock depending on semantics. Event time fits analysis by business occurrence time; ingestion time reflects intake time; processing time reflects when the application processes records.

When timestamps are invalid, choose a clear policy: fail to protect correctness, skip when business rules allow discarding, or fall back when accepting a shift in time semantics. `TimestampExtractor` does not automatically route bad records to a DLT and does not sort records by event time.

Valid timestamps can still arrive out-of-order or late. Stream-time, windows, and grace periods determine whether late records are still accepted. Future timestamps can push stream-time far ahead, so enforce clock skew, unit, timezone, and future-bound checks. Test edge cases, measure invalid/fallback/skip rates, and prepare replay procedures before going to production.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Timestamp | Time attached to a Kafka record, typically in milliseconds since the Unix epoch. |
| `CreateTime` | Timestamp supplied or assigned by the producer/client when creating a record. |
| `LogAppendTime` | Timestamp assigned by the broker when appending a record to the log. |
| Event time | Time when the business action or event actually occurred. |
| Ingestion time | Time when data was ingested into Kafka or the streaming system. |
| Processing time | Time when the application actually processes the record. |
| `TimestampExtractor` | Interface that selects timestamps for input records in Kafka Streams. |
| `partitionTime` | Timestamp marker maintained from previously processed records in the same partition. |
| `FailOnInvalidTimestamp` | Extractor that throws an error when a Kafka record has an invalid timestamp. |
| `LogAndSkipOnInvalidTimestamp` | Extractor that logs and skips records with invalid timestamps. |
| `UsePartitionTimeOnInvalidTimestamp` | Extractor that uses `partitionTime` when a record timestamp is invalid. |
| `WallclockTimestampExtractor` | Extractor that uses the system clock at processing time. |
| Stream-time | Time progression concept in Kafka Streams driven by record timestamps. |
| Out-of-order event | Event whose timestamp is not in monotonically increasing order when processed. |
| Late event | Event arriving after topology time progression or past window/grace limits. |
| Grace period | Extra time window allowing late-arriving events to update a window. |
| Tombstone | Record with a key and `null` value used to delete a key in a changelog table. |
| Timestamp skew | Timestamp offset/drift between sources, brokers, and processing systems. |
