# Event Target Names

## What do target names solve?

When an application event needs to leave a Spring Modulith application for Kafka, RabbitMQ, or another integration system, the publisher must specify where that event should be routed. The target name (*externalization target*) is the identifier used for this routing purpose.

In Spring Modulith, an event can declare its externalization target using the `@Externalized` annotation. For example:

~~~java
import org.springframework.modulith.events.Externalized;

@Externalized("commerce.orders.v1")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

The string `commerce.orders.v1` is the logical target name of the event. The externalization mechanism configured in the application uses this identifier to forward the event to the corresponding destination. The logical name can map to a Kafka topic, a RabbitMQ exchange, or another destination address depending on the integration in use.

Target names separate the business decision "which stream is this event published to?" from broker connection details. The Orders module can publish `OrderConfirmed` without knowing Kafka server addresses, RabbitMQ virtual host names, or infrastructure credentials.

## Distinguishing event type, target, and broker destination

These three concepts are often used interchangeably, yet they answer three distinct questions:

| Concept | Question | Example |
|---|---|---|
| Event type | What happened? | `OrderConfirmed` |
| Externalization target | Which logical integration stream is the event published to? | `commerce.orders.v1` |
| Broker destination | At which physical address does infrastructure receive the event? | Kafka topic `commerce.orders.v1` or corresponding RabbitMQ exchange |

An event type can be published to a target with a different name. A target can also map to different destinations across environments. For example, the same `commerce.orders.v1` target can map to topic `dev.commerce.orders.v1` in development and `prod.commerce.orders.v1` in production.

A target name does not automatically create topics, exchanges, or queues. Broker infrastructure and integration configuration must ensure the destination exists, has proper access permissions, and has an appropriate retention policy.

## Declaring targets with Spring Modulith

Place `@Externalized` on the event type to indicate that the event should be externalized:

~~~java
@Externalized("commerce.orders.v1")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

The publisher still emits the application event inside the business transaction as usual:

~~~java
@Service
@RequiredArgsConstructor
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            order.getId(),
            Instant.now()
        ));
    }
}
~~~

The publisher does not need to pass a topic name on every `publishEvent` call. The target is bound to the event type, ensuring every place publishing that event type follows the same externalization convention.

This declaration also clarifies intent when reading source code: `OrderConfirmed` is an event exported outside the application. Events used strictly for internal communication do not need an externalization annotation.

## Choosing target names in business language

Target names should reflect the data stream consumers need to subscribe to. A good name lets development teams recognize the business domain, event group, and contract version without reading the publisher's code.

One convention you can use:

~~~text
<domain>.<aggregate-or-capability>.<event-group>.v<major-version>
~~~

Examples:

| Target | Meaning |
|---|---|
| `commerce.orders.v1` | Order events of the commerce domain, contract version 1 |
| `identity.customers.v1` | Customer events of the identity domain |
| `billing.invoices.v1` | Invoice events of the billing domain |
| `fulfillment.shipments.v1` | Shipment events of the fulfillment domain |

No single naming structure fits every system. What matters is agreeing on one convention, documenting the meaning of each segment, and applying it consistently across publishers, consumers, broker configurations, and operational documentation.

Prefer:

- Names that are stable by business domain or capability.
- Lowercase letters and dots separating segments.
- A contract version when incompatible changes are needed.
- Short, readable names independent of Java class names.
- A target catalog with clear owners and descriptions.

Avoid names tied to a method, package, or team name such as `OrderService.confirmOrder.result`. Those details change easily during refactoring and fail to express the contract consumers depend on.

## Choosing the level of event grouping

An important decision is whether each target holds one event type or a group of related events.

**One target per event type** works well when each event type has different retention policies, access permissions, throughput, or consumer sets. This establishes clear boundaries, though it can cause topic or exchange counts to grow rapidly.

**One target per business event group** works well when events in the same domain share operational policies and consumers typically subscribe to the whole group. In that case, the payload or metadata must allow consumers to distinguish event types.

For example, the `commerce.orders.v1` group might contain `OrderPlaced`, `OrderConfirmed`, and `OrderCancelled`. Consumers handle each type based on the event type in the envelope or metadata provided by the integration.

| Criterion | Per-event target | Grouped target |
|---|---|---|
| Access control isolation | Easy to separate | Must be controlled at group level |
| Retention policy | Can differ per event | Usually shared |
| Number of destinations | Higher | Lower |
| Consumers receiving multiple events | Must subscribe to multiple targets | Can subscribe to one target |
| Contract changes | Isolated per type | Compatibility must be managed across the group |

Do not create a separate target per consumer if all consumers are reading the same business event stream. In publish/subscribe models, brokers generally provide consumer groups or individual subscriptions so multiple independent consumers receive the same event. The target describes the published stream; the consumer group describes how a group of consumers jointly consumes that stream.

## Targets are not routing keys or consumer groups

When designing integrations, distinguish several additional broker concepts:

- **Target** is the logical destination name an event is externalized to.
- **Topic or exchange** is a destination managed by the broker.
- **Routing key** is message routing metadata inside the broker, particularly common with RabbitMQ.
- **Partition key or message key** helps the broker determine message partitioning or relative ordering, such as in Kafka.
- **Consumer group** is a group of consumers coordinating to read messages; different groups can receive the same message per broker semantics.

For example, all order events can go to target `commerce.orders.v1`, while `orderId` serves as the message key so events for the same order are generally processed in the same partition. The target does not need to contain individual order IDs.

~~~text
Application event
    |
    | @Externalized("commerce.orders.v1")
    v
Logical externalization target
    |
    | Integration mapping
    v
