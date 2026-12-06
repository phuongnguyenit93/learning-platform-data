# `request.timeout.ms` and `delivery.timeout.ms`

## Objectives

A Kafka producer has multiple timeout layers because a record may have to wait for metadata, wait for batching, send a request to the broker, wait for acknowledgement, and retry on transient errors. Two settings that are frequently confused are `request.timeout.ms` and `delivery.timeout.ms`.

`request.timeout.ms` bounds how long the client waits for a response to a single request to the broker. `delivery.timeout.ms` bounds the total time the producer is allowed to complete or fail a record after `send()` returns. Understanding the exact scope of each timeout prevents premature retries, avoids overly long waits, and separates network errors from expired record delivery deadlines.

After this lesson, you will be able to:

- Distinguish a single-request timeout from a record delivery deadline.
- Explain the relationship among `request.timeout.ms`, `delivery.timeout.ms`, and `linger.ms`.
- Distinguish these two settings from `max.block.ms`, `Future.get(timeout)`, and transaction timeouts.
- Understand how retries are bounded by the delivery deadline.
- Recognize ambiguous outcomes when the broker appended a record but the acknowledgement was lost.
- Configure timeouts in Java Kafka Producer and Spring Kafka.
- Diagnose timeout errors using logs, callbacks, producer metrics, and experiments.

## 1. A record passes through multiple waiting intervals

When the application calls `producer.send(record)`, the record is not necessarily sent immediately. The producer may need metadata to locate the partition leader, wait for more records to form a batch, then send a Produce request and wait for the broker's response. If a transient error occurs, the producer can retry the request within the deadline.

```mermaid
flowchart TD
    A[Application calls send(record)] --> B[Wait for metadata / allocate buffer]
    B --> C[Record is enqueued]
    C --> D[Wait for batch: linger.ms]
    D --> E[Send request to broker]
    E --> F{Response before request timeout?}
    F -->|Yes, success| G[Complete record successfully]
    F -->|Yes, error| H{Error retriable?}
    F -->|No| H
    H -->|Yes| I{Delivery time left?}
    I -->|Yes| E
    I -->|No| J[Complete record with timeout error]
    H -->|No| K[Complete record with final error]
```

These two timeouts protect two different scopes:

- `request.timeout.ms`: how long a request already sent to a broker has to receive a response.
- `delivery.timeout.ms`: how long a record accepted by `send()` has for the producer to report success or failure.

A record can go through multiple requests/retries within one delivery deadline. Therefore `delivery.timeout.ms` is normally larger than `request.timeout.ms`.

## 2. `request.timeout.ms`: wait time for one request

`request.timeout.ms` is the maximum time the Kafka client waits for a response to a single request to the broker. If no response arrives before the timeout, the client retries if the request is retriable and time permits; if not retriable or retry conditions are exhausted, the request fails.

Configuration example:

```properties
request.timeout.ms=30000
```

With a value of 30,000 ms, the producer waits up to roughly 30 seconds for that request's response. This is not the maximum time from calling `send()` to record completion, because the record may also wait in a batch before sending and may require multiple request attempts.

### 2.1. What can prevent a request from receiving a response?

- Slow broker processing due to CPU, disk I/O, request queues, or slow replication.
- Network congestion, packet loss, or connection disruption.
- Broker restart, leader change, or partition temporarily having no leader.
- The broker processed the request, but the response was lost on its way back to the client.
- The producer connected to a broker that became unavailable or is transitioning leadership.

Upon timeout, the producer cannot always know that the broker did not process the request. In some cases the broker already appended the record, but the acknowledgement never reached the client. Therefore, a request timeout does not guarantee the record was not written.

### 2.2. Relationship with `replica.lag.time.max.ms`

Kafka documentation recommends setting `request.timeout.ms` larger than the broker's `replica.lag.time.max.ms` to reduce unnecessary producer retries when replication is slow. If the request timeout is too short relative to the time the broker needs to process and acknowledge the request, the client may retry while the earlier request was already handled.

Verify broker configuration and real network conditions before lowering request timeout. Do not use an extremely small value in production just to surface errors faster.

## 3. `delivery.timeout.ms`: deadline for a record

`delivery.timeout.ms` is the upper bound on how long the producer takes to report success or failure after the `send()` call returns. This deadline includes:

- Time the record waits in the accumulator/batch before being sent.
- Time waiting for broker acknowledgement if required by `acks`.
- Time spent on retries when encountering retriable errors.

The producer may report an error earlier than the deadline if it hits a non-retriable error, exhausts configured retries, or the batch containing the record hits an earlier expiration deadline.

Example:

```properties
delivery.timeout.ms=120000
```

The producer has up to about 120 seconds from when `send()` returns to complete the record. If the record already waited 5 ms for batching, the remaining time for requests and retries is slightly less than 120 seconds. If the broker returns a non-retriable error at second two, the producer does not wait the full 120 seconds to report the error.

### 3.1. Why is delivery timeout not a single-request timeout?

Suppose `request.timeout.ms=10.000` and `delivery.timeout.ms=45.000`. One request can wait up to roughly 10 seconds for a response. If the request fails in a retriable way, the producer can resend the request within the remaining delivery time. The producer reports the final result when:

- A successful acknowledgement arrives.
- A non-retriable error occurs.
- Retries are bounded and no attempts remain.
- The record delivery deadline expires.

Thus, a record can span multiple request timeouts before the delivery timeout ends. Actual retry attempts also depend on backoff, connectivity, leader metadata, batch state, and error type.

## 4. Relationship among the three main timeout settings

Kafka requires:

\[
\texttt{delivery.timeout.ms} \geq
\texttt{request.timeout.ms} + \texttt{linger.ms}
\]

Delivery timeout should be large enough to include at least one batch wait window and one request timeout. If set smaller than this sum, the producer may not have enough time for a single normal send; the configuration may be rejected at startup or fail operational goals.

Valid arithmetic relationship example:

```properties
linger.ms=5
request.timeout.ms=30000
delivery.timeout.ms=120000
```

With this configuration, the delivery deadline is greater than `30,000 + 5` ms. The remaining time leaves headroom for retries and other waits in the send lifecycle.

| Configuration | Scope | When counting starts | Effect upon expiration |
|---|---|---|---|
| `linger.ms` | Extra wait time to accumulate a batch | When the batch does not yet meet send conditions | Batch is sent once full or wait time expires |
| `request.timeout.ms` | One request to a broker | While the request is awaiting a response | Request may be retried or fail |
| `delivery.timeout.ms` | One record in the producer | After `send()` returns | Producer completes future/callback with an error if the record is not yet acknowledged |

Note: `linger.ms` is the configured maximum batching wait, not a fixed amount always added to latency. A batch can be sent early when full or when another send condition is met.

## 5. Distinguishing from `max.block.ms` and application-side timeouts

The producer has distinct timeouts for each layer. Do not increase one timeout to fix errors belonging to another layer.

| Timeout | Scope | Meaning |
|---|---|---|
| `max.block.ms` | Producer API call | Limits how long `send()` can block waiting for metadata or buffer allocation; not broker acknowledgement wait time. Execution time of application-supplied serializers/partitioners is not counted in this limit |
| `request.timeout.ms` | One broker request | Limits how long the client waits for that request's response |
| `delivery.timeout.ms` | One record | Limits how long the producer takes to report a result after `send()` returns |
| `Future.get(timeout)` | Application thread | Limits how long the thread calling `get()` waits on the future; does not cancel the in-flight record |
| HTTP/request timeout | Caller or API gateway | Limits how long the caller waits for the application's response; does not cancel the Kafka produce request |
| `transaction.timeout.ms` | One Kafka transaction | Limits how long a transaction may remain open before the coordinator can proactively abort it per configuration |

Example:

```java
Future<RecordMetadata> future = producer.send(record);
RecordMetadata metadata = future.get(5, TimeUnit.SECONDS);
```

If `get(5, SECONDS)` throws `TimeoutException`, it only means the application thread waited 5 seconds without receiving the result. The Kafka Future/request may still be in progress and complete later. Do not treat this as cancelling the record or concluding with certainty that the broker did not append the record.

Similarly, `max.block.ms` mainly applies before `send()` returns. `delivery.timeout.ms` starts counting after `send()` returns. Thus total call duration from the application's perspective can include blocking time inside `send()` plus record delivery time.

## 6. Retries and ambiguous outcomes

