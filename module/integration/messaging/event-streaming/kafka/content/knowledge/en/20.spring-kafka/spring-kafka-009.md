# CommonErrorHandler, DefaultErrorHandler, and Record Recoverers

In Spring Kafka, the listener container manages the poll loop, invokes listener methods, commits offsets, and coordinates with the consumer group. When a listener throws an exception, the container delegates the error to an error handler to decide whether to retry, skip, recover, or route the record to a dead-letter topic (DLT).

Since Spring Kafka 2.8, `CommonErrorHandler` is the unified error-handling contract for both record listeners and batch listeners. `DefaultErrorHandler` is the standard implementation, providing BackOff-based retries, exception classification, seeking or retaining records for redelivery, and invoking a recoverer once retries are exhausted.

To choose the right handling strategy, you must understand where the error handler sits in the container lifecycle, when offsets are committed, and under what policy recovery is considered successful.

## 1. Where Does the Error Handler Sit in the Listener Container?

With `@KafkaListener`, the application does not call `poll()` directly. Spring Kafka creates a listener container that owns the `KafkaConsumer` and invokes the listener on the consumer thread.

~~~mermaid
flowchart TD
    A["Listener container poll()"] --> B["Invoke @KafkaListener"]
    B --> C{"Listener succeeded?"}
    C -->|Yes| D["Ack / commit per AckMode"]
    C -->|No| E["CommonErrorHandler"]
    E --> F{"Retries remaining?"}
    F -->|Yes| G["BackOff"]
    G --> H["Seek or retain record"]
    H --> A
    F -->|No| I["Recoverer"]
    I --> J{"Recovery succeeded?"}
    J -->|Yes| K["Commit offset per config"]
    J -->|No| L["Recovery failure / re-retry"]
~~~

The container executes Kafka operations such as poll, seek, pause, resume, and commit. The error handler supplies the error-handling decision; with `DefaultErrorHandler`, the framework coordinates retries and record recovery as configured.

This frees the application from writing poll loops or calling seek in each listener. The listener simply runs business logic and throws an exception when it cannot complete.

## 2. What Is CommonErrorHandler?

`CommonErrorHandler` is the interface standardizing how Spring Kafka handles exceptions raised inside listener containers. It replaced older abstractions that separated record error handlers and batch error handlers.

Key capabilities include:

- Handling errors from record listeners.
- Handling errors from batch listeners.
- Handling exceptions raised during polling or container operation not tied to a single specific record.
- Deciding whether the container needs to seek offsets back.
- Indicating whether a recovered record's offset should be committed after the handler finishes.

Applications typically do not need to implement this interface themselves. Use `DefaultErrorHandler` when standard retry/backoff/recoverer behavior meets requirements; only write a custom handler for specialized business rules or orchestration.

### 2.1. Configuring the Handler on the Listener Container Factory

~~~java
@Configuration
public class KafkaListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String>
    kafkaListenerContainerFactory(
            ConsumerFactory<String, String> consumerFactory,
            CommonErrorHandler commonErrorHandler) {

        var factory =
            new ConcurrentKafkaListenerContainerFactory<String, String>();

        factory.setConsumerFactory(consumerFactory);
        factory.setCommonErrorHandler(commonErrorHandler);

        return factory;
    }
}
~~~

`setCommonErrorHandler()` attaches the handler to containers created by the factory. If the application has multiple factories, configure the exact factory used by your listeners; listeners can select a factory via the `containerFactory` attribute.

### 2.2. When Is a Custom CommonErrorHandler Needed?

A custom implementation fits when you need to:

- Classify errors using specialized metadata or business rules.
- Coordinate a recovery workflow outside the default DLT mechanism.
- Integrate with a dedicated incident or quarantine store.
- Apply distinct policies per topic, tenant, or event type.

A custom handler must accurately follow the semantics of `handleOne`, `handleRemaining`, `handleBatch`, `handleOtherException`, `seeksAfterHandling`, and `isAckAfterHandle`. Incorrect behavior can cause infinite redeliveries or advance offsets past unfinished records.

## 3. DefaultErrorHandler and Default Retries

`DefaultErrorHandler` is the standard implementation for record and batch listeners. It combines:

- `BackOff` to govern wait intervals and retry counts.
- Exception classification to determine which errors are retryable.
- Consumer seeks or record retention for redelivery.
- A recoverer to handle records once retries are exhausted.
- `RetryListener` to observe each failure and recovery.

Example creating a handler with two retries spaced one second apart:

~~~java
@Bean
DefaultErrorHandler defaultErrorHandler(
        ConsumerRecordRecoverer recoverer) {

    FixedBackOff backOff = new FixedBackOff(1000L, 2L);

    return new DefaultErrorHandler(recoverer, backOff);
}
~~~

With `FixedBackOff(1000L, 2L)`, the interval is 1,000 ms and the retry count is 2 after the initial delivery. The total number of times the listener can receive the record in a normal retry scenario is 3: the initial attempt plus two retries.

Distinguish total delivery attempts from retry counts. Many configurations express `attempts=3` meaning three total deliveries, whereas `FixedBackOff` takes the number of retries after the first attempt.

### 3.1. Fixed BackOff Configuration

~~~java
FixedBackOff backOff = new FixedBackOff(
    2000L, // interval: 2 seconds
    3L     // number of retries after initial delivery
);
~~~

This is predictable and fits when downstream recovery times are relatively consistent.

### 3.2. Exponential Backoff

When outages may last longer, exponential backoff reduces load on downstream systems:

~~~java
ExponentialBackOff backOff = new ExponentialBackOff(
    500L,  // initial interval
    2.0    // multiplier
);

backOff.setMaxInterval(5000L);
backOff.setMaxElapsedTime(20000L);

DefaultErrorHandler handler =
    new DefaultErrorHandler(recoverer, backOff);
~~~

These values are illustrative. Check the `BackOff` API in the Spring Framework version accompanying your Spring Kafka release. In systems with many consumers, consider jitter at the retry layer if your BackOff policy or orchestration allows it to avoid synchronized retry bursts against downstream services.

Do not configure retry durations exceeding what the listener container can tolerate without considering poll progress and pausing mechanisms.

## 4. Exception Classification: Which Errors Retry and Which Recover Immediately?

Not all errors resolve when retried. Short timeouts may recover, whereas schema or authorization errors rarely change after a few seconds.

`DefaultErrorHandler` lets you register non-retryable or retryable exceptions:

~~~java
DefaultErrorHandler handler =
    new DefaultErrorHandler(recoverer, new FixedBackOff(1000L, 2L));

handler.addNotRetryableExceptions(
    IllegalArgumentException.class,
    UnsupportedOperationException.class
);

handler.addRetryableExceptions(
    TransientDataAccessException.class,
    SocketTimeoutException.class
);
~~~

Classification examples:

| Error Category | Example | Common Policy |
|---|---|---|
| Transient errors | Socket timeout, connection reset, HTTP 503 | Bounded retries |
| Rate limits | HTTP 429 | Retry per Retry-After or with backoff |
| Data errors | Malformed payload, missing required field | Do not retry indefinitely; recover/DLT |
| Schema errors | Incompatible schema, deserialization failure | Typically recover/DLT and fix the contract |
| Permanent business errors | Order ineligible for transition | Record business outcome or route to DLT |
| Permission/config errors | Authorization failure, wrong endpoint | Stop retrying and fix configuration |

`DefaultErrorHandler` includes a default set of fatal/non-retryable exceptions; the exact list depends on the Spring Kafka version. Consult the documentation for your version and explicitly classify your application's business exceptions.

Do not catch all exceptions in the listener and merely log them. If the listener does not propagate the failure back to the container, the error handler cannot execute retries or recovery per policy.

## 5. Seeking and Redelivering Records After Errors

Once a retry fails, the container must determine which records need to be read again.

For record listeners, `DefaultErrorHandler` uses seek semantics by default to rewind the partition offset of the failing record and subsequent unprocessed records so they are redelivered. Records already processed prior to the failing record normally do not need redelivery.

Example: partition `orders-0` has a polled batch:

| Offset | Result |
|---:|---|
| 100 | Listener succeeded |
| 101 | Listener threw exception |
| 102 | Not yet processed |
| 103 | Not yet processed |

When handling the error on offset 101, the container seeks the partition back to 101 so the next poll redelivers 101, 102, and 103. Offset 100 already finished and does not re-run in standard record listener flow.

### 5.1. seekAfterError

Recent Spring Kafka versions provide the `seekAfterError` option on `DefaultErrorHandler`. The default is `true`, using seeks to redeliver unfinished records.

~~~java
DefaultErrorHandler handler =
    new DefaultErrorHandler(recoverer, new FixedBackOff(1000L, 2L));

handler.setSeekAfterError(false);
~~~