Broker destination
    |
    +--> Consumer group: fulfillment
    |
    +--> Consumer group: analytics
    |
    +--> Consumer group: notifications
~~~

With RabbitMQ, the integration can map a target to an exchange and use a routing key to select a queue. With Kafka, a target typically maps to a topic, while the message key can be derived from the aggregate identifier. The exact mapping belongs to integration configuration and should not be inferred solely from the annotation string.

## Target names and per-environment configuration

Keep logical target names stable in source code and handle environment differences in deployment configuration. For example:

| Environment | Logical target | Broker destination |
|---|---|---|
| Local | `commerce.orders.v1` | `local.commerce.orders.v1` |
| Test | `commerce.orders.v1` | `test.commerce.orders.v1` |
| Production | `commerce.orders.v1` | `prod.commerce.orders.v1` |

This table only illustrates one mapping strategy. Prefixes can be applied by system configuration or the integration layer.

Do not hardcode environment names, hostnames, credentials, or deployment namespaces into annotations. Doing so makes the same artifact hard to run across environments and risks sending data to the wrong place. Connection details, prefixes, permissions, and broker addresses should be managed via deployment configuration or secret management.

When verifying configuration, confirm that:

1. The target declared in the annotation has a matching mapping.
2. The physical destination exists or is properly provisioned.
3. The application has permission to publish to the destination.
4. Consumers have permission to subscribe or bind to the destination.
5. Serialization, content type, and payload schema match between producer and consumer.
6. Test environments cannot accidentally publish to production destinations.

## Naming with contract versioning in mind

Target names often become part of the integration contract. Consumers may configure topic or exchange names directly, so renaming a target can impact multiple independent applications.

When payloads change, distinguish compatible from incompatible changes:

- Adding an optional field that old consumers can ignore is usually easier to roll out.
- Changing the meaning or data type of an existing field can break consumers.
- Removing a field in use by consumers is an incompatible change.
- Changing serialization or envelope structure can also be a contract change even when the target name stays the same.

For incompatible changes, consider creating a new versioned target such as `commerce.orders.v2`. A transition period may be needed during which the publisher emits both old and new contracts, or a transformation adapter helps consumers migrate on their own schedule.

Do not bump the version solely because of class renames or internal refactoring if the external contract did not change. Conversely, do not keep the same version when consumers must modify code to understand the new payload.

## Avoid dynamic targets that bloat topology

Target names should be stable and predictable. Do not concatenate customer IDs, order IDs, or arbitrary input data into destination names to spawn a new topic or exchange per entity.

For example, designing a target like `commerce.orders.<orderId>` can make destination counts grow with order volume, complicating provisioning, authorization, monitoring, and cleanup.

When per-entity partitioning is needed, prefer:

- Using one stable target for the event group.
- Putting the aggregate ID or tenant ID into the payload or appropriate metadata.
- Using message keys, partition keys, or routing keys according to broker capabilities.
- Splitting destinations only for clear operational reasons such as authorization, retention, throughput, or data residency.

Some externalization mechanisms may support expressions to compute targets. Only use that capability when your Spring Modulith version and integration explicitly support it, and constrain the set of output values. Never use expressions to turn untrusted data into arbitrary destination names.

## Testing target mapping

Testing externalization must confirm both the intent in source code and the mapping outcome. Cases to test include:

| Case | Expected outcome |
|---|---|
| Event with `@Externalized` | Selected for externalization |
| Internal event without annotation | Not sent out to the broker unintentionally |
| Declared target has mapping | Event is sent to the expected destination |
| Target lacks mapping | Configuration error is caught early or handled per defined policy |
| Test environment | Does not send to production destinations |
| Payloads with different event types on the same target | Consumers distinguish event types |
| Version changes | Old and new consumers handle supported contracts properly |

You can test annotations with unit tests, while target mapping and message delivery should be tested at the integration level using a simulated or test broker. Tests should assert destination, message key, or routing metadata if the application uses them.

Avoid merely asserting that a publish call occurred. A message successfully sent to the wrong topic is still an integration failure.

## Observing targets at runtime

Target names should appear consistently across logs, metrics, and traces so operations teams can follow an event's path. Useful details include:

- Declared logical target.
- Physical destination after mapping.
- Event type and event ID.
- Publish timestamp and broker acknowledgement result.
- Count of pending publications, failures, and oldest wait time if provided by the registry/integration.
- Message counts per target, partition, or queue depending on the broker.

Never log sensitive payloads, tokens, or credentials. When logs contain event ID and target, operators usually have sufficient keys to look up a message without logging the full payload.

If a target receives no traffic, check whether the publisher emits the event, whether the annotation is on the right event type, whether the externalization selector picks up the event, and whether the mapping points to the destination monitored by consumers. If the broker receives messages but consumers do not process them, check subscriptions, consumer groups, routing keys, permissions, and deserialization errors.

## Target naming workflow

When adding an event type to externalize, follow this order:

1. Identify the business domain and consumer groups that need the event.
2. Decide whether the target represents a single event type or a group of events sharing operational policies.
3. Choose a stable name following system conventions, including a version when the contract requires version management.
4. Annotate the event type to publish with `@Externalized`.
5. Configure target-to-destination mappings for each environment.
6. Define message keys, routing keys, or custom metadata if partitioning and routing are needed.
7. Test the target, destination, payload, and publish/subscribe permissions.
8. Document the destination's owner, purpose, schema, consumers, and lifecycle policy.

Good target names make integration boundaries easy to understand and operate. When targets are stable, follow clear conventions, and are mapped through configuration, Spring Modulith modules can publish events in business language while brokers remain manageable per deployment needs.
