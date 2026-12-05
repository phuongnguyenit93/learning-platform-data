# Partition key

When an application emits many events concurrently, the system must decide which partition, queue, or consumer each event goes to. That decision directly impacts processing order, scalability, and load distribution. A partition key is a stable value used to group related events into the same processing lane.

In a Spring Modulith system, distinguish between two routing layers. Inside the application, Spring Modulith delivers application events to registered listeners based on event type and module boundaries. When events are externalized to a message broker such as Kafka, the partition key belongs to the transport layer and determines how the broker partitions messages. A well-chosen partition key preserves ordering within the required business scope while distributing load across partitions.

This article explains how to choose partition keys by aggregate, tenant, and ordering needs; how to carry keys through the event pipeline; constraints when changing partition counts; how to handle hot partitions, duplicates, and schemas; and what tests to write.

## 1. What problem does a partition key solve?

Suppose a system processes `OrderPlaced`, `PaymentCaptured`, and `OrderShipped` events. For a single order, the business may require events to be processed in the order they occurred. Meanwhile, events for different orders can be processed in parallel.

If all events are sent into a single partition, ordering is easy to manage, but throughput is bottlenecked by a single processing stream. If distributed randomly across multiple partitions, concurrency improves, yet events for the same order can reach different consumers and complete out of order.

A partition key establishes a grouping rule:

- Events with the same key are routed to the same partition by the broker's partitioning algorithm.
- Different keys can be distributed across different partitions.
- On brokers that guarantee ordering within each partition such as Kafka, events sharing a key can be read in the order they were written to that partition.

For example, using `orderId` as the key:

~~~text
Partition 0: order-A / OrderPlaced
              order-A / PaymentCaptured
              order-A / OrderShipped

Partition 1: order-B / OrderPlaced
              order-B / PaymentFailed

Partition 2: order-C / OrderPlaced
              order-C / PaymentCaptured
~~~

Events for `order-A` all land in partition 0; `order-B` and `order-C` can be processed independently in other partitions. The specific partition assignments in the example are illustrative; the broker determines actual placement using the partitioner and runtime configuration.

A partition key does not impose global ordering across the entire system. It defines the scope of events that must be grouped together so the broker can guarantee ordering within a partition.

## 2. Distinguishing module routing and broker partitioning

Spring Modulith organizes modules around business boundaries. `ApplicationEventPublisher` publishes events inside the application, while listeners such as `@ApplicationModuleListener` receive matching events. The Event Publication Registry can track publications per listener and support recovering incomplete publications.

Those mechanisms do not automatically distribute listeners by partition key. In the internal flow, which listener receives an event is determined by event type and listener configuration. If a listener runs asynchronously, ordering and concurrency depend on the execution mechanism and application design.

Only when an event crosses process boundaries to a broker does the partition key participate in selecting a partition or processing group. A typical flow:

~~~mermaid
flowchart LR
    A[Business module] --> B[Application event]
    B --> C[Event Publication Registry]
    C --> D[Externalization or outbox relay]
    D --> E[Message broker]
    E --> F[Partitioner uses partition key]
    F --> G[Partition 0]
    F --> H[Partition 1]
    F --> I[Partition 2]
    G --> J[Consumer group]
    H --> J
    I --> J
~~~

For instance, the Order module publishes `OrderPlaced`. An internal listener may update a read model within the same application. If the event needs to reach external services, an adapter or relay converts it into a message keyed by `orderId`. The same event can serve both internal listeners and the externalization pipeline; the two delivery paths may have different semantics, retries, and states.

Do not ascribe partition-key semantics to `@ApplicationModuleListener` if the implementation does not use that key. Set the key at the transport layer when constructing messages for the broker.

## 3. Choosing partition keys by aggregate

### 3.1. Aggregate ID is a strong default

When changes to the same aggregate must stay ordered, use the aggregate ID as the partition key. For example:

- `orderId` for the order lifecycle.
- `accountId` for account balance changes.
- `shipmentId` for shipping updates.
- `customerId` if events require customer-level ordering.

The key should match the exact scope that the business requires to be serialized. If two events only need ordering within the same order, avoid using `customerId`, which would force every order from a customer into the same partition.

Example of an event carrying an aggregate identifier and sequence:

~~~java
public record OrderEvent(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        String eventType,
        Instant occurredAt
) {}
~~~

When sending the event to Kafka, the adapter uses `orderId` as the key:

~~~java
@Component
@RequiredArgsConstructor
class OrderEventPublisher {

    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public CompletableFuture<SendResult<String, OrderEvent>> publish(
            OrderEvent event
    ) {
        String key = event.orderId().toString();

        return kafkaTemplate.send(
                "order-events",
                key,
                event
        );
    }
}
~~~

