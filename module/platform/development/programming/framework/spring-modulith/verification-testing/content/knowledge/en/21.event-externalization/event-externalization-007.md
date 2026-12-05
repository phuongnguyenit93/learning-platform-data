# Event-sending gateways or channels

In a Spring Modulith application, a business service may publish an `OrderAccepted` event when an order is accepted. Afterward, the application needs to forward certain events to Kafka, RabbitMQ, or another messaging system. The design question is: **should business code send directly to a broker, invoke a gateway, or pass messages through a channel?**

A *gateway* and a *channel* both help organize message flow, yet they **do not share the same responsibility**. A gateway presents a **meaningful communication port to the caller**; a channel is a **pipe delivering messages to handlers/adapters**. Within the Spring ecosystem, we must also distinguish Spring application events, Spring Messaging `MessageChannel`, Spring Integration `@MessagingGateway`, and Spring Modulith's **event externalization** mechanism.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module's goal is verifying boundaries with `ApplicationModules` and inter-module dependency rules, practicing `@ApplicationModuleTest`, event/database/integration testing, and placing quality gates in CI to detect invalid dependencies and regressions. This lesson focuses on **how to organize gateways or channels for external event delivery**, the real guarantees of each layer, and strategies to verify them.

## 1. Four concepts to separate clearly

| Concept | Role | Example |
| --- | --- | --- |
| **Spring application event** | Notifies a business fact inside the application | `events.publishEvent(new OrderAccepted(...))` |
| **Gateway** | API port for code calling into messaging/integration | `OrderOutboundGateway.send(event)` |
| **MessageChannel** | Passes a `Message<?>` to handlers or endpoints wired to the channel | `channel.send(message)` |
| **Externalization adapter** | Selects, transforms, routes, and sends application events to a transport | Spring Modulith event externalization to Kafka/AMQP/JMS/... |

A **gateway** is a design pattern and, when using Spring Integration, can also be an interface annotated with `@MessagingGateway`. A **channel** is a component in the Spring Messaging/Spring Integration model. **Event externalization** is a capability of Spring Modulith and its matching integration modules—not automatically equivalent to a hand-written gateway or channel.

A `MessageChannel.send(...)` call returning true may only show that the message was accepted by the channel or handed to a handler under the channel's semantics. It **does not by default** prove the broker persisted the message, the consumer processed it, or the database transaction committed.

## 2. Practical context: orders, broker, and reporting

Suppose a modular monolith contains two application modules:

- **`orders`**: owns order state and the `OrderAccepted` event.
- **`reporting`**: may listen to internal events and update local reports.

Outside the JVM sits an **analytics** service receiving messages from a broker:

```mermaid
flowchart LR
    O["orders module<br/>ApplicationEventPublisher"] --> E["OrderAccepted<br/>Spring application event"]
    E --> R["reporting listener<br/>inside JVM"]
    E --> X["Externalization adapter<br/>or integration bridge"]
    X --> B["Kafka / AMQP / JMS"]
    B --> A["Analytics consumer<br/>outside JVM"]
```

Three boundaries to keep distinct:

1. **Business boundary**: only `orders` decides when an order qualifies as `ACCEPTED`.
2. **Integration boundary**: only a curated set of events is published; payloads and routes form contracts with consumers.
3. **Transport boundary**: Kafka producers, RabbitMQ templates, or connectors stay in adapters/infrastructure rather than leaking into business services.

Gateways and channels generally help structure **the third boundary**. Spring Modulith event externalization can decouple transport sending entirely from business services when configured properly.

## 3. Flow A: using Spring Modulith event externalization

With the framework-supported approach, business code simply publishes a Spring application event:

```java
// orders/OrderAccepted.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.accepted.v1")
public record OrderAccepted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

```java
// Inside an application service of module orders:
events.publishEvent(new OrderAccepted(
        eventId,
        orderId,
        occurredAt
));
```

`@Externalized` expresses that **the event type is selected for externalization** under the active mechanism. Once the application has installed and configured **an adapter for the target transport**, Spring Modulith can deliver the event externally without business services directly invoking a `MessageChannel` or specific producer.

```mermaid
flowchart LR
    O["orders"] -->|"publishEvent"| E["OrderAccepted"]
    E --> S["Selection + mapping/routing<br/>Spring Modulith"]
    S --> T["Transport adapter"]
    T --> B["Broker"]
```

**Do not assume the annotation builds the entire pipeline automatically.** You still need the matching-version integration module, enabled adapter, broker connection, destination, serialization, required permissions, and real tests. Configuration APIs for routing/keys and transaction handling can differ across adapters and versions.

If a project already uses Approach A, **do not also add a separate listener calling a gateway to send the same event**; that can accidentally externalize it twice.

## 4. Flow B: designing your own integration gateway or channel

Some systems have valid reasons to build an application-managed outbound path:

- Needing an internal adapter for a company gateway lacking a direct integration.
- Needing complex preprocessing before routing to multiple endpoints.
- Reusing existing Spring Integration flows.
- Decoupling caller-facing interfaces from underlying message-routing topology.

A diagram of this shape:

```mermaid
flowchart LR
    O["orders<br/>domain/service"] --> P["OutboundEventPort<br/>application contract"]
    P --> G["Integration gateway"]
    G --> C["MessageChannel"]
    C --> H["Handler / outbound adapter"]
    H --> B["Broker or external system"]
```

This is an **alternative architecture** or supplement for a custom integration. It **is not by default the internal execution path inside Spring Modulith's externalization adapter**. Never redraw this diagram claiming every `@Externalized` invokes `OutboundEventPort` or a custom channel.

In Approach B, the application takes explicit responsibility for **after-commit transactions, durable sending intent persistence, send failures, retries, and completion tracking**. A bare channel does not replace those mechanisms.

## 5. What does a gateway actually express?

A good gateway exposes a small contract to callers, for example:

```java
// Application port, plain Java illustration:
public interface OutboundEventPort {
    void publishOrderAccepted(OrderAccepted event);
}
```

Callers know only **"publish event"**; they do not know topics, Kafka keys, JSON serializers, security, connection pools, or retry policies. The adapter may use Spring Messaging underneath.

However, ask:

**Does the caller genuinely need to request a synchronous send command?** If it is a domain event that already occurred, `ApplicationEventPublisher` paired with Spring Modulith externalization usually yields looser coupling than having a domain service call an infrastructure gateway directly.

A gateway is especially useful when:

- A service must issue a **request to an integration system** with a clear interface.
- Multiple adapter implementations exist for the same contract.
- Spring Integration builds a flow and callers want Java methods instead of manually constructing `Message<?>`.

Do not name something `OrderGateway` and then expose methods like `getKafkaTemplate()` or `getRabbitConnectionFactory()`. Doing so only hides libraries behind a thin wrapper while leaking implementation details into business code.

## 6. What is a channel in Spring Messaging?

Spring Messaging provides the `Message<?>` and `MessageChannel` abstractions:

```java
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.MessageBuilder;

