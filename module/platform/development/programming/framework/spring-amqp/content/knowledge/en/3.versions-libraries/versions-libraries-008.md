# Distinguishing Configuration and APIs Across Protocols

## 1. Why Must You Distinguish Protocols When Integrating RabbitMQ?

RabbitMQ can serve multiple client types and messaging protocols. However, **connecting to the same RabbitMQ broker** does not mean clients use the same connection setup, message structure, or processing-acknowledgment APIs. In particular, the names **AMQP 0-9-1** and **AMQP 1.0** easily give the impression of two minor updates to one protocol; in reality, they have different models and wire protocols.

In the **SPRING_AMQP** module, the main learning path integrates RabbitMQ using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to route messages, then implements acknowledgments, retries, dead-lettering, transactions, and observability. Those APIs and terms tie directly to **how Spring AMQP works with AMQP 0-9-1**. When switching to another protocol, you must re-verify libraries, configuration, and message-processing semantics alike.

After this lesson, you will be able to:

- Point out the difference between **library version**, **broker version**, and **protocol version**.
- Recognize when to use Spring AMQP with AMQP 0-9-1, an AMQP 1.0 client, RabbitMQ Streams, MQTT, or STOMP.
- Compare the concepts of connection, session/channel, exchange, queue, stream, topic, settlement/ack, and offset.
- Distinguish Spring Boot's `spring.rabbitmq.*` configuration from configurations for clients using other protocols.
- Know what must change when switching publish/consume APIs, retries, dead-lettering, confirms, or transactions.
- Design minimal verification tests to avoid confusing "connection succeeded" with "routing and confirmation succeeded".

## 2. Three Kinds of Versions That Must Be Viewed Separately

| Kind | Examples | What Does It Govern? |
| --- | --- | --- |
| **Protocol / wire version** | AMQP **0-9-1**, AMQP **1.0**, MQTT 3.1.1/5.0, STOMP 1.2, RabbitMQ Stream protocol | Frame/packet format, handshake, send/receive commands, ack/settlement semantics, and client interoperability |
| **Client library and framework** | RabbitMQ Java client, Spring AMQP/Spring Rabbit, RabbitMQ Stream Java client, Qpid JMS, Spring Integration MQTT/STOMP | Classes, annotations, callbacks, configuration, connection/recovery mechanics, and how the framework abstracts the protocol |
| **Broker / plugin version** | RabbitMQ server and enabled protocol-support components | Which protocols the broker accepts, how destinations map, available features, limits, and compatibility mechanisms |

For example: upgrading **Spring AMQP 3.x to 4.x** (when applicable in your stack) is a **framework** version change; it **does not automatically turn** `RabbitTemplate` into an AMQP 1.0 client. Likewise, upgrading the RabbitMQ server does not mean your application is sending AMQP 1.0 frames. To know the actual protocol, inspect **the client type**, **the broker-side listener**, and **the connection configuration**.

An `amqp://...` address or common TCP port is also **insufficient** to conclude whether a client uses AMQP 0-9-1 or 1.0. Two protocols may share similar URI syntax while **differing in protocol headers and command sets**. Always identify the exact client library and versioned documentation in use.

## 3. Overview of Common Protocols

### 3.1. Quick Comparison

