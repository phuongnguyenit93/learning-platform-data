# Routing key

## What role does a routing key play?

When an application event is externalized to a broker, the application needs to determine two pieces of information: which destination the message is sent to, and which routing key the message carries within that destination. Spring Modulith calls the second piece of information the *routing key*.

A routing key allows a broker or message client to group, partition, or route messages according to an attribute of the event. For example, all events related to the same order can carry `orderId` as the key. With Kafka, the key is used as the message key to select a partition. With AMQP such as RabbitMQ, the key is used as the routing key so an exchange forwards the message to a queue with a matching binding.

In Spring Modulith, the target and key can be declared together in the value of the `@Externalized` annotation in the form:

~~~text
<target>::<key>
~~~

The part before `::` is the routing target; the part after is the routing key. The key can be a static value or a Spring Expression Language (SpEL) expression evaluated against the event instance.

For example:

~~~java
@Externalized("commerce.orders.v1::#{#this.orderId()}")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

In this example:

- `commerce.orders.v1` is the logical target mapped to a broker destination.
- `#{#this.orderId()}` extracts `orderId` from the event to create the routing key.
- `#this` represents the event instance being externalized.
- Events with the same `orderId` will have the same key, allowing the broker to apply the same partitioning or routing rule to them.

If only `@Externalized("commerce.orders.v1")` is declared, Spring Modulith does not specify an explicit routing key; the broker integration uses its default behavior.

## Distinguishing target, routing key, and message payload

These three parts serve distinct purposes:

| Component | Purpose | Example |
|---|---|---|
| Target | Identifies the logical destination | commerce.orders.v1 |
| Routing key | Partitions or routes the message within the destination | 7f...a91 (order ID) |
| Payload | The event content the consumer needs to process | OrderConfirmed along with order data |

The target typically maps to a Kafka topic or an AMQP exchange. The routing key does not replace the target, nor is it the full business content. The payload must still contain the data the consumer needs for processing.

You should also distinguish a routing key from related concepts:

- **Kafka message key** is used to determine the partition via the partitioner. Identical keys are typically sent to the same partition, which helps preserve the relative order of messages sharing that key within that partition.
- **AMQP routing key** is used by an exchange to match against queue bindings. The routing outcome depends on the exchange type and bindings.
- **Consumer group** is a group of consumers coordinating to consume messages. It is not a routing key.
- **Event ID** identifies a single event publication for tracing or deduplication. The event ID may differ from the routing key: many different event IDs can belong to the same order ID.

There is no single physical meaning for a routing key across all brokers. You need to understand the adapter in use to know how the key is interpreted.

## Routing keys in Kafka and AMQP

Spring Modulith supports brokers through separate integration artifacts. The meaning of the key depends on the chosen broker:

| Integration | Target | Routing key |
|---|---|---|
| Kafka | Topic | Kafka message key |
| AMQP / RabbitMQ | Exchange | AMQP routing key |
| JMS | Destination per JMS configuration | Routing keys are not supported in this integration |
| Spring Messaging | MessageChannel matching the target name | Routing information is forwarded via message headers for downstream components to handle |

With Kafka, the key is commonly used to select a partition. Events with the same key normally go to the same partition, though ordering is only guaranteed within that partition and according to producer/broker semantics. A key does not create a global ordering across all orders.

With RabbitMQ, the routing key is matched by an exchange against bindings:

- Direct exchanges perform an exact match between the routing key and the binding key.
- Topic exchanges match based on dot-delimited segments and wildcards such as `*` or `#`.
- Fanout exchanges broadcast messages to all bound queues and do not use the routing key to select queues.

Therefore, a key that is valid from a Java standpoint can still fail to reach the desired queue if no corresponding binding exists.

## Choosing keys by aggregate to preserve processing order

A common choice is to use the aggregate identifier as the key. For example, the `OrderPlaced`, `OrderConfirmed`, and `OrderCancelled` events for the same order all use `orderId`.

~~~java
@Externalized("commerce.orders.v1::#{#this.orderId()}")
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}

@Externalized("commerce.orders.v1::#{#this.orderId()}")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}

@Externalized("commerce.orders.v1::#{#this.orderId()}")
public record OrderCancelled(
    UUID eventId,
    UUID orderId,
    String reason,
    Instant occurredAt
) {}
~~~

With Kafka, this ensures events for the same order are mapped to the same partition according to the configured partitioner. Consumers can process the sequence of events for an aggregate in the order provided by the partition.