This example uses Spring Kafka to illustrate passing the key. Serializers, topics, broker acknowledgements, and error handling must be configured per application. If using Spring Modulith externalization or an outbox relay, propagate the partition key from the event/metadata to the message record at the corresponding adapter; exact APIs depend on the integration and library version.

### 3.2. Keys must remain stable across the event lifecycle

Events for the same aggregate must produce the exact same key. Do not use values that change on each publish attempt, such as timestamps, new random UUIDs, or retry attempt IDs.

The key should be derived once from business data with a stable identifier. On retry or replay, reuse the original key. Generating a fresh key on each send can cause the broker to place the same event in a different partition, breaking the desired ordering.

For events persisted in an outbox, you can store `aggregate_id` separately and use it as the key when the relay sends the message. Avoid extracting keys by ad-hoc JSON payload parsing scattered across multiple places; maintain a single centralized, tested mapping rule.

### 3.3. Key vs. event ID

An event ID identifies a single event occurrence and is typically used for deduplication. A partition key identifies the group of events that belong on the same partition. These two values serve different purposes:

| Value | Example | Purpose |
|---|---|---|
| eventId | evt-7f... | Identifies the event, prevents duplicate processing |
| aggregateId | order-42 | Groups events of one aggregate onto the same partition |
| correlationId | checkout-91 | Links steps across a business flow |
| causationId | evt-previous | Points to the event/command that caused the current event |

Do not use `eventId` as the partition key if the goal is preserving per-aggregate order; each event has a distinct `eventId`, so events will not be grouped together.

## 4. Choosing key scope: aggregate, tenant, or composite?

No single key fits every application. Pick the narrowest scope that still satisfies ordering requirements and load isolation.

| Partition key | When appropriate | Risk |
|---|---|---|
| aggregateId | Ordering is needed within one order/account/transaction | Hot aggregates can skew load |
| tenantId | All events of a tenant must be sequential or tenant is the unit of processing | A large tenant can create a hot partition |
| tenantId + aggregateId | Avoid ID collisions across tenants while preserving per-aggregate order | Composite key formatting must be normalized |
| customerId | Aggregates belonging to one customer must be processed sequentially | A highly active customer can create a hotspot |
| eventId | Only when no per-aggregate grouping is needed | Does not preserve business ordering |

In multi-tenant systems, if aggregate IDs are only unique within a tenant, a composite key can be:

~~~java
String partitionKey = tenantId + ":" + orderId;
~~~

If aggregate IDs are globally unique and the tenant is not the serialization boundary, using just the aggregate ID is sufficient. Avoid adding the tenant into the key solely because the system is multi-tenant; every key component should have a business reason.

Composite keys need normalized encoding to prevent ambiguity. If components can contain delimiters, use a format with escaping, length-prefixing, or deterministic encoding. Never allow values like `tenant-a:order-b` to be produced by two inconsistent serialization schemes.

## 5. Kafka partitioning and ordering guarantees

Kafka stores messages in a topic split by partitions. Producers send a key and the partitioner picks the corresponding partition. With the default partitioner, messages with the same key typically map to the same partition as long as partition count and algorithm remain unchanged.

Within a partition, Kafka maintains offset order. Consumers read the partition in that order. In a consumer group, a partition is assigned to one consumer in the group at a time. Therefore, if all events for an aggregate share the same key and land in the same partition, the consumer group can process them in the partition's read order.

However, distinguish three concepts:

- Write order: the order in which messages are appended to the partition by the broker.
- Read order: the order in which a consumer receives messages by offset within the partition.
- Business completion order: the order in which consumer side effects actually commit.

If a consumer processes multiple messages from the same partition asynchronously and commits results out of order, business completion order can diverge from read order. When the business requires sequential execution, the consumer must process sequentially within the partition or use sequence/version checks to detect and reject out-of-order events.

A consumer can validate `orderVersion`:

~~~java
@Transactional
public void handle(OrderEvent event) {
    OrderProjection projection = projections.get(event.orderId());

    if (event.orderVersion() <= projection.version()) {
        return; // stale or already applied event
    }

    if (event.orderVersion() != projection.version() + 1) {
        throw new OutOfOrderEventException(
                event.orderId(),
                projection.version(),
                event.orderVersion()
        );
    }

    projection.apply(event);
    projections.save(projection);
}
~~~

This example assumes projections start from contiguous versions and every version is published. If events are filtered or snapshots skip versions, adjust the sequence rule accordingly. Avoid substituting timestamps for versions when an aggregate has a reliable sequence.

## 6. Partition count and changing partition count

Partition count affects maximum concurrency, load distribution, and key mapping. Increasing partition count can raise concurrency, but it is not neutral with respect to ordering.

