# Deserializer and How to Read ConsumerRecord

Kafka stores record keys, values, and headers as bytes. Java applications typically work with `String`, JSON objects, or domain objects, so the consumer needs a step to convert data from bytes into Java types. The component that performs this is the **Deserializer**.

After deserialization, Kafka Consumer returns **ConsumerRecord** objects. Each record provides not only the converted key and value, but also the topic, partition, offset, timestamp, headers, and serialized data sizes. Reading these fields properly helps the application process business logic, trace events, check ordering, and diagnose data errors.

The key point to remember is that the Deserializer determines how bytes become a Java object, while `ConsumerRecord` tells you where that record came from and what metadata it carries. Reading only the value while ignoring key, offset, timestamp, and headers can cause the application to lose critical information for idempotency, ordering, and tracing.

## 1. Data Flow from Broker to Java Object

The producer serializes key and value into bytes before sending. The broker stores record batches in the partition log. When the consumer fetches data, the Kafka client receives bytes and invokes the corresponding Deserializer for key and value.

~~~mermaid
flowchart LR
    A["Producer object"] --> B["Serializer"]
    B --> C["Key/value bytes"]
    C --> D["Kafka topic partition"]
    D --> E["Consumer fetch"]
    E --> F["Key/Value Deserializer"]
    F --> G["ConsumerRecord Java"]
    G --> H["Business handler"]
~~~

Each consumer can use different Java types for the same topic, as long as the serializer and deserializer are compatible with the written byte format.

Example:

- The producer uses `StringSerializer` for key and a JSON serializer for value.
- The consumer uses `StringDeserializer` for key and a JSON Deserializer for value.
- Another consumer can use an Avro or Protobuf deserializer if the data is published according to the corresponding schema.

The Kafka broker does not understand Java objects or JSON itself. The broker stores bytes and record metadata; the conversion from bytes to objects takes place inside the client.

## 2. Deserializer in Kafka Java

Kafka provides the **org.apache.kafka.common.serialization.Deserializer<T>** interface. A Deserializer receives the topic and byte array, then returns an object of type `T`.

The basic contract consists of these methods:

| Method | Role |
|---|---|
| `configure(configs, isKey)` | Receives configuration when the client initializes the Deserializer |
| `deserialize(topic, data)` | Converts bytes into a Java object |
| `deserialize(topic, headers, data)` | Overload with headers to process metadata attached to the record |
| `close()` | Releases resources when the Deserializer ends its lifecycle |

In many implementations, `configure` and `close` can be left at their defaults if no dedicated resources or custom configuration are needed. The `deserialize` method is the most important part.

### 2.1. Deserializers for Key and Value

The consumer has two separate configurations:

- **key.deserializer:** converts key bytes into the Java key type.
- **value.deserializer:** converts value bytes into the Java value type.

Example of a consumer reading key as `String` and value as a byte array:

~~~java
Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "order-reader");
properties.put("enable.auto.commit", false);
properties.put(
    "key.deserializer",
    StringDeserializer.class.getName()
);
properties.put(
    "value.deserializer",
    ByteArrayDeserializer.class.getName()
);
~~~

Using `ByteArrayDeserializer` is useful when the application wants to control parsing itself, store raw payloads, or handle multiple schema versions. In that case, `ConsumerRecord` has the corresponding type, for example `ConsumerRecord<String, byte[]>`.

With `StringDeserializer`, bytes are decoded into a string according to the encoding used by the serializer/deserializer. For JSON, the plain Kafka client does not provide a default JSON deserializer; the application can write a custom Deserializer or use an integration library such as Spring Kafka `JsonDeserializer`.

### 2.2. Configuring a Consumer to Use a Deserializer

Example creating a `KafkaConsumer` with `String` key and value:

~~~java
Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("group.id", "order-reader");
properties.put(
    "key.deserializer",
    StringDeserializer.class.getName()
);
properties.put(
    "value.deserializer",
    StringDeserializer.class.getName()
);
properties.put("auto.offset.reset", "earliest");

try (KafkaConsumer<String, String> consumer =
         new KafkaConsumer<>(properties)) {
    consumer.subscribe(List.of("orders"));
    // Continue polling and processing records.
}
~~~

The consumer initializes Deserializers according to configuration. Throughout the consumer's lifecycle, these deserializers are used when `poll` receives records. When the consumer closes, the client releases resources per its lifecycle; a custom Deserializer with its own resources must implement `close` appropriately.

## 3. Writing a Custom Deserializer for JSON

Suppose the producer sends an `OrderCreated` event as JSON:

~~~json
{
  "orderId": "order-42",
  "customerId": "customer-7",
  "totalAmount": 125000
}
~~~

