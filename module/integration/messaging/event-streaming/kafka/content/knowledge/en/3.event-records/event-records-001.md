# Record structure: key, value, headers, timestamp, partition, and offset

In Apache Kafka, a record is the logical unit of data that a producer sends to a topic and a consumer reads out. A record typically carries the event content in `key` and `value`, along with metadata such as `headers` and `timestamp`. When written to the log, the record belongs to a `partition` and has an `offset` that identifies its position within that partition.

Understanding each component clearly helps you design proper partitioning keys, preserve event ordering according to business requirements, trace requests across services, and handle data replay safely. In the Kafka module, these concepts are the foundation for implementing producers, consumer groups, retries, replication, and event streams in Java/Spring Kafka.

## 1. Record in a Kafka event stream

A basic flow can be visualized as follows:

```mermaid
flowchart LR
    A[Event object in application] --> B[Serializer]
    B --> C[ProducerRecord]
    C --> D[Partitioner]
    D --> E[Topic partition]
    E --> F[Offset assigned on append]
    F --> G[ConsumerRecord]
    G --> H[Deserializer]
    H --> I[Application processes event]
```

The producer starts with an object in the application, such as `OrderCreated`. The serializer converts the key and value into bytes. The producer creates the record, selects a partition, and sends the data to the broker. The partition leader broker appends the record to the partition log and assigns an offset. The consumer fetches the data, and the Kafka client provides a `ConsumerRecord` to the application after deserializing the key/value.

Two perspectives need to be distinguished:

- **Record in the Kafka protocol/storage** contains data fields such as key, value, headers, and timestamp. Records are placed inside a record batch.
- **The Java client API** provides `ProducerRecord` for sending and `ConsumerRecord` for receiving. The receiving API also includes topic, partition, offset, and timestamp information so the application knows where the record came from.

Partition and offset are the positional context of a record in the Kafka log. They are not business data that the application needs to embed into the value.

## 2. Overview of components

| Component | Role | Design question to answer |
| --- | --- | --- |
| `key` | Identifies or groups records; usually participates in determining the partition. | Which events must go to the same partition to preserve ordering? |
| `value` | Main payload containing the event content. | What data does the consumer need to process, and how is schema versioning managed? |
| `headers` | Additional metadata attached to the record as key/byte-value pairs. | What trace ID, event type, or schema information needs to be passed? |
| `timestamp` | Timestamp of the record according to Kafka's timestamp policy. | Should event creation time or broker log-append time be used? |
| `partition` | Log partition to which the record is written. | Which key should be used to distribute load and preserve ordering? |
| `offset` | Logical position of the record within a partition. | How far has the consumer read, and from which position should it resume? |

An example order event can be represented at the application level as follows:

```json
{
  "key": "ORD-1001",
  "value": {
    "orderId": "ORD-1001",
    "customerId": "CUS-42",
    "total": 129000,
    "currency": "VND",
    "occurredAt": "2026-11-20T08:30:00Z"
  },
  "headers": {
    "event-type": "OrderCreated",
    "schema-version": "1",
    "trace-id": "trc-8f31"
  },
  "timestamp": "2026-11-20T08:30:00Z",
  "partition": 2,
  "offset": 105
}
```

This is an illustrative way to read a record, not Kafka's JSON wire format. In the example, `partition=2` and `offset=105` are metadata determined by Kafka on write; the application does not set these two values inside the payload itself.

## 3. Key: routing and identifying events

Key is an optional piece of data serialized into bytes. A producer can use the key to route related records to the same partition. For example, if changes to an order must be processed in order, using `orderId` as the key is usually the appropriate choice.

### How the partitioner uses the key

If the application does not specify a concrete partition, the producer calls the partitioner to choose a partition. With the Java producer's default partitioner, the serialized key is hashed to determine the partition. Records with the same key are usually routed to the same partition as long as the partition count and routing configuration remain unchanged.

When the key is null, the producer can use sticky partitioning to send multiple consecutive records to one partition over a period of time, enabling efficient batching. Exact behavior depends on the partitioner and client version; the application can replace the default partitioner with a custom configuration.

