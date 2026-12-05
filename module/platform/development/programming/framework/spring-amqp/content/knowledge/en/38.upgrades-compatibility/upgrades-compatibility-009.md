# Evaluating the AMQP 1.0 Module Without Mixing AMQP 0.9.1 Configuration

When learning **RabbitMQ integration with Spring AMQP**, many projects start with `RabbitTemplate`, `CachingConnectionFactory`, `@RabbitListener`, exchanges, queues, and bindings over **AMQP 0-9-1**. Later the team hears that RabbitMQ natively supports **AMQP 1.0** and Spring offers a new module. A common mistake is swapping a dependency or tweaking a few properties in `application.yml` and assuming AMQP 1.0 is merely a newer version of the same protocol.

In reality, **AMQP 1.0 is not a wire-compatible upgrade of AMQP 0-9-1**. The two protocols have different connection, transport, flow-control, and delivery-settlement models. RabbitMQ can bridge messages between clients speaking the two protocols, yet **APIs, configurations, connection factory types, settlement semantics, and broker-supported features are not automatically equivalent**.

This lesson belongs to the **Upgrades and Compatibility** chapter of the **SPRING_AMQP** module. The goal is to evaluate when to trial AMQP 1.0, select the right Spring module, design experiments without mixing configuration with AMQP 0-9-1, and protect operational quality via publisher outcomes, consumer settlement, retries, dead-lettering, idempotency, and observability.

> **Core takeaway:** evaluate **each exact combination** of `RabbitMQ server version × Spring Boot version × Spring AMQP version × Java client × queue type × business workflow`. Sharing port 5672, the `@RabbitListener` annotation, or `org.springframework.amqp.core.Message` **does not mean** the two protocol stacks can swap configurations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the fundamental differences between AMQP 1.0 and AMQP 0-9-1 in **wire protocol**, send/receive models, and message confirmation.
2. Identify the Java stacks: `spring-rabbit` for RabbitMQ AMQP 0-9-1, `spring-rabbitmq-client` for RabbitMQ AMQP 1.0, and the **broker-agnostic** AMQP 1.0 stack where supported by your Spring version.
3. Distinguish `spring.rabbitmq.*`, `spring.amqp.rabbitmq.*`, and `spring.amqp.*` per Spring Boot/module generation.
4. Distinguish `org.springframework.amqp.rabbit.connection.ConnectionFactory` from `org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory`, along with their matching templates and consumers.
5. Understand RabbitMQ AMQP 1.0 **v2** addresses for exchanges, routing keys, and queues without mixing in deprecated v1 address patterns.
6. Evaluate differences between `basic.ack`/publisher confirms and AMQP 1.0 **settlement outcomes/flow control**.
7. Set up inter-protocol producer/consumer trials while protecting JSON contracts, headers, ordering, DLQs, and idempotency.
8. Build a compatibility matrix, decide whether to migrate or stay, and define canary/rollback strategies and pre-production pass criteria.

## 2. Understand Both Protocols Before Touching Dependencies

### 2.1. What Is AMQP 0-9-1?

In traditional RabbitMQ AMQP 0-9-1:

- Producers issue `basic.publish` to an **exchange** with a **routing key**.
- Exchanges use **bindings** to route messages to one or more **queues**.
- Consumers receive `basic.deliver` and respond with `basic.ack`, `basic.nack`, or `basic.reject` per policy.
- `basic.qos`/prefetch bounds the number of unacknowledged deliveries.
- `confirm.select`/publisher confirms provide broker acknowledgements for publishes.
- Each TCP connection can multiplex multiple **AMQP channels**.

Spring AMQP implements this flow using `RabbitTemplate`, `RabbitAdmin`, `CachingConnectionFactory`, and `SimpleMessageListenerContainer`/`DirectMessageListenerContainer`.

### 2.2. What Is AMQP 1.0?

AMQP 1.0 standardizes **peer-to-peer message transfer** using entities such as:

- **Connection**: protocol-level connection.
- **Session**: communication context over a connection.
- **Link**: sender or receiver link attached to a source/target.
- **Source/target address**: addresses interpreted by the broker implementation.
- **Flow/credit**: receiver grants capacity to accept deliveries.
- **Transfer**: transports the message.
- **Disposition/outcome/settlement**: exchanges delivery state and finalizes settlement.

AMQP 1.0 does not require every broker to implement an exchange–queue–binding model. **RabbitMQ still uses exchanges, queues, and bindings** internally and maps AMQP 1.0 addresses onto RabbitMQ resources.

### 2.3. More Than Different Method Names

| Item | AMQP 0-9-1 | AMQP 1.0 |
|---|---|---|
| Wire protocol | AMQP 0-9-1 frames/methods | AMQP 1.0 frames/performatives |
| Direct connectivity | Requires 0-9-1 client | Requires 1.0 client |
| Send model | `basic.publish(exchange,routingKey,properties,body)` | Sender link to target/address, message transfer |
| Receive model | `basic.consume(queue)` over channel | Receiver link from source/address, link credit |
| Producer confirmation | Publisher confirms ACK/NACK; returns when mandatory | Corresponding delivery outcome/settlement; no `basic.return` |
| Consumer response | ACK/NACK/REJECT on channel | `accepted`/`rejected`/`released`/`modified` per broker support |
| Load throttling | Prefetch QoS, TCP backpressure | Granular link credit and flow control |
| Metadata | Basic properties + headers | Header, properties, application-properties, annotations, body sections |
| Protocol transactions | Limited 0-9-1 tx | Spec defines transactions, **yet RabbitMQ 1.0 currently does not support them** |
| Topology management | `queue.declare`/`exchange.declare`/`queue.bind` | RabbitMQ 1.0 management API or external provisioning |
| Typical Spring API | `RabbitTemplate`, `RabbitAdmin` | `RabbitAmqpTemplate`, `RabbitAmqpAdmin` (RabbitMQ-specific module) |

**Remember:** "switching to AMQP 1.0" is not changing `spring.rabbitmq.port` or casting `RabbitTemplate` to `RabbitAmqpTemplate`.

## 3. Check Versions: Broker, Java Client, Spring AMQP, and Boot

Running AMQP 1.0 depends on **all four layers**.

| Layer | What to Verify | Compatibility Warning |
|---|---|---|
| RabbitMQ broker | Version, feature flags, AMQP 1.0 support, auth, queue types | RabbitMQ **4.0+** builds in **native** AMQP 1.0 without needing a separate plugin |
| Older RabbitMQ 3.x | AMQP 1.0 via plugin with historical limitations | Do not assume 4.x addressing, behavior, and management apply by default |
| RabbitMQ AMQP Java Client | `com.rabbitmq.client:amqp-client`, JDK, TLS/SASL, APIs | **Different** from traditional `com.rabbitmq:amqp-client` used for 0-9-1 |
| Spring AMQP | Module and active branch | `spring-rabbitmq-client` appears starting in **Spring AMQP 4.0** |
| Spring Boot | Dependency management and auto-configuration version | Boot 4.x has separate AMQP styles/property groups; Boot 3.x lacks the new auto-configs |
| Infrastructure | Cluster, vhost, auth, metrics, ingress/proxies | Sharing a port does not prove proxies/healthchecks handle both protocols |

RabbitMQ 4.x **continues to support AMQP 0-9-1**. RabbitMQ recommends evaluating AMQP 1.0 for **new applications**, not forcing every well-running 0-9-1 producer/consumer to migrate.

### 3.1. Why Can You Not Just "Add the 1.0 Dependency" to an Older Spring Boot App?

Suppose an application uses Spring Boot 3.x, Spring AMQP 3.x, `spring-boot-starter-amqp`, and `RabbitTemplate`. Adding a new AMQP 1.0 artifact to the build **will not automatically create** `RabbitAmqpTemplate`, `RabbitAmqpListenerContainerFactory`, or new configs if your Boot generation lacks support. Conversely, forcing a Spring AMQP major version bump without upgrading compatible components causes classpath/API and auto-configuration failures.

Before trying it, verify the **BOM/dependency tree** and official compatibility matrix; select only versions supported together across Spring Boot, Framework, and JDK. Never copy a snippet from the latest docs straight into an older project.

### 3.2. RabbitMQ 4.x Handles Both Protocols on the Same Port

On RabbitMQ 4.0+, the default TCP listener (usually **5672**) can accept both protocols depending on config. After TCP/TLS, the client sends a **protocol header** indicating AMQP 1.0 or AMQP 0-9-1. For AMQP 1.0, RabbitMQ requires SASL by design.

