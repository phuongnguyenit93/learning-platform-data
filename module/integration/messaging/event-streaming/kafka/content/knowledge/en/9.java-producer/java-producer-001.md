# KafkaProducer Lifecycle and Minimal Configuration

`KafkaProducer` is the Java client used to write records to Apache Kafka topics. A producer is typically created once and reused throughout the lifecycle of an application or service. When sending records, the producer chooses a partition, batches records, sends asynchronous requests to brokers, and receives results via callbacks or Futures.

Understanding this lifecycle helps avoid common mistakes such as creating a producer per message, closing the producer too early, calling `flush()` after every record (losing batching benefits), or checking errors only at the `send()` call while ignoring errors returned later.

## 1. What does KafkaProducer do?

The Java producer performs several tasks before a record is written to Kafka:

1. Accepts bootstrap broker configuration, serializers, and sending policies.
2. Initializes the metadata client to discover brokers and partition leaders.
3. Serializes the key and value into bytes.
4. Selects the partition based on the specified partition, key, and partitioner.
5. Buffers the record by partition.
6. Batches records and sends requests to the leader broker.
7. Handles retries, receives acknowledgements, and completes the Future/callback.

Simplified diagram:

~~~mermaid
flowchart TD
    A["Application creates ProducerRecord"] --> B["KafkaProducer.send()"]
    B --> C["Serialize key and value"]
    C --> D["Choose topic partition"]
    D --> E["RecordAccumulator<br/>buffer by partition"]
    E --> F["Sender background thread"]
    F --> G["Broker partition leader"]
    G --> H["Broker acknowledgement"]
    H --> I["Complete Future / callback"]
~~~

`KafkaProducer` can be used concurrently by multiple threads in an application. The client manages batching and request sending using a background thread. The application does not need to create a separate sender thread for each record.

## 2. Lifecycle of a producer

### 2.1. Initialization and loading configuration

The application creates a `Properties` object or equivalent configuration, declaring the Kafka addresses, serializers, and sending properties, then creates a `KafkaProducer`.

Example:

~~~java
Properties props = new Properties();

props.put(
    ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(
    ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);
props.put(
    ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);

KafkaProducer<String, String> producer =
    new KafkaProducer<>(props);
~~~

The constructor initializes internal resources and the components required for sending. Do not assume the constructor has verified all brokers or all topics; fetching metadata and establishing connections may continue when the producer begins sending.

### 2.2. Creating a ProducerRecord

For each send, the application creates a `ProducerRecord` containing the topic, key, and value. A partition or timestamp can be specified if required by business logic.

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>(
        "orders",
        "order-123",
        "{\"eventType\":\"OrderCreated\"}"
    );
~~~

In this example:

- `orders` is the target topic.
- `order-123` is the key.
- JSON is the value.

When a key is used, the partitioner can route records with the same key to the same partition to preserve ordering within that partition. When there is no key, the producer applies the client's distribution policy for keyless records.

### 2.3. Sending records asynchronously

The `send()` method returns a `Future<RecordMetadata>`. The application can continue doing other work while the producer sends the record. When the broker responds, the callback is invoked or the Future completes.

~~~java
producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        // Log and handle the send failure.
        System.err.println("Send failed: " + exception.getMessage());
        return;
    }

    System.out.printf(
        "topic=%s partition=%d offset=%d%n",
        metadata.topic(),
        metadata.partition(),
        metadata.offset()
    );
});
~~~

The callback reports the result of the send: either an error or the metadata of the record acknowledged by the broker according to the `acks` configuration. Callbacks typically run on the producer's background I/O thread; avoid performing heavy work, long synchronous waits, or blocking operations inside a callback. If heavy post-processing is needed, offload the result to a separate executor.

### 2.4. Flushing and closing the producer

`flush()` waits for records sent prior to the call to complete. It is useful when the application needs to ensure pending sends have results before a specific checkpoint.

`close()` shuts down the producer, releases resources, and waits for remaining in-flight sends according to the client's close behavior. The application should close the producer when the service stops, not after every record.

In Java applications, try-with-resources is a simple way to ensure the producer is closed:

~~~java
try (KafkaProducer<String, String> producer =
         new KafkaProducer<>(props)) {

    producer.send(record, callback);
    producer.flush();
}
~~~

In a long-running service, you typically create the producer at application startup, reuse it across requests, and close it during lifecycle shutdown. Do not create and close a producer for every HTTP request or every message, because doing so increases connection and metadata overhead and loses batching efficiency.

