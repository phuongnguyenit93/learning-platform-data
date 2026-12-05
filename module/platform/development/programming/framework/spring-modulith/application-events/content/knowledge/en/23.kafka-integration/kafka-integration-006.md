# Retry Topics

In a Kafka integration, a consumer can encounter errors while processing a message even though the broker delivered the message successfully. The failure might be temporary, such as an overloaded inventory service or a briefly disconnected database. Retry topics let you move failing messages to a retry topic and try again after a configured delay. If the message still cannot be processed after the configured attempts, the system can route it to a dead-letter topic (DLT) for investigation.

In the SPRING_MODULITH_APPLICATION_EVENTS module, it is important to distinguish retries across two stages. Spring Modulith's Event Publication Registry tracks delivery of application events to listeners inside the application, including externalization listeners that send messages to Kafka. Spring Kafka's retry topics handle consumer-side failures after a message has already reached Kafka. These two mechanisms address different boundaries and can coexist in the same flow.

## 1. What Is a Retry Topic?

A retry topic is a Kafka topic used to store messages that need to be retried after a delay. Instead of holding the consumer on the current attempt and waiting continuously, Spring Kafka can forward the failing message to the corresponding retry topic. A retry consumer receives the message once it is eligible for reading; if it still fails, the message progresses through the configured retry stages. Once attempts are exhausted, the message is routed to a DLT.

~~~mermaid
flowchart TD
    A[Main topic: orders] --> B[Consumer processes]
    B -->|Success| C[Commit offset]
    B -->|Retriable error| D[Retry topic 1]
    D -->|Message forwarded| C
    D --> E[Consumer retries]
    E -->|Success| C
    E -->|Still failing| F[Next retry topic]
    F --> G[Consumer retries]
    G -->|Success| C
    G -->|Attempts exhausted| H[Dead-letter topic]
    H --> I[Investigate or perform controlled replay]
~~~

Retry topics are especially useful for transient errors and long backoff intervals. Failing messages are shifted onto the retry flow, allowing the main topic consumer to keep processing other messages rather than stalling during the wait period.

## 2. Distinguishing Spring Modulith Retries from Kafka Retry Topics

This is a key distinction when an application uses Spring Modulith to externalize events to Kafka:

| Mechanism | Where Does It Handle Failures? | Goal |
| --- | --- | --- |
| Spring Modulith Event Publication Registry | Incomplete internal listeners or externalization listeners | Track and recover application event publications inside the application |
| Spring Kafka retry topics | Kafka consumer received the message but failed to process it | Retry the message on the consumer side according to the configured schedule and attempt count |
| Dead-letter topic | Message unprocessable after retry policy or classified as non-retriable | Isolate failing messages for alerting, investigation, or reprocessing |

For example, the Orders module publishes `OrderConfirmed`. Spring Modulith records the publication and the externalization listener sends the message to Kafka. If the externalization listener cannot send because the broker is temporarily unreachable, the publication remains incomplete in the registry; the application must recover or resubmit the publication using the configured Spring Modulith mechanism. If Kafka already received the message but the Inventory consumer fails when updating stock, Spring Kafka's retry topic is the right mechanism to handle it.

A retry topic cannot recover an event that was never successfully sent to Kafka. Conversely, the registry recording that an externalization listener completed does not prove the consumer finished business processing. Both states must be observed independently.

## 3. Configuring Retry Topics with Spring Kafka

Spring Kafka provides `@RetryableTopic` to declare a non-blocking retry policy for a `@KafkaListener`. You can configure the number of attempts and backoff delays for subsequent deliveries. The following example uses four total delivery attempts, including the initial attempt, with increasing wait times:

~~~java
import java.util.UUID;

import org.springframework.kafka.annotation.DltHandler;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.annotation.RetryableTopic;
import org.springframework.retry.annotation.Backoff;
import org.springframework.stereotype.Component;

record OrderConfirmed(UUID eventId, UUID orderId) { }

@Component
class InventoryEventConsumer {

    private final InventoryService inventory;

    InventoryEventConsumer(InventoryService inventory) {
        this.inventory = inventory;
    }