The application needs to convert JSON bytes into a Java object:

~~~java
public record OrderCreated(
    String orderId,
    String customerId,
    long totalAmount
) {}
~~~

A custom Deserializer can be written using Jackson:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.common.errors.SerializationException;
import org.apache.kafka.common.serialization.Deserializer;

import java.io.IOException;

public class OrderCreatedDeserializer
        implements Deserializer<OrderCreated> {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    public OrderCreated deserialize(String topic, byte[] data) {
        if (data == null) {
            return null;
        }

        if (data.length == 0) {
            throw new SerializationException(
                "Empty payload in topic " + topic
            );
        }

        try {
            return objectMapper.readValue(data, OrderCreated.class);
        } catch (IOException exception) {
            throw new SerializationException(
                "Cannot deserialize OrderCreated from topic " + topic,
                exception
            );
        }
    }
}
~~~

In this example:

- A Kafka null value is passed into the Deserializer as `data` being `null`.
- A zero-length byte array is treated as an empty payload and rejected per the application's convention.
- Valid JSON is converted into `OrderCreated`.
- Malformed JSON or incompatible data types throw a `SerializationException`.

`ObjectMapper` should be fully configured before use. Jackson `ObjectMapper` can be used concurrently once configuration is complete, but mapper configuration should not be mutated while the consumer is deserializing.

### 3.1. Configuring the Custom Deserializer

~~~java
properties.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class
);
properties.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    OrderCreatedDeserializer.class
);
~~~

This configuration specifies that the key is `String` and the value is `OrderCreated`. The class must be on the consumer application's classpath.

For a custom Deserializer that requires constructor arguments or external dependencies, do not assume the Kafka client will auto-inject dependencies like a Spring bean. You can use a constructor that accepts a Deserializer instance when the API supports it, or use the framework's configuration/delegation mechanisms.

### 3.2. Distinguishing Kafka Null, Empty Payload, and JSON Null

The following three cases are not the same:

| Data Before Deserialization | Bytes Passed to Deserializer | Meaning |
|---|---|---|
| Kafka null value | `null` | Record has no payload; on a compacted topic, may be a tombstone if key is non-null |
| Empty payload | Zero-length byte array | Has a payload, but zero bytes |
| JSON literal null | Bytes representing the literal `null` | Actual payload exists, whose JSON content represents a null value |

A JSON deserializer may return Java `null` when receiving the bytes of a JSON literal `null`. Therefore, looking solely at `record.value()` after deserialization is not enough to conclude whether the Kafka record had a null value. You can combine `serializedValueSize()` and the schema contract to distinguish them.

On `ConsumerRecord`, `serializedValueSize()` returns `-1` if the serialized value is null; a value of `0` indicates a payload of byte length 0. A JSON literal `null` has a byte size greater than 0 even though the deserializer might return Java `null`.

If a topic uses tombstones to delete state, the deserializer and consumer must preserve the null-value semantics. Do not automatically convert `null` into an empty string or a default object because doing so erases the deletion signal.

## 4. Deserialization Errors and How to Handle Them

A Deserializer can fail for many reasons:

- Bytes are not valid JSON, Avro, or Protobuf.
- Payload is truncated or corrupted.
- Producer and consumer use incompatible schemas.
- A required field is missing or has the wrong data type.
- Consumer uses the wrong deserializer for the topic.
- Schema Registry is unreachable or fails authentication.
- Data contains a schema version not yet supported by the consumer.

### 4.1. Plain Kafka Consumer

With plain `KafkaConsumer`, deserialization errors are typically thrown during `poll`. The faulty record may not be returned as a normal `ConsumerRecord`, so the business handler cannot simply inspect `record.value()` to handle the error.

If you need direct control over raw payloads, one option is to configure `ByteArrayDeserializer` and then parse in the application layer:

~~~java
ConsumerRecord<String, byte[]> record = ...;

byte[] rawValue = record.value();

try {
    OrderCreated event =
        objectMapper.readValue(rawValue, OrderCreated.class);
    handle(event);
} catch (Exception exception) {
    // Record topic, partition, offset, and raw payload appropriately.
    // Route error to retry or dead-letter workflow.
}
~~~

This approach allows the application to retain the `ConsumerRecord` and its metadata when parsing fails. In return, the application must manage parsing, error classification, and invalid data handling itself.

### 4.2. Spring Kafka ErrorHandlingDeserializer

Spring Kafka provides **ErrorHandlingDeserializer** to wrap the actual delegate deserializer performing the conversion. When the delegate deserializer throws an exception, the wrapper writes the error information into a record header and returns `null` so the container can handle it according to the error handling strategy.

