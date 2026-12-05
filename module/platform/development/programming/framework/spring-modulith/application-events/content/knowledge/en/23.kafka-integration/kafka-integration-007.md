# Dead-Letter Topics

## What Problem Does a Dead-Letter Topic Solve?

In Kafka, consumers read records from a topic and execute business processing. Some records cause a consumer to fail repeatedly: a payload violating the schema, missing fields, invalid business state, or an unavailable downstream dependency. If the consumer keeps receiving the same record without a handling policy, a single failing record can slow down or block the entire processing stream.

A **dead-letter topic (DLT)** is a dedicated topic used to route records that have failed after the retry policy into an error-handling stream. Records are retained for investigation, data repair, or replay once the root cause is fixed.

For example, the Fulfillment application reads OrderConfirmed from topic commerce.orders.v1. If a failing record cannot be processed after the configured number of attempts, the consumer can forward that record to commerce.orders.v1.DLT. Subsequent valid records can continue to be processed while operations investigate the failing record.

~~~mermaid
flowchart TD
    A[Kafka topic: commerce.orders.v1] --> B[Fulfillment consumer]
    B -->|Processed successfully| C[Commit offset]
    B -->|Transient error| D[Retry policy]
    D -->|Success| C
    D -->|Attempts exhausted| E[Dead-letter topic]
    E --> F[DLT consumer / Operations]
    F --> G[Investigate and fix root cause]
    G --> H[Controlled replay]
~~~

A DLT does not fix records automatically, nor does it prove business processing succeeded. It provides an observable holding area for records that have not yet been processed successfully.

## Distinguishing DLTs from Retry Topics and the Event Publication Registry

These three mechanisms relate to failures but operate at different stages:

| Mechanism | Scope | Purpose |
|---|---|---|
| Retry topic | Between broker and consumer | Retry a record after a delay or per retry schedule |
| Dead-letter topic | Consumer side | Hold records that exhausted retries or were classified as non-retriable |
| Event Publication Registry | Inside the Spring Modulith application | Track publications of application events to listeners, including externalization publications |

In Spring Modulith, the Event Publication Registry tracks publications created when an application event is emitted and managed listeners exist. When the externalization adapter fails to send an event to Kafka, the corresponding publication can remain incomplete so the application can reprocess it according to the registry mechanism and configuration in use.

A DLT typically appears at a later stage: Kafka has already received the record, yet the consumer cannot process it successfully. At that point, retry topics and DLTs belong to the consumer/broker integration side.

Example of two distinct failures:

- **Producer/externalization failure:** Kafka is temporarily unavailable when the Spring Modulith adapter sends the event. Send errors and publication state must be handled on the application side.
- **Consumer failure:** Kafka persisted the record, but Fulfillment cannot deserialize the payload or fails business processing. The consumer retries and may then route the record to a DLT.

Do not use a DLT to replace the Event Publication Registry. Nor should you treat a completed publication inside the application as proof that downstream consumers have processed the message.

## Lifecycle of a Failing Record

A DLT workflow typically follows these steps:

1. The consumer receives a record from the source topic.
2. The consumer invokes business logic and throws an exception.
3. The error handler classifies the exception to decide whether to retry.
4. For recoverable errors, the record is retried with backoff or routed through retry topics.
5. Once attempts are exhausted, the recoverer sends the record to the DLT.
6. The source topic's consumer group is allowed to advance according to the configured acknowledgment/offset policy.
7. A DLT consumer or operational workflow reads the failing record, logs the cause, and determines remediation.
8. After the root cause is resolved, the record may be replayed via a controlled procedure.

Each step must have an observable outcome. If sending the record to the DLT fails, the application must have a clear policy so it never silently marks the original record as successfully processed.

## Retrying Before Routing to the DLT

Not every failure should go straight to the DLT. Classify errors:

| Error Category | Example | Handling Direction |
|---|---|---|
| Transient errors | Timeouts, intermittent broker/dependency disconnects, HTTP 503 | Retry with backoff |
| Resource limit errors | Busy database connection pool, rate limiting | Bounded retries with spacing |
| Persistent data errors | Schema-invalid payload, missing required fields | Typically skip extended retries; route to DLT |
| Non-recoverable business errors | Order already cancelled or invalid state | Record for business resolution |
| Programming errors | Null pointer, violated invariant | Limit retries, alert, and investigate |

Repeatedly retrying a persistent data error only wastes resources and delays detection. Conversely, sending a brief timeout error straight to the DLT can create unnecessary failure records.

Backoff reduces pressure on a struggling service. For example, increasing delays of 1 second, 2 seconds, and 4 seconds can give a dependency time to recover. You can add jitter so multiple consumers do not retry at the exact same instant.

Define the retry count, maximum wait time, and retriable exception groups. The policy must align with business SLAs and how long a record is allowed to stay in the retry pipeline.

## Using Spring Kafka to Configure Retry Topics and a DLT

Spring Kafka provides a non-blocking retry mechanism via the @RetryableTopic annotation. This creates retry topics and a DLT according to configuration, forwarding records through retry topics when the listener fails.

Example:

~~~java
@Component
public class OrderEventConsumer {

    @RetryableTopic(
        attempts = "4",
        backoff = @Backoff(
            delay = 1_000,
            multiplier = 2.0
        )
    )
    @KafkaListener(
        topics = "commerce.orders.v1",
        groupId = "fulfillment"
    )
    public void consume(OrderConfirmed event) {
        fulfillmentService.prepareShipment(event.orderId());
    }

    @DltHandler
    public void handleDeadLetter(OrderConfirmed event) {
        deadLetterService.recordFailure(event);
    }
}
~~~

In this example:

- @KafkaListener registers a consumer for the source topic.
- @RetryableTopic configures the total number of attempts, including the initial processing attempt and retries per Spring Kafka semantics.
- @Backoff configures exponentially increasing wait intervals.
- When retries are exhausted, Spring Kafka routes the record to a DLT created per configuration conventions.
- @DltHandler designates the method handling records from the DLT within the same listener bean.

This is an illustrative example. Exact configuration also depends on your Spring Kafka version, retry/DLT topic naming conventions, serializers, partition count, and error handler. Verify the APIs used in your project before applying.

You can additionally configure non-retriable exceptions, attempt counts, backoff durations, topic suffixes, auto-creation, and custom handlers. For errors that retries cannot fix, classify them to route to the DLT early rather than waiting through every attempt.

## Using Error Handlers and Recoverers

Alongside @RetryableTopic, Spring Kafka supports container-level error handlers. DefaultErrorHandler can use a BackOff for retries and DeadLetterPublishingRecoverer to send unrecovered records to a DLT.

Conceptual pattern:

~~~java
@Bean
DefaultErrorHandler kafkaErrorHandler(
        KafkaTemplate<Object, Object> template) {

    DeadLetterPublishingRecoverer recoverer =
        new DeadLetterPublishingRecoverer(
            template,
            (record, exception) -> new TopicPartition(
                record.topic() + ".DLT",
                record.partition()
            )
        );

    DefaultErrorHandler handler = new DefaultErrorHandler(
        recoverer,
        new FixedBackOff(1_000L, 2L)
    );

    handler.addNotRetryableExceptions(
        IllegalArgumentException.class
    );

    return handler;
}
~~~

In this example, the recoverer routes failing records to a DLT suffixed with .DLT while preserving the corresponding partition. Therefore, the DLT must have enough partitions to match the source partitions if the resolver requires preserving partition numbers. If the destination topic does not exist or lacks a matching partition, sending to the DLT can fail.

FixedBackOff(1_000L, 2L) illustrates a fixed interval and retry count under the Spring Kafka API. IllegalArgumentException is classified as non-retriable in this configuration. Verify semantics and constructors against your library version.

Choose a single primary retry management approach per listener. Avoid overlapping retry-topic annotations and container error handlers unless you clearly understand their execution order, as doing so can yield unexpected attempt counts or route records to the wrong topic.

## Designing DLT Topics and Partitions

