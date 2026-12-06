# Handling ambiguous send outcomes on disconnection or expiration

## Lesson objectives

A producer can send a record to Kafka, the broker appends it to the partition, and the acknowledgement is lost on the return path. The application then receives a timeout or connection error without knowing whether the record was written. Blindly resending a new record can create duplicate events; treating the send as definitely failed and dropping it can lose events.

This scenario is called an *ambiguous send outcome*. This lesson helps distinguish errors where the send definitely did not occur, explicit broker rejections, and errors where it cannot be determined whether the record was appended. Learners will explore producer timeouts, internal retries, idempotent producers, event IDs, consumer deduplication, and transactional outboxes to design recoverable send flows.

After this lesson, learners will be able to:

- Explain why losing an acknowledgement does not prove a record was not written.
- Distinguish max.block.ms, request.timeout.ms, delivery.timeout.ms, and application-side Future timeouts.
- Classify send outcomes into acknowledged, definitively rejected, or unknown.
- Understand the protection scope of producer retries and idempotence.
- Design stable event IDs, consumer inbox/deduplication, and transactional outboxes.
- Handle asynchronous send outcomes with KafkaProducer and Spring Kafka.
- Choose a retry strategy without causing duplicate business side effects or breaking ordering.

## 1. Why can a send outcome be ambiguous?

The producer sends records over the network. The broker can receive the request, append the record to the log, and then send an acknowledgement back to the producer. If the connection drops after the broker appends but before the producer receives the acknowledgement, the two sides hold different information:

- The broker has written the record.
- The producer only sees a request with no response or a closed connection.

The producer cannot conclude with certainty that the record was not written solely from a socket timeout.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant P as Kafka Producer
    participant B as Broker
    App->>P: send(record)
    P->>B: Produce request
    B->>B: Append record to partition
    B--xP: Produce response lost
    P-->>App: Timeout / network exception
    Note over B,P: Broker has the record; producer does not know the outcome
    App->>P: Resend if application decides to retry
    P->>B: New Produce request
    B->>B: May append another entry
~~~

This is why a send can end with an exception while the record still exists in Kafka. An exception only indicates the producer did not receive a successful result within the deadline or protocol; it does not always prove the broker failed to append.

### 1.1. Three outcome states to distinguish

At the application layer, model send outcomes using three states:

| State | Meaning | Action |
|---|---|---|
| ACKNOWLEDGED | Producer received acknowledgement and metadata | Record topic, partition, offset; finalize send state |
| REJECTED | Evidence shows the request was rejected or failed before being accepted for sending | Fix data/permissions/config or route to error handling |
| UNKNOWN | Insufficient evidence to conclude whether the record was appended | Preserve event ID, reconcile, or retry via idempotent mechanism |

Do not lump every exception into REJECTED. Timeouts after a request has left the producer, disconnections while awaiting a response, or certain post-append errors can result in UNKNOWN.

Conversely, not every error is ambiguous. Pre-send serialization errors, invalid topics, or broker authorization errors are clear rejections. Classify based on the actual exception, root cause, and stage where it occurred.

### 1.2. Kafka has no API to query a request's status by event ID

Kafka does not provide a general API for a producer to ask a broker: "Was the request sending event ID X just now appended or not?" Offsets are only returned when the producer receives successful metadata. If the response is lost, the application may not know the entry's offset.

Therefore, to handle ambiguous outcomes, the application must carry a stable event identifier and design receivers to recognize duplicate records. You can use a consumer inbox, a unique constraint in the database, or a dedicated reconciliation flow.

## 2. Distinguishing producer timeouts

Kafka timeouts have different scopes. Confusing them easily leads to incorrect retry logic.

| Setting/timeout | Scope | What it does not mean |
|---|---|---|
| max.block.ms | How long send() can wait for metadata or buffer allocation before placing the record into the send pipeline | Not the broker acknowledgement wait time for the whole send |
| request.timeout.ms | How long the client waits for a response to a single request sent to the broker | Not the total maximum time across all retries |
| delivery.timeout.ms | Total maximum time the producer attempts to deliver a record, including batching, requests, and retries | Expiration does not prove the broker did not append the record |
| Future.get(timeout) | How long the application thread waits on the Future result | Timing out get() does not cancel the in-flight send inside the producer |

### 2.1. max.block.ms

When `producer.send(record)` is called, the producer may need to fetch metadata to find the partition leader or wait for free buffer space. `max.block.ms` bounds synchronous waiting at this stage.

If `send()` throws a timeout because it could not obtain metadata or allocate buffer space within the limit, the record was likely never enqueued in the producer's send queue. This differs from a request already sent over the network whose response was lost.