Example configuration:

~~~java
Map<String, Object> properties = new HashMap<>();

properties.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    ErrorHandlingDeserializer.class
);
properties.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    ErrorHandlingDeserializer.class
);

properties.put(
    ErrorHandlingDeserializer.KEY_DESERIALIZER_CLASS,
    StringDeserializer.class
);
properties.put(
    ErrorHandlingDeserializer.VALUE_DESERIALIZER_CLASS,
    OrderCreatedDeserializer.class
);
~~~

With this configuration, `ErrorHandlingDeserializer` is responsible for calling `StringDeserializer` for the key and `OrderCreatedDeserializer` for the value. When deserialization fails, exception metadata is placed into the headers so the Spring Kafka error handler can recognize and process it.

When using `DeadLetterPublishingRecoverer`, configure the `KafkaTemplate`/serializer so it can send both deserialized objects and raw bytes of faulty records. This preserves the original payload when forwarding a failed record to the dead-letter topic.

### 4.3. Retry or Dead-Letter?

Not every deserialization error should be retried.

| Error Type | Usually Appropriate Handling |
|---|---|
| Malformed JSON syntax | Do not retry indefinitely; route to DLT for investigation |
| Incompatible schema | Check schemas and producer/consumer versions; usually route to DLT or wait for fix deployment |
| Schema Registry temporarily unreachable | Bounded retry with backoff if the error is genuinely transient |
| Wrong credentials or ACL | Fix security configuration; retrying will not resolve the root cause |
| Empty payload violating contract | Handle as invalid data or according to topic convention |
| Valid tombstone | Do not treat as an error; process state deletion by key |

With Spring Kafka, you can combine `DefaultErrorHandler`, bounded backoff, and `DeadLetterPublishingRecoverer`. Choosing between a retry topic and a DLT depends on ordering requirements, wait times, and how records are replayed.

## 5. What Information Does ConsumerRecord Contain?

`ConsumerRecord<K, V>` represents a record read by the consumer. `K` and `V` are the Java types after the Deserializers process the key and value.

Important fields:

| API | Meaning |
|---|---|
| `topic()` | Name of the topic containing the record |
| `partition()` | Partition containing the record |
| `offset()` | Offset of the record within the partition |
| `key()` | Deserialized key |
| `value()` | Deserialized value |
| `timestamp()` | Record timestamp in milliseconds |
| `timestampType()` | Timestamp type: `CreateTime`, `LogAppendTime`, or no timestamp |
| `headers()` | Headers attached to the record |
| `serializedKeySize()` | Serialized key size; `-1` if key is null |
| `serializedValueSize()` | Serialized value size; `-1` if value is null |
| `leaderEpoch()` | Leader epoch if this metadata is available; API may vary by client version |

`ConsumerRecord` does not contain the consumer group's committed offset. The offset inside the record is the record's position within the partition. The group's committed progress is managed separately by the consumer coordinator and the internal `__consumer_offsets` topic.

### 5.1. Topic, Partition, and Offset

These three fields identify the record's location in Kafka:

~~~text
topic     = orders
partition = 2
offset    = 105
~~~

An offset only has meaning within a single partition. Offset 105 in partition 2 cannot be directly compared with offset 105 in partition 0 to infer topic-wide ordering.

If you need to log or trace an event, combine topic, partition, and offset. This triplet identifies a record in a specific log, provided the data has not been altered by migration or topic recreation.

### 5.2. Key and Value

The key is commonly used to:

- Route records to a partition.
- Group events by entity such as `orderId` or `customerId`.
- Identify state to update or delete.
- Support idempotency when combined with an event ID or business key.

The value holds the event payload or state data. The consumer must process it according to the schema and topic contract, and should not assume every value shares the same structure if the topic carries multiple event types.

A null key does not mean the record does not exist. A null value also does not mean there is no record. On a compacted topic, a non-null key with a null value may be a tombstone.

### 5.3. Timestamp and Timestamp Type

`ConsumerRecord.timestamp()` returns the timestamp in milliseconds. `ConsumerRecord.timestampType()` indicates whether the timestamp is interpreted as `CreateTime` or `LogAppendTime`; some records may not have a valid timestamp.

- **CreateTime:** provided by the producer, typically reflecting business time or event creation time.
- **LogAppendTime:** assigned by the broker when appending the record, reflecting when Kafka received the record.
- **No timestamp:** the application needs to check the sentinel value and not treat it as a valid time.

Timestamps are useful for tracing and event-time processing, but they do not replace offsets. Two records on different partitions with close timestamps do not establish an overall ordering.

