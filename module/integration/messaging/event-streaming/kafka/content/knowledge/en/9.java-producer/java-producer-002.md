# Key and Value Serializers and Handling Serialization Errors

Kafka stores records as bytes. In a Java application, a producer typically works with domain-meaningful types such as String, UUID, or a Java object; a **serializer** converts the key and value into byte arrays before the Kafka client sends the record to a broker.

Keys and values have separate serializers. Misconfigured serializers, invalid data, or format mismatches between producer and consumer can cause producer send failures or prevent consumers from decoding records. Therefore, serializer design must go hand-in-hand with data contracts, error handling, and schema evolution planning.

This lesson explains how to configure key/value serializers using the Kafka Java client and Spring Kafka, how to write a custom serializer, how to distinguish serialization errors from broker delivery errors, and how to test and operate event streams safely.

## 1. Where do serializers sit in the send flow?

A `ProducerRecord` in Java has the following main components:

- Topic: name of the target event stream.
- Key: data used to route the record to a partition or identify a business entity.
- Value: the event payload.
- Headers: additional metadata such as trace ID, correlation ID, or event type.
- Partition and timestamp: routing/time information depending on how the application constructs the record.

The producer client serializes the key and value into bytes before building a record batch to send to the broker. Brokers store raw record bytes; brokers do not need to know the original Java object types.

~~~mermaid
flowchart LR
    A["Java Application<br/>Key + Value"] --> B["Key Serializer"]
    A --> C["Value Serializer"]
    B --> D["Kafka record<br/>byte[] key"]
    C --> D
    D --> E["Partitioner<br/>choose partition"]
    E --> F["Producer client<br/>batch + send"]
    F --> G["Broker leader"]
~~~

Key serializer and value serializer operate independently. A common configuration uses `StringSerializer` for the key and a JSON serializer for the value. The consumer configuration must use deserializers matching the byte format written.

## 2. Kafka Java client serializers

The Kafka client defines the `Serializer<T>` interface. A serializer takes an object of type `T` and returns a byte array. Serializers are typically configured via two properties:

| Property | Meaning |
|---|---|
| `key.serializer` | Class that converts the key into bytes |
| `value.serializer` | Class that converts the value into bytes |

Common built-in serializers:

| Serializer | Suitable Data |
|---|---|
| `StringSerializer` | UTF-8 strings such as `orderId`, `customerId`, or event type |
| `ByteArraySerializer` | Data already encoded into `byte[]` by the application |
| `ByteBufferSerializer` | Data in `ByteBuffer` form |
| `IntegerSerializer` | `Integer` values |
| `LongSerializer` | `Long` values |
| `UUIDSerializer` | `UUID` on client versions supporting this serializer |

Choose serializers according to the data contract. For instance, if the key is a string `orderId`, use `StringSerializer`; if the value is an `OrderCreated` object, use JSON, Avro, Protobuf, or a corresponding custom serializer.

### Pure Java producer configuration

Example producer sending a String key and String value:

~~~java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put("key.serializer",
    "org.apache.kafka.common.serialization.StringSerializer");
properties.put("value.serializer",
    "org.apache.kafka.common.serialization.StringSerializer");

try (KafkaProducer<String, String> producer =
         new KafkaProducer<>(properties)) {
    ProducerRecord<String, String> record =
        new ProducerRecord<>("orders.events", "order-42", "OrderCreated");
    producer.send(record);
}
~~~

Both generic type parameters of `KafkaProducer` must match the key/value types handled by the configured serializers. If you declare `KafkaProducer<String, OrderCreated>`, `value.serializer` must be a serializer capable of accepting `OrderCreated`.

Do not configure a String serializer for a Java object expecting Kafka to convert the object to JSON automatically. The Kafka client does not infer domain object structure on its own.

## 3. Configuring serializers in Spring Boot and Spring Kafka

Spring Boot allows configuring serializers via `application.yml`. Example using a String key and JSON value:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      acks: all
      properties:
        enable.idempotence: true
~~~

Event declaration:

~~~java
import java.math.BigDecimal;

public record OrderCreated(
    String orderId,
    BigDecimal total,
    String currency
) {
}
~~~

Producer using `KafkaTemplate` with matching generic types:

~~~java
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class OrderEventProducer {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public void publish(OrderCreated event) {
        kafkaTemplate.send("orders.events", event.orderId(), event);
    }
}
~~~

In this example:

- The key is serialized with `StringSerializer`.
- The value is serialized to JSON by Spring Kafka's `JsonSerializer`.
- `orderId` is used as the key so events for the same order can be routed consistently.
- The consumer needs `JsonDeserializer` or a deserializer compatible with the emitted JSON format.