Message<String> message = MessageBuilder
        .withPayload("order-accepted")
        .setHeader("eventType", "orders.accepted.v1")
        .build();

boolean accepted = messageChannel.send(message);
```

A message carries **payload** and **headers**. The channel delivers it to consumers/handlers or buffers it per the concrete implementation.

`MessageChannel.send(Message<?>)` returns a `boolean` per the channel's protocol; there is also an overload with a timeout. However, **`true` is not a universal broker acknowledgement**. Its meaning differs across direct-dispatch channels, queued channels, and asynchronous endpoints.

**Distinguish a channel from a broker destination:**

- `outboundOrderEvents` can be the **Spring `MessageChannel` bean name** in the JVM.
- `orders.accepted.v1` can be a **Kafka topic** or out-of-JVM route.

Two names do not automatically connect; a handler/adapter must bridge the channel to the transport.

## 7. Common channel types

In Spring Integration, different channel implementations serve different needs:

| Channel | Processing model | What to remember |
| --- | --- | --- |
| `DirectChannel` | Sends directly to subscribers on the call stack in standard config | Handler may run synchronously; channel send is not automatically broker ack |
| `ExecutorChannel` | Dispatches via an executor, handing processing to another thread | No longer shares default transaction context; needs appropriate guarantees |
| `QueueChannel` | Holds messages in a queue for pollers to read | In-memory queues are not durable across restarts |
| `PublishSubscribeChannel` | Distributes to multiple subscribers | Must consider single-subscriber failures and sync/async behavior |

These classes belong to **Spring Integration**, not just Spring Messaging core. If a project has not added Spring Integration, `MessageChannel` may be on the classpath without all channel implementations or `@MessagingGateway`.

### Choose by semantics, not by appealing names

- Need synchronous handling within the same call? `DirectChannel` may fit.
- Need to offload to another thread to reduce latency? `ExecutorChannel` can help, yet **does not create durability**.
- Need durable buffering and retries? Specify proper message stores/transactions/acks—do not assume `QueueChannel` suffices.
- Need distribution across multiple modules? Consider Spring application events or proper pub-sub rather than stuffing everything into one hard-to-govern channel.

## 8. Creating an illustrative channel and handler

To understand Spring Integration's internal path, suppose there is a channel named `outboundOrderEvents`:

```java
// integration/OutboundChannelsConfiguration.java
package com.example.shop.integration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.messaging.MessageChannel;

@Configuration
class OutboundChannelsConfiguration {

    @Bean("outboundOrderEvents")
    MessageChannel outboundOrderEvents() {
        return new DirectChannel();
    }
}
```

A handler receiving messages from the channel:

```java
// integration/OutboundOrderEventHandler.java
package com.example.shop.integration;

import com.example.shop.orders.OrderAccepted;
import org.springframework.integration.annotation.ServiceActivator;
import org.springframework.messaging.Message;
import org.springframework.stereotype.Component;

@Component
class OutboundOrderEventHandler {

    @ServiceActivator(inputChannel = "outboundOrderEvents")
    public void handle(Message<OrderAccepted> message) {
        OrderAccepted event = message.getPayload();

        // The bridge to the REAL Kafka/RabbitMQ adapter would go here.
        // This illustrative snippet does NOT send to a broker.
        System.out.println("Prepared event: " + event.eventId());
    }
}
```

This snippet demonstrates **channel bean + subscriber** in Spring Integration; it requires the Spring Integration dependency and matching endpoint registration configuration. It only prints a log line—**not a complete externalization example**. If replacing the log with a producer call, verify real broker acknowledgements and send failures.

### An important pitfall

If the handler calls `kafkaTemplate.send(...)` and receives a future, the handler returning immediately **does not mean** the future completed successfully. With synchronous channels/handlers, `send(...)` can return before the broker acknowledges.

Never let `MessageChannel.send(...)` return `true` and then log "published to Kafka successfully" without observing the producer's actual result.

## 9. Spring Integration `@MessagingGateway`

To avoid having application code build `MessageBuilder` and call `channel.send(...)` manually, declare a gateway interface:

```java
// integration/OrderOutboundGateway.java
package com.example.shop.integration;

import com.example.shop.orders.OrderAccepted;
import org.springframework.integration.annotation.Gateway;
import org.springframework.integration.annotation.MessagingGateway;

@MessagingGateway
public interface OrderOutboundGateway {

    @Gateway(requestChannel = "outboundOrderEvents")
    void sendOrderAccepted(OrderAccepted event);
}
```

This gateway turns method calls into messages sent to the channel. To work, the project needs **Spring Integration**, scanning/registration configuration for gateway interfaces (such as `@IntegrationComponentScan` where appropriate), and matching channels/handlers.

**`@MessagingGateway` differs from `@Externalized`:**

- `@MessagingGateway` is a **Spring Integration** concept generating implementations for message-sending interfaces.
- `@Externalized` is a **Spring Modulith** marker selecting application event types for externalization via the externalization mechanism.

Both can coexist in the same application, yet **do not connect to each other automatically**. If business code only publishes `OrderAccepted` and the application wants to invoke `OrderOutboundGateway`, an adapter/listener or framework config must **explicitly bridge** the two. Never assume annotations integrate automatically.

## 10. Placing gateways without inverting module dependencies

When organizing by modules, you can define a **port** interface owned by the business module:

```text
orders
  ├── OrderAccepted
  ├── internal/OrderService
  └── internal/OutboundEventPort   (interface owned by orders)