    @RetryableTopic(
            attempts = "4",
            backoff = @Backoff(
                    delay = 1_000,
                    multiplier = 2.0,
                    maxDelay = 10_000))
    @KafkaListener(topics = "orders", groupId = "inventory")
    public void onOrderConfirmed(OrderConfirmed event) {
        inventory.reserve(event.orderId());
    }

    @DltHandler
    public void onDeadLetter(OrderConfirmed event) {
        // Record alert and route to investigation workflow.
    }
}
~~~

In this example, the listener receives events from the `orders` topic. When processing fails under the retry policy, Spring Kafka forwards the message through the configured retry topics and finally to the DLT if attempts are exhausted. `@DltHandler` declares the method handling DLT messages in the same listener class.

The example requires Spring Kafka and Spring Retry dependencies matching the application version. Real configurations also need a deserializer or message converter compatible with the `OrderConfirmed` payload, broker settings, and topic access permissions. Annotation syntax and options must be verified against the Spring Kafka version in use.

`attempts = "4"` specifies the total number of delivery attempts for processing, including the initial attempt. The backoff above starts with a 1-second delay, scales by a multiplier of 2, and caps at 10 seconds. Choose attempt counts and delays based on SLAs, dependency recovery times, and system load levels.

## 4. Choosing Retry Policies by Error Category

Not every error should be retried. Classify errors by their likelihood of self-recovery:

| Error Category | Example | Handling Direction |
| --- | --- | --- |
| Transient errors | Timeouts, intermittent database connectivity, temporarily unavailable downstream services | Retry with backoff and a bounded attempt count |
| Data or contract errors | Missing required fields, invalid format, incompatible schema | Typically send to DLT for investigation or data correction |
| Non-recoverable business errors | Order in a state that disallows reservation, non-existent reference | Apply business rules; do not retry indefinitely |
| Configuration or permission errors | Wrong ACLs, expired credentials, misconfigured serializer | Alert and fix configuration; retry only after root cause is resolved |

Spring Kafka lets you configure which exceptions are retriable and which are not. Declare explicit classifications based on your application's exceptions. If every exception is retried on the same schedule, malformed messages can waste resources and delay detection of the real issue.

For transient errors, backoff prevents overwhelming a recovering dependency. You can use linear or exponential backoff; add jitter at the design layer if many consumers risk retrying simultaneously. Bound both total time and attempt count so a message never remains trapped in an infinite loop.

## 5. Non-Blocking Retries and Message Ordering

Retry topics are a non-blocking mechanism: failing messages are sent to a retry topic while the main topic consumer continues with other messages. This improves throughput, but carries a consequence: newer messages may be processed ahead of messages waiting for retry.

For example, the same order has two events:

1. `OrderConfirmed` fails and is forwarded to a retry topic.
2. `OrderCancelled` arrives on the main topic afterward and is processed immediately.

If `OrderCancelled` is applied before `OrderConfirmed` is retried, business state can end up out of order. Therefore, if per-aggregate ordering is mandatory, consider blocking retries, version/sequence-aware consumer design, or deferring event application when a preceding event has not yet been processed.

Choosing a stable partition key like `orderId` ensures events for the same aggregate land in the same partition of each respective topic. However, retry topics can still alter processing order between waiting messages and newly arriving ones. A partition key does not automatically guarantee end-to-end ordering once messages traverse different retry topics.

Spring Kafka also provides blocking error handlers such as `DefaultErrorHandler` with backoff. Blocking mechanisms pause processing to wait for configured retries and may be suitable when per-partition ordering matters more than throughput. Choose a strategy based on ordering requirements, latency tolerance, and fault isolation needs.

## 6. Idempotency on Message Redelivery

A Kafka consumer can receive the same message multiple times. This happens when a consumer finishes side effects before committing its offset, during retries, or when a DLT is replayed. Therefore, listeners should be idempotent: receiving the same event again must not execute business side effects a second time.

A common approach is storing processed `eventId` values in the same transaction as business updates:

~~~java
@Transactional
public void reserveOnce(OrderConfirmed event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    inventory.reserveInDatabase(event.orderId());
    processedEvents.save(new ProcessedEvent(event.eventId()));
}
~~~

