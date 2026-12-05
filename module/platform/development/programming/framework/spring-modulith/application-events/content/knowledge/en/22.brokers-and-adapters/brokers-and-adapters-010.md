# Choosing the Right Broker

*Selecting a message broker and adapter for application events in Spring Modulith*

When an application event needs to travel from a Spring Modulith application to another process, the development team must decide where messages are received and how to connect to it. The message broker is responsible for receiving, storing, routing, and delivering messages according to platform semantics. The adapter connects Spring Modulith's application event model to the broker's concrete API.

Choosing the right broker is an architectural decision driven by how consumers use events, ordering requirements, replay capability, data durability, throughput, and the team's operational capacity. The broker with the most features is not necessarily the best choice; the right broker is the platform that meets real requirements with complexity the team can sustainably maintain.

## 1. Starting from Event Delivery Needs

Before comparing products, identify what the event is used for. An event might notify multiple independent systems, trigger work for workers to process, or form a data stream requiring retention and replay. These needs lead to different topologies and broker choices.

For example, when the `orders` module completes an order:

- The analytics service needs to replay the event stream to build reports.
- The billing service needs to receive each event once in its own processing pipeline.
- The notification service needs to distribute email-sending tasks across workers.

These three needs can share a single business contract `OrderCompleted`, yet how messages are retained and distributed may differ. You can use one topic with multiple consumer groups, one exchange routing to multiple queues, or separate event streams and work queues by purpose.

Answer these questions before selecting a platform:

1. How many independent consumer groups exist? Must a message reach all groups, or only one worker within a group?
2. Do consumers need to replay historical messages after redeployments or data recovery?
3. Must ordering be guaranteed globally, or only per aggregate such as `orderId`?
4. What are the average throughput, peak throughput, message size, and target latency?
5. How long must messages be retained? Is message loss acceptable, or is a recovery mechanism required?
6. Does the system need retries, dead-letters, attribute-based routing, or partition-based distribution?
7. What brokers, operational skills, monitoring tools, and incident response workflows does the team already have?

Never choose a broker based solely on throughput benchmarks. Benchmark results depend on configuration, message size, partition or queue counts, consumer counts, replication, write durability, and networking. Evaluate using a workload close to your real system.

## 2. Comparing Common Broker Models

Common platforms solve overlapping problems, yet differ in how they retain and distribute messages.

| Platform / model | Common strengths | Good fit when | Considerations |
|---|---|---|---|
| Apache Kafka | Partitioned distributed log, retention, consumer groups, and replay capability | High-volume event streams, multiple independent consumers, data replay, and per-partition ordering | Cluster operations, partitions, replication, consumer lag, and schemas require solid management |
| RabbitMQ / AMQP | Exchanges, routing keys, bindings, queues, acknowledgements, and flexible work distribution | Routing messages to queues, task processing, competing consumers, and rule-based routing | Durability, prefetch, retries, dead-letters, and queue limits must be designed; historical replay is not the primary model |
| JMS provider | Standard messaging API in Java/Jakarta ecosystems, supporting queues and topics per provider | Organization standardized on JMS or integrating with existing enterprise middleware | Features, protocols, scalability, and operations depend on the specific provider |
| Cloud-managed messaging services | Reduces broker infrastructure operations, integrates with IAM and cloud ecosystems | System already runs on a cloud provider and prefers managed messaging services | Vendor lock-in, service limits, traffic-based pricing, and portability must be evaluated |

Kafka is commonly viewed as an event log readable by offset. RabbitMQ is commonly used as a broker routing and distributing messages to queues. JMS defines a programming API; actual operational characteristics depend on the message broker implementing that API. Cloud services may provide queues, topics, or both, yet naming alone does not guarantee semantics identical to Kafka or RabbitMQ.

## 3. Choosing Kafka When Event Streams and Replay Are Needed

