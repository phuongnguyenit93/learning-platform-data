# Distinguishing business data from Kafka-managed metadata

## Lesson objectives

A Kafka record carries data produced by the application alongside technical information required for Kafka to store, distribute, locate, and deliver the record to consumers. If you mix these two groups together, the application easily becomes dependent on offsets or partitions as if they were business identifiers; conversely, if all operational details are placed in the payload, the event contract becomes hard to understand and reuse.

After this lesson, you will be able to:

- Distinguish business payload, event contract metadata, and Kafka metadata.
- Identify the roles of topic, partition, offset, timestamp, key, value, and headers in a Kafka record.
- Explain which fields are supplied by the application, which are assigned or managed by Kafka, and which may depend on configuration.
- Design an event envelope with clear business identity and business timestamp.
- Use the Java Kafka client to construct and read records while avoiding using transport metadata as business identifiers.

## 1. Two groups of information in an event stream

### 1.1. What is business data?

Business data describes what happened in the application domain or the information another service needs to understand and process the event. For example, in an e-commerce system, an `OrderCreated` event might contain the order ID, customer, line items, total amount, and the time the order was created.

These fields remain meaningful whether the event is sent via Kafka, written to a file, transferred through another message broker, or replayed in a test environment. They belong to the contract between producer and consumer.

An example payload:

```json
{
  "orderId": "ORD-2026-00421",
  "customerId": "CUS-018",
  "currency": "VND",
  "totalAmount": 1250000,
  "items": [
    { "sku": "KB-01", "quantity": 1, "unitPrice": 850000 },
    { "sku": "MS-02", "quantity": 1, "unitPrice": 400000 }
  ]
}
```

Consumers can use this payload to update orders, send confirmation emails, or generate analytics data. Those consumers do not need to know which partition the record is stored in to understand what `orderId` means.

### 1.2. What is Kafka-managed metadata?

Kafka needs technical information to know which stream a record belongs to, where it is stored, and from which position a consumer should read. For example:

- **Topic** identifies the logical stream to which the record is written.
- **Partition** identifies the log partition containing the record within the topic.
- **Offset** identifies the position of the record within that partition's log.
- **Leader epoch** (when provided by the client/API) helps identify the partition leader generation in certain operations and recovery scenarios.

These fields are meaningful within Kafka and Kafka operational tools. They do not replace order IDs, customer IDs, or event IDs of the business domain.

### 1.3. Event contract metadata vs. transport metadata

Not everything called metadata is created by Kafka. Applications often need to add fields describing the event, such as:

- `eventId`: stable identifier of a business event.
- `eventType`: type of event, e.g., `OrderCreated`.
- `schemaVersion`: version of the payload structure.
- `occurredAt`: time the event actually occurred in business terms.
- `aggregateId` or `orderId`: identifier of the entity the event describes.

This is event contract metadata defined by the application. It is still application data, even though not every field is a core business attribute.

A useful classification:

| Group | Examples | Who defines or assigns it? | Purpose |
|---|---|---|---|
| Business data | `orderId`, `totalAmount`, `items` | Business application | Describe the event and related state |
| Event contract metadata | `eventId`, `eventType`, `schemaVersion`, `occurredAt` | Producer and event contract owners | Identify, interpret, validate, and process the event |
| Application-supplied record metadata | key, headers; sometimes timestamp | Producer/client, by application convention | Route, propagate context, or attach a record timestamp |
| Kafka storage metadata | topic, partition, offset | Topic chosen by producer; partition/offset managed and assigned by Kafka on write | Store, locate, and read the record |

The key boundary is **meaning and ownership**. A field belongs to the business contract if applications and consumers need to understand it independently of Kafka. A field belongs to Kafka metadata if its meaning is tied to storage position or state inside the cluster.

## 2. Structure of a Kafka record

Conceptually, a record sent/received by a Kafka client has the following components:

```text
Kafka record
  +-- topic       : target stream
  +-- partition   : log partition
  +-- offset      : position in partition (assigned on write)
  +-- timestamp   : record time according to timestamp policy
  +-- key         : bytes provided by producer, nullable
  +-- value       : payload bytes, nullable
  +-- headers     : key/bytes pairs provided by application
```

These fields do not share the same origin. The producer typically chooses the topic and provides key, value, and headers; the partition can be specified explicitly or chosen by the partitioner; Kafka assigns the offset when appending the record. The timestamp may be supplied by the producer or assigned by the broker depending on the configured timestamp type.

### 2.1. Topic: data stream name