Spring Kafka's `JsonSerializer` typically adds type headers so consumers can identify the Java type. You can configure type mapping or disable type headers if the data contract specifies the target type explicitly. Configurations must align between producer and consumer; avoid relying on internal Java class names when multiple applications or languages read the same topic.

Example consumer configuration with a default target type:

~~~yaml
spring:
  kafka:
    consumer:
      group-id: billing-service
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.value.default.type: com.example.events.OrderCreated
        spring.json.trusted.packages: com.example.events
~~~

Replace package and class names according to your application. Only add necessary trusted packages; do not over-broaden trusted packages when consuming from topics where multiple producers may write.

## 4. Writing a custom serializer

When a data format is not supported by built-in serializers or exact wire-format control is required, you can implement `org.apache.kafka.common.serialization.Serializer<T>`.

Example of a simple JSON serializer for `OrderCreated`:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.common.errors.SerializationException;
import org.apache.kafka.common.serialization.Serializer;

public class OrderCreatedSerializer implements Serializer<OrderCreated> {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    public byte[] serialize(String topic, OrderCreated data) {
        if (data == null) {
            return null;
        }

        try {
            return objectMapper.writeValueAsBytes(data);
        } catch (JsonProcessingException exception) {
            throw new SerializationException(
                "Cannot serialize OrderCreated for topic " + topic,
                exception
            );
        }
    }
}
~~~

The serializer returns `null` when input data is `null`. For a record with a non-null key and a `null` value, Kafka can treat the record as a tombstone if the topic is configured for compaction. This is intentional domain semantics, not a serialization error.

Producer configuration:

~~~properties
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=com.example.kafka.OrderCreatedSerializer
~~~

A serializer can also implement `configure`/`close` if it needs to read configuration or release resources. Do not open network connections, query databases, or run business logic inside `serialize`; keep it focused on data transformation to avoid slowing down the send pipeline and causing unpredictable failures.

### When should you use a custom serializer?

- You have a proprietary binary format or standardized internal protocol.
- You need exact control over the byte representation.
- You need to integrate schema encoding according to a specific contract.
- You need to optimize payload size or serialization cost after profiling a bottleneck.

If standard JSON in Spring Kafka is sufficient, `JsonSerializer` is generally easier to maintain than building a custom serializer. If multiple services or languages share event schemas, consider Avro/Protobuf/JSON Schema with a Schema Registry instead of inventing a custom format.

## 5. Key and value serializers must be compatible with consumers

Producers write bytes; consumers must know how to turn those bytes back into data types. Incompatible serializers/deserializers can cause decoding failures or misinterpreted data even when the producer succeeds.

| Producer | Matching Consumer | Notes |
|---|---|---|
| `StringSerializer` | `StringDeserializer` | Both sides must agree on encoding, usually UTF-8 |
| `ByteArraySerializer` | `ByteArrayDeserializer` | Application manages the byte format directly |
| `IntegerSerializer` | `IntegerDeserializer` | Must agree on type and representation |
| `LongSerializer` | `LongDeserializer` | Must agree on type and representation |
| Spring `JsonSerializer` | Spring `JsonDeserializer` or compatible JSON deserializer | Must align type mapping, headers, and schema |
| Avro/Protobuf serializer with Schema Registry | Matching deserializer with the same registry/subject | Cannot be read as plain JSON |

A common mistake is having the producer emit JSON while the consumer uses `StringDeserializer` or a misconfigured `JsonDeserializer`. `StringDeserializer` only returns a string; it does not convert a JSON string into a Java object. Similarly, `JsonDeserializer` needs to know the target type and how to handle type metadata.

### Schema evolution

Event schemas change over time. For example, `OrderCreated` initially has `orderId` and `total`, and a later version adds `currency`. Design compatible changes:

- Prefer adding optional fields or fields with sensible defaults.
- Do not change the meaning or data type of fields currently used by consumers.
- Do not remove or rename required fields without a migration plan.
- Test old consumers with new events and new consumers with old events according to your chosen compatibility policy.
- Manage schema versions and the producer/consumer rollout procedure.

With a Schema Registry, serializers typically prepend a schema ID to the payload per the registry's wire format. Consumers must use a matching deserializer to fetch the schema and decode the bytes. Do not pass Avro/Protobuf payloads through `JsonDeserializer`, and do not assume every byte payload is JSON.

## 6. Where do serialization errors happen?