| Protocol | Prominent Communication Model | Typical Client/API Layer | Destination and Message Location |
| --- | --- | --- | --- |
| **AMQP 0-9-1** | Connection holds multiple channels; publisher sends to an exchange, which routes via bindings | Spring AMQP: `RabbitTemplate`, `@RabbitListener`; RabbitMQ Java client | **Exchange + routing key → queue**; consumer reads from queue |
| **AMQP 1.0** | Connection, session, sender/receiver links; delivery settlement and credit | Dedicated AMQP 1.0 client or AMQP 1.0 JMS provider (e.g., Qpid JMS) | **Address/node/link** per the 1.0 model and broker mapping |
| **RabbitMQ Streams** | Append-only log, offset-based consumers, data replay capability | RabbitMQ Stream client; Spring Rabbit Stream integration when supported by stack | **Stream + offset**; retention/segments instead of per-message deletion on ack like traditional queues |
| **MQTT** | Topic-based publish/subscribe, client sessions, and QoS | MQTT client (e.g., Eclipse Paho), Spring Integration MQTT if needed | Hierarchical **Topic** with MQTT wildcards; RabbitMQ bridging depends on adapter/plugin |
| **STOMP** | Text-frame protocol with `SEND`, `SUBSCRIBE`, `ACK`, and destination | STOMP client or Spring WebSocket/STOMP/Spring Integration STOMP | **Destination string**; meaning of `/queue/...`, `/topic/...` depends on broker/relay/plugin |

**Important distinction:** the same RabbitMQ deployment can serve multiple protocols if the corresponding support is enabled. That **does not make** Spring AMQP understand MQTT/STOMP/AMQP 1.0 APIs, nor does it give a single message identical semantics across all protocols.

### 3.2. Two Flows That Look Similar Yet Follow Different Models

```mermaid
flowchart TB
    subgraph A["AMQP 0-9-1: topology-based routing"]
        A1["RabbitTemplate / basic.publish"] --> A2["Exchange"]
        A2 -->|"routing key + binding"| A3["Queue"]
        A3 --> A4["@RabbitListener / basic.consume"]
    end
    subgraph B["RabbitMQ Streams: offset-based reading"]
        B1["Stream producer"] --> B2["Stream: append-only log"]
        B2 --> B3["Consumer 1 / offset 120"]
        B2 --> B4["Consumer 2 / offset 85"]
    end
```

In the diagram above, an AMQP 0-9-1 queue and a stream may both hold an "order created" business message, yet consumption, storage, and replay behave differently.

## 4. AMQP 0-9-1 in Spring AMQP: Standard Configuration and APIs

This is the module's core integration path. At the Spring Boot level, the common dependency is:

```xml
<!-- Maven: version managed by the Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The starter brings in `spring-rabbit` and the RabbitMQ Java client. When using Spring Boot dependency management, let the BOM manage compatible versions unless you have a clear, verified technical reason to override.

### 4.1. Sample `application.yml` for AMQP 0-9-1

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
```

Characteristics of this configuration:

- `host`, `port`, `username`, `password`, and `virtual-host` configure the **RabbitMQ AMQP client** connection. By default, RabbitMQ normally restricts `guest` to localhost connections; use dedicated accounts for remote deployments.
- `requested-heartbeat` proposes the AMQP 0-9-1 heartbeat negotiated with the broker; it is not a per-publish timeout.
- `publisher-confirm-type: correlated` enables publisher confirms with correlation data in Spring AMQP; `publisher-returns` and `template.mandatory` help detect messages unroutable to any matching queue.
- `listener.simple.acknowledge-mode: auto` means **the Spring AMQP container automatically sends ack after successful processing**. It differs from RabbitMQ client-level `autoAck/noAck`, where deliveries are considered acknowledged upon dispatch.
- `prefetch` caps unacknowledged deliveries pre-sent to a consumer; its semantics differ from AMQP 1.0 link credits or MQTT QoS levels.
- This is **AMQP 0-9-1 via Spring Rabbit** configuration; you cannot copy these keys into MQTT, STOMP, or an AMQP 1.0 client and expect them to take effect.

Port `5672` is RabbitMQ's standard AMQP TCP port, while `5671` is commonly used for AMQP over TLS when the broker enables a matching listener. **A port is endpoint metadata**, not proof that every protocol shares the same API.

### 4.2. Topology via Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderAmqpConfig {
    static final String EXCHANGE = "orders.events";
    static final String QUEUE = "billing.orders";
    static final String ROUTING_KEY = "orders.created";

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingOrders() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingOrdersBinding(Queue billingOrders,
                                 TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingOrders)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

