# Avoiding Shared Topics Turning into Tightly Coupled Contracts

In Kafka, a topic can be written to by multiple producers and read by multiple consumers. This sharing capability is valuable for distributing events across services. However, when multiple application teams write unrelated types of data into a generic topic such as **events** or **system-events**, the topic easily becomes an implicit contract that every party must interpret the same way.

When that contract changes, one producer can accidentally break multiple consumers. Teams also become locked into shared partitioning rules, retention, compaction, access permissions, and schema release cycles. This creates tight coupling at both the data and operational levels.

The design goal is not to create a separate topic for every single record. Rather, it is to draw topic boundaries around business ownership and operational characteristics, publish governed schemas, and let each consumer evolve independently within agreed contract limits.

## 1. When Does a Shared Topic Become a Problem?

A topic read by multiple consumers is not automatically a bad design. That is how Kafka supports fan-out: multiple consumer groups can read the same stream at independent paces. Problems arise when a topic becomes an arbitrary dumping ground for data from different business domains or systems with conflicting needs.

For example, suppose a topic named **events** receives all of the following record types:

- **OrderPlaced** from Order Service.
- **PaymentCaptured** from Payment Service.
- **CustomerAddressChanged** from Customer Service.
- **InventoryAdjusted** from Inventory Service.
- **EmailDeliveryFailed** from Notification Service.

Each record may have a different schema, key, data sensitivity, and retention lifecycle. Consumers must read the topic and inspect an **eventType** field to classify records. Adding a new event type can require consumers to update parsers, filters, and routing logic. When one producer changes a schema or partitioning rule, the impact can ripple into unrelated applications.

A catch-all topic commonly introduces these forms of coupling:

1. **Schema coupling:** consumers must recognize all payload variants or explicitly handle unrecognized types.
2. **Naming and semantic coupling:** changing `eventType`, field names, or field meanings can cause existing consumers to misinterpret data.
3. **Partitioning coupling:** unrelated events are forced into a single key strategy and partition count despite differing ordering or throughput needs.
4. **Retention coupling:** events requiring different retention lifetimes are forced to share one topic retention policy.
5. **Security coupling:** topic-level read permissions may expose unrelated record types to a consumer that should not see them.
6. **Operational coupling:** a traffic spike in one event type affects resource usage and latency for all consumers reading that topic.

A shared topic should only be chosen when records genuinely belong to one cohesive data stream with compatible partitioning, retention policies, and governance boundaries.

## 2. Distinguish Sharing a Stream from Mixing Contracts

Kafka allows multiple independent consumer groups to read a single topic. For instance, the **orders.events** topic can be consumed by:

- Group **fulfillment** to prepare shipments.
- Group **notification** to send alerts.
- Group **analytics** to aggregate metrics.

Each group tracks its own offsets. When group **fulfillment** reads a record, that record does not disappear or deprive group **analytics** of reading it. This is purposeful stream sharing: one clearly owned event contract consumed by multiple parties.

By contrast, if an **events** topic mixes orders, payments, customers, and notifications, every consumer must understand a bundle of unrelated contracts. Consumer groups isolate reading progress, not schemas, access permissions, retention, or topic partitioning rules.

| Design | Characteristics | Coupling Risk |
|---|---|---|
| One topic per domain or related event family | Multiple consumers share one clearly owned contract | Usually manageable with clear schemas and policies |
| One catch-all topic for all system events | Unrelated contracts coexist in one log | High: schema, key, retention, security, and traffic are mixed |
| A dedicated topic per consumer | Each application gets its own data copy | May reduce read coupling, but multiplies replication and sync jobs |
| Source topic and derived topics | Source events have an owner; derived streams serve specific needs | Clear boundaries; requires managing pipeline and output schema |

Do not create a dedicated topic for every consumer mechanically. When multiple consumers need the same business events, let them read the same source topic using separate consumer groups. Create derived topics only when there is a real need to transform, filter, aggregate, mask data, or enforce different storage policies.

## 3. Choose Topic Boundaries by Business Domain

A practical starting point is identifying **the service or business domain that owns the event**. Topic names should clearly indicate the data source and subject to producers, consumers, and operators.

Examples:

~~~text
orders.events
payments.events
customers.events
inventory.events
notifications.delivery-events
~~~

These names are not strict Kafka rules; they are illustrative naming conventions that communicate ownership and data domain.

Within a domain, multiple events with matching traits can share a topic if they share:

- The same owner and publishing rules.
- The same ordering needs, typically keyed by the same entity type.
- The same retention or compaction requirements.
- The same security boundaries and authorized consumer audience.
- Compatible traffic patterns and operational SLAs.

For example, **orders.events** can carry **OrderPlaced**, **OrderCancelled**, and **OrderShipped** if they all belong to the order lifecycle, are keyed by `orderId`, share retention policies, and are governed by the Order domain.

However, if **orders.events** must retain full history while **orders.current-state** needs only the latest state per key with compaction enabled, those two streams belong in separate topics. Conflicting storage policies are a clear reason to split.

### When Should Topics Be Split?

