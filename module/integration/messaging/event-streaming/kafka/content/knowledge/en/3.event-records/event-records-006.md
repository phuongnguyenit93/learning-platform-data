# CreateTime, LogAppendTime, and business occurrence time

## Objectives

A Kafka record has a timestamp, but that timestamp is not by default the moment the business event actually occurred. This lesson distinguishes between the producer-created timestamp, the broker-recorded timestamp, and the time inside business data. You will configure `CreateTime`/`LogAppendTime`, observe timestamps in a Java consumer, and choose the right time type when building event-time processing.

After this lesson, you will be able to:

- Explain the meaning and origin of `CreateTime`, `LogAppendTime`, event time, and processing time.
- Configure the timestamp type on a broker or topic and inspect the effective configuration.
- Explicitly assign a timestamp to a `ProducerRecord` and read the timestamp/type from a `ConsumerRecord`.
- Analyze clock skew, late-arriving events, replay, and record ordering when processing by time.
- Design an event schema that preserves business time even when the Kafka timestamp carries a different meaning.

## 1. Why distinguish multiple types of time?

Consider an order created at 09:00:00 in the sales system, sent by the producer at 09:00:02, appended to the log by the broker at 09:00:03, and processed by the consumer at 09:00:05. The same record can relate to four different points in time:

| Time type | Example | Question answered |
|---|---|---|
| Business event time | 09:00:00 | When did the business event actually occur? |
| Producer/create time | 09:00:02 | When did the producer create/send the record? |
| Log append time | 09:00:03 | When did the broker write the record into the log? |
| Processing time | 09:00:05 | When did the application process the record? |

These times may coincide, but they should not be treated as identical. A producer can be stalled before sending; the network can be slow; a broker can receive a record late; a consumer can process long afterward or reread old data.

Kafka stores the timestamp in record metadata as epoch milliseconds. This timestamp is useful for observability and stream processing, but it does not replace a business time field in the payload. Choosing the timestamp type determines the meaning of that metadata.

## 2. CreateTime

`CreateTime` is Kafka's default timestamp mode. The broker preserves the timestamp sent by the producer in the record. If the application does not specify a timestamp, the Kafka producer client typically assigns the current time when sending the record.

Because the producer controls this value, the application can deliberately use the business occurrence time as the Kafka record timestamp. For example, an event replayed hours later can still carry the timestamp from when the business event occurred if the producer reads the original timestamp from the data source and sets it on the record.

However, Kafka does not know on its own whether the producer-supplied timestamp is business time. If the producer simply uses its own machine clock, `CreateTime` reflects record creation time at the producer. To give it event-time semantics, the application must explicitly set the proper value.

**Advantages**

- Suitable for processing based on when the event occurred, especially when the producer has reliable event time.
- Preserves the original timestamp when records are forwarded or replayed, if the pipeline preserves that value.
- Can represent late-arriving events without turning broker arrival time into event occurrence time.

**Points to control**

- Producer clocks can drift from one another or from real time.
- A producer might send an incorrect timestamp, in the future or too far in the past.
- During data replay, the original timestamp can be much older than the current Kafka write time.

Kafka provides the `message.timestamp.difference.max.ms` configuration to bound how far a message timestamp can deviate from the broker clock when using `CreateTime`. Set the limit according to data characteristics and replay policies; too tight a value can reject valid late records, while too wide a value weakens detection of abnormal timestamps.

## 3. LogAppendTime

`LogAppendTime` instructs the broker to overwrite the producer-supplied timestamp with the time the broker appends the record to the log. When a consumer reads the record, the timestamp reflects when the broker received and recorded the record, rather than when the producer created it.

This mode is useful when you need a centralized Kafka-side time reference to measure producer-to-broker latency or observe ingest rates. Even if a producer sends a record with a business timestamp from hours earlier, the broker stamps it with the current append time.

**Advantages**

- Timestamps are taken from broker clocks, reducing differences among producers in the same cluster when comparing ingestion times.
- Useful for ingest analysis, pipeline operations, and identifying when a record entered the log.
- Producers cannot arbitrarily set any timestamp as the final Kafka timestamp.

**Points to control**

- The timestamp no longer represents business time or producer record creation time.
- Brokers have multiple nodes; broker clocks still need synchronization for consistent time analysis.
- During replay, the new timestamp reflects the current append pass, so it alone cannot restore the original event time.

`LogAppendTime` does not add a business timestamp field to the payload. If the application needs to know when the event happened, the payload must still store that time.

## 4. Comparing CreateTime and LogAppendTime