The producer automatically retries certain transient errors. Retry count is not the best way to cap total wait time; `delivery.timeout.ms` is the more appropriate overall deadline. Modern Kafka defaults `retries` to a very large value, while the delivery deadline bounds how long the producer attempts to deliver the record.

### 6.1. Request timeouts and retries

When a request does not receive a response on time, the client can retry if the error is retriable and delivery time remains. If the response was actually lost after the broker appended the record, retrying risks creating duplicates unless the producer has proper idempotence.

### 6.2. Idempotent producer

With `enable.idempotence=true`, Kafka uses producer ID, epoch, and sequence numbers to recognize retries within the same producer session, preventing duplicates caused by protocol retries. This is critical when producers encounter timeouts or network errors.

Idempotence does not mean every call the application makes to `send()` with the same payload is treated as one record. If the application receives an HTTP retry and calls `send()` again as a new operation, that is a new send. For critical business events, maintain a stable `eventId` and design idempotent consumers.

### 6.3. Delivery timeout expiration

When the deadline expires, the producer reports an error to the future/callback. However, in cases where the response was lost or timeout occurred after the broker appended the record, the application may not know for sure whether the record was written. Do not immediately create a new event with a different ID and resend it.

Proper handling steps:

1. Log `eventId`, topic, key, `client.id`, exception type, and send timestamp.
2. Distinguish transient errors, configuration errors, and non-retriable errors.
3. If retrying at the business layer, keep the same event ID or idempotency key.
4. Use consumer deduplication/unique constraints to prevent duplicate business effects.
5. Track send results and reconcile when the system cannot determine whether the record was appended.

## 7. Choosing timeouts by operational goals

Timeouts should be based on actual cluster latency, API requirements, and retry policy. Do not set all timeouts equal.

### 7.1. Applications prioritizing low latency

A synchronous API might only wait a few hundred milliseconds or a few seconds. However, the Kafka deadline does not have to equal the HTTP timeout. The application can return an `accepted` status after writing to an outbox, then publish asynchronously in the background. If the application must wait for Kafka acknowledgement before returning an HTTP response, design the time budget so the caller timeout does not fire before useful retry attempts complete.

### 7.2. Ingestion pipelines prioritizing resilience

For background ingestion, a longer delivery deadline can let the producer retry across a broker restart or leader election. Weigh queue sizes, pending data volume, memory pressure, and pipeline SLAs. An overly long deadline can leave many records pending for a long time and delay failure detection.

### 7.3. Producers writing critical data

Combine appropriate timeouts with:

- `acks=all` and `min.insync.replicas` aligned with durability requirements.
- `enable.idempotence=true` to handle protocol retries.
- Stable event IDs and consumer idempotency.
- Monitoring for request latency, retries, record errors, and buffer exhaustion.
- Outbox/transactional design when coordinating a database with Kafka.

Longer timeouts do not by themselves make data more durable. They only give the producer more time to attempt sending and wait for acknowledgement.

## 8. Java Kafka Producer configuration example

The following example uses `Properties` to configure the producer:

```java
import java.util.Properties;

import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "localhost:9092,localhost:9093,localhost:9094");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());

props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.LINGER_MS_CONFIG, 5);
props.put(ProducerConfig.REQUEST_TIMEOUT_MS_CONFIG, 30_000);
props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120_000);
props.put(ProducerConfig.MAX_BLOCK_MS_CONFIG, 60_000);
```

Check constraint:

\[
120000 \geq 30000 + 5
\]

The producer can wait up to 60 seconds in `send()` steps needing metadata/buffers before the API returns. After `send()` returns, the maximum delivery deadline is 120 seconds. Each Produce request has a maximum response wait of 30 seconds.

This is an illustrative configuration, not a recommendation for every cluster. Values must be validated against real broker latency, replication lag, network, and SLAs.

## 9. Spring Boot / Spring Kafka configuration

In Spring Boot, producer properties can be declared in `application.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092,localhost:9093,localhost:9094
    producer:
      acks: all
      properties:
        enable.idempotence: true
        linger.ms: 5
        request.timeout.ms: 30000
        delivery.timeout.ms: 120000
        max.block.ms: 60000
```

