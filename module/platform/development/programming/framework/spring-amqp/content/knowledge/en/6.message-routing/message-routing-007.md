# Exchange-to-Exchange Binding in RabbitMQ

## Lesson Objectives

In **SPRING_AMQP**, when using `RabbitTemplate` to publish messages and `@RabbitListener` to receive them, we normally connect an **exchange** directly to one or more **queues**. However, RabbitMQ also supports connecting a **source exchange** to a **destination exchange**. This technique is called **exchange-to-exchange binding** (abbreviated **E2E binding**) and allows composing routing rules into a multi-layer topology.

This lesson belongs to the **Message Routing** chapter, focusing on:

- Explaining the exact direction **source exchange → destination exchange** and how it differs from exchange-to-queue bindings.
- Understanding how the exchange type and binding key at **each layer** determine the final queue receiving a message.
- Declaring E2E bindings in RabbitMQ and in Spring AMQP using `BindingBuilder` / `RabbitAdmin`.
- Designing a hands-on lab with `RabbitTemplate`, `@RabbitListener`, `TopicExchange`, `DirectExchange`, and `FanoutExchange`.
- Analyzing overlapping paths, loops, unroutable messages, and the boundaries of E2E when building reliable asynchronous applications.

> **Protocol scope:** E2E binding is a **RabbitMQ extension to AMQP 0-9-1**, using the `exchange.bind` command. Do not treat it as a mandatory capability across every AMQP 0-9-1 broker implementation, nor equate it with the AMQP 1.0 model.

## 1. Why bind an exchange to an exchange?

Suppose an e-commerce system has an **Order Service** emitting `order.created`, `order.shipped`, and `order.cancelled` events. Downstream services have different needs:

- Billing only processes `order.created`.
- Audit records **every** event starting with `order.`.
- A new operations team might want to collect all events from multiple domains into one exchange to apply a shared routing policy.

With a simple layout, the producer sends to `app.events` and queues bind directly to that exchange:

```mermaid
flowchart LR
    P["Order Service"] --> S{"app.events<br/>topic"}
    S -->|"order.created"| B[("billing.orders")]
    S -->|"order.#"| A[("audit.orders")]
```

As the number of receiving groups grows, a single ingress exchange can accumulate many bindings tightly coupled to each service's queue details. E2E binding lets you **delegate part of the routing to another exchange**:

```mermaid
flowchart LR
    P["Order Service"] --> S{"app.events<br/>topic"}
    S -->|"order.created"| E1{"billing.events<br/>direct"}
    S -->|"order.#"| E2{"audit.events<br/>fanout"}
    E1 -->|"order.created"| B[("billing.orders")]
    E2 -->|"fanout binding"| A[("audit.orders")]
```

The producer **still sends once to `app.events`**. `app.events` decides which downstream exchanges the message can reach, and then each downstream exchange's rules decide which queues receive it. When adding a new audit queue, you can attach it to `audit.events` without modifying the publisher or the source bindings.

E2E fits organizing topologies by business domain, fanning out across consumer groups, or building layered filtering and distribution. It does not solve reliability concerns by itself; publisher confirms, consumer acknowledgements, retries, dead-lettering, and monitoring must still be designed separately.

## 2. Structure of an E2E binding

In RabbitMQ, bindings are directional. With E2E:

```text
          exchange.bind
    source exchange             destination exchange
  ┌────────────────┐           ┌─────────────────────┐
  │   app.events   │ ────────> │   billing.events    │
  └────────────────┘           └─────────────────────┘
       (source)        key          (destination)
                     order.created
```

Key properties:

| Property | Meaning |
|---|---|
| **Source exchange** | Exchange chosen by the publisher as the entry point, where the E2E binding condition is evaluated. |
| **Destination exchange** | Exchange receiving the routed flow from the source and continuing to apply **its own** bindings. |
| **Binding key / arguments** | Condition for the source to forward the message to the destination; matching semantics depend on the **source exchange type**. |
| **Message routing key** | Value set by the publisher when sending; carried forward for subsequent key-based routing checks and not automatically replaced by the binding key. |

Note the data flow direction: **source → destination**, not the reverse. For the same two exchanges A and B, binding **A → B** differs from **B → A**.

