# ProducerInterceptor and Usage Limits

`ProducerInterceptor` is an extension point of the Kafka Producer API that allows an application to observe or modify records at two points: right before the producer processes a record for sending, and when the broker returns the send outcome. Interceptors are useful for cross-cutting concerns such as adding tracing headers, attaching application metadata, and collecting send success/failure metrics.

In Java/Spring Kafka systems, an interceptor lives inside the Kafka producer client. It does not replace `KafkaTemplate`, serializers, partitioners, per-send callbacks, or transactions. Because interceptors run on the data-sending path, their logic must be short, thread-safe under concurrent execution, and must not unexpectedly alter the business meaning of events.

## 1. Where does ProducerInterceptor sit in the send flow?

When an application calls `KafkaProducer.send()` or `KafkaTemplate.send()`, the producer runs a sequence of steps before sending the record to a broker. The interceptor is invoked prior to serialization and partition assignment; after the broker responds, the interceptor receives an acknowledgement callback.

```mermaid
flowchart TD
    A[Application creates ProducerRecord] --> B[ProducerInterceptor.onSend]
    B --> C[Key/value serializers]
    C --> D[Partitioner selects partition]
    D --> E[Batch records]
    E --> F[Send request to leader broker]
    F --> G[Broker processes and responds]
    G --> H[ProducerInterceptor.onAcknowledgement]
    H --> I[Application Callback / CompletableFuture]
```

The diagram shows the high-level sequence. Internal details such as metadata lookup, retries, the accumulator, and the sender thread are managed by the Kafka client. An interceptor is neither a broker-side filter nor something that runs on consumers.

Main callbacks of `ProducerInterceptor`:

| Method | Timing | Purpose |
|---|---|---|
| `onSend(ProducerRecord<K,V>)` | Before serialization and partition assignment | Observe or return a modified record |
| `onAcknowledgement(RecordMetadata, Exception)` | When a send is acknowledged or fails | Record send outcomes and metrics |
| `configure(Map<String, ?>)` | When Kafka initializes the interceptor | Read producer configuration properties passed in |
| `close()` | When the producer closes the interceptor | Release resources owned by the interceptor |

## 2. `onSend`: observing or modifying records before sending

`onSend` receives a `ProducerRecord<K,V>` containing the topic, optional partition, timestamp, key, value, and headers. The method can return the original record unchanged or create a new record with adjusted metadata.

Suitable tasks:

- Adding `trace-id`, `correlation-id`, or producing service name headers if not already present.
- Adding small technical metadata to support tracing or data-flow diagnostics.
- Standardizing transport metadata explicitly defined in the technical contract.
- Counting sent records by topic or event type with lightweight metrics.

For example, Order Service wants to add the header `x-producer-service=order-service` for traceability. The interceptor copies headers before adding to avoid mutating a header collection in use elsewhere:

```java
package com.example.kafka;

import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.apache.kafka.clients.producer.ProducerInterceptor;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.header.Headers;
import org.apache.kafka.common.header.internals.RecordHeaders;

public class ProducerServiceHeaderInterceptor
        implements ProducerInterceptor<String, String> {

    private static final String HEADER = "x-producer-service";
    private static final byte[] SERVICE =
        "order-service".getBytes(StandardCharsets.UTF_8);

    @Override
    public ProducerRecord<String, String> onSend(
            ProducerRecord<String, String> record) {

        if (record.headers().lastHeader(HEADER) != null) {
            return record;
        }

        Headers headers = new RecordHeaders(record.headers());
        headers.add(HEADER, SERVICE);

        return new ProducerRecord<>(
            record.topic(),
            record.partition(),
            record.timestamp(),
            record.key(),
            record.value(),
            headers
        );
    }

    @Override
    public void onAcknowledgement(
            RecordMetadata metadata,
            Exception exception) {
        // Record lightweight metrics; metadata may be null on failure.
    }

    @Override
    public void configure(Map<String, ?> configs) {
        // Read extra configuration if needed by the interceptor.
    }

    @Override
    public void close() {
        // Release resources if any.
    }
}
```

This example uses `String` for key and value to stay focused on the interceptor. In real applications, generic types must match the serializers and data sent by the producer. Header values are byte arrays; for strings, the example uses UTF-8. Checking whether the header already exists avoids adding duplicate copies when records pass through multiple interceptors or application-level retry flows.

### Modifications requiring careful consideration

`onSend` runs before serializers and partitioners process the record, so altering certain fields directly affects how Kafka routes data:

| Modified Field | Potential Impact |
|---|---|
| `topic` | Record may route to another data stream subject to different ACLs/schemas/retention |
| `key` | Partitioner may select a different partition, affecting key-based ordering |
| `partition` | May force records onto a specific partition and skew load distribution |
| `timestamp` | May distort event-time semantics or affect time-based processing |
| `value` | Changes the payload consumers receive, risking breaking event contracts |
| `headers` | Alters metadata read by consumers and tracing systems |

