# Broker Adapters

In a Spring Modulith application, a business module should publish application events via `ApplicationEventPublisher`. When some events need to be sent to another system, the application needs an additional layer connecting the event contract and the message broker. That connecting layer is the adapter: it translates the payload along with routing information into an appropriate call for Kafka, AMQP, JMS, or another messaging infrastructure.

Spring Modulith provides built-in adapters for popular brokers and extension points to integrate custom transports. As a result, the business module does not need to know which broker is used, the client API names, or how messages are acknowledged. The module simply publishes events with business meaning; the externalization configuration decides which events are sent externally, while the adapter handles communicating with the broker.

## Objectives

After this lesson, you will be able to:

- Distinguish between application events, externalization, and sending messages to a broker.
- Choose a built-in Spring Modulith adapter for Kafka, AMQP, JMS, or Spring Messaging.
- Declare targets, routing keys, payload mappings, and message headers.
- Understand the role of `EventExternalizationTransport` when a custom transport is needed.
- Combine adapters with the Event Publication Registry and select an appropriate outbox model.
- Test routing, successful sends, broker failures, retries, idempotency, and operational observability.

## 1. Architecture Between Module and Broker

The flow of sending an integration event can be broken down into the following steps:

1. The business module changes state and publishes an event in the application context.
2. Spring Modulith checks whether the event is selected for externalization.
3. The externalization configuration may transform the event into a payload conforming to the external contract, attach headers, and determine the target.
4. The adapter dispatches the payload to the broker using the corresponding client or API.
5. The send result is returned so the publication is marked completed or retained for recovery upon failure.

```mermaid
flowchart LR
    A[Business module] --> B[ApplicationEventPublisher]
    B --> C[Event externalization]
    C --> D[Selection, mapping, routing]
    D --> E[Broker adapter]
    E --> F[(Message broker)]
    E --> G[Send result / failure]
    G --> H[Event Publication Registry]
```

| Part | Responsibility |
|---|---|
| Business module | Publishes the event contract describing what happened |
| Externalization configuration | Selects events, transforms payloads, adds headers, and determines targets |
| Broker adapter | Translates payload and target into a broker send operation |
| Message broker | Stores or distributes messages according to broker semantics |
| Event Publication Registry | Tracks publications to the externalizer and supports recovery on send failures |

The adapter is the boundary between the application's event model and the messaging infrastructure's API. When switching from Kafka to RabbitMQ, the business module and event contracts usually do not need to change; the adapter, dependencies, targets, and broker configuration will change.

## 2. Choosing a Built-In Adapter

Spring Modulith provides externalization artifacts per broker. Choose the corresponding artifact and use the same version as the application's Spring Modulith BOM or dependency management.

| Infrastructure | Artifact | How the adapter uses the target |
|---|---|---|
| Kafka | `spring-modulith-events-kafka` | Logical target is used as the topic; routing key is used as the message key |
| AMQP | `spring-modulith-events-amqp` | Adapter maps routing target/key to AMQP routing mechanisms; requires a specific broker client, e.g. Spring Rabbit |
| JMS | `spring-modulith-events-jms` | Target identifies the destination; the JMS adapter does not support routing keys |
| Spring Messaging | `spring-modulith-events-messaging` | Target is a `MessageChannel` bean name; routing information is passed as a header for downstream flow handling |

Example declaring the Kafka adapter in Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-kafka</artifactId>
</dependency>
```

Example with AMQP:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-events-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit</artifactId>
</dependency>
```

The dependencies above only illustrate selecting the adapter. The application still must configure connections, credentials, TLS, exchanges/topics/queues, serializers, and broker properties per environment. Do not place credentials directly in source code.

When a broker already has an official adapter, prefer that adapter. It integrates with Spring Modulith's externalization and publication mechanisms while reducing the amount of code you have to maintain yourself. Only build a custom adapter when an unsupported transport is needed or special integration requirements exist.

## 3. Marking Events and Defining Targets

An externalized event should be an integration event with a stable contract, not an entity or internal module object. For example:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt,
    int schemaVersion
) {}
```

With the Kafka adapter, the target `orders` becomes the topic. With AMQP, the adapter converts the routing target and key into AMQP routing information according to its integration rules. The physical meaning of a target therefore depends on the broker; name targets according to the integration contract and actual infrastructure mapping.

Some brokers support a separate routing key within the target. You can declare both target and key using the `target::key` syntax:

```java
@Externalized("orders::#{#this.orderId()}")
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
```

With Kafka, the key is typically used to choose a partition and keep messages with the same key in the same partition according to Kafka semantics. With AMQP, the key is used as a routing key for the broker to route messages via bindings. With JMS, the adapter does not support routing keys. Only add a key when it is meaningful for how consumers read or how the broker distributes messages.

If no target is declared, Spring Modulith can derive a target from the event type name according to the application-local name rule. To keep infrastructure contracts stable and easy to operate, explicitly declare targets for important integration events instead of letting package/class names become unintended topic or destination names.

## 4. Configuring Event Selection, Mapping, and Headers

Externalization involves three main decisions: which events are sent, which payload is sent, and where it is sent. `EventExternalizationConfiguration` lets you customize these decisions.

Example configuration selecting events annotated with `@Externalized`, mapping them to a version 1 payload, adding a header, and generating a routing key from `orderId`:

```java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;