A topic is the logical name of a record stream, such as `orders`, `payments`, or `inventory-events`. The producer specifies the target topic in `ProducerRecord`. A topic is managed in the cluster with configurations such as partition count, replication factor, and retention policy.

The topic name usually reflects the stream category or intended use. It is neither a payload field nor a unique identifier for an individual event. A topic holds many records, potentially from multiple producers.

Example:

```java
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", "ORD-2026-00421", "{\"status\":\"CREATED\"}");
```

In this example, `orders` is the topic chosen by the application. The order ID is set as the key; the JSON string is the value. Kafka manages where to store the record in the topic after receiving the request.

### 2.2. Partition: log partition

Each topic is divided into one or more partitions. Each partition is an independent ordered log. Kafka distributes partitions across brokers to increase scalability and parallelism.

A producer can specify a particular partition. If not specified, the producer client uses a partitioner to choose a partition, typically based on the key if the key is non-null. Therefore:

- The topic is chosen by the producer to identify the logical stream.
- The partition can be specified by the producer or selected by the partitioner based on configuration and client version.
- The broker stores the record in the target partition and manages replicas of that partition.

Partition is an infrastructure concept. Consumers often need it to determine ordering and read position, but business logic should not depend on a fixed partition count unless there is an explicit requirement.

### 2.3. Offset: position within a partition

An offset is the position of a record in a partition's log. When the broker appends a record to a partition, Kafka assigns an offset in that partition's log order.

Example:

```text
Topic: orders

Partition 0:  offset 0 -> event A
              offset 1 -> event B
              offset 2 -> event C

Partition 1:  offset 0 -> event D
              offset 1 -> event E
```

Offset `1` in partition 0 and offset `1` in partition 1 are two different positions. An offset is neither a topic-wide sequence number nor an event ID.

Several important consequences:

- The tuple `(topic, partition, offset)` locates a record in the Kafka log while the record still exists.
- Republishing the same event can receive a new offset, even when the payload and `eventId` remain unchanged.
- When data is copied to another cluster or rewritten into another topic, the offset can change.
- Offsets can have gaps due to transactions, control records, or how Kafka manages logs; do not assume every integer corresponds to an application record seen by the consumer.

A consumer group's committed offset must also be distinguished from a record's offset. When a consumer commits the next position to read, the committed value usually represents the **next offset**, not a business identifier of the record just processed. How and when commits happen affect replay behavior after failures.

### 2.4. Key: producer-supplied data for routing

The key is a part of the record supplied by the producer. A key can contain an entity identifier such as `orderId`, `customerId`, or another value required by the application. The producer can use the key so related events are routed to the same partition, preserving ordering within the scope of that entity.

The key is not metadata automatically generated by Kafka. Kafka receives the key as bytes after serialization. Kafka does not inherently understand that `ORD-2026-00421` is an order ID; that meaning comes from the application contract.

Example:

```java
ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",
    "ORD-2026-00421", // key: chosen by application
    "{\"status\":\"CREATED\"}" // value: payload
);
```

With the default partitioner in many client configurations, records with the same key are usually routed to the same partition as long as the partition count and partitioning scheme remain unchanged. However, changing the partition count or partitioner can alter the key-to-partition mapping. If ordering is a business requirement, manage topology changes and verify the partitioner rather than treating this mapping as an absolute invariant.

The key can also be `null`. When there is no key, the partitioner may distribute records using another strategy; do not expect related records to always land in the same partition.

### 2.5. Value: record payload

The value contains the primary content the producer wants to deliver to consumers. The value is typically JSON, Avro, Protobuf, String, or binary data depending on the serializer. Kafka stores and transfers bytes; the Kafka broker does not inherently understand the business structure inside the value.

The value can be `null`. In a topic with log compaction enabled, a record with a key and a `null` value is usually used as a tombstone to indicate key deletion when compaction runs. Therefore, consumers must understand the topic contract before interpreting `null` as missing data or a deletion event.

### 2.6. Headers: application-attached context

Headers are a list of byte-valued key/value pairs attached to a record. Applications can use headers for correlation IDs, trace context, source stream names, or auxiliary routing information.

Examples of common headers:

| Header | Possible purpose | Note |
|---|---|---|
| `traceparent` | Propagate trace context per W3C Trace Context | Must follow tracing format and policy |
| `correlation-id` | Link operations belonging to the same request/workflow | Not automatically a unique event ID |
| `source-service` | Record the service emitting the event | Application-supplied value; must be authenticated if used for security decisions |
| `content-type` | Hint at content format | Must align with serializer and contract |

