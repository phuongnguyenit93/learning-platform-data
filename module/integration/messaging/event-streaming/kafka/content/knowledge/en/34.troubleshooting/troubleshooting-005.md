# Send timeouts, buffer exhaustion, and uncertain write outcomes

A Kafka producer accepts records from the application, accumulates them into buffers, sends them in batches to brokers, and waits for responses according to delivery settings. When brokers slow down, networks jitter, or traffic spikes abruptly, applications can experience timeouts, full buffers, or uncertainty about whether a record was written. This is a dangerous class of failure because a failed send on the application side does not always mean the record never reached Kafka.

This lesson belongs to the **Troubleshooting** chapter of the **KAFKA** module. The goal is to properly distinguish timeout types, find why the producer cannot drain its buffer, handle uncertain write outcomes, and configure Java/Spring Kafka so the system withstands load and network errors.

## 1. Distinguishing the three timeout types

Before changing configuration, determine which stage timed out. A Kafka producer has multiple time limits with distinct meanings.

| Symptom | When it occurs | Meaning |
|---|---|---|
| `send()` throws `TimeoutException` before returning a future | Producer waited for metadata or buffer allocation longer than `max.block.ms` | Call failed to enqueue the record into the send pipeline; check metadata and buffer pressure |
| Send future completes with `TimeoutException` | Record entered the accumulator, but delivery did not finish within `delivery.timeout.ms` | Application did not receive a success acknowledgement; write outcome may be uncertain |
| `Future.get(timeout)` throws `TimeoutException` | Application thread waited on the future longer than its own timeout | Only the caller thread's wait expired; the producer may still continue sending and the future may still complete later |

These three situations cannot be handled the same way. In particular, do not automatically resend a record simply because the caller thread timed out waiting on a future.

### max.block.ms

`send()` is an asynchronous API once the record is accepted, yet the `send()` call itself can still block in certain scenarios. The producer needs metadata to determine the partition and buffer space to store the record. If metadata is not ready or the buffer has no free space, the producer waits up to `max.block.ms`.

If this wait expires before `send()` returns, the application receives an exception directly at the call site. This is an error during record acceptance into the producer. Inspect metadata connectivity, topic/partition readiness, and buffer state; do not confuse it with timing out while waiting for a broker to acknowledge a sent record.

### request.timeout.ms

This is how long the producer waits for a response to a single request sent to a broker. A request can fail due to a slow broker, packet loss, broker overload, or response latency exceeding the limit. The producer can retry according to its retry policy if the record is still within its delivery deadline.

`request.timeout.ms` is not the total maximum time for the entire record. A record can go through multiple requests and retries before the final result is reported to the application.

### delivery.timeout.ms

This is the total time limit for the producer to report success or failure for a record after `send()` accepts it. This window covers batch waiting, request time, and retries. When the limit expires, the producer completes the future with an error.

If the broker already wrote the record but the ACK response was lost or delayed, the producer cannot know the outcome for sure. Thus, delivery timeout is a client-side delivery bound, not definitive proof that the broker did not store the record.

### Timeout waiting on the future in the application

For instance, an application calls `future.get(2, TimeUnit.SECONDS)` while `delivery.timeout.ms` is set to 120 seconds. If two seconds pass, `Future.get()` throws `TimeoutException` to the waiting thread. That does not cancel the Kafka producer's request and does not prove the record failed.

Clearly distinguish timeouts reported by the Kafka client from timeouts the application sets when waiting for results. If using `CompletableFuture.orTimeout()` as an application-level bound, remember this completes the future exceptionally on the application's timer; it does not cancel the send at the Kafka broker.

## 2. Tracing a record's lifecycle