@Configuration
class OrderExternalizationConfiguration {

    @Bean
    EventExternalizationConfiguration eventExternalizationConfiguration() {
        return EventExternalizationConfiguration.externalizing()
            .select(EventExternalizationConfiguration.annotatedAsExternalized())
            .mapping(OrderConfirmed.class, event ->
                new OrderConfirmedV1(
                    event.eventId(),
                    event.orderId(),
                    event.occurredAt()
                )
            )
            .headers(event -> Map.of("schema-version", 1))
            .routeKey(OrderConfirmed.class, event -> event.orderId().toString())
            .build();
    }
}
```

`OrderConfirmedV1` is an integration DTO defined by the application. The example assumes this record has fields matching the constructor above. Mapping configuration does not alter the internal event already published; it produces the payload used for outbound dispatch.

Note that when mapping an event, the default target is still determined from the original event unless the configuration explicitly requests routing based on the mapped payload using `routeMapped()`. If the target or routing key is derived from the new payload, configure that explicitly.

Calling `.select(...)` replaces the default selection predicate. When using `annotatedAsExternalized()` as in the example, the selection condition focuses on the annotation and no longer applies the default application base package filter. If the application needs to restrict packages, combine the package condition with the annotation or use appropriate package-based selection APIs. Test the list of selected events after every configuration change.

The Kafka and AMQP adapters support adding message headers through externalization configuration. Headers can carry schema version, correlation ID, tenant ID, or controlled tracing metadata. Do not assume the JMS or Spring Messaging adapters handle headers identically to those two adapters; check the capabilities of the transport you are using. Never put access tokens, passwords, unnecessary personal data, or sensitive payloads into headers, as headers are frequently logged and passed through many infrastructure components.

## 5. Built-In Adapters and Custom Adapters

Spring Modulith's built-in adapters encapsulate how broker clients are invoked. The application only needs to declare the dependency and configure the broker. For instance, the Kafka adapter uses Spring Kafka; the AMQP adapter uses Spring AMQP; the JMS adapter uses Spring JMS.

When you need to integrate an unsupported transport, Spring Modulith starting from version 2.1 provides the `EventExternalizationTransport` SPI. A custom adapter implements a method receiving the payload and `RoutingTarget`, then returns a `CompletableFuture` representing the send result:

```java
import java.util.concurrent.CompletableFuture;

import org.springframework.modulith.events.RoutingTarget;
import org.springframework.modulith.events.support.EventExternalizationTransport;
import org.springframework.stereotype.Component;

@Component
class CustomBrokerTransport implements EventExternalizationTransport {

    private final VendorMessagePublisher publisher;