With RabbitMQ, using an order ID as the routing key only helps routing if the exchange and queue bindings are designed to accept that key. If every order ID is distinct, bindings need a suitable strategy; you cannot assume a queue will receive every key simply because a key was generated.

Avoid using the event ID as the key if the goal is to group events by aggregate. Event IDs typically differ on each emission, so events for the same aggregate could be scattered across multiple partitions.

## Choosing keys by business category

An aggregate ID is not always the best choice. The key should reflect the unit along which the system wants to keep a shared stream or route messages.

| Need | Candidate key | Rationale |
|---|---|---|
| Keep events for the same order on one partition | orderId | Groups changes belonging to one aggregate |
| Group changes for the same customer | customerId | Consumers process per customer profile |
| Route messages by region in a topic exchange | region.eventType | Bindings can select by region and event type |
| Partition load by tenant | tenantId | Events from the same tenant share the same key |
| Analyze by event type | eventType | Consumers can receive and process by event category |

Choose the key based on how consumers process messages and what ordering is required, not merely based on which fields happen to exist on the event. If consumers need to update an aggregate sequentially, the aggregate ID is usually appropriate. If traffic needs to be routed by region, a key expressing the region can be more useful.

## Declaring routing keys with SpEL

The simplest approach is to declare the key directly in the annotation. Spring Modulith uses the event instance as the root object of the SpEL expression.

~~~java
@Externalized("commerce.orders.v1::#{#this.orderId()}")
public record OrderConfirmed(UUID orderId) {}
~~~

You can access Java record accessors like `orderId()`, or methods/getters exposed by the event. For a JavaBean event, for example:

~~~java
@Externalized("commerce.customers.v1::#{#this.getCustomerId()}")
public class CustomerAddressChanged {

    private final UUID customerId;

    public CustomerAddressChanged(UUID customerId) {
        this.customerId = customerId;
    }

    public UUID getCustomerId() {
        return customerId;
    }
}
~~~

When the key requires complex logic, avoid cramming all the rules into the annotation. You can delegate to a Spring bean:

~~~java
@Component
public class OrderRoutingKey {

    public String forEvent(OrderConfirmed event) {
        return event.region() + "." + event.orderId();
    }
}
~~~

~~~java
@Externalized("commerce.orders.v1::#{@orderRoutingKey.forEvent(#this)}")
public record OrderConfirmed(
    UUID orderId,
    String region
) {}
~~~

A key-computing bean allows the rule to be named, reused, and tested independently. Ensure the bean name matches the SpEL reference and that the bean is managed by Spring when externalization processes the event.

Both target and key can use SpEL when dynamic routing is needed. However, only generate targets dynamically when there is a clear operational reason, as the target usually corresponds to a physical destination. Dynamic keys are generally more appropriate for partitioning or routing messages within an already defined destination.

## Configuring routing in Java

When you want to centralize routing rules in configuration rather than annotations, Spring Modulith provides `EventExternalizationConfiguration`. You can register key extractors per event type:

~~~java
@Configuration
class ExternalizationConfiguration {

    @Bean
    EventExternalizationConfiguration eventExternalizationConfiguration() {
        return EventExternalizationConfiguration.externalizing()
            .select(EventExternalizationConfiguration.annotatedAsExternalized())
            .routeKey(
                OrderConfirmed.class,
                event -> event.orderId().toString()
            )
            .build();
    }
}
~~~

`routeKey` registers a function that derives the key from the event instance. The target is still determined by the configured router, such as from `@Externalized`. If you need to decide both target and key per event, use the general routing API of `EventExternalizationConfiguration.Router` (such as `route(...)`) appropriate for your application's Spring Modulith version.

Several points to consider:

- Configure only a single source of truth for deciding the key for each event type to avoid confusing overlapping rules.
- If there is a step mapping the event to another payload, clearly determine whether the key is computed from the original event or the mapped payload. The default API may route based on the original event; `routeMapped()` changes that choice.
- Keep key extraction rules pure, deterministic, and easy to test.
- Check the exact API for the Spring Modulith version you are using.

## Avoiding keys that cause load skew

A good key both satisfies routing requirements and distributes load reasonably. A key with cardinality that is too low can concentrate too many messages into one partition or queue. For example, using a constant value `orders` for every order could send all events into the same Kafka partition.

Conversely, a key with very high cardinality is not necessarily an issue for Kafka, but can make routing/bindings in RabbitMQ difficult to manage if each value requires its own binding.

