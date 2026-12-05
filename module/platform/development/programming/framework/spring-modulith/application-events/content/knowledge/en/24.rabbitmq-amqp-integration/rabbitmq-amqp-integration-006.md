# Prefetch

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events enable modules to communicate via business events. When events are forwarded through RabbitMQ using AMQP, consumers must receive messages at a pace aligned with their processing capacity. RabbitMQ provides **prefetch** via Quality of Service (QoS) to limit the number of messages delivered to a consumer that remain unacknowledged (unacknowledged messages).

Prefetch is a consumer-side backpressure mechanism. It regulates the amount of in-flight work held by a consumer, preventing one consumer from pulling too many messages before finishing processing. The right value depends on processing duration, message size, concurrent consumer count, degree of parallelism, and fair-distribution requirements.

## 1. What problem does prefetch solve?

Suppose the Order module emits an OrderConfirmed event. An adapter sends the event to RabbitMQ, while an Inventory application receives the message to reserve stock. If the consumer receives messages faster than it can process them, many messages accumulate in consumer memory or remain in a delivered-but-unacknowledged state. This increases memory pressure, lengthens wait times, and can leave one consumer holding too much work while another consumer sits idle.

Prefetch limits how many unacknowledged messages the broker can deliver to a consumer at a time. As the consumer processes and acknowledges messages, the broker can deliver additional messages to fill the quota.

~~~mermaid
flowchart LR
    A["RabbitMQ queue"] --> B["Consumer A"]
    A --> C["Consumer B"]
    B --> D["Process message"]
    C --> E["Process message"]
    D --> F["ACK"]
    E --> G["ACK"]
    F --> A
    G --> A
~~~

For example, if each consumer has prefetch set to 10, the broker can deliver up to 10 unacknowledged messages per consumer under RabbitMQ's per-consumer semantics. When Consumer A acknowledges a message, another message can be delivered to A if data remains in the queue. Consumer B has its own quota.

Prefetch regulates the number of messages being processed or awaiting processing on the consumer side. It does not limit publisher rate, does not replace publisher confirms, and does not prove the consumer completed business logic. These are three mechanisms at different points in the messaging flow.

## 2. Unacknowledged messages and consumer acknowledgement

RabbitMQ distinguishes messages still in a queue from messages already delivered to a consumer but not yet acknowledged. Unconfirmed messages are called **unacknowledged**. With manual acknowledgement, the consumer must send an ACK after successful processing; when a channel or connection closes before ACK, the broker can return unacknowledged messages to a deliverable state for another consumer.

Common acknowledgement operations in AMQP 0-9-1:

| Operation | Meaning |
|---|---|
| ACK | Consumer confirms the message was processed |
| NACK | Consumer rejects the message; can request requeue |
| Reject | Rejects a single message; can request requeue |
| Requeue | Returns the message to the queue for redelivery |
| Dead-letter | Routes the message to a dead-letter exchange if the queue is configured accordingly |

In Spring AMQP, the acknowledge mode dictates how the container and listener coordinate confirming messages:

- **AUTO:** container acknowledges after the listener completes successfully; when the listener throws an exception, the container applies error handling and reject/requeue per configuration.
- **MANUAL:** listener explicitly sends ACK/NACK via the channel.
- **NONE:** messages are delivered under broker auto-ack mode; the broker considers messages confirmed immediately upon delivery.

Prefetch matters when the broker tracks unacknowledged messages. With auto-ack/NONE mode, the broker does not keep messages in an unacknowledged state waiting for listener completion, so prefetch does not provide the same level of backpressure as acknowledged modes.

For business flows requiring reliability, acknowledgement should usually happen after the listener finishes the required work. If ACKing before business data is committed, the application can lose messages if the process stops after ACK but before finishing processing. If ACKing too late or if the listener hangs, the message continues occupying a prefetch slot.

## 3. RabbitMQ QoS and scope of application

AMQP 0-9-1 provides a QoS command to set delivery limits. In RabbitMQ, there is an important detail in how prefetch is applied: by default, when the global flag is not enabled, prefetch applies individually per consumer. This is a RabbitMQ extension compared to the channel-wide interpretation commonly found in the AMQP specification.