| Criterion | `CreateTime` | `LogAppendTime` |
|---|---|---|
| Who determines the Kafka timestamp? | Producer; client may auto-assign current time if application omits it | Broker at append time |
| Typical meaning | Time producer created the record; can be set by application to event time | Time broker wrote the record to the log |
| Impact of producer clock | Yes | Does not directly determine final timestamp |
| Suitable for | Event-time when producer supplies reliable timestamps | Ingest-time and measuring broker ingestion timing |
| On replay | Can preserve old timestamp if producer preserves it | Receives new append timestamp |
| Primary risk | Clock skew or wrong producer-supplied timestamp | Loss of event-time meaning if relying solely on Kafka timestamp |

There is no single right choice for every system. Identify the business question first: do you need to know when the event happened, or when Kafka received the record? If you need both, store business event time in the payload and choose the Kafka timestamp according to operational or stream-processing needs.

## 5. Business event time and processing time

Business event time is when the event occurred in the business domain. For example:

- `OrderCreated`: when the order was created.
- `PaymentCaptured`: when the payment gateway confirmed payment capture.
- `SensorMeasured`: when the sensor took the measurement.
- `ShipmentDelivered`: when the delivery was confirmed.

Processing time is when a component processes the record. On a consumer, that is usually when the application starts or finishes processing. A record replayed today keeps the business event time of the day it originally occurred, while its processing time is today.

An example payload can store multiple time points with names clearly conveying their meaning:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "orderId": "O-1001",
  "occurredAt": "2026-11-20T09:00:00.000Z",
  "sourceCreatedAt": "2026-11-20T09:00:01.250Z"
}
```

`occurredAt` is when the business event occurred. `sourceCreatedAt` can be useful if you need to analyze the interval from business occurrence to when the service created the event. Avoid generic names like `time` or `timestamp` without clearly defined semantics.

In Java, represent absolute instants with `Instant` and serialize in ISO-8601 UTC (trailing `Z`) or clearly defined epoch milliseconds. Avoid sending local date-time strings without an offset or time zone, since the same string can be interpreted as different instants across environments.

## 6. Configuring the timestamp type

### 6.1. Broker configuration

In `server.properties`, configure:

```properties
# Keep producer-supplied timestamp (default mode)
message.timestamp.type=CreateTime

# Applies only when message.timestamp.type=CreateTime
# Reject timestamps deviating from broker clock beyond this limit
message.timestamp.difference.max.ms=86400000
```

Change to `LogAppendTime` if you want the broker to stamp the append time:

```properties
message.timestamp.type=LogAppendTime
```

`message.timestamp.difference.max.ms` only applies to `CreateTime`; it does not turn `CreateTime` into event time, nor does it validate timestamp fields inside the payload. Check the configuration documentation for the exact Kafka version you operate before changing values on a live cluster.

### 6.2. Topic-specific configuration

Kafka supports configuring `message.timestamp.type` at the topic level. For example, setting topic `orders-ingest` to use `LogAppendTime`:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders-ingest \
  --alter --add-config message.timestamp.type=LogAppendTime
```

Read back the topic configuration:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders-ingest --describe
```

If you want the topic to drop its override and revert to the broker-inherited default, delete the topic-specific config:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders-ingest \
  --alter --delete-config message.timestamp.type
```

When creating a new topic, you can also specify the configuration at creation time:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders-ingest --partitions 3 --replication-factor 1 \
  --config message.timestamp.type=LogAppendTime
```

Verify the effective configuration after making changes. In multi-broker environments, understand the configuration scope and rollout process for your Kafka version; do not assume editing a single local config file updates the entire cluster uniformly.

## 7. Setting timestamps from a Java producer

In the Java Kafka Producer API, `ProducerRecord` has constructors that accept a timestamp in epoch milliseconds. To use business time as the Kafka timestamp, the application must explicitly convert `Instant` to milliseconds:

```java
Instant occurredAt = order.getOccurredAt();
String key = order.getId();
String value = objectMapper.writeValueAsString(orderCreatedEvent);

ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    null,                       // partition: let the partitioner choose
    occurredAt.toEpochMilli(),  // timestamp: business event time
    key,
    value
);

producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        // Log send error and handle according to the application's retry policy
        logger.error("Cannot publish order event", exception);
        return;
    }

    logger.info("Published topic={}, partition={}, offset={}, timestamp={}",
        metadata.topic(), metadata.partition(), metadata.offset(),
        metadata.timestamp());
});
```

This example carries event-time semantics when the topic/broker uses `CreateTime`. If the topic uses `LogAppendTime`, the broker replaces the timestamp with the append time; `occurredAt` in the payload remains unchanged.

If a constructor accepting a timestamp is not used and the application sends a record with a `null` timestamp, the producer client assigns the record creation time. That does not automatically turn the timestamp into business event time. Check both how the producer constructs `ProducerRecord` and the topic's timestamp type configuration when investigating data.

## 8. Reading timestamps in a Java consumer

`ConsumerRecord` provides both the timestamp value and timestamp type:

```java
ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, String> record : records) {
    long kafkaTimestampMillis = record.timestamp();
    TimestampType timestampType = record.timestampType();

    Instant kafkaTimestamp = Instant.ofEpochMilli(kafkaTimestampMillis);
    Instant processingStartedAt = Instant.now();

    OrderCreatedEvent event = objectMapper.readValue(
        record.value(), OrderCreatedEvent.class);
    Instant businessEventTime = event.occurredAt();

    Duration eventToProcessing = Duration.between(
        businessEventTime, processingStartedAt);

    logger.info(
        "topic={}, partition={}, offset={}, timestampType={}, kafkaTimestamp={}, eventTime={}, processingStartedAt={}, eventToProcessingMs={}",
        record.topic(), record.partition(), record.offset(), timestampType,
        kafkaTimestamp, businessEventTime, processingStartedAt,
        eventToProcessing.toMillis());
}
```

Explanation:

- `record.timestamp()` is the timestamp metadata Kafka returns for the record.
- `record.timestampType()` indicates whether the timestamp is `CREATE_TIME` or `LOG_APPEND_TIME` (the API also has a no-timestamp state for corresponding cases).
- `event.occurredAt()` is the business time defined by the schema and producer.
- `processingStartedAt` is taken by the consumer from the application clock at processing time.

If `timestampType` is `LOG_APPEND_TIME`, the difference between `record.timestamp()` and when the producer created/sent the record can estimate time prior to broker append, provided clocks are synchronized and the reference timestamps share the same semantics. If it is `CREATE_TIME`, that difference only has meaning per the value the producer assigned; do not assume it represents ingest latency.

## 9. Event time in Kafka Streams

Kafka Streams uses record timestamps to determine time for windowed operations such as tumbling, hopping, or session windows. A timestamp extractor determines the time assigned to a record during stream processing.

By default, Kafka Streams extracts the timestamp from the Kafka record. If the producer sets the Kafka timestamp to business event time and the topic uses `CreateTime`, this default may fit. If the topic uses `LogAppendTime` but calculations require business time, extract `occurredAt` from the payload using a custom `TimestampExtractor`.

Illustrative extractor example:

```java
public final class OrderEventTimestampExtractor
        implements TimestampExtractor {

    private final ObjectMapper objectMapper;

    public OrderEventTimestampExtractor(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public long extract(ConsumerRecord<Object, Object> record,
                        long partitionTime) {
        try {
            // This example assumes value has already been decoded into a String.
            String json = (String) record.value();
            OrderCreatedEvent event = objectMapper.readValue(
                json, OrderCreatedEvent.class);
            return event.occurredAt().toEpochMilli();
        } catch (Exception exception) {
            throw new IllegalArgumentException(
                "Invalid event-time in record at offset " + record.offset(),
                exception);
        }
    }
}
```

This is a conceptual example: in real applications, use a deserializer matching the value type, validate nulls/ranges/time zones, define a policy for missing or invalid timestamps, and avoid re-parsing JSON if the serializer/deserializer already produced a typed object. Do not silently replace an invalid event time with `Instant.now()`, as that turns invalid data into a processing-time timestamp and skews window results.

If the goal is processing-time semantics, you can use an application-clock-based timestamp extractor such as `WallclockTimestampExtractor`. When choosing an extractor, document the semantics clearly in the topology documentation so operators understand whether time windows are based on event time or processing time.

## 10. Late-arriving events, replay, and ordering

### Late-arriving events

An event with `occurredAt=09:00` that arrives at Kafka at 09:10 can be completely valid data: network disruption, offline devices, batch uploads, or prolonged retries. With `CreateTime` set to event time, the record still carries timestamp 09:00. With `LogAppendTime`, the Kafka timestamp will be around 09:10; the payload must still retain `occurredAt=09:00`.

In event-time windowed processing, an event arriving after a window has nearly closed or already closed is called a late event. Kafka Streams provides a grace period configuration for windows to allow an interval for accepting late events. Choose the grace period based on real-world latency, business requirements, and state retention costs; there is no single correct value for every topology.

### Replay and backfill

Replay can happen when consumers reset offsets, during system recovery, or when backfilling historical data. During replay:

- `CreateTime` can retain the old timestamp if the producer re-emits the original value.
- `LogAppendTime` reflects the new log append pass.
- Processing time reflects when the consumer reprocesses the record.
- Business event time must be preserved in the payload or authoritative data source.

Therefore, a dashboard measuring current ingest and a revenue report grouped by business occurrence date may require two different time fields. If only one timestamp is used, replay can distort either operational metrics or business metrics.

### Timestamps do not determine log order

Kafka guarantees record ordering by offset within each partition. Timestamps do not reorder the log and do not create a global order across partitions. Two records with close or inverted timestamps are still read in the offset order of their respective partitions.

If business logic needs ordering per entity, pick a stable key (e.g., `orderId`) so events for that entity land in the same partition, and rely on offsets for the recorded order. Timestamps remain helpful for time analysis, but do not replace partition ordering.

## 11. Clock synchronization and time data quality

When comparing timestamps across machines, synchronize clocks using NTP or an equivalent time synchronization service. Clock skew can produce:

- Record `CreateTime` in the future relative to the broker.
- Negative latency when subtracting producer time from broker time.
- Events appearing on the wrong date/hour when local time is serialized without a time zone.
- Timestamp ordering differing from actual occurrence or append order.

Principles to apply:

1. Use UTC for absolute instants; serialize as ISO-8601 with `Z` or an explicit offset.
2. Name fields semantically, such as `occurredAt`, `sourceCreatedAt`, `receivedAt`, and `processedAt`.
3. Define clearly which system is the authoritative source for business event time.
4. Validate missing, malformed, out-of-range, or far-future timestamps.
5. Synchronize producer, broker, and consumer clocks; monitor clock skew as an operational signal.
6. Never infer global business order solely from timestamps or offsets across different partitions.

## 12. Choosing timestamps by requirement

| Need | Recommended design |
|---|---|
| Calculate revenue by the day the order was actually created | Store `occurredAt` in the event; use it as event-time in streams/tables or analytics |
| Measure time from when Kafka received the record | Use `LogAppendTime` or a clearly recorded ingest timestamp |
| Replay historical data while still computing accurate business windows | Preserve business event time; consider `CreateTime` and an appropriate extractor |
| Measure consumer processing duration | Record processing time at the consumer/observability layer; do not substitute business event time |
| Compare events of the same order | Use a stable key to land in the same partition and rely on offset for log order |

A common design is to keep `occurredAt` in the payload as the authoritative business data, and set the Kafka record timestamp to `CreateTime` if default event-time is desired, or `LogAppendTime` if a broker-issued ingest timestamp is needed. Consumers and Kafka Streams must know explicitly which reference is in use.

## 13. Practice exercises and self-check

### Practice A — Observing the two timestamp types

1. Create a topic `timestamp-lab` with three partitions and a replication factor suited for the lab environment.
2. Configure the topic to use `CreateTime`, then send two records: one without specifying a timestamp and one with a timestamp several minutes in the past.
3. Read with a Java consumer and print `record.timestamp()` and `record.timestampType()`.
4. Switch the topic to `LogAppendTime` and resend the record with the old timestamp.
5. Compare the timestamps read by the consumer and explain why the payload still needs `occurredAt`.

### Practice B — Measuring event-to-ingest and event-to-processing

1. Create a payload with `occurredAt` in UTC.
2. Have the producer set the Kafka timestamp equal to `occurredAt` and send the record.
3. Have the consumer read `occurredAt`, the Kafka timestamp, and record `processedAt=Instant.now()`.
4. Calculate `eventToProcessing = processedAt - occurredAt`.
5. Repeat with a `LogAppendTime` topic and compare `appendToProcessing` against `eventToProcessing`.
6. Try sending an event with `occurredAt` 10 minutes in the past and explain its effect on event-time windows.

### Self-check questions

1. When a topic uses `CreateTime`, what determines the value of `ConsumerRecord.timestamp()`?
2. Why is `CreateTime` not by default the business event time?
3. When using `LogAppendTime`, how does the Kafka timestamp change when a record is replayed?
4. If you need to count orders by business occurrence date, which time field should be used and why?
5. Does Kafka guarantee ordering by timestamp or by offset? What is the scope of that ordering guarantee?
6. Why can clock skew produce negative latency?
7. When Kafka Streams needs the event time from the payload while the topic uses `LogAppendTime`, which component must be configured?

## Conclusion

`CreateTime` preserves the producer's timestamp, `LogAppendTime` uses the broker's append time, while business event time and processing time are concepts belonging to application data and processing lifecycle. Store business occurrence time in a clearly named field in the event schema, choose the Kafka timestamp type according to purpose, and use offset/partition to understand log order. This design enables your system to handle late events, replays, and latency analysis without conflating different time references.
