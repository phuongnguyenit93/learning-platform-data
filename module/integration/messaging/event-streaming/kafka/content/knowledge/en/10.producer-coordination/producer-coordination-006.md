# retries, retry.backoff.ms, and retriable errors

When a producer sends records to Kafka, some errors are only transient: a partition leader just changed, the network is flaky, or the broker does not yet have enough replicas in ISR to acknowledge the write. The Kafka producer can automatically resend requests when encountering errors marked as retriable. The settings **retries**, **retry.backoff.ms**, **retry.backoff.max.ms**, **request.timeout.ms**, and **delivery.timeout.ms** work together to control this behavior.

Retries help the send pipeline survive short disruptions, but they do not make all errors disappear and do not guarantee the application will never produce duplicate records. You must distinguish transient errors from configuration/data errors, understand delivery time bounds, enable idempotence when appropriate, and avoid creating an uncontrolled retry loop at the business layer.

## 1. Why does the producer need retries?

The producer sends records to the partition leader broker. Along the way, several issues can occur:

- The leader broker stops or the partition just elected a new leader.
- The network connection resets or the response is lost.
- The broker processes the request slower than request.timeout.ms.
- ISR drops below min.insync.replicas, causing the broker to temporarily reject writes with acks=all.
- The cluster is overloaded and cannot respond within the expected time.

Some situations self-recover within milliseconds or seconds. Producer retries let the client continue sending without forcing the application to detect every leader election or transient network error itself.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant P as Kafka Producer
    participant L as Broker leader
    participant F as Follower
    App->>P: send(record)
    P->>L: ProduceRequest
    L-->>P: Transient error / timeout
    Note over P: Wait retry.backoff
    P->>L: Resend request
    L->>F: Replication
    F-->>L: Replica catches up
    L-->>P: Successful ProduceResponse
    P-->>App: Callback / Future succeeds
~~~

The producer manages retries internally for errors the client considers retriable. The application normally only receives the final outcome: send succeeded, or send failed after exhausting retry/time limits.

## 2. Distinguishing retriable errors from errors retries cannot fix

Not every exception should be retried. Errors can be grouped by cause:

| Error group | Examples | Action |
|---|---|---|
| Transient leader/metadata errors | NOT_LEADER_OR_FOLLOWER, UNKNOWN_TOPIC_OR_PARTITION during metadata changes | Client refreshes metadata and retries via Kafka's mechanism |
| Network or timeout errors | NetworkException, RequestTimedOutException | Retry with backoff; also check broker and network if prolonged |
| Replicas not yet meeting write conditions | NOT_ENOUGH_REPLICAS, NOT_ENOUGH_REPLICAS_AFTER_APPEND | Can retry as ISR recovers; check replication and min.insync.replicas |
| Invalid data | SerializationException, RecordTooLargeException | Fix data, serializer, or size limits; retrying unchanged will not resolve it |
| Authorization/configuration errors | TopicAuthorizationException, ClusterAuthorizationException, invalid topic name | Fix ACLs, configuration, or topic name |
| Version/protocol errors | Unsupported API or version | Align client/broker versions and compatible settings |

Exact exception names and retriability depend on Kafka client/broker versions and request state. The Kafka client classifies errors using retriable exception types; do not assume every KafkaException is retriable.

### A retriable error does not mean the previous attempt definitely did not write

An important scenario: the leader appended the record, but the response did not reach the producer. The producer only sees a timeout and cannot be sure whether the record was written. If resent as a new record, two records with the same content could appear.

NOT_ENOUGH_REPLICAS_AFTER_APPEND must also be understood carefully: the record may already have been appended at the leader before ISR conditions ceased to satisfy the acknowledgement level. Do not infer that receiving an error means the record does not exist in the log.

## 3. Configurations controlling retries

| Configuration | Role |
|---|---|
| retries | Number of times the producer may retry a failed request due to a retriable error |
| retry.backoff.ms | Initial wait interval between retries |
| retry.backoff.max.ms | Upper bound on the backoff interval when the client supports exponential backoff |
| request.timeout.ms | Maximum time the producer waits for a response to a single request |
| delivery.timeout.ms | Total time limit from when send() returns until the record is acknowledged or fails |
| linger.ms | Time the producer may wait to accumulate more records into a batch before sending |
| enable.idempotence | Enables duplicate protection for retries at the producer protocol level |
| acks | Level of acknowledgement the producer requires from the broker |

