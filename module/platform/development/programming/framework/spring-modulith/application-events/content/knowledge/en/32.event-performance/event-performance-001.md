# Publish Latency

## What Is Publish Latency?

Publish latency is the duration from when an application starts publishing an event until the event reaches a defined successful send milestone. For events externalized via Kafka or RabbitMQ, the end milestone is typically when the producer receives an acknowledgement from the broker according to the send configuration. For internal-only application events, the end milestone may be when synchronous listeners finish or when the publication is recorded as completed according to the application's mechanism.

It is important to define clearly which type of latency is being measured. An `ApplicationEventPublisher.publishEvent(...)` call returning does not necessarily mean the message has been durably stored by the broker. Similarly, a broker acknowledging receipt of a message does not mean the consumer has finished processing the business logic.

For example, Orders confirms an order and then externalizes `OrderConfirmed`:

~~~mermaid
sequenceDiagram
    participant C as Command
    participant O as Orders module
    participant R as Event Publication Registry
    participant A as Externalization adapter
    participant B as Kafka broker

    C->>O: confirmOrder()
    O->>O: Update aggregate and publish event
    O->>R: Register publication
    O->>O: Commit transaction
    R->>A: Dispatch externalization
    A->>A: Serialize and build record
    A->>B: Send record
    B-->>A: Broker acknowledgement
    A-->>R: Complete publication
~~~

The diagram illustrates the conceptual milestones. Dispatch order, send timing, and how publications are completed depend on the integration, transaction manager, and actual configuration.

## Distinguishing Timing Milestones

A single end-to-end number is useful for an SLO, but insufficient for pinpointing the cause of slowness. Record the key milestones:

| Milestone | Meaning |
|---|---|
| Event created | The event object or envelope is created |
| Publish invoked | The application invokes the event publishing API |
| Publish returned | The publishing API call returns |
| Business commit | The business transaction commits successfully |
| Externalization dispatched | The listener/adapter starts sending the event externally |
| Serialization completed | The payload and metadata have been converted into message bytes |
| Send initiated | The producer starts sending the message |
| Broker acknowledged | The broker acknowledges according to the configured acknowledgement mode |
| Publication completed | The registry marks the publication completed according to the integration semantics |

Not every application has all of the milestones above. Choose a set of milestones that can be measured reliably and document the meaning of each milestone clearly.

Commonly used measurement intervals:

- **Local publish duration:** publish returned minus publish invoked.
- **Commit-to-dispatch delay:** externalization dispatched minus business commit.
- **Serialization duration:** serialization completed minus serialization started.
- **Producer send duration:** broker acknowledged minus send initiated.
- **End-to-end publish latency:** broker acknowledged minus the agreed start milestone, usually event created or business commit.

If the message sending API is asynchronous, the moment the send method returns may only be when the producer accepts and enqueues the request in a local buffer. To measure when the broker receives it, observe the acknowledgement callback/future or the client's equivalent confirmation API.

## How Publish Latency Differs from Delivery and Processing Latency

Three stages should be kept separate:

| Latency Type | Start | End |
|---|---|---|
| Publish latency | Application starts publishing the event | Broker acknowledges receipt of the message or the chosen internal publish milestone |
| Delivery latency | Broker receives the message | Consumer receives the message |
| Processing latency | Consumer starts processing | Consumer commits the result and acknowledges/commits the offset |

The total time from when a business action occurs until the system finishes handling it can span all three stages. If a dashboard only shows a single "event latency" metric, operations teams will struggle to tell whether an issue lies in the publisher, broker, or consumer.

With internal application events, there is no broker delivery latency. With externalized events, separate the time the application waits after commit, the time spent sending to the broker, and the time the broker holds the message before the consumer receives it.

## Defining SLOs and Percentiles

Publish latency typically has a skewed distribution. Most events may be sent in a few milliseconds, while some events are delayed due to retries, broker leader changes, network timeouts, or full producer buffers.

Track:

- p50: typical latency.
- p95: latency of the group of events slower than the majority.
- p99: the tail of the distribution, which often reveals rare issues.
- Max and oldest pending publication age: detects stalled publications.
- Error rate and retry count: provides context for latency.

Illustrative target example:

| Metric | Example Target |
|---|---:|
| Publish latency p50 | Under 20 ms |
| Publish latency p95 | Under 100 ms |
| Publish latency p99 | Under 500 ms |
| Broker publish success rate | Above 99.9% |
| Oldest pending publication | Under 30 seconds |

These thresholds are not defaults for Spring Modulith, Kafka, or RabbitMQ. Set SLOs based on the broker, load, durability, network, payload size, and business requirements. Document which event types and environments the SLO applies to, and at which acknowledgement level it is measured.