### Comparing exchange-to-queue and exchange-to-exchange

| Characteristic | Exchange → Queue | Exchange → Exchange |
|---|---|---|
| Source | Exchange | Exchange |
| Destination | Queue | Exchange |
| RabbitMQ command | `queue.bind` | `exchange.bind` (RabbitMQ extension) |
| After source matches binding | Message is routed into the queue for consumers | Message continues through the destination exchange's rules |
| Routing key condition | Depends on source exchange type | Also depends on source exchange type |
| Can a consumer read directly from destination? | Yes, because the destination is a queue | No; consumers still read from a **queue** at the end of the routing path |

**Key point:** an exchange is not a queue. Binding exchange A to exchange B does not allow `@RabbitListener` to listen directly to exchange B. You must still declare a queue and bind it from exchange B (or another exchange along the path) to that queue.

## 3. Routing rules when a message traverses two exchanges

Consider this topology chain:

```text
order-service
    │ publish: exchange=app.events; routingKey=order.created
    ▼
app.events                  [topic]
    │ E2E binding: order.#
    ▼
billing.events              [direct]
    │ exchange→queue binding: order.created
    ▼
billing.orders              [queue]
    │
    ▼
@RabbitListener
```

A message reaches `billing.orders` only if **both conditions** hold:

1. `app.events` is a **topic exchange**; the E2E binding pattern `order.#` matches routing key `order.created`.
2. `billing.events` is a **direct exchange**; its binding to the queue has key `order.created` and matches the original routing key exactly.

If the publisher sends `order.shipped`, the source condition still matches `order.#`, but the destination direct exchange binding does not match. Result: **`billing.orders` does not receive the message**.

### Both source and destination types matter

| Source exchange → destination exchange | Condition to cross E2E | Condition to reach queue afterward |
|---|---|---|
| **Topic → Direct** | Topic pattern at source, e.g., `order.#` | Routing key matches destination direct binding exactly |
| **Direct → Topic** | Exact key at source, e.g., `order.created` | Topic pattern at destination, e.g., `order.*` |
| **Topic → Fanout** | Topic pattern at source | Destination fanout delivers to every queue bound to it |
| **Fanout → Topic** | Source fanout ignores binding key | Destination topic filters by routing key |
| **Headers → Direct** | Source evaluates headers and binding arguments | Destination direct evaluates routing key |

This is **two routing evaluations within the same topology**, not two `basic.publish` calls by a publisher. In RabbitMQ's implementation, E2E is part of routing resolution; the broker **does not republish** the message as a second publisher.

### Downstream binding keys do not alter the original routing key

Suppose the source topic has E2E binding `order.#` and the destination direct exchange has queue binding `order.created`. A message published with routing key `order.shipped` is **not** rewritten to `order.#` upon reaching the destination. The second match still evaluates `order.shipped`.

This is a common confusion when viewing E2E as manual forwarding. **A binding key is a filter, not a routing-key rewrite rule.**

## 4. RabbitMQ uses E2E for routing, without creating intermediate messages

A multi-layer diagram can mislead learners into thinking each exchange stores a copy of the message and forwards it to the next exchange. In reality:

1. **An exchange does not store messages like a queue.** Exchanges provide routing rules.
2. **The publisher only publishes to the source exchange.** RabbitMQ evaluates relevant bindings to find valid destination queues.
3. **Each routed queue receives one copy of the message**, even if the topology has multiple paths reaching that queue.
4. E2E **does not replace queues** and does not create a separate acknowledged delivery step between two exchanges.

Example where the same queue has two paths:

```mermaid
flowchart LR
    P["Publisher"] --> S{"source<br/>topic"}
    S -->|"order.#"| X{"exchange X<br/>fanout"}
    S -->|"order.created"| Y{"exchange Y<br/>fanout"}
    X --> Q[("audit.queue")]
    Y --> Q
```

With routing key `order.created`, both branches X and Y match. RabbitMQ detects converging paths and guarantees **a queue receives only one copy per message routing pass**, rather than two copies due to two paths.