### retries

retries limits the number of retry attempts on retriable errors. Increasing this value does not guarantee a record will eventually succeed: delivery time is still bounded by delivery.timeout.ms.

In modern Kafka clients, the default value can be very large so retries continue within the delivery time bound. Defaults vary by version, so check the configuration of the exact Kafka client in use instead of copying numbers from another environment.

### retry.backoff.ms and retry.backoff.max.ms

retry.backoff.ms prevents the producer from hammering the broker with continuous requests while the broker is failing. Some client versions support increasing backoff progressively after failures, up to retry.backoff.max.ms.

Configuration example:

~~~properties
retry.backoff.ms=100
retry.backoff.max.ms=1000
~~~

These are example values, not fixed recommendations for every system. If backoff is too low, the producer may add load while the cluster is recovering. If too high, records wait longer even after the error clears. Choose values based on expected outage duration and business latency requirements.

### request.timeout.ms and delivery.timeout.ms

These two settings cover different scopes:

- request.timeout.ms limits how long to wait for a response to a single request.
- delivery.timeout.ms limits the total time to deliver a record, including batch waiting, request attempts, and retry backoffs.

delivery.timeout.ms is the final bound of a send attempt. When this time expires, the producer completes the record with a timeout error even if retries remain. Thus, increasing retries alone without checking the delivery timeout may not change the outcome.

Kafka requires delivery.timeout.ms to be no smaller than the sum of request.timeout.ms and linger.ms. Verify the configuration constraints of the client version you are using.

## 4. Relationship among retries, acks, and replication

Retries only help when the broker can recover and write conditions can become valid again. For important data, producers often combine:

~~~properties
acks=all
enable.idempotence=true
retries=2147483647
max.in.flight.requests.per.connection=5
delivery.timeout.ms=120000
request.timeout.ms=30000
retry.backoff.ms=100
retry.backoff.max.ms=1000
~~~

The values above are illustrative examples. Verify compatibility with your client version, latency SLA, replication factor, and cluster min.insync.replicas.

acks=all requires the leader to wait for replicas in ISR to acknowledge according to Kafka's mechanism. If ISR falls below min.insync.replicas, the broker can reject writes. Retries only succeed if ISR recovers within the delivery timeout. If the broker cannot recover in time, the producer still returns an error.

Do not simply increase retries to mask replicas repeatedly losing sync. Monitor ISR shrink/expand, replication lag, broker availability, and write errors.

## 5. Idempotent producer makes retries safer

When the producer enables enable.idempotence=true, Kafka assigns a producer ID and the client sends sequence numbers per partition. The broker uses this information to recognize retried batches and avoid re-appending a batch that was already accepted.

Idempotence solves the case where the producer does not receive a response and has to resend the same batch via Kafka's retry mechanism. It does not automatically eliminate:

- The application calling publish twice for the same event.
- Two independent producers emitting the same business event.
- A consumer reprocessing a record after a restart or rebalance.
- The application creating a new ProducerRecord to retry after the previous send exceeded delivery timeout.

In modern Kafka clients, idempotence is compatible with up to 5 in-flight requests per connection. With idempotence disabled, retries combined with multiple in-flight requests can alter order: a later batch is written first while an earlier batch fails and is then retried.

If the business requires deduplication at the business level, use a stable event ID and design an idempotent consumer. Producer idempotence is a delivery-protocol guarantee, not a substitute for unique keys or transactions in the target system.

## 6. Ordering when the producer retries

Suppose a producer sends two batches, A then B, to the same partition:

1. A encounters a transient error.
2. B is successfully written by the broker.
3. A is retried and written after B.

If the producer does not have idempotence enabled and allows multiple in-flight requests, the written order may differ from the order the application sent. This is especially dangerous when two records represent consecutive state transitions of the same entity.