## 3. Minimal producer configuration

A producer needs to know which brokers to bootstrap from and how to convert keys/values into bytes. For a Java application using strings:

~~~properties
bootstrap.servers=localhost:9092
key.serializer=org.apache.kafka.common.serialization.StringSerializer
value.serializer=org.apache.kafka.common.serialization.StringSerializer
client.id=orders-service-producer
acks=all
enable.idempotence=true
~~~

Key properties:

| Property | Purpose | Recommendation |
|---|---|---|
| `bootstrap.servers` | Initial list of broker addresses | Specify multiple reachable brokers |
| `key.serializer` | Serializes the key | Choose based on the application's key type |
| `value.serializer` | Serializes the value | Choose based on the event format |
| `client.id` | Identifies the producer in logs/metrics | Use an easily searchable service name |
| `acks` | Acknowledgement level the producer waits for | `all` when high write durability is needed |
| `enable.idempotence` | Reduces duplicates caused by producer retries | Enable for write flows requiring reliability |
| `delivery.timeout.ms` | Upper bound on total record delivery time, including retries | Set according to SLA and fault-tolerance window |
| `max.block.ms` | Time limit for certain send operations waiting on metadata/buffer | Monitor timeouts when the cluster is congested |

These can be declared in Java:

~~~java
Properties props = new Properties();

props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(
    ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);
props.put(
    ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName()
);
props.put(ProducerConfig.CLIENT_ID_CONFIG, "orders-service-producer");
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
~~~

With modern Kafka clients, idempotence is often enabled by default when related settings are compatible. Declaring it explicitly makes the application's intent clear to anyone reading the configuration. If you change `acks`, retries, or the number of in-flight requests per connection, ensure the configuration remains compatible with your client version's idempotence requirements.

### 3.1. Choosing bootstrap.servers

`bootstrap.servers` provides the entry points for the producer to connect and fetch metadata. You do not need to list every broker, but you should provide multiple reachable brokers so the client can still bootstrap if one address fails.

Example:

~~~properties
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092
~~~

Addresses must match the application's runtime environment. Containers on the same Docker network can use service names such as `kafka-1`; applications running on the host or another machine need the corresponding listener and broker-advertised addresses.

### 3.2. Choosing serializers

Serializers convert Java data types into bytes for broker storage. Key and value have independent serializers.

| Java Data Type | Common Serializer |
|---|---|
| `String` | `StringSerializer` |
| `byte[]` | `ByteArraySerializer` |
| `Integer` | `IntegerSerializer` |
| `Long` | `LongSerializer` |

For JSON, Avro, or Protobuf, the application can use the corresponding serializer from its chosen library. Producer and consumer must agree on the schema/format, encoding, and versioning strategy. Do not arbitrarily use `toString()` as an event format because its output may be unstable across code versions.

If a serializer throws an error, the record cannot be sent successfully. Serialization errors can surface immediately during the `send()` call, before any completion callback runs.

## 4. send() is asynchronous, but that does not mean it never blocks

`send()` is primarily asynchronous with respect to data transmission and waiting on the broker. However, the call itself can block in several cases:

- The producer needs topic/partition metadata that is not yet available.
- The send buffer is full and must wait for space to free up.
- The serializer performs synchronous work.
- The application has waited up to `max.block.ms`.

Therefore, `send()` can throw an exception directly on the calling thread. Once the record is accepted into the send pipeline, errors occurring while sending to the broker are reported through the callback or Future.

Distinguishing the two error groups:

| Timing | Examples | Where to handle |
|---|---|---|
| Before the record is accepted into the send pipeline | Serializer failure, metadata unavailable, buffer wait timeout | `try/catch` around `send()` |
| While the broker processes/sends the request | Timeout, authorization failure, invalid topic, insufficient replicas | Callback or Future |

Example catching both synchronous and asynchronous errors:

~~~java
try {
    producer.send(record, (metadata, exception) -> {
        if (exception != null) {
            logSendFailure(record, exception);
        } else {
            logSendSuccess(metadata);
        }
    });
} catch (KafkaException exception) {
    // send() did not accept the record into the send pipeline.
    logSendFailure(record, exception);
}
~~~

`logSendFailure` and `logSendSuccess` in the example represent the application's logger/telemetry functions.

## 5. Batching and the background sender thread

The producer does not necessarily send each record as a separate request. Records for the same partition can be grouped into batches in `RecordAccumulator`. The background `Sender` thread drains ready batches and sends them to the leader broker.

Settings affecting batching:

| Property | Meaning |
|---|---|
| `batch.size` | Target batch size for a single partition |
| `linger.ms` | Time the producer waits for additional records to form a batch before sending |
| `buffer.memory` | Memory allocated for records waiting to be sent |
| `compression.type` | Batch compression algorithm, e.g., gzip, lz4, snappy, or zstd if supported by the client |

Example:

~~~properties
batch.size=32768
linger.ms=5
buffer.memory=67108864
compression.type=lz4
~~~

These are illustrative values, not an optimal configuration for every workload.

- Increasing `batch.size` can improve efficiency when each partition has sufficient traffic, but may increase memory usage.
- Increasing `linger.ms` can produce larger batches and higher throughput at the cost of higher send latency.
- Increasing `buffer.memory` allows holding more pending records, but does not fix prolonged broker or network congestion.
- Compression reduces bytes transmitted and stored, at the cost of CPU usage. Benchmark with realistic data.

Do not call `flush()` after every record unless there is a specific requirement for immediate completion. Frequent flushing reduces batching opportunities and typically degrades throughput.

## 6. Acknowledgements, retries, and idempotence

### 6.1. acks

The producer selects the acknowledgement level via `acks`:

| Value | Behavior |
|---|---|
| `0` | Do not wait for broker acknowledgement |
| `1` | Wait for the leader to acknowledge after appending to its local log |
| `all` | Wait for current ISR replicas to acknowledge according to Kafka semantics |

`acks=all` is commonly paired with `min.insync.replicas` on the broker or topic. For example, RF = 3 and min ISR = 2 allows writes when at least two replicas remain in the ISR. When ISR drops to one, the broker rejects writes instead of weakening the required replication guarantee.

### 6.2. Retries and delivery timeout

The producer can retry transient errors, such as a leader election in progress or a broker temporarily unavailable. `delivery.timeout.ms` bounds the total time the producer spends trying to deliver a record, including batch waiting, requests, and retries.

If this timeout expires, the callback/Future receives an error. The application must decide the next step: log, retry at the business layer, write the event to an outbox, or report the error to the caller. Avoid unbounded retries across multiple layers simultaneously, as this can overload the cluster.

### 6.3. Idempotent producer

When `enable.idempotence=true` is enabled, the producer uses a producer ID and sequence numbers so the broker can detect retried requests, avoiding duplicate writes caused by retries within a producer session and preserving ordering under supported configuration conditions.

Idempotence does not guarantee that an event is processed only once across all systems outside Kafka. If a consumer writes to a database and crashes before committing its offset, business logic may still be executed again. An idempotent consumer, idempotency keys, or a transactional/outbox design is still needed at those boundaries.

Do not arbitrarily disable idempotence on write paths requiring reliability just to force higher throughput. Measure batch size, compression, partition distribution, and network performance before changing delivery semantics.

## 7. Synchronous or asynchronous sending?

Two common approaches:

**Asynchronous with a callback** fits when the application needs throughput and can handle outcomes later:

~~~java
producer.send(record, (metadata, exception) -> {
    if (exception != null) {
        handleFailure(exception);
        return;
    }

    handleSuccess(metadata);
});
~~~

**Synchronous via Future.get()** fits low-volume tasks or when the current step must know the result before proceeding:

~~~java
RecordMetadata metadata =
    producer.send(record).get();

System.out.printf(
    "partition=%d offset=%d%n",
    metadata.partition(),
    metadata.offset()
);
~~~

The synchronous approach blocks the calling thread until the send finishes or fails. Calling `get()` for every record in a loop reduces the application's ability to leverage batching and pipelined sends. For high-volume workloads, asynchronous sending with callbacks and an appropriate cap on outstanding requests is usually preferred.

## 8. Complete example: minimal Java producer

The example below uses String keys/values, sends an event to the `orders` topic, handles the callback, and closes the producer properly.

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.errors.KafkaException;
import org.apache.kafka.common.serialization.StringSerializer;

public class OrderProducer {

