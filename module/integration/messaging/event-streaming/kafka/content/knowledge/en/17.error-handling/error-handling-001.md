# Classifying Transient, Data, and Business Errors

Kafka consumers receive records, but not every record succeeds on the first attempt. Sometimes a downstream service is temporarily unresponsive; sometimes a payload is malformed; and sometimes the data is completely valid, yet business logic rejects the request, such as when an order has already been cancelled. If every case is handled with the same retry policy, the system can loop indefinitely on unfixable data, block a partition, or turn a normal business decision into a technical alert.

Good error-handling design starts by classifying the root cause and determining the appropriate action: bounded retry, routing to a dead-letter topic (DLT), recording a business outcome, or stopping for operational intervention. This classification must be consistent across producers, consumers, and the services invoked during processing.

## 1. Why Classify Errors?

Kafka stores records durably, and consumers typically process with at-least-once semantics. If a listener fails before the offset is committed, the record may be re-read. Re-reading helps recover from transient failures, but it also means the same record can pass through application logic multiple times.

Three main error categories require different handling:

| Error Category | Nature | Typically Appropriate Action |
|---|---|---|
| Transient/technical error | External conditions that may recover over time | Retry with backoff and limit; once exhausted, alert or move to DLT depending on workload |
| Data/format error | Record fails required structure or data rules | Do not retry unchanged payload; store error info in DLT or quarantine for repair and replay |
| Business error | Technically valid request rejected by domain state or rules | Record rejection outcome or emit corresponding business event; retry only if root cause can genuinely change |

Not every exception falls into these three groups. Configuration errors, access permission failures, missing topics, or programming bugs may require stopping the consumer and alerting instead of retrying repeatedly. Classify by root cause and recoverability, not solely by exception class name.

A general decision flow:

```mermaid
flowchart TD
    A[Consumer receives record] --> B[Process and validate]
    B -->|Success| C[Commit offset / acknowledge]
    B -->|Error| D[Classify root cause]
    D -->|Transient, recoverable| E[Retry with backoff and limit]
    E -->|Success| C
    E -->|Exhausted| F[DLT or alert per policy]
    D -->|Invalid payload| F
    D -->|Business rejection| G[Record business outcome]
    D -->|Config / fatal error| H[Stop or mark unhealthy and alert]
```

## 2. Transient Errors: Controlled Retry

Transient errors occur when a component currently cannot complete an operation but is likely to recover without modifying the record. Examples:

- Brief broker or database connection interruption.
- Request to the inventory service times out or returns HTTP 503.
- Downstream service enforces rate limiting and returns HTTP 429.
- Database encounters a deadlock or lock contention that can clear.
- Group coordinator is temporarily unavailable during rebalance, or a partition leader is being re-elected.

Transient errors do not mean retrying forever. Every attempt consumes resources, can add load to a struggling service, and prolongs partition processing time.

### Backoff and Retry Limits

Consecutive retries without pauses typically worsen overload. Increasing backoff gives the service time to recover. One form of exponential backoff:

```text
delay(n) = min(max_delay, initial_delay * multiplier^(n - 1))
```

For example, with an initial delay of 1 second, multiplier 2, and maximum 30 seconds:

| Retry Attempt | Illustrative Wait Interval |
|---:|---:|
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 onward | Max 30 seconds |

In multi-consumer systems, add jitter (random variance) so instances do not all retry at the exact same moment after the service recovers. Policies must include both a maximum attempt count or maximum retry duration, and clearly define what happens when the limit is exhausted.

### Distinguishing Producer Retry and Consumer Retry

The Kafka producer already has an internal request retry mechanism. Settings such as `retries`, `retry.backoff.ms`, `request.timeout.ms`, and `delivery.timeout.ms` work together to bound send duration. With modern producers, enabling idempotence lets the broker recognize retries from the same producer session to avoid duplicate writes caused by protocol retries. `delivery.timeout.ms` sets the total time limit the producer spends trying to deliver a record.

Example producer configuration:

```properties
acks=all
enable.idempotence=true
delivery.timeout.ms=120000
request.timeout.ms=30000
retry.backoff.ms=500
```

Specific values must be based on SLA and cluster latency. Do not increase `retries` alone while ignoring `delivery.timeout.ms`, because actual wait time also depends on other timeouts. Applications must check send results via callback or future; `send()` returning before broker acknowledgment does not mean the record was written successfully.

Consumer retry is a separate layer. It handles listener failures after a record has been read. For example, a consumer calls the inventory service and hits a timeout. The consumer can retry the listener with backoff, or route the record to a retry topic for later reprocessing.

