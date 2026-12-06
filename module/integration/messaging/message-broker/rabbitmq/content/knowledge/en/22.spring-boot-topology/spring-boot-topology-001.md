# Relationship Between Spring Boot, Spring AMQP, and RabbitMQ Java Client

## 1. Why Distinguish These Three Components?

In an asynchronous messaging system, Java developers can interact directly with RabbitMQ using `com.rabbitmq.client.Channel`, or use `RabbitTemplate`, `@RabbitListener`, and Spring configuration beans. These APIs all serve RabbitMQ, but they sit at **different layers**. Understanding the role of each layer helps you choose the right place to configure connections, declare topology, handle message acknowledgements, and troubleshoot issues.

This is the opening lesson of the **Spring Boot and topology** chapter in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module aims to build asynchronous messaging systems with exchanges, queues, bindings, routing, and Java or Spring AMQP; subsequent topics include publisher confirms, consumer acknowledgement, retry, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you will be able to:

- Distinguish between the RabbitMQ broker, RabbitMQ Java Client, Spring AMQP, and Spring Boot.
- Explain the path from `RabbitTemplate`/`@RabbitListener` down to AMQP and back.
- Understand why `spring-boot-starter-amqp` is usually all you need in a Spring Boot application.
- Declare an exchange, queue, and binding and verify message routing using Spring AMQP.
- Identify where connections, acknowledgements, publisher confirms, retries, and security apply.

## 2. Layered Architecture

```mermaid
flowchart TB
    APP[Application business code] --> BOOT[Spring Boot<br/>Auto-configuration and application configuration]
    BOOT --> AMQP[Spring AMQP / Spring Rabbit<br/>RabbitTemplate, @RabbitListener, RabbitAdmin]
    AMQP --> CLIENT[RabbitMQ Java Client<br/>ConnectionFactory, Connection, Channel]
    CLIENT <-->|AMQP 0-9-1 over TCP/TLS| BROKER[(RabbitMQ broker)]
    BROKER --> EX[Exchange]
    EX -->|Binding + routing key| Q[Queue]
    Q --> CONSUMER[Consumer receives messages]
```

The diagram shows the **typical dependency relationship when an application uses a Spring Boot starter**. It does not mean Spring Boot sends AMQP frames directly, nor does it mean the RabbitMQ broker runs inside the application's JVM.

| Component | Nature and role | Key APIs/concepts to remember |
| --- | --- | --- |
| **RabbitMQ broker** | Server that receives, routes, stores, and distributes messages as configured. Runs independently of the Java application. | Exchange, queue, binding, routing key, vhost, policy, user/permission. |
| **RabbitMQ Java Client** | Java library communicating directly with the broker over AMQP 0-9-1, managing AMQP connections and channels. | `com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel`, `basicPublish`, `basicConsume`, `basicAck`. |
| **Spring AMQP** | Abstraction suite integrating messaging with the Spring ecosystem; **Spring Rabbit** provides RabbitMQ support. Wraps and uses the Java Client at a lower layer. | `RabbitTemplate`, `@RabbitListener`, listener container, `RabbitAdmin`, `Queue`, `Exchange`, `Binding`. |
| **Spring Boot** | Sets up the Spring application, dependency management, and auto-configuration based on present starters/properties/beans; reduces manual configuration. | `spring-boot-starter-amqp`, `spring.rabbitmq.*`, auto-configured connection factory/template/listener infrastructure. |

**An easy sentence to remember:** The broker performs receiving and routing; the Java Client talks to the broker; Spring AMQP provides convenient application APIs; Spring Boot assembles and configures those Spring components.

### Distinguishing Spring AMQP and Spring Rabbit

*Spring AMQP* is the name of the project integrating Spring with AMQP. Within it, `spring-amqp` provides general abstractions such as `Message`, `MessageProperties`, `AmqpTemplate`, and objects representing topology. `spring-rabbit` provides the implementation and infrastructure for RabbitMQ, such as `RabbitTemplate`, listener containers, `RabbitAdmin`, and `CachingConnectionFactory`. Meanwhile, the `com.rabbitmq:amqp-client` artifact is the foundational client provided by the RabbitMQ ecosystem.

In a Spring Boot application using RabbitMQ, the dependency is normally brought in via the starter rather than declaring each artifact individually.

## 3. Dependencies: Why Only the Starter Is Needed

For a project already using Spring Boot and its corresponding dependency management, add the Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Or using Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

For Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

