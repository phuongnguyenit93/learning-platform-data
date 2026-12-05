# Consumer group

When application events are forwarded from a Spring Modulith application to a message broker, multiple consumers can read the same event stream concurrently. A consumer group defines which consumers share a workload and how the broker distributes messages among them. Designing groups properly improves concurrency, scales instance counts, and decouples different business capabilities consuming the same event.

The consumer group concept is most commonly associated with Apache Kafka. In Kafka, consumers sharing the same `group.id` coordinate to divide reading a topic's partitions. Consumers in different groups read independently, so each group can receive the topic's entire stream of records. This is a broker-level distribution model; it has separate boundaries and offset mechanisms from application event listeners running inside a Spring Modulith application.

## 1. What problem does a consumer group solve?

Suppose the order module publishes `OrderPlaced`. The inventory module needs to reserve stock, the billing module needs to prepare payment collection, and the analytics system needs to update metrics. These consumers perform independent work, yet each job may need multiple instances to handle load.

Consumer groups let you organize instances by processing purpose:

- `inventory` instances read together under the `inventory-service` group, splitting order handling among themselves.
- `billing` instances read together under the `billing-service` group, sharing the billing work.
- The `analytics` group reads a separate stream to update analytics data.

Each group maintains its own reading progress. The fact that the inventory group has processed a record does not cause the billing group to lose that record. Within a single group, consumers coordinate to distribute partitions and store shared reading progress per partition.

## 2. How do consumer groups work in Kafka?

Kafka stores records in topics and splits a topic into one or more partitions. Within a consumer group, at any given time, each partition is assigned to at most one consumer member. One consumer can receive multiple partitions; a single partition is not read concurrently by two members of the same group during normal operation.

For example, the `orders` topic has four partitions and the `inventory-service` group has two consumers:

```mermaid
flowchart TB
    T[Kafka topic: orders]
    T --> P0[Partition 0]
    T --> P1[Partition 1]
    T --> P2[Partition 2]
    T --> P3[Partition 3]
    subgraph G[Consumer group: inventory-service]
        C1[Consumer instance A]
        C2[Consumer instance B]
    end
    P0 --> C1
    P1 --> C1
    P2 --> C2
    P3 --> C2
```

In this example, each instance processes two partitions. When instance C is added, Kafka can redistribute the partitions across the three members. When a member stops or leaves the group, the broker performs a rebalance so the remaining members take over its partitions.

The number of partitions caps the maximum concurrency within a group at any point in time. If a topic has four partitions but a group has six consumers, at least two consumers will be assigned no partitions. Increasing instances beyond the partition count does not automatically increase the group's read throughput. To increase parallelism, consider partition count, consumer processing speed, downstream system capacity, and ordering requirements together.

Different groups receive the same topic independently:

```mermaid
flowchart LR
    T[Topic: orders]
    T --> GI[Group: inventory-service]
    T --> GB[Group: billing-service]
    T --> GA[Group: analytics-service]
    GI --> I[Reserve inventory]
    GB --> B[Billing]
    GA --> A[Analytics]
```

This is the key difference between the two ways of setting a group ID:

| Configuration | Behavior |
| --- | --- |
| Multiple instances using the same `group.id` | Shares workload; each partition is assigned to one member in the group. |
| Separate capabilities using different `group.id` values | Each group has its own progress and independently reads the topic's records. |
| Generating a new group ID on every startup | The broker treats it as a new group; whether old records are read depends on the offset reset policy. |

## 3. Group ID and offsets

`group.id` is the stable identifier of a logical consumer group. Kafka stores offsets per group and partition. An offset indicates how far a group has progressed in a partition; it represents the group's consumption progress, not the business state of an order.

For example, the `inventory-service` group may have committed offsets up to record 120 of partition 0, while the `billing-service` group has committed only up to record 95 of the same partition. The two groups progress independently.

Choose group IDs after the business workload, such as `inventory-service`, `billing-service`, or `order-analytics`. Instances performing the same responsibility share an ID. Production, staging, and development environments typically need separate group IDs so test traffic does not alter production consumption progress.