`TopicExchange`, `Queue`, and `Binding` are **topology concepts of AMQP 0-9-1 and Spring AMQP**. Do not drop these three classes into an MQTT, STOMP, or AMQP 1.0 application without knowing how the broker maps destinations.

### 4.3. Publishing and Consuming with Spring AMQP APIs

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderMessaging {
    private final RabbitTemplate rabbitTemplate;

    OrderMessaging(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderAmqpConfig.EXCHANGE,
                OrderAmqpConfig.ROUTING_KEY,
                orderId);
    }

    @RabbitListener(queues = OrderAmqpConfig.QUEUE)
    void consumeOrderCreated(String orderId) {
        // Business logic must be idempotent in case the message is redelivered.
        System.out.println("Order: " + orderId);
    }
}
```

On the sending side, `RabbitTemplate` uses `basic.publish` on an AMQP 0-9-1 channel. On the receiving side, the listener container registers a consumer on the queue and manages ack/nack. `convertAndSend` returning does not prove the message landed in the expected queue; verifying broker acceptance requires publisher confirms, and detecting unrouted messages requires mandatory publishing and a return callback.

Several APIs and primitives are distinctly characteristic of AMQP 0-9-1:

| Purpose | API / Concept |
| --- | --- |
| Send message | `RabbitTemplate.convertAndSend(exchange, routingKey, payload)`; Java client `basicPublish` |
| Subscribe to receive | `@RabbitListener(queues = "...")`; Java client `basicConsume` |
| Manual ack | `Channel.basicAck(deliveryTag, false)` or `basicNack` on the receiving channel |
| Throttle unacked messages | `basic.qos` / `prefetch` |
| Confirm publish | `confirm.select` / publisher confirms; Spring `publisher-confirm-type` |
| Unroutable handling | Mandatory flag + `basic.return`; Spring returns callback |
| Dead-letter queue | Policy or `x-dead-letter-exchange` and binding |
| AMQP transaction | `tx.select`, `tx.commit`, `tx.rollback` on channel, with its own limitations |

Never confuse **publisher confirm** with **consumer ack**: confirms report broker acceptance of a publish, whereas acks report consumer processing/responsibility for a delivery per application policy.

## 5. AMQP 1.0: Same AMQP Name, Different Model and API

AMQP 1.0 is an independent protocol from AMQP 0-9-1. Its model centers on **connection → session → link**. Senders and receivers operate over links; deliveries use **settlement** and outcomes. **Credit-based flow control** regulates how many deliveries may flow.

| AMQP 0-9-1 | AMQP 1.0 | Migration Notes |
| --- | --- | --- |
| Connection + **channel** | Connection + **session** + **link** | No 1:1 equivalence in lifecycle or thread safety |
| `basic.publish(exchange, routingKey)` | Sender link sends message to an **address/node** | How addresses map to queues/exchanges is broker-defined |
| `basic.consume(queue)` | Receiver link consumes from a **source address** | Must configure proper source/target link properties |
| `basic.ack` / `basic.nack` on delivery tag | Delivery **settlement** with outcome | Do not mechanically translate delivery tags or ack codes |
| `basic.qos` / prefetch | **Link credit** | Both serve flow control, but semantics and APIs differ |
| Publisher confirm | Outcome/settlement per the AMQP 1.0 client | Verify when the client considers a send successful |
| Spring `RabbitTemplate` / `@RabbitListener` | Appropriate AMQP 1.0 API or JMS adapter | Different libraries, annotations, and configuration |

Some AMQP 1.0 clients expose native sender/receiver APIs; another option is using a **JMS provider running over AMQP 1.0** (such as Qpid JMS), letting Java code use `JmsTemplate` or `@JmsListener` with a JMS `ConnectionFactory`. **JMS is a Java API, not a wire protocol name**; verify the provider actually speaks AMQP 1.0 and the broker supports the required JMS features.

The following is **conceptual pseudocode, not the Java API of any specific library**:

```text
connection = amqp10Client.connect(endpoint, credentials)
session = connection.openSession()
sender = session.openSender(targetAddress)

