# `spring-amqp-client` for Generic AMQP 1.0 Starting in Spring AMQP 4.1

**Chapter:** Versions and Libraries

**Scope:** Spring AMQP 4.1 and later; focused on the `org.springframework.amqp:spring-amqp-client` module for **generic AMQP 1.0**.

When learning Spring AMQP, we usually start with RabbitMQ and the concepts of `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. Starting in **Spring AMQP 4.1**, the project added `spring-amqp-client`, letting you use familiar Spring constructs to send and receive messages over **the AMQP 1.0 protocol** with brokers or services supporting that protocol.

The goal of this new module is **AMQP 1.0 integration independent of RabbitMQ alone**. It does not replace `spring-rabbit`, does not automatically switch `RabbitTemplate` to AMQP 1.0, and does not guarantee that every AMQP 1.0 broker shares the same exchange, queue, binding model, or retry/dead-letter behavior.

After this lesson, you will be able to select the right library for your protocol, configure `AmqpConnectionFactory`/`AmqpClient`, send and receive with `@AmqpListener`, understand target addresses, and evaluate operational requirements before rolling out to production.

## 1. Why Does a Generic AMQP 1.0 Module Exist?

### 1.1. AMQP 0.9.1 and AMQP 1.0 Are Two Different Protocols

The names look similar, yet **AMQP 0.9.1 and AMQP 1.0 are not backward-compatible updates of the same wire protocol**.

| Criterion | Traditional AMQP 0.9.1 with RabbitMQ | AMQP 1.0 |
| --- | --- | --- |
| Communication model | Protocol 0.9.1 exchange, queue, binding, publish, and consume operations | Connections, sessions, sender/receiver links, transfers, and settlements per AMQP 1.0 |
| Send and receive addressing | APIs typically separate exchange and routing key / queue name | Links or messages carry an **address**; address semantics are broker-defined |
| Common Spring libraries | `spring-rabbit`, `RabbitTemplate`, `@RabbitListener` | `spring-amqp-client`, `AmqpClient`, `@AmqpListener` |
| Target brokers | RabbitMQ over protocol 0.9.1 | RabbitMQ and other systems supporting AMQP 1.0 |
| Interoperability requirement | Client must speak the protocol version supported by the broker | Both sides must support AMQP 1.0 and agree on address/feature mappings |

RabbitMQ **natively supports AMQP 1.0 starting in RabbitMQ 4.0** and can accept both protocols on the default AMQP port, but the client must still negotiate the proper protocol. Nor does that imply every AMQP 1.0 broker implements exchanges, queues, or routing keys the way RabbitMQ does.

### 1.2. Three Easily Confused Library Branches

| Module | Intended Use | Underlying Client | Representative Spring APIs |
| --- | --- | --- | --- |
| `spring-rabbit` | RabbitMQ with AMQP 0.9.1 | RabbitMQ Java client (`com.rabbitmq:amqp-client`) | `RabbitTemplate`, `RabbitAdmin`, `@RabbitListener` |
| `spring-rabbitmq-client` (from Spring AMQP 4.0) | **RabbitMQ-specific** AMQP 1.0 | RabbitMQ AMQP 1.0 Java client | `RabbitAmqpTemplate`, `RabbitAmqpAdmin`, and RabbitMQ listener infrastructure |
| **`spring-amqp-client` (from Spring AMQP 4.1)** | **Generic** AMQP 1.0 across multiple brokers | Apache Qpid **ProtonJ2 Client** | `AmqpClient`, `AmqpConnectionFactory`, `@AmqpListener` |

**Key point:** `spring-amqp-client` and `spring-rabbitmq-client` both speak AMQP 1.0, yet **they are not two names for the same library**. Choose the generic library when you need to support multiple AMQP 1.0 environments. If you exclusively target RabbitMQ and depend heavily on RabbitMQ-specific management/topology features, evaluate the RabbitMQ-specific library.

Diagram of where the libraries sit:

```mermaid
flowchart TB
    APP[Spring Application]
    APP --> R[Spring Rabbit: spring-rabbit]
    APP --> G[Generic AMQP: spring-amqp-client]
    APP --> S[RabbitMQ AMQP 1.0: spring-rabbitmq-client]
    R --> P09[AMQP 0.9.1]
    G --> PROTON[Qpid ProtonJ2]
    S --> RMQCLIENT[RabbitMQ AMQP 1.0 Java Client]
    PROTON --> P10[AMQP 1.0]
    RMQCLIENT --> P10
    P09 --> MQ[RabbitMQ]
    P10 --> MQ
    P10 --> OTHER[Other AMQP 1.0-capable brokers / services]