integration
  ├── OutboundEventPortAdapter     (implements orders port)
  ├── OrderOutboundGateway         (Spring Integration)
  └── OutboundChannelsConfiguration
```

This way, `orders` depends on **its own** interface. The `integration` module depends on `orders` to implement the port and know the event type:

```mermaid
flowchart LR
    I["integration module"] -->|"implements port / uses event"| O["orders module"]
    O -.->|"calls port owned by orders"| P["orders-owned interface"]
```

This depicts **Java type dependency direction**, not runtime message flow. To implement it, the interface `integration` implements must be **properly published in `orders`'s API/named interface**, not placed inside `orders.internal` and imported across module boundaries.

Therefore, when exposing a port implemented by an adapter outside the module, place the port in **`orders`'s public API package** or an exposed named interface. Do not copy the illustrative `orders/internal/OutboundEventPort` path above and let `integration` import `orders.internal`: that can violate `ApplicationModules.verify()`.

**Simpler option for events:** `orders` simply publishes a Spring event, and Spring Modulith's externalization adapter handles delivery. There is no need to add a manual port and gateway when the framework already meets the need.

## 11. Port interface inside the business-owning module

If an application-managed gateway port is genuinely needed, place the interface in the API:

```java
// orders/OrderEventOutboundPort.java
package com.example.shop.orders;

public interface OrderEventOutboundPort {
    void publish(OrderAccepted event);
}
```

The implementation can reside in `integration`:

```java
// integration/ChannelOrderEventAdapter.java
package com.example.shop.integration;

import com.example.shop.orders.OrderAccepted;
import com.example.shop.orders.OrderEventOutboundPort;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Component;

@Component
class ChannelOrderEventAdapter implements OrderEventOutboundPort {

    private final MessageChannel outbound;

    ChannelOrderEventAdapter(
            @Qualifier("outboundOrderEvents") MessageChannel outbound) {
        this.outbound = outbound;
    }

    @Override
    public void publish(OrderAccepted event) {
        boolean accepted = outbound.send(
                MessageBuilder.withPayload(event)
                        .setHeader("eventType", "orders.accepted.v1")
                        .build());

        if (!accepted) {
            throw new IllegalStateException(
                    "Outbound channel did not accept the message");
        }
    }
}
```

**Architectural aspect:** if `orders` uses `OrderEventOutboundPort`, `integration` imports `orders` and only the `integration → orders` Java type edge exists. Within the same application, Spring DI can inject `integration`'s implementation through `orders`'s interface; verify runtime wiring and accept the corresponding module assembly.

**Delivery aspect:** `accepted = true` is solely the result of `MessageChannel.send(...)`. This adapter **does not automatically record a durable publication**, wait for broker ack, or guarantee `AFTER_COMMIT`. If used for critical business events, add transaction/outbox/recovery design or replace it with properly configured Spring Modulith externalization.

### Do not combine two publishers without control

If `OrderService` calls both `events.publishEvent(event)` for `@Externalized` and `OrderEventOutboundPort.publish(event)`, the same business fact can go to the broker **twice** via two paths. Allow this only when intentional (for instance, two distinct destinations/contracts), covered by tests and a clear idempotency policy.

## 12. Gateways are APIs, channels are topology

One architectural way to read this:

```text
OrderEventOutboundPort:
  "orders needs to publish a business event"

OrderOutboundGateway (Spring Integration):
  "turns a Java call into a Spring message"

outboundOrderEvents MessageChannel:
  "routes messages to wired handlers"

Outbound handler/adapter:
  "serializes, routes, and interacts with the broker"
```

**A gateway does not have to be a Spring Integration gateway.** A plain Java interface backed by an adapter suffices for decoupling layers. `@MessagingGateway` is convenient when already using Spring Integration flows, passing payloads/headers via method signatures and leveraging gateway proxies.

**A channel also does not have to be a message broker.** `DirectChannel` can dispatch purely in-JVM. Crossing out of the JVM requires an endpoint/bridge handling transport delivery.

## 13. Spring Modulith and the Spring Messaging adapter

The Spring Modulith ecosystem offers event externalization integration modules for corresponding transports/abstractions (e.g., Kafka, AMQP, or Spring Messaging in supported versions). A **Spring Messaging** integration module can connect externalized events to message-driven components configured by the application.

To use it, verify against your **project version**:

1. Which externalization adapter artifact is provided and compatible with the running Spring Boot version?
2. Which **channel/bean/destination** does the adapter expect, and how is it configured by name or route?
3. What `Message<?>` does it send: source event payload, mapped DTO, or another representation?
4. Does the adapter wait synchronously, handle broker ack futures, or simply hand off to a channel?
5. Under what conditions can the registry track target and completion?

Do not invent bean names or configuration methods by guessing and present them as official Spring Modulith APIs. The `DirectChannel`/`@MessagingGateway` snippets in this lesson are **standalone Spring Integration examples**; when wiring into Spring Modulith Event Externalization, follow the exact adapter contract.

**Must-know point:** adding a Spring Messaging adapter dependency does not create an out-of-app consumer or guarantee an in-JVM channel delivered messages to Kafka. Transport tests must observe messages on the broker side.

## 14. Routing events: gateways/channels do not replace schemas

An external event needs a clear contract:

```text
Event type:     orders.accepted.v1
Owner:          orders module
Destination:    orders.accepted.v1 (illustrative)
Event identity: eventId
Aggregate key:  orderId
Wire payload:   eventId, orderId, occurredAt
```

At the gateway/channel, headers can be attached:

```java
var message = MessageBuilder.withPayload(event)
        .setHeader("eventType", "orders.accepted.v1")
        .setHeader("correlationId", event.orderId().toString())
        .build();