delivery = sender.send(message)
outcome = delivery.awaitSettlement()
check(outcome)  // Accepted, Rejected, Released... per client/broker

receiver = session.openReceiver(sourceAddress)
receiver.grantCredit(50)

message = receiver.receive()
handle(message)
receiver.settle(message, accepted)
```

Actual method names depend on the library. An AMQP 1.0 client has its own way to open sessions/links, manage link credit, handle settlement/recovery, and configure TLS/credentials; do not extrapolate from `spring.rabbitmq.listener.simple.*`.

**Broker configuration must be verified:** RabbitMQ supports AMQP 1.0 according to its version capabilities and configuration. Never assume every RabbitMQ installation listens for or permits AMQP 1.0 identically to AMQP 0-9-1. Sharing the standard AMQP port does not mean a 0-9-1 client silently "upgrades" to 1.0.

## 6. RabbitMQ Streams: Replacing Queue Acknowledgments with Offsets

RabbitMQ Streams provides log-style storage and consumption: producers append records, consumers read by position (**offset**), and data persists according to retention policies. Different consumers can replay the same message from different positions; consumers do not delete records merely by acking as in AMQP 0-9-1 queues.

Key aspects:

- **Protocol/client**: RabbitMQ Stream Java client or matching Spring Rabbit Stream module (`RabbitStreamTemplate` in the Spring AMQP ecosystem). Do not use `RabbitTemplate.convertAndSend(exchange, routingKey, ...)` to send over the native Stream protocol.
- **Endpoint**: the RabbitMQ Stream protocol normally uses its own listener, commonly port `5552` for plain connections; verify the broker's exact port/TLS setup.
- **Destination**: declare a stream and publish into it; consumers read from an offset, starting at earliest/latest/stored offset depending on API configuration.
- **Recovery**: offset tracking and replay capability; deduplication, ordering, and data retention must be designed intentionally.
- **Throughput**: suited for high-volume streams, replay, or multi-group fan-out; does not automatically replace every queue use case.

Illustrative **pseudocode**—do not confuse with a specific library version's methods:

```text
streamClient = connectToStreamEndpoint(...)
producer = streamClient.createProducer(stream = "order-events")
producer.publish(event)

consumer = streamClient.createConsumer(
    stream = "order-events",
    startOffset = storedOffset
)
for each record:
    processIdempotently(record)
    persistProcessingPosition(record.offset)
```

Across library versions, API names, offset tracking strategies, and subscription mechanics can vary. Even when using `RabbitStreamTemplate` or a stream container, never mechanically apply AMQP 0-9-1 settings like `spring.rabbitmq.listener.simple.prefetch`, `basicAck` policies, DLX/TTL, or channel transactions to a stream.

**Note on terminology:** RabbitMQ has queues of type "stream" in management contexts, yet the **Stream protocol / native stream client** is a distinct access path from using Spring AMQP 0-9-1 on standard queues. Pick the broker capability and client API matching the features you need.

## 7. MQTT: Topics and QoS Differ from Exchanges/Routing Keys and Acks

MQTT is commonly used for IoT, mobile clients, or lightweight **topic**-based publish/subscribe. If RabbitMQ runs a suitable MQTT listener/plugin, MQTT clients connect using the MQTT protocol (commonly port `1883`, or `8883` for TLS, depending on environment config).

| MQTT Concept | Meaning | Difference from Spring AMQP |
| --- | --- | --- |
| `topic` like `orders/created` | Hierarchical topic name; subscriptions can use `+`, `#` | Not an AMQP `orders.created` routing key with `*`, `#` on a topic exchange |
| QoS 0 | At most once over the relevant MQTT hop | Not equivalent to AMQP publisher confirms |
| QoS 1 | At least once within the protocol scope; duplicates possible | Not Spring AMQP consumer `basicAck` |
| QoS 2 | MQTT handshake to avoid duplicate delivery on a defined protocol hop | Does not guarantee "exactly once" across DBs, networks, bridges, and the full system |
| Session/client identifier | Manages MQTT sessions, subscriptions, and related state | Does not replace AMQP vhosts/channels/consumer tags |