This starter pulls in Spring AMQP/Spring Rabbit and the required RabbitMQ Java Client dependencies according to the version managed by Spring Boot. The example **does not specify a version directly** because it assumes the project already uses the Spring Boot parent/BOM or an appropriate dependency management plugin. If you do not use Spring Boot's version management mechanism, you must explicitly configure compatible dependency versions.

**Do not add a separate `amqp-client` version just to use `RabbitTemplate`**: the project may accidentally override the dependency managed by Spring Boot, leading to API mismatches or compatibility errors. If you need direct access to the Java Client in a special workflow, check the dependency tree first; most projects using the starter already have this library on the classpath.

## 4. Two Easily Confused `ConnectionFactory` Types

One of the most common mistakes when learning both the Java Client and Spring AMQP at the same time is importing the wrong `ConnectionFactory`.

```java
// RabbitMQ Java Client: configures connections at the native AMQP layer.
com.rabbitmq.client.ConnectionFactory nativeFactory =
        new com.rabbitmq.client.ConnectionFactory();

// Spring AMQP: connection abstraction, used by RabbitTemplate,
// RabbitAdmin, and listener containers.
org.springframework.amqp.rabbit.connection.ConnectionFactory springFactory;
```

| Attribute | Java Client `ConnectionFactory` | Spring AMQP `ConnectionFactory` |
| --- | --- | --- |
| Package | `com.rabbitmq.client` | `org.springframework.amqp.rabbit.connection` |
| Type | Concrete class that configures and creates native connections. | Interface; a common implementation is `CachingConnectionFactory`. |
| Objects created/managed | `com.rabbitmq.client.Connection`, `Channel`. | Connections/channels via an abstraction with lifecycle managed by Spring. |
| Who uses it? | Code using the Java Client directly. | `RabbitTemplate`, listener containers, `RabbitAdmin`, and Spring Rabbit components. |
| Does it cache channels automatically? | Does not automatically turn every channel into a safely shared channel pool. | `CachingConnectionFactory` has a channel caching mechanism and manages channel usage for Spring. |

When the starter and standard configuration are present, Spring Boot can automatically create a `CachingConnectionFactory` (Spring type) using the `spring.rabbitmq.*` properties, and then use that bean to supply `RabbitTemplate` and the listener infrastructure. You usually **do not need** to call `new com.rabbitmq.client.ConnectionFactory()` yourself.

If the application needs multiple vhosts, multiple brokers, or different connection policies, you can declare separate Spring connection factory beans and configure each corresponding template/listener container. When creating beans manually, you need to understand Boot's auto-configuration conditions to avoid duplicate beans or the wrong bean being selected.

## 5. Broker Configuration in Spring Boot

Create `src/main/resources/application.yml` for an existing Spring Boot project:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
```

The `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` variables must be supplied via the runtime environment or a secret manager. The broker normally accepts unencrypted AMQP connections on port `5672`; when TLS is enabled and the broker configures the corresponding listener, port `5671` is commonly used along with appropriate SSL settings. The management port `15672` (if the management plugin is enabled) **is not an AMQP connection port**.

These properties help Boot configure Spring's factory; Spring Rabbit uses the Java Client to open connections to the broker. `localhost` is only suitable when the broker is reachable from the **application's runtime environment**; in Docker/Kubernetes you must use the broker's hostname/DNS service. Also verify that the account has permissions on the right vhost, especially when not using the `/` vhost.

Creating Spring beans does not always mean the broker is ready. The actual connection may be opened when the template is used, when listeners start, or when `RabbitAdmin` performs declarations. Therefore, an application may initialize several beans yet still fail during connection, authentication, or topology declaration.

## 6. What Is Topology and Who Owns It?

**RabbitMQ topology** describes exchanges, queues, bindings, and related properties (durable, auto-delete, arguments, dead-letter, TTL, queue type, etc.). These entities are managed on the **broker**, not inside `RabbitTemplate` or a specific application's `Channel`.

Order processing feature example:

```mermaid
flowchart LR
    P[Order Service<br/>RabbitTemplate] -->|routing key: orders.created| E{{Topic Exchange<br/>orders.events.x}}
    E -->|binding key: orders.created| Q[(Queue<br/>orders.created.q)]
    Q --> L[Notification Service<br/>@RabbitListener]