Headers are not a replacement for the payload. Consumers may need business fields to process even if headers are stripped by an intermediary tool. Do not put secrets or sensitive data into headers assuming headers are protected separately from the value.

## 3. Timestamp: record time and business time

Timestamp is an easily misunderstood field because it appears in the Kafka record yet can reflect different moments in time.

Kafka supports two common timestamp types:

- **CreateTime:** timestamp provided by the producer when creating the record. This is typically the default in many configurations. If the producer does not pass a timestamp, the client usually uses the current time when creating the record.
- **LogAppendTime:** the broker assigns the timestamp when the record is appended to the log, per topic/broker configuration.

Thus, a Kafka record's timestamp is not necessarily the time the business event actually occurred. For example, an order is created at 09:00, but the application loses network connectivity and resends at 09:07; the timestamp assigned by the producer when recreating the record may reflect 09:07. If the broker uses `LogAppendTime`, the timestamp reflects when the broker appended the record, which is also not when the customer clicked the order button.

If you need to analyze business time, store a dedicated field in the event contract, for example:

```json
{
  "eventId": "evt-7f8a1d",
  "eventType": "OrderCreated",
  "occurredAt": "2026-11-20T09:00:00+07:00",
  "orderId": "ORD-2026-00421",
  "totalAmount": 1250000
}
```

In this example:

- `occurredAt` is the business time defined by the application.
- Kafka record timestamp is the record's timestamp under `CreateTime` or `LogAppendTime`.
- `offset` is the record's position in the partition.

These three values answer three different questions: when did the event occur, when was the record created/appended, and where is the record located in the log. When analyzing latency, you can compare `occurredAt` with the record timestamp, but you must account for clock skew across machines and timezone conventions.

## 4. Designing a clear event envelope

An event contract usually consists of an event description section and a business data section. The exact organization depends on the system, but must be consistent between producer and consumer.

Example envelope:

```json
{
  "eventId": "evt-7f8a1d",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-20T09:00:00+07:00",
  "producer": "order-service",
  "aggregate": {
    "type": "Order",
    "id": "ORD-2026-00421",
    "version": 1
  },
  "data": {
    "customerId": "CUS-018",
    "currency": "VND",
    "totalAmount": 1250000
  }
}
```

In this envelope:

- `eventId` identifies the event occurrence. It must remain stable on retries or replays of the same event.
- `eventType` helps the consumer select the processing logic.
- `schemaVersion` informs the consumer which version the payload structure belongs to.
- `occurredAt` represents the business time.
- `producer` indicates the source according to the application contract; this is not cryptographic proof of service identity.
- `aggregate.id` and `aggregate.version` help identify the entity and the order of changes to that entity if the domain supports versioning.
- `data` contains the business information needed for the event.

Not every project needs these exact fields. What matters is defining the meaning, data type, requiredness, compatibility rules, and ownership of each field. Avoid adding fields simply because Kafka has an attribute with the same name.

### 4.1. Event ID and offset are not interchangeable

`eventId` belongs to the application contract. It can be stored in a database, used for deduplication, or correlated across logs of multiple systems. Offset belongs to the Kafka log and only has meaning within a specific partition.

For example, an event with `eventId = evt-7f8a1d` may be sent to `orders` partition 2 offset 41. If replayed through another pipeline and written to `orders-replay` partition 0 offset 8, `eventId` can remain the same while the Kafka location changes.

Therefore:

- Use `eventId` to identify a business event across systems.
- Use `(topic, partition, offset)` to locate a record in Kafka.
- Use the consumer group offset to track the group's read progress.

### 4.2. Event time and entity version

Timestamps are not always sufficient to order changes to an entity. Two events can share the same timestamp; clocks between services can drift; older events can arrive late. If the business domain requires exact ordering per entity, consider an `aggregate.version` or sequence owned by the domain.

This version is also application data, not a Kafka offset. Consumers can use the version to detect out-of-order events, skip stale updates, or trigger resynchronization according to business rules.

## 5. Observing records in the Java Kafka client

### 5.1. Creating a record on the producer

The example below illustrates key, value, timestamp, and headers. The code assumes the application has configured a `KafkaProducer<String, String>` with appropriate serializers and has an active producer instance.