Serializer errors differ from broker errors. The Kafka producer usually invokes serializers on the client side before the record is placed into a network batch.

Common errors:

| Error | Cause |
|---|---|
| `SerializationException` | Serializer cannot convert the object into bytes |
| `ClassCastException` | Generic type or runtime object does not match the serializer |
| `JsonProcessingException` | Unserializable object structure, custom serializer issue, or misconfigured Jackson modules |
| Missing/invalid schema | Schema does not exist, wrong subject, or registry unreachable |
| `DeserializationException` on consumer | Consumer uses a deserializer or schema incompatible with the written bytes |
| Null key / invalid key | Application omits a key where partitioning or domain logic requires one |

A producer-side serialization error normally occurs before any request is sent to the broker. Therefore, do not rely solely on a send callback to catch serialization errors. With a raw Java `KafkaProducer`, calling `send` can throw `SerializationException` synchronously; wrap the `send` call itself in `try/catch`.

Errors occurring after a request is sent—such as broker timeouts, authorization errors, or replica errors—are reported via callbacks or Futures depending on the API and client version. Separate these two error categories to handle each appropriately.

## 7. Synchronous and asynchronous error handling in Java

Example with `KafkaProducer`:

~~~java
import org.apache.kafka.common.errors.SerializationException;
import org.apache.kafka.clients.producer.Callback;
import org.apache.kafka.clients.producer.ProducerRecord;

public void publish(OrderCreated event) {
    ProducerRecord<String, OrderCreated> record =
        new ProducerRecord<>("orders.events", event.orderId(), event);

    try {
        producer.send(record, (metadata, exception) -> {
            if (exception != null) {
                // Error after the client started sending or received a broker response.
                log.error("Kafka send failed", exception);
                return;
            }

            log.info(
                "Sent topic={}, partition={}, offset={}",
                metadata.topic(),
                metadata.partition(),
                metadata.offset()
            );
        });
    } catch (SerializationException exception) {
        // Serializer failed before the record was sent.
        log.error("Cannot serialize event for Kafka", exception);
        throw exception;
    }
}
~~~

The callback handles asynchronous delivery results. If the serializer throws an exception before the producer enqueues the record, the callback is not a reliable place to receive that error. Put a `try/catch` around `send` to catch synchronous errors.

Avoid logging the entire event on serialization failure if the payload contains personal or sensitive data. Logging the event ID, topic, event type, and sanitized technical cause is usually sufficient for diagnostics.

## 8. Error handling with Spring Kafka KafkaTemplate

`KafkaTemplate.send` returns `CompletableFuture<SendResult<K,V>>` in modern Spring Kafka versions. You can observe the asynchronous send result:

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;
import java.util.concurrent.CompletableFuture;

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
        KafkaTemplate<String, OrderCreated> kafkaTemplate
    ) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderCreated event) {
        try {
            CompletableFuture<SendResult<String, OrderCreated>> future =
                kafkaTemplate.send(
                    "orders.events",
                    event.orderId(),
                    event
                );

            future.whenComplete((result, exception) -> {
                if (exception != null) {
                    // Handle asynchronous send failure.
                    return;
                }

                var metadata = result.getRecordMetadata();
                // Record topic, partition, and offset.
            });
        } catch (RuntimeException exception) {
            // Catch synchronous errors when creating/sending the record,
            // including serializer errors propagated or wrapped by KafkaTemplate.
            throw exception;
        }
    }
}
~~~

Place both the `KafkaTemplate.send` call and callback registration inside `try/catch` to catch errors raised immediately at call time. Exact exception wrapping may vary across Spring Kafka versions; when classifying failures, inspect the cause chain for `SerializationException` or the root cause.

In older Spring Kafka versions, `send` may return `ListenableFuture` instead of `CompletableFuture`. Use the API matching your project's dependency version.

## 9. Validating data before serialization

Serializers are responsible for format conversion and should not be the sole place enforcing business rules. Validate data before sending:

- `orderId` is non-blank and validly formatted.
- `total` is non-negative and has appropriate precision.
- `currency` belongs to the supported set of values.
- Required fields are present.
- Event version or event ID is generated consistently.

Example using Jakarta Bean Validation:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;
import java.math.BigDecimal;

public record OrderCreated(
    @NotBlank String orderId,
    @NotNull @PositiveOrZero BigDecimal total,
    @NotBlank String currency
) {
}
~~~

Declaring annotations does not automatically trigger validation when calling `KafkaTemplate.send`. The application must invoke a `Validator` or enforce validation at the service boundary before publishing.

