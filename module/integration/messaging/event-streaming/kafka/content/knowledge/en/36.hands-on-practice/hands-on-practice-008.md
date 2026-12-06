# Spring Kafka Flow with Retry, Dead-Letter Topic, and Replay

In an event streaming system, a consumer may encounter transient failures such as database timeouts, unavailable downstream dependencies, or connection errors. Other records may be malformed or violate business rules and will never succeed no matter how many times they are retried. If every error stops the consumer, the pipeline becomes hard to recover; if retried infinitely, a single bad record can block a partition and cause backlog growth.

This hands-on lab builds an order-processing flow using Java and Spring Kafka. The consumer retries transient errors with bounded backoff, routes records that exhaust retries or fail unrecoverably to a dead-letter topic (DLT), and then inspects and replays a selected record after its root cause has been fixed. The goal is to design a record's path from the main topic through retry, DLT, and replay while understanding the impacts on offsets, partitions, duplicates, and ordering.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Configure a Spring Kafka producer and consumer for a JSON event stream.
- Distinguish transient retryable errors from data/business errors that should not be retried.
- Use `DefaultErrorHandler`, `FixedBackOff`, and `DeadLetterPublishingRecoverer` to bound processing attempts.
- Create a DLT with partitions matching the source topic and inspect error metadata.
- Perform controlled replay after fixing the root cause.
- Explain why replay can create duplicates or alter processing order.
- Monitor consumer lag, retries, DLT, and processing outcomes to determine when intervention is needed.

## 2. Lab Architecture

The main flow uses the `orders.events` topic. Consumer group `orders-processor` processes each record. For transient errors, Spring Kafka waits according to the backoff and redelivers the record to the listener. After the configured number of attempts, the recoverer sends the record to `orders.events.DLT`. Data errors classified as non-retryable go directly to the DLT.

```mermaid
flowchart TD
    P[Order producer] --> T[orders.events]
    T --> C[Spring Kafka listener]
    C -->|Processing succeeds| OK[Business result]
    C -->|Transient error| R[Retry with backoff]
    R -->|Attempts remaining| C
    R -->|Attempts exhausted| D[orders.events.DLT]
    C -->|Non-retryable error| D
    D --> I[Inspect payload and DLT headers]
    I --> F[Fix root cause]
    F --> RP[Replay selected record]
    RP --> T
```

In this lab, retries use `DefaultErrorHandler` with blocking retry: the consumer retries the failing record according to the container's policy. Subsequent records on the same partition may have to wait until that record finishes processing or recovery. The DLT serves as a holding area for records that cannot be processed under the current policy, allowing the main stream to move forward once recovery succeeds.

## 3. Prepare Topics and Application Configuration

Assume a Kafka broker is already running at `localhost:9092` and the Spring Boot project includes `spring-kafka` and Jackson dependencies. The example uses JSON string payloads to focus on retry and DLT mechanics.

### 3.1. Configure `application.yml`

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: orders-processor
      auto-offset-reset: earliest
      enable-auto-commit: false
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true

app:
  kafka:
    topics:
      orders: orders.events
      dlt: orders.events.DLT
```

`enable-auto-commit: false` lets the listener container manage offset commits based on processing outcomes. The producer uses `acks: all` and idempotence to improve send reliability when configured properly. This does not guarantee end-to-end exactly-once semantics for the whole business workflow: databases or external side effects outside Kafka still need their own safeguards.

### 3.2. Create the Topics

The DLT topic is routed by the source record's partition. Therefore, the DLT must have at least as many partitions as the source topic. For example, create both topics with three partitions:

```java
@Configuration
public class OrdersTopicConfiguration {

    @Bean
    public NewTopic ordersTopic() {
        return TopicBuilder.name("orders.events")
            .partitions(3)
            .replicas(1)
            .build();
    }