A simplified send flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Application calls send] --> B[Serialize and determine partition]
    B --> C{Metadata and buffer ready?}
    C -- No --> D[Wait up to max.block.ms]
    D --> E{Resources granted?}
    E -- No --> F[send throws synchronous exception]
    E -- Yes --> G[Append record to accumulator]
    C -- Yes --> G
    G --> H[Sender batches and sends request]
    H --> I{Broker returns ACK?}
    I -- Yes --> J[Future succeeds]
    I -- Missing or transient error --> K{Within delivery deadline?}
    K -- Yes --> H
    K -- No --> L[delivery.timeout.ms expired]
    L --> M[Future fails; write outcome may be uncertain]
~~~

In practice, serializers, partitioners, interceptors, multiple partitions, and multiple requests add complexity. The diagram highlights a key point: errors before a record enters the accumulator differ from errors after the producer has started delivery.

When investigating, record the exception type, stack trace, `send()` call timestamp, future completion timestamp, topic, key, event ID, and partition/offset if available. Do not just log a single line saying "Kafka timeout," as that is insufficient to tell whether the record was even accepted.

## 3. Why does a producer exhaust its buffer?

The Kafka producer uses `buffer.memory` to hold records waiting to be sent. Records are typically grouped into batches per partition. The background Sender takes batches, sends them to brokers, and frees memory once batches are processed.

The buffer can exhaust when the application produces records faster than the producer sends and brokers acknowledge them. Common causes include:

- Slow or disconnected brokers, keeping batches in the accumulator longer.
- Slow replication, shifting ISRs, or broker-side producer throttling.
- High network latency, packet loss, or frequent reconnects.
- Traffic bursts where many partitions have pending batches simultaneously.
- Batches that are too small or `linger.ms` too low, increasing request count and reducing batching efficiency.
- CPU-heavy serialization or compression slowing down batch creation/sending.
- Heavy or blocking work inside producer callbacks blocking the sender thread.
- Too many producer instances coexisting, each reserving its own buffer pool.

Typical symptoms are `buffer-available-bytes` steadily dropping, `waiting-threads` rising, and `record-queue-time` climbing. When the buffer fills up, new `send()` calls must wait for memory allocation; if that exceeds `max.block.ms`, they fail right at the call site.

Do not conclude that simply increasing `buffer.memory` fixes the issue. If brokers can only sustain 10 MB/s while the application continuously generates 50 MB/s, a larger buffer only delays when pressure returns and increases heap usage.

## 4. Reading producer metrics

Prioritize reading metrics along the path from buffer to broker:

| Metric | What to observe | Diagnostic hint |
|---|---|---|
| `buffer-available-bytes` | Free buffer capacity | Steady decline shows the producer cannot drain the buffer fast enough |
| `buffer-total-bytes` | Total buffer capacity | Puts available buffer in context of total allocation |
| `waiting-threads` | Threads waiting for buffer | Rising alongside dropping free buffer signals allocation pressure |
| `record-queue-time-avg` / `max` | Time records spend queued before sending | Increase indicates producer-side backlog |
| `request-latency-avg` / `max` | Request response latency | Increase indicates slow broker or network path |
| `record-retry-rate` | Rate of retried records/requests | Increase indicates transient errors, timeouts, or broker/network instability |
| `record-error-rate` | Rate of failed sends | Cross-check against exceptions and delivery timeouts |
| `batch-size-avg` | Average batch size | Too low can reduce batching efficiency |
| `records-per-request-avg` | Average records per request | Helps evaluate batching efficiency |

Exact metric names and how they are exported depend on Kafka client version, JMX, Micrometer, and observability setup. Verify metrics are exported from the right producer instance. Never compare a service-wide average against a single bottlenecked producer.

Cross-check producer metrics with broker metrics:

- Broker Produce request latency and request queue time.
- Rate of requests throttled by quotas.
- ISR changes, under-replicated partitions, and replication processing time.
- Broker CPU, disk latency, network throughput, and connection counts.
- Auth, authorization, or metadata errors when topics/partitions are unreachable.

If request latency rises at the same time ISR shrinks, investigate replication and brokers before increasing buffers. If brokers are healthy yet `waiting-threads` climbs during load spikes, focus on input rate, batching, and buffer sizing.

## 5. Choosing timeout and batching configs

Key parameters are interrelated:

| Parameter | Role | When adjusting |
|---|---|---|
| `max.block.ms` | How long `send()` waits for metadata or buffer | Increase when the system must tolerate longer waits and caller threads may block accordingly |
| `request.timeout.ms` | Time waiting for a single request response | Tune based on network/broker latency and retry policy |
| `delivery.timeout.ms` | Total record delivery deadline | Must cover expected batching, requests, and retries |
| `buffer.memory` | Buffer capacity for pending records | Increase for short bursts when heap budget allows |
| `batch.size` | Target batch size per partition | Increase if larger batches are needed and latency allows |
| `linger.ms` | Time to wait for more records to fill a batch | Increase slightly when throughput matters more than immediate latency |
| `compression.type` | Batch compression algorithm | Choose by balancing CPU, bandwidth, and payload size |
| `max.in.flight.requests.per.connection` | Unacknowledged requests per connection | Balance throughput and ordering per idempotence config |

`delivery.timeout.ms` should be greater than or equal to `request.timeout.ms` plus `linger.ms` to leave enough room for requests and batching. Check documentation for your exact Kafka client version when setting related values; invalid configurations can prevent the producer from initializing.

A starting configuration for a Spring Boot application might look like:

~~~properties
spring.kafka.producer.acks=all
spring.kafka.producer.properties.enable.idempotence=true
spring.kafka.producer.properties.max.in.flight.requests.per.connection=5

spring.kafka.producer.properties.max.block.ms=60000
spring.kafka.producer.properties.request.timeout.ms=30000
spring.kafka.producer.properties.delivery.timeout.ms=120000

spring.kafka.producer.properties.buffer.memory=67108864
spring.kafka.producer.properties.batch.size=32768
spring.kafka.producer.properties.linger.ms=5
spring.kafka.producer.properties.compression.type=zstd
~~~

This is only an illustrative baseline for measurement, not an optimal configuration for every workload. Verify whether your Kafka client version supports the chosen compression codec, and measure CPU, latency, and throughput under realistic load. A 64 MiB buffer must also be accounted for in the heap budget of each producer instance.

Do not use `max.block.ms` as a fix for slow brokers. Increasing this setting only allows `send()` calls to wait longer when metadata or buffer space is missing; it does not speed up brokers and can hold more application threads blocked longer. Likewise, increasing `delivery.timeout.ms` can keep records in the buffer longer, so evaluate buffer capacity and end-to-end latency requirements.

### Delivery guarantees

For critical business data, typical settings include:

- `acks=all` so the producer waits for acknowledgement from replicas currently in the ISR.
- `min.insync.replicas` on the broker/topic to set the minimum ISR threshold for `acks=all` writes.
- `enable.idempotence=true` so Kafka deduplicates internal producer retries within a session/producer identity.
- Sufficient `retries` for the client to retry transient errors within `delivery.timeout.ms`.

Idempotence requires compatible settings. In modern Kafka clients, enabling idempotence enforces or validates constraints such as `acks=all`, `retries > 0`, and `max.in.flight.requests.per.connection <= 5`. Do not disable idempotence just to bypass a config error without understanding the impact on duplicates and ordering.

`acks=all` does not mean every replica configured for a partition must acknowledge. The broker waits for replicas currently in the ISR; `min.insync.replicas` defines the minimum threshold to accept a write. When the ISR drops below the threshold, the producer receives an error rather than writing with lower durability.

## 6. Asynchronous sending in Java and Spring Kafka

In web applications or high-throughput services, avoid blocking business threads by calling `future.get()` immediately after `send()`. Register a callback to handle completion:

~~~java
CompletableFuture<SendResult<String, OrderCreated>> sendFuture =
    kafkaTemplate.send("orders.created", event.orderId(), event);