There are two main scopes:

| Scope | Behavior in RabbitMQ |
|---|---|
| Per-consumer (global=false) | Each consumer on the channel has its own unacknowledged limit |
| Per-channel (global=true) | Consumers on the same channel share a single unacknowledged limit |

If two consumers share the same channel and per-consumer prefetch is set to 10, each consumer can hold up to 10 unacked messages, meaning 20 total. If an additional global limit of 15 is set, both consumers are subject to that shared cap; per-consumer and channel-wide limits can take effect together.

In RabbitMQ, a prefetch value of 0 means no limit on unacknowledged messages. This can cause a consumer to receive a very large volume of messages before completing processing. For applications with large payloads or slow listeners, unlimited prefetch typically increases memory risk and reduces fair distribution.

When using the RabbitMQ Java client directly, the QoS command can be called on the channel:

~~~java
channel.basicQos(10);
~~~

This command sets a prefetch count of 10 using RabbitMQ's default per-consumer behavior. The API also has overloads specifying the global flag; use the intended scope and verify the semantics of the client/broker version in use.

Do not assume every AMQP broker shares RabbitMQ's per-consumer semantics. If an adapter may run across multiple brokers, verify the QoS behavior of each transport and test against the real broker.

## 4. Configuring prefetch in Spring AMQP

With Spring AMQP, prefetch is configured on the message listener container. When using Spring Boot, settings for SimpleMessageListenerContainer can be set via application properties:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 4
        max-concurrency: 8
~~~

In this example, the container starts with 4 consumers and can scale up to 8 per configuration. Each consumer has prefetch 20, so under per-consumer semantics, the total unacked messages the container can hold is roughly 4 × 20 = 80 with 4 active consumers, and can grow up to 8 × 20 = 160 at maximum concurrency. This is an estimate for active consumers; channel-wide limits if enabled and how the container creates channels can change the actual total.

When configuring the factory in Java, prefetch and concurrency can be set as follows:

~~~java
@Bean
SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
        ConnectionFactory connectionFactory,
        SimpleRabbitListenerContainerFactoryConfigurer configurer) {

    var factory = new SimpleRabbitListenerContainerFactory();
    configurer.configure(factory, connectionFactory);

    factory.setPrefetchCount(20);
    factory.setConcurrentConsumers(4);
    factory.setMaxConcurrentConsumers(8);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

    return factory;
}
~~~

Listener using the factory:

~~~java
@Component
class InventoryEventListener {

    private final InventoryService inventory;

    InventoryEventListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @RabbitListener(
        queues = "orders.confirmed",
        containerFactory = "rabbitListenerContainerFactory"
    )
    void onOrderConfirmed(OrderConfirmedMessage message) {
        inventory.reserve(
            message.orderId(),
            message.eventId()
        );
    }
}
~~~

Factory names, container types, and properties must match the application's Spring Boot configuration. Spring AMQP provides both SimpleMessageListenerContainer and DirectMessageListenerContainer; concurrency and channel configuration options differ between the two. Identify which container is in use before calculating message limits.

If a shared channel-wide limit is needed, Spring AMQP offers a global QoS option in supporting containers/versions. Enable it only when channel-wide semantics are required and how the container shares channels is understood. Do not enable global QoS just to get a single aggregate number; it can introduce coordination constraints among consumers on the same channel.

## 5. Prefetch, concurrency, and throughput

Prefetch and concurrency are two different parameters:

- **Concurrency** determines how many consumers can receive and process messages in parallel.
- **Prefetch** determines how many unacked messages each consumer can hold simultaneously.

Increasing concurrency can increase parallel tasks and utilize CPU or I/O better. Increasing prefetch can reduce the time a consumer waits for the broker to deliver more messages, especially when round-trip latency between broker and consumer is significant. However, both increase the amount of work held on the consumer side.

Example with 4 consumers:

| Prefetch per consumer | Estimated max unacked messages |
|---:|---:|
| 1 | 4 |
| 5 | 20 |
| 10 | 40 |
| 20 | 80 |
| 50 | 200 |