```

However:

- An `eventType` header **does not automatically become a Kafka topic**.
- A `correlationId` header **does not automatically become a Kafka message key**.
- A Spring bean name `outboundOrderEvents` **does not automatically equal a broker destination**.
- If a bridge ignores headers or the adapter maps differently, actual messages may go elsewhere.

Only when router/adapter configuration defines explicit mapping rules do headers carry transport meaning. Verify **destination, key, headers, and payload on a real broker**.

## 15. Never let arbitrary message headers control destinations

An anti-pattern:

```text
message.header("destination") = userInput
outboundAdapter.publish(destination = userInput)
```

If a producer uses unvalidated user input as a destination, it can publish to unintended topics/queues, escalate publish permissions, or leak data.

Safer approach:

1. Use an application-managed **event type → destination allowlist**.
2. Map fixed schemas/versions per event type.
3. Grant broker permissions only for valid destinations.
4. Inspect and restrict sensitive headers/metadata.
5. Test that messages with invalid destinations are rejected rather than arbitrarily routed.

Gateway/channel infrastructure must enforce **event publication policy**, never becoming an unowned "switchboard sending messages anywhere."

## 16. Serialization: channels receive objects, brokers receive wire formats

An in-JVM `MessageChannel` can carry an `OrderAccepted` Java record. Out-of-JVM consumers are not required to use Java, so adapters must serialize according to the chosen JSON/Avro/Protobuf or wire contract.

Example desired JSON representation:

```json
{
  "eventId": "6e475044-13ab-43eb-8a37-9e92ddc68c6c",
  "orderId": "b91a13a5-cfd5-40fa-9396-bc3bb183641d",
  "occurredAt": "2026-11-26T02:00:00Z"
}
```

This is only a **contract sample**, not a guarantee that an adapter's default serializer emits this exact JSON. Some adapters add custom headers or metadata; some use schema registries and binary payloads.

For external events, verify:

- IDs have stable format and `eventId` stays unchanged on retry.
- Timestamps have clear units/UTC and semantics.
- Payloads omit JPA entities, credentials, and unnecessary PII.
- Event versions and destinations match consumer contracts.
- Old consumers handle new fields per compatibility policy.

**Gateways/channels do not replace schema governance.** If Java code compiles while event JSON changes fields, out-of-JVM consumers can still break.

## 17. Synchronous vs. asynchronous message sends

A common source of confusion:

```java
boolean accepted = outboundChannel.send(message);
```

This is a **call to a channel abstraction**. Interpreting the return value depends on the implementation:

| Path type | What happens after `send` | What you must NOT conclude |
| --- | --- | --- |
| `DirectChannel` with sync handler | Handler may execute before `send` returns | Broker definitely acked if handler only started async send |
| `ExecutorChannel` | Work may be handed to another thread | Handler side effects completed |
| In-memory `QueueChannel` | Message may sit waiting to be polled | Message is durable across restarts |
| Outbound adapter sending Kafka async | Producer returns future before broker ack | `send` true equals broker received |
| Adapter using external transport publisher confirms | Can know broker ack when confirm resolves | Consumer definitely processed business logic |

If **the publisher must know the broker received the message**, check the transport adapter's future/callback/confirm and how that result ties into publication completion. Do not conflate "message handed off to channel" with "externalization succeeded" when designing recovery.

## 18. Exceptions, error channels, and asynchronous errors

In Spring Integration, errors in a message flow can:

- Throw exceptions directly back to the caller (certain synchronous paths).
- Surface inside a handler running on an executor thread.
- Route to an **error channel** or error flow if configured.
- Become a failed future from the transport adapter.

Error example:

```text
Gateway.send(OrderAccepted)
  -> DirectChannel
  -> handler
  -> Kafka producer send()
  -> future completes exceptionally later
```

If the handler returns before the future settles, the caller may miss the producer failure even though the channel send succeeded.

A reliable design must decide:

1. Which errors propagate back to the caller?
2. Which errors are recorded as **incomplete publications**?
3. Which errors are retryable vs. poison messages/schema mismatches?
4. Who consumes and monitors the error channel?
5. Are retry limits, backoff/jitter, and dead-letter strategies defined?

**An error channel is not by default a durable outbox.** If the app crashes before handling an in-memory error message, failure details can be lost.

## 19. Common bug: channel with no subscribers

For instance, creating a `DirectChannel` while forgetting to register a `@ServiceActivator` or flow. This can result in a `MessageDeliveryException` due to having no handler, or rejection behavior depending on channel type.

```text
Application code -> outboundOrderEvents (DirectChannel)
                   -> no handler
                   -> send fails
```

Spring will not magically discover a Kafka producer and "wire" a channel merely because names resemble topics.

In tests, verify:

- The channel bean exists with the expected name and type.
- Endpoints/handlers are registered under active profiles.
- The right adapter bridges to the broker.
- No two handlers accidentally send the same message **twice**.
- When a channel lacks subscribers or endpoints are disabled, errors are clearly observed.

This is why isolated gateway unit tests are **not enough**; Spring context and integration flow tests are also necessary.

## 20. Transactions: calling a gateway inside a transaction can send too early

Consider:

```text
BEGIN transaction
  INSERT Order(status = ACCEPTED)
  orderOutboundGateway.sendOrderAccepted(event)
  broker receives message
  error occurs
ROLLBACK
```

If the gateway/channel sends to the broker **inside the same call** before the database commits, consumers may receive an event for an order that does not exist.

```mermaid
sequenceDiagram
    participant O as OrderService
    participant DB as Database
    participant G as Gateway/Channel
    participant B as Broker
    O->>DB: INSERT Order
    O->>G: sendOrderAccepted()
    G->>B: publish message
    B-->>G: broker ack
    O->>DB: ROLLBACK
    Note over B: Broker now holds a false fact