Example:

| Key | Meaning | Routing goal |
| --- | --- | --- |
| `ORD-1001` | Order 1001 | Group events for this order into the same partition. |
| `ORD-1002` | Order 1002 | Can reside in another partition to increase parallel processing. |
| `CUS-42` | Customer 42 | Suitable if ordering must be preserved per customer instead of per order. |
| `null` | No routing key | Producer selects a partition using the strategy for keyless records. |

### Choosing a key by business invariants

Choose the key based on the entity for which event ordering must be preserved. If the requirement is that all state changes of an order follow the exact sequence, the key should be `orderId`. If the requirement is that all transactions of an account be serialized, the key can be `accountId`.

Kafka guarantees append order within a single partition. Kafka does not guarantee total ordering across multiple partitions. Therefore, two events belonging to the same business process but having different keys may be processed in parallel and observed in a different order.

### Notes when changing the partition count

With hash-based partitioning, increasing the partition count can change the partition chosen for a key on subsequent sends. Old records remain in the old partition, while new records may go to a different partition. If the application relies on key-based ordering over a long period, you need to plan partition scaling and evaluate the impact on routing before making changes.

The key can also participate in log compaction. For a topic with `cleanup.policy=compact` enabled, Kafka retains the latest value per key during compaction (along with tombstone and retention rules). Therefore, the key must be stable and accurately reflect the identity of the entity whose state the topic intends to store.

## 4. Value: main content of the event

Value is the record's payload, converted into bytes by the serializer before sending. Applications can use JSON, Avro, Protocol Buffers, String, byte array, or a custom format. Kafka stores bytes and does not interpret the business meaning of the payload itself.

A good value should contain enough information for the consumer to process the event according to the agreed contract. For example:

```java
public record OrderCreated(
        String orderId,
        String customerId,
        BigDecimal total,
        String currency,
        Instant occurredAt
) {}
```

A JSON serializer can convert this object into JSON. The consumer must configure a matching deserializer to convert bytes back into `OrderCreated`. Producer and consumer must agree on the schema, version compatibility rules, and how to handle added or removed fields.

### Distinguishing null value and empty value

The following two cases are not the same:

- **Null value**: the record has no value payload. For a compacted topic, a record with a key and a null value is used as a *tombstone* to mark that key for deletion from the compacted state.
- **Empty value**: the value is a byte array of length 0. This is still an existing value, not a tombstone.

A tombstone must have a key to identify which record is deleted. Tombstones are retained according to the topic's tombstone retention policy before the log cleaner can remove them; consumers must understand that compaction does not necessarily remove data immediately. For topics without compaction enabled, a null value is simply a record with a null payload and does not automatically carry key-deletion semantics.

You should not put arbitrarily large data into a single record without considering message size limits, producer/consumer memory, latency, and replication cost. The payload should focus on the event; large binary data can be stored in object storage with only a reference and necessary metadata placed in Kafka.

## 5. Headers: metadata attached to a record

Headers allow the producer to attach metadata without adding technical fields to the value schema. In the Java Kafka client, each header has a string name and a byte array value. A record can have multiple headers with the same name; therefore, do not assume header names are always unique.

Some common purposes:

- `trace-id` or `correlation-id`: link logs and traces across services.
- `event-type`: identify the event type when a topic carries multiple event types.
- `schema-version` or schema ID: help select the appropriate schema/version.
- `content-type`: describe the payload format.
- Metadata supporting integration or routing at the application layer.

Headers do not replace the value. If a consumer needs data to execute business logic, that data should belong in the payload and schema contract. Headers are suitable for metadata supporting transport, observability, and decoding.

Example of adding headers in Java:

```java
List<Header> headers = List.of(
    new RecordHeader("event-type",
        "OrderCreated".getBytes(StandardCharsets.UTF_8)),
    new RecordHeader("trace-id",
        traceId.getBytes(StandardCharsets.UTF_8)),
    new RecordHeader("schema-version",
        "1".getBytes(StandardCharsets.UTF_8))
);
```

