## Objectives

In a Kafka consumer, some records cannot be processed successfully even after the listener retries multiple times. Simply logging and skipping loses visibility into failed events; letting the consumer stall forever on that record blocks subsequent events on the same partition. A dead-letter topic (DLT) provides a dedicated place to isolate records that exceed the retry policy so operations teams can investigate and decide how to reprocess them.

Spring Kafka provides **DeadLetterPublishingRecoverer** to publish failed records to a DLT. It is commonly paired with **DefaultErrorHandler** in non-transactional consumers. This lesson explains how the two components work together, how to name and partition DLTs, how to configure retries, and how to monitor and replay failed records.

## 1. Error-Handling Flow and the Role of the Recoverer

A typical record-listener processing flow follows these steps:

1. The consumer polls a record from the source topic, such as **orders**.
2. The listener runs business logic to validate or process the event.
3. If the listener throws an exception, **DefaultErrorHandler** applies the configured retry policy.
4. Once retries are exhausted, the error handler invokes the recoverer.
5. **DeadLetterPublishingRecoverer** creates the target record and sends it via **KafkaTemplate** to the DLT.
6. When recovery is considered successful, the container continues processing according to the configured offset and commit policy.

**DefaultErrorHandler** decides **when** to stop retrying and hand off to recovery. **DeadLetterPublishingRecoverer** decides **where and how** to send the failed record. Separating these two responsibilities lets you adjust retry policies without rewriting DLT routing logic.

Under the common default configuration, the DLT name is formed by appending the **.DLT** suffix to the source topic name while keeping the record's partition number. For instance, a record from **orders**, partition 2 is routed to **orders.DLT**, partition 2. Therefore, if keeping default routing, the DLT needs at least as many partitions as the source topic.

A DLT does not automatically fix data or re-run business logic. It stores the record along with metadata for investigation. Fixing data, replaying, or routing the record to another flow is a separate operational decision.

## 2. Configuring DeadLetterPublishingRecoverer

The recoverer requires a **KafkaTemplate** with serializers compatible with the data the consumer receives. The example below uses string keys and values; in applications using JSON or Avro, configure the corresponding producer factory and serializers.

~~~java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;

@Configuration
public class DeadLetterConfig {

    @Bean
    DeadLetterPublishingRecoverer deadLetterPublishingRecoverer(
            KafkaTemplate<String, String> kafkaTemplate) {

        return new DeadLetterPublishingRecoverer(
                kafkaTemplate,
                (record, exception) -> new TopicPartition(
                        record.topic() + ".DLT",
                        record.partition()));
    }
}
~~~

The constructor accepts a destination resolver function taking the original record and the exception that caused the failure, returning the target **TopicPartition**. The snippet explicitly shows the source topic plus **.DLT** rule while preserving the original partition. If custom routing is not needed, use the constructor taking only **KafkaTemplate** to apply Spring Kafka's default rules.

You can route by error type or business topic:

~~~java
DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
                kafkaTemplate,
                (record, exception) -> {
                    String destination = exception instanceof InvalidOrderException
                            ? "orders.invalid.DLT"
                            : record.topic() + ".DLT";

                    return new TopicPartition(destination, record.partition());
                });
~~~

When using multiple DLTs, enforce consistent naming conventions and ensure target topics are created beforehand. If you want Kafka to choose the partition automatically, you can specify a negative partition in **TopicPartition** per behavior supported by your Spring Kafka version; test actual distribution before relying on it. When preserving relative ordering by source partition, retain the source partition and ensure the DLT has matching partitions.

The recoverer also adds headers describing the origin and exception. Common headers include original topic, partition, offset, and exception details such as class name, message, and stack trace. DLT consumers can use them to trace back to the source record and understand why it failed. Never place secrets, tokens, or sensitive personal data into exception messages or logs.

## 3. Combining with DefaultErrorHandler

In non-transactional record listeners, **DefaultErrorHandler** is where retries and the recoverer are configured. The example below runs the initial delivery, then retries up to two times with a one-second interval. Invalid data errors are classified as non-retryable, so they route to the DLT immediately after the first failed attempt.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;
import org.apache.kafka.common.TopicPartition;

