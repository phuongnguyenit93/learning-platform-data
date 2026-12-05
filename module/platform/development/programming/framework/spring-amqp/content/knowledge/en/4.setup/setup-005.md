# Creating a Minimal Exchange, Queue, and Binding Using Spring Beans

In Spring AMQP, before sending messages with `RabbitTemplate` or receiving messages with `@RabbitListener`, the application needs a **topology** on RabbitMQ: an exchange to receive messages from publishers, a queue to hold messages waiting for consumers, and a binding to connect the exchange to the queue. Spring lets you describe all three components using `@Bean` methods, keeping routing configuration alongside application source code so it can be declared on the broker upon connection.

This lesson belongs to the **Setup** section of `SPRING_AMQP`. We will configure a `DirectExchange`, a `Queue`, and a `Binding` sufficient to send an `order.created` event from publisher to consumer. From this foundational configuration, you can expand to publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and system monitoring.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

- Explain the exact roles of **exchange**, **queue**, **binding**, and **routing key**.
- Declare a minimal RabbitMQ topology using three Spring beans: `DirectExchange`, `Queue`, and `Binding`.
- Understand when Spring AMQP actually creates the corresponding objects on RabbitMQ.
- Use `RabbitTemplate` and `@RabbitListener` to verify a message flowing through the newly created binding.
- Recognize initial configuration errors such as wrong routing key, broker not running, and re-declaring the same name with different properties.

Prerequisites: a Spring Boot application already connected to RabbitMQ, Java, and the `spring-boot-starter-amqp` dependency compatible with your project's Spring Boot version. Maven declaration example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

If the Spring Boot project uses dependency management/BOM, you normally do not need to specify a separate version for the starter. RabbitMQ must have its service running and allow the application to connect. Example connection configuration for RabbitMQ running on the same development machine:

```yaml
# src/main/resources/application.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

RabbitMQ's default `guest` account is typically only permitted to connect over loopback; this example is for a local development environment. When the application and RabbitMQ run in different containers, the broker address must be a host/service name reachable from the application container, not `localhost` by default.

## 2. How Do Exchange, Queue, and Binding Work Together?

Suppose an order-event publishing service needs to send a message into a queue for the order processor:

| Component | Example value | Role |
|---|---|---|
| Exchange | `orders.events` | Receives messages sent by publishers; decides which queues to route to. |
| Exchange type | `direct` | Matches a message's routing key against binding keys using exact matching. |
| Queue | `orders.created.q` | Stores routed messages for consumers to fetch and process. |
| Binding key | `order.created` | Condition connecting `orders.events` with `orders.created.q`. |
| Publish routing key | `order.created` | Label attached by the publisher for the direct exchange to match against binding keys. |

```mermaid
flowchart LR
    P["Publisher<br/>RabbitTemplate"] -->|"exchange: orders.events<br/>routingKey: order.created"| X{"Direct exchange<br/>orders.events"}
    X -->|"Binding key = order.created"| Q["Queue<br/>orders.created.q"]
    Q --> C["Consumer<br/>@RabbitListener"]