A DLT is a real Kafka topic, so design it as part of the messaging topology:

- Topic name easily correlated with the source topic.
- Partition count suited to the routing strategy and error-handling capacity.
- Replication factor and min in-sync replicas matching durability requirements.
- Retention long enough for investigation and recovery.
- Publish permissions for consumers/recoverers and read permissions for operations teams.
- Monitoring for message count, oldest record age, and inflow rate.

If the recoverer sends records to the same partition number as the source topic, the DLT needs at least that many partitions. If the resolver picks a different partition or redistributes records, explicitly determine the impact on ordering and parallel processing.

Do not give the DLT too short a retention window, causing records to expire before investigation. Nor should you retain data indefinitely without storage capacity, archiving, and deletion policies.

## Information to Retain in Dead-Letter Records

For investigation and replay, DLT records need sufficient context:

| Data | Purpose |
|---|---|
| Original topic | Know which stream the record came from |
| Original partition and offset | Trace back to the original record location |
| Message key | Understand routing group or aggregate |
| Original payload | Support analysis and replay |
| Event type/schema version | Determine how to deserialize |
| Event ID/correlation ID | Correlate logs, traces, and business state |
| Exception class/message | Identify why processing failed |
| Timestamp and retry metadata | Determine failure time and attempt count |
| Consumer group/application | Identify which component failed |

Spring Kafka can attach headers containing topic, partition, offset, and exception information when using DeadLetterPublishingRecoverer. Header names and storage details must be confirmed for your version. Do not assume the payload has been wrapped in a new envelope if the adapter only adds metadata to Kafka headers.

Protect data in a DLT just like production data. Failing payloads can still contain personal information or secrets. Restrict read permissions, retention, logging, and download capabilities on a least-privilege basis.

## Handling Records in the DLT

A DLT is not a place for a consumer to read and ignore records. Define a process specifying how records will be handled:

1. Record the failed entry and root cause in a tracking system.
2. Classify the failure: data, schema, dependency, or programming bug.
3. Identify the owner of the source topic and affected consumer group.
4. Fix the data issue or deploy a consumer fix.
5. Check whether the record is still valid under current business state.
6. Choose replay, route to a compensating workflow, or close the error with a clear reason.
7. Record who executed the action, when, and the outcome.

Some records should not be replayed because business state has moved on. For instance, an old OrderConfirmed may no longer apply if the order has already been cancelled. Replays must check current conditions and ensure idempotency.

## Safe Replay from the DLT

Replaying means re-sending records stored in the DLT to the source topic or a dedicated reprocessing topic. Do not delete DLT records before confirming that replay succeeded and remains traceable.

A safe replay process should:

- Select records by event ID, partition/offset, or time window.
- Verify the root cause has been fixed.
- Preserve the payload and required metadata.
- Resend with the appropriate key to maintain partitioning.
- Record the replay source and timestamp.
- Prevent running the same replay batch multiple times and causing duplicate effects.
- Monitor consumer outcomes after replay.

When resending DLT records to the source topic, avoid letting a failing record bounce immediately back to the DLT without limits. You can use a replay topic or controlled mechanism to distinguish replayed messages. However, do not alter the original event ID if it is used for idempotency; attach a separate replay attempt ID or dedicated metadata instead.

If replaying publishes a new record, the broker offset and timestamp will change. Preserve the original topic/partition/offset in metadata for traceability.

## DLTs and Processing Order

Retry topics can alter observed ordering. When a failing record moves to a retry topic, the source topic consumer can continue to the next record. Later records may be processed before the record undergoing retry.

Example:

1. OrderPlaced for order A is processed.
2. OrderConfirmed for order A fails and moves to a retry topic.
3. OrderCancelled for order A is read next from the source topic.
4. OrderCancelled may be processed before OrderConfirmed succeeds on retry.

If business logic depends on per-aggregate ordering, choose a strategy carefully:

- Use blocking retries if you must hold the partition waiting on the failing record, accepting throughput impact.
- Use aggregate sequence/version numbers to detect out-of-order events.
- Hold unprocessable events in a pending state and reprocess them once missing events arrive.
- Partition by aggregate key to keep events of the same aggregate on the same partition in the source topic.
- Design consumers to be idempotent with explicit rules for stale or duplicate events.