A group ID should remain stable across restarts. If the application generates a random ID on each startup, Kafka sees a brand-new group. When a group has no committed offset yet, `auto.offset.reset` decides where reading begins, such as `earliest` or `latest`. Choose this policy deliberately to avoid accidentally replaying full history or skipping older records.

Committed offsets are the progress signal recorded by Kafka. If a consumer commits an offset before business side effects are durably saved, the process might stop after the commit and before completing the work; that record could then be skipped on restart. If the consumer completes the side effect but stops before committing the offset, the record may be redelivered. Therefore, the order of processing and committing must be designed alongside consumer idempotency.

## 4. Consumer groups and event boundaries in Spring Modulith

Spring Modulith organizes application events across modules inside the same application. One module publishes an event via `ApplicationEventPublisher`; another module can register an `@ApplicationModuleListener` to handle it after commit. The Event Publication Registry tracks publications to transactional listeners, helping the application know which listeners finished and which publications need reprocessing.

These internal listeners do not automatically become Kafka consumer groups. If an application event has multiple internal listeners, each listener represents a separate business reaction. The registry tracks publications per listener. A consumer group, by contrast, is the broker's mechanism for distributing records across multiple instances belonging to the same logical workload.

An application can use both layers:

1. The source module publishes an application event within its business transaction.
2. Internal listeners handle reactions belonging to the same application.
3. Events marked as externalized are forwarded through the broker integration adapter.
4. Kafka stores records in a topic and distributes them to external consumer groups.

Example of an event marked for externalization:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

`orders` is the logical target declared for externalization. The adapter configured in the application is responsible for mapping that target to a broker destination, such as a Kafka topic. Adapter configuration, serializers, schemas, and delivery guarantees must match the Spring Modulith version and messaging infrastructure in use.

A Kafka consumer in a receiving application can declare a group ID as follows:

```java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOrderConsumer {

    private final InventoryService inventory;

    InventoryOrderConsumer(InventoryService inventory) {
        this.inventory = inventory;
    }

    @KafkaListener(topics = "orders", groupId = "inventory-service")
    void onOrderPlaced(OrderPlaced event) {
        inventory.reserveFor(event.orderId());
    }
}
```

The consumer example assumes the application has configured a Kafka listener container, deserializer, or message converter to convert payloads into `OrderPlaced`. The `@KafkaListener` annotation belongs to Spring for Apache Kafka; it is not a Spring Modulith annotation. Another consumer handling billing can read the same topic with group ID `billing-service`.

When communication is only needed between modules inside the same application, using application events and internal listeners is usually sufficient. Consumer groups become necessary when events cross a broker and multiple instances or independent applications need to consume the message stream.

## 5. Choosing groups by business responsibility

A group should represent one logical workload with a shared goal, processing rules, and consumption progress. For instance, three replicas of the inventory service all handling stock reservation use one `inventory-service` group. The billing service needs to track its own progress, so it uses the `billing-service` group.

Do not share one group between two independent business capabilities simply because both read from the `orders` topic. If inventory and billing share a group, Kafka distributes each record to one of the two consumer types per partition assignment; each record might reach only one capability when both capabilities need the event. Use two separate groups so both receive the stream.

Conversely, do not create a separate group for each replica of the same service if the goal is load sharing. Every new group maintains its own offsets and may re-read the entire stream depending on reset configuration. That multiplies processing and broker resource usage without achieving the desired workload sharing.

When defining a group, answer these questions:

- Do the consumers perform the same business responsibility?
- Can they divide partition processing among themselves?
- Do they need independent reading progress from other consumers?
- When one consumer finishes a record, do the other consumers also need to process that same record?
- Does the group need to replay history independently to build projections or reports?

If two consumers have significantly different retry policies, data retention needs, or replay requirements, splitting them into separate groups usually makes independent management easier.

## 6. Partition keys and processing order

Kafka guarantees record ordering within a single partition. To write events belonging to the same business entity into the same partition, producers commonly select a stable key, such as `orderId`. Records with the same key are typically routed to the same partition according to the configured partitioner.

For example, `OrderPlaced`, `PaymentCaptured`, and `OrderCancelled` for the same order can use `orderId` as the key. This allows consumers to observe that order's records in order within the partition. However, it does not establish global ordering across all orders or across multiple topics.