Kafka fits when events form a time-ordered data stream of lasting value that multiple consumers read independently. Producers write messages to topics; topics are split into partitions for parallel scaling. Consumer groups maintain their own offsets, so the analytics group can read the same stream as the billing group without consuming messages away from each other.

Kafka is worth considering when:

- Multiple consumer groups need to consume the same event stream at their own pace.
- Messages must be replayable within a retention window to rebuild projections or recover consumers.
- Throughput is high and workloads can be sharded across partitions.
- Ordering must be preserved for events of the same aggregate using a stable message key.
- The team has the operational capability to manage partitions, replication, brokers, offsets, and schemas.

For example, the `orders.events` topic uses `orderId` as the key. Changes to the same order typically land in the same partition, where Kafka preserves message order. This helps consumers reconstruct order state sequentially from events. Ordering is not guaranteed across partitions; a high-traffic key can also create a hot partition.

Kafka does not automatically make consumer business processing happen once. Consumers can re-read messages if offsets have not committed or during group rebalances. Combine proper offset commits, idempotent processing, and reconciliation for external side effects. Retention is also bounded; replay is only available while messages remain stored.

## 4. Choosing RabbitMQ or AMQP When Routing and Queues Are Needed

RabbitMQ fits when messages need flexible routing to one or more queues. Producers publish to an exchange; the exchange uses direct, topic, fanout, or headers routing to select queues via bindings. Consumers pull messages from queues and confirm processing with acknowledgements.

RabbitMQ is worth considering when:

- One event needs to be distributed to multiple independent queues.
- Routing keys or headers determine which consumer groups receive a message.
- Tasks need to be shared across multiple workers reading from the same queue.
- Acknowledgements, retries, and dead-letter queues are needed along a work-processing flow.
- The system needs request/reply or other messaging patterns supported by the broker.

For example, the `orders.events` exchange receives routing key `orders.completed`. Bindings can deliver the message to `billing.order-completed` and `analytics.order-events`. Each queue has its own consumers and processing policies. The producer only needs to know the logical target; queue topology is managed at the integration and operations layer.

Queues are not long-term event stores by default. Messages can be removed from queues after acknowledgement; if historical replay is needed, design dedicated storage or an event log stream. With multiple consumers, retries, and requeues, processing order can shift. If business logic requires ordering, bound concurrency or add a sequence/version to detect out-of-order messages.

## 5. Choosing JMS or Managed Messaging Services

JMS fits when an organization already runs message-oriented middleware and Java applications need to integrate via a standard API. However, JMS is an API contract; persistence, routing, clustering, throughput, replay, and administration depend on the provider. Evaluate the specific product in use and its proprietary extensions before assuming two JMS providers behave identically.

Managed messaging services fit when a team wants to minimize broker operational overhead. The provider handles most infrastructure, patching, and availability work, while the application focuses on destinations, permissions, retries, and consumers. Check limits on message size, throughput, retention, ordering, redrive, regions, SLAs, and cost. Costs can scale with request volume, data transfer, storage volume, and redelivery counts.

For both models, verify compatibility with your Spring Boot and Spring Modulith versions. If no official integration adapter fits, you can write a custom adapter on top of the platform's API, accepting ownership of the integration code, testing, and operations.

## 6. Role of the Adapter in Spring Modulith

Business modules should publish application events using Spring's application event mechanism. The adapter handles forwarding marked events to the broker. This structure keeps business code independent of Kafka producer APIs, RabbitMQ exchanges, or JMS destinations.

Example of an event marked for externalization:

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

The business service simply publishes the event inside a transaction:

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

`orders.completed` is a target identifier defined by application convention. The configured adapter can map the target to a Kafka topic, an AMQP exchange/routing key, or a corresponding destination. The annotation does not automatically create topics, queues, exchanges, permissions, or schema registries. Mapping behavior and transport properties belong to the integration module and broker configuration.

Spring Modulith provides integration modules for several messaging platforms, such as Kafka and AMQP. Exact dependency names, configuration, and capabilities vary by version. Pick the module version compatible with your application's Spring Modulith release and read the corresponding documentation before configuring. For other providers, a custom adapter may be needed.