The table assumes 4 active consumers and per-consumer limits. If concurrency changes dynamically, the total in-flight messages also changes. If global QoS or multiple queues/containers are used, account for the scope of each limit.

Avoid increasing concurrency and prefetch simultaneously without measuring. If both are increased together, it becomes hard to tell which change improved throughput or caused memory pressure. Adjust one parameter at a time, observe results, and record tested configurations.

## 6. Choosing a prefetch value

No single prefetch value fits every event type. Choose based on processing duration, processing time variance, message size, consumer resources, and work-distribution requirements.

**Low prefetch** fits when each message is resource-intensive, processing time varies widely, or fair work distribution is required. A value of 1 keeps a consumer holding only one unacked message at a time. This reduces work hoarded by one consumer, though it can lower throughput when broker round-trips or processing times leave consumers frequently waiting for the next message.

**Moderate prefetch** is usually the starting point to balance throughput and in-flight work. Start with a finite value, measure processing time and latency, then adjust up or down based on results.

**High prefetch** can help when messages are small, processing is fast, consumers have ample memory, and delivery overhead is significant. However, if a listener slows down, many messages sit buffered in the consumer unacked. That consumer may hold onto work while other consumers remain idle.

**Prefetch of 0** lets the broker deliver unlimited unconfirmed messages under the QoS count. Use only with clear justification and strict control over memory and processing capacity. For most worker services, set a finite limit.

One way to choose an initial value:

1. Measure average and p95/p99 listener processing times.
2. Measure average payload size and the largest valid payload case.
3. Determine consumer count and memory budget allocated for message processing.
4. Start with a low or moderate prefetch.
5. Increase incrementally in a representative load environment.
6. Compare throughput, consumer utilization, unacked count, queue depth, latency, and memory.
7. Keep the value that meets SLOs without creating excessive backlog inside consumers.

Do not optimize solely for messages per second. A configuration with high throughput that increases p99 latency, memory pressure, or post-restart redeliveries can degrade business experience.

## 7. Prefetch and fair distribution

RabbitMQ typically delivers messages to consumers with available prefetch slots. When a consumer prefetches many messages without ACKing them yet, those messages are already allocated to that consumer. Other consumers may sit idle without being able to pick up messages buffered in the first consumer.

This matters when processing times vary. Suppose Consumer A receives 20 messages, many of which need a slow API call; Consumer B finishes fast and becomes idle. While A still holds unacked messages, B cannot reclaim them. High prefetch can reduce fairness.

Low prefetch helps the broker distribute work more evenly as slots free up. A prefetch of 1 generally yields fairer distribution across consumers, at the possible cost of lower throughput. If tasks have uniform processing times and small payloads, a higher value can improve efficiency.

Prefetch does not guarantee completion order. With multiple consumers, messages are delivered or processed in parallel, so ACK order can differ from publish order. If business logic requires per-aggregate ordering, use partitioning/routing keys or design consumers to check sequence/version; do not rely on prefetch to guarantee ordering.

## 8. Prefetch, memory, and backpressure

Prefetch limits the count of unacked messages, not total bytes. Two consumers with the same prefetch but different payload sizes can consume vastly different amounts of memory.

Simple estimate:

**In-flight payload size ≈ consumer count × prefetch × average payload size.**

For example, 8 consumers, prefetch 25, and 40 KB average payload yield roughly 8 MB of raw payload potentially in-flight. Actual memory is higher due to deserialized objects, headers, buffers, wrappers, temporary data, and runtime overhead. An unusually large payload can cause memory usage to spike significantly.

Effective backpressure requires combining:

- Finite prefetch to bound unacked message count.
- Concurrency sized for CPU, connection pools, and downstream capacity.
- Message size limits.
- Timeouts on dependent calls.
- Concurrency limits when listeners call external APIs or databases.
- Retries with backoff and dead-lettering for unprocessable messages.
- Autoscaling based on backlog and processing capacity, not just CPU.

If a consumer calls a database with a connection pool of 10 while concurrency rises to 50, many listeners may block waiting for connections. Increasing prefetch does not solve this bottleneck; it only holds more messages inside the application. Align concurrency with dependency resource limits.

## 9. Acknowledgements, errors, and redelivery