RabbitMQ also **detects and breaks cycles during routing**. If exchanges have bindings forming A → B → C → A, the broker will not loop infinitely around that cycle. Even so, you should **never intentionally design cyclic topologies**: they are hard to audit, operators struggle to trace paths, and future binding edits can cause unintended effects.

> **Scope of the "one copy" guarantee:** That rule applies to **one publish and one destination queue** during routing resolution. It does **not** eliminate duplicates caused by publisher retries, consumer redeliveries after errors, business retries, or separate publish calls. Payment-processing applications still need proper idempotency.

### Implications for monitoring metrics

Because E2E does not republish, **incoming / publish-in metrics on the destination exchange** do not necessarily increase when a message traverses from the source via E2E. RabbitMQ records routing activity into destination queues/streams; do not rely solely on the destination exchange's incoming chart to conclude E2E is broken. Inspect bindings, queue ingress rates, and consumer logs instead.

## 5. Declaring directly with the RabbitMQ Java Client

RabbitMQ provides the `exchange.bind` extension command. In the RabbitMQ Java Client, the corresponding call is:

```java
channel.exchangeBind(
        "billing.events",  // destination exchange
        "app.events",      // source exchange
        "order.created"    // binding key at source
);
```

**The parameter order is `destination, source, routingKey`**, which is easy to misread as `source, destination`.

Before binding, both source and destination exchanges must **already exist**. Illustrative skeleton declaring exchanges, queue, and bindings:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class RawRabbitE2eExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare("app.events", "topic", true);
            channel.exchangeDeclare("billing.events", "direct", true);
            channel.queueDeclare("billing.orders", true, false, false, null);

            channel.exchangeBind(
                    "billing.events", "app.events", "order.created");
            channel.queueBind(
                    "billing.orders", "billing.events", "order.created");
        }
    }
}
```

Spring Boot applications using Spring AMQP normally **do not need** to invoke `Channel` directly like this. This snippet simply clarifies the protocol and source/destination direction. The next section declares the equivalent using Spring.

## 6. Declaring E2E bindings with Spring AMQP

### 6.1. Preparing dependencies and broker

A Spring Boot project needs the starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Let the Spring Boot BOM/plugin manage the starter version compatible with your application version. You need a running RabbitMQ broker; for local testing, you can use the management image:

```bash
docker run -d --name rabbitmq-e2e-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Sample `src/main/resources/application.yml` for local environments:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

The `guest` account is usually restricted to loopback connections; use this sample configuration only for development. If you already have a broker, use your environment's connection details.

### 6.2. Sample topology: topic ingress, direct and fanout downstream

Design:

- Publisher sends to **source topic exchange** `demo.events.ingress`.
- E2E binding `order.created` forwards order creation events to **destination direct exchange** `demo.billing.events`.
- E2E binding `order.#` forwards all order events to **destination fanout exchange** `demo.audit.events`.
- The billing queue receives only `order.created` from the billing exchange.
- The audit queue receives all messages reaching the audit exchange.

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] --> S{"demo.events.ingress<br/>topic"}
    S -->|"E2E: order.created"| B{"demo.billing.events<br/>direct"}
    S -->|"E2E: order.#"| A{"demo.audit.events<br/>fanout"}
    B -->|"queue binding: order.created"| BQ[("demo.billing.created")]
    A -->|"fanout binding"| AQ[("demo.audit.orders")]
    BQ --> BC["@RabbitListener Billing"]
    AQ --> AC["@RabbitListener Audit"]