MQTT topic example:

```text
MQTT Publisher:
  publish(topic="orders/created", payload="{...}", qos=1)

MQTT Subscriber:
  subscribe(topic="orders/+", qos=1)
```

This is pseudocode; in Java you might use an MQTT client such as Eclipse Paho or integrate via **Spring Integration MQTT**. Configuration belongs to the MQTT client/adapter (broker URI, client ID, subscriptions, QoS, session settings, etc.), **not** `RabbitTemplate`.

When integrating MQTT with RabbitMQ, how MQTT topics map to AMQP resources depends on the active MQTT plugin/bridge. Never assume topic `orders/created` automatically corresponds to exchange `orders.events` and routing key `orders.created`, or that MQTT QoS substitutes for AMQP publisher confirms.

## 8. STOMP: Frames, Destinations, and ACK

STOMP is a text-frame protocol commonly seen in WebSocket integrations or STOMP-capable brokers. Typical commands include `CONNECT`, `SEND`, `SUBSCRIBE`, `ACK`, `NACK`, and `DISCONNECT`. A minimal frame looks like:

```text
SEND
destination:/queue/billing.orders
content-type:text/plain

order-123
^@
```

`^@` above represents the NUL frame-terminator byte, not the literal characters `^` and `@` on the wire. Destination names and how they map to broker resources depend on the STOMP broker or relay configuration.

Key differences:

- STOMP clients configure a **STOMP endpoint**, credentials, subscription IDs, and headers like `ack`/`destination`. A typical TCP STOMP port is `61613` when enabled on the broker.
- STOMP `ACK` or `NACK` uses version- and subscription-specific identifiers and scopes. You cannot call `Channel.basicAck` on a STOMP delivery.
- In Spring, **Spring WebSocket + STOMP** uses APIs like `@MessageMapping` and `SimpMessagingTemplate` for STOMP messaging; **Spring Integration STOMP** is another option. Those APIs are not `@RabbitListener` or `RabbitTemplate`.
- With a broker relay configuration, a Spring app can relay STOMP over a connection to RabbitMQ; WebSocket clients, the relay, and RabbitMQ each have separate lifecycles and error reporting.

Do not assume every `/topic/...` destination in STOMP has AMQP 0-9-1 persistence, durable queues, dead-lettering, or publisher confirms. Verify the mapping and headers/policies implemented by the STOMP broker.

## 9. Comparison Matrix: Configuration, APIs, and Reliability

### 9.1. One Business Need, Multiple Mechanisms

| Need | AMQP 0-9-1 + Spring AMQP | AMQP 1.0 | RabbitMQ Streams | MQTT / STOMP |
| --- | --- | --- | --- | --- |
| Open connection | `CachingConnectionFactory`, TCP/vhost, channel cache | AMQP 1.0 client connection/session/link | Stream `Environment`/client, stream listener | Protocol-specific client/adapter |
| Send event | `RabbitTemplate.convertAndSend` | Sender link / JMS provider API | Stream producer append | MQTT `publish(topic)` / STOMP `SEND(destination)` |
| Receive event | `@RabbitListener(queues=...)` | Receiver link / JMS listener | Offset-based consumer | MQTT `subscribe` / STOMP `SUBSCRIBE` |
| Routing | Exchange, routing key, binding | Address/link + broker routing | Stream name + offset | MQTT topic / STOMP destination |
| Processing confirmation | Consumer `basic.ack`, `basic.nack` | Settlement/outcomes | Offset tracking mechanism | MQTT QoS / STOMP `ACK` |
| Send confirmation | Publisher confirms + returns if needed | Delivery outcome/settlement or JMS provider semantics | Stream client publish confirmation/callback | MQTT QoS handshake / STOMP receipt if supported |
| Retry | Client retry, requeue, delayed retry, DLX by design | Retries + matching broker features | Offset replay/reprocess or separate stream | Client/reconnect/bridge/broker behavior per protocol |
| Dead-letter | DLX, DLQ, queue policies | Depends on broker and 1.0 client/binding | No mechanical queue DLX; usually needs a separate error flow | Broker/bridge-dependent; cannot infer from MQTT/STOMP ACK |
| Transaction | `tx.select/commit/rollback` on channel (with limits) | Depends on actual client/broker/JMS transaction support | Does not use 0-9-1 channel transactions | Cannot be inferred from QoS or STOMP ACK |
| Observability | Connections, channels, consumers, ready/unacked, confirms | Sessions, links, credit, unsettled deliveries | Offsets, lag, retention, producer/consumer | Client sessions, QoS states, subscriptions, receipts |