If business requirements involve validating payloads, generating event IDs, selecting topics by event type, or ensuring aggregate keys, perform those explicitly in services/factories before calling `send()`. Do not hide critical domain rules inside a shared interceptor.

## 3. `onAcknowledgement`: observing send outcomes

`onAcknowledgement` is invoked when a record receives broker acknowledgement or when sending fails. It accepts two parameters:

- `metadata`: metadata of the broker-acknowledged record, including topic, partition, offset, timestamp, and related fields. On failure, this may be `null`.
- `exception`: the error if the send failed; on success, normally `null`.

Example recording outcomes:

```java
@Override
public void onAcknowledgement(
        RecordMetadata metadata,
        Exception exception) {

    if (exception != null) {
        failedSends.increment();
        return;
    }

    if (metadata != null) {
        acknowledgedSends.increment();
        // Can record metrics by topic/partition.
        // Avoid using eventId or offset as high-cardinality labels.
    }
}
```

In a complete implementation, `failedSends` and `acknowledgedSends` can be `LongAdder` instances or thread-safe metric counters created in the interceptor. If using a registry like Micrometer, manage registry lifecycle and keep tags low-cardinality; avoid creating new metrics per event ID.

This callback reflects send outcomes per the producer configuration, such as `acks=all`. It does not prove that Payment Service or another consumer has read and processed the event. Nor does it replace per-send outcomes from `KafkaTemplate.send()` used to handle individual records.

In Spring Kafka 3.x, when handling outcomes tied to a specific business command, prefer the `CompletableFuture` returned by `KafkaTemplate`:

```java
kafkaTemplate.send("orders.events", orderId, event)
    .whenComplete((result, exception) -> {
        if (exception != null) {
            // Log error or route to an appropriate retry mechanism.
            return;
        }

        RecordMetadata metadata = result.getRecordMetadata();
        // Record topic, partition, and offset for the record.
    });
```

`ProducerInterceptor.onAcknowledgement` suits producer-wide observability; per-call futures suit application logic that must know whether a specific send succeeded or failed.

## 4. Configuring ProducerInterceptor in Kafka Java

The Kafka producer supports configuring one or more interceptors via `interceptor.classes`. Example with Java properties:

```java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
          "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
          StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
          StringSerializer.class.getName());
props.put(ProducerConfig.INTERCEPTOR_CLASSES_CONFIG,
          ProducerServiceHeaderInterceptor.class.getName());

KafkaProducer<String, String> producer =
    new KafkaProducer<>(props);
```

The Kafka client instantiates the interceptor from the configured class name and calls `configure()` during initialization. Therefore, do not assume an interceptor registered this way is instantiated by Spring as a `@Component` bean or automatically receives `@Autowired` dependencies. If the interceptor needs settings, read producer properties in `configure(Map)`; if it needs Spring-managed dependencies, design the `ProducerFactory`/producer lifecycle accordingly and verify integration with your Spring Kafka version.

### Configuration with Spring Boot

You can pass interceptor settings via `spring.kafka.producer.properties`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      properties:
        interceptor.classes: com.example.kafka.ProducerServiceHeaderInterceptor