```

The diagram shows the **AMQP 1.0 protocol boundary** shared across brokers, while broker-specific features must still be verified individually.

## 2. Versions, Dependencies, and Compatibility Scope

### 2.1. Version Milestones to Remember

- **Spring AMQP 4.0:** introduced `spring-rabbitmq-client` for AMQP 1.0 on RabbitMQ.
- **Spring AMQP 4.1:** introduced **`spring-amqp-client`** built on ProtonJ2 for generic AMQP 1.0; added `AmqpClient`, listener containers, and `@AmqpListener`.
- **Spring AMQP 4.1.x:** part of the branch based on **Spring Framework 7**; inspect your dependency tree before pairing with an existing Spring Boot/Spring Framework project.
- **Spring AMQP releases newer than 4.1:** may evolve APIs or add improvements; in real projects, consult the documentation for the exact version pinned by your application.

Maven dependency example for the **4.1 branch**, using illustrative version `4.1.3`:

```xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-amqp-client</artifactId>
    <version>4.1.3</version>
</dependency>
```

Gradle equivalent:

```groovy
dependencies {
    implementation 'org.springframework.amqp:spring-amqp-client:4.1.3'
}
```

If the application uses a **Spring Boot BOM or dependency management**, let the BOM manage the version when listed and verify which Spring AMQP line is resolved. Never force `spring-amqp-client:4.1.x` onto a Spring Framework 6 / Spring Boot 3 ecosystem if the underlying dependencies are incompatible.

> **Note on Spring Boot starters:** Starter names and their meanings depend on the Boot version. In **Spring Boot 4.1** documentation, `spring-boot-starter-amqp` describes traditional RabbitMQ (`RabbitTemplate`). In **Spring Boot 4.2** documentation, `spring-boot-starter-amqp` describes **generic AMQP 1.0**, whereas `spring-boot-starter-rabbitmq` targets AMQP 0.9.1 and `spring-boot-starter-amqp-rabbitmq` targets RabbitMQ-specific AMQP 1.0. Therefore, **never guess the protocol solely from the starter name**; open the documentation for the exact Boot version you run and inspect the dependency tree.

### 2.2. What Is Needed to Run the Examples?

A minimal application needs:

1. **JDK and Spring Framework versions compatible** with the Spring AMQP 4.1 branch; verify version requirements from the release docs.
2. The `spring-amqp-client` dependency and its ProtonJ2 transitive dependencies resolved by your build tool.
3. A running AMQP 1.0 broker and an account authorized to send/receive.
4. **An existing, valid address** per the broker's conventions; on RabbitMQ, the corresponding queue or exchange/binding must be provisioned.
5. Environment-appropriate endpoint, authentication, TLS, and reconnection settings.

You can use RabbitMQ 4.x for practice without discarding prior lessons on exchanges, queues, and bindings. However, **topology declaration** belongs to the broker and/or administrative tooling: do not assume adding a `Queue` bean to a generic AMQP app will auto-create queues the way `spring-rabbit`'s `RabbitAdmin` does.

## 3. Core Components of `spring-amqp-client`

`spring-amqp-client` wraps AMQP 1.0 concepts in APIs familiar to Spring developers:

| Component | Role | Things to Note |
| --- | --- | --- |
| `org.apache.qpid.protonj2.client.Client` | Underlying Qpid ProtonJ2 client | Can be used directly; when using `SingleAmqpConnectionFactory`, you do not have to define a client bean manually |
| `AmqpConnectionFactory` | Abstraction creating/managing AMQP 1.0 connections | Distinct from `org.springframework.amqp.rabbit.connection.ConnectionFactory` for RabbitMQ 0.9.1 |
| `SingleAmqpConnectionFactory` | Implementation sharing one ProtonJ connection across producers/consumers | Multiple links share one connection; supports host, port, user, and connection options |
| `AmqpClient` | Fluent API to send and receive on an AMQP address | Operations return `CompletableFuture` and support message converters |
| `AmqpMessageListenerContainer` | Manages receivers and message-processing lifecycle | Controls consumer count, credits, receive timeout, and receiver recovery |
| `@EnableAmqp` | Registers listener annotation infrastructure | Used when configuring Spring beans manually without relying on auto-configuration |
| `@AmqpListener` | Listens for messages on one or more AMQP addresses | Not `spring-rabbit`'s `@RabbitListener` |
| `MethodAmqpMessageListenerContainerFactory` | Creates containers for POJO listener methods | Configures converters, concurrency, auto-accept, and error handlers |

Message lifecycle example:

```mermaid
sequenceDiagram
    participant P as Producer
    participant C as AmqpClient
    participant B as AMQP 1.0 Broker
    participant L as @AmqpListener
    P->>C: to(address).body(payload).send()
    C->>B: AMQP 1.0 transfer
    B-->>C: Delivery outcome / settlement
    C-->>P: Complete CompletableFuture
    B->>L: Delivery over receiver link
    L->>L: Execute business logic
    L-->>B: Accept / reject / release per configuration