```java
// Illustrative example: using orderId as the record key when sending a message.
kafkaTemplate.send("orders", event.orderId().toString(), event);
```

The snippet above illustrates choosing the key at the Kafka producer layer. When using Spring Modulith externalization, how keys are set depends on the adapter and corresponding routing configuration; do not assume the target value in `@Externalized` automatically becomes the Kafka record key.

Partition count and key distribution directly affect concurrency. If one key accounts for most of the traffic, the partition receiving that key can become a hotspot even while other partitions sit idle. Increasing partitions can also alter how keys map under certain partitioner configurations, so consider ordering impact before changing a topic.

If the business requires per-order sequencing, the consumer must also avoid concurrently processing records with the same key in a way that reorders them. An asynchronous operation dispatched earlier that finishes later than a subsequent operation can corrupt business state even though records were read in order.

## 7. Rebalances and redelivery handling

A rebalance occurs when group membership changes or partition metadata changes. Kafka reassigns partitions among members. During this phase, consumers may temporarily pause receiving records; in-flight work must be managed to prevent committing wrong offsets or producing duplicate side effects.

Common causes include:

- A new instance joins or an existing instance leaves the group.
- A container restarts, loses connectivity, or fails to send heartbeats on time.
- Record processing takes longer than the consumer's configured limit.
- The topic's partition count changes.

Consumers must handle scenarios where records are redelivered after a rebalance. Never assume a record is delivered only once. Bound processing time, tune poll/heartbeat settings appropriately, shut consumers down cleanly, and design business operations to be idempotent.

If processing a record takes a long time, choose an appropriate strategy: increase the allowed processing window, offload heavy work to workers with dedicated acknowledgement mechanisms, or pause partitions via listener container capabilities. Avoid raising timeouts arbitrarily, as doing so may merely mask a hung consumer.

## 8. Retries, offsets, and dead-letter topics

When a consumer encounters an error, the retry policy must match the error type and ordering requirements. Transient errors such as service timeouts can be retried with backoff. Invalid data errors may never self-resolve and should be routed to a dead-letter topic (DLT) or manual remediation workflow.

A processing pipeline typically involves these decisions:

1. Determine whether an error is retryable or permanent.
2. Bound retry attempts and backoff intervals to prevent load spikes.
3. Decide when offsets are committed after successful handling or moving a message to a DLT.
4. Store enough metadata to correlate the original message, error, attempt count, and consumer group.
5. Maintain a DLT replay procedure once the root cause is resolved.

Retrying on the same partition can delay subsequent records or alter ordering if failed messages are moved to a retry topic while subsequent records continue running. For business flows requiring per-key ordering, design retries and DLTs so later states cannot overtake earlier states erroneously.

Committing offsets and updating a database are two separate operations unless an integrated transaction mechanism is in place. If a consumer commits the offset before the database commits, side effects can be lost. If the database commits first and the consumer stops before committing the offset, the record can be redelivered. A common design is to embrace at-least-once delivery and use idempotency to handle duplicates safely.

Do not treat a DLT as an unmanaged permanent dumping ground. Establish retention, backlog alerts, access control, data repair workflows, and controlled replay procedures. During replay, preserve or map appropriate idempotency keys to avoid creating duplicate transactions.

## 9. Idempotency and business side effects

A consumer may receive the same record again when an offset has not been committed, during a group rebalance, or when an application recovers from failure. Therefore, processing logic should be idempotent: processing the same message multiple times still yields one correct business outcome.

Common techniques:

- Use a stable event ID as a deduplication key.
- Persist an inbox/processed-message record in the same transaction as the business state change.
- Enforce unique constraints on operations such as inventory reservation, payment capture, or notification delivery.
- Pass a stable idempotency key when calling external APIs.
- Check current state and execute conditional state transitions within a transaction.

For example, an inbox table can store `consumer_name`, `event_id`, and `processed_at`, with a unique constraint on the `(consumer_name, event_id)` pair. The consumer records the event ID and updates business state in the same transaction. When a message is redelivered, the existing record signals that the work is already complete. This is an application-owned pattern; it does not appear automatically simply from using a consumer group.