The adapter should focus on transport responsibilities: target mapping, payload serialization, sending messages, handling broker responses, and reporting publication outcomes. Avoid putting business rules like “which orders are allowed to complete” into the adapter.

## 7. Publication Registry and Transaction Boundaries

Sending a message over the network and committing a business database are two operations across two separate systems. If the broker receives a message while the business transaction rolls back, consumers see an invalid event. If the transaction commits while the application crashes before sending the message, the broker may miss the event.

Spring Modulith's Event Publication Registry tracks publications to be processed for listeners or externalization targets. With appropriate persistence configured, publication records are written within the business transaction boundary; the adapter delivers the event post-commit and updates publication status upon completion. If a send fails or the process crashes mid-flight, incomplete publications can be detected for retry or resubmission according to application policy.

This model enables delivery recovery without forcing business services to call the broker directly. However, if the broker received a message before the application recorded publication completion, a resend can produce a duplicate message. Do not claim end-to-end exactly-once merely because a publication registry or broker transaction is present.

Consumers must be idempotent. Use a stable event ID as a deduplication key, record processed state in the same transaction as consumer data updates, and pass idempotency keys when calling external systems if APIs support them. For irreversible side effects, establish a reconciliation workflow.

## 8. Choosing Based on Reliability and Delivery Semantics

Do not just ask whether a broker “guarantees delivery.” Determine precisely what is guaranteed, within what scope, and which configuration conditions must hold.

| Requirement | Questions to verify |
|---|---|
| Durability | Do messages survive broker restarts or node failures? How are replication and persistence enabled? |
| Acknowledgement | Does the producer receive confirmation when the broker buffers in memory, writes durably, or replicates? When does the consumer ack? |
| Retry | Are messages retried at producer, adapter, broker, or consumer? Are backoff and limits configured? |
| Dead-letter | Where do failing messages go, who monitors them, and how are they replayed? |
| Ordering | Is order guaranteed globally, per partition, per queue, or per key? Can retries alter order? |
| Replay | Can already-processed messages be re-read? What are retention limits and offset selection rules? |
| Duplicates | Can duplicates occur during timeouts, restarts, or lost acknowledgements? |
| Backpressure | What happens when consumers fall behind producers? Are queue limits, lag alerts, or flow control in place? |

As a rule, design assuming messages can be delivered at least once and make consumers idempotent, unless there is a clear reason to pick different semantics. Exactly-once typically applies only within a specific transaction or platform boundary; side effects spanning multiple systems still require idempotency and reconciliation.

## 9. Serialization, Schemas, and Message Size

Brokers transmit bytes or messages in a format agreed upon by producers and consumers. Choose serializers based on compatibility, validation tooling, and schema evolution needs. JSON is easy to inspect and widely compatible; Avro, Protobuf, or other schema-driven formats can fit when stricter contracts and compact payloads are required. No single format is best for every system.

A message contract should include an event ID, event type, occurrence timestamp, schema version, and correlation metadata when needed. Avoid serializing JPA entities or internal objects directly, as they shift during refactoring. Send only the data consumers need; oversized messages increase network, storage, and latency costs.

If the broker or ecosystem supports a schema registry, define compatibility rules for adding, removing, or modifying fields. Even without a schema registry, manage schemas using versions, JSON fixtures, and contract tests. Producers and consumers must have compatible rollout plans during upgrades.

## 10. Security and Operations

A broker is a security boundary between processes. Producers should only have publish permissions to required destinations; consumers should only subscribe to authorized streams. Use TLS, platform authentication mechanisms, centralized secret management, and credential rotation policies. Never put tokens, passwords, or unnecessary sensitive data into payloads, headers, or destination names.

Choosing a broker is also choosing an operational model. Know who is responsible for upgrades, backups, restores, capacity planning, certificates, access controls, alerting, and incident response. With managed services, infrastructure burden drops, yet the team still owns quotas, destinations, permissions, retries, consumer lag, and costs.