```

**Broker acceptance of a send is distinct from consumer processing completion.** The `CompletableFuture<Boolean>` returned by `send()` reports the send operation outcome per the client contract; it is not confirmation that downstream business work finished.

## 4. Configuring with Spring Java Configuration

This section shows **Spring AMQP 4.1 with manual configuration** to make clear which beans the new module requires. In Spring Boot with matching auto-configuration, many of these beans are created automatically.

### 4.1. Connection Factory and `AmqpClient`

```java
@Configuration(proxyBeanMethods = false)
@EnableAmqp
class GenericAmqp10Config {

    @Bean
    AmqpConnectionFactory amqpConnectionFactory() {
        // Connects to localhost:5672 by default.
        // In real deployments, configure host, port, user, and TLS.
        return new SingleAmqpConnectionFactory();
    }

    @Bean
    AmqpClient amqpClient(AmqpConnectionFactory factory) {
        return AmqpClient.builder(factory)
                .defaultToAddress("/queues/orders.mail")
                .build();
    }

    @Bean(name = AmqpDefaultConfiguration
            .DEFAULT_AMQP_LISTENER_CONTAINER_FACTORY_BEAN_NAME)
    MethodAmqpMessageListenerContainerFactory amqpListenerContainerFactory(
            AmqpConnectionFactory factory) {
        return new MethodAmqpMessageListenerContainerFactory(factory);
    }
}
```

The types in this example belong to `org.springframework.amqp.client`, `org.springframework.amqp.client.config`, and related annotations; Spring configuration uses `@Configuration`/`@Bean`. On the 4.1 branch, `SingleAmqpConnectionFactory` defaults to `localhost:5672` and offers reconnection options. In real environments, explicitly specify broker endpoints, authentication/TLS, timeouts, and recovery limits.

The `MethodAmqpMessageListenerContainerFactory` bean is named with `AmqpDefaultConfiguration`'s constant so `@AmqpListener` can locate the default factory without specifying `containerFactory`. `@EnableAmqp` registers the components that scan and create listener endpoints.

To convert Java objects to and from JSON, pass `JacksonJsonMessageConverter` to `AmqpClient.builder(...).messageConverter(...)` and configure the matching converter on the listener factory. Without a custom converter, `AmqpClient` uses `SimpleMessageConverter`. Do not assume both sides automatically understand the same complex Java type.

### 4.2. Sending Messages to an Address

```java
@Service
class OrderEventPublisher {
    private final AmqpClient client;

    OrderEventPublisher(AmqpClient client) {
        this.client = client;
    }

    CompletableFuture<Boolean> publishOrderCreated(String orderId) {
        return client.to("/queues/orders.mail")
                .body(orderId)
                .messageId("order-created-" + orderId)
                .header("event-type", "order.created")
                .send();
    }
}
```

This example sends a simple message to RabbitMQ AMQP 1.0 address `/queues/orders.mail`. That queue **must exist before sending**. Different brokers use different address conventions; you cannot copy `/queues/...` verbatim to every AMQP 1.0 service.

The producer must observe the future:

```java
publisher.publishOrderCreated("ORD-1024")
        .whenComplete((accepted, error) -> {
            if (error != null) {
                // Log, classify the error, and plan a safe retry.
            } else if (!Boolean.TRUE.equals(accepted)) {
                // Send result has not been confirmed as successful.
            } else {
                // Send operation confirmed per client contract.
                // Does not mean the email has been sent.
            }
        });