```

**Core point:** the publisher sends to an **exchange** with a **routing key**, not by passing a queue name into the send call in this example. The exchange relies on existing bindings to determine destination queues. With `DirectExchange`, routing key `order.created` matches binding key `order.created`; if you send `order.cancelled` without a matching binding, the message will not enter the queue above.

One exchange can have multiple bindings and multiple queues. One queue can also receive messages from multiple exchanges/bindings. This example intentionally starts with a **one exchange – one binding – one queue** model for clarity.

## 3. Declaring Topology with Three Spring Beans

Place the configuration class under a package scanned by Spring Boot, for example `com.example.orders.messaging.RabbitTopologyConfig`:

```java
package com.example.orders.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitTopologyConfig {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    // 1. Exchange that receives messages published by publishers.
    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    // 2. Queue that holds messages waiting for consumers to process.
    @Bean
    public Queue ordersQueue() {
        return new Queue(QUEUE, true);
    }

    // 3. Binding that connects the queue to the exchange by routing key.
    @Bean
    public Binding ordersCreatedBinding(
            Queue ordersQueue,
            DirectExchange ordersExchange) {

        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

**Reading each bean in turn:**

1. `new DirectExchange(EXCHANGE, true, false)` creates a direct exchange definition named `orders.events`. `true` is **durable** and `false` is **autoDelete**. A durable exchange is saved in broker configuration across restarts (assuming broker configuration data is persisted).
2. `new Queue(QUEUE, true)` creates a queue definition `orders.created.q` with `durable=true`. The two-argument constructor uses the corresponding defaults `exclusive=false` and `autoDelete=false`.
3. The `ordersCreatedBinding(...)` method receives the two beans above via dependency injection. `BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY)` defines the routing relationship with binding key `order.created`.

Because there are three `@Bean` methods, Spring manages three **topology-describing objects** in the `ApplicationContext`. These methods are not message-sending commands. The `Binding` bean does not hold messages either; it only tells the broker how to route messages from the exchange to the queue.

The constants `EXCHANGE`, `QUEUE`, and `ROUTING_KEY` are shared across declaration, publishing, and consumption to prevent typos. When an application has multiple beans of type `Queue` or `DirectExchange`, use `@Qualifier("ordersQueue")`/`@Qualifier("ordersExchange")` on method parameters to inject the exact bean and avoid ambiguity.

### Same topology using builders

You can also write the first two beans using the builder API:

```java
@Bean
public DirectExchange ordersExchange() {
    return ExchangeBuilder.directExchange(EXCHANGE)
            .durable(true)
            .build();
}

@Bean
public Queue ordersQueue() {
    return QueueBuilder.durable(QUEUE).build();
}
```

The builder snippet is an **alternative syntax**, and must not be placed alongside two `@Bean` methods with the same names in the same configuration class. If using builders, import `org.springframework.amqp.core.ExchangeBuilder` and `org.springframework.amqp.core.QueueBuilder`. Both approaches describe the same minimal structure; builders are convenient when you need to extend queue properties or arguments.

## 4. Who Declares These Beans on RabbitMQ?

A common point of confusion is that **Spring beans in application memory do not automatically mean the queue/exchange already exists on the broker**. Spring AMQP provides `RabbitAdmin` (`AmqpAdmin`), which uses the RabbitMQ connection to issue topology declaration commands.

In a Spring Boot application using the AMQP starter and default auto-configuration, Boot usually creates `RabbitAdmin` automatically (when dynamic declaration is enabled). `RabbitAdmin` looks for `Queue`, `Exchange`, and `Binding` beans in the context and declares them on the broker when a connection is established. When the connection recovers, the automatic declaration mechanism can help re-establish topology if needed.

```mermaid
sequenceDiagram
    participant App as Spring ApplicationContext
    participant Admin as RabbitAdmin
    participant Broker as RabbitMQ
    App->>App: Create Queue, DirectExchange, Binding beans
    App->>Admin: Topology beans available in context
    Admin->>Broker: exchange.declare(orders.events)
    Admin->>Broker: queue.declare(orders.created.q)
    Admin->>Broker: queue.bind(order.created)
    Broker-->>Admin: Declaration succeeded
```

In environments without Spring Boot auto-configuration, you may need to configure `RabbitAdmin` and `ConnectionFactory` manually. When using Spring Boot with `spring.rabbitmq.dynamic` disabled, do not expect topology beans to be auto-declared by the default mechanism. Also note that connection initialization may occur when a listener starts, when `RabbitTemplate` sends a message, or via another AMQP operation; **broker declaration depends on the connection and admin component**, not simply when Java beans are instantiated.

The `declare` command is idempotent for repeated initialization if the broker already has an object with the **same name and same properties**. Conversely, if queue `orders.created.q` already exists with `durable=false` while the application declares `durable=true`, RabbitMQ may reject it with a `PRECONDITION_FAILED` error because the declaration is inequivalent. Changing properties of an existing queue is not something you do arbitrarily by editing a Java constructor; migrations/topology changes must be managed intentionally.

## 5. Testing the Send/Receive Route with RabbitTemplate and @RabbitListener

Once the topology exists on the broker, the publisher sends a message to `orders.events` with routing key `order.created`. The following example uses Spring AMQP APIs included in the starter:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class DemoOrderPublisher implements ApplicationRunner {

    private final RabbitTemplate rabbitTemplate;

    public DemoOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        rabbitTemplate.convertAndSend(
                RabbitTopologyConfig.EXCHANGE,
                RabbitTopologyConfig.ROUTING_KEY,
                "{\"eventId\":\"evt-001\",\"orderId\":1001}");
    }
}
```

Because it uses `ApplicationRunner`, this demo sends one message **every time the application starts**. In real applications, replace this behavior with a method that publishes events when business actions actually occur, avoiding re-emitting sample events on every deploy.

The consumer only needs to know the **queue** name to listen to:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoOrderConsumer {

    @RabbitListener(queues = RabbitTopologyConfig.QUEUE)
    public void receive(String payload) {
        System.out.println("Received order event: " + payload);
    }
}
```

`@RabbitListener` registers a listener container to receive messages from `orders.created.q`. In a Spring Boot application with automatic AMQP listener support, this example can be used directly; in manual Spring Framework setups, enable listener processing with `@EnableRabbit` and an appropriate listener container factory. By default, Spring AMQP typically auto-ACKs through the listener container after the handler method succeeds; this is a separate topic covering `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE`.

**Flow during a sample run:**

1. Spring creates the three topology beans, and `RabbitAdmin` declares them on RabbitMQ once connected.
2. `DemoOrderPublisher` uses `RabbitTemplate.convertAndSend(...)` to publish the payload to exchange `orders.events` with routing key `order.created`.
3. The direct exchange matches the routing key against the binding key and forwards the message to `orders.created.q`.
4. `DemoOrderConsumer` receives the payload from the queue and prints `Received order event: ...`.

If no consumer is running while the queue exists, the message can remain in the **ready** state for another consumer to pick up later. That differs from **having no matching binding**: in that case, the message never enters the target queue at all.

## 6. Verifying Topology Yourself in RabbitMQ

After running the application, open the RabbitMQ Management UI (typically at `http://localhost:15672` if the management plugin is enabled and the port is exposed), and verify:

| Where to check | Expected |
|---|---|
| **Exchanges** | `orders.events` exists, type `direct`, durable. |
| **Queues and Streams** | `orders.created.q` exists, durable. |
| **Bindings** of `orders.events` | Binding to `orders.created.q` with routing key `order.created`. |
| **Queue metrics** | `Ready` may rise when no consumer is active; `Deliver/Get`/ack change when a consumer runs. |
| **Consumer logs** | Payload containing `eventId` and `orderId` from the sample message appears. |

If the `rabbitmqctl` tool is available in the broker environment, you can also inspect the lists with these commands (using the right virtual host and permissions):

```bash
rabbitmqctl list_exchanges name type durable
rabbitmqctl list_queues name durable messages_ready messages_unacknowledged
rabbitmqctl list_bindings source_name destination_name routing_key
```

Seeing no messages in the queue after running **is not necessarily an error**: the consumer may have received and ACKed the message very quickly. Rely on exchanges, bindings, consumer logs, and delivery/ack metrics together to verify the outcome.

### An important routing test

Change the routing key on the **publish call** to `order.cancelled` while keeping the binding as `order.created`:

```java
rabbitTemplate.convertAndSend(
        RabbitTopologyConfig.EXCHANGE,
        "order.cancelled",
        "test-unmatched-routing-key");
```

With the current direct exchange, the message does not match the binding and will not reach `orders.created.q`. Without `mandatory`/publisher returns enabled and without an appropriate alternate exchange on the exchange, an unroutable message may be dropped by the broker. In production systems, track unroutable cases via publisher returns and combine with publisher confirms to know the broker accepted the publish; these two signals are independent of consumer acknowledgements.

## 7. Common Errors When Creating Topology

| Symptom | Possible cause | How to check or fix |
|---|---|---|
| Exchange/queue not visible in Management UI | App has not connected yet, `RabbitAdmin` was not created, auto-declare is disabled, or viewing wrong virtual host | Check connection, auto-configuration settings, `spring.rabbitmq.dynamic`, and active vhost. |
| Publish succeeds on app side but consumer does not receive | Wrong routing key; missing binding; message routed to another queue; consumer points to wrong queue | Check exact exchange, binding key, routing key, and `@RabbitListener(queues = ...)`. |
| `PRECONDITION_FAILED` on startup | An object with the same name already exists with different properties (durable, auto-delete, arguments...) | Compare with existing broker properties; manage topology changes/migrations carefully. |
| `NOT_FOUND - no exchange` | Publisher sent to an undeclared exchange or wrong name/vhost | Check `RabbitAdmin`, initialization/connection order, and exchange name. |
| Connection error or `ACCESS_REFUSED` | Wrong host, port, credentials, vhost, or missing declare/write/read permissions | Check RabbitMQ connection parameters and application user permissions. |
| Cannot inject beans into binding method | Multiple `Queue`/`DirectExchange` beans of the same type cause ambiguity | Use `@Qualifier` with the exact bean names to bind. |
| After consumer receives, queue always shows `Ready=0` | Consumer processes very fast | Check consumer logs and delivery/ack rates, or temporarily stop the consumer to observe ready count. |

Do not fix declaration errors by arbitrarily deleting real queues: deleting a queue also deletes messages still stored in it. In shared or production environments, topology changes require controlled deployment and safe data-migration procedures.

## 8. Extension Exercises and Self-Check

**Exercise 1 — changing the routing key.** Send a message with routing key `order.cancelled`. Explain why queue `orders.created.q` does not receive that message when only binding key `order.created` exists. Then add an `order.cancelled` binding to the same queue (keeping the exchange/queue) and verify the new behavior.

**Exercise 2 — multiple queues.** Create queue `orders.audit.q` and add a binding to the same exchange with binding key `order.created`. Predict how many queues receive a message when the publisher sends one `order.created` message: **both queues** with matching bindings receive a copy of the message from the exchange; if multiple consumers then read from **a single queue**, those consumers share deliveries from that queue rather than each consumer receiving its own copy.

**Exercise 3 — durability.** Inspect `durable=true` on the exchange/queue. Explain why enabling durable alone is not enough to guarantee a message survives every broker restart: it also depends on the message's delivery mode/persistence, queue type, and the broker's storage mechanism.

**Review questions:**

1. **Is a `@Bean Queue` where messages are stored inside the JVM?** No. A `Queue` bean is a configuration object; the RabbitMQ broker stores messages for the actual queue.
2. **Where does `RabbitTemplate.convertAndSend(exchange, routingKey, payload)` send?** It sends to the specified exchange along with the routing key so the broker applies its bindings.
3. **Is creating a `Queue` and a `DirectExchange` enough for messages to be routed?** No. A `Binding` is required to connect them with an appropriate routing condition; additionally, the topology must actually be declared on the broker.
4. **If Spring creates the beans successfully before the broker is connected, does the queue already exist on RabbitMQ?** Not necessarily. Creating Java beans is separate from `RabbitAdmin` sending declaration commands over an AMQP connection.

**Key takeaway:** This minimal setup requires **three Spring beans: `DirectExchange` + `Queue` + `Binding`**. After `RabbitAdmin` declares them on the broker, `RabbitTemplate` publishes to the exchange with a routing key and `@RabbitListener` consumes from the queue. This forms the foundation for implementing confirmations, error handling, and reliability in subsequent lessons.