Table rows serve as a **conceptual selection map**, not a promise that every broker and client implements every feature fully.

### 9.2. "ACK" Can Refer to Different Layers

```mermaid
flowchart LR
    P["App creates event"] -->|"publish"| B["Broker"]
    B -->|"delivery"| C["Consumer"]
    B -.->|"publisher confirm / delivery outcome"| P
    C -.->|"consumer ack / settlement / offset tracking"| B
```

- **Producer-side acknowledgment** reports send status per protocol/client semantics. In AMQP 0-9-1, broker confirms still do not prove a business consumer finished processing.
- **Consumer-side acknowledgment/settlement** indicates the client accepted protocol-level responsibility for a delivery. It does not mean a database transaction committed unless the app explicitly coordinates both.
- **Stream offset tracking** records read/processed position per consumer strategy. It does not make records disappear immediately from the stream.
- **MQTT QoS handshake** bounds guarantees to that MQTT leg. It does not guarantee a message executes exactly once in a downstream database.
- **STOMP receipt** (if client/broker support requesting and returning receipts) likewise does not replace business confirmation from a downstream consumer.

### 9.3. Differences Under Network Failures

In AMQP 0-9-1, dropping a connection invalidates channels, and unacked consumer deliveries may be redelivered after recovery. In AMQP 1.0, unsettled deliveries and link recovery must be managed per client/broker capabilities. With Streams, consumers reconnect and resume from a chosen offset; a flawed offset commit/tracking strategy can cause duplicate reads or skipped records. MQTT and STOMP also depend on sessions, subscriptions, QoS/ack modes, and relays/bridges.

**General rule:** reconnecting restores transport connectivity, not the "business committed, ack not sent" gap. Regardless of protocol, **idempotency**, event identifiers, and sound retry strategies are what handle duplicates and uncertain outcomes.

## 10. Library Version Management and Compatibility

### 10.1. Modules to Identify in the Dependency Graph

| Chosen Technology | Common Java Components | Pre-Integration Checks |
| --- | --- | --- |
| RabbitMQ AMQP 0-9-1 + Spring | `spring-boot-starter-amqp`, `spring-rabbit`, RabbitMQ Java client | Check Spring Boot ↔ Spring AMQP ↔ RabbitMQ client; check API deprecations and properties |
| AMQP 1.0 | AMQP 1.0 Java client, or Qpid JMS and Spring JMS if using JMS | Verify broker 1.0 support; addresses/links, settlement, SASL/TLS, JMS feature support |
| RabbitMQ Streams | RabbitMQ Stream Java client, `spring-rabbit-stream` if in stack | Check client version, broker stream listener, retention, and offset tracking |
| MQTT | MQTT Java client or Spring Integration MQTT | Check MQTT 3.1.1/5, client ID, QoS, retained messages, and broker mapping |
| STOMP | STOMP client, Spring Messaging/WebSocket, or Spring Integration STOMP | Check STOMP version, relay, destination semantics, and subscription ack mode |