~~~mermaid
flowchart TD
    TCP["TCP/TLS to RabbitMQ :5672"] --> H{"Protocol header"}
    H -->|"AMQP 0-9-1"| P0["0-9-1 Connection + Channel"]
    H -->|"AMQP 1.0 + SASL"| P1["1.0 Connection + Session + Links"]
    P0 --> R["RabbitMQ exchanges / queues / bindings"]
    P1 --> R
~~~

**Same host/port/credentials does not mean same protocol.** Nor does a URI starting with `amqp://` mean two clients share the same `ConnectionFactory` type; check the **actual underlying library**.

## 4. Accurately Comparing Three Spring Options During Evaluation

In the Spring Boot 4.x generation, you may encounter **three integration lines**:

| Option | Focus | API/Dependency | Best Fit |
|---|---|---|---|
| RabbitMQ AMQP 0-9-1 | Compatibility with existing RabbitMQ systems | `spring-rabbit`, `RabbitTemplate`; dedicated Boot 4.x 0-9-1 starter | Existing listeners, advice/retry chains, 0-9-1 RabbitMQ plugins |
| RabbitMQ AMQP 1.0 | Native RabbitMQ AMQP 1.0 usage | `spring-rabbitmq-client`, `RabbitAmqpTemplate`, `RabbitAmqpListenerContainerFactory` | Trialing 1.0 features on RabbitMQ, controlled migrations |
| Generic AMQP 1.0 | Integrating any AMQP 1.0-compliant broker | `spring-amqp-client` (Qpid ProtonJ2-based), `AmqpClient`/`@AmqpListener` where supported | Multi-broker portability as a primary requirement |

**Do not mix the second and third options.** Both speak AMQP 1.0, yet the RabbitMQ-specific module uses the **RabbitMQ AMQP Java Client** and does not promise portability to arbitrary AMQP 1.0 brokers. The generic stack has its own APIs and traits requiring per-broker testing.

### 4.1. Distinguishing Artifacts by Maven Coordinates

~~~xml
<!-- RabbitMQ AMQP 0-9-1 (classic Spring AMQP) -->
<dependency>
  <groupId>org.springframework.amqp</groupId>
  <artifactId>spring-rabbit</artifactId>
</dependency>

<!-- RabbitMQ AMQP 1.0: Spring AMQP 4.x -->
<dependency>
  <groupId>org.springframework.amqp</groupId>
  <artifactId>spring-rabbitmq-client</artifactId>
</dependency>

<!-- Generic AMQP 1.0: only when supported by branch -->
<dependency>
  <groupId>org.springframework.amqp</groupId>
  <artifactId>spring-amqp-client</artifactId>
</dependency>
~~~

These snippets show **module identities**, not advice to put all three dependencies in one app. Versions should come from a **compatible BOM** rather than hardcoding mismatched branches. Part of `spring-rabbit` may appear transitively in a 1.0 stack to reuse APIs/annotations; **its presence on the classpath does not prove the app opens AMQP 0-9-1 connections**.

### 4.2. Spring Boot Starters Change Across Generations

Per **Spring Boot 4.2** documentation, starter choices are separated as follows:

~~~text
Generic AMQP 1.0      -> spring-boot-starter-amqp
RabbitMQ AMQP 1.0     -> spring-boot-starter-amqp-rabbitmq
RabbitMQ AMQP 0-9-1   -> spring-boot-starter-rabbitmq
~~~

In **Spring Boot 3.x** applications, the familiar `spring-boot-starter-amqp` normally provides **RabbitMQ AMQP 0-9-1**. Thus **identical starter names across two major versions can cause severe confusion**.

> Verify the exact Spring Boot version/BOM in your project before applying starter examples. Never use Boot 4.x docs to infer Boot 3.x beans or auto-configuration.

## 5. Configuration: Three Non-Interchangeable Namespaces

This is one of the most important checks in this lesson.

### 5.1. RabbitMQ AMQP 0-9-1