Using the same key does not automatically guarantee ordering across multiple retry topics. Verify how your framework maps partitions and how consumers process records from retry topics.

## Testing Retries and Dead-Letter Flows

Tests should prove records follow the right path on success, transient failures, and non-retriable errors.

| Scenario | What to Confirm |
|---|---|
| Consumer processes successfully | No DLT record is produced |
| Transient error then recovery | Record is retried and processed successfully |
| Retries exhausted | Record is sent to the correct DLT topic |
| Non-retriable exception | Record moves to recoverer per configuration |
| DLT publish failure | Error is observed and original record is not silently marked successful |
| Schema-invalid payload | DLT still retains sufficient metadata for investigation |
| Replay | Record is resent to the right destination without duplicate side effects |
| Multiple partitions | Record is routed to the appropriate DLT partition |
| Retry topic | Backoff and attempt counts match configuration |

Integration tests should run against a test Kafka broker or equivalent container to verify topics, partitions, headers, offsets, and redelivery. Unit tests checking only exception classifiers or DLT handler methods do not prove the broker received the record.

For asynchronous listeners, use bounded wait conditions. Avoid fixed sleeps because processing times vary across environments.

## Observing DLTs in Production

DLTs should be monitored as an event-delivery quality indicator. Recommended metrics include:

- New records entering the DLT by source topic and consumer group.
- Age of the oldest record in the DLT.
- Ratio of failed records to total processed records.
- Common exception categories.
- Average retry count and retry recovery success rate.
- Records awaiting investigation or replay.
- Time from entering the DLT to resolution.

Configure alerts when new records appear in the DLT, counts exceed thresholds, or the oldest record breaches resolution SLAs. A continuously growing DLT typically indicates schema drift, consumer bugs, unstable dependencies, or invalid business data.

Do not use event IDs or order IDs as metric labels because cardinality can grow unbounded. Put those values into controlled logs or traces. Dashboards should group by source topic, consumer group, and exception type.

## Common Pitfalls

- **Treating the DLT as long-term message storage:** DLTs still require retention, archiving, and cleanup.
- **Routing every exception to retry:** persistent data errors cannot self-heal; classify them as non-retryable.
- **Replaying without idempotency:** the same business action may execute multiple times.
- **Deleting records once replay starts:** traces can be lost if republishing fails.
- **Dropping source metadata:** makes it hard to trace topic, partition, offset, and root cause.
- **Under-provisioning DLT partitions:** the recoverer may fail to send when preserving the original partition.
- **Assuming retry topics preserve ordering:** newer records can overtake records awaiting retry.
- **Treating the DLT as a producer error mechanism:** externalization failures before broker receipt belong to the application/registry stage.

## DLT Operational Runbook

When a record appears in the DLT:

1. Identify the source topic, consumer group, event ID, and failure timestamp.
2. Inspect exception metadata and check related logs/traces.
3. Classify the failure as transient, data, schema, or programming error.
4. Determine the number of affected records and whether consumers must be paused.
5. Fix the root cause in the consumer, schema, or data.
6. Check current business conditions and idempotency.
7. Execute a controlled replay or compensating procedure.
8. Confirm consumer processing succeeded and save investigation findings.
9. Clean up records only per retention policy after audit logging completes.

Dead-letter topics isolate failing records so Kafka streams keep moving and provide a starting point for investigation, remediation, and replay. When combined with exception classification, bounded retries, complete metadata, idempotent consumers, and clear operational procedures, a DLT becomes part of a reliable event-delivery strategy rather than a dumping ground for forgotten messages.

## References

- Spring Kafka Reference — Handling Exceptions: https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html
- Spring Kafka Reference — Non-Blocking Retries: https://docs.spring.io/spring-kafka/reference/retrytopic.html
- Spring Modulith Reference — Working with Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Apache Kafka Documentation: https://kafka.apache.org/documentation/