```

**No `@Transactional` annotation on a service automatically turns an ordinary gateway/channel into an after-commit sender.** Proper design is needed: durable publication persistence tied to the transaction, a verified after-commit listener, or an equivalent outbox/registry solution as required.

If using Spring Modulith Event Externalization, verify that **the exact externalization mechanism/adapters/persistence of the running version** meet the after-commit and recovery contracts the team promises; never replace real tests with assumptions from annotations.

## 21. What `@TransactionalEventListener(AFTER_COMMIT)` solves and doesn't solve

A listener can wait for transaction commit:

```java
// Conceptual variant for an application managing its own gateway.
@org.springframework.transaction.event.TransactionalEventListener(
        phase = org.springframework.transaction.event.TransactionPhase.AFTER_COMMIT
)
void on(OrderAccepted event) {
    outboundGateway.sendOrderAccepted(event);
}
```

This avoids sending when a transaction rolls back, **provided the event is published inside an appropriate transaction** and the listener runs in the right phase. Yet a failure gap remains:

```text
T0  Database commits successfully
T1  Application crashes
T2  AFTER_COMMIT listener never got to send the message
```

Without a durable publication/outbox record, the message can be lost. `AFTER_COMMIT` solves **timing**, not **durability/recovery** by itself.

When publishing an event **outside a transaction**, `@TransactionalEventListener` may not run with default fallback. Do not enable `fallbackExecution = true` and claim it is still always "after commit": without a transaction, there is no commit to wait for.

## 22. Event Publication Registry and channels: not automatically identical

Spring Modulith provides the **Event Publication Registry** to track publications to corresponding targets when suitable storage and integration mechanisms exist.

For framework-supported externalization adapters, the registry can record incomplete publications for recovery per configuration. However, **a hand-written `MessageChannel` does not automatically register every `send(...)` call with the Event Publication Registry**.

Three distinct claims:

1. **Handed off to channel:** `send(...)` handled it per channel semantics.
2. **Sent to broker:** producer/adapter confirmed per transport.
3. **Durable publication for recovery:** registry/outbox recorded intent in the required transaction.

Never infer 2 or 3 from 1.

If choosing Flow B with custom gateways/channels and recovery is needed, **design a real recovery mechanism**, such as integrating with Event Publication Registry via supported APIs or a dedicated transactional outbox. Never write custom SQL assuming `status = COMPLETE` against guessed Spring Modulith schemas.

## 23. Crashes, retries, and duplicate delivery

Even when the publisher uses a durable publication mechanism:

```text
1. DB transaction saving Order + publication intent commits.
2. Outbound adapter sends OrderAccepted(eventId = E).
3. Broker receives and acks E.
4. App crashes before marking publication completed.
5. Recovery resends E.
```

The consumer may receive **two messages with the same `eventId`**. That is a normal risk under at-least-once/retry models, not proof the gateway "sent wrong" just because a message repeated.

To stay safe:

- Keep `eventId` stable for a business event.
- Retries **must never generate a new `UUID.randomUUID()`** for the same event.
- Consumers use unique constraints/idempotency keys and transactions.
- Maintain logging/metrics to distinguish new events from resubmissions.
- If ordering is required, address both broker partitioning and aggregate sequence.

**Do not advertise end-to-end exactly-once** merely from using `@MessagingGateway`, `MessageChannel`, `@Externalized`, or the publication registry.

## 24. Gateways with multiple transports

One gateway can route messages to different adapters:

```mermaid
flowchart LR
    G["OrderIntegrationGateway"] --> R["Router / Channel"]
    R --> K["Kafka adapter"]
    R --> Q["AMQP adapter"]
    R --> J["JMS adapter"]
```

Yet the business question is: **does one event go to one target or multiple targets?**

If one event goes to both Kafka and AMQP, the outcome may be:

```text
Kafka destination: succeeded
AMQP destination: failed
```

Do not use a single `boolean published` to claim the whole event finished. If recovery is required, track **individual publications/targets**, or explicitly model retry policies.

In Spring Modulith's Event Publication Registry, per-target publication tracking must be checked for the specific framework/adapter. With custom channels/routers, developers must record each branch's state if zero loss across every destination is promised.

## 25. Gateways and commands/requests differ from event notifications

Not every message passing through a gateway is an event.

```text
Event:
  OrderAccepted -> "The order was accepted."

Command:
  ReserveStock -> "Please try to reserve stock."

Query/request:
  CalculateShippingQuote -> "Return a shipping quote now."
```

For commands/queries needing immediate results, a request–reply gateway with a timeout/failure contract fits. For domain events announcing facts that already occurred, publish–subscribe/externalization fits better.

**Do not use a fire-and-forget channel to simulate a synchronous RPC needing immediate results.** If checkout must know whether stock is sufficient before accepting an order, define a clear result-returning protocol (synchronous facade or properly designed request–reply) instead of publishing an event and guessing the handler runs in time.

Conversely, do not block the order transaction until every analytics consumer finishes processing merely because an underlying gateway method returns `void`.

## 26. Testing layer one: verifying the domain event

Before testing gateways/channels, confirm the business service emits the right event:

```java
// src/test/java/com/example/shop/orders/OrdersEventsTests.java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventsTests {

    @Autowired OrderService service;

    @Test
    void acceptedOrderPublishesBusinessEvent(PublishedEvents events) {
        service.acceptOrderForTest();

        assertThat(events.ofType(OrderAccepted.class)).hasSize(1);
    }
}
```

`OrderService.acceptOrderForTest()` is an **illustrative test-fixture method**; a real project needs services, repositories, state transitions, and valid data. This test only demonstrates how to use `@ApplicationModuleTest` and `PublishedEvents`; it does not claim the snippet runs standalone without implementations.

**Proof scope:** `OrderAccepted` was published inside the Spring application context. This test does NOT confirm:

- The gateway was called.
- The channel has subscribers.
- The broker received the right message.
- The event was sent after commit.
- Registry persistence or recovery works.

Those requirements need the subsequent test layers.

## 27. Testing layer two: gateway/channel unit tests

If the project uses `ChannelOrderEventAdapter` from section 11, unit-test messages and headers with a mocked `MessageChannel`:

```java
// JUnit + Mockito example, placed in the integration package:
package com.example.shop.integration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import com.example.shop.orders.OrderAccepted;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;

class ChannelOrderEventAdapterTests {

    private final MessageChannel channel =
            Mockito.mock(MessageChannel.class);
    private final ChannelOrderEventAdapter adapter =
            new ChannelOrderEventAdapter(channel);

    @Test
    void handsPayloadToChannelWithEventTypeHeader() {
        var event = new OrderAccepted(
                UUID.randomUUID(),
                UUID.randomUUID(),
                Instant.parse("2026-11-26T02:00:00Z"));

        when(channel.send(any(Message.class))).thenReturn(true);

        adapter.publish(event);

        ArgumentCaptor<Message> captor =
                ArgumentCaptor.forClass(Message.class);
        Mockito.verify(channel).send(captor.capture());

        assertEquals(event, captor.getValue().getPayload());
        assertEquals("orders.accepted.v1",
                captor.getValue().getHeaders().get("eventType"));
    }

