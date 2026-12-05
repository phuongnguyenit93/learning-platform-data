# Topics and queues

*Routing application events to the right consumer groups via a broker*

When an application event crosses the boundary of a Spring Modulith application, the system must decide where the message goes and which components will receive it. Brokers typically provide two common organizational models: **topics** and **queues**. A topic fits when an event needs to be received independently by multiple interested system groups; a queue fits when work needs to be distributed across a group of workers. Choosing the right model allows modules to communicate through stable contracts, reduces direct coupling, and keeps processing load under control.

Spring Modulith allows marking application events for externalization and declaring a target identifier. The broker integration maps that target to a concrete topic, exchange, queue, or destination. Therefore, routing design must align both the business meaning of the event and the delivery semantics provided by the broker.

## 1. Topics and queues solve two different needs

Imagine the `orders` module emits `OrderCompleted`. The analytics system needs the event to update reports, the notification service needs to send an email, and the billing module needs to generate an invoice. These three parties process the same event for different reasons. Each party should have an independent consumption stream so that the pace or failure of one party does not stall the others.

Conversely, when the system needs to create a task to send an email, multiple workers may pull jobs from a single queue. Each task only needs to be successfully processed by one worker in the group. This is the work distribution model.

| Criterion | Topic / publish-subscribe | Queue / competing consumers |
|---|---|---|
| Purpose | Broadcast an event type to multiple interested groups | Distribute work across a pool of workers |
| Consumption relationship | Each subscription or consumer group has its own consumption stream | Consumers read from the same queue and split messages among themselves |
| Scaling | Add a new subscription or consumer group for a new use case | Add workers to increase the group's processing capacity |
| Failure of one receiver | Can be isolated per subscription/group | Typically affects message handling in that queue until retried or forwarded |
| Example | `orders.completed` for analytics, billing, and notifications | `email.delivery` for email-sending workers |

Naming and implementation details vary by broker. Kafka uses topics and consumer groups; RabbitMQ uses exchanges that route messages into one or more queues. Do not treat a Kafka "topic" and a RabbitMQ "topic exchange" as the same physical construct.

## 2. Topic: one event, multiple independent consumption streams

A topic typically represents a stream of events sharing a subject or contract. A producer publishes messages to the topic; subscriptions or consumer groups consume that stream independently. For example:

```text
                    +--> consumer group analytics
                    |
orders.completed ---+--> consumer group invoicing
                    |
                    +--> consumer group notifications
```

In Kafka, each consumer group maintains its own offsets. Consumers within the same group divide the topic's partitions; a message in a given partition is processed by one consumer in that group at a time. Another group can read the same message according to its own offsets. Thus, the three groups `analytics`, `invoicing`, and `notifications` can all receive `OrderCompleted` without competing with one another for messages.

A topic is appropriate when each group needs to control its own consumption rate, processing timing, and retry policy. If the notification service goes down temporarily, the analytics group can continue reading its messages as long as the data stays within the retention window and the consumer stays within recovery limits.

A topic does not automatically guarantee that every consumer receives messages indefinitely. You must configure appropriate retention, replication, partitions, access permissions, and offset policies. With Kafka, messages are usually retained according to the topic's storage policy rather than deleted immediately once a consumer reads them.

## 3. Queue: distributing work across workers

A queue fits tasks shared by a pool of workers. For instance, an application creates an email-sending request and pushes a message to the `email.delivery` queue. Multiple workers read from the queue; the broker delivers each message to one worker, and the message is acknowledged after successful processing according to the broker's mechanism.

```text
                 +--> worker 1
email.delivery --+--> worker 2
                 +--> worker 3
```

In the competing consumers model, workers share the load. When a worker is slow or stops, the broker can redeliver unacknowledged messages as configured. This improves resilience, but it also means a worker may have performed side effects before losing its connection and then receive the message again. Consumers still need to be idempotent.