### 5.4. Headers

Headers are byte-based key/value metadata attached to a record. They are commonly used for:

- Correlation ID or trace ID.
- Event type or schema version.
- Tenant or event source.
- Application-layer tracing and routing information.
- Metadata supporting retry or dead-letter handling.

A header value is a byte array, so the consumer needs to decode it according to the agreed encoding convention.

Kafka allows multiple headers with the same name. Therefore, do not assume each header name has exactly one entry. You can use `lastHeader(name)` if the convention is to take the last value, or iterate over all `headers(name)` when multiple values need to be handled.

Do not put passwords, tokens, or sensitive personal data into headers without appropriate requirements and protections. Headers are stored alongside the record and may be forwarded across multiple systems.

## 6. Reading ConsumerRecord with KafkaConsumer

`KafkaConsumer.poll()` returns a collection of `ConsumerRecords`. The application can iterate through each record to retrieve the payload and metadata.

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.common.header.Header;

ConsumerRecords<String, OrderCreated> records =
    consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, OrderCreated> record : records) {
    String topic = record.topic();
    int partition = record.partition();
    long offset = record.offset();

    String key = record.key();
    OrderCreated event = record.value();

    long timestamp = record.timestamp();
    int keySize = record.serializedKeySize();
    int valueSize = record.serializedValueSize();

    Header traceHeader =
        record.headers().lastHeader("trace-id");

    String traceId = traceHeader == null
        ? null
        : traceHeader.value() == null
            ? null
            : new String(
                traceHeader.value(),
                StandardCharsets.UTF_8
            );

    // Process the event and log necessary metadata.
}
~~~

This snippet illustrates how to read the fields. In a real application, you need to handle null keys/values, null header values, business errors, and when to commit offsets. Do not log full payloads if the data may contain sensitive information or is large.

### 6.1. Committing Offsets After Processing

If the application uses manual commit, clearly determine when to commit relative to business processing. Typically, commit only after records have been successfully processed as required.

In `KafkaConsumer` configuration, disable auto commit with `enable.auto.commit=false` so the application genuinely controls when progress is confirmed.

~~~java
for (ConsumerRecord<String, OrderCreated> record : records) {
    process(record.value());
}

consumer.commitSync();
~~~

This example assumes the entire batch succeeds. If a record fails mid-batch, the application needs to decide which offset to commit and how to handle retries. Committing at the wrong time can cause records to be skipped or reprocessed.

Offsets are committed per partition. With parallel processing within a batch, track contiguously completed offsets per partition so you do not commit past unfinished records.

## 7. Reading ConsumerRecord in Spring Kafka

With Spring Kafka, a listener can receive `ConsumerRecord` directly when access to metadata is needed:

~~~java
@Component
public class OrderListener {

    @KafkaListener(
        topics = "orders",
        groupId = "order-projection"
    )
    public void listen(
            ConsumerRecord<String, OrderCreated> record) {

        String orderId = record.key();
        OrderCreated event = record.value();

        String topic = record.topic();
        int partition = record.partition();
        long offset = record.offset();

        if (event == null) {
            // Check null/tombstone contract or deserialization error.
            return;
        }

        updateOrderProjection(orderId, event);

        // Optionally log topic, partition, and offset for tracing.
    }

    private void updateOrderProjection(
            String orderId,
            OrderCreated event) {
        // Update the read model in an idempotent manner.
    }
}
~~~

If the listener only receives the payload:

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "order-projection"
)
public void listen(OrderCreated event) {
    // Process payload.
}
~~~

Receiving only the payload is simpler when metadata is not needed. When partition, offset, headers, or timestamp are needed, receive `ConsumerRecord` or use the corresponding Spring Kafka listener parameters.

### 7.1. Handling Tombstones in a Listener

For a compacted topic, a null value may be a tombstone. The listener needs to check the key and topic contract:

~~~java
@KafkaListener(
    topics = "customer-state",
    groupId = "customer-projection"
)
public void listen(
        ConsumerRecord<String, CustomerState> record) {

    String customerId = record.key();
    CustomerState state = record.value();

    if (state == null) {
        if (customerId != null
                && record.serializedValueSize() == -1) {
            deleteCustomerState(customerId);
        }
        return;
    }

    updateCustomerState(customerId, state);
}
~~~

The condition `serializedValueSize` equal to `-1` helps identify a Kafka null value when the deserializer returns `null` for null input. If the deserializer can also return `null` for a valid byte payload, also check exception headers or schema rules. Do not treat every Java `null` as a tombstone across all topics.

## 8. Schema, Versioning, and Data Compatibility