| Signal | Decision to Consider |
|---|---|
| Events belong to different business domains with different owners | Split topics by domain |
| Different keys or ordering scopes are needed | Split topics to apply appropriate partition strategies |
| Different retention or cleanup policies apply | Split topics |
| Different sensitivity levels or read permissions exist | Split topics along security boundaries |
| One event type has dominant volume impacting others | Split topics or design dedicated partitioning |
| Events share owner, compatible schemas, and lifecycle | Keep together with a clear envelope and schemas |

Minimizing topic count is not an optimization goal by itself. Every topic and partition incurs metadata, file, broker, and operational overhead—so split when contract or policy boundaries genuinely diverge.

## 4. Establish Clear Event Contracts

A topic becomes easy to consume when producers publish verifiable contracts and consumers know how to interpret records. A contract should specify at least:

- **Event name:** describes the fact that happened, such as **OrderPlaced**.
- **Owner:** team or service accountable for data meaning and quality.
- **Schema:** field types, required vs. optional fields, and compatibility rules.
- **Key:** entity or aggregate used for partitioning and ordering.
- **Timestamp:** distinction between business occurrence time and Kafka record timestamp.
- **Event ID:** stable identifier allowing consumers to recognize the same event across retries or replays.
- **Evolution rules:** how fields are added, deprecated, or modified without breaking existing consumers.

Example order event envelope:

~~~json
{
  "eventId": "evt-91b2",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-11-20T09:30:00Z",
  "producer": "order-service",
  "aggregateId": "order-1042",
  "data": {
    "customerId": "customer-88",
    "totalAmount": 1250000,
    "currency": "VND"
  }
}
~~~

The producer can use **order-1042** as the Kafka key. Consumers rely on `eventType` and published schemas to decode the value. `eventId`, `schemaVersion`, and `occurredAt` serve distinct roles: identity, schema compatibility, and business event time.

Never treat an envelope as an excuse to funnel every event from every domain into a single topic. An envelope standardizes record metadata, but cannot reconcile differing retention, security, ordering, and ownership boundaries across domains.

### Controlled Schema Evolution

Producers and consumers are often deployed independently. Schemas therefore need explicit compatibility rules. Common guidelines include:

- Prefer adding optional fields with sensible defaults over changing the meaning of existing fields.
- Do not change the data type of an existing field while older consumers cannot handle it.
- Never reuse an old field name for a new concept.
- Validate compatibility with Schema Registry or equivalent checks before release.
- Document deprecated fields, support windows, and removal timelines.

Incompatible changes may call for a new contract version or a new topic alongside a consumer migration plan. Avoid appending a version suffix to a topic name for minor field additions; topic versioning is useful only when compatibility boundaries or deployment constraints genuinely require separation.

## 5. Keys and Partitions Are Part of the Contract

A topic defines more than storage location. Partition count and key selection affect ordering, parallelism, and broker load.

For example, if lifecycle events of an order must be processed in sequence, producers should use `orderId` as the key:

~~~text
key = order-1042

OrderPlaced
PaymentAuthorized
OrderShipped
~~~

With the default partitioner, identical keys route to the same partition under stable partitioning conditions. Kafka guarantees ordering within a partition, not globally across partitions.

If a topic mixes order, payment, and telemetry events while forcing one key convention, some partitions may run hot or consumers must process unrelated records together. When domains need different ordering, partition counts, or load distribution, separating topics is usually simpler.

Note also that increasing partition counts can alter key-to-partition mappings for new records under the default partitioner. If applications depend on long-lived per-entity ordering, evaluate partition count changes and migration plans beforehand.

## 6. Shared Topics Also Share Retention and Security

Retention and cleanup policies apply at the topic level. If a topic holds events needing 7-day retention alongside events needing 1-year retention, one policy cannot satisfy both well.

Similarly, a compacted topic retains the latest state per key. If multiple event types share a key in a compacted topic, a newer record for one type can cause older records of other types with the same key to be removed during compaction. Use compaction only when the key-value model truly represents the desired state; if event history is required, configure an appropriate cleanup policy.

Security is another critical boundary. Kafka ACLs typically govern resources such as topics and consumer groups. Once an application has read access to a shared topic, it can read every record in that topic; filtering by `eventType` on the consumer side is not access control. When domains have differing read permissions, separate topics and assign least-privilege ACLs.

Before merging two event families into one topic, ask:

- Do they share retention duration and cleanup policy?
- Can they use the same key strategy and ordering guarantees?
- Should the same set of applications have read access to all records?
- Can their traffic share partitions without noisy-neighbor impact?
- Is there a single owner accountable for contracts and schema changes?

If the answers diverge meaningfully, split the topics or create derived streams with dedicated policies.

## 7. Implementation Example with Spring Kafka

Assume Order Service owns **orders.events**. It publishes events after persisting orders. Fulfillment Service and Analytics Service read the same topic using two separate consumer groups:

An illustrative event payload modeled as a Java record:

~~~java
public record OrderEvent(
    String orderId,
    String eventType,
    String status
) {}
~~~