A message only frees a prefetch slot when the broker receives an appropriate acknowledgement. If a listener runs slowly, the message stays in the unacknowledged state. If the listener fails and the message is requeued, it can be redelivered and occupy a slot on the next attempt.

With Spring AMQP AUTO, the container typically ACKs when the listener finishes successfully. When the listener throws an exception, the error handler and requeue/reject configuration decide whether the message is redelivered or routed to dead-letter. Check actual container settings, default requeue policies, retry interceptors, and dead-letter topology.

With MANUAL, the listener is responsible for ACK/NACK. Illustrative example:

~~~java
@RabbitListener(
    queues = "orders.confirmed",
    containerFactory = "manualAckListenerContainerFactory"
)
void handle(
        OrderConfirmedMessage event,
        Channel channel,
        Message message) throws IOException {

    long deliveryTag =
        message.getMessageProperties().getDeliveryTag();

    try {
        inventoryService.reserve(event.orderId(), event.eventId());
        channel.basicAck(deliveryTag, false);
    } catch (RecoverableInventoryException exception) {
        channel.basicNack(deliveryTag, false, true);
    } catch (InvalidOrderEventException exception) {
        channel.basicNack(deliveryTag, false, false);
    }
}
~~~

The factory in the example must be configured with MANUAL acknowledge mode. basicNack with requeue=true asks the broker to redeliver the message; if the root cause is not resolved, the message can loop infinitely. requeue=false rejects the message and can forward it to a dead-letter exchange if the queue is configured for dead-lettering; without appropriate configuration, the message may be dropped.

Do not ACK a message before critical business changes have committed. For operations with external side effects, use idempotency keys or reconciliation mechanisms because the process can stop after the external service finishes but before the consumer ACKs.

## 10. Poison messages and retry loops

A poison message is a message that always fails processing, such as malformed JSON, missing required fields, or data violating invariants. If immediately requeued and prefetch frees quickly, the broker can redeliver the same message continuously. This creates a retry loop, driving up CPU/network usage and blocking valid messages.

Classify errors:

| Error group | Handling approach |
|---|---|
| Transient network or dependency errors | Retry with backoff and limits |
| Rate limits | Wait per service policy, then retry |
| Malformed JSON or unsupported schema | Reject and dead-letter for investigation |
| Invalid business data | Dead-letter or manual handling process |
| Code bugs fixable via deploy | Hold messages under a controlled retry policy |
| Previously processed message | ACK after confirming safe duplicate |

A retry topology can use retry queues with TTL and dead-letter exchanges to delay the next delivery attempt. Once attempts exceed the limit, the message goes to a dead-letter queue. Exact design depends on queue type, broker version, and Spring AMQP configuration.

High prefetch can cause a consumer to hold multiple poison or pending messages. When the channel closes, many unacknowledged messages may be requeued simultaneously, triggering a large redelivery wave. Monitor redelivery counts, unacked counts, and DLQs to catch this scenario.

## 11. Interaction with Spring Modulith application events

In a Spring Modulith application, there can be two communication legs:

1. An internal module emits an application event and listeners in the same application handle it.
2. An adapter externalizes an integration event to RabbitMQ; another application or service receives it via AMQP.

Prefetch belongs to the AMQP consumer side. It limits messages the broker delivers to consumers while still unacknowledged. Prefetch does not govern the number of application events sitting in the Event Publication Registry and does not replace Spring Modulith publication state.

If a Rabbit listener receives an integration event and invokes a use case or emits internal application events, monitor both boundaries. AMQP ACK should reflect processing the message per the consumer contract; internal publications have their own lifecycle per listeners and the registry. Do not treat a RabbitMQ ACK as proof that all internal listeners finished if the use case merely published an event and returned.

For the externalization flow, the adapter sending events to RabbitMQ is primarily concerned with publisher confirms and publication status. Prefetch does not control the publisher. Publisher confirms tell the producer the broker confirmed the publish per broker/client semantics; consumer ACK confirms the consumer received and processed the message per the consumer contract. Monitor these two confirmation directions separately.

## 12. Metrics to monitor when tuning prefetch

When changing prefetch, monitor both the broker and the application simultaneously:

| Signal | What to observe |
|---|---|
| messages_ready | Messages waiting in the queue |
| messages_unacknowledged | Messages delivered but not yet ACKed |
| consumer count | Number of active consumers |
| consumer utilization/capacity | How much additional work consumers can take, if provided by the broker version |
| delivery rate | Rate at which the broker delivers messages |
| ACK rate | Rate at which consumers acknowledge messages |
| redelivery rate | Number of redelivered messages |
| listener duration | Message processing duration |
| queue depth / backlog age | Pending message volume and age of the oldest message |
| JVM memory / GC | Memory pressure from payloads and concurrent processing |

Interpreting signals together:

- **High messages_ready, low unacknowledged:** consumers may lack concurrency, be blocked, or not receiving messages.
- **High unacknowledged, high listener duration:** consumers are holding many messages and processing slowly; consider lowering prefetch or resolving downstream bottlenecks.
- **High unacknowledged, rising memory:** payloads or buffers may exceed memory capacity; reduce prefetch, limit payload size, or adjust concurrency.
- **Falling ready, rising throughput, stable latency:** prefetch adjustment may be improving consumer utilization.
- **Rising redeliveries:** check ACK timing, listener exceptions, connection churn, and retry policies.

Broker metric names depend on version and queue type. Dashboards must state units, queue/consumer scope, and sampling intervals clearly. Do not compare figures across different brokers or containers unless semantics are normalized.

## 13. Testing prefetch and consumer behavior

Listener unit tests are insufficient to prove the broker applies QoS as intended. Integration tests with RabbitMQ or an equivalent environment are needed to verify message delivery, acknowledgements, and redelivery.

Useful scenarios:

1. **Prefetch limit:** hold listeners without ACKing and confirm delivered messages to the consumer do not exceed the configured limit.
2. **ACK frees a slot:** verify the broker delivers more messages after the listener ACKs a message.
3. **Multiple consumers:** verify per-consumer scope and total unacknowledged counts align with concurrency.
4. **Manual acknowledgement:** confirm ACK/NACK occurs only in the expected execution branches.
5. **Consumer crash:** close the channel while messages remain unacknowledged and confirm broker redelivery per configuration.
6. **Slow dependency:** slow down the listener to observe queue depth, unacked count, latency, and memory.
7. **Poison message:** verify bounded retries and dead-lettering work.
8. **Duplicate delivery:** resend the same eventId and verify consumer idempotency.
9. **Load test:** compare multiple prefetch levels under identical concurrency and representative workloads.
10. **Ordering:** verify application ordering boundaries when multiple consumers process concurrently.

In prefetch tests, intentionally keep the listener busy or block ACK to observe the limit. If the listener ACKs immediately, unacknowledged counts may not build up enough to demonstrate QoS. Measure at both the broker and consumer, not merely by counting method invocations.

## 14. Tuning workflow in production environments

You can apply the following workflow when deploying RabbitMQ consumers:

1. Identify container type, acknowledge mode, consumer count, and channel creation behavior.
2. Measure message size, listener duration, and downstream resource limits.
3. Pick an initial finite prefetch, such as 1 or 10 depending on workload.
4. Keep concurrency and workload constant during the baseline measurement.
5. Measure throughput, p95/p99 latency, messages_ready, messages_unacknowledged, redeliveries, and memory.
6. Step prefetch up or down to find the balance point.
7. Only after stabilizing prefetch, experiment with tuning concurrency.
8. Re-verify whenever payload size, listener logic, or dependencies change.
9. Document configuration values, rationale, and measurement results for future comparison.

There is no single optimal prefetch value for every queue. Queues with small, fast-processed events may need different settings than queues with large messages or tasks calling multiple external services. The final value must be grounded in actual load and business SLOs.

Prefetch is a delivery-throttling tool on the RabbitMQ consumer side. By understanding unacknowledged messages, acknowledgement modes, QoS scope, concurrency, and memory cost, teams can select appropriate limits to balance throughput, fairness, and latency. Combining prefetch with idempotency, bounded retries, dead-lettering, and observability keeps application event flows over AMQP stable as load rises or consumers encounter failures.