    @Test
    void rejectsChannelHandoffFailure() {
        when(channel.send(any(Message.class))).thenReturn(false);

        assertThrows(IllegalStateException.class,
                () -> adapter.publish(new OrderAccepted(
                        UUID.randomUUID(),
                        UUID.randomUUID(),
                        Instant.parse("2026-11-26T02:00:00Z"))));
    }
}
```

This test template assumes `ChannelOrderEventAdapter` has a constructor taking `MessageChannel` as in section 11. When copying into a project, include the matching JUnit/Mockito/Spring Messaging test dependencies.

**Limitation:** mocks help verify mapping between Java objects and `Message<?>`, plus handling `false`. They **do not prove** channel dispatch to handlers, broker ack, or after-commit behavior. Those are separate contracts.

## 28. Testing layer three: Spring Integration flow tests

An integration test booting a real Spring context should confirm:

1. The `outboundOrderEvents` bean exists with the right name/type.
2. `@MessagingGateway` (if used) is registered and injectable.
3. The right `@ServiceActivator` or flow subscribes to the channel.
4. Payloads and headers reach the right handler.
5. When endpoints are disabled/unsubscribed, errors are handled properly.
6. If handlers offload to executors, tests await appropriate conditions and catch async errors.

For direct-dispatch channels, register a **test sink handler** to capture messages. For executor/queue channels, coordinate asynchronously with finite timeouts. Never run a single `Thread.sleep(10)` and conclude the entire flow finished.

**Important:** a flow test with an in-memory sink still proves only the **path inside the Spring context**. Proving externalization to a broker requires starting a real transport or test broker.

## 29. Testing layer four: broker integration

For Kafka/RabbitMQ, use isolated test infrastructure such as Testcontainers or an equivalent test broker:

```text
Given:
  Spring Modulith externalization or gateway/channel path is enabled
  test broker has destination orders.accepted.v1
  real adapter and serializer are configured
  test consumer has isolated group/offset/queue

When:
  create valid order and commit transaction

Then:
  test consumer receives OrderAccepted within finite timeout
  eventId/orderId match source
  payload/schema match contract
  topic/exchange/routing are right
  message key/headers match if policy requires

And:
  non-externalized internal events do not reach broker
  rolled-back transactions do not emit false success facts
```

A green `@ApplicationModuleTest` does not replace this step. Likewise, mocking `MessageChannel` does not tell you whether the Kafka adapter uses the right topic, serializer, or security.

### Testing both before and after commit

If the requirement is **events sent only after commit**, tests must drive real transactions and compare:

- **Before commit**: no external success event emitted per contract.
- **After commit**: message appears.
- **Rollback**: no message asserting false success.

Spring Test `TestTransaction` helps drive commit/rollback in test-managed transactions. Remember that if `@Transactional` tests roll back by default, an `AFTER_COMMIT` listener will not run; do not mistake that for a transport bug or vice versa.

## 30. Testing layer five: registry, outages, and duplicates

If the application promises event recovery during temporary broker outages:

| Test case | Outcome to verify |
| --- | --- |
| Database commits, broker down | Publication/intent remains observable and durable per config |
| Process restart | Incomplete publications are recovered |
| Broker recovers, resubmits | Old event resent with **the same `eventId`** |
| Broker acks then app crashes before completion | Duplicates possible; consumer handles safely |
| Both Kafka and AMQP receive one event | Per-target outcomes tracked properly |
| Payload serialization fails | Never silently marked publish-complete |
| Consumer receives duplicate | Side effect not executed twice |

**Especially important for Approach B:** when using only custom `MessageChannel` and `@MessagingGateway`, do not write a "registry recovery" test assuming Spring Modulith automatically registers every send. First prove **an actual registry/outbox mechanism is integrated** with that flow.

When using official Spring Modulith adapters, test against the exact API/persistence/transaction of the version. Never invent table names or publication status names for assertions.

## 31. Module boundaries and dependency rules

The messaging layer can tangle imports if a business module calls directly:

```java
// Anti-example inside orders:
import com.example.shop.integration.internal.KafkaOrderProducer;
```

`orders` touches internal implementation details of the integration module. That increases transport coupling and risks violating Spring Modulith module boundaries.

Better design:

- `orders` publishes only Spring application events it owns.
- The Spring Modulith externalization adapter/`integration` owns transport.
- If a custom port is needed, the business module exposes the interface at the right boundary and the infrastructure adapter implements it; check import direction and wiring.
- Do not put Kafka `ProducerRecord` or RabbitMQ `Message` into domain API types unless an integration-layer contract genuinely requires it.

```mermaid
flowchart LR
    I["integration"] -->|"uses orders API"| O["orders"]
    O -->|"internal ApplicationEventPublisher"| S["Spring event infrastructure"]