~~~java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(OrderEvent event) {
        kafkaTemplate.send(
            "orders.events",
            event.orderId(),
            event
        );
    }
}
~~~

Fulfillment consumer:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class FulfillmentConsumer {
    @KafkaListener(
        topics = "orders.events",
        groupId = "fulfillment"
    )
    public void onOrderEvent(OrderEvent event) {
        // Update order fulfillment preparation workflow.
    }
}
~~~

Analytics consumer:

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAnalyticsConsumer {
    @KafkaListener(
        topics = "orders.events",
        groupId = "order-analytics"
    )
    public void onOrderEvent(OrderEvent event) {
        // Update order analytics metrics.
    }
}
~~~

The two groups read the same topic independently. If two consumers belong to the same group, Kafka distributes partitions among them to share load; they do not each receive an independent copy of every record.

This example assumes `OrderEvent` is an agreed contract. Production applications should configure proper serializers/deserializers, manage schemas, handle errors, and consider transactional outbox so database commits and event publication do not diverge.

If Analytics needs enriched or aggregated data with separate retention, you can create a derived topic such as **orders.analytics-view**. The pipeline producing that topic owns its output schema; Analytics does not have to ask Order Service to alter source events just to serve one query requirement.

## 8. Pre-Implementation Topic Design Process

A development team can follow this process:

1. **Identify the event-owning producer.** Record which service owns the meaning and schema releases.
2. **Group events by shared lifecycle and policies.** Share a topic only when key, ordering, retention, security, and traffic are compatible.
3. **Define keys and partitions.** Determine the entity needing ordering, target concurrency, and hot-partition risks.
4. **Publish schemas and compatibility rules.** Consumers must know how to handle new fields, unknown events, and schema versions.
5. **Select retention and cleanup policies.** Distinguish event history topics from compacted state topics.
6. **Grant topic-scoped permissions.** Producers receive write access only to their owned topics; consumers read only required topics.
7. **Test consumers independently.** Verify adding new events, adding consumer groups, compatible schema updates, and slow-consumer behavior.
8. **Manage changes systematically.** Announce deprecations, track consumers still on old contracts, and retire versions only after migrations complete.

A simple contract table can live alongside the system's technical documentation:

| Topic | Producer Owner | Key | Event Group | Policy |
|---|---|---|---|---|
| orders.events | Order Service | orderId | Order lifecycle | Full history, multiple consumer groups |
| payments.events | Payment Service | paymentId | Payment lifecycle | ACLs and retention aligned with payment data |
| customers.state | Customer Service | customerId | Latest state | Compaction |
| orders.analytics-view | Analytics pipeline | orderId | Transformed data | Retention tailored for analytical queries |

Names and policies in the table are illustrative; adjust them to your real system's storage, security, and compliance requirements.

## 9. Common Misconceptions

**"Fewer topics are always easier to operate."** Not necessarily. One catch-all topic reduces initial topic count at the expense of higher schema, access-control, partitioning, and consumer complexity.

**"Every consumer needs its own topic."** Incorrect. Multiple consumer groups can read the same topic with independent offsets. Derived topics are only needed for transformations or differing policies.

**"Consumer groups completely isolate contracts."** Incorrect. Groups isolate consumption progress and partition assignment, not topic schemas, retention, ACLs, or key strategies.

**"Adding an eventType field makes merging any events safe."** Insufficient. An `eventType` field classifies payloads, but does not resolve partitioning, retention, compaction, security, or ownership conflicts.

**"Schema Registry makes a shared catch-all topic safe automatically."** Not automatically. A registry governs schemas and compatibility; it cannot determine whether a topic has sound domain boundaries or which consumers should access which data.

**"A small field rename won't affect consumers."** Incorrect. Consumers can depend on field names and meanings. Changes must follow agreed compatibility rules.

## 10. Quick Self-Check

1. Is multiple consumer groups reading `orders.events` bad coupling? — No. That is normal fan-out when a topic has one clear contract.
2. Why does a single `events` topic holding all data types create tight coupling? — Because producers and consumers share schemas, key strategies, retention, security, and operational rules.
3. Do consumer groups isolate ACLs and retention per event type? — No. Those policies belong to the topic or corresponding resources.
4. When should a topic be split? — When ownership, ordering, keys, retention, cleanup policy, security, or traffic differ meaningfully.
5. Does each consumer need a separate topic? — No. Use separate consumer groups if only independent reading progress is needed.
6. Why do compacted topics require carefully designed keys? — Compaction preserves only the latest state per key and can discard older records sharing that key.
7. What problem does Schema Registry solve? — Schema management and compatibility verification; it does not replace topic boundary decisions.
8. Who owns the event contract? — The producer or business domain owning the event must publish and govern its meaning, schema, and evolution roadmap.

A resilient Kafka design allows multiple consumers to share events without forcing unrelated business domains to evolve in lockstep. Start from event ownership and business meaning, then define topic boundaries around keys, ordering, retention, security, and traffic. A topic is part of your data contract; keeping contracts clear enables producers and consumers to evolve independently within agreed bounds.