With a partitioner based on `hash(key) modulo partitionCount`, changing the partition count can map the same key to a different partition. Older messages stay on the old partition, while new messages may go to a new partition. Consumers read the two partitions independently, so there is no longer a single offset stream guaranteeing order across the entire history of that key.

Before increasing the partition count of a topic that needs per-aggregate ordering, evaluate:

- Can ordering anomalies during the transition window be tolerated?
- Do producers need to be drained or paused before the change?
- Can you create a new versioned topic and cut over at a checkpoint?
- Do consumers check aggregate sequence numbers to detect out-of-order events?
- Do downstream systems rely on broker ordering or maintain their own versioning?

If strict ordering must hold over years, plan partitioning and migration strategies upfront. One option is introducing a new topic with the new partitioning scheme, performing controlled replay/catch-up, and switching consumers. Implementation details depend on the broker and downtime tolerances.

Do not pick a partition count solely from the desired number of consumers. Weigh throughput, message size, concurrently active aggregates, latency, and operational overhead.

## 7. Hot partitions and load distribution

A good partition key preserves ordering, yet it can also create a hot partition. If one key generates far more events than others, all events for that key funnel into a single partition. Adding more consumers will not speed up processing if that hot partition can still only be owned by one consumer in the group at a time.

Signs of a hot partition:

- One partition exhibits high lag while other partitions remain nearly empty.
- Throughput or byte rate varies dramatically across partitions.
- Consumers spend most of their time processing a handful of keys.
- One tenant or aggregate produces far more events than the rest.

Mitigation approaches:

1. Measure key distribution before changing strategies.
2. Verify whether ordering is truly required at the aggregate, tenant, or full-entity level.
3. If the key is too broad, narrow the serialization scope, such as moving from `customerId` down to `orderId` when business rules permit.
4. If a single aggregate genuinely demands very high throughput, consider splitting the aggregate or designing a sequence-controlled pipeline.
5. Separate event streams with vastly different load profiles into dedicated topics when doing so aligns with clear business boundaries.

Do not append a random suffix to a key solely to spread load if events for the same aggregate must stay ordered. Doing so scatters the same aggregate across multiple partitions. Only use suffixed sharding keys when the consumer implements an explicit sequence/merge mechanism and the business accepts that complexity.

## 8. Null keys, changing keys, and duplicates

### 8.1. Null keys

If a producer sends a message without a key, the partitioner may distribute it using round-robin, sticky partitioning, or a client-specific strategy. This works when per-aggregate ordering is unnecessary, but offers no guarantee that related events land in the same partition.

For streams requiring ordering, reject or alert on events missing a key before sending. Do not silently substitute `eventId` or a timestamp as the key.

### 8.2. Changing keys

An aggregate needs a stable key. If the key changes across application versions, events before and after the change can land on two different partitions. When changing identifiers or key strategies, prepare a migration plan and verify sequences.

If aggregates are merged or moved across tenants, define a cutover point and how older events are handled. You may need to store a key version or routing metadata so the relay knows which policy applies to each event.

### 8.3. Duplicates can still occur

A partition key is not an idempotency key and does not stop brokers or producers from sending duplicates. Retries after timeouts can create duplicates; consumers still need `eventId` and deduplication.

A `processed_event` table can enforce a unique constraint by consumer and event ID:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Record the event ID and database side effects in the same transaction. If the consumer calls an external service, pass a dedicated idempotency key to that API or reconcile before retrying. A partition key only groups and orders events within a partition.

## 9. Partition keys across different brokers

Terminology and semantics differ across brokers.

| System | Equivalent mechanism | Things to note |
|---|---|---|
| Apache Kafka | Message key and partitioner | Same key typically maps to the same partition; ordering is per partition |
| RabbitMQ | Routing key combined with exchange and bindings | Routing key selects queues per exchange type; does not automatically preserve per-aggregate ordering across multiple consumers |
| Amazon SQS FIFO | MessageGroupId | Messages in the same group are processed in order within that group; different groups can run concurrently |
| Other brokers/sharding | Routing key or shard key | Must check the product's hashing, ordering, redelivery, and concurrency limits |

Do not map the Kafka partition key concept directly onto a RabbitMQ routing key. In RabbitMQ, the routing key is a string used by an exchange to route messages to queues via bindings; it is not necessarily a stable partitioning key. In SQS FIFO, `MessageGroupId` represents an ordering group and carries service-specific semantics.

When writing adapters, name fields using neutral concepts like `routingKey` or `orderingKey` at the domain/transport boundary, then map them to message keys, routing keys, or `MessageGroupId` per broker. Documentation and tests should explicitly specify the exact semantics.

## 10. Combining partition keys with outbox and Spring Modulith

In a Spring Modulith application, a business service can publish application events inside a transaction. When events must be delivered reliably to a broker, a transactional outbox persists events in the same business transaction. A relay reads the outbox and dispatches messages with the chosen key.