When using `KafkaTemplate`, distinguish the Kafka producer's timeouts from the application code's wait timeout:

```java
public RecordMetadata publishAndWait(String key, String value) {
    try {
        SendResult<String, String> result = kafkaTemplate
                .send("orders", key, value)
                .get(10, TimeUnit.SECONDS);
        return result.getRecordMetadata();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Thread interrupted", e);
    } catch (ExecutionException e) {
        throw new IllegalStateException("Kafka publish failed", e.getCause());
    } catch (TimeoutException e) {
        // Caller stopped waiting; Kafka send may still be processing.
        throw new IllegalStateException("Caller timed out waiting", e);
    }
}
```

`get(10, SECONDS)` is the deadline of the thread calling the method. It does not change `request.timeout.ms` or `delivery.timeout.ms` of the Kafka client. If a web API has a shorter timeout, an HTTP client disconnecting does not automatically cancel the in-flight Kafka send either.

With asynchronous APIs, you can return a `CompletableFuture` to the calling layer and apply a timeout at the proper API boundary. Make clear that such a timeout only controls the application response; Kafka publishing still follows the producer configuration.

## 10. Lab: observing timeouts

Practice on a local Kafka cluster or dedicated lab environment. Do not disrupt production brokers to test timeouts.

### 10.1. Recording normal send time

Create a producer with the configuration:

```properties
acks=all
enable.idempotence=true
linger.ms=5
request.timeout.ms=3000
delivery.timeout.ms=10000
max.block.ms=5000
```

The delivery timeout satisfies `10000 >= 3000 + 5`. Send a set of records and measure the time from when `send()` returns until the callback/future completes. In a healthy environment, records are typically acknowledged well before the deadline.

### 10.2. Observing request timeout

In the lab, simulate slow broker responses or lost connectivity to the broker. A network simulation tool such as Toxiproxy can be used if available in your test environment. Observe producer logs and callbacks/futures:

- A request may hit `request.timeout.ms`.
- The producer may retry if the error is retriable and delivery deadline remains.
- The final result may succeed after retry or fail when the deadline expires.

A simple disconnect can trigger a connection/disconnect error before the request timeout elapses; that is still a connection-layer error and does not necessarily demonstrate `request.timeout.ms` expiring. To test request timeout properly, simulate a broker not returning a response while the connection remains open.

### 10.3. Observing delivery timeout

Set a short delivery timeout in the lab and make the broker unable to acknowledge records within that window. The producer will complete records with an error when the delivery deadline expires, or earlier if a non-retriable error occurs.

Record:

| Observation | Value to record |
|---|---|
| `send()` call time | Start timestamp |
| `send()` return time | Marks start of delivery deadline |
| Request timeout | Configured value and number of request timeouts |
| Delivery timeout | Configured value and time callback reports error |
| Retry count | From producer logs/metrics |
| Record outcome | Success, timeout error, or non-retriable error |
| Possibility record was appended | Check topic/partition/offset or event ID if possible |

Do not conclude a record definitely does not exist just because the producer callback reported a timeout. Check the topic using a consumer or admin tool once the environment recovers.

### 10.4. Distinguishing caller timeout

Keep delivery timeout longer, but call `future.get(1, SECONDS)` in the application. If the caller times out after one second, the thread receives `TimeoutException` while the Kafka producer can continue sending. Compare the caller timeout timestamp with the callback completion timestamp to see the two independent deadlines.

## 11. Monitoring and diagnostics

When a producer experiences timeouts, inspect logs and metrics layer by layer.

| Symptom | Possibility | What to check |
|---|---|---|
| `send()` blocks long before returning | Missing metadata or full producer buffer | `max.block.ms`, metadata refresh, `buffer.memory`, broker throughput |
| Repeated request timeouts | Slow broker/network or unstable leader/replication | Request latency, network, broker request queue, ISR, and leader election |
| Delivery timeout | Record not acknowledged within overall deadline | `linger.ms`, request timeout, retry/backoff, broker errors, and delivery deadline |
| Immediate timeout on misconfigured topic/broker | Non-retriable error or invalid metadata | Topic existence, ACLs, serializers, partition leader, and broker logs |
| Producer retries rise but records eventually succeed | Transient errors within sufficient deadline | Watch retry rate and request latency to spot cluster degradation |
| Callback reports error but record exists in topic | Response may have been lost after broker append | Use event ID and reconcile; do not arbitrarily create a new event |
| HTTP request times out while Kafka callback arrives later | Caller timeout is shorter than Kafka send time | Design async/outbox API or appropriate timeout budgets |