Broker-level exactly-once semantics do not automatically guarantee once-only execution for all external side effects. If a consumer makes HTTP calls or updates a separate database, design idempotency or coordinated transactions specifically across that boundary. State the system's actual guarantees clearly rather than relying solely on configuration labels for delivery semantics.

## 10. Observing consumer groups

Monitoring group health helps detect slow consumers, overloaded partitions, or persistent message errors. Useful metrics include:

| Metric | Operational meaning |
| --- | --- |
| Consumer lag per partition | Distance between the latest record position and the group's committed offset. |
| Age of oldest unprocessed record | Shows how long a business operation has been waiting. |
| Member count and assignment | Detects members leaving the group, unassigned partitions, or uneven distribution. |
| Rebalance count and duration | Identifies groups experiencing continuous instability. |
| Processing latency and error rate | Measures throughput speed and failures by event type. |
| Retry/DLT volume | Surfaces recurring errors or unprocessable messages. |

Low lag does not always mean business work is finished. A consumer might commit an offset and execute side effects asynchronously elsewhere. Combine broker metrics with business state, the source application's publication registry, and consumer processing status.

Logs should include event ID, business key, topic, partition, offset, and group ID to correlate incidents across producer, broker, and consumer. Avoid logging full sensitive payloads if metadata alone suffices for investigation.

## 11. Testing consumer groups

Testing should confirm distribution behavior and business correctness across multiple instances:

- **Load sharing within a group:** two consumers in the same group process distinct partitions and do not unintentionally process the same partition concurrently.
- **Fan-out across groups:** inventory and billing using different group IDs both receive the topic's records.
- **Adding or losing members:** the group rebalances and resumes processing once assignments stabilize.
- **Offsets and restarts:** committed records are not re-read under normal policy; uncommitted records can be redelivered.
- **Idempotency:** redelivering an event does not create duplicate reservations or payments.
- **Per-key ordering:** events sharing a business key are processed according to the designed rules.
- **Retries and DLT:** transient errors are retried, unprocessable messages are routed per policy, and they can be replayed after remediation.
- **Externalization:** selected events externalize to the intended target; internal events are not emitted externally by accident.

Use integration tests with a real broker or equivalent test environment, create multi-partition topics, and launch multiple consumer members. Tests that merely invoke listener methods directly cannot verify partition assignment, offsets, rebalances, or fan-out across groups.

## 12. Common misconceptions

- **A consumer group is not a module boundary.** Module boundaries are enforced by Spring Modulith inside the application structure; a group is a broker message distribution mechanism.
- **Same topic does not mean same group.** Independent business capabilities typically need separate group IDs so each receives the complete stream of events.
- **Adding consumers does not always increase throughput.** Partition count and downstream capacity bound maximum parallelism.
- **One record does not mean processed only once.** Rebalances, retries, and offset commit timing can lead to redelivery.
- **An offset is not business state.** Offsets only reflect consumption progress recorded by the broker.
- **Consumer groups do not replace the Event Publication Registry.** The registry tracks internal Spring Modulith publications; broker groups distribute records in messaging infrastructure.
- **Brokers have different models.** Kafka uses group IDs and partition assignments; RabbitMQ typically uses competing consumers on a shared queue, while fan-out to independent workloads is commonly structured with separate queues bound to an exchange. Do not mechanically apply Kafka terminology and guarantees to every broker.

## Design checklist

- [ ] Each group represents one logical workload sharing a single processing goal.
- [ ] Replicas of the same workload share a stable group ID.
- [ ] Capabilities needing independent consumption use separate group IDs.
- [ ] Partition count matches target throughput and desired concurrency.
- [ ] Partition keys align with business ordering requirements.
- [ ] Offsets are committed only under a strategy consistent with durably persisted side effects.
- [ ] Consumers are idempotent and handle redelivered records safely.
- [ ] Retry, backoff, DLT, and replay policies are in place.
- [ ] Monitoring covers lag, record age, rebalances, errors, and DLTs.
- [ ] Tests cover multiple members, multiple groups, restarts, and redelivery scenarios.

Consumer groups enable scaling a single workload and isolating consumption progress across business capabilities. When properly combined with Spring Modulith externalization, partition keys, offsets, idempotency, and operational observability, an application can distribute events reliably while keeping each module's and each consumer's responsibilities clear.