A useful SLO also needs to specify how failed events are counted. If only successful events are included in latency calculations, events retrying indefinitely can disappear from percentiles and make dashboards look artificially healthy. Track success rate, timeouts, pending count, and incomplete publication age separately.

## Measuring Time with Timestamps and Tracing

Observability metadata can be attached to the event or message envelope:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    Instant publishedAt,
    String correlationId
) {}
~~~

Milestones to distinguish:

- `occurredAt`: when the business occurrence happened.
- `publishedAt`: when the publisher starts or records publishing according to the chosen convention.
- `sendStartedAt`: when the producer begins sending.
- `brokerAckAt`: when acknowledgement is received from the broker, typically recorded in metrics/logs rather than necessarily inside the payload.

It is not necessary to put every timestamp into the event contract. Technical milestones such as sendStartedAt and brokerAckAt usually fit better in traces or metrics because they depend on the send attempt and infrastructure.

If the producer and broker client run on different machines, timestamps from two clocks can skew. Directly subtracting timestamps is reliable only when clocks are synchronized and the error bound is understood. For execution durations within a single process, use a monotonic clock to measure duration; for distributed tracing, use span timestamps from a consistently configured tracing system.

A trace can create separate spans:

~~~text
orders.confirm
  ├─ transaction.commit
  ├─ event.externalization.dispatch
  ├─ event.serialize
  └─ kafka.producer.send
       └─ kafka.broker.ack
~~~

Trace context must be propagated across executors and message headers to connect the segments. Do not use event ID as a metric label because of high cardinality; event ID belongs in logs and traces.

## Latency in Spring Modulith

Spring Modulith allows modules to publish application events via `ApplicationEventPublisher`, track listener publications using the Event Publication Registry, and externalize selected events through the corresponding integration.

Understand each part separately:

- `publishEvent(...)` publishes the event to the ApplicationContext. With the default Spring event multicaster configuration, synchronous listeners may run immediately on the calling thread; when configured asynchronously, the return time and listener execution time differ.
- The business transaction determines when source data becomes durable.
- The Event Publication Registry records publications for tracked listeners and their processing status according to the implementation.
- The externalization adapter converts the event into a message and sends it to the broker.
- Broker acknowledgement confirms delivery according to the producer client semantics and broker configuration.

For events to be externalized, measure separately the time from commit until the adapter starts sending, serialization time, send/ack time, and pending publication time. Do not infer broker publish latency solely from how quickly `publishEvent` returns.

With transaction-bound listeners or `@ApplicationModuleListener`, processing timing depends on the phase and executor used by the annotation/configuration. A listener running after commit means the command has already committed before externalization starts. This waiting interval must be measured if the SLO is calculated from commit.

The Event Publication Registry can help observe incomplete publications and support recovery according to the configured persistence implementation. The registry does not replace producer client or broker metrics. A publication marked as completed must also be understood in terms of the adapter: usually the externalization step has finished according to the callback/semantics used by the integration, not that the downstream consumer has finished business processing.

## Common Causes of Slow Publishing

### Delayed Transaction Commit and Dispatch

If externalization is only performed after commit, commit-to-dispatch time depends on transaction duration, callbacks, and executors. Long transactions can force events to wait even when the broker is healthy.

Keep business transactions short: avoid making HTTP calls, performing heavy computations, or waiting on external resources while a transaction is open. Publish events only after business state has been determined and the transaction manager can record the publication at the proper boundary.

### Executor or Publication Backlog

If externalization/listeners run asynchronously, the executor may lack enough workers or its queue may fill up. When the event arrival rate exceeds the dispatch rate, publications wait a long time before the producer calls the broker.

Monitor:

- Active threads and pool utilization.
- Queue size, queue wait time, and task rejections.
- Number of incomplete publications.
- Age of the oldest pending publication.
- Publication creation rate and completion rate.

Set bounds on queues and concurrency. Unbounded queues can hide insufficient processing capacity in the short term, only to cause memory growth eventually. Do not increase threads without limit because the producer, database, and broker client all have resource limits.

### Serialization and Large Payloads

Serializing large payloads, deep object graphs, or data with many fields can consume CPU and allocations. Large payloads also increase transmission time and broker storage costs.

Reduce costs by:

- Including only the data consumers actually need in the event.
- Avoiding sending ORM entities, lazy proxies, and large object graphs.
- Choosing an appropriate serializer and benchmarking with realistic payloads.
- Avoiding compressing small payloads if CPU cost outweighs bandwidth savings.
- Setting event size limits and monitoring the payload size distribution.

Do not remove necessary business fields just to achieve low latency. Design compact, stable, versioned contracts.

### Network and Broker Unavailability

DNS lookups, TLS handshakes, connection establishment, network congestion, broker leader elections, or broker overload can increase send time.