### 2.2. request.timeout.ms

This is the response wait limit for one request to the broker. If it expires, the producer can retry when the error is retriable and delivery time remains. A single request timeout does not necessarily terminate the overall send.

### 2.3. delivery.timeout.ms

This is the total time limit the producer spends trying to deliver a record. When it expires, the callback/Future can complete with an exception. If an earlier request was already appended by the broker while the response was lost, the application still lacks metadata to know the record's position.

### 2.4. Application-side Future wait timeout

Example:

~~~java
RecordMetadata metadata = producer.send(record).get(2, TimeUnit.SECONDS);
~~~

If `get()` throws `TimeoutException`, it only means the current thread waited two seconds without receiving the outcome. The producer may still be retrying and the Future may still complete later. A `get()` timeout does not remove the record from the producer buffer and does not prove the send failed.

Do not catch this timeout and immediately send a new `ProducerRecord` without a stable event ID and deduplication mechanism.

## 3. What do producer retries and idempotence protect?

The Kafka producer can automatically retry certain transient errors such as network glitches or leader changes. Internal retries are part of the send protocol; the application does not need to emit a new record for each retry.

### 3.1. Enabling the idempotent producer

Configuration example:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG, StringSerializer.class.getName());

props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120000);
props.put(ProducerConfig.REQUEST_TIMEOUT_MS_CONFIG, 30000);
~~~

The idempotent producer uses producer ID and sequence numbers so the broker recognizes retries of the same batch within a producer session. During protocol retries, the broker can avoid duplicate appends caused by lost acknowledgements.

In modern Kafka clients, idempotence is typically enabled by default in compatible configurations; declaring it explicitly in examples helps learners understand the requirements. When enabled, the producer needs compatible settings such as `acks=all`, retries, and a suitable `max.in.flight.requests.per.connection` limit. Check the documentation for your client version.

### 3.2. Idempotence does not solve all application-level resends

Idempotence protects retries of the same producer session under the Kafka protocol. It does not automatically recognize two independent `send()` calls as the same business event.

Example:

1. Application sends `OrderPaid` with event ID `evt-100`.
2. Broker appends the record, but the acknowledgement is lost.
3. Producer ends the send with a timeout.
4. Application restarts or creates a new producer and sends `OrderPaid` again as a new request.

The new send may be treated as a new record and appended again. Kafka producer idempotence does not replace business-layer event IDs and deduplication.

### 3.3. Role of acks and ISR

`acks` determines the acknowledgement level the producer requires:

| acks | Meaning | Notes |
|---|---|---|
| 0 | Do not wait for broker acknowledgement | No offset confirmation from broker |
| 1 | Wait for leader to confirm local append | Data can be lost if leader fails before other replicas replicate |
| all | Wait for acknowledgement conditions from ISR | Combine with `min.insync.replicas` to define minimum replication |

`acks=all` increases acknowledgement durability but does not completely eliminate the `UNKNOWN` state. If the broker appended the record and the response was lost, the producer still does not know the result. This setting lowers data-loss risk once acknowledged, while event IDs and deduplication handle business retries.

## 4. Designing stable event IDs

Every business event should have a stable identifier generated before the first send attempt. When retrying, the application must keep that exact ID.

Payload example:

~~~json
{
  "eventId": "evt-2026-000042",
  "eventType": "OrderPaid",
  "aggregateId": "order-42",
  "sequence": 7,
  "occurredAt": "2026-11-20T10:15:30Z",
  "data": {
    "orderId": "order-42",
    "amount": 125000
  }
}
~~~

The event ID can be placed in the payload, headers, or both. Headers allow middleware and tracing to read the ID without deserializing the payload; the payload ensures consumers and business storage retain the ID across format transformations.

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", orderId, payload);

record.headers().add(
    "event-id",
    eventId.getBytes(StandardCharsets.UTF_8)
);
~~~

Important rules:

- Generate the event ID once at the business boundary.
- Store the event ID alongside the data needed for retries.
- Do not generate a new ID on each retry.
- Use the ID as a unique key where consumers record processed events.
- If per-aggregate ordering is needed, keep keys and business sequences stable.

## 5. Consumer deduplication with the Inbox pattern

Consumers can receive the same event multiple times, especially when producers retry at the application layer or a consumer finishes processing without committing offsets. The Inbox pattern records processed event IDs in a database.

Table example:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Within a single database transaction, the consumer:

1. Attempts to insert the event ID into the inbox table.
2. If the insert succeeds, executes the business changes.
3. Commits both the inbox record and the business changes in the same transaction.
4. If the event ID already exists, skips repeating the business side effect.