Package paths are not interchangeable: `org.springframework.amqp.rabbit.*` belongs to Spring Rabbit, `jakarta.jms.*` belongs to the JMS API, and MQTT/Stream clients define their own APIs. When adapting online examples, inspect imports and dependency versions rather than renaming classes arbitrarily to silence compile errors.

### 10.2. Why You Should Not Guess Version Pairings

Each version group evolves at its own pace with distinct runtime requirements. A newer Spring Boot release can change the Java baseline, Spring Framework version, managed dependencies, and defaults; broker upgrades can alter plugin/protocol policies. Therefore:

1. Pick the **Spring Boot release** in use and let the BOM manage Spring AMQP dependencies whenever possible.
2. Identify the **actual protocol** per connection instead of relying on the umbrella word "AMQP".
3. Verify **broker capabilities, plugins/listeners, and security policies** for the target deployment version.
4. Read **migration notes/release notes** on major upgrades; check deprecated/removed APIs and properties.
5. Run **integration tests against the target broker version** covering publish → route → consume → ack, network faults, and recovery; unit tests mocking `RabbitTemplate` do not verify protocol compatibility.
6. Document client/protocol/broker versions clearly in deployment docs so operators do not point clients at the wrong endpoint.

Never state a rule like "RabbitMQ X is always compatible with Spring AMQP Y" without consulting the official compatibility documentation for the exact versions your project uses.

### 10.3. Sample Project Version Inventory

```text
Service                 : order-service
Spring Boot             : <version in use>
Spring AMQP             : <BOM-managed version>
RabbitMQ Java client    : <resolved version>
RabbitMQ broker         : <server version>
Wire protocol           : AMQP 0-9-1
Endpoint                : rabbitmq.internal:5672
Topology                : orders.events -> orders.created -> billing.orders
Publish guarantee       : confirms + returns + outbox if needed
Consume guarantee       : manual/AUTO ack, idempotent consumer
Broker feature/plugins  : <actually enabled>
```

This template is for project teams to fill in **observed values** during deployment, not a pre-verified version table for any specific environment.

## 11. Protocol Migration Scenarios: What Must Change?

Suppose a billing service originally handles events with `RabbitTemplate` and `@RabbitListener`. The team receives a requirement to push events to IoT devices or enable full historical event replay.

### Scenario A: AMQP 0-9-1 → MQTT for Devices

- **Keep business logic** generating events and payload schemas, but build MQTT publishers/subscribers or a bridge/adapter.
- **Change APIs**: publish to MQTT topics, choose QoS, client IDs, subscriptions, and reconnection handling.
- **Change routing contracts**: document topic namespaces, wildcards, and exchange/routing-key mappings if bridging both protocols.
- **Change verification**: test QoS, duplicates, session persistence, and bridge traversal; do not use 0-9-1 publisher confirms as proof an event reached every device.
- **Preserve idempotency** because MQTT QoS 1 or network drops can still trigger duplicate processing.

### Scenario B: AMQP 0-9-1 → RabbitMQ Streams for Replay

- **Change destinations** from exchanges/queues to streams and the corresponding producer/consumer APIs.
- **Change consumer state** from delivery acks to offset management, checkpoints, and replay policies.
- **Change retention**: size retention time/disk limits and broker capacity; do not apply classic queue TTL/DLX mechanically.
- **Change metrics**: monitor consumer offsets, lag, and append/read throughput alongside publish errors.
- **Keep business event IDs/sequences** so replays do not trigger duplicate side effects.

### Scenario C: AMQP 0-9-1 → AMQP 1.0 for Cross-System Integration

- **Change client and abstractions**: select a native AMQP 1.0 API or a valid JMS provider.
- **Change destination mapping** to the source/target address model recognized by the broker.
- **Change ack/flow control** to settlement and credit; inspect sender/receiver outcomes.
- **Verify the broker** accepts AMQP 1.0 on the chosen endpoint and supports required capabilities.
- **Re-verify transactions, retries, and error recovery** because `basic.ack`, publisher confirms, and `x-dead-letter-exchange` do not carry over automatically.