```

### 6.3. Creating exchanges, queues, and both binding types

Place the class in a package component-scanned by Spring Boot. Example `MessagingTopology.java`:

```java
package com.example.routing;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessagingTopology {

    public static final String INGRESS = "demo.events.ingress";
    public static final String BILLING_EXCHANGE = "demo.billing.events";
    public static final String AUDIT_EXCHANGE = "demo.audit.events";
    public static final String BILLING_QUEUE = "demo.billing.created";
    public static final String AUDIT_QUEUE = "demo.audit.orders";

    // 1. Source exchange
    @Bean
    TopicExchange ingressExchange() {
        return new TopicExchange(INGRESS, true, false);
    }

    // 2. Two destination exchanges
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange(BILLING_EXCHANGE, true, false);
    }

    @Bean
    FanoutExchange auditExchange() {
        return new FanoutExchange(AUDIT_EXCHANGE, true, false);
    }

    // 3. Final destination queues
    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable(AUDIT_QUEUE).build();
    }

    // 4. E2E: ingress topic -> billing direct
    @Bean
    Binding ingressToBilling(
            @Qualifier("billingExchange") DirectExchange destination,
            @Qualifier("ingressExchange") TopicExchange source) {
        return BindingBuilder.bind(destination)
                .to(source)
                .with("order.created");
    }

    // 5. E2E: ingress topic -> audit fanout
    @Bean
    Binding ingressToAudit(
            @Qualifier("auditExchange") FanoutExchange destination,
            @Qualifier("ingressExchange") TopicExchange source) {
        return BindingBuilder.bind(destination)
                .to(source)
                .with("order.#");
    }

    // 6. Destination exchange -> final queue
    @Bean
    Binding billingToQueue(
            @Qualifier("billingQueue") Queue destination,
            @Qualifier("billingExchange") DirectExchange source) {
        return BindingBuilder.bind(destination)
                .to(source)
                .with("order.created");
    }

    @Bean
    Binding auditToQueue(
            @Qualifier("auditQueue") Queue destination,
            @Qualifier("auditExchange") FanoutExchange source) {
        return BindingBuilder.bind(destination).to(source);
    }
}
```

Observe this **crucial syntax**:

```java
// Exchange-to-exchange:
BindingBuilder.bind(destinationExchange).to(sourceExchange).with("key");

// Exchange-to-queue:
BindingBuilder.bind(destinationQueue).to(sourceExchange).with("key");
```

`BindingBuilder.bind(...)` **selects the destination** (queue or exchange); `to(...)` **selects the source exchange**. In the live example, the source's `TopicExchange` type allows `with("order.#")`; the `DirectExchange` uses exact matching to its queue; the `FanoutExchange` needs no binding key.

Spring AMQP builds `Binding` objects with `DestinationType.EXCHANGE` for E2E, while queue bindings have `DestinationType.QUEUE`. In a Spring Boot app with auto-configured `RabbitAdmin` and auto-declaration enabled, eligible `Exchange`, `Queue`, and `Binding` beans are declared on the broker once connected. There is no need to call Java Client's `exchangeBind` manually.

### 6.4. Publisher and consumers using the right exchanges/queues

`OrderEventPublisher.java`:

```java
package com.example.routing;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String routingKey, String orderId) {
        rabbitTemplate.convertAndSend(
                MessagingTopology.INGRESS,
                routingKey,
                "orderId=" + orderId
        );
    }
}
```

`OrderEventListeners.java`:

```java
package com.example.routing;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListeners {

    @RabbitListener(queues = MessagingTopology.BILLING_QUEUE)
    public void receiveBilling(String payload) {
        System.out.println("Billing: " + payload);
    }

    @RabbitListener(queues = MessagingTopology.AUDIT_QUEUE)
    public void receiveAudit(String payload) {
        System.out.println("Audit: " + payload);
    }
}
```

`RoutingApplication.java` (placed in the same package):

```java
package com.example.routing;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RoutingApplication {

    public static void main(String[] args) {
        SpringApplication.run(RoutingApplication.class, args);
    }

    @Bean
    ApplicationRunner publishExamples(OrderEventPublisher publisher) {
        return args -> {
            publisher.publish("order.created", "1001");
            publisher.publish("order.shipped", "1002");
            publisher.publish("payment.failed", "1003");
        };
    }
}
```

When the app starts and auto-declaration succeeds, the expected outcomes are:

| Routing key published to `demo.events.ingress` | E2E to billing | E2E to audit | Final receiving queues |
|---|:---:|:---:|---|
| `order.created` | Yes | Yes | `demo.billing.created` and `demo.audit.orders` |
| `order.shipped` | No | Yes | `demo.audit.orders` |
| `payment.failed` | No | No | No queue in the sample topology |

Logs may appear as follows, with **no guaranteed order**:

```text
Billing: orderId=1001
Audit: orderId=1001
Audit: orderId=1002
```

Do not expect `payment.failed` to appear on the audit queue, because `order.#` does not match that routing key. When consumers are already listening on queues, log timing and `Ready` counts depend on processing timing.