When set to `false`, the framework retains unprocessed records in memory and redelivers them after paused polls instead of seeking the consumer to an earlier offset. The container still polls as managed by the framework to preserve group membership.

Retaining records in memory helps avoid seeks, though you must consider batch size, memory pressure, and retry durations. Verify exact API names and behavior against your Spring Kafka version.

### 5.2. Why Not Seek Manually Inside the Listener?

Do not call `consumer.seek()` directly inside a regular `@KafkaListener` method. The listener does not own the consumer lifecycle and may not be running in a safe context to manipulate offsets.

Let the error handler and container manage seeks and redelivery. If custom recovery is needed, use Spring Kafka-provided APIs or a custom `CommonErrorHandler` with full awareness of container semantics.

## 6. What Is a Recoverer?

A recoverer is invoked once retries are exhausted or when a record is classified as non-retryable. It decides what to do with the unprocessable record.

Options include:

- Logging and flagging for manual intervention.
- Publishing the record to a dead-letter topic.
- Writing payload and error metadata to a quarantine store.
- Invoking a compensating business workflow.
- Transitioning the record to a state awaiting operator action.

If the recoverer returns normally, the error handler considers the record handled under the recovery policy. If the recoverer throws an exception, recovery failed; the record may continue to be redelivered according to handler semantics.

### 6.1. DeadLetterPublishingRecoverer

Spring Kafka provides `DeadLetterPublishingRecoverer` to publish failed records to a DLT.

~~~java
@Bean
DeadLetterPublishingRecoverer deadLetterPublishingRecoverer(
        KafkaTemplate<Object, Object> kafkaTemplate) {

    return new DeadLetterPublishingRecoverer(kafkaTemplate);
}

@Bean
DefaultErrorHandler defaultErrorHandler(
        DeadLetterPublishingRecoverer recoverer) {

    return new DefaultErrorHandler(
        recoverer,
        new FixedBackOff(1000L, 2L)
    );
}
~~~

With the common default destination resolver, records are routed to a topic suffixed with `.DLT` on the partition matching the source partition. Thus, the DLT usually needs to be pre-created with at least as many partitions as the source topic. Behavior can be customized with a destination resolver; verify your application's actual configuration.

~~~text
orders
  ├── orders-0
  ├── orders-1
  └── orders-2

orders.DLT
  ├── orders.DLT-0
  ├── orders.DLT-1
  └── orders.DLT-2
~~~

### 6.2. Headers in the DLT

`DeadLetterPublishingRecoverer` normally adds headers describing the source and exception, such as:

- Original topic.
- Original partition.
- Original offset.
- Exception class/message.
- Stack trace or delivery attempt information depending on configuration and version.

Preserve the event ID and original key for investigation, deduplication, and re-driving. Avoid putting sensitive information into headers or stack traces if logs/DLTs are accessible to multiple teams.

### 6.3. Recovery Failures

Publishing to a DLT can also fail due to broker unavailability, ACLs, or serialization errors. Do not commit the input offset as if the record were safely persisted in the DLT unless the recoverer confirms success.

Check publisher callbacks/futures as supported by the recoverer and monitor recovery failure metrics. If recovery fails, preserve the ability to re-read the record or route it to a durable quarantine mechanism.

## 7. Committing Offsets After Recovery

When a listener succeeds, the container commits offsets according to `AckMode`. When a listener fails and the recoverer succeeds, whether the offset commits depends on container and handler configuration.

`DefaultErrorHandler` has an `ackAfterHandle` property, typically `true` by default. When the handler finishes handling an error normally, the container can commit the recovered record's offset according to the acknowledgment mode.

With `AckMode.MANUAL_IMMEDIATE`, if you want recovered records' offsets committed immediately via manual-immediate mechanics, set `commitRecovered=true` on the handler and ensure the listener/container uses the matching acknowledgment mode.

~~~java
factory.getContainerProperties().setAckMode(
    ContainerProperties.AckMode.MANUAL_IMMEDIATE
);

handler.setCommitRecovered(true);
~~~

Do not enable `commitRecovered` mechanically for every AckMode. Read the semantics of your active mode carefully and verify against your Spring Kafka version.

### 7.1. Common AckModes

| AckMode | General Commit Behavior | When to Consider |
|---|---|---|
| RECORD | Commits after each record listener succeeds | Want per-record checkpoints |
| BATCH | Commits after processing a polled batch | Good throughput; may reprocess part of a batch on errors |
| MANUAL | Listener acks; container commits under manual semantics | Application controls when to ack |
| MANUAL_IMMEDIATE | Commits immediately when acked on consumer thread | Need explicit checkpoint control |