    @Bean
    public NewTopic ordersDltTopic() {
        return TopicBuilder.name("orders.events.DLT")
            .partitions(3)
            .replicas(1)
            .build();
    }
}
```

A replication factor of 1 is only suitable for a single-broker learning environment. In production, choose replication factor, `min.insync.replicas`, and `acks` according to the cluster's durability requirements. The DLT also needs protection, monitoring, ACLs, and appropriate retention because it may contain failed data requiring investigation.

If a topic already exists, `KafkaAdmin` can increase the partition count when `NewTopic` declares more partitions than currently exist; Kafka does not support reducing partitions. Check the actual configuration with topic admin tools before running the lab, and do not increase partitions arbitrarily because doing so can alter key-to-partition mappings.

## 4. Write the Event Model and Business Processor

A minimal order event includes order ID, customer ID, and amount:

```java
public record OrderEvent(
    String orderId,
    String customerId,
    long amount
) {}
```

Create two exception types to classify errors:

```java
public class TemporaryOrderException extends RuntimeException {
    public TemporaryOrderException(String message) {
        super(message);
    }
}

public class InvalidOrderException extends RuntimeException {
    public InvalidOrderException(String message) {
        super(message);
    }

    public InvalidOrderException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

In the lab, the processor simulates cases based on the `orderId` prefix:

- `normal-`: succeeds immediately.
- `retry-`: fails on the first two attempts, then succeeds on the third delivery.
- `fail-`: always throws a transient error to test DLT routing after exhausting retries.
- `invalid-`: non-retryable data error that goes straight to the DLT.

```java
@Service
public class OrderProcessor {
    private final Map<String, AtomicInteger> attempts = new ConcurrentHashMap<>();

    public void process(OrderEvent event) {
        String orderId = event.orderId();

        if (orderId.startsWith("invalid-")) {
            throw new InvalidOrderException("Invalid order: " + orderId);
        }

        if (orderId.startsWith("fail-")) {
            throw new TemporaryOrderException("Dependency failing for " + orderId);
        }

        if (orderId.startsWith("retry-")) {
            int attempt = attempts
                .computeIfAbsent(orderId, key -> new AtomicInteger())
                .incrementAndGet();

            if (attempt <= 2) {
                throw new TemporaryOrderException(
                    "Transient error on delivery attempt " + attempt
                );
            }
        }

        System.out.printf("Processed orderId=%s amount=%d%n",
            event.orderId(), event.amount());
    }
}
```

`attempts` is only an in-memory counter to simulate a dependency failing twice. If the application restarts, the counter is lost; do not use this technique to control retries in production. In real systems, failures should arise from actual dependency responses or observable business conditions.

## 5. Create the Listener and Error Handler

### 5.1. Listener Receiving Events

The listener reads the JSON string, deserializes it into `OrderEvent`, and calls the processor. Malformed JSON is wrapped in `InvalidOrderException` so an unparseable payload is not retried repeatedly.

```java
@Component
public class OrderEventListener {
    private final ObjectMapper objectMapper;
    private final OrderProcessor processor;

    public OrderEventListener(ObjectMapper objectMapper, OrderProcessor processor) {
        this.objectMapper = objectMapper;
        this.processor = processor;
    }

    @KafkaListener(
        topics = "${app.kafka.topics.orders}",
        containerFactory = "ordersKafkaListenerContainerFactory"
    )
    public void consume(String payload) {
        final OrderEvent event;
        try {
            event = objectMapper.readValue(payload, OrderEvent.class);
        } catch (JsonProcessingException ex) {
            throw new InvalidOrderException("Invalid JSON payload", ex);
        }

        processor.process(event);
    }
}
```

Do not catch all exceptions and merely log them inside the listener. If the listener swallows exceptions and returns normally, the container treats the record as successfully processed and may commit its offset; the error handler will have no opportunity to retry or send the record to the DLT.

### 5.2. Configure Retry and DLT

`DefaultErrorHandler` accepts a recoverer and a backoff policy. `FixedBackOff(1000L, 2L)` means waiting one second between attempts and allowing two retries after the initial delivery. Thus, a transiently failing record gets up to three deliveries to the listener in this processing cycle.

```java
@Configuration
public class OrdersKafkaConfiguration {

    @Bean
    public DefaultErrorHandler ordersErrorHandler(
            KafkaTemplate<Object, Object> kafkaTemplate,
            @Value("${app.kafka.topics.dlt}") String dltTopic) {

        DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(
                kafkaTemplate,
                (record, exception) -> new TopicPartition(
                    dltTopic,
                    record.partition()
                )
            );

        DefaultErrorHandler errorHandler = new DefaultErrorHandler(
            recoverer,
            new FixedBackOff(1_000L, 2L)
        );

        errorHandler.addNotRetryableExceptions(InvalidOrderException.class);
        return errorHandler;
    }

    @Bean
    public ConcurrentKafkaListenerContainerFactory<Object, Object>
            ordersKafkaListenerContainerFactory(
                ConsumerFactory<Object, Object> consumerFactory,
                DefaultErrorHandler ordersErrorHandler) {

        ConcurrentKafkaListenerContainerFactory<Object, Object> factory =
            new ConcurrentKafkaListenerContainerFactory<>();
        factory.setConsumerFactory(consumerFactory);
        factory.setCommonErrorHandler(ordersErrorHandler);
        factory.getContainerProperties()
            .setAckMode(ContainerProperties.AckMode.RECORD);
        return factory;
    }
}
```

Spring Boot can auto-configure `KafkaTemplate` and `ConsumerFactory` from configuration properties. Ensure the template's producer factory uses serializers compatible with the data and headers sent to the DLT. This example uses string keys and values. If an application handles multiple payload types, configure serializers for both source records and DLT records, or use a template supporting those types.

The resolver routes `orders.events` to `orders.events.DLT` while preserving the source record's partition number. This keeps the DLT aligned with the source partitioning for easier investigation. If you pick a fixed partition or another routing strategy, evaluate load and ordering requirements separately.

`InvalidOrderException` is marked non-retryable so it goes straight to the recoverer. Other exceptions in the example are retried according to the backoff; classify exceptions carefully in real applications. Never retry authentication failures, malformed data, or programming bugs indefinitely. Conversely, do not classify transient database timeouts as non-retryable.

In production, configure the recoverer so DLT publish failures are detected and the source record is not committed as if recovery had succeeded. Spring Kafka provides APIs to inspect DLT send results; check the exact names and behavior against your project's Spring Kafka version. Set up metrics/alerts for DLT publish failures and verify write permissions on the DLT topic.

## 6. Run the Processing Flow

Start the broker and the Spring Boot application, and confirm both `orders.events` and `orders.events.DLT` exist with three partitions.

### 6.1. Send Test Records

Use the console producer to send keys and JSON payloads to the main topic:

```bash
kafka-console-producer.sh --bootstrap-server localhost:9092 --topic orders.events --property parse.key=true --property key.separator=:
```

Enter each of the following lines in the console producer:

```text
normal-001:{"orderId":"normal-001","customerId":"customer-1","amount":120000}
retry-001:{"orderId":"retry-001","customerId":"customer-2","amount":250000}
fail-001:{"orderId":"fail-001","customerId":"customer-3","amount":310000}
invalid-001:{"orderId":"invalid-001","customerId":"customer-4","amount":90000}
```

Expected results:

| Key | Behavior | Outcome |
|---|---|---|
| `normal-001` | Listener succeeds on first attempt | Does not enter DLT |
| `retry-001` | First two attempts throw errors, third succeeds | Does not enter DLT; logs show successful processing |
| `fail-001` | All three deliveries fail transiently | After two retries, record is sent to DLT |
| `invalid-001` | Throws `InvalidOrderException` | Not retried; sent immediately to DLT |

With `FixedBackOff(1000L, 2L)`, the two retries are separated by one second. Actual elapsed time also depends on processing duration, poll scheduling, and DLT publishing.

### 6.2. Read the DLT and Inspect Metadata

Use a new consumer group to inspect records in the DLT:

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic orders.events.DLT --from-beginning --property print.key=true --property print.headers=true
```

Inspect the key, payload, and headers added by Spring Kafka. DLT records typically carry information about the source topic, partition, and offset along with the exception class and error message. These headers answer where the record came from and why it was recovered.

Compare these findings with listener logs and consumer group status. The DLT is not a place to erase errors from the system: it is an investigation and recovery queue. Establish ownership, handling SLAs, and retention policies for records sitting in the DLT.

## 7. Replay Records After Fixing the Root Cause

Replay means resending a record from the DLT after the underlying error cause has been resolved. For instance, `fail-001` landed in the DLT because a dependency was unavailable. Once the dependency recovers or code is fixed, an operator selects the exact record and replays it into `orders.events`.

### 7.1. Manual Replay in the Lab

First, verify the underlying error has been fixed. If `fail-` still unconditionally throws an exception in the processor, update the simulation or deploy fixed code before replaying. Then resend the selected payload to the main topic, preserving the key:

```bash
kafka-console-producer.sh --bootstrap-server localhost:9092 --topic orders.events --property parse.key=true --property key.separator=:
```

Example re-entry:

```text
fail-001:{"orderId":"fail-001","customerId":"customer-3","amount":310000}
```

The console producer is convenient for labs but does not automatically preserve all DLT headers and metadata. It also re-evaluates the partition using the target topic's key and partitioner. In production, do not rely on copy/paste as a formal replay procedure.

### 7.2. Controlled Replay with Java

A production replay tool should let operators select specific records, preview payloads and source metadata, confirm the root cause is fixed, and send the record to the target topic. The example publisher method below preserves the key, copies only allowlisted business headers, and adds replay tracking headers:

```java
@Service
public class DltReplayPublisher {
    private final KafkaTemplate<Object, Object> kafkaTemplate;