The Deserializer is where the schema contract is enforced. If the producer and consumer do not agree on the schema, records may fail to deserialize or produce objects with missing data.

Some principles:

- Evolve schemas according to an agreed compatibility strategy.
- Adding a new field should include a default or appropriate handling for older consumers.
- Do not change the meaning of an existing field without versioning.
- If a topic contains multiple event types, distinguish event types explicitly via schema, header, or envelope.
- With Avro/Protobuf/JSON Schema, use the corresponding serializer/deserializer and schema registry.
- Do not trust type headers from untrusted sources if they could cause the application to instantiate classes outside the allowed scope.

An event envelope might contain:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-20T10:30:00Z",
  "payload": {
    "orderId": "order-42",
    "customerId": "customer-7"
  }
}
~~~

An envelope helps the consumer identify event type, version, and business metadata. However, metadata already present in `ConsumerRecord` such as topic, partition, offset, and timestamp still needs to be preserved during tracing.

## 9. Logging and Tracing Based on ConsumerRecord

When investigating an event, log enough fields to locate the record:

~~~text
topic=orders
partition=2
offset=105
key=order-42
timestamp=1795170600000
traceId=trace-abc
eventType=OrderCreated
~~~

Such a log helps:

- Locate the record again using topic, partition, and offset.
- Connect events across multiple services via trace ID.
- Detect late or out-of-order records using timestamp/version.
- Distinguish deserialization errors, business errors, and downstream errors.
- Investigate duplicates using event ID.

Logging the entire value is not always necessary. For large payloads or payloads containing sensitive data, log event ID, controlled key, schema version, and necessary metadata.

## 10. Common Mistakes

- **Using the wrong Deserializer:** the producer writes JSON, but the consumer uses `StringDeserializer` or an incompatible Avro deserializer.
- **Assuming the broker converts JSON to objects:** the broker stores bytes; conversion occurs in the consumer client.
- **Not checking for null before parsing:** tombstones or null payloads can cause `NullPointerException`.
- **Conflating null with empty:** Kafka null value, an empty byte array, and a JSON literal `null` have different meanings.
- **Reading only value and ignoring key:** can lose the entity ID needed for partitioning, idempotency, or deleting state.
- **Ignoring topic/partition/offset:** makes it hard to trace records and pinpoint error locations.
- **Assuming offsets are contiguous across all partitions:** offsets are meaningful only within a specific partition.
- **Assuming header names are always unique:** Kafka allows multiple headers with the same name.
- **Retrying schema errors infinitely:** fixed data errors usually do not resolve themselves; fix the schema or route to DLT.
- **Not keeping raw payloads when investigation is needed:** deserializers can lose the ability to reconstruct original bytes if only the converted object is kept.
- **Committing offsets before successful processing:** can cause records to be skipped after application recovery.

## 11. Checklist When Implementing Deserializer and ConsumerRecord

| Question | Approach |
|---|---|
| What does the producer use to serialize key/value? | Use a Deserializer compatible with the byte format |
| Do key and value have separate types? | Configure `key.deserializer` and `value.deserializer` independently |
| Does the payload have a schema/version? | Check compatibility and default values |
| Does a null value mean tombstone? | Determine per topic contract and check the key |
| Is an empty payload valid? | Explicitly define empty payload behavior and handle separately |
| Do raw bytes need to be preserved? | Use `ByteArrayDeserializer` or an error-handling mechanism that preserves payload |
| What metadata is needed during processing? | Read topic, partition, offset, timestamp, and headers |
| Can headers have duplicate names? | Iterate all or pick `lastHeader` per convention |
| What if deserialization fails? | Classify the error, use bounded retry or DLT |
| When should offsets be committed? | Commit after successful processing per partition |
| Is tracing needed? | Use event ID/correlation ID and log record metadata |

## 12. Conclusion

A Deserializer converts key and value from bytes into Java types that the application can process. It must be compatible with the producer's serializer and schema, while also explicitly handling null, empty payloads, and invalid data. For custom Deserializers, keep the implementation simple, avoid unsafe mutable state, and throw contextual errors when data cannot be parsed.

`ConsumerRecord` provides the record's position and metadata: topic, partition, offset, key, value, timestamp, headers, and serialized data sizes. These fields support business processing, idempotency, ordering, tracing, and incident investigation. When using Spring Kafka, `ErrorHandlingDeserializer` along with an error handler and dead-letter topic helps isolate records that cannot be deserialized while keeping the information needed for later handling.

Good consumer design is not just extracting an object from the value. It requires honoring the data contract, reading complete metadata, distinguishing tombstones from empty payloads, and confirming progress only after processing meets requirements.