```

Never call `send()` and ignore the future in workflows that must verify broker acceptance. Conversely, do not blindly call `join()` on an HTTP request thread when the goal is asynchronous processing; design explicit responses and error handling instead.

### 4.3. Receiving Messages with `@AmqpListener`

```java
@Component
class OrderMailConsumer {

    @AmqpListener(addresses = "/queues/orders.mail")
    void onOrderCreated(String orderId) {
        // Record eventId/orderId to prevent duplicate processing.
        // Then perform the email-sending task.
        System.out.println("Send order email for " + orderId);
    }
}
```

**Differences to remember:**

- `@AmqpListener(addresses = "...")` uses AMQP **addresses**; `@RabbitListener(queues = "...")` targets RabbitMQ queues using the 0.9.1 listener infrastructure.
- `@AmqpListener` is managed by `spring-amqp-client` infrastructure, not `RabbitListenerEndpointRegistry`.
- By default, receiver links use **credits** to bound in-flight deliveries pushed to a consumer. Concurrency, initial credits, and timeouts must be tuned to real processing capacity.
- Listeners need rules for retries, permanent failures, and idempotency; settling a message as complete should not happen before business side effects if doing so could lose work.

### 4.4. Active Receiving Without a Continuous Listener

`AmqpClient` also provides a fluent API for on-demand receiving:

```java
CompletableFuture<String> receiveFuture =
        amqpClient.from("/queues/orders.mail").receiveAndConvert();
```

`receiveAndConvert()` uses a `MessageConverter`. When converting to a concrete model type rather than `Object`, Spring's documentation requires a `SmartMessageConverter`-capable converter such as `JacksonJsonMessageConverter`. When a consumer needs to listen continuously for incoming work, `@AmqpListener`/listener containers are usually preferable to writing your own polling loop.

## 5. AMQP 1.0 Addresses and RabbitMQ Exchanges/Queues/Bindings

This section connects `spring-amqp-client` to the RabbitMQ concepts you already learned.

In **RabbitMQ 4.x**, **v2** addresses are recommended for AMQP 1.0:

| Purpose | RabbitMQ AMQP 1.0 Address v2 | Meaning |
| --- | --- | --- |
| Send directly to an existing queue | `/queues/orders.mail` | Broker routes to the queue via the default exchange |
| Send to an exchange with a routing key | `/exchanges/orders.events/order.created` | Publishes to exchange `orders.events` with routing key `order.created` |
| Send to an exchange with an empty routing key | `/exchanges/orders.broadcast` | Suitable when the exchange ignores routing keys, such as fanout |
| Consumer receives from a queue | `/queues/orders.mail` | Receiver link consumes from an existing queue |

Sender example:

```java
amqpClient.to("/exchanges/orders.events/order.created")
          .body("ORD-1024")
          .send();
```

For the message to reach `orders.mail`, a matching binding must exist, for example:

```text
AMQP 1.0 sender link
    address = /exchanges/orders.events/order.created
                         |
                         v
            exchange orders.events
                         |
            binding: order.created
                         |
                         v
                 queue orders.mail
                         |
                         v
AMQP 1.0 receiver link
    address = /queues/orders.mail