Use reusable connections/clients, appropriate pools, and TLS session reuse as supported by the library. Monitor DNS, connection errors, request latency, broker throttling, and network retransmissions. Do not create a new producer/client per event when the integration is designed to reuse clients.

### Acknowledgements and Durability

The producer may wait for broker confirmation depending on the durability mode. A Kafka producer with `acks=all` may wait for in-sync replicas (ISR) to acknowledge; this configuration increases reliability but can increase latency compared to weaker acknowledgement levels. RabbitMQ publisher confirms also carry their own overhead and semantics.

Do not lower the acknowledgement level merely to make metrics look faster without evaluating message loss risk. Choose durability based on data and replication requirements. Track latency separately by acknowledgement mode to understand the trade-offs.

### Retries and Timeouts

Short timeouts can cause a request to be retried even when the broker has received the message and the acknowledgement was delayed. When that happens, the producer may resend and create duplicate deliveries. Frequent retries also increase tail latency and broker load.

Configure timeouts to match the broker's latency percentiles, use retries with backoff and jitter, and cap retry attempts or total duration. Combine stable event IDs with consumer idempotency to handle duplicate deliveries safely.

Do not treat all errors the same way for retries. Authentication failures, publish permission errors, or invalid payloads typically require configuration fixes or quarantine rather than infinite retries.

## Optimizing the Producer and Adapter

### Reusing the Producer Client

Producer clients typically maintain connections, metadata, buffers, and internal threads. Reusing the client avoids connection initialization and handshake overhead on every event. The client lifecycle should be tied to the application context and closed cleanly on application shutdown.

### Asynchronous Sending and Explicit Confirmation

An asynchronous producer API can return quickly when a message is accepted into its buffer. Monitor callbacks/futures to know the actual send outcome. If the application marks a publication complete before the broker acknowledges according to the chosen policy, there is a risk of losing track of a failed send.

Distinguish between:
- Enqueued locally: the producer client accepted the send request.
- Send completed: the client finished the send operation.
- Broker acknowledged: the broker confirmed according to configuration.
- Consumer processed: the consumer completed business processing.

Choose the appropriate milestone for metrics and publication completion.

### Batching and Lingering

Kafka producers can group multiple records into a batch to reduce network requests. Configuring `batch.size` and `linger.ms` creates a trade-off: larger batches can increase throughput and reduce per-record overhead, but the first record in a batch may have to wait longer.

If low latency is prioritized, keep linger small and watch batch utilization. Under high load where a small wait is acceptable, batching can improve overall throughput. Measure p95/p99 alongside throughput, not just averages.

With RabbitMQ, batching does not have the same semantics as Kafka producer batching; multiple messages can be published on a channel, but client/broker publisher confirms and flow control must be understood.

### Compression

Compression reduces bytes transmitted and can help with large payloads or constrained networks. However, compression increases CPU usage and can raise latency for small messages. Choose the codec and compression level based on benchmarks with realistic payloads rather than enabling the highest compression level by default.

### Partitioning and Routing

Kafka keys affect partition assignment. Using an aggregate ID as the key can keep events for the same aggregate on one partition, but hot keys can cause partition skew and increase queueing latency on that partition.

With RabbitMQ, exchanges, routing keys, bindings, and queue depth affect where messages are routed. A queue with a slow consumer can build a backlog even if the publisher sends quickly.

Proper routing is required for consumers to receive messages, yet publish latency to the broker and delivery latency to the consumer remain two distinct metrics.

## Backpressure and Backlog Control

Let \(\lambda\) be the event arrival rate and \(\mu\) be the rate at which the adapter/producer completes publishing. If \(\lambda > \mu\) for a prolonged period, the publication queue grows. When that happens, end-to-end latency increases even if the time to send an individual message stays the same.

Illustrative example:

| Quantity | Value |
|---|---:|
| Events arriving | 2,000 events/second |
| Publishes completed | 1,700 events/second |
| Backlog growth | 300 events/second |
| Backlog after 5 minutes | About 90,000 events |

This is a simple calculation that does not account for retries or load fluctuations. It shows the need to monitor publication creation rate, completion rate, and pending count simultaneously.

Mitigations:
- Bound executor concurrency and queue capacity.
- Tune batching, producer buffers, and connection pools.
- Increase broker/partition capacity when there is evidence the bottleneck is at the broker.
- Reduce payload size and optimize serialization.
- Throttle the producer if the system permits.
- Separate event streams with different priorities or SLOs when the topology supports it.

Do not drop events to shrink a backlog. If a queue fills up, keep publications in a recoverable state or apply controlled backpressure.

## Retries, Duplicates, and Latency Impact

Retries increase the likelihood of a successful publish, but lengthen event completion time. An event that succeeds only after three send attempts can have a publish latency far higher than the single-attempt p99.