```

A Java listener in `integration` accepting `orders.OrderAccepted` creates an **`integration → orders`** edge. Runtime events flowing from `orders` to integration do not create a reverse Java edge as long as `orders` does not import implementations.

## 32. Architecture tests with `ApplicationModules.verify()`

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void architectureIsValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces applicable structural rules, including:

1. No **dependency cycles** between application modules.
2. No access to **internal implementation packages** of other modules outside published APIs.
3. Compliance with **`allowedDependencies`** and named interfaces when declared.

However, it **does not** prove a channel has subscribers, the broker received messages, serializers work, transactions committed, the registry is persistent, or consumers are idempotent.

If `orders` imports `integration.OrderOutboundGateway` while `integration` imports `orders.OrderAccepted`, an `orders → integration → orders` cycle can appear. Establish clear port ownership and dependency direction instead of hiding imports behind string-based bean lookups or reflection.

## 33. `allowedDependencies` and public APIs

If `integration` is permitted to use `orders`'s event API:

```java
// integration/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders"
)
package com.example.shop.integration;
```

This declaration records **dependency permission**; it does not create an edge in the graph by itself. The actual edge appears when a Java class in `integration` references `orders.OrderAccepted` or `orders.OrderEventOutboundPort`.

To allow only a specific named interface, `orders` can expose its event API package via `@NamedInterface` and `integration` can declare `orders::events` per the designed model.

`allowedDependencies` does not legitimize importing `orders.internal.OrderJpaRepository`; and even if two modules permit each other in allowlists, a **dependency cycle** remains a separate violation to fix.

## 34. Error handling and observability

To pinpoint where an event is stuck, observe separately:

| Signal | Question answered |
| --- | --- |
| Domain event counter | How many `OrderAccepted` events were truly emitted? |
| Gateway invocation/failures | Did the caller hand off successfully? |
| Channel dispatch errors | Is a handler/endpoint present and succeeding? |
| Error channel backlog | Are unhandled async errors piling up? |
| Broker publish errors/acks | Did messages reach the transport? |
| Incomplete publications | Are pending send intents managed by the registry? |
| Consumer lag/DLQ | Are messages on the broker while downstream lags/fails? |
| Duplicate detection | Are retries producing multiple deliveries of the same event? |

Do not emit a single `"Event published"` log for all milestones. For example:

```text
event_created        -> OrderAccepted created in orders
channel_accepted     -> MessageChannel accepted
broker_acknowledged  -> Broker acknowledged publish
publication_complete -> Registry marked complete per adapter
consumer_processed   -> Consumer applied side effect
```

These names are **conceptual log/metric names**, not default Spring event names. Actual names are designed by the project and supported by its telemetry stack.

Never log payloads containing PII/credentials just for debugging; use `eventId`, `orderId`, correlation IDs, and authorized target details.

## 35. Design choices by scenario

| Need | Direction to consider | Why |
| --- | --- | --- |
| Domain event needs Kafka publishing with minimal infra code | Spring Modulith `@Externalized` + right adapter | Business module stays unaware of Kafka producer |
| App already has complex Spring Integration flows | `@MessagingGateway` + `MessageChannel` + outbound adapter | Reuses routing, transformation, and handlers |
| Want a transport-independent Java port | Port interface + adapter | Easy to swap implementations without exposing Kafka/RabbitMQ |
| Only need in-JVM message passing | Spring application event or channel | No broker needed without external consumers |
| Need after-commit guarantee and broker outage recovery | Transaction-aware durable publication/outbox + integration tests | Plain channels and plain `AFTER_COMMIT` lack durability |
| Need synchronous result to decide checkout | Facade / request–reply contract | Fire-and-forget events give no immediate outcome guarantee |
| Need fan-out to multiple transports | Router/adapter with per-target publications | One target succeeding does not prove all finished |

**Do not pick a gateway or channel just because the pattern name is popular.** First clarify whether the business operation is a command, query, or event; whether synchronous results or eventual consistency are needed; and whether durable replay and ordering are required.

## 36. Common anti-patterns

### 36.1. Domain module calling `KafkaTemplate` directly

Business services mix transaction/order state with topics, keys, serialization, and security. Transport refactoring forces editing domain code.

### 36.2. Treating `DirectChannel` like a durable broker

An in-memory channel does not persist messages across restarts; synchronous handler execution does not mean database and broker commit atomically.

### 36.3. Marking publication complete on `send(...) == true`

Channel return values may confirm only handoff. With async Kafka sends, the broker can still fail afterwards.

### 36.4. Wiring both `@Externalized` and a gateway-calling listener

The same event can go out twice; unless intentionally fanning out, maintain a single path with clear ownership.

### 36.5. Putting internal DTOs or JPA entities into messages

Out-of-JVM consumers become coupled to implementation details and may receive unnecessary sensitive data.

### 36.6. Retrying inside a gateway by minting new event IDs

Consumers struggle to deduplicate; retries of the same business event must keep stable identifiers and duplicate handling policies.

### 36.7. Using `@Async` as an after-commit guarantee

Switching threads does not wait for transaction commit and can worsen race conditions.

### 36.8. Naming a channel the same as a Kafka topic and assuming routing works

Matching names are not a routing mechanism. You need a configured and tested adapter/router mapping.

### 36.9. Testing only mocked channels

Testing message builders is useful, yet does not prove brokers, registries, transactions, or consumers.

## 37. Process for building a safe event-sending path

1. **Define the business fact:** `OrderAccepted` is emitted only after order state is genuinely accepted per policy.
2. **Design the integration contract:** event ID, aggregate ID, schema/version, minimal data, and destination.
3. **Choose the model:** Spring Modulith externalization adapter, or application-managed gateway/channel when clearly justified.
4. **Design Java dependency direction:** domain never imports internal integration implementations; verify port ownership.
5. **Configure routing/serialization:** event type → topic/route mapping, keys/headers, publish permissions.
6. **Lock down transaction semantics:** externalization timing, rollback handling, durable sending intent.
7. **Design delivery failure handling:** acks/errors, incomplete publications, retry/backoff, and resubmission.
8. **Design consumers:** idempotency, duplicates, ordering, and contract compatibility.
9. **Test layer by layer:** events, gateways/channels, flows, brokers, registry, and consumers.
10. **Run `ApplicationModules.verify()`** and enforce all required quality gates in CI.

Never cram everything into one integration test: when it fails, it becomes hard to tell whether channel wiring, transactions, serialization, or the broker broke. Layering tests isolates bugs quickly and increases confidence.

## 38. CI quality gate for gateways/channels and externalization

```text
Pull request
    |
    v
Compile + unit tests
    |-- Port/gateway builds messages properly?
    '-- Message headers/payload right?
    |
    v
ApplicationModules.verify()
    |-- No cycles?
    |-- No invalid internal API access?
    '-- allowedDependencies right?
    |
    v
@ApplicationModuleTest + PublishedEvents
    '-- Business module publishes right events?
    |
    v
Spring Integration wiring tests
    |-- Gateways/channels/handlers registered?
    '-- Error flow handled properly?
    |
    v
Broker integration tests
    |-- Real destination/key/payload?
    '-- After commit, no false sends on rollback?
    |
    v
Registry/consumer failure tests
    |-- Broker outage/recovery if needed?
    '-- Duplicate handling/idempotency?
    |
    v