```

The **exchange → binding → queue** model still lives on RabbitMQ; `spring-amqp-client` interacts using AMQP 1.0 addresses instead of dedicated exchange/routing-key parameters like `RabbitTemplate`.

**Important constraints:**

- `/queues/...` and `/exchanges/...` are **RabbitMQ conventions**, not universal addressing rules enforced by all AMQP 1.0 brokers.
- RabbitMQ's v2 receive address is `/queues/:queue`; the queue must already exist. An exchange cannot directly substitute for a queue receive address.
- If a queue name, exchange name, or routing key contains special characters like `/`, **percent-encode per RFC 3986** when building the address. For instance, routing key `region/sg` becomes `region%2Fsg` in the path.
- Older v1 addresses such as `/amq/queue/...` or `/exchange/...` are deprecated by RabbitMQ; prefer v2.
- The broker can return an unrouted/unaccepted delivery outcome when the address or binding is wrong. Applications must inspect send results and monitor routing failures.

## 6. Integrating via Spring Boot: Check the Exact Version

When using **Spring Boot 4.2** and the generic AMQP 1.0 starter (`spring-boot-starter-amqp` in 4.2 docs), Spring Boot auto-configures `AmqpConnectionFactory`, `AmqpClient`, and `@AmqpListener` infrastructure from configuration. Example:

```yaml
spring:
  amqp:
    host: localhost
    port: 5672
    username: guest
    password: guest
    client:
      default-to-address: /queues/orders.mail
      completion-timeout: 2s
```

Here `spring.amqp.*` targets **generic AMQP 1.0** in Boot 4.2 documentation. For RabbitMQ AMQP 0.9.1 with `RabbitTemplate`, the familiar namespace is `spring.rabbitmq.*`. The two namespaces belong to different infrastructures.

```java
@Component
class GenericAmqpMailHandler {
    private final AmqpClient client;

    GenericAmqpMailHandler(AmqpClient client) {
        this.client = client;
    }

    void publish(String payload) {
        client.to("/queues/orders.mail").body(payload).send();
    }