Consider the following:

- **Cardinality:** How many distinct key values exist under real-world traffic?
- **Skew:** Do a few keys receive disproportionately more messages than the rest?
- **Ordering:** Is ordering required per aggregate, tenant, or business group?
- **Throughput:** Does a hot key bottleneck the processing capacity of a single partition or consumer?
- **Topology:** With AMQP, can bindings handle the expected key set without creating per-entity resources?

Do not pick a key purely for uniform distribution if doing so breaks required business ordering. Balance ordering against scalability, and measure real traffic before adjusting partitions or bindings.

## Protecting data when computing keys

Routing keys can appear in broker metadata, logs, traces, or administration tools. Do not include secrets or sensitive personal data in keys. Prefer stable internal IDs or non-sensitive classification codes.

If a key is derived from data supplied by users or external systems, validate and constrain the values. Avoid passing arbitrary strings directly into routing keys, especially when keys affect topics, queues, or topology. With AMQP topic exchanges, delimiters and wildcards can alter how bindings match. With dynamic configuration, unexpected values can route messages to unintended queues.

Values can be normalized before being used as keys, provided all producers apply the same rule and consumers understand the same convention. If hashing IDs, use a stable algorithm and consistent formatting; do not use runtime-dependent hash codes.

## Testing routing keys

Testing must verify that key values are computed accurately and that the broker uses them for the intended purpose.

| Case | What to verify |
|---|---|
| Event with orderId | The key is generated from the exact order ID |
| Two events for the same aggregate | Identical key |
| Two different aggregates | Different keys when identifiers differ |
| Empty or null key | Behavior is well-defined and does not silently misroute |
| Key with special characters | Does not break binding rules or configuration |
| Event without a routing key | Integration uses the expected default behavior |
| Payload mapping | Key is computed from the original event or mapped payload as designed |
| Kafka | Message key maps to the expected partition under the partitioner |
| RabbitMQ | Routing key matches the binding and messages arrive at the right queue |

Key extraction functions can be covered with unit tests. Integration tests with a broker or equivalent test environment should confirm that messages are sent to the right destination and routed to the intended consumer.

For Kafka, do not assert that two different keys always land in different partitions; the partitioner may map multiple keys to the same partition. What should be tested is that the same key maps consistently under the active partitioner configuration. With RabbitMQ, verify the actual exchange type, routing key, and bindings.

## Observing and troubleshooting routing failures

When an event does not reach the expected consumer, investigate step by step from publisher to broker:

1. Verify the event was published and selected for externalization.
2. Verify the target was resolved correctly.
3. Verify the routing key was computed from the right event instance.
4. Check the broker destination and publish permissions.
5. Check the partitioner or exchange type.
6. Check queue bindings, consumer groups, and subscriptions.
7. Check whether the consumer failed deserialization or rejected the message.

Logs and metrics should include the target, event type, event ID, routing key in a safe form, destination, and publish outcome. If a routing key could contain sensitive data, mask or hash the value in observability outputs.

Tracking message distribution across partitions or queues helps detect hot keys. With Kafka, inspect partition skew and consumer lag. With RabbitMQ, monitor unrouted messages, queue depth, consumer count, and binding health. The Event Publication Registry helps track incomplete externalization publications within the application; it does not replace broker metrics and observability tools.

## Workflow for choosing a routing key

When adding an event that needs externalization, follow these steps in order:

1. Identify the logical destination of the event.
2. Identify consumers that require ordering or need to receive the same group of messages.
3. Choose a stable identifier representing that group, typically the aggregate ID when per-aggregate ordering is needed.
4. Declare the key using `target::key` in `@Externalized`, or configure it via `EventExternalizationConfiguration`.
5. If using SpEL, verify accessors and expressions against real event instances.
6. Verify that the adapter interprets the key properly for the broker: Kafka message key or AMQP routing key.
7. Test partitioning/bindings and missing or invalid key cases.
8. Monitor load distribution, ordering, and routing health after deployment.

A routing key is part of the event delivery contract. By choosing keys aligned with the business unit of processing, keeping values stable, and verifying broker semantics, consumers can receive messages in the appropriate stream without coupling the publisher directly to infrastructure topology.

## References

- Spring Modulith Reference — Working with Application Events, Event Externalization section: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Modulith API — EventExternalizationConfiguration.Router: https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventExternalizationConfiguration.Router.html
