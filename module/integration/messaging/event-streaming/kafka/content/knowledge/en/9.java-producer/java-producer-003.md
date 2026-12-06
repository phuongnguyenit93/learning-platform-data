# Creating `ProducerRecord` with Topic, Key, Headers, and Partition

In the Kafka Java Producer, `ProducerRecord` is the object describing a record that an application wants to send to Kafka. It contains the topic name, key, value, and optionally a partition, timestamp, and headers. Constructing records properly helps the producer route data sensibly, preserve ordering per business entity, carry metadata for tracing, and send records to a specific partition when explicitly required.

`ProducerRecord` only describes the record to be sent. Actual sending is performed by `KafkaProducer.send(...)` or `KafkaTemplate.send(...)` in Spring Kafka. This article focuses on how to create records, choose constructors, use keys/partitions, add headers, and understand routing decisions that affect the system.

## 1. What components make up a `ProducerRecord`?

A Kafka record typically has the following components:

| Component | Java Data Type | Role |
|---|---|---|
| `topic` | `String` | Name of the destination topic |
| `partition` | `Integer` or `null` | Target partition; `null` lets the producer partitioner decide |
| `timestamp` | `Long` or `null` | Timestamp attached to the record, in milliseconds since Unix epoch |
| `key` | `K` or `null` | Identifier used for routing, grouping, and compaction |
| `value` | `V` or `null` | Record payload |
| `headers` | `Headers` | Key-value byte array metadata attached to the record |

In Java, the types `K` and `V` are determined by the serializers used by the producer. For example, `ProducerRecord<String, String>` has string key and value; the producer needs `StringSerializer` for both. If the value is a domain object, an appropriate serializer such as JSON, Avro, or Protobuf is required.

Simple record example:

```java
ProducerRecord<String, String> record =
        new ProducerRecord<>("orders.events", "order-2048", "OrderPlaced");
```

This record has topic `orders.events`, key `order-2048`, and value `OrderPlaced`. Neither partition nor timestamp is specified, and headers are initially empty.

## 2. Commonly used constructors

The Kafka Java Client provides multiple constructors to create a `ProducerRecord`. Common overloads include:

```java
// Topic and value only.
new ProducerRecord<>(topic, value);

// Topic, key, and value.
new ProducerRecord<>(topic, key, value);

// Explicit partition with key and value.
new ProducerRecord<>(topic, partition, key, value);

// Explicit partition, timestamp, key, and value.
new ProducerRecord<>(topic, partition, timestamp, key, value);

// Full constructor including headers.
new ProducerRecord<>(topic, partition, timestamp, key, value, headers);
```

`partition` and `timestamp` may be `null` in their corresponding overloads to apply default producer/broker behavior. `topic` must be valid; any specified partition must be non-negative and exist in the topic at send time.

### When to use which overload?

- Use `(topic, value)` when no key is needed and you want the partitioner to choose the partition.
- Use `(topic, key, value)` when key-based routing and entity-level ordering are required.
- Use an overload with `partition` when the application has explicit routing rules and must send directly to a specific partition.
- Use an overload with `timestamp` when the application must supply the record timestamp instead of letting the producer assign send time.
- Use an overload with `headers`, or add headers after creating the record, when metadata propagation is needed.

Do not pick the longest constructor just because it has more parameters. Pass only the metadata that the application genuinely needs to control.

## 3. Topic: where records are stored and categorized

A topic is the logical name of a data stream. A `ProducerRecord` must specify the target topic, for example:

```java
String topic = "orders.events";
ProducerRecord<String, String> record =
        new ProducerRecord<>(topic, "order-2048", "OrderPlaced");
```

The topic must already exist before sending if the broker has topic auto-creation disabled or the application lacks permission to create topics. In production environments, manage topics via a dedicated provisioning workflow rather than relying on auto-creation, because partition count, replication factor, and cleanup policy are important operational decisions.