Producer idempotence only handles duplicates from retries at the producer protocol level. If the application receives an ambiguous send result and creates a new send via a separate producer request, or if the consumer reprocesses a record, business side effects can still be duplicated. Use an event ID or business key for application-level idempotency.

### Partition-Blocking Retry vs. Retry Topic

There are two common approaches to consumer retry:

| Approach | Mechanism | Advantages | Trade-offs |
|---|---|---|---|
| Blocking retry | Listener is retried with backoff within the partition processing thread | Easy to preserve per-partition ordering; simple implementation | Failing record stalls the partition; subsequent records must wait |
| Non-blocking retry topic | Record is routed to a delayed retry topic and handled by another consumer | Main consumer continues processing new records | May reorder events; requires managing retry topics, consumers, and DLT |

Blocking retry fits when ordering is critical and retry duration is short. If the head record of a partition continuously fails, the entire partition can stall. Retry topics fit when out-of-order processing is acceptable or long wait times are needed. For example, an `OrderUpdated` waiting in retry might be processed after a subsequent `OrderCancelled`; business logic must check version or state so stale events are not applied out of order.

## 3. Data Errors: Do Not Retry Unfixable Payloads

Data errors occur when a record cannot be interpreted or fails the application's data contract. Examples:

- Malformed JSON or failure to deserialize.
- Missing required fields, wrong data types, or out-of-range values.
- Producer schema incompatible with consumer schema.
- Enum containing a new value unknown to an older consumer.
- Required key or header missing or malformed.

If the same payload is re-read without changes to code, schema, or data, the error will usually repeat. Retrying repeatedly only increases latency and can block the partition. For unrecoverable data errors, send the record to a DLT or quarantine area with context for investigation.

### Distinguishing Payload Errors from Schema Infrastructure Errors

Not every deserialization error means corrupt data. For instance, a temporarily unreachable Schema Registry is a retryable infrastructure error. A non-existent schema ID, malformed payload, or incompatible schema may be a data error or configuration error requiring intervention. Inspect the root cause rather than treating every `SerializationException` as a permanent error.

Schema design should favor backward- or forward-compatible changes according to the system's strategy. When adding fields, consider default values; when changing types or removing fields, verify deployed consumers. Schema Registry helps enforce contracts, but does not replace business rule validation in the application.

### Handling Deserialization Errors Before the Listener

If a deserializer throws an exception, the listener may never be invoked. In Spring Kafka, `ErrorHandlingDeserializer` wraps the actual deserializer and stores exception details in headers so the container error handler can process the failed record. Illustrative configuration:

```yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.key.delegate.class: org.apache.kafka.common.serialization.StringDeserializer
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.trusted.packages: com.example.events
```

Delegate class names and trusted packages must match the data types and Spring Kafka version in use. Do not widen trusted packages excessively if payloads may originate from untrusted sources.

## 4. Business Errors: Rejection Can Be a Valid Outcome

Business errors happen when a record is syntactically and structurally valid, but the request is rejected by domain rules. Examples:

- Order has already been cancelled and cannot be confirmed further.
- Account is ineligible to perform the transaction.
- Customer credit limit has been exhausted.
- Update request carries an older version than the current version.

This can be a normal business outcome rather than a technical incident. If the consumer throws a generic exception and retries endlessly, the same rejected request will repeat with the same result.

Typically, the application should represent a rejection decision as a structured outcome: update order status, record the rejection reason, or emit an event such as `OrderRejected`. Once the rejection outcome is durably recorded, the input record can be acknowledged/committed as completed processing.

Example distinguishing both cases:

```java
public void handle(OrderCreated event) {
    try {
        inventoryService.reserve(event.items());
    } catch (InventoryUnavailableException temporaryFailure) {
        // Inventory infrastructure temporarily unresponsive: let error reach retry policy.
        throw temporaryFailure;
    } catch (InsufficientInventoryException rejected) {
        // Insufficient stock is a business decision; record the rejection outcome.
        orderService.reject(event.orderId(), "INSUFFICIENT_INVENTORY");
        eventPublisher.publishOrderRejected(event.orderId(), "INSUFFICIENT_INVENTORY");
    }
}
```

This is an illustrative example. In production systems, updating state and publishing the rejection event must be kept consistent—for example, using a transactional outbox if state resides in a database and events are published to Kafka. If writing the rejection outcome fails due to a database timeout, that failure is a transient technical error and may require retry.

Some errors look like business errors yet depend on time. For instance, "insufficient balance" may be a final rejection for a payment command, whereas "service quota temporarily locked for maintenance" may be transient. Domain owners must clearly define which cases may be retried and for how long.