Producer metrics to track include request latency, record retry rate, record error rate, request error rate, buffer available bytes, buffer wait time, and batch size. Exact metric names may vary by client version.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `request.timeout.ms` equal to `delivery.timeout.ms` | Leaves little or no headroom for batching and retries | Delivery timeout must be sufficiently larger than request timeout plus linger |
| Thinking request timeout is total record send time | Misunderstands multiple retries and batch wait time | Use delivery timeout to bound the entire send lifecycle |
| Setting delivery timeout too short | Producer fails before the cluster has time to recover | Choose deadline based on latency, replication, and SLA |
| Increasing request timeout to fix a full buffer | Does not address `send()` waiting for buffers/metadata | Check `max.block.ms`, buffer memory, and drain rate |
| Increasing delivery timeout to fix ACL/serializer errors | Non-retriable errors still fail immediately | Fix configuration or access permissions |
| Thinking `Future.get(timeout)` cancels the Kafka request | May resend while the old request is still completing | Treat as caller timeout; track future and use idempotency |
| Retrying at the business layer with a new event ID | Can create duplicate events | Keep event ID stable and deduplicate on the consumer |
| Setting timeouts very low to detect broker failures quickly | Unnecessary retries, extra load, and potential duplicates if non-idempotent | Measure latency and set request timeout above broker processing/replication time |

## 13. Timeout configuration checklist

- [ ] `request.timeout.ms` matches broker response time and replication lag.
- [ ] `delivery.timeout.ms >= request.timeout.ms + linger.ms`.
- [ ] Delivery deadline allows useful retry attempts without holding pending records too long.
- [ ] `max.block.ms` is sized separately for metadata and buffer allocation.
- [ ] HTTP/API timeouts and `Future.get(timeout)` are treated as caller deadlines, not Kafka send cancellations.
- [ ] Producer idempotence is enabled when protocol retry protection is needed.
- [ ] Stable event IDs and idempotent consumers handle ambiguous outcomes.
- [ ] Callback/future errors are logged with topic, key, event ID, and client ID.
- [ ] Metrics exist for request latency, retries, errors, buffer wait, and record delivery.
- [ ] Broker/network failures were tested in a lab environment before production rollout.

## 14. Self-check questions

1. At which stage of a Produce request does `request.timeout.ms` take effect?
2. Why can a record experience multiple request timeouts before the delivery timeout ends?
3. From what point does `delivery.timeout.ms` start, and which wait intervals does it include?
4. Why does Kafka require delivery timeout to be greater than or equal to request timeout plus linger?
5. How does `max.block.ms` differ from `delivery.timeout.ms`?
6. If `Future.get(1, SECONDS)` times out, does Kafka automatically cancel the record?
7. Why can a producer report a timeout even when the broker already appended the record?
8. Which kind of retry does the idempotent producer protect against? Why is a business event ID still needed?
9. When request timeouts occur repeatedly, which broker and network metrics should be checked?
10. Why does increasing timeouts not fix serializer or ACL errors?

## References

- [Apache Kafka 4.4 — Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/): definitions, scopes, and defaults of `request.timeout.ms`, `delivery.timeout.ms`, `linger.ms`, `max.block.ms`, and `retries`.
- [Apache Kafka — Producer API](https://kafka.apache.org/documentation/#producerapi): `KafkaProducer.send`, `Future`, callbacks, flush, and close.
- [Apache Kafka — Producer Metrics](https://kafka.apache.org/documentation/#producer_monitoring): metrics for monitoring request latency, retries, errors, and buffers.
- [Spring for Apache Kafka — Sending Messages](https://docs.spring.io/spring-kafka/reference/kafka/sending-messages.html): `KafkaTemplate`, send results, and `CompletableFuture`.

> `request.timeout.ms` controls response wait time for a single request; `delivery.timeout.ms` controls the overall deadline for the producer to report a record's outcome. Timeouts only govern waiting and retries, not whether the record was actually appended.