To reduce this risk:

- Enable the idempotent producer with compatible settings.
- Use a stable key so events for the same entity go to the same partition.
- Do not add application-layer retries while the producer is still managing the original send.
- If a business retry is needed after a final send failure, use an event ID/version and control replay order.

Idempotence helps preserve ordering during retries within a single producer session under Kafka's mechanism. It does not establish ordering across multiple independent producers or across multiple topics.

## 7. Configuring retries in Java Kafka Producer

Example creating a producer with String key and String value:

~~~java
import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;

Properties properties = new Properties();
properties.put("bootstrap.servers", "localhost:9092");
properties.put(
    "key.serializer",
    "org.apache.kafka.common.serialization.StringSerializer"
);
properties.put(
    "value.serializer",
    "org.apache.kafka.common.serialization.StringSerializer"
);
properties.put("acks", "all");
properties.put("enable.idempotence", true);
properties.put("retries", Integer.MAX_VALUE);
properties.put("max.in.flight.requests.per.connection", 5);
properties.put("delivery.timeout.ms", 120_000);
properties.put("request.timeout.ms", 30_000);
properties.put("retry.backoff.ms", 100);
properties.put("retry.backoff.max.ms", 1_000);

KafkaProducer<String, String> producer =
    new KafkaProducer<>(properties);
~~~

In a real application, manage the producer lifecycle via dependency injection or a shared bean rather than creating a new producer for every record. The producer must be closed properly on application shutdown to flush pending records within an appropriate timeout.

## 8. Configuring in Spring Boot and Spring Kafka

Producer properties are configured through `spring.kafka.producer.properties`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      acks: all
      retries: 2147483647
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        delivery.timeout.ms: 120000
        request.timeout.ms: 30000
        retry.backoff.ms: 100
        retry.backoff.max.ms: 1000
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
~~~

Example sending records with `KafkaTemplate`:

~~~java
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public void publish(OrderCreated event) {
        kafkaTemplate
            .send("orders.events", event.orderId(), event)
            .whenComplete((result, exception) -> {
                if (exception != null) {
                    // The producer has already applied internal retries before completing the future.
                    // Record the final error and classify the cause.
                    return;
                }

                var metadata = result.getRecordMetadata();
                // Record topic, partition, and offset on successful send.
            });
    }
}
~~~

In modern Spring Kafka versions, `KafkaTemplate.send` returns a `CompletableFuture`. Older versions may use `ListenableFuture`. The future completes after the producer client finishes the send attempt, including internal retries; callbacks are not the place for unbounded automatic retries.

## 9. When are application-layer retries needed?

Usually, let the Kafka producer handle retries for transient request errors. Application-layer retries should only be used when there is a clear business reason, for example:

- Needing to wait for a dependency outside Kafka to recover before recreating an event.
- The send ended with a final error and the application has durable event storage for replay.
- There is a workflow to fix data or schema before trying again.

If using application retries, you must:

1. Limit the number of retries and total retry duration.
2. Use exponential backoff with jitter to avoid many instances retrying simultaneously.
3. Use a stable event ID to identify replay attempts.
4. Persist send state durably, such as via a Transactional Outbox.
5. Ensure consumers can process idempotently when the same event is replayed.
6. Distinguish transient errors from permanent errors; do not retry serialization, authorization, or oversized-record errors forever.

Do not call `KafkaTemplate.send` recursively inside a callback without limits. When the cluster is failing, this can create multi-layer retry loops, increasing load and exhausting application threads or memory.

## 10. Transactional Outbox and safe replay

If an application must persist business changes to a database and publish a Kafka event, the database commit can succeed while the Kafka send fails. If retries only live in memory, an application restart can lose events that still need to be published.

Transactional Outbox closes this gap:

1. Within the same database transaction, save the business change and an outbox record.
2. A relay reads unpublished outbox records and publishes them to Kafka.
3. When Kafka acknowledges success, the relay marks the outbox record as sent.
4. If the relay stops before marking it, the record may be resent; consumers must be idempotent by event ID.

Outbox does not turn Kafka and the database into an automatic distributed transaction. It ensures events to be published are persisted durably alongside business changes and enables controlled retries across restarts.