@Configuration
public class KafkaErrorHandlerConfig {

    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            KafkaTemplate<String, String> kafkaTemplate) {

        DeadLetterPublishingRecoverer recoverer =
                new DeadLetterPublishingRecoverer(
                        kafkaTemplate,
                        (record, exception) -> new TopicPartition(
                                record.topic() + ".DLT",
                                record.partition()));

        // Allow the error handler to detect DLT send failures via the send result.
        recoverer.setFailIfSendResultIsError(true);

        // Two retries after the initial attempt, spaced 1 second apart.
        DefaultErrorHandler handler =
                new DefaultErrorHandler(recoverer, new FixedBackOff(1_000L, 2L));

        handler.addNotRetryableExceptions(InvalidOrderException.class);
        return handler;
    }
}
~~~

To apply the handler to listener containers, attach it to the **ConcurrentKafkaListenerContainerFactory** used by the application:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.listener.DefaultErrorHandler;

@Bean
ConcurrentKafkaListenerContainerFactory<String, String> kafkaListenerContainerFactory(
        ConsumerFactory<String, String> consumerFactory,
        DefaultErrorHandler kafkaErrorHandler) {

    var factory = new ConcurrentKafkaListenerContainerFactory<String, String>();
    factory.setConsumerFactory(consumerFactory);
    factory.setCommonErrorHandler(kafkaErrorHandler);
    return factory;
}
~~~

When using Spring Boot, ensure listeners actually use this factory; configure the default factory or specify the factory name on **@KafkaListener**. When creating a custom factory, retain any other required settings such as concurrency, ack mode, record interceptors, and consumer properties.

The listener can continue throwing exceptions when business logic fails:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @KafkaListener(
            topics = "orders",
            groupId = "order-service",
            containerFactory = "kafkaListenerContainerFactory")
    public void consume(ConsumerRecord<String, String> record) {
        validateAndProcess(record.value());
    }

    private void validateAndProcess(String payload) {
        if (payload == null || payload.isBlank()) {
            throw new InvalidOrderException("Order payload is empty");
        }

        // Invoke order-processing business logic here.
    }
}
~~~

This example assumes **InvalidOrderException** is an application-defined exception. In real projects, classify exceptions by recoverability:

| Error Category | Example | Typical Handling |
|---|---|---|
| Transient | Dependency timeout, brief connection failure | Bounded retries with backoff |
| Invalid data | Missing required field, malformed format | No retry or minimal retries, then route to DLT |
| Configuration or permission error | Wrong ACL, incompatible serializer | Alert and fix configuration; repeated retries rarely help |
| Business error needing intervention | Order status forbids transition | Route to DLT or manual workflow per business rules |

Never retry indefinitely. An unrecoverable error holds the consumer at the same record and delays subsequent records on that partition. Conversely, retrying too briefly on transient dependency errors can push valid records into the DLT prematurely. Choose retry counts and intervals based on dependency characteristics, allowable processing time, and latency requirements.

**setFailIfSendResultIsError(true)** instructs the recoverer to raise an error if DLT publishing fails. This prevents treating a failed DLT publish as completed recovery. Verify send-result timeouts and handling APIs on your project's Spring Kafka version, as options can vary across versions.

## 4. Creating and Configuring Dead-Letter Topics