Queues typically have a message lifecycle tied to acknowledgement, retries, dead-lettering, and storage policies. You need to configure durability, message persistence, visibility/acknowledgement timeouts if supported by the broker, delivery attempt limits, and dead-letter queues. These options are broker capabilities and are not created automatically just by naming a target on an application event.

## 4. RabbitMQ: exchanges routing into queues

In RabbitMQ, producers normally publish messages to an exchange. The exchange applies a routing type and bindings to decide which queues receive the message. A queue can receive from multiple bindings; an exchange can route messages to multiple queues.

Common exchange types:

| Exchange | Routing mechanism | Use case |
|---|---|---|
| Direct | Routing key must match the binding key exactly | Routing by specific event type or target group |
| Topic | Routing key matches patterns made of dot-separated segments | Routing by subject and hierarchy, e.g., `orders.completed` |
| Fanout | Sends to every bound queue | Broadcasting the same message to multiple queues without routing key filtering |
| Headers | Matches based on message headers | Routing based on metadata instead of routing key |

With a topic exchange, `*` matches exactly one segment and `#` matches zero or more segments. For example, a binding `orders.*` can receive `orders.completed` or `orders.cancelled`; a binding `orders.#` can additionally receive `orders.payment.failed`. Each bound queue is an independent consumption stream. If three queues bind with matching patterns, all three queues can receive a copy of the message.

```text
Producer
   |
   v
orders.events (topic exchange)
   |-- orders.completed --> queue analytics.events
   |-- orders.completed --> queue invoice.commands
   +-- orders.# ---------> queue audit.events
```

In this example, `analytics.events` and `invoice.commands` receive order completion events; `audit.events` receives all events in the `orders` family. The queue name describes the consumption purpose, while the routing key describes the message topic. Keeping these two concepts separate allows changing consumer groups without forcing the producer to know about individual queues.

## 5. Kafka: topics, partitions, and consumer groups

Kafka organizes messages into topics with one or more partitions. A producer can specify a key; the partitioner uses the key to pick a partition, so messages with the same key usually go to the same partition. Kafka preserves order within a single partition, not globally across all partitions.

A consumer group is the coordination unit for reading a topic. Consumers in the same group are assigned partitions; typically each partition is assigned to at most one consumer in the group at any given time. If the group has fewer consumers than partitions, one consumer may handle multiple partitions. If the group has more consumers than partitions, some consumers will remain unassigned.

For example, the `orders.events` topic has six partitions. If the `billing` group has three consumers, each consumer can process two partitions. If the `analytics` group has six consumers, it can process each partition in parallel. Both groups still read the same topic stream using their own offsets.

Choose message keys according to business ordering requirements. If changes to the same order must be processed in sequence, `orderId` is a sensible key. Using a random key can spread events for the same order across multiple partitions and process them concurrently, complicating state reconstruction. Conversely, a key with disproportionately high traffic can create a hot partition and limit throughput.

A consumer group is not a physical queue. It is a mechanism for coordinating offsets and partition assignments on a topic. Each independent group can read the same messages; consumers within the same group split messages by partition.

## 6. Declaring routing intent with Spring Modulith

In Spring Modulith, a business module can mark an event for externalization with `@Externalized`. The target identifier expresses the logical destination; the integration adapter is responsible for interpreting the identifier and sending the message according to broker configuration.

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.completed")
public record OrderCompleted(
    UUID eventId,
    UUID orderId,
    Instant completedAt
) {}
```

The business service publishes the event within a transaction:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CompleteOrder {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    CompleteOrder(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();
        events.publishEvent(new OrderCompleted(
            UUID.randomUUID(), orderId, clock.instant()
        ));
    }
}
```

In this example, `orders.completed` is a logical target identifier chosen by application convention. The Kafka adapter can map it to a topic; the RabbitMQ adapter can map it to an exchange and routing key, and then use bindings to deliver messages to queues. This mapping happens at the integration layer; the annotation does not itself declare partitions, consumer groups, exchanges, queues, or bindings.