A topic can have multiple partitions. The topic identifies the logical stream; the partition identifies the specific log to which the record is written. A `ProducerRecord` can specify the topic without specifying a partition, letting the producer choose the partition via key or partitioner.

## 4. Key: record identity and partition selection

The key typically represents the business entity whose related events must be processed in order. For example:

- `orderId` for events belonging to an order.
- `accountId` for changes to an account.
- `customerId` for updates to a customer profile.
- `deviceId` for events from a device.

Example sending an event keyed by `orderId`:

```java
String orderId = "order-2048";
String payload = "{\"status\":\"PLACED\"}";

ProducerRecord<String, String> record =
        new ProducerRecord<>("orders.events", orderId, payload);
```

When no partition is specified, the partitioner selects one. With the default Kafka Java Producer partitioner, a non-null key is used to compute the partition; the same key generally routes to the same partition as long as the partition count and partitioning algorithm remain unchanged. This keeps records with the same key inside one ordered log.

Keys do not guarantee topic-wide ordering. Kafka guarantees ordering within each individual partition. Two different keys may land in the same partition, and two different partitions have no single global order across them.

### Choosing keys by ordering scope

If business logic needs ordering per order, use `orderId`. If it needs ordering per account, use `accountId`. Use `customerId` only when events for the same customer must be processed in order. Keys also affect load distribution: a single key with disproportionately high traffic can create a hot partition.

Avoid using a constant or low-cardinality field such as `status`, `country`, or `eventType` as the key if that is not the desired ordering scope. Such keys can concentrate most records into a few partitions.

### Records without a key

The key may be `null`:

```java
ProducerRecord<String, String> record =
        new ProducerRecord<>("telemetry.events", null, "temperature=28.5");
```

When the key is `null` and no partition is specified, the producer partitioner selects a partition according to the client's policy. Modern Kafka Java Producer versions typically use sticky partitioning for null-key records—grouping records into one partition for a batch/period before switching partitions to improve batching. Exact behavior depends on the client version and configured partitioner; do not assume null-key records are always strictly round-robined per record.

Null keys are appropriate when ordering by a specific entity is unnecessary. If you need a compacted topic to retain the latest state per key, records must have a stable key.

## 5. Partition: when to specify directly?

Normally, you should let the partitioner choose the partition based on the key. However, `ProducerRecord` allows specifying an explicit partition:

```java
int partition = 2;
String key = "order-2048";
String value = "{\"status\":\"PAID\"}";

ProducerRecord<String, String> record =
        new ProducerRecord<>("orders.events", partition, key, value);
```

When `partition` is non-null, the producer sends the record to that partition and does not use the key to select the partition. The key is still stored in the record for consumers to read, but it no longer determines routing for that send.

Specifying the partition directly can be useful when:

- The application maintains a custom shard mapping or managed routing table.
- Test data needs to be written to a deterministic partition for verification.
- A migration pipeline requires controlled write placement according to a plan.

Do not hard-code partition IDs in normal business logic. If a topic scales or changes partition count, the code may send to a nonexistent partition or break expected distribution/ordering rules. If multiple producers write the same key—some specifying partitions manually while others rely on the partitioner—the same key can end up in different partitions.

Partition IDs start at 0. For example, a topic with three partitions has valid IDs 0, 1, and 2. The constructor checks that the partition is non-negative; the broker/client also needs that partition to actually exist in the topic.

## 6. Timestamp: time attached to the record

`timestamp` is measured in milliseconds since the Unix epoch. The application can specify a timestamp when creating the record:

```java
long occurredAt = System.currentTimeMillis();

ProducerRecord<String, String> record =
        new ProducerRecord<>(
                "orders.events",
                null,          // let the partitioner choose
                occurredAt,
                "order-2048",
                "OrderPlaced");
```

If no timestamp is specified, the producer assigns the send time according to the client's mechanism. The final timestamp stored in the record also depends on the topic/broker `message.timestamp.type`:

- `CreateTime`: the timestamp supplied by the producer (or assigned by the producer if omitted by the application) is stored.
- `LogAppendTime`: the broker overwrites the timestamp with the time the broker appended the record to the log.