On the consumer side, use `lastHeader(name)` if you only need the last value of a header with that name. If the contract allows multiple headers with the same name, iterate through all `headers(name)` so no value is missed. A header value can be null; check for null before converting bytes to a string.

Do not use headers to transmit large payloads or secrets. Headers are still part of the record data, can be stored in the log, and are transmitted across brokers/consumers; apply data protection policies and avoid putting tokens, passwords, or sensitive information here.

## 6. Timestamp: time of the record

Kafka timestamps are represented in milliseconds since the Unix epoch. Distinguish the Kafka record timestamp from business time fields in the payload, such as `occurredAt`.

Kafka supports two common timestamp types:

| Type | Meaning |
| --- | --- |
| `CreateTime` | Time provided by the producer. If the producer does not set a timestamp explicitly, the client usually uses the time the record is sent. |
| `LogAppendTime` | Time the broker writes the record to the log; the broker overwrites the timestamp on append. |

The timestamp policy is controlled by the topic/broker timestamp configuration, typically called `message.timestamp.type`. When analyzing end-to-end latency, determine which timestamp is being used. With `CreateTime`, the timestamp can be affected by the producer machine's clock. With `LogAppendTime`, the recorded time reflects when the broker appended the record, not when the business event actually occurred.

For example, an order is created at 08:30, but the network is disrupted and the producer sends successfully at 08:32. The `occurredAt` field in the value can keep 08:30. The Kafka timestamp can be 08:30 if `CreateTime` is used and the producer sends the event timestamp, or close to 08:32 if `LogAppendTime` is used. Keeping business time separate in the payload ensures consumers do not lose semantics when the timestamp policy changes.

Timestamps are useful for latency observation, event-time processing, and certain log management operations. However, do not treat them as an absolute ordering clock across multiple producers; system clocks can drift and records are written to different partitions.

## 7. Partition: scope of storage and ordering

A topic is divided into one or more partitions. Each partition is an ordered append-only log, stored on a broker and optionally replicated to other brokers. A producer sends a record to a specific partition or lets the partitioner choose.

There are three common ways to determine the partition:

1. The application specifies the partition in `ProducerRecord`. This is useful when there is a custom routing strategy, but the application must manage the consequences when topology changes.
2. The application provides a key and lets the default partitioner choose the partition based on the serialized key.
3. The application provides neither key nor partition; the producer uses the keyless distribution strategy to leverage batching and load distribution.

Partition defines the scope of ordering. If all records of an order go into partition 2, Kafka preserves their append order within partition 2. A consumer group can distribute partitions across multiple consumers for parallel processing, but a single partition at any given time is assigned to at most one consumer in the same group.

The partition count is an architectural decision: too few partitions can limit parallelism; too many partitions increase metadata, log files, recovery cost, and operational overhead. Choose the partition count based on target throughput, number of parallel consumers needed, data size, and operational capacity.

## 8. Offset: record position within a partition

Offset is a logical sequence number assigned by Kafka to a record when appended to a partition. An offset only has meaning within the scope of a single partition. Thus, `partition=2, offset=105` identifies a specific position; saying only `offset=105` is not enough to identify a record across the entire cluster.

Example:

| Partition | Illustrative offsets |
| --- | --- |
| 0 | 0, 1, 2, 3, 4 |
| 1 | 0, 1, 2 |
| 2 | 0, 1, 2, 3 |

Offsets across partitions do not form a global sequence. New records in a partition receive monotonically increasing offsets in that partition's log. Consumers use offsets to track read position and resume progress after a restart or rebalance.

### Read offset vs. committed offset

In a Kafka consumer, `ConsumerRecord.offset()` is the offset of the record currently being processed. The offset committed for a consumer group usually represents the next position to read. If the consumer successfully processes the record at offset 105 and wants to continue from the next record, it commits offset 106.