Keep the publishing module dependent only on business contracts and Spring's publishing mechanism. Do not embed consumer-specific queue names inside business services, as doing so forces the producer to know the operational topology of every receiving system.

## 7. Designing naming conventions and topology

Topic, exchange, routing key, and queue names should be consistent, discoverable, and reflect their roles accurately:

| Component | Example | Meaning |
|---|---|---|
| Event type | `OrderCompleted` | The business event that occurred |
| Logical target | `orders.completed` | Externalization target defined by application convention |
| Kafka topic | `orders.events` | Stream of order events |
| Kafka message key | `orderId` | Key for selecting partitions and preserving order per order |
| Kafka consumer group | `billing` | Consumer group processing for the billing domain |
| Rabbit exchange | `orders.events` | Entry point for applying routing |
| Rabbit routing key | `orders.completed` | Subject matched against bindings |
| Rabbit queue | `billing.order-completed` | Dedicated queue for the billing consumer |

There is no need to create a separate topic or queue for every event class if multiple events belong to the same stream and have compatible schemas. Conversely, do not lump unrelated message types into a single topic if they have vastly different retention, access control, ordering, or traffic profiles.

When deciding topology, consider:

- The number of independent consumer groups and likelihood of new consumers being added.
- Ordering requirements per aggregate or business category.
- Traffic volume, message size, partitions, and concurrency level.
- Retention, replay, acknowledgement, retries, and dead-letter handling.
- Security boundaries, publish/subscribe permissions, and what data may be shared.
- How to evolve schemas and topology changes without disrupting existing consumers.

## 8. Transactions, reliability, and handling duplicate messages

Event publishing must be tied to the business transaction. If a message is sent before the transaction commits, consumers could observe a change that is later rolled back. If the transaction commits but the application stops before publishing, the message might never reach the broker. Spring Modulith's Event Publication Registry helps track publications and identify incomplete event deliveries, depending on the configured persistence and integration.