Never commit offsets past records that have neither succeeded nor been durably recovered. If DLT publishing succeeds yet the offset fails to commit due to a crash, the record can be redelivered and sent to the DLT again. DLT consumers should track event IDs to prevent duplicates.

## 8. Batch Listeners and BatchListenerFailedException

Record listeners receive one record at a time. Batch listeners receive a list of records from one poll. Consequently, when one record in a batch fails, the error handler needs to know its position to handle offsets accurately.

In a batch listener, throw `BatchListenerFailedException` to pinpoint the failing record:

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "order-batch-worker"
)
public void processBatch(List<ConsumerRecord<String, String>> records) {

    for (ConsumerRecord<String, String> record : records) {
        try {
            orderService.process(record.value());
        } catch (Exception exception) {
            throw new BatchListenerFailedException(
                "Cannot process order",
                record
            );
        }
    }
}
~~~

When the handler knows the failing record, it can commit progress before that record per acknowledgment semantics and retry the failing record and remainder.

If a batch listener throws a plain exception without identifying the failing record, the handler may have to retry the entire batch. This re-invokes records that already succeeded earlier; handlers must be idempotent.

With batch listeners, parallel application processing must track contiguous offsets per partition. Never commit the highest completed offset if an earlier record is still unfinished.

## 9. Deserialization Errors and ErrorHandlingDeserializer

An error can occur before the listener is even called: the Kafka client fails to deserialize bytes into an object. In that case, the listener never receives a valid payload to throw an exception on.

Spring Kafka provides `ErrorHandlingDeserializer` to catch deserialization errors and pass error details via headers so the container/error handler can process the failing record properly.

~~~properties
spring.kafka.consumer.key-deserializer=org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
spring.kafka.consumer.value-deserializer=org.springframework.kafka.support.serializer.ErrorHandlingDeserializer

spring.kafka.consumer.properties.spring.deserializer.key.delegate.class=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.properties.spring.deserializer.value.delegate.class=org.springframework.kafka.support.serializer.JsonDeserializer
~~~

This is an illustrative configuration; delegate classes and trusted packages must match your application's schema/serializers. Never configure broad trusted packages indiscriminately when deserializing untrusted payloads.

Deserialization exceptions are typically classified as fatal/non-retryable because the exact same byte payload will keep failing without changes. Route the record to a DLT for investigation while preserving raw bytes and source metadata.

## 10. RetryListener for Observing Retries

`RetryListener` lets you emit metrics or logs when a record fails, retries, recovers, or fails recovery.

~~~java
@Bean
DefaultErrorHandler defaultErrorHandler(
        DeadLetterPublishingRecoverer recoverer,
        MeterRegistry meterRegistry) {

    DefaultErrorHandler handler =
        new DefaultErrorHandler(recoverer, new FixedBackOff(1000L, 2L));

    handler.setRetryListeners(new RetryListener() {
        @Override
        public void failedDelivery(
                ConsumerRecord<?, ?> record,
                Exception exception,
                int deliveryAttempt) {

            meterRegistry.counter(
                "kafka.listener.retry",
                "topic", record.topic(),
                "exception", exception.getClass().getSimpleName()
            ).increment();
        }

        @Override
        public void recovered(
                ConsumerRecord<?, ?> record,
                Exception exception) {

            meterRegistry.counter(
                "kafka.listener.recovered",
                "topic", record.topic()
            ).increment();
        }

        @Override
        public void recoveryFailed(
                ConsumerRecord<?, ?> record,
                Exception original,
                Exception failure) {

            meterRegistry.counter(
                "kafka.listener.recovery.failed",
                "topic", record.topic()
            ).increment();
        }
    });

    return handler;
}
~~~

Callback signatures and overloads may vary by Spring Kafka version. Real applications must include appropriate imports and Micrometer configuration.

Metrics should include topic and exception class, but avoid high-cardinality labels like event ID, customer ID, or key. Place those identifiers in controlled logs or traces rather than metric labels.

## 11. Long Retries and ContainerPausingBackOffHandler

Default blocking backoff pauses the consumer thread between retries. With long delays, this can stall poll progress and cause rebalances.

Spring Kafka provides `ContainerPausingBackOffHandler` in supported versions. This handler pauses the container during backoff while the container continues internal polling to maintain group membership.