If data is invalid, reject the event and record the error at the source. Do not send a broken payload to Kafka expecting the broker to fix it.

## 10. Should serialization errors go to a dead-letter topic?

A dead-letter topic is normally used to quarantine records that a consumer cannot process after the record already exists in Kafka. Producer serialization errors occur before a valid record exists to be sent, so consumer dead-letter mechanisms cannot be applied here by default.

Better options:

1. Reject the event, log with a correlation ID, and return an error to the business flow calling publish.
2. Persist the event in a transactional outbox/database if it must be retained for processing after fixing the serializer or schema.
3. Use an error envelope with a stable schema if error notifications must be published to Kafka; this envelope must be serialized with a reliable format independent of the failing payload.
4. Route the event to an application repair queue if you have a controlled operational and replay workflow.

Do not send the unserializable object directly to an error topic using the same failing serializer—doing so simply repeats the original failure.

## 11. Testing serializers

Serializers should have standalone unit tests without needing a running Kafka broker for pure conversion logic.

Cases to verify:

- A valid object produces a non-empty byte array.
- Deserializing the serialized bytes reconstructs equivalent data.
- Null or optional fields are handled according to schema rules.
- Boundary values and Unicode characters are preserved without corruption.
- Invalid data raises a clear exception.
- Null input behaves per contract; in particular, do not confuse a `null` value with an empty payload.
- Producer and consumer use compatible schemas/versions.

Round-trip test example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import com.fasterxml.jackson.databind.ObjectMapper;

class OrderCreatedSerializerTest {

    @Test
    void shouldSerializeAndDeserializeEvent() throws Exception {
        var serializer = new OrderCreatedSerializer();
        var mapper = new ObjectMapper();
        var original = new OrderCreated(
            "order-42",
            new java.math.BigDecimal("125.50"),
            "VND"
        );

        byte[] bytes = serializer.serialize("orders.events", original);
        OrderCreated restored =
            mapper.readValue(bytes, OrderCreated.class);

        assertEquals(original, restored);
    }
}
~~~

In production projects, use the exact same `ObjectMapper`/module configuration as the production application. If the serializer/deserializer uses type headers or Schema Registry, tests must verify that metadata/wire format as well, not just the JSON payload.

## 12. Common errors and diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ClassCastException` in serializer | `KafkaTemplate`/`KafkaProducer` generic type does not match the actual object | Check key/value types and where `ProducerRecord` is constructed |
| `SerializationException` before send | Serializer does not support the object or data is invalid | Inspect serializer class, object, and root cause |
| Consumer cannot read JSON | Incorrect deserializer or type mapping | Check JSON format, type headers, default type, and trusted packages |
| Consumer receives JSON string instead of object | Using `StringDeserializer` | Use `JsonDeserializer` or parse the string with Jackson at the application layer |
| Avro/Protobuf payload cannot be decoded | Wrong wire-format deserializer or missing Schema Registry | Configure matching serializer/deserializer and registry with the same schema contract |
| New event breaks old consumers | Incompatible schema change | Apply a compatibility policy and test rollouts |
| Callback does not receive serializer error | Serialization failed before the record was enqueued | Catch exceptions around the `send` call |
| Record sends, but key distribution is wrong | Different key serializers across producers or unstable keys | Standardize key format and serializer across all producers |

## 13. Pre-production checklist for producers

- Key serializer and value serializer are declared explicitly.
- `KafkaProducer`/`KafkaTemplate` generic types match actual runtime data types.
- Consumers have deserializers compatible with the wire format.
- Schemas have clear versioning and compatibility rules.
- `null` values are distinguished from empty payloads and used intentionally.
- Serializer errors are caught around `send`; broker errors are handled via callbacks/Futures.
- Sensitive payloads are not written into error logs.
- Unit tests cover round-trip conversion, nulls, Unicode, optional fields, and invalid data.
- Retries, idempotence, and outbox handling match business delivery guarantees.
- Metrics track send success/failure, serialization failures, and latency.

## Conclusion

Serializers convert Java record keys and values into bytes for Kafka storage and transport. Key and value serializers are independent, must match the actual data types, and must be compatible with consumer deserializers. JSON works well for many Spring Kafka applications; custom serializers or Avro/Protobuf fit when explicit wire formats and schema contracts are needed.

Serialization errors usually happen on the producer before any request reaches a broker, so catch synchronous exceptions around `send`. Errors occurring after sending are handled through callbacks or Futures. Combining business validation, schema compatibility, round-trip testing, and controlled logging keeps event publishing reliable and easy to operate.