    CustomBrokerTransport(VendorMessagePublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public CompletableFuture<?> externalize(
            Object payload, RoutingTarget target) {
        return publisher.publish(
            target.getTarget(),
            target.getKey(),
            payload
        );
    }
}
```

`VendorMessagePublisher` is an application-defined abstraction around the specific broker SDK. The `publish` method should return a future that completes only when the transport achieves a send outcome the application accepts—for example, when the broker has acknowledged receipt of the message. Do not return an already-completed future immediately after placing the message into an in-memory buffer if actual delivery can still fail later.

With a custom transport, you need to register an externalizer listener so Spring Modulith forwards selected events to the SPI:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;
import org.springframework.modulith.events.support.EventExternalizerModuleListener;
import org.springframework.modulith.events.support.EventExternalizationTransport;

@Configuration
class CustomBrokerConfiguration {

    @Bean
    EventExternalizerModuleListener customBrokerExternalizer(
            EventExternalizationConfiguration configuration,
            EventExternalizationTransport transport) {
        return new EventExternalizerModuleListener(configuration, transport);
    }
}
```

This is the integration point for custom adapters; when using an official broker artifact, the adapter's auto-configuration provides the corresponding externalizer. Do not register a duplicate externalizer for the same transport if an official adapter is already active, as an event could be sent twice.

The adapter must propagate synchronous or asynchronous failures into a failed state on the future. If the adapter swallows an exception and returns success, the Event Publication Registry will think externalization succeeded even though the broker never received the message. If the SDK uses callbacks, bridge that callback into a `CompletableFuture` and complete the future strictly according to the broker's outcome.

## 6. Understanding Target, Topic, Exchange, and Destination

A target is a logical name declared at the event layer. The adapter maps that logical name to a broker concept:

| Logical concept | Kafka | AMQP | JMS | Spring Messaging |
|---|---|---|---|---|
| Target | Topic | Logical target interpreted by the adapter for routing | Queue or destination | `MessageChannel` bean name |
| Routing key | Message key | Key/routing information mapped to AMQP routing key | Not supported | `springModulith_routingTarget` header for downstream processing |
| Distribution | Topic, partition, and consumer group | Exchange, binding, and queue | Destination and subscription | Channel and configured flow |

With AMQP, routing information does not automatically create exchanges, queues, or bindings. Administrators or infrastructure configuration must provision the corresponding topology. Verify which exchange and routing key the adapter uses, then inspect exchanges, bindings, and queues so messages actually reach the expected consumers.

With Kafka, the topic must exist or the broker/client must be configured to allow auto-creation per environment policy. The key affects partitioning and ordering within a partition. Global ordering across multiple partitions is not guaranteed.

With JMS, the target must map to a destination matching the application's queue/topic mode. Since the adapter does not support routing keys, do not rely on keys for message distribution.

With Spring Messaging, the target points to a `MessageChannel` bean. The adapter passes routing information in the `springModulith_routingTarget` header; a Spring Integration `IntegrationFlow` or downstream component can use that header to decide the next step.

## 7. Combining Adapters with the Event Publication Registry

Spring Modulith implements native externalization via a transactional event listener that delegates sending to the broker adapter. The Event Publication Registry records the externalizer's publication within the transaction that originates the event if the application has configured a durable publication store. When the broker confirms a successful send and the listener completes, the publication is marked completed. If the send fails, the publication remains incomplete so the application can recover or resend via the corresponding publication API.

Therefore, the broker adapter must accurately report send outcomes. Success here must reflect the result returned by the broker client according to acknowledgement/confirm configuration, not merely that a send call was initiated. When an application does not configure a durable Event Publication Registry, recovery capability after a process shutdown is limited; clearly determine the required level of guarantee before deploying.

The native listener-based externalization model is a simple and useful integration approach, but it should not automatically be treated as equivalent to a full transactional outbox. When a dedicated outbox mechanism is required, Spring Modulith 2.1 and later supports integrating Namastack Outbox and JobRunr. Outbox mode is configured with:

```properties
spring.modulith.events.externalization.mode=outbox
```

This mode requires the corresponding outbox dependencies and configuration. Choose based on the application's atomicity requirements, send volume, operational capabilities, and storage infrastructure. Do not enable outbox mode simply because a broker is present; clearly understand how the outbox is written, polled/dispatched, and marked completed in the version in use.

### Send Ordering and Concurrency

Externalization can run from multiple threads, so a later message may arrive at the broker before an earlier message if send operations take different amounts of time to complete. If sending in publication order is required, Spring Modulith provides the property:

```properties
spring.modulith.events.externalization.serialize-externalization=true
```

This property serializes externalization interactions according to Spring Modulith's supported mechanism. It can reduce throughput because only one event is sent at a time. If ordering is only needed per aggregate or per customer, consider stable routing/partition keys and design consumers to enforce order within that scope instead of serializing the entire stream.

## 8. Ensuring Safe Consumer Processing

An adapter may resend a message when a broker times out, an acknowledgement is lost, or a publication is resubmitted. In some situations, the broker has already received the message, yet the application did not receive the response; a retry may produce a duplicate message. Therefore, do not assume externalization guarantees end-to-end exactly-once delivery.

Consumers need idempotency. A common approach is to include a stable `eventId` in the payload and record processed events in the same transaction as the consumer's business state change:

```java
@Transactional
void handle(OrderConfirmed event) {
    if (processedEvents.exists(event.eventId())) {
        return;
    }

    inventory.reserveFor(event.orderId());
    processedEvents.record(event.eventId());
}
```

This example assumes `exists` and `record` are protected by a unique constraint or an appropriate upsert operation. If checking and recording are not atomic, two concurrent consumers could process the same event simultaneously. Store the idempotency key in the same transaction as the business update or use an inbox mechanism with a unique key.

In addition to idempotency, consumers need to:

- Distinguish between transient errors and permanent errors.
- Implement consumer-side retries with limits and backoff.
- Provide a dead-letter or handling workflow for unconsumable messages.
- Validate schema and payload version before applying business changes.
- Log correlation ID and event ID to support reconciliation.

## 9. Testing Adapters and Externalization Flows

Testing should be split into three layers. Unit tests verify mapping, routing keys, and converting SDK results into futures. Integration tests against a broker verify topology, serialization, acknowledgements, and connection configuration. Application flow tests confirm events are selected, the externalizer is invoked, and publications are marked completed or retained on failure.

| Scenario | Outcome to verify |
|---|---|
| Event has `@Externalized` | Event is selected and sent to the correct target |
| Event is not selected | No message is sent to the broker |
| Payload mapping | Broker receives DTO matching schema, not unnecessary internal objects |
| Routing key | Kafka key or AMQP routing key has the expected value |
| Headers | Only allowed metadata is present with the right data types |
| Broker confirms success | Future completes successfully and publication is marked completed |
| Broker rejects or times out | Future fails and publication remains recoverable |
| Application restarts | Incomplete publications are recovered per registry configuration |
| Publication resent | Consumer handles duplicates safely via idempotency |
| Multiple concurrent events | Ordering and partitioning satisfy chosen requirements |

For Kafka, you can use an embedded broker or test containers to verify topics, keys, and payloads. For AMQP, verify exchanges, bindings, routing keys, and queues. For JMS, verify destinations and acknowledgement modes. Do not merely mock `KafkaTemplate` or `RabbitTemplate` and conclude that broker topology is correct.

## 10. Observing Adapters in Production

Adapters sit at the boundary between the application and infrastructure, so metrics and logs are needed for both send outcomes and publications. Monitor:

- Successful and failed message sends by target and event type.
- Latency from send initiation to broker acknowledgement.
- Count of incomplete externalization publications and age of the oldest publication.
- Resubmit counts, send timeouts, and error rates by broker.
- Backlog size or consumer lag if the broker exposes corresponding metrics.
- Serialization error rates, schema errors, and connection authentication errors.

Logs should contain event type, event ID, target, routing key when appropriate, correlation ID, send outcome, and broker error code. Do not log full payloads or credentials. Avoid using high-cardinality values like event ID, order ID, or routing keys as metric labels; put those in logs/traces and restrict metric labels to dimensions like event type, target, outcome, and broker.

When errors occur, inspect across boundaries: did the application select the event, did mapping produce a valid payload, does the target exist, did the adapter receive an acknowledgement, did the registry retain the incomplete publication, and can the consumer read the message. This separation helps pinpoint whether the fault belongs to the business module, externalization configuration, adapter, broker, or consumer.

## 11. Common Mistakes in Broker Integration

| Mistake | Consequence | Fix |
|---|---|---|
| Business module calls `KafkaTemplate` directly | Business logic couples to the broker and transport is hard to change | Publish application events; let the adapter send externally |
| Using internal events as the wire contract | Internal refactoring can break external consumers | Create stable integration DTOs and explicit mappings |
| Confusing target with existing queue or exchange | Messages never reach consumers despite successful send calls | Manage broker topology and test routing |
| Adapter reports success before broker acknowledgement | Registry marks completion even though the broker did not receive the message | Return a future reflecting the actual send outcome |
| No durable publication store | Hard to recover when the application stops mid-send | Configure an appropriate Event Publication Registry |
| Assuming the registry guarantees exactly-once | Consumers may receive duplicate messages | Use event IDs and idempotent consumers |
| Serializing every message unnecessarily | Reduces throughput and creates a bottleneck | Choose partition keys and ordering scope by business need |
| Registering both a built-in adapter and a custom externalizer | An event may be externalized multiple times | Activate only one externalization path per event |

## 12. Adapter Selection Workflow

```mermaid
flowchart TD
    A[Module publishes integration event] --> B[Select event via @Externalized/config]
    B --> C[Map payload and metadata]
    C --> D{Does the broker have an official adapter?}
    D -->|Yes| E[Add broker-specific artifact]
    D -->|No| F[Implement EventExternalizationTransport]
    F --> G[Register EventExternalizerModuleListener]
    E --> H[Map target and configure broker]
    G --> H
    H --> I[Send message and receive acknowledgement]
    I --> J{Send succeeded?}
    J -->|Yes| K[Mark publication completed]
    J -->|No| L[Retain publication for recovery]
    L --> M[Bounded retry and idempotent consumer]
```

Let business modules only publish meaningful events. Choose an official adapter when supported; only implement a custom transport when there is a clear reason. Define target, mapping, key, and headers as part of the integration contract. Then configure the publication registry or outbox according to the required guarantees, test acknowledgements and recovery, and make consumers idempotent so resent messages never create duplicate business side effects.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [EventExternalizationTransport API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/support/EventExternalizationTransport.html)
- [EventExternalizationConfiguration API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventExternalizationConfiguration.html)