```

In this example, the publisher sends a message to the exchange `orders.events.x` with routing key `orders.created`. The broker uses the binding to forward a copy of the message to the queue `orders.created.q`. The consumer reads from the queue. **The publisher does not need to know which specific consumer is receiving**.

### Declaring Topology with Spring Beans

In the same Spring Boot application, create the file `OrderTopologyConfig.java`:

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopologyConfig {
    public static final String EXCHANGE = "orders.events.x";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            Queue ordersQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

The code above creates **beans describing the topology** in the `ApplicationContext`. When `RabbitAdmin`/`AmqpAdmin` is configured and has a suitable connection, Spring Rabbit can execute the corresponding AMQP declaration commands on the broker. With standard Spring Boot configuration, the automatic declaration mechanism is usually enabled (`spring.rabbitmq.dynamic`); if topology is managed completely outside the application, you must adjust declaration/ownership accordingly.

Distinguish two points in time:

1. **Context initialization:** Spring knows about the `TopicExchange`, `Queue`, and `Binding` beans.
2. **Broker declaration:** `RabbitAdmin` uses a connection/channel to send `exchangeDeclare`, `queueDeclare`, and `queueBind` commands; this can happen when the connection is established and depends on the admin configuration.

Adding a bean **does not force the broker to silently modify an existing queue with different properties**. If a queue with the same name already exists with incompatible `durable`, `x-queue-type`, or certain arguments, RabbitMQ may return a `PRECONDITION_FAILED` error and close the declaring channel. Changing between classic and quorum queue types requires a concrete migration plan; do not change the type by editing the bean and expecting the broker to update in place.

## 7. Publisher and Consumer with Spring AMQP

### Publisher: `RabbitTemplate`

```java
package example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopologyConfig.EXCHANGE,
                OrderTopologyConfig.ROUTING_KEY,
                orderId
        );
    }
}
```

`convertAndSend` takes a Java object, uses a `MessageConverter` to create an AMQP message, and sends it over a connection/channel managed by Spring Rabbit. With a `String` payload in the example, the default converter is suitable to start with; when sending POJOs/JSON, you need to agree on the format, content type, and `MessageConverter` between publisher and consumer.

**Do not confuse:** `convertAndSend()` executing without throwing an exception **does not prove the consumer processed the message successfully**. To know whether the broker confirmed the publish, you need to configure publisher confirms and observe the result; to know whether a message could not be routed, you need to handle mandatory/returns or appropriate mechanisms. Ensuring successful consumer processing is yet another confirmation loop.

### Consumer: `@RabbitListener`

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = OrderTopologyConfig.QUEUE)
    public void onOrderCreated(String orderId) {
        System.out.println("Received order: " + orderId);
        // Business processing here.
    }
}
```

In a Spring Boot project with the AMQP starter, auto-configuration provides the listener infrastructure and typical container settings. You can add `@EnableRabbit` in Spring configuration if the application does not have `@RabbitListener` processing enabled by default or requires explicit configuration.

This example requires the `example.orders` package to be within Spring Boot's component scan and the broker/vhost to be ready. After calling `publishCreated("order-1001")` from a business flow, the listener can receive `order-1001` if the queue has been declared and the consumer is running. The publisher method in the example is not called automatically at startup, so you need to invoke it explicitly via an endpoint, service, or integration test to verify the end-to-end flow.

### Comparing the Same Operation Across Two API Layers

| Task | Pure RabbitMQ Java Client | Spring AMQP / Spring Rabbit |
| --- | --- | --- |
| Open connection | `nativeFactory.newConnection()` | Spring `ConnectionFactory` with lifecycle managed by the framework. |
| Open channel | `connection.createChannel()` | Template/container borrows/manages channels through the factory. |
| Send message | `channel.basicPublish(exchange, key, props, body)` | `rabbitTemplate.convertAndSend(exchange, key, payload)` |
| Register consumer | `channel.basicConsume(...)` and callback | `@RabbitListener` with listener container. |
| Declare exchange | `channel.exchangeDeclare(...)` | `TopicExchange` bean and `RabbitAdmin`; or explicit admin call. |
| Declare queue/binding | `queueDeclare(...)`, `queueBind(...)` | `Queue`/`Binding` beans and `RabbitAdmin`. |
| Consumer acknowledgement | `basicAck`/`basicNack` explicitly called by code under manual ack | Container has `AcknowledgeMode`; choose auto, manual, or none as needed. |

## 8. Which Layer Do Ack, Confirm, Concurrency, and Retry Belong To?

Several mechanisms are related but **not equivalent**:

| Mechanism | Meaning | Where configured / responsible |
| --- | --- | --- |
| **Publisher confirm** | Broker confirms it has handled the publish at the broker level per confirm semantics. | Java Client `confirmSelect`/confirm callbacks; Spring Rabbit via `RabbitTemplate` and connection factory confirms configuration. |
| **Consumer acknowledgement** | Consumer confirms a delivery has been processed so the broker can remove it from unacked state. | Java Client `basicAck`/`basicNack`; Spring listener container according to ack mode and callback outcome. |
| **Retry** | Rules for retrying after transient errors. | Application/Spring retry interceptor, DLX/TTL/delayed exchange, or custom orchestration; does not happen automatically just from using the starter. |
| **Dead-letter** | Moves rejected, TTL-expired, or otherwise broker-supported messages to another processing path. | Primarily in RabbitMQ topology/policy; Spring can declare arguments or choose rejection strategies. |
| **Prefetch/concurrency** | Limits unacked deliveries and the number of parallel processing consumers. | `basicQos`/consumer channel in Java Client; listener container and Spring Rabbit properties in Spring. |
| **Quorum queue** | Queue type implemented by RabbitMQ using an appropriate replication/consensus mechanism. | Declared via queue arguments/policy on the broker, not a `RabbitTemplate` variant. |

### Important Warning: Two Meanings of "Auto Ack"

In the RabbitMQ Java Client, `basicConsume(queue, true, ...)` means **broker auto-ack**: deliveries are considered processed by the broker without waiting for the application to send an ack. Conversely, `AcknowledgeMode.AUTO` in a Spring listener container typically means **the container sends an ack after the listener returns normally**, and handles reject/nack when the listener throws according to configuration. Do not mistake Spring's `AUTO` for `autoAck=true` in `basicConsume`.

`AcknowledgeMode.MANUAL` allows listener code to explicitly send ack/nack, requiring attention to delivery tags and channels; `AcknowledgeMode.NONE` typically corresponds to broker auto-ack. When a handler fails, retry/requeue/reject behavior depends on the container, exception handler, and broker; by default, backoff retry or a DLQ is not guaranteed. A permanently failing message can be redelivered repeatedly if requeue is not configured properly.

### Channel Thread Safety: What Does Spring Help With?

With the pure Java Client, **you should not share a single `Channel` across multiple threads publishing concurrently**. `RabbitTemplate` is designed so application threads can call publish through Spring's channel management, and `CachingConnectionFactory` can reuse channels when appropriate. That **does not make an arbitrary native `Channel` thread-safe**. If you access `Channel` directly (for example via a low-level callback), you must still follow ownership and lifecycle rules and avoid uncontrolled concurrent publishing.

A `@RabbitListener` consumer is managed by a listener container, including its threads and channels. When increasing `concurrency` or `prefetch`, measure throughput, CPU, and downstream dependencies; adding more consumers does not mean faster processing if the database or API is already saturated.

## 9. Topology Ownership in a Multi-Service System

Suppose `Order Service` publishes events and `Notification Service` listens. Both may have the Spring AMQP dependency, but **both do not necessarily have permission to declare or modify the same queue**.

Common patterns:

1. **Application self-declaration:** Topology beans and `RabbitAdmin` create exchanges/queues/bindings at startup/connection time. Suitable for demo environments or topology owned by the service itself, with clearly granted permissions.
2. **Infrastructure-managed topology:** Queues, exchanges, bindings, and policies are pre-provisioned via automation/Infrastructure as Code. Applications only publish/consume according to contract; name, type, and permission consistency across environments must be controlled.
3. **Split responsibility:** The event-emitting service owns the exchange; consuming services manage their own queues and bindings under shared conventions. This supports adding new consumers without forcing the publisher to know the details of each queue.

A vhost containing exchange/queue names can collide across environments if a broker is shared; therefore organize vhosts, user permissions, and naming conventions clearly. When using quorum queues, TTL, dead-lettering, or queue length limits, agree on where those properties are declared before deployment. Discrepancies between application declarations and current broker configuration usually cause `PRECONDITION_FAILED`, rather than the broker migrating or upgrading data automatically.

## 10. End-to-End Verification Procedure

With a Spring Boot application that already has the starter, broker configuration, and the Java classes above, proceed in order:

1. Start the RabbitMQ broker, check the AMQP listener, credentials, and vhost; grant appropriate permissions to the application account.
2. Run Spring Boot; check logs from the connection factory, `RabbitAdmin`, and listener container. Verify that exchange `orders.events.x`, queue `orders.created.q`, and binding `orders.created` exist on the broker.
3. Call `orderPublisher.publishCreated("order-1001")` from an application endpoint/test/command. Confirm there is no exception on the publisher side, then observe the queue and listener.
4. Check for the log `Received order: order-1001`. If the consumer is running, the message may be processed very quickly so the queue does not hold it in `ready` state for long.
5. Stop the consumer, send another message, and verify the message is waiting in the queue; restart the consumer and observe the message being received. With a durable queue and properly persistent messages, survival across a broker restart also depends on the conditions ensuring message storage/durability.
6. Intentionally test an error scenario in the listener in a development environment and observe redelivery/unacked state according to configuration. Do not assume that this already constitutes a designed dead-letter workflow.