## 5. Error Classification Decision Table

| Scenario | Suggested Category | Retry? | Action When Unrecoverable |
|---|---|---|---|
| Brief broker disconnect | Transient | Yes, per client timeout/backoff | Alert if SLA breached or producer delivery times out |
| Downstream API returns 503 or times out | Transient | Bounded, with backoff and jitter | DLT or pause flow per policy |
| API returns 429 | Transient / rate limit | Yes, honoring `Retry-After` if present | Throttle rate or open circuit breaker |
| Malformed JSON | Data | Usually no | DLT/quarantine, fix producer or data then replay |
| Missing required field | Data | No if payload unchanged | DLT and investigate schema contract |
| Schema Registry temporarily unreachable | Transient | Bounded | Infrastructure alert if failure persists |
| Order already cancelled | Business | No | Record rejected state or ignore per rule |
| Insufficient inventory | Business | Usually no, unless policy allows later retry | Emit corresponding business outcome |
| Database deadlock | Transient | Bounded | Alert if threshold exceeded |
| Misconfigured ACL or topic | Configuration/fatal error | Do not retry repeatedly | Stop or mark unhealthy, fix config/permissions |

A single exception class can represent multiple causes. For example, a `TimeoutException` from the inventory API is usually transient, but timeouts caused by configuring a deadline lower than normal processing time may be a configuration bug. Log the root cause, endpoint, response code, and necessary context to classify accurately.

## 6. Configuring Retry and DLT in Spring Kafka

Spring Kafka provides `DefaultErrorHandler` to retry records when a listener throws an exception, combining `BackOff` and a recoverer. `DeadLetterPublishingRecoverer` can send records that exhaust retries to a DLT.

Illustrative blocking retry configuration with finite attempts:

```java
@Configuration
public class KafkaErrorHandlingConfig {

    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            DeadLetterPublishingRecoverer recoverer) {

        FixedBackOff backOff = new FixedBackOff(1_000L, 3L);
        DefaultErrorHandler handler =
                new DefaultErrorHandler(recoverer, backOff);

        handler.addNotRetryableExceptions(
                MalformedOrderEventException.class
        );

        return handler;
    }
}
```

In this example, the record is retried on a fixed interval; once exhausted, the recoverer sends the record to the DLT. `MalformedOrderEventException` is marked non-retryable because the payload cannot fix itself. Other exceptions follow the handler's default policy or additional application configuration. Verify the default exception list and behavior of your Spring Kafka version; do not implicitly rely on defaults without verification.

A simple recoverer routing records to the DLT topic on the same partition:

```java
@Bean
DeadLetterPublishingRecoverer deadLetterRecoverer(
        KafkaTemplate<Object, Object> template) {

    return new DeadLetterPublishingRecoverer(
            template,
            (record, exception) -> new TopicPartition(
                    record.topic() + ".DLT",
                    record.partition()
            )
    );
}
```

If preserving the partition number when publishing to the DLT, the DLT topic must have at least as many partitions. Another routing strategy may be chosen, but ensure the target topic exists and the producer has write permissions. Also configure suitable serializers so the DLT can store un-deserializable payloads; for deserialization failures, Spring Kafka can forward the raw data and exception headers via `ErrorHandlingDeserializer`.

For slow retries where strict ordering is unnecessary, Spring Kafka provides retry topics via `@RetryableTopic`. Illustrative example:

```java
@RetryableTopic(
        attempts = "4",
        backoff = @Backoff(delay = 1_000, multiplier = 2.0),
        include = {TransientInventoryException.class},
        exclude = {MalformedOrderEventException.class}
)
@KafkaListener(topics = "orders", groupId = "order-service")
public void consume(OrderCreated event) {
    orderService.handle(event);
}
```

`attempts` specifies the total number of deliveries under retry topic configuration, including the initial attempt. Retry and DLT topics are created/routed per Spring Kafka configuration. Check library version, topic auto-creation policy, partition count, replication factor, and DLT handling before deploying. Retry topics do not preserve processing order like blocking retry: later records can be processed ahead of records waiting in retry.

Do not stack multiple retry layers without a shared budget. For example, a 2-minute producer retry, 10 consumer retries, and 5 HTTP client retries can make a single record wait a very long time and generate excessive requests. Define a maximum end-to-end time budget for an event across the entire chain.

## 7. Designing DLT for Investigation and Replay

A DLT stores records that cannot be processed under the current policy so operations or development teams can investigate. A DLT is not a place to forget data. A record sent to a DLT must retain enough information to identify its source, cause, and recovery path.