Metrics to observe include:

- Publish success rate, failures by destination, and broker acknowledgement latency.
- Count of incomplete publications and age of the oldest publication.
- Consumer lag or queue depth, consumption rate, and unacknowledged messages.
- Retry, redelivery, dead-letter, and duplicate event counts.
- Storage usage, throughput, partition skew, or abnormally loaded queues.
- Event ID, correlation ID, and trace ID to link logs across producer, adapter, broker, and consumer.

Do not log full payloads by default. Log event IDs, targets, schema versions, statuses, and error codes to investigate while minimizing business data exposure.

## 11. Testing Adapters and Brokers

Unit tests for business services should confirm events are emitted on valid business state transitions. Adapter tests should verify target mapping, serialization, and broker response handling. Integration tests must verify behavior with a real broker or compatible test environment.

Key scenarios include:

1. **Transaction commit:** events are externalized only after the business transaction commits.
2. **Transaction rollback:** rolled-back changes produce no external messages.
3. **Target mapping:** logical targets map to the expected topic, exchange, or destination.
4. **Serialization:** payloads include event ID, type, timestamp, and schema version matching the contract.
5. **Broker unavailable:** connection failures are recorded; incomplete publications can be retried or resubmitted.
6. **Duplicate delivery:** consumers receive the same event multiple times, yet side effects apply only once.
7. **Ordering and routing:** messages land in the right partition, queue, or consumer group per intended topology.
8. **Security:** producers and consumers hold only required permissions; connections use secure configuration.
9. **Load and backpressure:** slow consumers do not exhaust system memory or let queues/lag grow out of control.

Mock brokers help unit-test mapping, but do not prove durability, acknowledgements, routing, partitioning, authentication, or redelivery behave correctly. Use integration tests for broker-dependent semantics.

## 12. Decision and Migration Workflow

A broker selection workflow can follow these steps:

1. **Capture requirements:** document consumer groups, throughput, latency, ordering, retention, replay, and acceptable data loss.
2. **Select the model:** decide whether you need an event log, publish-subscribe, work-queue distribution, or a combination.
3. **Evaluate candidates:** compare brokers on semantics, Spring ecosystem support, operational skills, security, cost, and SLAs.
4. **Load-test realistic workloads:** measure throughput and latency with realistic message sizes, consumer counts, and failure modes.
5. **Define contracts:** align on event types, schemas, targets, routing, idempotency, and versioning.
6. **Deploy consumers first:** ensure consumers can read the schema and process messages before producers broadcast widely.
7. **Monitor and scale:** observe publications, lag, queue depth, retries, and costs; tune partitions, workers, or retention from real data.

When migrating from one broker to another, avoid changing event contracts and delivery semantics at the same time. You can introduce a new adapter for the same logical targets, run controlled parallel execution, reconcile event IDs and consumer outcomes, and then shift traffic in phases. Plan how to drain remaining backlog and avoid emitting two streams that cause duplicate side effects.

## 13. Key Takeaways

- Choose a broker based on consumer needs, ordering, retention, replay, throughput, and operational capacity.
- Kafka suits partitioned event streams with consumer groups and replay; RabbitMQ/AMQP suits flexible routing and queue work distribution.
- JMS is a messaging API whose concrete behavior depends on the provider; managed services reduce infrastructure burden yet bring their own quotas, costs, and semantics.
- Spring Modulith adapters map externalized events to brokers; logical targets do not automatically provision topology or permissions.
- The publication registry helps track and recover post-commit delivery; consumers must still handle duplicates safely.
- Real-broker testing, operational observability, and schema management are integral parts of platform selection.

When the broker aligns with consumption patterns, the adapter cleanly separates application events from transport APIs, and the publication registry paired with idempotent consumers handles failures, a Spring Modulith application can communicate reliably without tying business modules to specific messaging technologies.