~~~java
DefaultErrorHandler handler = new DefaultErrorHandler(
    recoverer,
    new FixedBackOff(30000L, 2L),
    new ContainerPausingBackOffHandler()
);
~~~

Exact configuration depends on the version. Container pausing backoff suits cases where delays exceed normal poll intervals. Assess the impact on all partitions in the container and whether other partitions need to keep making progress.

If only one partition has a failing record and other partitions must continue, consider per-partition pausing or retry topics. Do not assume pausing the whole container is equivalent to pausing a single partition.

## 12. Distinguishing Blocking Retry and Non-Blocking Retry

Spring Kafka supports two main retry styles:

| Criterion | Blocking Retry via DefaultErrorHandler | Non-Blocking Retry via Retry Topics |
|---|---|---|
| Failing record | Redelivered within current container loop | Published to a retry topic |
| Main consumer | Waits during retry/backoff | Continues reading subsequent records |
| Ordering | Preserves partition order better because later records wait | Can reorder when later records finish first |
| Long delays | Needs appropriate pause/backoff | Suits multi-tier delays |
| DLT | Recoverer after retries exhaust | Final retry topic or DLT as configured |
| Complexity | Lower | Requires managing retry topics, consumers, and topology |

`@RetryableTopic` is an option for non-blocking retries where appropriate. It does not replace `DefaultErrorHandler` for every error type; consider ordering, transactions, and batch listener support for your Spring Kafka version.

## 13. Transactional Listeners: Using AfterRollbackProcessor

When a listener executes inside a Kafka transaction, exceptions normally roll back the transaction. Post-rollback retry flow is coordinated by `AfterRollbackProcessor`—commonly `DefaultAfterRollbackProcessor`—rather than simply configuring `DefaultErrorHandler` as for a non-transactional listener.

General flow:

1. The container begins a transaction.
2. The listener processes the record and produces transactional outputs.
3. The listener throws an exception.
4. The transaction rolls back.
5. `AfterRollbackProcessor` decides redelivery/backoff/recovery.
6. When recovery completes, offsets are handled per transactional semantics.

If your application uses a transactional container factory, configure recovery via `DefaultAfterRollbackProcessor` and verify how DLT recovery executes. Do not mix non-transactional `DefaultErrorHandler` examples with transactional rollback paths without understanding commit/abort ordering.

## 14. Complete Java Configuration for a Record Listener

Example combining recoverer, error classification, BackOff, and CommonErrorHandler:

~~~java
@Configuration
public class OrdersKafkaConfiguration {

    @Bean
    DeadLetterPublishingRecoverer ordersRecoverer(
            KafkaTemplate<Object, Object> kafkaTemplate) {

        return new DeadLetterPublishingRecoverer(kafkaTemplate);
    }

    @Bean
    CommonErrorHandler ordersErrorHandler(
            DeadLetterPublishingRecoverer ordersRecoverer) {

        FixedBackOff backOff = new FixedBackOff(1000L, 3L);

        DefaultErrorHandler handler =
            new DefaultErrorHandler(ordersRecoverer, backOff);

        handler.addNotRetryableExceptions(
            IllegalArgumentException.class
        );

        handler.addRetryableExceptions(
            SocketTimeoutException.class
        );

        return handler;
    }

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String>
    ordersKafkaListenerContainerFactory(
            ConsumerFactory<String, String> consumerFactory,
            CommonErrorHandler ordersErrorHandler) {

        var factory =
            new ConcurrentKafkaListenerContainerFactory<String, String>();

        factory.setConsumerFactory(consumerFactory);
        factory.setCommonErrorHandler(ordersErrorHandler);

        factory.getContainerProperties().setAckMode(
            ContainerProperties.AckMode.RECORD
        );

        return factory;
    }
}
~~~

Listener:

~~~java
@Component
public class OrdersListener {

    private final OrderService orderService;

    public OrdersListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @KafkaListener(
        topics = "orders",
        groupId = "orders-service",
        containerFactory = "ordersKafkaListenerContainerFactory"
    )
    public void onOrder(String payload) {
        orderService.process(payload);
    }
}
~~~

The listener lets exceptions propagate to the container. The error handler applies retries/recovery. In real deployments, provision the DLT, configure producer serializers compatible with the payload, and verify the destination resolver.

## 15. Testing Error Handlers

Test successful retry paths, exhausted retries, and recovery failures:

| Scenario | How to Trigger | What to Verify |
|---|---|---|
| First-attempt success | Listener processes normally | Offset advances per AckMode |
| Transient failure then success | Handler throws on first attempt, succeeds next | Retry count and final outcome match |
| Retries exhausted | Listener consistently throws retryable exception | Recoverer is called after configured retries |
| Non-retryable error | Throws classified IllegalArgumentException | Unnecessary retries do not occur |
| DLT publish failure | DLT broker/topic/ACL unavailable | Recovery is not falsely treated as successful |
| Crash after recovery before commit | Stop process in the gap | Record can redeliver; DLT consumer handles duplicates |
| Mid-batch listener failure | Throw BatchListenerFailedException | Offsets prior to failing record are handled properly |
| Deserialization failure | Send invalid payload | ErrorHandlingDeserializer and DLT preserve raw record |
| Long retry delay | Backoff exceeding normal poll interval | Container pausing or poll behavior avoids unintended rebalances |
| Rebalance during retry | Add/remove consumers mid-retry | Assignments and offsets are not miscommitted |

Tests should verify listener invocation counts, final offsets, DLT contents, source headers, event IDs, and database side effects. Simply asserting that an exception was logged is not enough to prove safe recovery.

## 16. Metrics and Logs to Monitor

Useful indicators:

- Listener invocation count.
- Retry attempt count by exception type.
- Recovery success/failure count.
- DLT publish rate.
- Consumer lag and oldest record age.
- Listener processing duration p95/p99.
- Backoff duration.
- Rebalance count.
- Commit latency.
- Number of retained or retrying records when using retain mode.

Logs should include topic, partition, offset, event ID (if present), consumer group, exception class, and delivery attempt. Avoid logging full payloads if they contain personal data or secrets.

When DLT volume spikes, distinguish data errors, schema errors, permission errors, and downstream outages. A non-retryable error can drive up DLT volume rapidly even when retry rates are low.

## 17. Common Configuration Mistakes

| Symptom | Possible Cause | Fix |
|---|---|---|
| Listener retries indefinitely | Misconfigured BackOff or recoverer; recovery keeps failing | Inspect BackOff, recoverer, and recovery failures |
| Records skipped after errors | Misconfigured offset commit/recovery policy | Inspect AckMode, ackAfterHandle, and commitRecovered |
| DLT receives no records | Wrong destination resolver, serializer, ACL, or publish error | Inspect recoverer and producer results |
| DLT publish fails yet offset advances | Recovery failure mishandled or custom handler returns wrong result | Check exception paths and handler contract |
| Rebalances during long backoff | Consumer thread blocked or poll progress missed | Lower delay, use container pausing backoff, or retry topics |
| Entire batch reprocessed | Batch listener does not pinpoint failing record | Throw BatchListenerFailedException for the exact record |
| Deserialization errors bypass listener flow | Error occurs before listener invocation | Configure ErrorHandlingDeserializer |
| Failed records processed out of order | Retry topic allows later records ahead | Use sequence guards or ordering strategy |
| Recovery runs yet offsets do not commit | AckMode or commitRecovered mismatch | Review acknowledgment settings |

## 18. CommonErrorHandler Implementation Checklist

- [ ] Identified whether listener is record-based or batch-based.
- [ ] Container factory is wired with the right CommonErrorHandler.
- [ ] BackOff bounds attempt count and total wait time.
- [ ] Retryable and non-retryable exceptions are classified.
- [ ] seekAfterError and redelivery behavior are understood.
- [ ] Recoverer reports success only once the record is safely stored/published.
- [ ] DLT exists with compatible serializers and valid partition mapping.
- [ ] Event ID, key, and source metadata are preserved.
- [ ] AckMode, ackAfterHandle, and commitRecovered are configured consistently.
- [ ] Batch listeners identify exact failing records where needed.
- [ ] Deserialization failures use ErrorHandlingDeserializer appropriately.
- [ ] Long backoffs do not stall poll progress past limits.
- [ ] Transactional listeners use an appropriate AfterRollbackProcessor.
- [ ] Retries, recovery, DLT, lag, and rebalances have metrics.
- [ ] Recovery failures and crashes before commit have been tested.

`CommonErrorHandler` is the listener container's error-handling contract; `DefaultErrorHandler` provides retries, exception classification, seek/retain mechanics, and BackOff-driven recovery. Once retries are exhausted, the recoverer can send records to a DLT or alternate store. To prevent data loss, align recovery with AckMode and offset commits, and verify DLT publish failures. For batch listeners and transactional listeners, semantics differ from standard record listeners; configure `BatchListenerFailedException` or `AfterRollbackProcessor` accordingly.