Preserve or add:

- Original payload and key where possible.
- Source topic, partition, and offset.
- Timestamp and event ID/correlation ID.
- Exception class, sanitized error message, and attempt count.
- DLT insertion timestamp and processing application version.

Monitor new DLT record counts, age of the oldest record, DLT rate per topic, and common causes. Set retention long enough for investigation and replay; restrict access because payloads may contain sensitive data. Assign clear ownership or a process responsible for DLT handling.

Replay procedures should be controlled:

1. Identify the root cause: fix code, schema, configuration, or source data.
2. Test sample records and verify the new handling causes no unintended side effects.
3. Choose replay scope, replay rate, and target consumer group.
4. Ensure handlers are idempotent so reprocessed records do not duplicate business effects.
5. Monitor lag, errors, and new DLT entries during replay; stop if errors spike abnormally.

Do not immediately replay the entire DLT into the source topic right after fixing one bug without testing. If some records remain invalid, they may bounce back to the DLT or create forwarding loops. Preserve the original record, attach replay metadata, and audit who or what process initiated the replay.

## 8. Retry, Ordering, and Idempotency

Kafka guarantees ordering within a partition. Blocking retry keeps the current record in the processing flow and therefore preserves order, though it blocks subsequent records in the partition. Retry topics free the main flow but can alter order. Decisions must follow business requirements:

- If all changes to the same aggregate must be ordered, use the same key to land in the same partition and consider short blocking retries.
- If events can be processed independently or based on versions, retry topics can increase throughput.
- If older records can arrive after newer ones, consumers must check version/sequence and skip or compensate according to rules.

At-least-once delivery can cause a handler to receive a record again if processing succeeded before the offset was committed. Therefore, operations with side effects should be idempotent. Common approaches:

- Store processed event IDs with a unique constraint in the database.
- Use business keys and state to detect duplicate operations.
- Use upserts or conditional updates based on version.
- Use transactional outbox/inbox when coordinating a database with Kafka.

For Kafka-to-Kafka flows, Kafka transactions can bundle output records and input offsets into one transaction for exactly-once processing within Kafka. This does not automatically cover HTTP calls, sending emails, or independent database transactions.

## 9. Observability and Alerting

Do not count total exceptions alone. Measure by error type, topic, consumer group, and processing stage. Useful metrics include:

| Metric | Meaning |
|---|---|
| `consumer_records_failed_total` | Count of failed record processing attempts, categorized by exception/type |
| `consumer_retry_total` | Retry count and distribution by cause |
| `consumer_dlt_records_total` | Count of records routed to DLT |
| `consumer_processing_duration` | Record processing duration, including percentiles |
| `consumer_lag` | Offset lag; interpret alongside throughput and partitions |
| `producer_record_error_total` | Count of failed producer record deliveries |
| `business_rejection_total` | Count of business rejections by reason code |

Separate business rejections from technical failures on dashboards. If `OrderRejected` rates rise, it may reflect shifting demand or business policy rather than a system failure. If retries and DLT increase alongside growing lag, consumers may be stalled by downstream issues or bad payloads.

Do not use event IDs, order IDs, customer IDs, or free-form exception messages as metric labels because cardinality can grow without bound. Use structured logs and distributed traces to look up individual records; metrics should use bounded label sets such as `error_category`, `topic`, `consumer_group`, or `dependency`.

## 10. Checklist for Building an Error-Handling Policy

- Classify errors by root cause and recoverability: transient, data, business, or fatal/configuration.
- Define which errors are retryable, which are non-retryable, and which must stop the consumer.
- Set limits on retry attempts or total retry duration; apply backoff and jitter as appropriate.
- Distinguish producer retry from consumer retry; verify producer send outcomes instead of assuming `send()` succeeded.
- Choose blocking retry or retry topics based on ordering requirements and wait times.
- Use `ErrorHandlingDeserializer` when deserialization errors before the listener must be handled in Spring Kafka.
- Configure DLTs with sufficient partitions, serializers, write permissions, retention, and replay procedures.
- Record business rejections as structured business outcomes instead of retrying them as technical errors.
- Ensure idempotency for side effects because records can be reprocessed.
- Monitor retries, DLT, lag, processing duration, and business rejection rates separately.

Proper classification enables the system to retry recoverable errors, isolate invalid data, and record business decisions as a normal part of the flow. Combined with bounded retry policies, DLTs with replay procedures, idempotency, and thorough observability, Kafka consumers can recover in a controlled manner without blocking partitions or repeating unintended business side effects.