This is a conceptual example; `reserveInDatabase` represents data changes within the same transaction and storage boundary as the `ProcessedEvent` record. Ensure checking, updating business state, and recording `eventId` are atomic. If side effects call external systems, a database transaction cannot automatically roll back those external calls; use idempotency keys on target APIs or an appropriate outbox workflow. If two consumers process the same event concurrently, use a unique constraint or appropriate locking to avoid race conditions.

Idempotency is especially critical when reprocessing a DLT. A message might have already produced side effects on a prior attempt yet failed due to a subsequent step. Before replaying, determine which side effects already succeeded and ensure re-execution is safe.

## 7. Dead-Letter Topics and Operational Workflows

A DLT isolates messages that have exhausted retries or were routed directly to dead-letter per policy. A DLT keeps the main consumer moving while preserving failing messages for investigation.

A DLT workflow should include:

1. Capturing identifying metadata such as event ID, event type, source topic, partition, offset, exception, and failure timestamp.
2. Triggering alerts when DLT message counts rise or messages exceed allowable resolution time.
3. Investigating root cause: bad data, schema mismatch, dependency outage, configuration, permissions, or consumer bug.
4. Determining how far side effects progressed and how to replay safely.
5. After fixing the root cause, replaying messages via a controlled process and monitoring outcomes.

Do not delete DLT messages immediately after logging. The DLT holds data needed for investigation and recovery; establish clear retention policies, access controls, and operational procedures. Avoid automatically replaying the entire DLT before classifying errors, as data-invalid messages will fail again or cause repeated side effects.

## 8. Designing Retry Topics and Kafka Operations

Retry topics and DLTs are real topics in Kafka. Manage them as production resources:

- Establish consistent topic naming conventions by domain, consumer group, and retry purpose.
- Provision topics, partitions, replication factors, and ACLs intentionally through configuration management infrastructure.
- Ensure partition counts and routing keys align with the source topic's distribution strategy.
- Choose retention long enough that messages are not purged before investigation or recovery is possible.
- Restrict DLT read and replay permissions since messages may contain business data.
- Monitor consumer lag on the main topic, each retry topic, and the DLT.

Spring Kafka can automatically create retry topics depending on configuration, but production environments should manage topic creation deliberately. Do not assume every environment permits applications to auto-create topics or assigns suitable replication factors automatically.

## 9. Observing and Diagnosing Retries

Monitor at least the following metrics:

- Number of messages pending on the main topic and each retry topic.
- Consumer lag, wait time, and average processing time.
- Retry counts by event type, consumer group, and exception type.
- Number of messages moved to the DLT and age of the oldest message.
- Success rate after retries and final failure rate.
- DLT replay counts and post-replay outcomes.

Logs should include event ID, event type, correlation ID, topic, partition, offset, attempt, and exception class. Avoid logging full payloads if they contain sensitive data. Use correlation IDs to link event publishing in Spring Modulith with Kafka messages and consumer actions.

When retries spike, check dependency health, lag, partition assignments, and errors by exception type. If the same exception appears across multiple event types, the problem may lie in a shared dependency or consumer configuration. If only one event type fails, inspect its payload and dedicated handler logic.

## 10. When to Use Retry Topics

Retry topics fit well when consumers need asynchronous retries with meaningful delays and allowing newer messages to proceed ahead of failing ones is acceptable. They are also helpful when separating failing messages from the main stream and maintaining a DLT for investigation.

Do not treat retry topics as a universal solution for every failure. For configuration errors causing every message to fail, retry topics only add extra topics and latency. Under strict ordering requirements, non-blocking retries may be unsuitable. For failures in the step sending events from the application to Kafka, handle incomplete publications via Spring Modulith's mechanisms and the corresponding adapter.

## Conclusion

Retry topics help Spring Kafka retry messages that consumers fail to process on a backoff schedule and forward exhausted messages to a DLT. Classify errors, cap retries, design idempotent consumers, and evaluate impacts on message ordering. In a Spring Modulith system, combining retry topics with the Event Publication Registry along clear boundaries lets you track sending events to Kafka separately from consumer processing, enabling controlled recovery without losing visibility into failures.