    public DltReplayPublisher(KafkaTemplate<Object, Object> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void replay(ConsumerRecord<String, String> dltRecord)
            throws InterruptedException, ExecutionException, TimeoutException {

        ProducerRecord<Object, Object> replayRecord = new ProducerRecord<>(
            "orders.events",
            dltRecord.key(),
            dltRecord.value()
        );

        Header correlationId = dltRecord.headers().lastHeader("correlation-id");
        if (correlationId != null) {
            replayRecord.headers().add(new RecordHeader(
                "correlation-id", correlationId.value()));
        }

        replayRecord.headers().add(new RecordHeader(
            "x-replay-id",
            UUID.randomUUID().toString().getBytes(StandardCharsets.UTF_8)
        ));
        replayRecord.headers().add(new RecordHeader(
            "x-replayed-from",
            dltRecord.topic().getBytes(StandardCharsets.UTF_8)
        ));

        // Consider the publish complete only after broker acknowledgement.
        kafkaTemplate.send(replayRecord).get(10, TimeUnit.SECONDS);
    }
}
```

This is a publisher invoked by an administrative workflow for selected records, not an automated listener blindly replaying the entire DLT. When building a complete workflow, log who approved it, the source DLT topic/partition/offset, the replay ID, timestamp, target topic, and send outcome. If the tool reads the DLT via a consumer with manual acknowledgment, acknowledge the DLT offset only after the target publish is confirmed. If the process stops after publishing but before acknowledging, the record may be replayed again; the target consumer still requires idempotency.

Do not blindly copy all error headers onto the new event. Maintain an allowlist of business headers such as correlation ID and trace context. Exception headers can be large, leak internal details, or accumulate across multiple replays. Keep necessary DLT metadata in a separate audit record.

### 7.3. Safety Preconditions Before Replay

- The root cause has been identified and fixed; otherwise, the record will return to the DLT.
- The payload has been validated against schema and business rules. If data required correction, keep an audit trail of the original and corrected values per audit policy.
- Replays carry a distinct ID or marker to distinguish the original emission from the replay.
- The target consumer can prevent duplicate processing using an appropriate event ID or idempotency key.
- Ordering has been evaluated. Replaying an older event after newer events may regress business state or apply updates out of order.
- Operators select the right target topic and record subset; do not replay the entire DLT simply because one bug was fixed.

If events require ordering by `orderId`, preserve the key and verify the partitioning strategy has not changed. Even with the same key, a replayed record is written at a new offset after existing records in that partition. Kafka cannot insert a record back at its old offset. If the business cannot tolerate older events arriving late, consumer-side version/sequence checks or a dedicated state-repair process is required.

## 8. Blocking Retry vs. Non-Blocking Retry

The main lab uses `DefaultErrorHandler` with backoff inside the listener container. This is blocking retry: a failing record can stall partition progress during the retry period. This approach is easy to reason about when retry counts are low and backoff intervals are short.

Spring Kafka also supports non-blocking retry via `@RetryableTopic` in compatible versions. This moves failing records to scheduled retry topics per backoff tier, allowing the main topic consumer to keep processing other records. A configuration can look like:

```java
@RetryableTopic(
    attempts = "4",
    backoff = @Backoff(delay = 1_000, multiplier = 2.0, maxDelay = 10_000),
    dltTopicSuffix = ".DLT"
)
@KafkaListener(topics = "orders.events", groupId = "orders-processor-retry-topic")
public void consumeWithRetryTopics(String payload) {
    // Parse and process event; throw exception so framework routes to retry topic.
}
```

In this example, `attempts = "4"` includes the initial processing attempt; the number of retries is three. Specific retry topic names are generated by Spring Kafka based on configuration and version. Verify topic creation, retention, partitions, replication, and ACLs across the entire retry/DLT topology.

Non-blocking retry alters observed ordering: a record routed to a retry topic may finish after later records on the main topic. Choose it only when business logic tolerates out-of-order processing or already has separate versioning/ordering controls. Do not arbitrarily combine both retry mechanisms on the same listener; pick one clear retry strategy and test it thoroughly against your Spring Kafka version.

## 9. Monitoring and Troubleshooting

A minimal dashboard should include the following metrics:

| Category | Metrics to monitor | Signals to investigate |
|---|---|---|
| Main topic | Incoming records, bytes in, partition count | Sudden traffic spikes or key skew |
| Consumer | Lag per partition, records consumed, processing duration | Continuously rising lag or a stalled partition |
| Retry | Redelivery count, total retry duration, exceptions by type | One exception repeating across many records |
| DLT | New records count, age of oldest record, bytes retained | DLT growing with no one handling it |
| Replay | Selected records count, publish success/failure, duplicates | Repeated replays or failures returning to DLT |

Common scenarios:

| Symptom | Possible cause | How to check |
|---|---|---|
| Records are not retried | Listener catches and swallows exceptions; exception is marked non-retryable | Inspect listener and error handler exception classification |
| Records retry too many times | Misconfigured backoff/retry count or unclassified exception | Count actual deliveries and check `FixedBackOff` |
| DLT has no records | Retries not exhausted, recoverer not invoked, or DLT publish failed | Inspect error handler logs, write permissions, and DLT send result |
| DLT publish fails | DLT topic has fewer partitions, wrong serializer, ACL, or broker error | Check topic metadata, producer errors, and ACLs |
| One partition has high lag | Poison record blocking retries or key skew | Check partition with failing record and processing duration |
| Replayed record returns to DLT | Root cause not fixed or payload still invalid | Compare new exception against old DLT metadata |
| Replay causes duplicate processing | Missing idempotency or publish succeeded before source ack completed | Cross-check event ID, replay ID, and offset |

Never increase retry counts merely to hide DLT growth. Prolonging retries on an unrecoverable error increases latency and can stall a partition. Set bounds, classify errors, inspect root causes, and route records needing investigation to the DLT.

## 10. Extended Exercises

1. Change `FixedBackOff` to 500 ms and four retries. Measure the elapsed time from initial delivery until DLT arrival.
2. Add `TemporaryOrderException` to the non-retryable list, resend `fail-002`, and compare delivery counts.
3. Trigger a genuine deserialization error with malformed JSON. Compare exceptions raised at the deserializer layer versus inside the listener. When deserializing directly into objects, configure `ErrorHandlingDeserializer` so the error handler can process deserialization errors according to the application's model.
4. Create a source topic with six partitions and a DLT with fewer than six partitions. Observe the DLT routing failure, then fix the topic configuration to match.
5. Shut down the application mid-retry, restart it, and observe offsets/records being redelivered. Explain why business handlers must be idempotent.
6. Send multiple events with the same `orderId` and then replay an older event. Propose how to enforce version or sequence checks to protect aggregate state.
7. Build a replay tool with header allowlisting, operator confirmation, and audit logging; permit replays only by selected DLT partition/offset or event ID.

## 11. Completion Criteria

- `normal-001` is processed once and does not appear in the DLT.
- `retry-001` is redelivered per backoff and succeeds on the third attempt.
- `fail-001` is delivered three times total under the lab config and then appears in the DLT.
- `invalid-001` is routed to the DLT without retries.
- DLT records retain the key, payload, and source metadata required for investigation.
- After fixing the root cause, a selected record is successfully replayed to the main topic.
- The learner explains duplicate possibilities, ordering impact, and why deduplication is mandatory.
- Dashboards/logs display retries, consumer lag, DLT, and replay outcomes.

A well-designed retry pipeline is bounded and explainable: transient errors are retried within a defined window, unprocessable errors are isolated in the DLT, and replays occur only after root causes are resolved. Combining these rules with idempotency, ordering controls, and full observability enables a Spring Kafka consumer to recover safely without turning one bad record into a prolonged bottleneck for the entire event stream.