If an error occurs, identify the layer where it originated instead of only checking dependencies:

| Symptom | Suspected layer | What to check |
| --- | --- | --- |
| `RabbitTemplate`/`@RabbitListener` beans not working | Spring Boot / Spring AMQP | Starter, component scan, auto-configuration, `@EnableRabbit` when needed. |
| `Connection refused`, authentication failure | Java Client ↔ broker | Host/port, network, credentials, vhost, TLS, access permissions. |
| `PRECONDITION_FAILED` during declare | Topology on broker | Queue type, durable, auto-delete, arguments, permissions, and existing definition. |
| Publish succeeds without error but queue is empty | Routing/exchange/binding | Exchange, routing key, bindings, unroutable message, or listener consumed it quickly. |
| Listener receives and reprocesses message | Ack/requeue/reconnect | Ack mode, exceptions, redelivery, idempotency, and retry policy. |
| Queue `unacked` grows, throughput drops | Consumer/concurrency | Prefetch, threads/container, processing time, downstream database/API. |

Some principles when moving to production: do not put passwords in Git/logs; consider TLS and hostname verification; grant least-privilege user/vhost permissions; monitor publish confirms, returns, `ready`/`unacked`, connections/channels, processing latency, and broker resource alarms. Choosing direct Java Client or Spring AMQP does not replace the design requirements for **idempotency, retry, dead-lettering, and operational observability**.

## 11. When to Choose Spring AMQP vs. Direct Java Client?

| Context | Usually suitable choice | Reason |
| --- | --- | --- |
| Spring Boot-based REST/service needing to emit events and consume queues | Spring AMQP/Spring Rabbit via starter | Consistent DI, configuration, lifecycle, listeners, and converters. |
| Need to declare exchanges/queues/bindings via Java config | Spring AMQP with `Queue`, `Exchange`, `Binding`, `RabbitAdmin` | Clear topology description in Spring context and leverages management mechanisms. |
| Pure Java application without Spring | RabbitMQ Java Client | No Spring container needed; direct connection/channel control. |
| Need very low-level AMQP APIs or a capability not supported by wrappers | Direct Java Client within a carefully managed scope | Access to native API while taking direct responsibility for thread safety, lifecycle, and error handling. |
| Spring app needing mostly standard operations plus one special task | Spring Rabbit as main layer; callback/native API only when genuinely needed | Keeps architecture unified while offering a controlled path down to lower layers. |

Scope note: RabbitMQ **Streams** use a separate model/API when working with the stream protocol and corresponding libraries. Do not assume every "RabbitMQ" use case sends over the AMQP 0-9-1 `Channel` API.

## 12. Self-Check Questions

1. When the application calls `RabbitTemplate.convertAndSend()`, which component actually sends the AMQP frame to the broker? Does Spring Boot handle routing directly?
2. How does `com.rabbitmq.client.ConnectionFactory` differ from `org.springframework.amqp.rabbit.connection.ConnectionFactory`? Which layer does `CachingConnectionFactory` belong to?
3. Why does creating a `@Bean Queue` not necessarily create the corresponding queue on RabbitMQ at the moment the bean is instantiated?
4. When `@RabbitListener` uses `AUTO` mode, how does it differ from `basicConsume(..., autoAck=true, ...)` in the Java Client?
5. Does a publisher confirm prove that the consumer has saved the order to the database? If not, what additional mechanisms are needed?
6. Why might changing `QueueBuilder.durable(...).build()` to a quorum queue configuration fail if a queue with the same name already exists?
7. In a system with multiple microservices, who should own creating exchanges, queues, and bindings? Give an approach aligned with access permissions and deployment lifecycle.

**Completion criteria:** accurately explain the relationship **Spring Boot → Spring AMQP/Spring Rabbit → RabbitMQ Java Client → RabbitMQ broker**, understand where topology is declared and executed, configure the starter and a simple publish/consume flow, and distinguish consumer acknowledgement, publisher confirm, and routing behavior. This forms the foundation for implementing advanced RabbitMQ labs at the proper responsibility layers.