sendFuture.whenComplete((result, error) -> {
    if (error != null) {
        log.error(
            "Cannot confirm Kafka delivery: eventId={}, orderId={}",
            event.eventId(),
            event.orderId(),
            error
        );
        return;
    }

    RecordMetadata metadata = result.getRecordMetadata();
    log.info(
        "Kafka record acknowledged: eventId={}, topic={}, partition={}, offset={}",
        event.eventId(),
        metadata.topic(),
        metadata.partition(),
        metadata.offset()
    );
});
~~~

This example uses modern Spring Kafka's `CompletableFuture` API. Older Spring Kafka versions may return `ListenableFuture`; use the API matching your project version. Callbacks should be lightweight: structured logging, lightweight state updates, or handing off follow-up work to an appropriate executor. Never make slow HTTP calls, wait on databases, or perform blocking work inside a producer callback.

If a special flow must wait synchronously, set an explicit wait limit and handle uncertain outcomes properly:

~~~java
try {
    SendResult<String, OrderCreated> result =
        sendFuture.get(5, TimeUnit.SECONDS);

    log.info(
        "Delivered to {}-{} at offset {}",
        result.getRecordMetadata().topic(),
        result.getRecordMetadata().partition(),
        result.getRecordMetadata().offset()
    );
} catch (TimeoutException e) {
    // This thread's wait timed out; the producer may still complete sending.
    log.warn("Timed out waiting for Kafka result; outcome is not confirmed", e);
} catch (ExecutionException e) {
    // Inspect the root cause to classify the send failure.
    log.error("Kafka send failed", e.getCause());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    log.warn("Interrupted while waiting for Kafka send", e);
}
~~~

If `whenComplete` was already attached, the callback remains the place to observe the final outcome of the future. When `Future.get()` times out, do not call `cancel()` or reflexively resend immediately. Let delivery tracking continue and transition business state to "verifying" if you cannot conclude yet.

## 7. Uncertain write outcomes and duplicate risks

Suppose a producer sends an `OrderCreated` event:

1. The broker receives the request and writes the record to the partition.
2. The broker sends an ACK back to the producer.
3. The network drops before the ACK reaches the client.
4. The producer times out and reports an error.
5. The application sees an error and does not know whether the record was written.

This is an uncertain write outcome. If the application issues a brand-new `send()` with the same content, Kafka may store both the old record and the new one. When idempotence is off, internal retries after a lost ACK can also create duplicates. An idempotent producer handles internal retries for the same producer sequence; it does not automatically know that two separate `send()` calls from the application represent the same business event.

Distinguish two types of retries:

- **Internal producer retries:** the client resends requests/batches at the protocol level. Idempotence lets the broker recognize sequence numbers and prevent duplicate writes from retries within its protected scope.
- **Application-level retries:** business code calls `kafkaTemplate.send()` again after a timeout. The new call can be treated as a new record and cause duplicates.

Therefore, every business event should carry a stable `eventId`. Consumers need idempotency mechanisms, such as storing processed `eventId`s alongside business state changes in the same target-system transaction. If the same `eventId` arrives again, the consumer detects it and does not apply the effect a second time.

For database-driven event publishing, Transactional Outbox saves business changes and outbound event records in the same database transaction. A relay reads the outbox and publishes to Kafka; if the relay times out and republishes, a stable `eventId` plus consumer idempotency handles duplicates. Outbox does not turn Kafka and the database into a single distributed transaction, but it prevents losing events between database commits and publish calls.

When the outcome is uncertain, the handling workflow should be:

1. Preserve the `eventId` and business context of the send attempt.
2. Observe the original callback/future if the producer is still alive.
3. If verification is needed after an application restart, reconcile business state or downstream systems by `eventId`/correlation ID.
4. If policy requires re-publishing, reuse the same `eventId` and ensure idempotent consumers.
5. Record the final status so operations can distinguish confirmed, definitively failed, and uncertain states.

You cannot determine solely from a consumer group's current offset whether a specific event was written if you do not know its partition, key, and offset. Kafka also provides no general broker API to ask "was this `eventId` stored?" when `eventId` is merely an arbitrary payload field. Designing verification into the event contract avoids manual searching.

## 8. Handling broker and replication errors specifically