    @AmqpListener(addresses = "/queues/orders.mail")
    void consume(String payload) {
        System.out.println("Received: " + payload);
    }
}
```

The `publish()` example here illustrates the concise API; production code must inspect the future and handle send failures. **Do not apply this configuration block to Boot 4.1 without verifying auto-configuration:** Boot 4.1 documentation describes `spring-boot-starter-amqp` for classic RabbitMQ, differing from Boot 4.2.

To prevent version-drift bugs, always check three things together: **the Spring Boot version**, **the resolved Spring AMQP version**, and **the actual starter/auto-configuration contents**. If you use a starter and also define factories manually, avoid accidentally instantiating two separate listener infrastructures.

## 7. Reliable Delivery: What Is Similar to and Different from `RabbitTemplate`?

AMQP 1.0 defines **delivery outcomes and settlement**. In generic Spring AMQP, developers still decide when work is considered successful, failed, or needing redelivery.

### 7.1. Confirmation Milestones Are Not Equivalent

1. `AmqpClient.send()` returns a `CompletableFuture<Boolean>` reflecting the send operation result.
2. The broker processes the transfer, routes the message to its destination if the address/topology is valid, and returns a protocol delivery outcome.
3. The consumer receives the delivery and executes business logic.
4. The receiver **settles** the delivery with an appropriate outcome (e.g., accept/reject/release), or the container does so according to auto-accept configuration.
5. Database transactions, email sending, and broker settlement are separate actions; if a consumer crashes between them, a message can be redelivered or side effects may have happened unrecorded.

**Never treat `CompletableFuture<Boolean>` as publisher confirm + consumer acknowledgment + business completion in a single step.** When the broker cannot route, the sender disconnects, or the consumer fails, the application needs explicit detection and recovery paths.

### 7.2. Auto-Accept, Manual Settlement, and Receiver Credits

`AmqpMessageListenerContainer` defaults to `autoAccept = true`. You can set `autoAccept = false` so the framework attaches an `AmqpAcknowledgment` to Spring AMQP message properties for manual settlement inside the listener. When handling native deliveries, `ProtonDeliveryListener` allows deeper control.

- **Auto-accept:** less boilerplate, suitable for simple handlers once listener failure behavior is well understood.
- **Manual settlement:** useful when you must explicitly accept/reject only after side effects finish.
- **Link credits:** regulates how many deliveries the broker may push over a receiver link; too high risks large in-flight work, while too low can throttle throughput.
- **Concurrency:** `consumersPerQueue` or equivalent listener factory settings control how many consumers serve an address; raising concurrency can change observed ordering.

When deploying, test **consumer exceptions**, **timeouts**, **connection recovery**, **process crashes**, and **redelivery**. Do not assume a requeue flag in an AMQP 1.0 listener behaves identically to `@RabbitListener` defaults on 0.9.1.

### 7.3. Retries, Dead-Lettering, and Transactions

`spring-amqp-client` is a protocol client; **it does not guarantee business-level exactly-once execution**. For reliable processing:

- Attach a unique `messageId`/`eventId` and make consumers **idempotent** using business keys or a processed-events table.
- Distinguish **transient** failures (network, 503 downstream) from **permanent** failures (bad schema, missing required data).
- Bound retries and backoff; prevent deliveries from spinning endlessly.
- Design **DLQ/dead-lettering** according to the specific broker's features and settings; AMQP 1.0 does not mandate one universal DLX/DLQ convention across all brokers.
- When persisting state to a database before publishing, consider a **transactional outbox** to prevent committing DB state while crashing before publish.
- Monitor sent deliveries, accepted/rejected/released outcomes, retry counts, backlog depth, message age, connection errors, payload decoding errors, and processing latency.

Spring AMQP 4.1 also provides receiver link recovery in `AmqpMessageListenerContainer` governed by `recoveryBackOff`. Reconnecting the underlying connection does not guarantee old receiver links survived intact. Always verify that consumers actually resume receiving messages after network or broker incidents.

## 8. When to Choose `spring-amqp-client`, and When Not To

| Context | Option to Evaluate | Reason |
| --- | --- | --- |
| Need to integrate with multiple AMQP 1.0 brokers/services | **`spring-amqp-client`** | ProtonJ2 and `AmqpClient` target the shared protocol |
| RabbitMQ-only deployment with extensive `RabbitTemplate`, `RabbitAdmin`, `@RabbitListener` code | Stay on **`spring-rabbit`** unless protocol change is required | Minimal API, topology, and operational churn |
| Want AMQP 1.0 specifically for RabbitMQ and need RabbitMQ-specific support | **`spring-rabbitmq-client`** | Built on the native RabbitMQ AMQP 1.0 client |
| Want multiple subscribers receiving the same event on RabbitMQ | Any suitable client works, provided exchange/binding/queue are provisioned properly | Fan-out comes from broker topology |
| Need historical streaming/replay, broker-specific settlement, or specialized transactional flows | Verify broker and client features before choosing | Generic AMQP 1.0 does not imply identical broker features |
| Older Spring Boot project incompatible with Spring Framework 7 | Do not force the 4.1 module in prematurely | Upgrade the ecosystem or stick to compatible versions |

A vital principle is that **wire-protocol portability is not the same as business-semantics portability**. Even when two brokers both support AMQP 1.0, routing models, permissions, queue/topic definitions, TTL, DLQ, ordering guarantees, and provisioning tools can differ. Each target broker deserves its own contract tests.

## 9. Suggested Practice: Comparing Two Send Paths

**Goal:** use RabbitMQ 4.x, one queue `orders.mail`, and one exchange `orders.events` bound with routing key `order.created`. Start by creating the topology via management tools or supported provisioning infrastructure; do not assume the generic client auto-declares queues.

### Exercise A — Sending Directly to a Queue

1. Use `spring-amqp-client` to create `AmqpConnectionFactory` and `AmqpClient`.
2. Send `OrderCreated(orderId)` or an orderId string to `/queues/orders.mail`.
3. Create `@AmqpListener(addresses = "/queues/orders.mail")` and observe received messages.
4. Log `eventId` and elapsed time from publish to processing.
5. Try sending when the queue does not exist; record the future/error and handle it according to contract.

### Exercise B — Sending via an Exchange

1. Create exchange `orders.events` and bind routing key `order.created` to `orders.mail`.
2. Send via `amqpClient.to("/exchanges/orders.events/order.created")`.
3. Verify the listener reading `/queues/orders.mail` receives the same payload.
4. Change the routing key to an unbound value; observe the outcome and routing error.
5. Add another queue `orders.audit` with a matching binding; confirm each queue receives its own event copy per the topology.

### Exercise C — Handling Failures

1. Make the listener throw a transient exception for a specific `eventId`.
2. Observe delivery/settlement and retry or redelivery behavior under the active configuration.
3. Enable bounded retries and route permanent failures to a broker-supported error destination.
4. Stop the consumer mid-processing, then restart it.
5. Verify business side effects are protected against duplicate execution.

**Completion criteria:** You can clearly explain why `/queues/...` is a RabbitMQ AMQP 1.0 address, where the send future is handled, which listener receives the message, whether messages are redelivered on failure, and whether business data is safe from duplicate side effects.

## 10. Common Configuration Mistakes

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `@AmqpListener` never runs | Missing `@EnableAmqp` or default factory in manual config; Boot starter from the wrong branch | Inspect annotation infrastructure and resolved dependencies |
| Cannot inject `AmqpClient` | Missing bean definition or starter/auto-config does not target generic AMQP 1.0 | Check `AmqpClient`/`AmqpConnectionFactory` beans in `ApplicationContext` |
| Connects successfully but cannot send/receive | Wrong address, missing queue/binding, missing read/write permissions | Verify topology and broker addressing rules |
| Using `/queue/...` or `/exchange/...` on modern RabbitMQ | Using deprecated v1 address syntax | Switch to v2 `/queues/...` and `/exchanges/...` |
| Publish throws no immediate exception yet message never arrives | Future was ignored, send was not settled, or no route matched | Attach callbacks, log outcomes, verify routing and consumers |
| JSON message fails to deserialize to model | Producer/consumer use mismatched converters or missing type mapping | Configure matching `MessageConverter`s and test actual payloads |
| Listener stops receiving after network/session error | Receiver link broke or recovery failed | Check container status, error handlers, backoff, and broker sessions |
| `spring.rabbitmq.*` settings have no effect on generic AMQP 1.0 | Using the RabbitMQ 0.9.1 namespace by mistake | Consult Spring Boot docs for your exact version; Boot 4.2 generic uses `spring.amqp.*` |

## 11. Self-Check Questions

1. Why is AMQP 1.0 not a backward-compatible wire-protocol revision of AMQP 0.9.1?
2. How are `spring-rabbitmq-client` and `spring-amqp-client` similar, and how do they differ?
3. Why does replacing `RabbitTemplate.convertAndSend(exchange, key, payload)` with `AmqpClient` require rethinking address logic?
4. If the broker accepts a message while the consumer has not processed it yet, what does the sender's future represent?
5. When `@AmqpListener` is present in a manually configured Spring app but never runs, which beans should you inspect?
6. Why can you not assume `/queues/orders.mail` works across every AMQP 1.0 broker?
7. If a consumer commits to the DB and crashes before settling the message, what risk arises and how do you handle it?
8. Why should you not assume `spring-boot-starter-amqp` means the same thing in Spring Boot 4.1 and 4.2?

## 12. Key Takeaways

`spring-amqp-client`, introduced in **Spring AMQP 4.1**, brings **`AmqpClient`**, `AmqpConnectionFactory`, `AmqpMessageListenerContainer`, and `@AmqpListener` for **generic AMQP 1.0 built on Qpid ProtonJ2**. Connecting to multiple brokers sharing the protocol is its main strength. To build a reliable asynchronous system, you must still verify **per-broker addressing and topology**, **settlement**, **retries/dead-lettering**, **idempotency**, **transactions/outbox**, and **observability**. Always pin and verify exact Spring AMQP, Spring Framework, Spring Boot, and broker versions when deploying.

### Official References

- [Spring AMQP 4.1 — Generic AMQP 1.0 Support](https://docs.spring.io/spring-amqp/reference/4.1/amqp10-client.html): dependencies, connection factories, clients, consumers, annotations, and listener factories.
- [Spring AMQP 4.1 — Quick Tour / Compatibility](https://docs.spring.io/spring-amqp/reference/4.1/introduction/quick-tour.html): Spring Framework compatibility requirements.
- [Spring AMQP 4.1.0 release announcement](https://spring.io/blog/2026/06/09/spring-amqp-4-1-0-available/): confirms the generic AMQP 1.0 module.
- [RabbitMQ — AMQP 1.0](https://www.rabbitmq.com/docs/amqp): AMQP 1.0 support, v2 addresses, routing, and settlement.
- [Spring Boot 4.1 — AMQP](https://docs.spring.io/spring-boot/4.1/reference/messaging/amqp.html) and [Spring Boot 4.2 — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): distinguishing starters and auto-configuration across versions.