When a broker or adapter retries, messages can be delivered more than once. With Kafka, a consumer may re-read messages after a restart or when offsets have not been committed; with RabbitMQ, unacknowledged messages can be redelivered. Consequently, consumers should record processed `eventId`s and apply side effects in the same transaction:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void handle(OrderCompleted event) {
    if (inbox.existsById(event.eventId())) {
        return;
    }

    billingProjection.recordCompletedOrder(event.orderId());
    inbox.save(new ProcessedEvent(event.eventId()));
}
```

Place a unique constraint on `eventId` to guard against multiple workers receiving the same event concurrently. If the consumer calls external systems, pass an idempotency key or use a reconciliation process; a local transaction cannot guarantee that side effects in another service occur only once.

For transient errors, use retries with backoff, jitter, and a maximum attempt limit. Non-recoverable errors such as invalid schemas should go to a dead-letter queue or an investigation queue. Avoid infinite retries because a poison or incompatible message can tie up resources and block other messages.

## 9. Ordering, partitioning, and scalability

Message routing does not guarantee business ordering by itself. Kafka only preserves order within a single partition; RabbitMQ can alter observed order when multiple consumers, retries, requeues, or multiple queues are involved. If the business requires ordering, clearly define the scope: system-wide, per customer, per order, or per aggregate.

A common pattern is using the aggregate ID as the partition key or routing key. With Kafka, the key routes events for the same aggregate to the same partition. With RabbitMQ, routing keys can direct events for an aggregate to a specific queue or queue group, though consumers must be designed to avoid out-of-order concurrent processing. Sequence numbers or aggregate versions can be used to detect late or missing events.

Consumer scaling also depends on topology. Increasing consumers in a Kafka group only increases parallelism up to the number of partitions. Adding workers reading from the same RabbitMQ queue can increase throughput, but you must weigh ordering and downstream load. A queue or partition with heavily skewed traffic can become a bottleneck.

## 10. Security and routing observability

The broker is a security boundary between processes. Grant publish permissions only to producers and subscribe permissions only to authorized consumers; use TLS and the platform's authentication mechanisms. Do not put tokens, passwords, or unnecessary sensitive data into payloads, headers, or routing keys. Routing keys and topic names often show up in operational tools, so they must not contain secrets.

To troubleshoot an event that did not arrive where expected, track:

- Event ID, correlation ID, and trace ID across producer, broker, and consumer.
- Target identifier and the actual destination chosen by the adapter.
- Publish success rate, errors per destination, and age of pending publications.
- Kafka: partition, offset, consumer group lag, and rebalances.
- RabbitMQ: queue depth, unacknowledged messages, redeliveries, and dead-letter counts.
- Latency from when the event occurred until each consumer completes processing.

Do not log full payloads by default. Logging routing metadata, event identifiers, and error codes is usually sufficient to locate a message without exposing business data.

## 11. Testing topology and routing

Routing tests must prove that messages reach the intended receiving groups and are not misrouted to others. Cases to cover:

1. **Target mapping:** an event with `@Externalized` maps to the expected topic or exchange per adapter configuration.
2. **Multiple receiving groups:** an event on a topic is received by independent consumer groups; or a RabbitMQ message is routed to all queues with matching bindings.
3. **Competing consumers queue:** multiple workers read from one queue and share load according to broker semantics.
4. **Routing key:** verify direct/topic/fanout bindings or partition key selection rules against realistic scenarios.
5. **Transaction rollback:** when the publisher rolls back, no message representing uncommitted changes is emitted.
6. **Retries and duplicates:** simulate failures, redeliveries, or re-reads and confirm consumers are idempotent.
7. **Ordering:** publish multiple events for the same aggregate and verify ordering within the chosen business scope.
8. **Access control:** producers and consumers can only access authorized destinations.

Unit tests can check target or routing key selection rules. Integration tests with a compatible broker should verify topology, serializers, bindings, partitions, acknowledgements, and access control. Mocking an adapter does not prove that the actual broker configuration is valid.

## 12. Troubleshooting workflow

When a consumer does not receive an event, trace the path from producer to broker to consumer. First confirm the publisher transaction committed and the publication was recorded in the registry. Next check the target identifier, destination mapping, connectivity, and publish permissions. Then confirm the topic or exchange exists, the routing key or binding matches, the message entered the broker, and the consumer is subscribed to the right topic, group, or queue.

If the message reached the broker but has not been processed, inspect consumer lag, queue depth, worker health, offsets or acknowledgements, and deserialization errors. If a message landed in a dead-letter queue, preserve the event ID and failure reason before deciding whether to fix the payload or configuration and replay it. When replaying or resubmitting, preserve the event ID so consumers recognize the redelivery and avoid duplicating side effects.

Do not delete queues, reset offsets, or purge topics as a first troubleshooting step. Those actions can cause message loss or force consumers to reprocess large volumes of data. Only perform them under an operational procedure after assessing blast radius and recovery plans.

## 13. Key takeaways

- Topics fit publish-subscribe: multiple independent consumer groups can receive the same event stream.
- Queues fit competing consumers: a pool of workers shares the workload.
- Kafka uses topics, partitions, and consumer groups; RabbitMQ uses exchanges, routing keys, bindings, and queues.
- `@Externalized` declares the event and logical target; the adapter together with broker configuration determines the actual destination and routing.
- Messages may be redelivered; consumers must be idempotent, retries must be bounded, and observability must be in place.
- Choose keys, partitions, queues, and bindings according to ordering, traffic, retention, security, and recovery requirements.

When the topic and queue model accurately reflects consumption needs, externalization targets are mapped cleanly, and consumers handle duplicates safely, a Spring Modulith system can scale event communication over a broker while keeping business modules independent of downstream topology.