Committing too early can lose processing: the application commits the offset and then crashes before completing side effects, so upon restart the consumer continues past that record. Committing too late can cause records to be reprocessed after a crash. Therefore, the consumer must choose a commit strategy aligned with at-least-once, at-most-once requirements, or combine transactions/idempotency for the processing pipeline.

### Why can offsets be non-contiguous?

Consumers should not assume observed offsets are always contiguous. Gaps can appear due to log compaction removing old records, aborted transactional records, or control records and internal log mechanisms. With `read_committed`, consumers only receive records belonging to committed transactions and may skip data not yet visible. Seeing an offset jump does not automatically mean data is being lost.

Markers such as log start offset, high watermark, and last stable offset serve different purposes in log management and reading data. When debugging lag or retention, distinguish the consumer's current offset from partition watermarks instead of simply comparing a single number.

## 9. Example of sending and receiving records with Spring Kafka

The following example uses Spring Kafka 3.x with `KafkaTemplate` and `CompletableFuture`. The application has configured an appropriate JSON serializer/deserializer for `OrderCreated`.

### Producer

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.internals.RecordHeader;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event, String traceId) {

        List<Header> headers = List.of(
            new RecordHeader("event-type",
                "OrderCreated".getBytes(StandardCharsets.UTF_8)),
            new RecordHeader("trace-id",
                traceId.getBytes(StandardCharsets.UTF_8)),
            new RecordHeader("schema-version",
                "1".getBytes(StandardCharsets.UTF_8))
        );

        ProducerRecord<String, OrderCreated> record =
            new ProducerRecord<>(
                "orders",
                null, // Let the partitioner choose the partition by key
                event.occurredAt().toEpochMilli(),
                event.orderId(),
                event,
                headers
            );

        return kafkaTemplate.send(record);
    }
}
```

Here:

- `event.orderId()` is the key so events of the same order are consistently routed by the default partitioner.
- `event` is the value converted into bytes by the serializer.
- Headers contain event type, trace ID, and schema version.
- The timestamp passed by the producer is `occurredAt`; the broker may preserve or overwrite it depending on the timestamp policy.
- Partition is left null so the producer chooses automatically. Offset is only available after the broker appends successfully.

The application needs to observe the send result. With Spring Kafka 3.x, the future can be handled as follows:

```java
publisher.publish(event, traceId)
    .whenComplete((result, error) -> {
        if (error != null) {
            log.error("Failed to send OrderCreated", error);
            return;
        }

        RecordMetadata metadata = result.getRecordMetadata();
        log.info("topic={}, partition={}, offset={}, timestamp={}",
            metadata.topic(),
            metadata.partition(),
            metadata.offset(),
            metadata.timestamp());
    });