    public static void main(String[] args) {
        Properties props = new Properties();

        props.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        props.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        props.put(
            ProducerConfig.CLIENT_ID_CONFIG,
            "orders-service-producer"
        );
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(props)) {

            ProducerRecord<String, String> record =
                new ProducerRecord<>(
                    "orders",
                    "order-123",
                    "{\"eventType\":\"OrderCreated\",\"orderId\":\"order-123\"}"
                );

            try {
                producer.send(record, (metadata, exception) -> {
                    if (exception != null) {
                        System.err.println(
                            "Cannot deliver event: " + exception.getMessage()
                        );
                        return;
                    }

                    System.out.printf(
                        "Delivered topic=%s partition=%d offset=%d%n",
                        metadata.topic(),
                        metadata.partition(),
                        metadata.offset()
                    );
                });
            } catch (KafkaException exception) {
                // Error occurred immediately when send() did not accept the record.
                System.err.println(
                    "Cannot enqueue event: " + exception.getMessage()
                );
            }

            // Wait for sent records to complete before closing the producer.
            producer.flush();
        }
    }
}
~~~

To run this example, the project needs a `kafka-clients` dependency compatible with the Kafka cluster version. For Maven, set the version in the project's dependency management property:

~~~xml
<dependency>
    <groupId>org.apache.kafka</groupId>
    <artifactId>kafka-clients</artifactId>
    <version>${kafka.version}</version>
</dependency>
~~~

In real applications, replace `localhost:9092` with a bootstrap endpoint reachable from the deployment environment, externalize configuration to environment/config services, and use a logger instead of `System.out`.

## 9. Managing producers in Spring applications

In Spring Boot, do not manually create a new `KafkaProducer` on every service call. Spring Kafka provides `KafkaTemplate`, typically configured from a producer factory and lifecycle-managed appropriately for the application.

Example sending a message with `KafkaTemplate`:

~~~java
@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String eventJson) {
        kafkaTemplate.send("orders", orderId, eventJson)
            .whenComplete((result, exception) -> {
                if (exception != null) {
                    // Log or delegate to appropriate error handling.
                    return;
                }

                RecordMetadata metadata =
                    result.getRecordMetadata();

                // Record topic, partition, and offset.
            });
    }
}
~~~

Spring Boot configuration typically lives under `spring.kafka.bootstrap-servers` and the producer serializer/acks/idempotence properties. Exact property names depend on the Spring Boot and Spring Kafka versions. `KafkaTemplate` is a Spring abstraction; do not mix its lifecycle with manually closing the underlying KafkaProducer managed by the producer factory.

## 10. Common errors and troubleshooting

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Cannot serialize record | Serializer incompatible with data type or schema | Check key/value types, serializer, and schema |
| Timeout when calling send | Cannot fetch metadata, buffer full, or broker unresponsive | Check bootstrap servers, advertised listeners, buffer, and network |
| Callback receives error | Broker rejection, timeout, authorization failure, or insufficient ISR | Read full exception; check ACLs, topic, leader, and ISR |
| Slow producer throughput | Small batches, low linger, CPU-heavy compression, or broker/network bottleneck | Measure throughput, batch size, compression, and latency |
| Duplicate data after application-level retries | Business retries without an idempotency key | Use an event ID and idempotent processing |
| Records lost during shutdown | Producer terminated before pending sends finished | Flush/close in proper lifecycle order and monitor callbacks |
| Producer connects to bootstrap but send fails | Broker advertises an unreachable client address | Check metadata and `advertised.listeners` |

Operational notes:

- Monitor send success/failure rates, request latency, retry rate, and buffer availability.
- Use a distinct `client.id` per service or producer group for easier tracing.
- Do not log full payloads if events contain sensitive data.
- Set timeouts according to your SLA and the outage duration the application can tolerate.
- On shutdown, stop accepting new work first, then flush/close the producer and wait for completion within the platform's grace period.

## 11. Pre-use checklist for KafkaProducer

- [ ] Producer is created once and reused, not created per record.
- [ ] `bootstrap.servers` is reachable from the application environment.
- [ ] Key/value serializers match the data types and event contract.
- [ ] Key is chosen for the exact scope requiring ordering.
- [ ] `acks`, idempotence, and min ISR match durability requirements.
- [ ] Both synchronous `send()` errors and callback/Future errors are handled.
- [ ] Callbacks do not perform blocking or overly heavy work.
- [ ] Batch size, linger, buffer, and compression are tuned based on metrics.
- [ ] `flush()` is not called after every record without a business reason.
- [ ] Producer is flushed/closed during lifecycle shutdown.
- [ ] Metrics and logs are sufficient to track errors, latency, and retries.

KafkaProducer is a stateful component with background resources, designed for reuse and asynchronous sending. A solid initial configuration specifies the right brokers, serializers, acknowledgement level, and idempotence; only then should batching, compression, and buffer settings be tuned against real workloads. Proper callback/Future handling and timely producer shutdown are just as critical as the `send()` call itself to ensure the application knows whether records were delivered.