A DLT is a normal Kafka topic and must be provisioned and operated like any other topic. You can declare it via **KafkaAdmin**/**NewTopic** in the application or manage it through infrastructure tooling:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.config.TopicBuilder;

@Bean
NewTopic ordersDeadLetterTopic() {
    return TopicBuilder.name("orders.DLT")
            .partitions(6)
            .replicas(3)
            .build();
}
~~~

Partition counts and replication factors in this example are illustrative. If the recoverer preserves source partitions, the DLT must have partitions matching every source partition that could produce errors. Replication factor must align with the broker count and the cluster's durability policy. In production environments, create topics through a unified infrastructure provisioning process instead of relying on auto-create topics.

When designing a DLT, define:

- **Retention:** keep records long enough for investigation and remediation, yet bounded to prevent unbounded storage growth. Size **retention.ms** and **retention.bytes** based on error rate, record size, and incident response times.
- **Replication and partitioning:** pick replication factor, **min.insync.replicas**, and partition count matching availability goals. Check matching producer **acks** settings.
- **Access control:** business consumers usually only need read permission on the source topic; grant DLT read permissions only to operational services or replay tooling. The recoverer's producer needs write permission to the DLT.
- **Encryption and sensitive data:** apply the same data-protection policies as the source topic. DLTs can hold unprocessed payloads and exception details.
- **Replay procedure:** define who may replay, which topic to replay into, rate limits, and how duplicate processing is prevented.

Do not enable log compaction by default on every DLT. DLTs normally retain every failure occurrence for investigation; compaction can discard older records sharing the same key and lose necessary history. Enable compaction only after analyzing the data model and retention requirements.

## 5. Reading DLTs, Investigating, and Replaying

A monitoring consumer on the DLT can log metadata for alerting or forward records to an operations dashboard. Example:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.KafkaHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class DeadLetterListener {

    @KafkaListener(topics = "orders.DLT", groupId = "orders-dlt-inspector")
    public void inspect(
            ConsumerRecord<String, String> record,
            @Header(KafkaHeaders.DLT_EXCEPTION_MESSAGE) String errorMessage) {

        // Capture source topic/partition/offset and correlation ID.
        // Forward details to the investigation workflow; do not auto-replay here.
        System.out.printf(
                "DLT record key=%s, source=%s, dltPartition=%d, dltOffset=%d, error=%s%n",
                record.key(),
                new String(record.headers()
                        .lastHeader(KafkaHeaders.DLT_ORIGINAL_TOPIC).value()),
                record.partition(),
                record.offset(),
                errorMessage);
    }
}
~~~

This snippet illustrates reading headers; in production code, check header presence before accessing values and convert `byte[]` header values using the appropriate charset. Use source partition/offset headers for correlation. **record.partition()** and **record.offset()** in the DLT consumer refer to the record's position in the DLT, not in the source topic.

A DLT handling workflow should follow clear steps:

1. Identify the root cause from exception headers, payload, and correlation-ID logs.
2. Categorize the error as data, dependency, configuration, or business logic.
3. Remediate the root cause; if data must be patched, do so through an audited workflow.
4. Choose the resolution: replay to the source topic, send to a dedicated recovery topic, or process manually.
5. Audit who replayed, when, how many records, and from which DLT.

Replaying can execute business logic a second time. Consumers should therefore be idempotent—for instance, storing processed event IDs, using unique constraints, or checking business state before writing. When replaying back to the source topic, consider ordering: an older event replayed after newer ones can regress state if business logic does not enforce version or sequence checks.

Never automatically read from the DLT and blindly republish straight back to the source topic in an unbounded loop. When the root cause remains unfixed, this creates an infinite error loop, adds load, and obscures investigation. For bulk replays, rate-limit, batch, support dry runs, and record per-batch outcomes.

## 6. Partitions, Ordering, and Consumer Group Impact

Kafka guarantees ordering only within a partition. While a failing record is retried, the consumer may wait to reprocess that record before advancing on the partition. This preserves per-partition processing order but reduces throughput if one record repeatedly fails.

Once a record moves to the DLT, the source consumer can proceed to subsequent records after recovery succeeds. Consequently, an older event sits in the DLT while newer events are processed. If business rules demand strict ordering, plan replays per partition and offset, or design business logic around sequence/version checks to reject stale updates.

Keeping the original partition when routing to the DLT makes tracing and per-partition replay easier, though it does not automatically preserve business order upon replay. If routing to another partition or letting the broker distribute records, preserve original partition and offset in headers to retain traceability.

For batch listeners, handling differs from record listeners: the error handler needs to know which record in the batch failed. **BatchListenerFailedException** can pinpoint the failing index; if the failing record is not identified, the whole batch may be retried or reprocessed depending on configuration. Design and test batch listeners explicitly rather than copying record-listener settings unchanged.

## 7. Kafka Transactions

The **DefaultErrorHandler** examples above fit non-transactional listener flows. When the container uses Kafka transactions, exceptions normally roll back the active transaction. Retries and recovery must then align with Spring Kafka's transactional flow, typically pairing **DefaultAfterRollbackProcessor** with **DeadLetterPublishingRecoverer**.

In this model, DLT publishing and committing the recovered offset must occur within the proper transaction. If DLT publishing fails, the source offset must not be treated as successfully recovered. Use a transactional **KafkaTemplate** and configure **commitRecovered**/template per the exact Spring Kafka version's guidance, then test broker failures between DLT publish and offset commit. Do not mix transactional and non-transactional configurations without defining exact transaction boundaries.