If you are only **upgrading Spring Boot/Spring AMQP** while staying on AMQP 0-9-1, focus on compatibility, deprecations, and contract tests; there is no need to switch to MQTT, STOMP, or AMQP 1.0.

## 12. Test Examples to Distinguish Configuration and APIs

You can build an isolated lab with three apps: a Spring AMQP 0-9-1 app publishing orders, an MQTT client sending device status, and a stream consumer analyzing history (only when the broker and plugins/listeners support them). Use distinct event IDs and log the protocol alongside each event.

| Test | Action | Verification Expectation |
| --- | --- | --- |
| 0-9-1 successful route | `RabbitTemplate.convertAndSend` with bound exchange and routing key | Queue receives message, listener handles it, confirm/return reflect expected behavior |
| 0-9-1 failed route | Send to an existing exchange with no matching binding; enable mandatory | Observe return (when configured properly), distinct from publish confirm |
| MQTT topic match | Publish `orders/created` and subscribe `orders/+` | Verify wildcard/topic matching and QoS via MQTT client; no Java `TopicExchange` needed in MQTT publisher |
| Stream replay | Read from stored offset, then re-read from an earlier offset | Same record can be re-read; business layer must deduplicate |
| Connection loss | Drop network/broker in lab, then recover | Observe per-protocol client behavior and identify which messages may be redelivered/resent |
| Wrong endpoint | Point a client of one protocol to a listener accepting only another | Protocol handshake failure or refused connection; proves matching host/port does not guarantee compatibility |

Run experiments on a test broker, never disconnecting or altering topology in production.

### Technology Selection Checklist

Before writing code, answer these questions:

1. Which **wire protocol** does the client actually use, beyond simply knowing the broker is "RabbitMQ"?
2. Which **API** does the project library provide: `RabbitTemplate`, sender links, stream producers, MQTT publish, or STOMP `SEND`?
3. Is the destination **exchange + routing key + queue**, **address**, **stream + offset**, **topic**, or **destination**?
4. What counts as "sent successfully" and "processed successfully" in this protocol?
5. If a disconnect happens after DB commit and before acknowledgment, can the message be reprocessed? Who owns deduplication?
6. Does the broker have the required listener/plugin enabled, along with proper resource limits and security?
7. Which exact client/framework/broker versions are installed, and have all required capabilities been integration-tested?

## 13. Self-Assessment Questions

1. Why can you not conclude `RabbitTemplate` uses AMQP 1.0 just because Spring AMQP has a newer library version?
2. `basic.ack`, delivery settlement, MQTT QoS 1, and stream offset tracking all relate to reliability. How do their **guarantee scopes** differ?
3. A team moves from AMQP 0-9-1 to RabbitMQ Streams to gain replay. What are the minimum changes needed for producer APIs, consumer state, retention, and metrics?
4. When configuring a STOMP relay to RabbitMQ, why should you not assume every `/topic/...` equals a `TopicExchange`?
5. If an AMQP 0-9-1 client reports a protocol handshake failure when connecting to an endpoint meant for another protocol, which configuration layers should you check before changing credentials?
6. Why are publisher confirms or MQTT QoS alone insufficient to prove a downstream payment transaction succeeded and ran exactly once?

**Key takeaway:** **the protocol** governs frame exchange and acknowledgments; **the client/framework** governs classes, APIs, and configuration properties; **the broker/plugin** governs endpoints and actually deployed capabilities. For Spring AMQP lessons using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, assume **AMQP 0-9-1** by default unless the project explicitly specifies another protocol or client. Whenever switching protocols, re-evaluate routing, acknowledgments, retries, dead-lettering, transactions, and observability from first principles under the new choice's exact semantics.