Pseudocode:

~~~java
@Transactional
public void handle(OrderPaid event) {
    boolean firstDelivery = inboxRepository.insertIfAbsent(event.eventId());

    if (!firstDelivery) {
        return; // This event has already been processed previously.
    }

    orderRepository.markPaid(event.orderId(), event.amount());
}
~~~

`insertIfAbsent` must be implemented using a unique constraint or a conflict-handling insert statement appropriate for the database. Writing the inbox and updating business state must occur in the same transaction; if committed separately, the application could mark processed without updating business state or update business state without recording the deduplication marker.

An inbox does not automatically give exactly-once for every side effect. If the handler makes HTTP calls, sends emails, or updates a system outside the database transaction, add an idempotency key at the target service or a separate outbox for that side effect.

## 6. Transactional Outbox for the producer

A common case is an application updating a database and publishing a Kafka event. If the database write succeeds while the Kafka send fails, the two systems fall out of sync. If the Kafka send succeeds while the database rolls back, Kafka contains an event with no corresponding business change.

Transactional outbox closes this gap by writing both the business change and the event in the same database transaction. A separate relay reads the outbox and publishes to Kafka.

~~~mermaid
flowchart TD
    A[Business request] --> B[DB transaction]
    B --> C[Update business tables]
    B --> D[Insert outbox event with stable eventId]
    C --> E[Commit DB]
    D --> E
    E --> F[Outbox relay reads unsent events]
    F --> G[Publish to Kafka]
    G --> H{Acknowledgement received?}
    H -->|Yes| I[Mark outbox sent]
    H -->|Ambiguous| J[Keep pending/unknown state]
    J --> F
~~~

If the relay sends a record and loses the acknowledgement, it can resend the same outbox row with the same event ID. The consumer inbox recognizes the duplicate and does not execute the business logic twice.

Outbox does not make Kafka sending end-to-end exactly-once across every layer. It guarantees that the database change and event-publishing intent commit atomically; the relay may still deliver more than once, so consumers still require idempotency.

### 6.1. Suggested outbox schema

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    published_at TIMESTAMP NULL,
    status VARCHAR(20) NOT NULL
);
~~~

A relay can pick `PENDING` rows, publish with `aggregate_id` as the key and `event_id` in headers/payload, then update status upon receiving acknowledgement. If the outcome is ambiguous, the row should be kept for retry or reconciliation per policy. Do not delete a row merely because a single send timed out.

## 7. Handling send results in KafkaProducer

The example below illustrates a callback. On success, the application stores metadata. On exception, the application saves the event ID and error for the coordination layer to classify; the callback does not decide on its own to send a new record.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executor;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;

public class ReliablePublisher {

    private final KafkaProducer<String, String> producer;
    private final SendResultStore resultStore;
    private final Executor resultExecutor;

    public ReliablePublisher(
            KafkaProducer<String, String> producer,
            SendResultStore resultStore,
            Executor resultExecutor) {
        this.producer = producer;
        this.resultStore = resultStore;
        this.resultExecutor = resultExecutor;
    }

    public void publish(String eventId, String orderId, String payload) {
        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", orderId, payload);

        record.headers().add(
            "event-id",
            eventId.getBytes(StandardCharsets.UTF_8)
        );

        producer.send(record, (metadata, exception) ->
            resultExecutor.execute(() -> {
                if (exception == null) {
                    resultStore.recordAcknowledged(
                        eventId,
                        metadata.topic(),
                        metadata.partition(),
                        metadata.offset()
                    );
                    return;
                }

                // Store outcome and cause for the coordination layer to classify.
                // Do not send a new record directly inside the callback.
                resultStore.recordNeedsReview(
                    eventId,
                    exception.getClass().getSimpleName(),
                    exception.getMessage()
                );
            })
        );
    }
}
~~~

`SendResultStore` and `Executor` are application abstractions, not Kafka APIs. The executor in the example should have a bounded queue and rejection handling; avoid doing blocking database I/O directly on the producer's I/O thread. If state cannot be saved because the database or executor fails, emit logs/metrics and ensure recovery from the outbox or durable source.

### 7.1. Classifying errors at the coordination layer

Inspect the exception class, cause chain, and failure stage:

| Error group | Example | Typical conclusion |
|---|---|---|
| Pre-send data errors | Serializer fails to serialize value | REJECTED; fix payload or serializer |
| Authentication/authorization errors | Topic authorization denied | REJECTED; fix ACLs/credentials |
| Explicit config/topic errors | Invalid topic or request | REJECTED; fix configuration |
| Transient errors retried by producer | Leader change or brief network issue | Let producer retry within delivery window |
| Broker returns NotEnoughReplicasAfterAppend | Broker indicates record was appended but ISR could not satisfy ack | UNKNOWN/needs review; do not assume definitely unwritten |
| Broker returns NotEnoughReplicas before append | ISR did not meet minimum requirement at check time | Usually REJECTED for this write attempt; check ISR state |
| Disconnection after request may have reached broker | Response timeout, connection reset | UNKNOWN; preserve event ID and reconcile/retry idempotently |
| delivery.timeout.ms expired | Producer ran out of delivery time | Possibly UNKNOWN; do not infer definitely not appended |

This list is a classification guide, not a rigid mapping for every exception. Some exceptions like replica errors can arise at different stages; examine the specific error details and broker response semantics. When evidence is insufficient, pick UNKNOWN instead of assuming failure.

## 8. Handling send results in Spring Kafka

In Spring Kafka 3.x, `KafkaTemplate.send()` returns `CompletableFuture<SendResult<K,V>>`. Completion can be handled as follows:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>("orders", orderId, payload);

record.headers().add(
    "event-id",
    eventId.getBytes(StandardCharsets.UTF_8)
);

kafkaTemplate.send(record).whenCompleteAsync((result, exception) -> {
    if (exception != null) {
        sendResultService.recordNeedsReview(
            eventId,
            exception.getClass().getSimpleName(),
            exception.getMessage()
        );
        return;
    }

    RecordMetadata metadata = result.getRecordMetadata();
    sendResultService.recordAcknowledged(
        eventId,
        metadata.topic(),
        metadata.partition(),
        metadata.offset()
    );
}, sendResultExecutor);
~~~

`sendResultExecutor` is an application-managed executor. Using a dedicated executor moves completion processing off the producer's send-completion thread. The executor needs a bounded queue and overload policy; do not use an unbounded thread pool in high-load systems.

In Spring Kafka 2.x, `KafkaTemplate.send()` typically returns a `ListenableFuture`; its callback API differs from 3.x `CompletableFuture`. Check your dependency version before applying the code.

When `CompletableFuture` completes exceptionally, it does not mean every error is UNKNOWN. Apply the same classification principles as above. Do not generate a new event ID when retrying an outbox event.

## 9. Safe retries and preserving ordering

Retries can occur at multiple layers:

- Kafka producer retries requests internally.
- Application retries after a callback/Future fails.
- Outbox relay retries unacknowledged rows.
- Consumer retries business processing.

Designate a primary retry owner for each stage to avoid multiplying attempts across layers. Let the internal producer handle transient errors within `delivery.timeout.ms`; business retries should keep a stable event ID and apply limits/backoff.

### 9.1. Backoff and retry limits

When the application must retry, use exponential backoff with jitter and cap the number of attempts/duration. Avoid tight immediate retry loops that add load right when the broker or network is struggling.

Illustrative retry schedule:

| Attempt | Base wait time |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |

Add random jitter and cap the ceiling according to business SLAs. This table is only an example; pick parameters based on timeouts, load, and actual recovery times.

### 9.2. Preserving per-aggregate order

If multiple events for the same aggregate must stay in order:

- Use the same key, e.g., `orderId`, so events go to the same partition.
- Attach a monotonically increasing business sequence/version to the payload.
- Retry with the same event ID and same key.
- Avoid publishing a later event ahead of an earlier event whose outcome is still UNKNOWN.
- If parallelism is needed, coordinate by aggregate key rather than letting the same aggregate run concurrently without control.

Deduplication removes duplicate effects, yet does not automatically fix out-of-order delivery. Consumers may receive sequence 8 before sequence 7 if the application replays improperly; consumers must validate sequence/version if business logic requires it.

### 9.3. Do not use a dead-letter queue as proof of non-delivery

A dead-letter topic is useful for records that fail consumer processing or are rejected by policy. However, an UNKNOWN producer send outcome should not be sent to a dead-letter queue as if the record were proven absent. Persist the ambiguous state and use the event ID to reconcile.

## 10. Kafka transactions and exactly-once boundaries

Kafka transactions can coordinate writing across multiple topics and committing consumer offsets within one Kafka transaction. For consume-transform-produce, the producer has a `transactional.id`, the consumer reads `read_committed`, and input offsets are sent into the transaction.

Transactions prevent downstream consumers from seeing records from uncommitted or aborted transactions. They do not automatically create distributed transactions between Kafka and an external database.