## 8. Testing and Monitoring

Integration tests should verify both business outcomes and Kafka state:

- Send a valid record and verify the listener processes it without sending anything to the DLT.
- Send a record causing a transient error; verify listener attempt counts and retry intervals match configuration.
- Send a non-retryable record; verify it routes to the DLT after the first attempt.
- Verify the DLT record's key, value, source headers, target topic, and target partition.
- Force DLT publishing to fail (e.g., missing write ACL or missing topic) and verify the failure surfaces rather than reporting false recovery success.
- Replay a remediated record and confirm idempotent business logic prevents duplicate side effects.

You can use Embedded Kafka in Spring Kafka tests or Kafka Testcontainers to test against a real broker. For retry tests, use short controlled backoffs and avoid long waits that create flaky tests.

In production, monitor at minimum:

| Signal | What to Detect |
|---|---|
| DLT record count and growth rate | New or surging failures |
| Retry and recovery rate | Flaky dependencies or bad incoming data |
| DLT publish failures | Missing topics, ACLs, quotas, serializer bugs, or broker unavailability |
| Source topic consumer lag | Prolonged retries or consumers falling behind |
| Age of oldest record in DLT | Stale backlog awaiting investigation |
| DLT storage size and retention | Risk of exhausting storage or losing records before remediation |

Set alert thresholds against system baselines. Occasional DLT records may be expected in some workflows, whereas high growth rates or aging backlogs typically require operator action. Logs should capture event ID, source topic, partition, offset, and correlation ID; avoid logging full payloads if they contain sensitive data.

## 9. Common Mistakes

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No records appear in DLT | Recoverer not attached to listener container, listener uses another factory, or retries not exhausted | Check effective factory, error handler logs, and retry policy |
| DLT publish fails with Invalid partition | DLT has fewer partitions than the preserved source partition | Increase DLT partitions or intentionally customize the resolver |
| DLT publish rejected | Missing write ACL, topic does not exist, or cluster error | Check producer logs, permissions, and topic state |
| Record repeats endlessly on source topic | Exception keeps retrying, or DLT publish fails | Check root exception and recoverer send result |
| DLT spikes even after dependency recovers | Retry policy too short, exception classified non-retryable, or bulk bad data | Check exception classification and occurrence timestamps |
| Replay corrupts business state | Duplicate processing or older event arrives after newer events | Verify idempotency, event IDs, and sequence/version checks |

When upgrading Spring Kafka, check API changes in error handlers, send-result handling, DLT headers, and transaction settings. Documentation for the exact version in use is authoritative for available properties and constructors.

## 10. Implementation Principles

A reliable DLT setup requires bounded retries, sound exception classification, pre-provisioned target topics, explicit read/write permissions, and alerts when records accumulate. The recoverer must surface publish errors so source offsets are never marked processed when records have not been safely persisted to the DLT.

Treat the DLT as part of event operations: every record must be traceable to its origin, have an owner or process responsible for investigation, define retention policies, and follow a controlled replay workflow. Combined with idempotent consumers and clear ordering rules, **DeadLetterPublishingRecoverer** enables Kafka systems to isolate failures while retaining data recoverability.