```java
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.header.internals.RecordHeader;

String key = "ORD-2026-00421";
String value = "{\"eventId\":\"evt-7f8a1d\","
    + "\"eventType\":\"OrderCreated\","
    + "\"occurredAt\":\"2026-11-20T09:00:00+07:00\","
    + "\"orderId\":\"ORD-2026-00421\","
    + "\"totalAmount\":1250000}";

long recordTimestamp = Instant.now().toEpochMilli();

ProducerRecord<String, String> record = new ProducerRecord<>(
    "orders",                 // topic
    null,                      // partition: let the partitioner choose
    recordTimestamp,           // timestamp provided by the producer
    key,                       // key provided by the application
    value                      // payload provided by the application
);

record.headers().add(new RecordHeader(
    "correlation-id",
    "req-92ab".getBytes(StandardCharsets.UTF_8)
));

producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        // Log send error and handle according to the application's retry/error policy.
        exception.printStackTrace();
        return;
    }

    // The values below are returned by Kafka after a successful write.
    System.out.printf(
        "topic=%s partition=%d offset=%d timestamp=%d%n",
        metadata.topic(), metadata.partition(),
        metadata.offset(), metadata.timestamp()
    );
});
```

In this example:

- `topic`, `key`, `value`, `timestamp`, and header are supplied to the record by the application.
- `partition` is `null`, meaning the producer partitioner chooses according to configuration.
- `metadata.partition()` and `metadata.offset()` in the callback are the results returned by the broker after the record is written.
- The actual timestamp stored in the record depends on the topic/broker timestamp configuration; if the topic uses `LogAppendTime`, the broker may replace the producer-supplied timestamp.

This example focuses solely on record structure. In a real application, you must manage producer lifecycle, callbacks, send errors, timeouts, closing the producer, and an appropriate retry policy.

### 5.2. Reading a record on the consumer

The consumer receives a `ConsumerRecord`, which includes both the application-sent data and Kafka metadata:

```java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.clients.consumer.ConsumerRecord;

ConsumerRecord<String, String> record = /* record retrieved from poll() */;

String orderId = record.key();
String payload = record.value();
String correlationId = null;

var header = record.headers().lastHeader("correlation-id");
if (header != null) {
    correlationId = new String(header.value(), StandardCharsets.UTF_8);
}

System.out.printf("event key=%s correlation=%s%n", orderId, correlationId);
System.out.printf(
    "Kafka location: topic=%s partition=%d offset=%d%n",
    record.topic(), record.partition(), record.offset()
);
System.out.printf(
    "record timestamp=%d timestamp type=%s%n",
    record.timestamp(), record.timestampType()
);
```

`record.key()`, `record.value()`, and `record.headers()` reflect the content sent by the producer after deserialization/decoding per client configuration. `record.topic()`, `record.partition()`, and `record.offset()` describe the record's position in Kafka. `record.timestamp()` is accompanied by `record.timestampType()` to indicate which type the timestamp belongs to.

Consumers should parse the payload according to the schema and validate input data. Do not assume the key is always present, headers are always complete, or the value is always valid JSON.

## 6. Common misconceptions

| Misconception | Correct understanding | Consequence of poor design |
|---|---|---|
| Using offset as event ID | Offset is a position in one partition; event ID belongs to the application contract | Cannot deduplicate reliably across replays or cluster copies |
| Treating partition as a business attribute | Partition is a unit of storage and parallelism | Domain logic becomes tightly coupled to Kafka topology |
| Treating Kafka timestamp as `occurredAt` | Record timestamp can be `CreateTime` or `LogAppendTime` | Distorted business time and latency analysis |
| Thinking Kafka auto-generates keys | Key is usually supplied by the producer and serialized into bytes | Loss of entity-level routing or misunderstanding null keys |
| Putting correlation ID in payload without contract alignment | Can use payload or header by cross-system convention | Traces and logs become hard to correlate or each service uses a different approach |
| Assuming headers are secret data | Headers travel with the record and are not a separate security zone | Exposure of credentials or sensitive data |
| Assuming Kafka understands JSON in the value | The broker mainly stores/transfers bytes; the application owns the schema | Inability to control compatibility and deserialization errors |
| Using topic name as the sole event type | Topic is a transport stream; event type is a contract concept | Topics carrying multiple event types become hard to distinguish |

### 6.1. Should information be repeated across key, header, and payload?

Sometimes the same value appears in multiple places, such as `orderId` in both key and payload. Repetition can be reasonable when each place serves a distinct purpose:

- Key supports partitioning and compaction.
- Payload carries the data needed by business consumers.
- Header carries transport or observability context such as trace/correlation.