```

The configuration above matches the `ProducerInterceptor<String, String>` written earlier. If your application uses a JSON serializer with value `OrderCreated`, declare the interceptor with `ProducerInterceptor<String, OrderCreated>` and configure serializers accordingly. On Spring Kafka versions older than 3.x, the send API may return `ListenableFuture` instead of `CompletableFuture`; use the future type matching your deployed version.

When configuring multiple interceptors, provide a class list in the syntax supported by the Kafka client. Each interceptor is initialized and participates in the producer callback chain. Keep the number of interceptors small with clear responsibilities so record transformations stay easy to trace.

## 5. Thread safety and performance

One producer can be shared concurrently by multiple application threads. `onSend` can be called from whichever threads invoke `send()`, while `onAcknowledgement` typically runs on the producer's I/O thread. Hence, a single interceptor instance can be accessed concurrently from multiple threads.

Guidelines to follow:

- Use thread-safe data structures for counters or shared state; never hold unsynchronized mutable variables.
- Keep callbacks short and non-blocking.
- Never call HTTP, databases, or external systems inside `onSend`/`onAcknowledgement`.
- Never call `KafkaProducer.send()` recursively from inside an interceptor; doing so easily causes loops or stalls the producer.
- Avoid re-serializing/deserializing payloads unless truly necessary.
- Avoid logging full values, personal data, tokens, or secrets.
- Never create high-cardinality metric labels such as event ID, customer ID, or offset.

In particular, `onAcknowledgement` normally executes on the I/O thread. Synchronous logging to a slow backend or an HTTP call inside a callback can delay response processing for other records, driving up latency and producer backlogs.

## 6. Limits and when not to use interceptors

`ProducerInterceptor` is a client-side hook with important limitations:

1. **Not a delivery guarantee mechanism.** Interceptors do not replace `acks`, retries, idempotence, replication, or transactions.
2. **Does not guarantee exactly-once.** Kafka transactional semantics require configuring a transactional producer, `transactional.id`, and matching consumer settings; interceptors do not create transactions.
3. **Does not confirm downstream processing.** `onAcknowledgement` only reflects send outcomes to Kafka per acknowledgement policy, not whether consumers finished business processing.
4. **Not a reliable record gatekeeper.** The Kafka client shields the send pipeline from exceptions thrown by interceptors and logs errors; do not rely on throwing exceptions in `onSend` to reject business operations. Validate before calling `KafkaTemplate.send()` if invalid data must be rejected.
5. **Does not replace per-send callbacks/futures.** When a service must update state for a specific request or event, use the send result returned by the producer API.
6. **Should not contain complex domain logic.** Rules for choosing topics, building events, computing keys, or transforming payloads belong in the application/domain layer where they are easy to test and observe.
7. **Can impact ordering and routing.** Modifying keys, partitions, or topics inside an interceptor alters data distribution invisibly to callers.
8. **Scoped to individual producer configs.** Only producers configured with the interceptor run that hook; other producers or send paths do not inherit it automatically.

### When to choose another mechanism?

| Need | Better Mechanism |
|---|---|
| Validate required fields before sending | Validation at the service/application layer |
| Convert objects to bytes | Serializer |
| Select partitions by key or custom logic | Partitioner |
| Handle success/failure for a single send | Callback or future of `KafkaTemplate.send()` |
| Ensure consistent DB writes and event publishing | Transactional Outbox or CDC |
| Ensure atomicity across multiple Kafka operations | Kafka transactional producer |
| Propagate traces across services | OpenTelemetry or Kafka-compatible tracing instrumentation |
| Measure producer-wide send metrics | `ProducerInterceptor` or built-in instrumentation/metrics |

## 7. Testing interceptors

Test both records before sending and callback outcomes. For the header-adding example, verify:

- Header is added when the record lacks `x-producer-service`.
- Existing headers are preserved without unintended duplicates.
- Topic, key, value, timestamp, and partition remain unchanged.
- Multiple calls to `onSend` do not cause uncontrolled header growth.
- `onAcknowledgement` handles both successful `metadata` and failed `exception` cases properly.
- Counters/metrics remain safe when callbacks run concurrently across threads.

Simple unit test example for header injection:

```java
@Test
void addsServiceHeaderAndPreservesRecordFields() {
    var interceptor = new ProducerServiceHeaderInterceptor();
    var original = new ProducerRecord<>(
        "orders.events", 1, 123L, "order-42", "payload");

    var result = interceptor.onSend(original);

    assertEquals("orders.events", result.topic());
    assertEquals(1, result.partition());
    assertEquals("order-42", result.key());
    assertEquals("payload", result.value());
    assertEquals(123L, result.timestamp());
    assertNotNull(result.headers().lastHeader("x-producer-service"));
}
```

In integration tests, you can use `@EmbeddedKafka` from `spring-kafka-test` or Testcontainers to send real records, consume them from the topic, and verify headers, keys, values, partitions, and offsets. Test the actual producer configuration because unit tests do not prove the Kafka client instantiated the interceptor class from `interceptor.classes`.

## 8. Production checklist

- Each interceptor handles a single small technical concern with a clear description and owner.
- Does not alter key/topic/timestamp/value without explicit contracts and targeted tests.
- Headers contain no secrets or sensitive data; names and encodings are standardized.
- Callbacks do not block, call external services, or recursively send records.
- Internal state and metrics are thread-safe with bounded cardinality.
- Interceptor errors are logged/monitored and never used as a substitute for business validation.
- `onAcknowledgement` is never mistaken for confirmation that consumers processed the event.
- Producer still configures `acks`, retries, idempotence, and transactions per business requirements.
- Verified configuration in Spring Boot/Kafka client and confirmed the interceptor is actually invoked.

`ProducerInterceptor` is well suited for attaching technical metadata and observing producer-wide send outcomes. Keeping interceptors small, non-blocking, and free of business rules keeps the Kafka send pipeline predictable. For validation, per-event outcome handling, ordering, retries, or transactions, use the proper mechanisms in the application layer, producer API, partitioners, or transactions instead of overloading interceptors.