Merge when required gates PASS
```

If a project uses only Spring Modulith adapters and **has no custom Spring Integration gateways/channels**, the "Spring Integration wiring tests" job is not mandatory. Instead, verify the **real configured externalization adapter** with matching broker tests.

A CI quality gate has value only if tests **actually execute**. Avoid broken test filters, `skipTests`, or `@Disabled` annotations that prevent `ApplicationModules.verify()` or broker tests from ever running.

## 39. Exercises and answers

### Exercise 1 — Is a channel a broker?

An application has a `DirectChannel("outboundOrderEvents")` bean and a gateway calling `channel.send(message)`.

**Question:** Can we assert Kafka received the event?

**Answer:** **No.** `DirectChannel` is an in-JVM Spring Integration component. A real outbound handler/adapter and broker integration tests are required to prove messages reach Kafka.

### Exercise 2 — Gateway and `@Externalized`

`OrderAccepted` carries `@Externalized`; a Spring Integration interface annotated with `@MessagingGateway` also exists.

**Question:** Do these two annotations connect automatically?

**Answer:** **Not by default.** They belong to two different capabilities. Using them together requires deliberately configuring a version-appropriate adapter/bridge, or choosing one clear externalization path.

### Exercise 3 — Channel send succeeds yet broker fails

`MessageChannel.send(...)` returns `true`, and the Kafka producer future later completes exceptionally.

**Question:** Should publication be marked complete right at `send`?

**Answer:** **No.** `true` may confirm only channel handoff. Completion of an external publication must rest on the adapter/transport's real success condition per design.

### Exercise 4 — No subscribers

The gateway sends a message to `outboundOrderEvents`, yet no `@ServiceActivator` or integration flow is active.

**Question:** Does the message automatically reach a topic with the same name?

**Answer:** **No.** A channel needs wired handlers/endpoints. On a `DirectChannel` with no handler, sending can fail; inspect Spring wiring and adapters.

### Exercise 5 — Does after-commit mean durable?

The app uses `@TransactionalEventListener(AFTER_COMMIT)` to call a gateway; the process crashes right after commit, before the listener runs.

**Question:** Can the event be lost?

**Answer:** **Yes, possibly**, without a durable publication/outbox. `AFTER_COMMIT` controls timing; it does not create a recovery store by itself.

### Exercise 6 — Wrong module dependency direction

`orders` imports `integration.KafkaGateway`, while `integration` imports `orders.OrderAccepted`.

**Question:** What architectural risk arises?

**Answer:** It can create an `orders → integration → orders` cycle. Move ports to the business module or use event externalization so integration depends on the `orders` API unidirectionally; run `ApplicationModules.verify()`.

### Exercise 7 — Executor channel and transactions

Switching `DirectChannel` to `ExecutorChannel` to send asynchronously inside a `@Transactional` method.

**Question:** Does that guarantee the event only sends after DB commit?

**Answer:** **No.** Switching threads does not mean waiting for commit; moreover, the handler risks running while the transaction has not finished. A transaction-aware publication/outbox mechanism and rollback tests are needed.

### Exercise 8 — Headers and Kafka keys

The gateway adds header `"correlationId" = orderId` without configuring the adapter to map that header to the Kafka key.

**Question:** Can we assume every event for an order goes to the same partition?

**Answer:** **No.** A header does not automatically become a Kafka key. Configure adapter/producer keys, run broker integration tests, and account for partition count and ordering.

### Exercise 9 — Two transports

A router sends `OrderAccepted` to both Kafka and RabbitMQ. Kafka succeeds, RabbitMQ fails.

**Question:** Can the whole event be considered externalized successfully?

**Answer:** **No**, if the contract requires both destinations. Track publication outcomes per target with corresponding retries/recovery.

### Exercise 10 — Proof level of unit tests

Mockito confirms `ChannelOrderEventAdapter` calls `MessageChannel.send` with the right payload.

**Question:** What did the test cover and what is missing?

**Answer:** The test confirms **message construction/handoff call** in the adapter. Missing are context wiring, handlers, serializers, broker acks, transactions, registry persistence, and consumer processing.

### Exercise 11 — Retries minting a new event ID

The broker received the message, yet the app crashed before completion; recovery reconstructs `OrderAccepted` with a new UUID.

**Question:** Why is this dangerous?

**Answer:** Consumers cannot easily recognize that two messages represent the same business event and may apply side effects twice. Keep `eventId` stable across retries with an idempotent consumer.

### Exercise 12 — Choosing a simpler solution

An application only needs to externalize three domain events over Kafka; there are no complex Spring Integration flows.

**Question:** Are `@MessagingGateway`, `DirectChannel`, and custom ports mandatory?

**Answer:** **No.** If Spring Modulith adapters meet the requirements, using event externalization with proper configuration and testing reduces integration code. Add gateways/channels only when organizational or processing needs demand them beyond the simpler approach.

## 40. Summary

A **gateway** presents a purposefully designed API port; a **MessageChannel** routes messages to endpoints/handlers; **Spring Modulith event externalization** selects and delivers Spring application events to transports via configured adapters. These three concepts can cooperate, yet **are not identical**. `@MessagingGateway` is not `@Externalized`, and a successful `MessageChannel.send(...)` **does not by default equal broker ack**.

In a Spring Modulith application, design should start from **domain events and module ownership**: business services need not understand Kafka producers, internal DTOs stay hidden, and the integration layer depends unidirectionally on business APIs. If using self-managed gateways/channels, explicitly define transaction boundaries, acks/errors, persistence, retries, and consumer idempotency; never expect an in-memory channel to provide durability by itself.

To verify, combine **`ApplicationModules.verify()`** for boundaries and dependency cycles, **`@ApplicationModuleTest`/`PublishedEvents`** for domain events, **gateway/channel wiring tests** for internal paths, **broker integration tests** for real wire messages, and **transaction/registry/consumer tests** for after-commit, recovery, and duplicate delivery. Keeping the right test layers in **CI quality gates** prevents invalid dependencies and integration regressions.

## References

- [Spring Modulith — Application Events & Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Integration — Messaging Gateways](https://docs.spring.io/spring-integration/reference/gateway.html)
- [Spring Integration — Message Channels](https://docs.spring.io/spring-integration/reference/channel.html)
- [Spring Integration — Service Activator](https://docs.spring.io/spring-integration/reference/service-activator.html)
- [Spring Framework — Integration Overview](https://docs.spring.io/spring-framework/reference/integration.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