~~~yaml
# Example for the Spring Boot RabbitMQ AMQP 0-9-1 stack.
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /orders
    username: ${RABBITMQ_091_USERNAME}
    password: ${RABBITMQ_091_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
~~~

`spring.rabbitmq.*` configures **0-9-1** auto-configuration when that stack is active. `publisher-confirm-type`, `publisher-returns`, and `listener.simple.prefetch` carry 0-9-1 semantics.

### 5.2. RabbitMQ AMQP 1.0 Dedicated Module

~~~yaml
# Example for Spring Boot 4.x with the RabbitMQ AMQP 1.0 starter.
spring:
  amqp:
    rabbitmq:
      host: rabbitmq.internal
      port: 5672
      username: ${RABBITMQ_10_USERNAME}
      password: ${RABBITMQ_10_PASSWORD}
      template:
        exchange: orders.events.exchange
        routing-key: order.created
        default-receive-queue: orders.events.queue
~~~

`spring.amqp.rabbitmq.*` configures the **RabbitMQ AMQP 1.0 dedicated stack** on supported Spring Boot versions. Do not copy `spring.rabbitmq.publisher-confirm-type` or `spring.rabbitmq.listener.simple.*` here expecting identical effects. For TLS on supported Boot versions, check `spring.amqp.rabbitmq.ssl.bundle` per version docs.

### 5.3. Generic AMQP 1.0 — Yet Another Namespace

~~~yaml
# Example for generic AMQP 1.0 auto-configuration in Boot 4.x.
spring:
  amqp:
    host: generic-broker.internal
    port: 5672
    username: ${GENERIC_AMQP_USERNAME}
    password: ${GENERIC_AMQP_PASSWORD}
    client:
      default-to-address: /queues/processing
      completion-timeout: 500ms
~~~

`spring.amqp.*` above is **not** a shorthand for `spring.amqp.rabbitmq.*`. One broker can serve multiple stacks from an app, but you need **explicit beans, listeners, configuration owners, and dependencies** rather than relying on "binding magic" across similar-looking property names.

### 5.4. Configuration Verification Table

| Aspect | 0-9-1 | RabbitMQ 1.0 | Generic 1.0 |
|---|---|---|---|
| Connection properties | `spring.rabbitmq.*` | `spring.amqp.rabbitmq.*` | `spring.amqp.*` |
| Template | `RabbitTemplate` | `RabbitAmqpTemplate` | `AmqpClient` |
| Listener annotation | `@RabbitListener` | `@RabbitListener` with 1.0 factory | `@AmqpListener` |
| Connection factory | `rabbit.connection.ConnectionFactory` | `rabbitmq.client.AmqpConnectionFactory` | Generic client factory |
| Listener factory | `SimpleRabbitListenerContainerFactory` or direct | `RabbitAmqpListenerContainerFactory` | `MethodAmqpMessageListenerContainerFactory` |
| Publish confirmation | Correlated publisher confirms | 1.0 client futures/outcomes | Corresponding completion/outcome API |
| Prefetch/credit | `prefetch`/QoS | Receiver credit | Generic client link credit API |

"Same annotation" is only an API reuse layer; the **concrete factory bean** determines which protocol runs.

## 6. RabbitMQ AMQP 1.0 Addresses: v2 Differs from v1 and from `basic.publish`

The AMQP 1.0 spec **does not force** addresses to represent exchanges or queues. RabbitMQ defines address conventions to map onto its own exchange/queue/binding model.

Starting in RabbitMQ 4.0, **address format v2** is recommended. v1 strings like `/exchange/...` or `/queue/...` are legacy/deprecated and may lose support in future releases.

### 6.1. Target Address v2

| RabbitMQ AMQP 1.0 Address | Meaning |
|---|---|
| `/exchanges/orders.events.exchange/order.created` | Publish to exchange with routing key |
| `/exchanges/audit.fanout` | Publish to exchange with empty routing key |
| `/queues/orders.events.queue` | Publish directly to queue via default exchange |
| `null target` + `message.to` | Allows per-message addressing on one link where supported |

`/queues/myqueue` **requires the queue to exist**, and in RabbitMQ requires appropriate permissions on the default exchange `amq.default` for publishing. Never assume v2 format silently auto-creates queues like certain old v1 formats did.

### 6.2. Source Address v2

Reading messages from a queue:

~~~text
/queues/orders.events.queue
~~~

This is a **receiver link source**, not an arbitrary publish address. On RabbitMQ, applications still need exchanges, queues, and bindings declared/present before consuming.

### 6.3. Special Characters Must Be Percent-Encoded

If a routing key contains `/`, do not concatenate directly:

~~~text
# Wrong: / splits segments.
 /exchanges/amq.direct/orders/created

# Right: slash inside routing key is encoded.
 /exchanges/amq.direct/orders%2Fcreated
~~~

Under v2 format, exchange names, queue names, and routing keys inside addresses must be **RFC 3986 percent-encoded**. Simple names like `order.created` need no extra escaping.

When calling `RabbitAmqpTemplate` overloads accepting exchange/routing key, let the library build the address where supported instead of assembling strings ambiguously by hand.

## 7. Settlement Models: Do Not Copy `basic.ack` into AMQP 1.0

### 7.1. AMQP 0-9-1: ACK Bound to Channel Delivery

A manual-ACK 0-9-1 listener calls `Channel.basicAck(deliveryTag,false)` after DB commit. Delivery tags are channel-scoped, not business IDs.

If the channel dies after DB commit before ACK, the broker can redeliver. Consumers must be idempotent.

### 7.2. AMQP 1.0: Sender/Receiver Settlement and Outcomes

AMQP 1.0 uses **settlement** on deliveries. Notable outcomes include:

- `accepted`: receiver accepts the delivery per link/broker semantics.
- `rejected`: receiver rejects, optionally with error details.
- `released`: releases the message back per broker semantics.
- `modified`: describes state modifications, sometimes used for requeuing/dead-lettering; **depends on queue type and RabbitMQ support**.

`Sender settle mode`/`receiver settle mode` and client outcome reporting must be understood for your exact **RabbitMQ AMQP Java Client**. Do not force 1.0 outcomes into a binary `basic.ack` / `basic.nack` mental model.

### 7.3. Publish Outcomes Differ from Consumer Business Commits

~~~mermaid
sequenceDiagram
    participant P as Sender / AMQP 1.0
    participant B as RabbitMQ
    participant C as Receiver / AMQP 1.0
    participant DB as Business DB
    P->>B: Transfer event E42
    B-->>P: Disposition/outcome
    B->>C: Transfer E42
    C->>DB: Commit effect + inbox(E42)
    C-->>B: Settle accepted
~~~

**Publisher outcome** reports the sender–broker leg per semantics. **Receiver accepted/settled** reports the broker–consumer leg. Neither alone proves all external business side effects succeeded.

If a producer loses the outcome before receiving it, it may retry with the same `eventId`. If a consumer commits before settling and loses the connection, it may receive a redelivery. These windows still require outbox and idempotency — **changing protocols does not create exactly-once business effects**.

## 8. Credit Flow Control Differs from Prefetch QoS

RabbitMQ AMQP 0-9-1 uses `basic.qos`/prefetch to throttle unacked deliveries. In AMQP 1.0, receivers regulate delivery capacity using **link credit**, allowing finer-grained broker flow control.

Practical guidelines:

1. **Do not** set `spring.rabbitmq.listener.simple.prefetch=20` expecting it to throttle `RabbitAmqpListenerContainer`.
2. Inspect the **AMQP 1.0** listener factory's flow/batch/concurrency options in your exact version.
3. Measure **outstanding messages, effective credit, handler processing rate, queue ready/age, and memory**, not just consumer count.
4. For throttled downstream APIs, credit does not replace bulkheads, rate limiters, or retry backoff.
5. When switching queue types (classic/quorum/stream), verify delivery semantics and 1.0 feature support.

RabbitMQ 1.0 offers richer flow control, yet **do not assume similarly named APIs in 0-9-1 docs are the same "knob"**. Over-provisioning credit buffers too many deliveries on the client, mirroring excessive prefetch risks.

## 9. Pick One Trial Path Rather Than Swapping the Whole Stack at Once

Before writing new code, choose a **small canary scope**: one 1.0 producer publishing to a test exchange, one 1.0 consumer reading a test queue, or one cross-protocol direction. Never flip all production producers and consumers in one deployment.

### 9.1. Matrix to Record

| Item | Information to Confirm |
|---|---|
| Broker | RabbitMQ version, enabled features, node/cluster, vhost |
| Client | RabbitMQ AMQP Java Client version, JDK, and TLS/SASL |
| Spring | Spring Boot, Spring Framework, Spring AMQP BOM/modules |
| Stack | 0-9-1, RabbitMQ-dedicated 1.0, or generic 1.0 |
| Topology | Exchanges, queues, bindings, routing keys, DLX, and queue types |
| Message | JSON schema, `eventId`, content type, headers, ordering |
| Reliability | Publisher outcomes, consumer settlement, retry/DLQ, outbox/inbox |
| Performance | Goodput, p95/p99, credit/prefetch, memory/queue age |
| Rollback | How to stop canary, prevent duplicate replay, and restore old stack |

A successful connect test **does not prove** routing, schemas, settlement, or business commits are compatible.

## 10. Bean Graph: Separating ConnectionFactory, Template, and Listener Factory

| Role | AMQP 0-9-1 | RabbitMQ AMQP 1.0 |
|---|---|---|
| Connection factory | `org.springframework.amqp.rabbit.connection.ConnectionFactory` | `org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory` |
| Implementation | `CachingConnectionFactory` | `SingleAmqpConnectionFactory` + `Environment` |
| Publisher | `RabbitTemplate` | `RabbitAmqpTemplate` |
| Admin | `RabbitAdmin` | `RabbitAmqpAdmin` |
| Listener container | `SimpleMessageListenerContainer`/`DirectMessageListenerContainer` | `RabbitAmqpListenerContainer` |
| Listener factory | `SimpleRabbitListenerContainerFactory` | `RabbitAmqpListenerContainerFactory` |
| Annotation | `@RabbitListener` | `@RabbitListener` with 1.0 factory |
| Publish results | `CorrelationData`/publisher confirm/return | `CompletableFuture`/outcomes |
| Connection lifetime | AMQP channel/cache semantics | AMQP sessions/links and `Environment` |

Even though certain Spring interfaces, message classes, and annotations are **reused** across modules, the **factory type** actually determines the protocol.

~~~mermaid
flowchart LR
  subgraph L["0-9-1"]
    CF0["CachingConnectionFactory"] --> T0["RabbitTemplate"]
    CF0 --> F0["SimpleRabbitListenerContainerFactory"]
    CF0 --> A0["RabbitAdmin"]
  end
  subgraph N["1.0 RabbitMQ"]
    ENV["AMQP Environment"] --> CF1["SingleAmqpConnectionFactory"]
    CF1 --> T1["RabbitAmqpTemplate"]
    CF1 --> F1["RabbitAmqpListenerContainerFactory"]
    CF1 --> A1["RabbitAmqpAdmin"]
  end
  T0 --> BROKER["RabbitMQ exchange / queue / binding"]
  F0 --> BROKER
  T1 --> BROKER
  F1 --> BROKER
~~~

### 10.1. Risks When Both Modules Share the Classpath

- `spring-rabbit` may be a **transitive dependency** of the 1.0 module for annotation and model reuse; having 0-9-1 classes on the classpath **does not mean** runtime sends over 0-9-1.
- `@RabbitListener` does not infer protocol from queue names. Each listener's factory must match.
- Two `AmqpAdmin` implementations might both try declaring exchanges/queues with differing arguments.
- A shared `MessageConverter` bean may encode JSON differently than expected if untested.
- Having two consumer groups read the same work queue during canary creates **competing consumers**, not broadcast mirroring.
- With two `RabbitTemplate` or Spring abstractions present, never rely on accidental bean names or default injection.

**Testing recommendation:** run the AMQP 1.0 canary in a **separate deployment**. If sharing a JVM is unavoidable, explicitly set bean names, `@Qualifier`, `containerFactory`, and topology ownership, plus an integration test counting consumers.

## 11. AMQP 0-9-1 Example: Identifying Active Wiring

In legacy Spring AMQP:

~~~java
package com.example.protocols.legacy;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Rabbit091Configuration {

    @Bean("rabbit091ConnectionFactory")
    CachingConnectionFactory rabbit091ConnectionFactory() {
        var factory = new CachingConnectionFactory("rabbitmq.internal");
        factory.setPort(5672);
        factory.setVirtualHost("/orders");
        // Supply username/password/TLS from secret store.
        return factory;
    }

    @Bean("rabbit091Template")
    RabbitTemplate rabbit091Template(
            CachingConnectionFactory rabbit091ConnectionFactory) {
        return new RabbitTemplate(rabbit091ConnectionFactory);
    }

    @Bean("rabbit091ListenerFactory")
    SimpleRabbitListenerContainerFactory rabbit091ListenerFactory(
            CachingConnectionFactory rabbit091ConnectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(rabbit091ConnectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(20);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
~~~

This is a **bean-identification** example, not production config (credentials, JSON converter, confirms/returns, retries, and monitoring must be added). When using Spring Boot auto-configuration for 0-9-1, do not redeclare these manually if defaults fit.

Listener explicitly bound to its factory:

~~~java
@RabbitListener(
        queues = "orders.legacy.queue",
        containerFactory = "rabbit091ListenerFactory")
public void onEvent(String text) {
    legacyService.handle(text);
}
~~~

Do not point this listener at the 1.0 canary queue expecting the broker to deliver **every message to both**. When two consumers share a queue, each delivery normally goes to **one** consumer.

## 12. RabbitMQ AMQP 1.0 Example in Spring AMQP 4.x

Spring AMQP 4.x `spring-rabbitmq-client` builds on `com.rabbitmq.client:amqp-client` and provides `RabbitAmqpTemplate`, `RabbitAmqpAdmin`, and `RabbitAmqpListenerContainerFactory`.

### 12.1. Dedicated Beans for Protocol 1.0

~~~java
package com.example.protocols.amqp10;

import com.rabbitmq.client.amqp.Environment;
import org.springframework.amqp.rabbitmq.client.AmqpConnectionFactory;
import org.springframework.amqp.rabbitmq.client.SingleAmqpConnectionFactory;
import org.springframework.amqp.rabbitmq.client.RabbitAmqpAdmin;
import org.springframework.amqp.rabbitmq.client.RabbitAmqpTemplate;
import org.springframework.amqp.rabbitmq.client.config.RabbitAmqpListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Rabbit10Configuration {

    @Bean("rabbit10ConnectionFactory")
    AmqpConnectionFactory rabbit10ConnectionFactory(
            Environment environment) {
        return new SingleAmqpConnectionFactory(environment);
    }

    @Bean("rabbit10Template")
    RabbitAmqpTemplate rabbit10Template(
            AmqpConnectionFactory rabbit10ConnectionFactory) {
        var template = new RabbitAmqpTemplate(rabbit10ConnectionFactory);
        template.setExchange("orders.events.exchange");
        template.setRoutingKey("order.created");
        return template;
    }

    @Bean("rabbit10Admin")
    RabbitAmqpAdmin rabbit10Admin(
            AmqpConnectionFactory rabbit10ConnectionFactory) {
        return new RabbitAmqpAdmin(rabbit10ConnectionFactory);
    }

    @Bean("rabbit10ListenerFactory")
    RabbitAmqpListenerContainerFactory rabbit10ListenerFactory(
            AmqpConnectionFactory rabbit10ConnectionFactory) {
        return new RabbitAmqpListenerContainerFactory(
                rabbit10ConnectionFactory);
    }
}
~~~

**Context:** `Environment` must be provided by Spring Boot 4.x auto-configuration or a dedicated 1.0 bean with valid credentials/TLS/vhost. Do not add these beans alongside Boot's auto-configured ones without a specific reason. As with all major-version-dependent code, compile and test against your BOM-locked stack.

### 12.2. 1.0 Publishers Use Futures, Not `CorrelationData`

~~~java
package com.example.protocols.amqp10;

import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbitmq.client.RabbitAmqpTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class Rabbit10SmokePublisher {

    private final RabbitAmqpTemplate template;

    public Rabbit10SmokePublisher(
            @Qualifier("rabbit10Template") RabbitAmqpTemplate template) {
        this.template = template;
    }

    public void sendText(String value) {
        template.convertAndSend(value)
                .orTimeout(10, TimeUnit.SECONDS)
                .join();
    }
}
~~~

This is a **String smoke test** for publishing. `RabbitAmqpTemplate` defaults to `SimpleMessageConverter` unless configured otherwise; JSON DTOs require dedicated converters and schema tests. Future timeouts represent an **unknown** outcome — never assume the broker definitely did not receive the message.

### 12.3. 1.0 Listeners Can Still Use `@RabbitListener`

~~~java
package com.example.protocols.amqp10;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class Rabbit10SmokeListener {

    @RabbitListener(
            queues = "orders.canary.queue",
            containerFactory = "rabbit10ListenerFactory")
    public void onEvent(String value) {
        // Use an isolated test queue only to verify 1.0.
    }
}
~~~

`containerFactory="rabbit10ListenerFactory"` selects the stack; using the same annotation with a 0-9-1 factory will not switch the listener to 1.0.

### 12.4. Boot 4.x Auto-Configuration vs. Manual Configuration

When using `spring-boot-starter-amqp-rabbitmq` on the matching Boot generation, your app can receive `RabbitAmqpTemplate`/`RabbitAmqpAdmin` and a default listener factory from auto-config. **Pick one model**:

- Use Boot auto-config and customize via supported hooks.
- Or explicitly declare beans, lifecycles, credentials, and ownership yourself.

Do not simply add a custom `RabbitAmqpTemplate` and expect Boot properties to wire into your manual bean automatically. Verify actual runtime beans and context startup.

## 13. Separate Configurations via Deployment/Profile, Not "Enable Both Just in Case"

A safe early-stage layout:

~~~text
orders-consumer-091
  stack       = Spring RabbitMQ AMQP 0-9-1
  property    = spring.rabbitmq.*
  producer    = RabbitTemplate
  listener    = rabbit091ListenerFactory
  queue       = orders.legacy.queue

orders-consumer-10-canary
  stack       = Spring RabbitMQ AMQP 1.0
  property    = spring.amqp.rabbitmq.*
  producer    = RabbitAmqpTemplate
  listener    = rabbit10ListenerFactory
  queue       = orders.canary.queue
~~~

Giving each deployment its own **dependencies and bean graph** is far easier to diagnose than running both inside one JVM during trials.

### 13.1. If Running Both in One JVM Is Unavoidable

Enforce these rules:

1. Each stack has distinctly named connection factories and templates.
2. `@RabbitListener(containerFactory = "...")` always specifies the exact factory.
3. Never let two Admin beans declare the same queue with different arguments.
4. Configure only one owner for `Exchange`/`Queue`/`Binding` beans when sharing topology.
5. Use `@Qualifier` or inject by concrete type rather than relying on variable names.
6. Use `@Profile` or feature flags to control listener startup cleanly.
7. Tag metrics/logs with `protocol=amqp091` or `protocol=amqp10`.
8. Write integration tests checking consumer counts per queue and shutdown/restart behavior.

Even inside one Java process, **never mix** `spring.rabbitmq.listener.simple.prefetch` with a 1.0 listener factory. Each namespace belongs strictly to its stack.

## 14. Inter-Protocol Messaging: RabbitMQ as a Translation Broker

RabbitMQ can accept a message via AMQP 1.0 and deliver it to an AMQP 0-9-1 consumer, or vice versa. The broker performs **property conversion** when needed; when both sender and receiver speak AMQP 1.0, the broker can preserve native 1.0 message formatting depending on queue type.

~~~mermaid
sequenceDiagram
    participant P as AMQP 1.0 Sender
    participant B as RabbitMQ
    participant C as AMQP 0-9-1 Consumer
    participant D as Business DB

    P->>B: Transfer E42, 1.0 properties
    B->>B: Store / protocol conversion
    B->>C: basic.deliver E42
    C->>D: Commit business + inbox(E42)
    C-->>B: basic.ack
~~~

**Cross-protocol delivery does not guarantee every piece of metadata stays intact.** AMQP 0-9-1 basic properties/headers and AMQP 1.0 properties/application-properties/annotations differ. The broker applies conversion rules, and some data types or header fields lack 1:1 mappings.

### 14.1. Bidirectional Message Contract Matrix

| Field | In 0-9-1 | In 1.0 | What to Verify |
|---|---|---|---|
| Message ID | `messageId` | `message-id` | Are UUID/string types and semantics preserved? |
| Correlation | `correlationId` | `correlation-id` | Do producer/consumer parse the same format? |
| Reply destination | `replyTo` | `reply-to` address | Is the address valid on your broker version? |
| Media type | `contentType` | `content-type` | Does `application/json` stay intact? |
| Extended headers | AMQP table | Application properties/annotations | How are types and names converted? |
| Routing context | Exchange/routing key | Target address or `message.to` | Does it reach the intended exchange/queue? |
| Durability | Delivery mode/persistent | Durable header/queue semantics | Are crash-survival guarantees preserved? |
| TTL/expiration | Message properties/policies | TTL fields and broker-specific policies | Were deadlines altered? |
| Dead-letter history | `x-death` headers | Converted broker metadata | Does the DLQ retain enough diagnostic info? |
| Body | Bytes | Body section (data/value/sequence) | Are JSON objects/strings/binaries preserved? |

To avoid over-relying on transport metadata, keep **`eventId`, `eventType`, and `schemaVersion` inside the body envelope** where appropriate. Never treat delivery tags, native message ID representations, or link IDs as the sole event ID.

### 14.2. Both Test Directions Are Mandatory

- `0-9-1 producer → 1.0 consumer`.
- `1.0 producer → 0-9-1 consumer`.

Check **body bytes, content type, JSON shape, IDs, and business commits**. A message settled/ACKed by the broker that the consumer fails to deserialize is still a failure.

## 15. 0-9-1 Publisher Confirms Are Not 1.0 Delivery Outcomes

A 0-9-1 producer can configure:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

`CorrelationData` and publisher callbacks manage confirm ACK/NACK; `mandatory` and returns detect unroutable messages under that model.

In RabbitMQ AMQP 1.0, **the sender receives delivery outcomes/settlement**. With RabbitMQ v2 target addresses, if a message cannot route to any queue due to missing bindings, the broker can settle with **`released`**. `RabbitAmqpTemplate` surfaces outcomes via `CompletableFuture`, while the native client exposes callbacks/status.

**Never** copy `publisher-confirm-type`, `publisher-returns`, and `mandatory` into `spring.amqp.rabbitmq.*` assuming 1.0 behaves identically.

### 15.1. Verification List for 1.0 Publishers

1. Target address or template exchange/routing key is accurate.
2. Exchange exists, bindings match, and vhost/permissions are valid.
3. Future/outcome is handled — never ignore async failures.
4. Unroutable/`released` is distinguished from `accepted`.
5. Messages carry `eventId` backed by a durable outbox.
6. Timeouts/disconnects before outcome are **unknown states**, never assumed unsent.
7. Retries reuse the same ID, and consumers remain idempotent.
8. Dashboards track publisher acceptances, errors, and pending outbox depth.

### 15.2. Prevent Business APIs from Misreading Guarantees

You can hide protocol details behind an application interface:

~~~java
package com.example.messaging.api;

import java.util.concurrent.CompletionStage;

public interface EventPublisher {

    CompletionStage<Void> publish(EventEnvelope event);
}
~~~

The interface is only an **internal contract**. The 0-9-1 implementation must actually await confirms and check returns; the 1.0 implementation must interpret delivery outcomes accurately. Never turn "called send" into "broker confirmed", and never equate "broker accepted" with "consumer DB committed".

## 16. Consumer Settlement, Retry, and DLQ in AMQP 1.0

AMQP 0-9-1 has `basic.ack`/`basic.nack`/`basic.reject`. In AMQP 1.0, messages are **settled** with outcomes. Spring AMQP 4.x's dedicated module provides `RabbitAmqpListenerContainer`; setting `autoSettle=false` enables manual settlement via `AmqpAcknowledgment` or native `Consumer.Context` per contract.

### 16.1. Example 1.0 Listener with Manual Settlement After Commit

~~~java
package com.example.protocols.amqp10;

import org.springframework.amqp.core.AmqpAcknowledgment;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersCanaryListener {

    private final OrdersCanaryService service;

    public OrdersCanaryListener(OrdersCanaryService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.canary.queue",
            containerFactory = "rabbit10ListenerFactory",
            ackMode = "#{T(org.springframework.amqp.core.AcknowledgeMode).MANUAL}")
    public void onEvent(String payload,
            AmqpAcknowledgment acknowledgment) {

        service.applyOnce(payload);
        // Business DB transaction must commit before settling.
        acknowledgment.acknowledge();
    }
}
~~~

`OrdersCanaryService` is an example service you implement. This illustrates **manual settlement** on RabbitMQ AMQP 1.0 per Spring AMQP 4.x APIs. If the service throws, ensure a tested error path and settle/requeue/discard policy exists so deliveries do not get stuck.

### 16.2. Outcome vs. Business Intent Matrix

| Condition | Intent | How to Verify |
|---|---|---|
| Valid event, transaction commits | Accepted/settled | Zero outstanding messages; DB has marker |
| Transient DB error | Retry with backoff | No requeue storm |
| Permanent schema mismatch | Reject/discard to DLQ/quarantine | Failed message retained for triage |
| Event already committed earlier | Skip side effect; settle success | Inbox unique constraint blocks duplicate |
| Connection lost after DB commit before settlement | Tolerate redelivery | Same `eventId` does not apply effect twice |
| Quorum queue needs `modified` outcome | Check broker/queue type support | Do not apply classic/stream assumptions |

Never assume `modified` acts identically across all queue types: RabbitMQ supports modifying message annotations in specific **quorum queue** scenarios, unlike classic queues and streams.

### 16.3. DLX and Retry Topology Still Require Testing

AMQP 1.0 senders/receivers can use existing RabbitMQ queues, DLXs, and bindings, yet **the path from exception to broker outcome** differs from 0-9-1 listeners. Test:

- Do listener exceptions settle/requeue/discard according to policy?
- Do permanent poison messages enter the terminal DLQ?
- Do dead-letter headers/annotations remain useful after cross-protocol conversion?
- Do retry counts/delivery limits match queue type/version?
- Are infinite requeue loops prevented on downstream errors?
- Do DLQ replays preserve `eventId` and idempotency?

**Changing protocols must never silently alter error-handling semantics.**

## 17. Transactions: Avoid Assuming "1.0 Beats 0-9-1 in Every Feature"

The AMQP 1.0 **specification** defines transactional constructs, **yet RabbitMQ's AMQP 1.0 implementation currently does not support transactions** per RabbitMQ 4.x docs. RabbitMQ 0-9-1 supports protocol/broker-scoped transactions, though those do not turn DB and RabbitMQ into a single global transaction.

Therefore:

- Never copy `channelTransacted=true` or 0-9-1 `RabbitTemplate` transaction settings to `RabbitAmqpTemplate` expecting equivalence.
- Never treat AMQP 1.0 as providing transactional exactly-once guarantees.
- Never migrate workloads relying on 0-9-1 transactions onto 1.0 before validating alternatives.
- For DB-originated events, use a **transactional outbox** to close the gap between DB commit and publish.
- For consumers, save the **inbox marker and side effect in the same DB transaction**, then settle/ACK after commit.
- For external non-DB side effects (payments, emails), use idempotency keys, durable state, and reconciliation.

### 17.1. Why Is an Outbox Still Needed?

~~~mermaid
sequenceDiagram
    participant DB as Source Database
    participant P as Outbox relay (1.0)
    participant R as RabbitMQ
    participant C as Consumer (1.0 or 0-9-1)
    participant D as Target Database

    DB->>DB: Commit OrderPaid + outbox(E42)
    P->>R: Publish E42
    R-->>P: Delivery outcome
    R->>C: Deliver E42
    C->>D: Commit effect + inbox(E42)
    C-->>R: Settle/ACK
~~~

A crash can occur between any two steps. Outbox and idempotency **do not turn the whole system into one distributed transaction**, but they preserve state for safe replay and minimize lost or duplicated side effects.

## 18. Topology Management: Who Creates Exchanges, Queues, and Bindings?

On 0-9-1, `RabbitAdmin` typically declares `Exchange`, `Queue`, and `Binding` beans. In the dedicated RabbitMQ 1.0 module, `RabbitAmqpAdmin` implements `AmqpAdmin` using the 1.0 connection's native management API.

### 18.1. Keep One Source of Topology Configuration

Choose one of two approaches:

1. **Infrastructure/IaC provisions** vhosts, permissions, queues, exchanges, bindings, policies, and DLXs.
2. **Application owns declarables**, with one designated Admin, versioned config, and a migration plan.

Never let two Admins declare the same queue with **different types, TTLs, DLXs, or durability**. An existing queue cannot turn from classic into quorum just by redeclaring a bean.

### 18.2. Conditionally Reusable Spring Topology Code

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
DirectExchange ordersExchange() {
    return new DirectExchange("orders.events.exchange", true, false);
}

@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.canary.queue").build();
}

@Bean
Binding ordersBinding() {
    return BindingBuilder.bind(ordersQueue())
            .to(ordersExchange())
            .with("order.created");
}
~~~

`Exchange`/`Queue`/`Binding` beans are **Spring AMQP core abstractions** usable by the corresponding Admin; the **admin implementation** determines which protocol manages the broker. Verify initialization, resource recovery, and `configure` permissions in your chosen stack.

### 18.3. RabbitMQ 1.0 v2 Addresses Require Pre-Existing Queues

Source address `/queues/orders.canary.queue` requires the queue to exist. Never treat "attaching a receiver link" as a promise that the broker will auto-create the queue like some legacy v1 formats. Provision topology explicitly before starting listeners and test the negative path when a queue is missing.
## 19. JSON Converters and Schemas: Spring Abstractions Are Reused Yet the Wire Differs

Spring AMQP's dedicated 1.0 `RabbitAmqpTemplate` can use familiar `org.springframework.amqp.core.Message`, `MessageProperties`, and `MessageConverter` abstractions. Internally, however, the adapter converts to/from native AMQP 1.0 messages. **Never assume 0-9-1 producers and 1.0 consumers map DTOs identically** just because they share Spring's `MessageConverter` interface.

A compatibility plan needs a **Java-classpath-independent** contract:

~~~json
{
  "eventId": "81dfe285-5bcc-4c94-aec5-e11b3ba5cc2c",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-26T02:00:00Z",
  "payload": {
    "orderId": "ORD-1001",
    "currency": "VND",
    "totalMinorUnits": 250000
  }
}
~~~

### 19.1. Contract Tests Must Cover All Four Combinations

| Producer | Consumer | What to Confirm |
|---|---|---|
| 0-9-1 | 0-9-1 | Existing baseline |
| 0-9-1 | 1.0 | New consumer reads historical messages |
| 1.0 | 0-9-1 | New producer remains compatible with legacy consumers |
| 1.0 | 1.0 | Target flow operates cleanly |

Never test only one cross-protocol direction: annotations, properties, and body sections may be mapped differently by the broker in each direction.

### 19.2. `contentType`, Java Class Headers, and Jackson

- Lock `content-type=application/json` in the contract and verify UTF-8 charset.
- Use stable `eventType`/`schemaVersion` rather than letting producer `__TypeId__` FQCNs dictate every consumer type.
- Check whether **already-serialized** JSON Strings get double-encoded as JSON **quoted strings** by a new converter.
- Test Java Time/`Instant`, UUID, `BigDecimal`, enums, and nulls.
- For polymorphic events, restrict subtypes with an allowlist; never open `trustedPackages("*")` indiscriminately.
- Keep `eventId` in the payload for reconciliation when header mapping does not preserve types.
- Include aged retry/DLQ payloads in CI golden samples.

A JSON converter working on a simple DTO does not guarantee every AMQP 0-9-1 header/property maps equivalently in AMQP 1.0.

## 20. Observability: 0-9-1 Dashboards May Not Measure 1.0 Accurately

Layer your metrics:

1. **Application outcomes:** publish accepted/rejected/unknown; business commits/s; handler errors; dedups; event age.
2. **Broker health:** queue ready/unacked, consumer counts, queue/node resource alarms, quorum leader health.
3. **Protocol client:** connections, links, flow credits, settlement latency, recovery attempts, errors.
4. **End-to-end:** source outbox pending, DLQ backlog, reconciliation mismatches, and p95/p99.

### 20.1. Do Not Misread Management UI Charts

Per RabbitMQ 4.x documentation, certain **exchange/queue message-rate charts in the Management UI** designed for AMQP 0-9-1 connections **do not reflect AMQP 1.0 connections the same way**. Migrating can alter familiar charts even while messages flow normally.

**Never** judge a migration from a single Management UI chart. Use Prometheus metrics/broker instrumentation alongside independent business metrics, and verify exact exporter families and `protocol`/`queue` labeling in your version.

### 20.2. Suggested Application Metric Set

| Application-Defined Metric | Purpose |
|---|---|
| `app_amqp_publish_accepted_total` | Total accepted publishes by protocol |
| `app_amqp_publish_released_total` | Distinguish unroutable/`released` on 1.0 |
| `app_amqp_publish_unknown_total` | Timeouts/disconnects before outcome |
| `app_amqp_handler_committed_total` | Real business goodput |
| `app_amqp_handler_failed_total` | Schema/business/downstream error breakdown |
| `app_amqp_event_age_seconds` | End-to-end latency |
| `app_amqp_duplicate_suppressed_total` | Redelivery/replay duplicates blocked |
| `app_outbox_pending_events` | Events lacking a reliable publish outcome |
| `app_amqp_dlq_oldest_age_seconds` | Untriaged failed messages |

The `app_` prefix is a **sample convention**, not auto-generated by Spring Boot. Labels should include `service`, `protocol`, `queue`, `eventType`, and `errorClass` when cardinality stays small and bounded. **Never put UUID `eventId`s, payloads, or exception messages into Prometheus labels.**

### 20.3. Diagnosing Incidents Accurately

| Symptom | What to Distinguish |
|---|---|
| 1.0 connection open yet publishes stall | Flow credits, target address, outcome, queue availability |
| 1.0 future failed/released | Unroutable, authorization, broker rejection, library error |
| 1.0 listener attached yet zero deliveries | Source queue, credit, SAC active state, queue ready |
| 0-9-1 consumer count drops when canary starts | Legacy listener disabled vs. messages taken by competing consumer |
| DLQ grows post-migration | Converter/schema/settlement differs from legacy semantics |
| Queue ready=0 | Not sufficient; outbox may be backing up or publishes unroutable |

If you must roll back due to blind dashboards, treat that as an **observability gap** rather than declaring migration success because clients threw no exceptions.

## 21. Security: SASL, TLS, Vhost, and Permissions

### 21.1. RabbitMQ AMQP 1.0 Requires SASL

In RabbitMQ 4.x, AMQP 1.0 requires **SASL** during connection setup. Auth mechanisms can include username/password, tokens, or TLS certificates depending on broker config and auth plugins.

Verify:

- Does the broker accept the SASL mechanism selected by the client?
- Is TLS enabled with valid certificate/hostname verification?
- Is the virtual host configured properly for the AMQP 1.0 client?
- Does the user hold **write** on exchanges and **read** on queues?
- Does Admin hold topology `configure` permissions, or only runtime producer/consumer rights?
- Can all parties reconnect with rotated secrets rather than relying on existing connections?

With the native AMQP 1.0 client, vhost/connection hostname configuration can differ from 0-9-1's `spring.rabbitmq.virtual-host`. Check exact `AmqpRabbitProperties`/connection customizers for your Boot version; **do not blindly copy 0-9-1 vhost config to 1.0**.

### 21.2. Separating Credentials Does Not Require Duplicate Users Everywhere

You can share a RabbitMQ principal/vhost across protocols if policy permits, yet for canaries consider a **dedicated identity** to:

- Audit AMQP 1.0 clients separately.
- Scope permissions strictly to canary exchanges/queues.
- Revoke the canary without disrupting legacy consumers.
- Identify which stack owns each open connection.
- Prevent a misconfigured admin from deleting or redeclaring production topology.

Regardless of principal, never hardcode credentials or disable TLS hostname verification to "make testing easier".

### 21.3. Same Port Does Not Guarantee Firewall/Proxy Passage

Some TCP load balancers or proxies inspect protocols or enforce idle timeouts. Test:

1. 0-9-1 connections over the current broker path.
2. AMQP 1.0 + SASL over the same endpoint.
3. TLS handshakes and certificate validation.
4. Connecting through the load balancer, not directly to one node.
5. Reconnect/failover after node restarts.
6. Connection churn and identity/truststore rotation.

Keep heartbeat/idle timeouts aligned between client and broker; never assume 0-9-1 `requested-heartbeat` has the exact same name and meaning in the dedicated AMQP 1.0 stack.

## 22. When to Choose AMQP 1.0 vs. Keeping 0-9-1

Decisions must weigh **use-case benefits** against **migration cost**.

| Project Condition | Initial Direction |
|---|---|
| New app on RabbitMQ 4.x needing 1.0 flow control/features | Evaluate AMQP 1.0 first via spike/canary |
| Legacy app using `RabbitTemplate`, complex 0-9-1 advice/retry/transactions | Keep 0-9-1 until parity tests exist |
| Must run across multiple AMQP 1.0 brokers | Evaluate **generic AMQP 1.0**; do not assume RabbitMQ-specific module is portable |
| Relies on existing 0-9-1 transactions | Do not migrate mechanically; RabbitMQ AMQP 1.0 lacks transaction support |
| Needs a plugin/interceptor only supported on 0-9-1 | Keep 0-9-1 or redesign architecture first |
| Needs 1.0 stream filtering/credit behavior | Evaluate on matching queue type/version |
| Near-zero RPO business with heavy external side effects | Prioritize outbox/inbox/reconciliation regardless of protocol |
| Lacks cross-protocol tests, rollback, and metrics | Do not migrate production yet |

**AMQP 1.0 can be a great fit for new apps, which does not make AMQP 0-9-1 "wrong" for running systems.** Migrating is only worthwhile once every critical capability is proven compatible.

### 22.1. Build a Scorecard Instead of Debating "Which Version Is Newer?"

Use project-weighted criteria:

| Criterion | Evaluation Question |
|---|---|
| Feature parity | Are publish/consume, routing, RPC, TTL/DLX, batching, priorities, and plugin hooks sufficient? |
| Reliability | Do unknown outcomes, redelivery, outbox/inbox, and settle/retry meet targets? |
| Performance | How do goodput, p95/p99, and resource usage hold up under real load? |
| Interoperability | Are multi-language brokers/producers/consumers and data conversions accurate? |
| Operations | How do metrics, traces, alarms, DR, and DLQ replays behave? |
| Security | Are SASL/TLS/vhost/permissions and type/header validations secure? |
| Upgrade path | Are Java/Boot/Spring/RabbitMQ versions jointly supported? |
| Rollback | Can we revert to 0-9-1 without losing or duplicating events? |

Require **PASS/FAIL/NOT TESTED** with evidence for each criterion instead of gut feelings.

## 23. Phased Canary and Rollback Plan

A typical migration flow:

### Phase A — Inventory and Boundaries

1. List producers/consumers and actual queues/exchanges/bindings.
2. Record Spring Boot/Spring AMQP/JDK/RabbitMQ versions.
3. Classify workflows relying on `RabbitTemplate` APIs, `Channel`, transactions, or `RabbitAdmin`.
4. Document event schemas/headers/versions, DLQ topology, and routing keys.
5. Define SLAs/SLOs, RPO/RTO, and owners for every flow.

### Phase B — Isolated Spike

1. Stand up a RabbitMQ 4.x test broker configured close to production.
2. Create **isolated** exchanges/queues/bindings for AMQP 1.0.
3. Build a service using the dedicated Spring AMQP 1.0 stack with the right namespace.
4. Smoke-test publish futures/outcomes and listener settlement.
5. Test v2 addresses, SASL/TLS credentials, and topology provisioning.

### Phase C — Compatibility and Failure Injection

1. Test both cross-protocol directions.
2. Verify JSON schemas, metadata, event IDs, and `reply-to` if using RPC.
3. Inject missing bindings, auth failures, consumer crashes, and lost outcomes.
4. Test retries/DLQs and poison messages.
5. Measure publish acceptances, consumer commits, and tail latency.
6. Prove outbox/idempotency holds under duplicates and replays.

### Phase D — Controlled Real-Traffic Canary

1. Select a small, reconcilable subset of events/tenants.
2. Never let two consumers compete on one queue unintentionally.
3. Compare AMQP 1.0 metrics against the 0-9-1 baseline.
4. Monitor feature flags, queue age, resource alarms, and confirms/settlement.
5. Run long enough to cover reconnects, rolling deploys, and error payloads.
6. Make a go/no-go decision against quantitative thresholds.

### Phase E — Expansion and Rollback

1. Ramp traffic in defined increments.
2. Keep the ability to stop the canary and revert producers/consumers to the legacy path.
3. On rollback, **never delete** queues/metadata holding unprocessed messages.
4. Reconcile outbox and inbox by `eventId`, resolving events with missing outcomes.
5. Replay boundedly when gaps exist, keeping original `eventId`s.
6. Retire the legacy path only after retention/compatibility windows expire with owner sign-off.

**Never roll back by purging queues or regenerating `eventId`s en masse.** Protect the message stream before flipping routes, and verify zero lost/duplicated business side effects.

## 24. Sixteen Verification Scenarios Before Deciding to Migrate

All fault-injection tests must run on **isolated staging vhosts/queues** using synthetic events under control. Record source/target versions, protocol, message IDs, publish outcomes, settlement, DLQ state, and business commits.

### A. Protocol Handshake Check

1. Stand up RabbitMQ 4.x with native AMQP 0-9-1 and 1.0.
2. Send a test event with a 0-9-1 client and verify the connection.
3. Open a new connection with an AMQP 1.0 client to the same host/port.
4. Verify the broker recognizes the right protocol and SASL.
5. Compare connection logs and node health across both.

**Expected:** sharing a port does not make clients/`ConnectionFactory` beans interchangeable.

### B. Wrong YAML Namespace

1. Run a `spring-rabbitmq-client` canary on the right version.
2. Intentionally configure only `spring.rabbitmq.*`, omitting `spring.amqp.rabbitmq.*`.
3. Observe the client missing connection settings or falling back to defaults.
4. Fix the namespace and verify the target broker/vhost is selected.

**Expected:** never "borrow" 0-9-1 properties for 1.0 beans.

### C. Wrong Listener Factory Bean

1. Run a test app containing both listener factories.
2. Leave `containerFactory` unset on one `@RabbitListener`.
3. Inspect which default factory is actually picked.
4. Explicitly set the 1.0 factory for the canary and the 0-9-1 factory for legacy.
5. Verify consumer counts via broker instrumentation.

**Expected:** identical annotations do not select stacks automatically by queue name.

### D. Canary Competing with Legacy Consumer

1. Attach two cross-protocol listeners to **the same test work queue**.
2. Send 20 distinct event IDs.
3. Record which consumer receives each event.
4. Observe competing-consumer behavior rather than both receiving copies.
5. Move the canary to its own queue and binding and re-test.

**Expected:** never share one queue as a "shadow traffic mirror".

### E. v2 vs. Legacy v1 Addresses

1. Test an AMQP 1.0 publisher with `/exchanges/demo.direct/key`.
2. Try a v1-style address `/exchange/demo.direct/key` in a test environment.
3. Record behavior per deprecation policy/version.
4. Standardize on v2 and explicit targets.
5. Verify DLQ/unroutable handling for invalid addresses.

**Expected:** never build new apps depending on deprecated v1 addresses.

### F. Routing Key Containing a Slash

1. Create a binding with routing key `orders/created`.
2. Publish to the wrong address `/exchanges/demo.direct/orders/created`.
3. Compare against the right address `/exchanges/demo.direct/orders%2Fcreated`.
4. Verify broker routing and event IDs.
5. Add a percent-encoding regression test.

**Expected:** encode components; never concatenate strings containing raw `/` arbitrarily.

### G. 0-9-1 Producer → 1.0 Consumer

1. Legacy producer sends a JSON body with `messageId` and headers.
2. 1.0 canary consumer reads from the test queue.
3. Compare bytes, content type, `eventId`, `correlationId`, and `schemaVersion`.
4. Commit an inbox marker with `eventId`.
5. ACK/settle cleanly without duplicates.

**Expected:** verify legacy → new inter-protocol conversion.

### H. 1.0 Producer → 0-9-1 Consumer

1. 1.0 publisher sends JSON matching the contract.
2. Legacy 0-9-1 consumer reads the test queue.
3. Compare body shape, Jackson DTOs, basic properties, and headers.
4. Verify `@RabbitListener` handler commit and ACK.
5. Add the test to CI before expanding canary traffic.

**Expected:** bidirectional compatibility proven directly, not inferred from G.

### I. Publishing to an Unbound Exchange

1. Create a test exchange with no binding to any target queue.
2. Publish via 0-9-1 with mandatory/returns.
3. Publish via 1.0 with a v2 target address.
4. Compare 0-9-1 publisher confirm/return **against** 1.0 outcome (e.g., `released` per RabbitMQ semantics).
5. Ensure the outbox never marks unroutable as success.

**Expected:** routing failures are handled properly in each protocol stack.

### J. Outcome Lost Before Producer Receives It

1. Record event E42 in the transactional outbox.
2. Have the 1.0 producer send, then simulate a disconnect before completion.
3. Do not assume whether the broker received it or not.
4. Retry with the same `eventId` from the outbox.
5. Verify the idempotent consumer does not apply side effects twice.

**Expected:** switching protocols does not yield exactly-once publishing or business effects.

### K. Consumer DB Commits Before Settlement

1. 1.0 consumer receives E43 and commits business DB + inbox.
2. Simulate connection loss before settlement.
3. Recover consumer and allow redelivery.
4. Verify the unique constraint blocks a second execution.
5. Verify the message settles/ACKs cleanly after duplicate detection.

**Expected:** idempotency holds when replacing 0-9-1 ACK with 1.0 settlement.

### L. Poison Messages and Terminal DLQ

1. Send a schema-invalid payload to the canary queue.
2. Check the container error handler/settlement behavior.
3. Verify reject/discard per configured policy.
4. Verify the terminal DLQ receives the message with diagnostic metadata.
5. Replay selectively after fixing, keeping `eventId`.

**Expected:** no requeue storms or silent drops.

### M. Non-Equivalent Transaction Features

1. List a legacy use case relying on `channelTransacted` or RabbitMQ transactions.
2. Verify RabbitMQ AMQP 1.0 does not support protocol transactions in the tested version.
3. Design an outbox/inbox alternative or keep that use case on 0-9-1.
4. Inject a crash between DB commit and broker publish.
5. Evaluate RPO/RTO and unknown outcomes.

**Expected:** never migrate a business requirement without a replacement strategy.

### N. Flow Credit, Prefetch, and Throughput

1. Hold input rate and pod counts constant.
2. Benchmark the 0-9-1 consumer with known prefetch.
3. Benchmark the 1.0 consumer with library-supported link credit/settings.
4. Compare business commits/s, p95/p99, unacked/outstanding, memory, and queue age.
5. Apply backpressure when DB/APIs saturate.

**Expected:** do not treat prefetch and credit as identical copy-paste parameters.

### O. Reconnect, Failover, and Single Active Consumer

1. Use a canary quorum queue matching test config.
2. Run a 1.0 consumer while monitoring links/active state.
3. Simulate node failover or active-consumer handoff.
4. Observe recovery and redelivery.
5. Verify ordering and business idempotency.

**Expected:** verify recovery on locked client/server versions rather than relying on generic AMQP 1.0 descriptions.

### P. Rollback When Canary Holds Unprocessed Data

1. Let the canary receive/publish a batch of events with `eventId`s.
2. Inject a conversion/settlement error rate.
3. Stop **only the canary** without purging queues.
4. Identify unaccepted/unsettled events and reconcile with inbox/outbox.
5. Revert routes to legacy per runbook and replay with rate limiting.
6. Verify zero lost or duplicated business side effects.

**Expected:** rollback verified at the data level, not only deployment status.

## 25. Diagnostic Runbook and Pitfalls to Avoid

### 25.1. When the Application Cannot Connect

Check in order:

1. **Which stack?** 0-9-1 or 1.0? Which module and concrete factory are injected?
2. **Does the broker support it?** Native 1.0 RabbitMQ version or legacy plugin?
3. **Connection path:** TCP/TLS, proxies, protocol negotiation, SASL credentials.
4. **Vhost/permissions:** exchange `write`, queue `read`, declarable `configure`.
5. **Property namespace:** `spring.rabbitmq.*` or `spring.amqp.rabbitmq.*`?
6. **Environment/connection bean:** does the 1.0 native `Environment` hold valid connection settings?
7. **Logs:** never log secrets; record protocol, cluster, vhost, and exception category.

"Connection refused" is TCP-level, whereas "protocol header rejected" or SASL auth failures live at higher layers. Never try fixing them by tweaking `prefetch` or `RabbitTemplate` confirm types.

### 25.2. When Connected Yet No Messages Flow

1. Check v2 target/source addresses and percent-encoding.
2. Check exchanges/queues/bindings/permissions.
3. Inspect publish Futures/outcomes, not just method invocations.
4. Inspect consumer credit/active state and consumer counts.
5. Check cross-protocol body/metadata conversion.
6. Inspect DLQs and error handlers; messages may be rejected pre-handler.
7. Inspect outbox pending/oldest age to spot unpublished events.
8. Verify business DB commits rather than message counts alone.

### 25.3. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking AMQP 1.0 is a wire-upgrade of 0-9-1 | Wrong client/factory used | Pick stack by protocol; test handshake |
| Same port 5672 means same config | Beans miss properties | Separate namespaces and classes |
| Copying `spring.rabbitmq.listener.simple.prefetch` to 1.0 | Does not throttle credit as expected | Use 1.0 APIs/factories |
| Assuming `spring-boot-starter-amqp` is always 0-9-1 | Confusion between Boot 3.x and 4.x | Lock Boot version and exact starter |
| Treating `spring-rabbitmq-client` as broker-agnostic | Fails on other AMQP 1.0 brokers | Pick generic module when portability is needed |
| Seeing `spring-rabbit` transitively and assuming 0-9-1 runs | Misreads runtime behavior | Inspect concrete Template/Factory/connections |
| Seeing `@RabbitListener` and assuming same protocol | Listener binds wrong factory | Declare factories explicitly |
| Using legacy v1 `/exchange/...` addresses | Deprecated/unsupported | Use v2 `/exchanges/...` |
| Forgetting percent-encoding | Routing keys with slashes misparsed | Encode per RFC 3986 |
| Mapping confirm ACK 1:1 to `accepted` | Misses unroutable/other outcomes | Test `released`/`rejected`/unknown outcomes |
| Assuming RabbitMQ supports AMQP 1.0 transactions | Broken feature parity | Check limits; use outbox/inbox |
| Two consumers sharing one queue to "shadow" | Loses comparison copy | Use separate queues and bindings |
| Overlooking JSON type conversion | Handler fails before business logic | Golden payloads; bidirectional schema tests |
| Ignoring DLQ during migration | Poison messages drop or loop | Test settlement/DLX/terminal DLQ |
| Measuring only UI publish rates | Misses 1.0 traffic or business errors | App metrics, queue metrics, traces/commits |
| Rolling back via purge or new IDs | Data loss or duplicate effects | Outbox/inbox and reconciliation |

### 25.4. Migration Halt Criteria

Stop the canary if any of these occur:

- Cannot verify broker acceptance and business commit for messages.
- Unroutable or unknown outcomes are not captured with a replay source.
- DLQ accumulates valid messages rejected due to schema mismatches.
- Error/timeout p95/p99 exceeds agreed thresholds.
- A critical feature (transactions, plugin hooks, stream behavior) lacks parity.
- Listeners bind to the wrong factory or unintended queues.
- Metrics cannot distinguish broker failures from client failures.
- Rollback cannot preserve `eventId`s and avoid duplicate side effects.

## 26. Checklist and Conclusion

### Pre-Production Checklist

- [ ] Locked compatible RabbitMQ/JDK/Spring Boot/Spring AMQP/Java client versions.
- [ ] Verified native AMQP 1.0 on broker version plus SASL/TLS requirements.
- [ ] Selected **one** path: RabbitMQ-specific 1.0, generic 1.0, or stay on 0-9-1.
- [ ] Dependencies/starters match the **exact Spring Boot major version**.
- [ ] `spring.rabbitmq.*` and `spring.amqp.rabbitmq.*` are never mixed.
- [ ] Connection factories, templates, admins, and listener factories isolated by protocol.
- [ ] No canary listener accidentally competing on production work queues.
- [ ] Exchanges/queues/bindings/permissions provisioned by the designated owner.
- [ ] v2 addresses and percent-encoding covered by integration tests.
- [ ] Cross-protocol message conversion tested in both directions.
- [ ] JSON content type, `eventId`, `schemaVersion`, and type headers governed by contract.
- [ ] Publisher `accepted`/`released`/`rejected`/unknown outcomes handled via real APIs.
- [ ] Settlement occurs after business commit; idempotency guards redeliveries.
- [ ] Bounded retries and DLX/terminal DLQ verified end-to-end.
- [ ] 0-9-1 transaction/plugin hook features have compatible replacements or stay on 0-9-1.
- [ ] Flow credit/concurrency and downstream capacity benchmarked.
- [ ] 1.0 metrics do not depend solely on 0-9-1 Management UI charts.
- [ ] Canary, rollback, and `eventId` reconciliation approved by owners.
- [ ] Rehearsed lost outcomes, consumer crashes, poison messages, failover, and rollback.

### Official Documentation for Version Cross-Checking

- [RabbitMQ — AMQP 1.0](https://www.rabbitmq.com/docs/amqp)
- [RabbitMQ — Protocols](https://www.rabbitmq.com/docs/protocols)
- [RabbitMQ — Inter-Protocol Property Conversion](https://www.rabbitmq.com/docs/conversions)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues and Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — RabbitMQ AMQP 1.0 Support](https://docs.spring.io/spring-amqp/reference/rabbitmq-amqp-client.html)
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ AMQP 1.0 Java Client](https://rabbitmq.github.io/rabbitmq-amqp-java-client/stable/htmlsingle/)

### Summary

**AMQP 1.0 and AMQP 0-9-1 are not interchangeable via a one-line configuration edit.** RabbitMQ 4.x can serve both, and Spring AMQP 4.x provides a dedicated RabbitMQ 1.0 module, yet **`ConnectionFactory`, templates, listener containers, property namespaces, flow control, publisher outcomes, and settlement** must be understood accurately per stack. Cross-protocol messaging is a useful RabbitMQ capability, but property mappings, JSON schemas, and routing/transaction semantics must be tested along real data paths.

The safe strategy is **lock compatibility matrix → isolate canary → test both cross-protocol directions → measure outcomes and business commits → verify retry/DLQ/idempotency → validate performance/ops → roll out with rollback**.

In **SPRING_AMQP**, the key question is not "How much newer is AMQP 1.0?", but **"Have we verified the exact module, protocol, and data contract while proving events still publish, process, and recover reliably under failure?"**