When a producer uses `acks=all`, acknowledgement latency depends on ISR health and replication speed. If follower replicas fall behind, brokers overload, or ISRs churn continuously, requests can see high latency or fail.

Check:

- Which partitions are under-replicated and which brokers are disconnected.
- Whether ISR has dropped below `min.insync.replicas`.
- Whether brokers log disk, network, quota, or request queue errors.
- Whether producers receive `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend`.
- Whether the topic's replication factor and `min.insync.replicas` fit durability requirements.

`NotEnoughReplicasAfterAppend` must be treated carefully: its name indicates replica status after appending, so you cannot simply assume the record was definitely not written. Save the original exception, timestamp, and partition, and check per cluster operational procedures before deciding to re-publish.

If only certain partitions suffer, inspect key distribution and leader brokers for those partitions. A hot key can funnel heavy traffic onto one partition, causing local congestion even while cluster-wide average throughput looks low. Adding producer threads will not resolve a hot partition if all records share the same key.

## 9. Incident response sequence in production

When timeout or buffer exhaustion alerts fire, proceed in this order:

**Step 1 — Locate the timeout.** Check whether the exception was thrown synchronously from `send()`, completed the future exceptionally, or came from an application-imposed `Future.get()` timeout. Correlate timestamps against `max.block.ms`, `request.timeout.ms`, and `delivery.timeout.ms`.

**Step 2 — Measure buffer pressure.** Inspect `buffer-available-bytes`, `waiting-threads`, `record-queue-time`, and `batch-size`. If the buffer is exhausted, compare ingress rate against send rate and broker response times.

**Step 3 — Check brokers and network.** Review request latency, throttling, ISR, under-replicated partitions, CPU, disk, and network. Check connection, DNS, TLS, auth, and ACL logs if the producer cannot fetch metadata or send.

**Step 4 — Preserve uncertain outcomes.** Do not retry blindly. Store `eventId`, topic, key, exception, and future status. If the producer is still alive, continue observing the final outcome; if re-publishing is required, reuse a stable `eventId` with consumer idempotency.

**Step 5 — Restore traffic in a controlled way.** If input exceeds processing capacity, apply backpressure or rate-limit publishing. As brokers recover, ramp load gradually while watching queue time, buffer, and request latency. Avoid restarting many backlogged producers simultaneously if that causes another burst.

**Step 6 — Tune parameters only with data.** Increase buffers for short bursts when heap permits; tune batch/linger/compression to improve efficiency; adjust timeouts based on SLAs and measured latency. After changes, check p95/p99 latency, throughput, errors, and memory usage.

## 10. Prevention checklist

- [ ] Distinguish `max.block.ms`, `request.timeout.ms`, `delivery.timeout.ms`, and `Future.get()` timeouts.
- [ ] Collect metrics for buffer, waiting threads, queue time, request latency, retries, and error rates.
- [ ] Monitor ISR, under-replicated partitions, quotas, and broker health.
- [ ] Use an idempotent producer for streams needing protection against internal retry duplicates.
- [ ] Give every event a stable `eventId`; ensure consumers process idempotently.
- [ ] Never automatically emit a new event solely because a caller thread timed out.
- [ ] Keep producer callbacks free of blocking operations or heavy processing.
- [ ] Account for `buffer.memory` in the heap budget of every producer instance.
- [ ] Size `delivery.timeout.ms` sufficiently for request timeouts and batching per client version.
- [ ] Align `acks`, `min.insync.replicas`, and replication factor with data durability needs.
- [ ] Apply backpressure when record generation outpaces send capacity.
- [ ] Maintain a reconciliation or replay procedure for uncertain outcomes based on `eventId`.

Timeouts and buffer exhaustion usually signal an imbalance between record generation rate, producer capacity, and broker acknowledgement capacity. Diagnosing the exact stage avoids blindly raising timeouts. More importantly, a stable `eventId`, idempotent producers, idempotent consumers, and a procedure for uncertain outcomes enable recovery without losing or duplicating business side effects.