When the outcome of `commitTransaction()` is unclear due to a lost connection, the application should not guess whether the transaction committed or aborted and blindly replay external side effects. Follow the transactional producer recovery flow in the Kafka version documentation, keep `transactional.id` stable for the same logical producer, and let a new producer initialize/fence the old producer when necessary. For database side effects, continue using outbox/inbox or target-system idempotency.

Exactly-once in Kafka does not mean the entire business system executes every side effect once. Guarantee boundaries must be stated clearly: across Kafka topics, between consumer offsets and output topics, or between Kafka and an external database/service.

## 11. Observing and operating the UNKNOWN state

Applications should persist a reconcilable send record:

| Field | Purpose |
|---|---|
| event_id | Stable identifier across all retries |
| aggregate_id | Preserves key and per-entity ordering |
| topic | Target topic |
| status | PENDING, ACKNOWLEDGED, REJECTED, or UNKNOWN |
| attempt_count | Number of send attempts requested by the application |
| last_error | Last exception and cause |
| partition, offset | Metadata upon acknowledgement |
| created_at, updated_at | Creation and last update timestamps |

Metrics to monitor:

- Count of events in UNKNOWN state.
- Maximum age of UNKNOWN events.
- Timeout and connection reset rates.
- Producer retry rate and delivery timeout rate.
- Retry counts by event ID.
- Count of events deduplicated on the consumer.
- Outbox backlog and latency from event creation to acknowledgement.

Alert when UNKNOWN persists beyond SLA or outbox backlog grows continuously. Do not delete UNKNOWN records merely because time has passed; maintain an explicit retry/reconciliation policy and keep audit trails.

## 12. Procedure for handling disconnection or timeout

When a producer encounters an ambiguous error, follow this sequence:

1. **Keep the event ID unchanged:** do not create a new ID for the same business event.
2. **Record state:** save the exception, timestamp, topic, key, and attempt; without metadata, mark UNKNOWN when failure cannot be proven.
3. **Let the producer finish internal retries:** do not issue another request immediately while the producer is still handling the original send.
4. **Classify the error:** separate clear serialization/authorization errors from network timeouts or delivery timeouts.
5. **Apply controlled retries:** backoff, jitter, time bounds, and reuse the event ID.
6. **Deduplicate on the consumer:** use an inbox/unique constraint so duplicate entries do not repeat side effects.
7. **Reconcile:** track the event ID in the consumer/inbox or durable store; if unconfirmed, retry via an idempotent policy.
8. **Preserve ordering:** do not allow a later event for the same aggregate to overtake an earlier UNKNOWN event if business order is required.

## 13. Labs and self-check questions

### Exercise 1: Simulating lost acknowledgement

1. Use a lab environment with a Kafka broker and Java producer.
2. Send a record with a fixed event ID and `enable.idempotence=true`.
3. Observe callbacks and metadata when the connection is stable.
4. In a controlled test environment, induce a network fault after the request may have reached the broker.
5. Record the exception, producer state, and records observed by the consumer.
6. Explain why a timeout does not prove the record was not appended.

Do not cut networks or kill brokers in production.

### Exercise 2: Deduplicating with Inbox

1. Create an inbox table with unique key `event_id`.
2. Send two records with the same event ID and same payload.
3. Consumer processes within a database transaction.
4. Verify business changes are applied only once.
5. Try stopping the consumer after database commit but before offset commit; observe the record being re-read and deduplication working.

### Exercise 3: Transactional Outbox

1. Create business and outbox tables.
2. Within one database transaction, update an order and insert an event into the outbox.
3. Relay publishes the event with a stable event ID.
4. Simulate the relay receiving a timeout after sending.
5. Retry the same outbox row and verify the consumer inbox drops the duplicate.

### Self-check questions

1. Why can a broker have already appended a record while the producer still receives a timeout?
2. How does `max.block.ms` differ from `delivery.timeout.ms`?
3. When can `max.block.ms` expire before a record enters the send pipeline?
4. Which retries does producer idempotence protect, and which does it not?
5. Why must an event ID remain unchanged across retries?
6. Which side effects must the inbox share a database transaction with?
7. How does an outbox bridge the gap between a database commit and Kafka publish?
8. Why does deduplication not automatically guarantee ordering?
9. What does `acks=all` help with, and why can an UNKNOWN outcome still happen?
10. How does Kafka transaction exactly-once differ from exactly-once with an external database?

By distinguishing clear rejections from UNKNOWN outcomes, applications can retry in a controlled way, preserve stable event IDs, and use inbox/outbox patterns to protect business logic from duplicate side effects when Kafka connectivity is unstable.