## 11. Which errors to retry and which to stop?

| Situation | Producer internal retry | Application action |
|---|---|---|
| Leader just changed | Client usually refreshes metadata and retries | Monitor if error persists |
| Short network timeout | Client retries per configuration | Check connectivity if delivery timeout expires |
| ISR temporarily short of replicas | Can retry | Investigate replication if recurring |
| SerializationException | Cannot be fixed by retrying the same data | Fix serializer or payload; record error for handling |
| Authorization failure | Retrying will not fix permissions | Grant proper permissions and check principal |
| RecordTooLargeException | Retrying does not make the record smaller | Reduce payload or adjust limits in a controlled manner |
| Misconfigured topic/partition | Should not retry forever | Fix topic or metadata/config |
| Delivery timeout expired | Send attempt failed on the client | Record unacknowledged event; replay using ID/idempotence mechanism |

Upon receiving a final error, the producer cannot always prove the record was never appended. If the response was lost after the broker wrote successfully, the client-side outcome may be uncertain. Therefore, replay must be designed to tolerate potential duplicates.

## 12. Testing retry behavior

Do not test only when brokers are healthy. Test controlled failure scenarios:

- Shut down the leader broker during sending and restart it.
- Briefly disrupt the client-to-broker network connection.
- Temporarily drop ISR below min.insync.replicas and then restore the follower.
- Send a record larger than the limit to confirm errors are not retried pointlessly.
- Send unserializable data to confirm the error occurs on the client side.
- Observe that callbacks/futures only complete after the producer finishes retrying.
- Check ordering of records with the same key when the producer retries.
- Verify that event IDs allow consumers to deduplicate replays at the business layer.

In test environments, use dedicated brokers/containers and network fault injection. Do not induce failures by stopping shared or production cluster brokers.

## 13. Monitoring retries in operations

Useful signals:

- Record send rate and record error rate.
- Request latency, request timeouts, and delivery timeouts.
- Retry count or request retry rate if the client exposes corresponding metrics.
- Batch size, request queue time, buffer available bytes, and producer throttle time.
- ISR shrink/expand, replication lag, and broker availability.
- Rate of events replayed from the outbox and duplicate events skipped by consumers.

Exact metric names vary by Kafka client version and metrics exporter. Check the actual metrics of your running client, then build dashboards covering send, request, retry, buffer, and broker health groups.

If retries spike suddenly, look for the root cause at the broker, network, or replication layer. Increasing retries/backoff only changes how the client reacts; it does not fix a cluster losing serving capacity.

## 14. Configuration and error-handling checklist

- retries is large enough for expected retry attempts while still bounded by delivery.timeout.ms.
- retry.backoff.ms is not so low that it floods a failing broker with requests.
- retry.backoff.max.ms fits the client version and desired recovery window.
- request.timeout.ms fits cluster latency.
- delivery.timeout.ms meets SLAs and satisfies the request.timeout.ms + linger.ms constraint.
- enable.idempotence=true when duplicate protection against producer retries is needed.
- acks and min.insync.replicas are chosen according to durability requirements.
- max.in.flight.requests.per.connection is compatible with idempotence and ordering requirements.
- Serialization, authorization, and invalid-data errors are not retried indefinitely.
- Application-layer retries have limits, backoff, event IDs, and durable persistence.
- Metrics and logs exist to distinguish transient retries from final failures.

## Conclusion

retries sets the number of retry attempts, retry.backoff.ms sets the initial wait interval, and retry.backoff.max.ms caps progressive backoff on clients that support it. request.timeout.ms bounds a single request, whereas delivery.timeout.ms bounds the entire duration the producer attempts to deliver a record. When the delivery timeout expires, the producer returns an error even if retry attempts remain.

Retries work best when combined with an idempotent producer, appropriate acks, and proper replication. Let the producer handle transient request errors, classify permanent errors, and only add business retries when you have event IDs, durable storage, and duplicate-handling mechanisms. Monitoring retries alongside broker/ISR health helps distinguish brief self-healing disruptions from cluster issues requiring intervention.