The Kafka timestamp does not replace an `occurredAt` field inside the payload if the application must record the exact business occurrence time. When an event is generated in one system and published later, the Kafka record timestamp and the business occurrence time may differ. Define the meaning of each timestamp field clearly.

## 7. Headers: metadata attached to the record

Headers are key-value pairs where the header name is a string and the value is a byte array. They fit metadata such as:

- `correlation-id`: links records belonging to the same business workflow.
- `event-type`: event type, e.g., `OrderPlaced`.
- `event-version`: data contract version.
- `traceparent` and `tracestate`: W3C trace context.
- `causation-id`: the immediate event or command that caused the current event.

Adding headers after creating a record:

```java
import java.nio.charset.StandardCharsets;

record.headers().add(
        "correlation-id",
        "checkout-7b91".getBytes(StandardCharsets.UTF_8));

record.headers().add(
        "event-type",
        "OrderPlaced".getBytes(StandardCharsets.UTF_8));

record.headers().add(
        "event-version",
        "1".getBytes(StandardCharsets.UTF_8));
```

You can also construct a `ProducerRecord` with headers directly using the last constructor via `Iterable<Header>`. Adding headers after construction is often easier to read when building metadata step by step.

### Reading headers on the consumer

```java
Header header = record.headers().lastHeader("correlation-id");
String correlationId = header == null
        ? null
        : new String(header.value(), StandardCharsets.UTF_8);
```

A record may contain multiple headers with the same name. `lastHeader(name)` returns the last header with that name; `headers().headers(name)` lets you iterate over all values for the same name. Integration contracts should specify which headers may repeat and which value consumers should select.

Kafka does not interpret `correlation-id` or `event-version` itself. Brokers store and forward the metadata; producer and consumer applications must agree on header names, encoding, requiredness, and behavior when headers are missing or invalid. Do not put passwords, access tokens, sensitive personal data, or large payloads into headers.

## 8. Complete example: creating a record with key, partition, and headers

The following example configures a Kafka Producer with `StringSerializer`, builds an order record, attaches correlation ID and event metadata headers, and sends it asynchronously:

```java
import java.nio.charset.StandardCharsets;
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public class OrderEventPublisher {

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
            String topic = "orders.events";
            String orderId = "order-2048";
            String payload = "{\"orderId\":\"order-2048\",\"status\":\"PLACED\"}";

            ProducerRecord<String, String> record =
                    new ProducerRecord<>(topic, orderId, payload);

            record.headers().add("correlation-id",
                    "checkout-7b91".getBytes(StandardCharsets.UTF_8));
            record.headers().add("event-type",
                    "OrderPlaced".getBytes(StandardCharsets.UTF_8));
            record.headers().add("event-version",
                    "1".getBytes(StandardCharsets.UTF_8));

            producer.send(record, (metadata, exception) -> {
                if (exception != null) {
                    System.err.println("Send failed: " + exception.getMessage());
                    return;
                }

                System.out.printf(
                        "Sent topic=%s partition=%d offset=%d key=%s%n",
                        metadata.topic(), metadata.partition(),
                        metadata.offset(), orderId);
            });
        }
    }
}
```

In this example, no partition is specified, so the producer partitioner chooses the partition based on the key. `acks=all` and idempotent producer are `KafkaProducer` send settings; they are not properties of `ProducerRecord`. The callback receives the send outcome and metadata—such as topic, partition, and offset—when the request completes.

In real applications, handle errors by error category, apply appropriate retry/backoff, and observe callbacks. `send()` is asynchronous; do not call `flush()` after every record if you want to preserve batching and throughput. When closing the producer, `close()` waits to complete remaining requests according to the client's configured behavior.

## 9. Example specifying partition and timestamp

If the application needs to send directly to partition 1 and attach a business timestamp:

```java
long eventTime = System.currentTimeMillis();

ProducerRecord<String, String> record =
        new ProducerRecord<>(
                "orders.events",
                1,             // partition ID
                eventTime,     // timestamp milliseconds
                "order-2048",  // key
                "OrderPaid"); // value

record.headers().add("event-type",
        "OrderPaid".getBytes(StandardCharsets.UTF_8));

producer.send(record);
```

Here, partition 1 is used directly; the key `order-2048` does not participate in partition selection. Use this approach only when the application explicitly owns maintaining routing rules as the topic evolves.

## 10. Sending a `ProducerRecord` with Spring Kafka

Spring Kafka's `KafkaTemplate` supports sending a `ProducerRecord` directly:

```java
ProducerRecord<String, String> record =
        new ProducerRecord<>("orders.events", "order-2048", payload);

record.headers().add("correlation-id",
        correlationId.getBytes(StandardCharsets.UTF_8));

kafkaTemplate.send(record);
```

`KafkaTemplate` delegates the record to the underlying Kafka Producer. Rules regarding key, partition, timestamp, serializers, and headers remain those of the Kafka client. The return type of `send` depends on the Spring Kafka version: modern versions return `CompletableFuture<SendResult<K,V>>`, while older versions may use `ListenableFuture`.

If using Spring's `Message<?>`, Spring Kafka also supports mapping message headers to Kafka record headers. When exact control over partition, timestamp, or Kafka-specific headers is needed, explicitly building a `ProducerRecord` makes the exact data being sent clear.

## 11. Serializers and validation before sending

`ProducerRecord` holds the key/value as Java types prior to serialization. When `send` is called, the Kafka Producer uses:

- `key.serializer` to convert the key into a byte array.
- `value.serializer` to convert the value into a byte array.
- Headers, which are already byte arrays, so the application chooses the encoding when adding them.

Example string serializer configuration:

```java
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
```

Before sending, verify:

1. The topic is correct and already provisioned.
2. The key matches the required ordering and partitioning scope.
3. Any specified partition exists.
4. Serializers are compatible with the actual key/value types.
5. Header names, encoding, and values conform to the contract.
6. The timestamp is in milliseconds and has the right semantic meaning.
7. Payload size plus headers does not exceed producer and broker record/request limits.

Keys or values may be `null` at the API level. However, their meaning depends on the topic and application. In compacted topics, a non-null key with a `null` value represents a tombstone. In normal topics, a `null` value is simply a null payload and does not automatically imply deleting an entity.

## 12. Common errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `SerializationException` | Serializer does not support key/value types or data is invalid | Check generic types, serializers, and schema/payload |
| `UnknownTopicOrPartitionException` | Target topic or partition does not exist at send time | Provision the topic and verify the partition ID |
| Records with the same key appear in multiple partitions | Manual partition assignment, differing custom partitioners, or partition count changed | Standardize routing strategy and partition migration |
| Consumer cannot read correlation ID | Producer omitted header or header encoding/name mismatch | Inspect `record.headers()` on both sides and standardize UTF-8/names |
| Business ordering not as expected | Records sent across multiple partitions or concurrent sends not serialized in intended order | Key by entity, preserve partition mapping, and control send ordering |
| Unexpected timestamp | Broker uses `LogAppendTime` or producer passed wrong units | Check `message.timestamp.type` and use milliseconds |
| Callback reports send success, but downstream business flow is incomplete | Producer acknowledgement only confirms Kafka delivery | Monitor consumers and downstream processing state separately |

## 13. Takeaways

`ProducerRecord` is the producer-side data contract: `topic` identifies the stream, `key` drives routing and entity-level ordering, `partition` can override partitioner selection, `timestamp` attaches a point in time, and `headers` carry byte-array metadata. `value` holds the payload converted to bytes by the serializer.

In most cases, choose a stable key matching your business ordering scope and let the partitioner select the partition. Specify a partition directly only when you have explicitly managed routing rules. Add headers for metadata needed across the pipeline, use timestamps with clear semantics, and configure compatible serializers. When records are constructed properly, the Kafka Producer can deliver data consistently, traceably, and scalably across partitions.