If repeated, you must define the authoritative source of truth and how to handle mismatches. For example, an `orderId` in the key that differs from `orderId` in the payload is a data error that should be detected, not silently resolved by picking one value.

Do not duplicate fields merely for query convenience without a clear need; every copy increases the risk of inconsistency and the cost of contract changes.

## 7. Replay, retry, and duplicate handling

Kafka allows consumers to reread records by adjusting offsets or creating a new consumer group. During replay, records can preserve the same payload, key, headers, and event ID, while the read position depends on the topic/partition/offset of the replayed log.

An event can appear multiple times because:

- The producer retries after a timeout when the broker had already written the record but the response was lost.
- The application replays events from an outbox or another data source.
- The consumer completes side effects but crashes before committing the offset.
- A pipeline copies data to another topic/cluster.

To handle duplicates, use a stable identifier such as `eventId` and design an idempotent consumer. For example, the consumer can store processed `eventId` values alongside business results in a database with a unique constraint so an event cannot apply side effects twice. The specific mechanism must ensure that recording the processed event and updating business state have appropriate atomicity.

Do not use `(topic, partition, offset)` as a deduplication key across multiple topics or clusters. That tuple is useful for tracing records in Kafka, but the same event copied or republished will receive a new position.

## 8. Schemas and metadata outside Kafka

Kafka brokers store the bytes of keys, values, and headers. If the application uses Avro, Protobuf, or JSON Schema with a Schema Registry, the schema ID or format information may be encoded inside the payload per serializer convention. Schema Registry is a separate service; a schema ID is neither an offset nor Kafka storage metadata.

Distinguish three layers:

1. **Event schema:** defines the fields, data types, constraints, and compatibility rules of the payload.
2. **Serializer/deserializer:** converts objects into bytes and restores bytes into objects; may embed a schema identifier per the chosen format.
3. **Kafka record metadata:** topic, partition, offset, and record attributes provided by Kafka.

When a schema changes, check backward/forward compatibility according to how consumers and producers are deployed. Changing the payload schema does not mean the topic, partition, or offset changes; conversely, changing Kafka topology does not automatically update the business schema.

## 9. Checklist for designing and reviewing an event

Before publishing an event to a topic, answer the following questions:

| Question | Purpose |
|---|---|
| What business fact does the event describe? | Define domain meaning and boundaries |
| Where is `eventId` generated and is it stable across retries? | Support deduplication and tracing |
| What does `occurredAt` mean and what timezone is used? | Separate event time from record timestamp |
| What is the key and why was that key chosen? | Control partitioning, ordering, and compaction |
| Which fields does the consumer need in the value? | Keep the payload self-contained for business processing |
| Which headers are standardized across services? | Support trace/correlation and transport context |
| By what criteria are the topic and partition chosen? | Decouple infrastructure decisions from the domain contract |
| How does the consumer handle duplicate and late-arriving events? | Protect correctness during retries/replays |
| What compatibility rules govern the schema? | Support staggered producer/consumer deployments |

An easily operable record usually has:

- A payload with clear structure and business meaning.
- A stable event ID and easily identifiable event type.
- Event time separated from the Kafka record timestamp.
- A key chosen according to ordering/partitioning requirements.
- Clear header conventions containing no secrets.
- Topic, partition, and offset used to trace Kafka location, not as business identifiers.

## 10. Self-check questions

1. Why might `orderId` in the payload still need to appear in the record's key?
2. Which component selects the topic, and what does Kafka manage regarding the topic?
3. Does offset `15` in partition 0 have the same meaning as offset `15` in partition 1?
4. Why is an offset unsuitable as an event ID when an event is replayed to another topic?
5. What is the difference between `occurredAt`, `CreateTime`, and `LogAppendTime`?
6. Are key, value, and headers metadata automatically generated by Kafka? Who defines their meaning?
7. If the key is `null`, how can the producer lose entity-level ordering guarantees?
8. Should a consumer use `eventId` or `(topic, partition, offset)` to prevent duplicate business application? Why?
9. How do Schema Registry and schema ID differ from topic/partition/offset metadata?
10. If `orderId` in the key does not match `orderId` in the payload, what principle should the consumer follow?

## Conclusion

The payload and event contract metadata describe the meaning that applications need to understand. Key, value, headers, and timestamp are record components supplied by the producer or determined by the timestamp policy. Topic, partition, and offset serve storage, distribution, and record location within Kafka. Keeping this boundary clear keeps the event contract resilient across replays, retries, topology changes, and new consumer integrations.