Track all of:
- Latency of the first send attempt.
- Total time from the first attempt until success.
- Number of retries per event.
- Timeout and broker error rates.
- Age of incomplete publications.
- Potential duplicates caused by ambiguous acknowledgements.

When a timeout occurs, it is not always clear whether the broker received the message. Retries can create duplicates. A stable event ID and an idempotent consumer help preserve correctness under at-least-once delivery.

Do not generate a new event ID for each retry. If the event ID changes, consumers cannot recognize the deliveries as the same event.

## Measuring and Observing the Publish Pipeline

A publish latency dashboard should combine application, producer client, and broker metrics:

| Metric | Purpose |
|---|---|
| event_publish_duration | Publish duration according to the defined milestone |
| event_commit_to_dispatch_delay | Delay from commit to when the adapter starts |
| event_serialization_duration | Serialization cost |
| producer_send_duration | Time from send to completion/ack |
| publish_success_total | Count of successful publishes |
| publish_failure_total | Count of failed publishes |
| publish_retry_total | Count of retries |
| publication_pending | Number of incomplete publications |
| publication_oldest_age | Age of the oldest pending publication |
| producer_buffer_available | Remaining buffer capacity if exposed by the client |
| broker_request_latency | Broker request latency |
| payload_size_bytes | Payload size |

Metric labels should be limited to event type, destination, producer, and outcome. Do not use event ID, aggregate ID, or correlation ID as labels because cardinality grows without bound. Those IDs belong in logs and traces.

Logs/traces should be able to correlate:
- Event ID and event type.
- Correlation/trace ID.
- Timestamps for commit, dispatch, send, and acknowledgement.
- Destination, partition, or routing metadata.
- Retry count and error code.
- Publication identifier if provided by the registry.

Do not log sensitive payloads solely to measure latency.

## Testing Publish Latency

Testing should cover different timing milestones and load conditions:

| Test Type | What to Verify |
|---|---|
| Publisher unit test | The event is created properly and published once per command |
| Transaction test | The publication is bound to the transaction and rolled-back changes are not externalized |
| Adapter integration test | Mapping, serialization, and send result are correct |
| Broker integration test | Broker acknowledgement and destination work properly |
| Load test | Throughput, p50/p95/p99, and backlog under expected load |
| Burst test | The system drains backlog after a load spike |
| Failure test | Timeouts, broker restarts, and retries are measured/observed accurately |
| Recovery test | Pending publications recover after restart according to persistence config |

Use a real test broker or equivalent container when verifying actual acknowledgements and latency. Mock producers only verify API call logic and do not measure network, broker, replication, or flow control behavior.

Measure under production-like conditions: TLS, replication, acknowledgement mode, payload size, partition count, and concurrent load should be comparable. A benchmark run against a single-node local broker is not representative of production cluster latency.

## Investigation Procedure for Slow Publishing

When p95/p99 exceeds the SLO, trace through the pipeline in order:

1. Identify the event type, destination, and measurement start point.
2. Compare event created, business commit, and externalization dispatch timestamps.
3. Check pending publications and executor queues.
4. Measure serialization duration and payload size.
5. Inspect producer buffers, connections, retries, and timeouts.
6. Cross-check broker request latency, throttling, replication, and leader changes.
7. Determine whether the backlog is growing because event arrival rate exceeds publish completion rate.
8. Adjust one factor in a controlled way and re-measure p95/p99 along with throughput.
9. Confirm that durability/acknowledgement still satisfies business requirements.

Do not optimize only for average latency. A change can improve p50 while worsening p99 due to batching, queueing, or retries.

## Publish SLO Design Procedure

When adding event externalization, determine:

1. Does the SLO start when the event is created or when the business transaction commits?
2. Does the SLO end when the producer enqueues, the broker acknowledges, or the publication registry completes?
3. Which events require low latency and which prioritize throughput?
4. Which durability/acknowledgement level is mandatory?
5. What are the limits on payload size, serializer, batching, and compression?
6. How are executors, buffers, and retries bounded?
7. Which metrics observe backlogs and pending publications?
8. When the SLO is breached, how does the system throttle or recover?

Publish latency is only meaningful when measurement milestones are clearly defined. By separating commit, dispatch, serialization, send, and broker acknowledgement times while monitoring percentiles, backlogs, and retries, engineering teams can pinpoint bottlenecks and optimize performance while preserving event delivery durability requirements.

## References

- Spring Modulith Reference — Working with Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Kafka Reference — KafkaTemplate and Producer Configuration: https://docs.spring.io/spring-kafka/reference/kafka/sending-messages.html
- Apache Kafka Documentation — Producer Configs: https://kafka.apache.org/documentation/#producerconfigs
- RabbitMQ Documentation — Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- OpenTelemetry Documentation — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