## 7. Declaring with `AmqpAdmin` and `Declarables`

### 7.1. `AmqpAdmin.declareBinding(...)`

When you need to create bindings dynamically at runtime instead of registering `@Bean`s, Spring AMQP can call:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.TopicExchange;

public class DynamicExchangeBinder {
    private final AmqpAdmin admin;

    public DynamicExchangeBinder(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void bindNow() {
        TopicExchange source =
                new TopicExchange("dynamic.source", true, false);
        DirectExchange destination =
                new DirectExchange("dynamic.destination", true, false);

        admin.declareExchange(source);
        admin.declareExchange(destination);

        Binding e2e = BindingBuilder.bind(destination)
                .to(source)
                .with("order.created");
        admin.declareBinding(e2e);
    }
}
```

Note `declareExchange` before `declareBinding`: both source and destination must exist on the broker when creating the binding. This illustrative snippet only creates the **E2E binding**, without declaring queues/consumers; for messages to reach consumers, you must declare a queue and a binding downstream from the destination.

### 7.2. Grouping topology with `Declarables`

`Declarables` fits nicely when a feature owns a cohesive set of resources. One bean can return the entire setup:

```java
@Bean
org.springframework.amqp.core.Declarables reportingTopology() {
    TopicExchange source =
            new TopicExchange("reporting.inbound", true, false);
    DirectExchange destination =
            new DirectExchange("reporting.dispatch", true, false);
    Queue queue = QueueBuilder.durable("reporting.finished").build();

    Binding e2e = BindingBuilder.bind(destination)
            .to(source).with("report.finished");
    Binding toQueue = BindingBuilder.bind(queue)
            .to(destination).with("report.finished");

    return new org.springframework.amqp.core.Declarables(
            source, destination, queue, e2e, toQueue);
}
```

This snippet assumes the method sits inside a `@Configuration` class with `TopicExchange`, `DirectExchange`, `Queue`, `QueueBuilder`, `Binding`, and `BindingBuilder` imported. `RabbitAdmin` reads each `Declarable` inside `Declarables` to declare them. E2E and exchange-to-queue bindings remain **two distinct resources**; avoid declaring duplicates across multiple beans unintentionally.

As with other resource declarations, `Declarables` **does not form an atomic transaction** for the whole topology: if one binding fails, exchanges and queues declared earlier may already exist on the broker.

## 8. Observing E2E bindings in RabbitMQ

If running the broker with Docker image `rabbitmq:4-management` and ports mapped, open `http://localhost:15672` to inspect via the RabbitMQ Management UI:

1. Open **Exchanges**, and confirm the three exchanges exist: `demo.events.ingress` (topic), `demo.billing.events` (direct), `demo.audit.events` (fanout).
2. On the **source** exchange `demo.events.ingress`, inspect **Bindings**; destinations should be **exchanges**, with keys `order.created` and `order.#`.
3. On each **destination exchange**, inspect bindings to its queue: billing with key `order.created`, audit with a fanout binding.
4. Open **Queues and Streams** to check queue existence, ingress rate, and `Ready`/`Unacked` message counts.
5. Use the test publish action on the **source exchange**, entering `order.created` and `order.shipped` in turn to observe consumer logs or target queue metrics.

If you have CLI access on the RabbitMQ node, `rabbitmqctl list_bindings` also displays source, destination, destination kind, and routing key. For example:

```bash
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
```

The virtual host name and admin permissions must match your environment; `/` is just the default virtual host in the example.

### Warning about exchange statistics

When publishing to the source and routing via E2E, **the destination exchange is not republished to**, so inbound rates on the destination exchange may not climb as they would if a publisher sent directly to it. Rely on:

- **Properly oriented binding** details on the broker.
- Message counts routed into the **final queues**.
- Consumer logs and queue metrics (publish/deliver/ack, depending on tooling).

This is a far more reliable check than watching the destination exchange's incoming rate alone.

## 9. Distinguishing E2E from other mechanisms

| Mechanism | Purpose | Difference from E2E |
|---|---|---|
| **Exchange → Queue binding** | Routes messages directly into a queue | No intermediate exchange layer. |
| **E2E binding** | Links routing topology between exchanges | Evaluates routing across multiple exchanges; does not create a new publish. |
| **Alternate exchange (AE)** | Handles messages unroutable by the primary exchange, per broker configuration | Triggered only when normal routing fails to place the message in any valid queue; not a regular forwarding link like E2E. |
| **Dead-letter exchange (DLX)** | Re-routes messages when dead-lettered (e.g., rejected without requeue, TTL expired, policy limit exceeded) | Triggered by queue message lifecycle events, not normal routing through E2E. |
| **Publisher sends to two exchanges** | Publisher emits twice or manually fans out events | Two independent publishes; requires tracking idempotency and send status separately. |
| **One queue with multiple consumers** | Load-balances processing of messages in one queue | Consumers compete for messages rather than each receiving a copy. |

In particular, **E2E is not a retry mechanism**: if a consumer fails, requeuing, retries, or dead-lettering must be configured on the listener/broker. E2E also does not guarantee atomicity between database updates and message publishing; that is a separate transactional and application-architecture problem.

## 10. Common design and implementation pitfalls

### 10.1. Reversing source and destination

Wrong:

```java
// Intent: from source -> destination, but code is reversed!
BindingBuilder.bind(source).to(destination).with("order.created");
```

Correct:

```java
BindingBuilder.bind(destination).to(source).with("order.created");
```

Because `bind(...)` specifies the **destination**, reversed code routes in the opposite direction of what you intended. When troubleshooting, verify both source and destination names in RabbitMQ Management rather than reading Java variable names alone.

### 10.2. Confusing source filters with destination filters

With `source(topic) --"order.#"--> destination(direct) --"order.created"--> queue`, only messages matching **both layers** reach the queue.

If `order.cancelled` does not arrive in the queue, E2E is not necessarily broken: it may have **crossed E2E** and then **failed to match** the destination direct binding. Check each layer in order.

### 10.3. Creating E2E with no queue behind the destination exchange

If all bindings exist yet no matching downstream queue exists, consumers cannot receive messages. A lone destination exchange **does not store messages for later consumption**.

### 10.4. Broker rejects declarations

Common cases:

- Source or destination exchange has not been declared yet, causing errors like `NOT_FOUND` when creating the binding.
- An exchange already exists with a type or attributes mismatching the new bean, causing `PRECONDITION_FAILED`.
- The AMQP user lacks configure permissions on source/destination in the virtual host.
- The application connected to the wrong broker or virtual host.
- `RabbitAdmin` was not initialized, auto-declaration is disabled, or topology beans live outside the application context managed by that admin.

Avoid deleting production exchanges/queues as a "quick fix" for declaration errors. Changing topology must account for active consumers, queued messages, and operational requirements.

### 10.5. Loops or hard-to-trace multi-path graphs

RabbitMQ eliminates loops and prevents one queue from receiving duplicate copies across multiple paths during **a single routing pass**. Still, cyclic or overly deep topologies make it hard for developers to understand why a message reached a queue. Prefer:

- **Directed acyclic graphs** with minimal layers whenever business needs permit.
- Consistent naming for sources/destinations, routing key conventions, and binding ownership.
- Explicit documentation of "which exchange filters by which rule" in diagrams.
- Tracking messages arriving in final queues via metrics and consumer logs.

### 10.6. Treating E2E as a delivery guarantee

E2E addresses message **routing paths**. Reliability must be analyzed separately:

| Question | Mechanism to evaluate |
|---|---|
| Did the broker confirm the publish? | **Publisher confirms**. |
| Was the message routed to a queue? | Proper bindings, `mandatory` / publisher returns to catch unroutable messages, alternate exchange if configured. |
| Does the message survive broker crashes? | Durable topology, message persistence, queue type, replication policy, and publisher confirms. |
| Did the consumer finish processing? | Consumer acknowledgements, error handling, retry/requeue, dead-lettering. |
| Will redelivery cause duplicate side effects? | Idempotency keys, business state checks. |

For instance, `RabbitTemplate.convertAndSend(...)` returning normally does not by itself prove the final queue received the message or that the consumer succeeded. Publisher returns and confirms have separate configuration; unrouted cases can still be accepted by the broker.

## 11. E2E routing self-check exercise

Given the topology:

```text
                 source: platform.events (topic)
                       /                  \
              E2E: user.#           E2E: *.failed
                     /                      \
          users.events (topic)       alerts.events (fanout)
                |                           |
          binding: user.*             fanout binding
                |                           |
          users.audit                  ops.alerts
```

Assume the publisher always sends to `platform.events`. Predict the destination queues:

| Routing key | `users.audit` | `ops.alerts` | Reason |
|---|:---:|:---:|---|
| `user.created` | Receive | — | Matches `user.#` at source and `user.*` at destination. |
| `user.login.failed` | — | — | Matches `user.#` yet **not** `user.*`; also does not match `*.failed`. |
| `payment.failed` | — | Receive | Matches `*.failed` at source; destination fanout forwards to alerts queue. |
| `user.failed` | Receive | Receive | Matches both E2E bindings; each queue receives independently. |
| `order.created` | — | — | Matches neither E2E binding. |

### Try modifying it

1. Change the binding from `users.events` to `users.audit` to `user.#`. Then `user.login.failed` begins arriving in `users.audit`.
2. Add a direct binding from `platform.events` to `ops.alerts` with pattern `user.failed`. For routing key `user.failed`, the message reaches the queue along **two paths**, yet RabbitMQ still places only one copy in that queue per publish.
3. Add an E2E binding from `alerts.events` back to `platform.events`, forming a cycle. RabbitMQ will not loop infinitely; nonetheless, note why such links complicate maintenance and stick to acyclic topologies unless there is a compelling reason.

### Comprehension questions

**Question 1.** In `channel.exchangeBind("B", "A", "x")`, which way do messages flow?

**Answer:** From **exchange A** to **exchange B** when key `x` matches according to A's exchange type rules.

**Question 2.** Exchange A is `fanout` and B is `topic`. Binding A → B has key `order.#`. Do only `order` messages reach B?

**Answer:** **No.** Fanout A does not filter routing keys; B will then apply **B's topic bindings** to downstream queues/exchanges.

**Question 3.** Two E2E paths both lead a message to the same queue. Will the queue hold two copies from one publish?

**Answer:** **No.** RabbitMQ deduplicates at the destination queue within a single routing pass. This rule does not replace idempotency for publisher retries or consumer redeliveries.

**Question 4.** Can you put `@RabbitListener(queues = "demo.audit.events")` to listen directly to the destination fanout exchange?

**Answer:** **No**, if `demo.audit.events` is only an exchange. A listener needs the name of a **queue** bound behind the exchange. Only if there happens to be a separate queue with that exact string name would it be a valid queue name.

## 12. References

- [RabbitMQ — Exchange to Exchange Bindings](https://www.rabbitmq.com/docs/e2e): `exchange.bind` concepts, source/destination direction, cycle handling, and multi-path deduplication.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, routing rules, and metrics notes for E2E.
- [Spring AMQP — BindingBuilder API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/core/BindingBuilder.html): how `bind(Exchange)` and `to(Exchange)` construct bindings.

## Takeaways

- **E2E binding** connects **source exchange → destination exchange** and is a **RabbitMQ** extension to AMQP 0-9-1.
- The E2E condition is evaluated according to the **source exchange type**; the destination exchange then applies the rules of the **destination type**. The original routing key continues to be used for key-based routing steps.
- In Spring AMQP, write `BindingBuilder.bind(destinationExchange).to(sourceExchange).with("key")` for direct/topic sources. **The destination goes in `bind(...)`, and the source goes in `to(...)`.**
- E2E neither republishes nor stores messages at exchanges; consumers always read from queues. RabbitMQ deduplicates paths to the same queue within a single routing pass and prevents infinite cycles.
- E2E helps structure complex routing topologies, while publish confirmations, consumer handling, retries, dead-lettering, transactions, and observability must still be configured and verified independently.