```

Do not treat calling `send()` as proof that the record was successfully written. Only when the future completes successfully do you have acknowledgment metadata from the broker under the current producer configuration. If using an older version of Spring Kafka, the returned future type may differ.

### Consumer

```java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {
    @KafkaListener(topics = "orders", groupId = "order-projection")
    public void onOrderCreated(
            ConsumerRecord<String, OrderCreated> record) {

        Header traceHeader = record.headers().lastHeader("trace-id");
        String traceId = traceHeader == null || traceHeader.value() == null
            ? null
            : new String(traceHeader.value(), StandardCharsets.UTF_8);

        OrderCreated event = record.value();

        log.info(
            "Received orderId={}, partition={}, offset={}, timestamp={}, traceId={}",
            event.orderId(),
            record.partition(),
            record.offset(),
            record.timestamp(),
            traceId
        );

        // Execute business processing and manage commit according to the application's strategy.
    }
}
```

The consumer receives the deserialized key/value along with metadata about topic, partition, offset, and timestamp. Headers are accessed separately. If the topic contains multiple event types, the listener must check the event type and schema before casting or processing the payload.

## 10. Configuring serializers and deserializers

Key and value are stored as bytes, so the producer and consumer must agree on how to convert them. Example basic configuration for a String key and JSON value in Spring Boot:

```yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.trusted.packages: com.example.orders
```

This is a starter configuration example. A real application needs to configure the target/default type and trusted packages policy appropriate for the Spring Kafka version, while avoiding blindly trusting all packages. When using a schema registry or Avro/Protobuf, the corresponding serializer and deserializer must adhere to the same schema contract.

Headers are typically kept as bytes. If sending UTF-8 strings, the consumer must use the same charset to decode them. Do not assume every header value is a string; some integrations use custom byte formats or binary schema IDs.

## 11. Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using a random key for events that need ordering per entity | Events of the same entity may end up in different partitions. | Choose a key based on the identifier of the entity to serialize. |
| Using a null key for all records even when order-level ordering is needed | The partitioner has no basis to route by order. | Send a stable key such as `orderId`. |
| Assuming offset is unique across the cluster | Records may be misidentified in lookups or logs. | Always record the `(topic, partition, offset)` tuple. |
| Treating Kafka timestamp as business time | Inaccuracy when the broker uses `LogAppendTime` or producer clocks drift. | Keep `occurredAt` in the payload and understand the Kafka timestamp type. |
| Using headers instead of payload | Consumers miss business data or depend on schema-less metadata. | Place business data in the value; use headers only for auxiliary metadata. |
| Treating empty value and null value as identical | May produce unintended tombstones or fail to delete the intended key. | Check for null separately and understand the compaction policy. |
| Committing offset before processing completes | Events may be skipped after an application crash. | Choose an appropriate commit point and make side effects idempotent. |
| Increasing partitions without evaluating key routing | New events for the same key may move to a different partition. | Plan scaling and evaluate key-ordering requirements. |

## 12. Practice: tracing an event through producer and consumer

Create a test topic `orders-lab` with at least three partitions. Write a producer that sends events for two orders with keys `ORD-1001` and `ORD-1002`, respectively. Each event should have a JSON value, `trace-id` header, `event-type` header, and an explicitly set timestamp.

Perform sequentially:

1. Send multiple status update events for `ORD-1001`, then send events for `ORD-1002`.
2. Record the metadata returned by the producer: topic, partition, offset, and timestamp.
3. Use a separate consumer group to read the topic. Print the key, value, headers, partition, offset, and timestamp of each record.
4. Verify whether records with the same key go to the same partition and check their offset order within the partition.
5. Restart the consumer to observe how the group resumes from the committed offset.
6. Try sending a null value for a key on a compacted topic in the test environment; observe tombstone semantics and note that the log cleaner does not necessarily delete the record immediately.
7. Try changing the partition count on the test topic and observe how keys are routed on new sends. Do not perform this operation on a production topic without evaluating the impact.

Result recording table template:

| Key | Event type | Partition | Offset | Timestamp type/time | Trace ID |
| --- | --- | ---: | ---: | --- | --- |
| ORD-1001 | OrderCreated | — | — | — | — |
| ORD-1001 | OrderPaid | — | — | — | — |
| ORD-1002 | OrderCreated | — | — | — | — |

Fill in the actual results from your run. Do not assume two different keys will necessarily land in two different partitions; the outcome depends on the partitioner, partition count, and key hash.

## 13. Key takeaways

- Key drives routing and defines ordering scope; choose the key based on the entity that business logic requires to be processed sequentially.
- Value carries the event payload and is serialized into bytes; producer/consumer must agree on the schema and serializers.
- Headers carry byte-format metadata, and multiple headers can share the same name; they do not replace business data in the value.
- Kafka timestamp can be `CreateTime` or `LogAppendTime`. Keep business time separate in the payload when stable semantics are needed.
- Partition is the scope of an ordered log. Kafka does not provide global ordering across partitions.
- Offset is the position within a single partition, not a cluster-wide sequence number. A consumer group's committed offset represents the next position to read.
- When observing gaps in offsets, consider compaction, transactions, and log state before concluding data is lost.

A Kafka record is more than just a payload. The key determines how related events are grouped, the value carries the business content, headers help pass metadata, the timestamp provides a time reference, while partition and offset establish position and order in the log. Designing these components properly makes a Kafka event streaming system scalable, traceable, and reliable in event processing.