Example:

~~~java
@Transactional
public UUID place(PlaceOrderCommand command) {
    Order order = orders.place(command);

    OrderPlaced event = new OrderPlaced(
            UUID.randomUUID(),
            order.getId(),
            order.version(),
            clock.instant()
    );

    outbox.append(
            event.eventId(),
            event.orderId(),
            event.orderVersion(),
            "OrderPlaced",
            event
    );

    return order.getId();
}
~~~

The relay takes the aggregate ID from the outbox record as the key:

~~~java
public void publish(OutboxRecord record) {
    String key = record.aggregateId().toString();

    kafkaTemplate.send(
            record.destination(),
            key,
            record.payload()
    );
}
~~~

To preserve order for the same aggregate, the relay must also avoid sending a later version before an earlier version. A key alone does not guarantee order if multiple relays send concurrently and dispatch events for the same aggregate out of order. You can claim per aggregate, serialize sending per key, or let consumers verify sequence numbers and handle gaps.

If the application uses the Event Publication Registry for internal listeners, a completed publication for an internal listener does not mean the broker has received the integration event. The two streams need separate metrics, retries, and states. If using built-in externalization, verify how the adapter resolves destinations, keys, and acknowledgements for your exact library version.

## 11. Observing partitioning and operations

To verify that partition keys are working properly, observe producer, broker, and consumer together.

**Producer:**

- Rate of events missing keys or carrying invalid keys.
- Number of distinct keys and event distribution per key.
- Send error rate, retries, and time waiting for acknowledgement.
- Event counts by event type, tenant, and aggregate.

**Broker:**

- Message rate and byte rate per partition.
- Partition leader/replica health if the broker exposes those concepts.
- Retention, under-replicated partitions, and publish errors.
- Consumer lag per partition.

**Consumer:**

- Throughput, latency, and errors per partition.
- Aggregate sequence gaps or out-of-order events.
- Duplicates filtered out via idempotency.
- Keys or aggregates consuming the majority of processing time.

Do not log full payloads just to find a partition key. Log the key or a safe hash, `eventId`, `aggregateId`, sequence, partition, and `correlationId` for tracing. If a key contains sensitive data, use opaque IDs or stable hashes; never use email addresses, phone numbers, or personal data as keys.

When spotting a hot partition, compare key distribution before increasing partition counts or changing the partitioner. Changing a key can affect ordering and requires a migration just like a message contract change.

## 12. Testing a partition key strategy

Tests should prove that key derivation is deterministic and ordering holds within the required scope.

| Scenario | What to verify |
|---|---|
| Two events for the same aggregate | Identical key is produced |
| Events for two different aggregates | Keys differ per the chosen rule |
| Retrying the same event | Key remains unchanged across attempts |
| Replaying from outbox | Key comes from original metadata, not regenerated |
| Event missing aggregate ID | Rejected or routed to error flow per policy |
| Tenants with colliding IDs | Composite key prevents collisions |
| Key containing delimiter characters | Encoding produces unambiguous values |
| Consumer receives increasing versions | Projection applies in the expected order |
| Consumer sees a missing version | Gap is detected and triggers retry/recovery |
| Two relays publishing the same aggregate | Later version is not sent before earlier version |
| Partition count changes | Migration and ordering behavior are verified |
| Skewed key distribution | Metrics detect the hot partition |

Unit tests for key generation can verify tenant-and-aggregate composition rules. Integration tests with a real broker or compatible broker environment should verify that messages actually land in the expected partitions and consumers observe the intended ordering.

A test that only asserts `KafkaTemplate.send(topic, key, payload)` was called with the right key does not prove the broker partitioner and consumer behave correctly. For critical ordering requirements, verify end-to-end at the broker level.

## 13. Partition key selection workflow

When designing a new event stream, follow this sequence:

1. Identify the event type and target audience: internal Spring Modulith listeners or an external broker.
2. Identify the business boundary requiring ordering: aggregate, tenant, or another grouping.
3. Choose a stable ID as the key and define its encoding.
4. Store the key in metadata/outbox so retries and replays always reuse the original key.
5. Determine partition count, partitioner, and concurrency based on real throughput.
6. Enforce sequence/version checks in consumers when business ordering matters.
7. Measure key distribution, lag, and hot partitions before increasing partitions or changing keys.
8. Test duplicates, retries, replays, migrations, and out-of-order events.

A good partition key mirrors the business's serialization boundary. In many systems, the aggregate ID is the natural choice because it groups changes for one aggregate while allowing other aggregates to run concurrently. With Spring Modulith, internal event routing still relies on listeners and module boundaries; when events cross to a broker, adapters/relays map the aggregate key to the concrete partitioning or routing mechanism.
