# Role of `spring-amqp` and `spring-rabbit`

When you start integrating RabbitMQ with Spring, you will see several similar-looking names: **Spring AMQP**, `spring-amqp`, `spring-rabbit`, `spring-boot-starter-amqp`, and `amqp-client`. If you treat them as a single library, it is easy to choose the wrong dependency, look in the wrong place for an API, or assume that merely adding the library guarantees safe message exchange.

In the **SPRING_AMQP** module, we learn how to send messages with `RabbitTemplate`, receive them with `@RabbitListener`, route through exchange–queue–binding topologies, and build reliable asynchronous processing with acknowledgments, retries, dead-lettering, transactions, and observability. Understanding each library's role is the first step to knowing which API you are using, which component actually communicates with RabbitMQ, and how far Spring Boot's auto-configuration goes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **Spring AMQP** (the project name) from **`spring-amqp`** (the specific library module).
- Explain the responsibilities of `spring-amqp`, `spring-rabbit`, `spring-boot-starter-amqp`, and the RabbitMQ Java client.
- Identify which module commonly used classes, interfaces, and annotations belong to.
- Declare the appropriate dependency for Spring Boot applications and self-configured Spring applications.
- Understand why library versions, broker configuration, and message delivery guarantees must be aligned.

## 2. The Big Picture: From API to Broker

**Spring AMQP** is the name of a project in the Spring ecosystem that provides abstractions and implementations for Java applications to work with messaging systems in the familiar Spring style. Within this project, two artifacts are especially important:

| Name | Type | Primary Role |
|---|---|---|
| **Spring AMQP** | Project/library family name | Group of AMQP APIs and integrations in the Spring ecosystem |
| **`org.springframework.amqp:spring-amqp`** | Core library | Provides AMQP interfaces and data models: `AmqpTemplate`, `AmqpAdmin`, `Message`, `Queue`, `Exchange`, `Binding`, etc. |
| **`org.springframework.amqp:spring-rabbit`** | RabbitMQ integration library | Implements the abstractions for RabbitMQ: `RabbitTemplate`, `RabbitAdmin`, connections, listener containers, `@RabbitListener`, publisher/consumer acknowledgments, etc. |
| **`org.springframework.boot:spring-boot-starter-amqp`** | Spring Boot starter | Pulls in the required dependency set and enables auto-configuration for Boot applications when conditions are met |
| **`com.rabbitmq:amqp-client`** | RabbitMQ Java client | Low-level Java client library communicating with RabbitMQ over connections, channels, publish, and consume |
| **RabbitMQ broker** | Server service | Receives, routes, queues, and delivers messages; runs independently of the Java application |

Here is the overall relationship:

```mermaid
flowchart TD
    APP["Spring / Spring Boot Application"] --> ABS["spring-amqp: abstractions and models"]
    APP --> IMP["spring-rabbit: RabbitMQ integration"]
    IMP -. "Implements, uses API" .-> ABS
    IMP --> CLIENT["RabbitMQ Java client"]
    CLIENT --> BROKER["RabbitMQ broker"]
    STARTER["spring-boot-starter-amqp"] -. "Declares dependencies and auto-configuration" .-> IMP
```

The arrows show dependency/integration roles rather than an exact physical message-transmission diagram. A typical message flow is: the application calls `RabbitTemplate` → `spring-rabbit` uses the RabbitMQ Java client → broker → listener container dispatches the message to `@RabbitListener`.

**The most common point of confusion:** the name **Spring AMQP** is often used to refer to the entire project, whereas `spring-amqp` written as an artifact ID refers only to **the core module**. You may already be using "Spring AMQP" in practice even if your `build.gradle` only declares `spring-boot-starter-amqp`, because the starter pulls in the required modules transitively.

## 3. `spring-amqp`: Programming Contract and Message Model

`spring-amqp` defines shared concepts so business code does not have to interact directly with a RabbitMQ Java client `Channel` everywhere.

### 3.1. Representative APIs

| API in `org.springframework.amqp.core` | Meaning |
|---|---|
| `AmqpTemplate` | Interface for sending, converting, and receiving messages |
| `AmqpAdmin` | Interface for declaring/deleting AMQP resources such as queues, exchanges, and bindings |
| `Message` | Represents a message with a byte array body and metadata |
| `MessageProperties` | Message metadata: content type, headers, message ID, delivery mode, etc. |
| `Queue` | Describes a queue: name, durable, exclusive, auto-delete, and arguments |
| `Exchange`, `DirectExchange`, `TopicExchange`, `FanoutExchange` | Describes an exchange and its routing type |
| `Binding`, `BindingBuilder` | Describes a binding between exchange ↔ queue (or exchange ↔ exchange) and a routing key |

Example using the core module's types to **describe a topology** (not yet sending data):

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;

Queue queue = new Queue("orders.created", true);
DirectExchange exchange = new DirectExchange("orders.events", true, false);
Binding binding = BindingBuilder.bind(queue)
        .to(exchange)
        .with("order.created");
```

This code creates **Java objects describing the resources**. The broker does not automatically create a queue or exchange just because you call `new Queue(...)`. An administrative component such as `RabbitAdmin` must execute the declarations, and the broker must be running with appropriate permissions.

### 3.2. Interface-Oriented Programming

Your application can depend on the core module's contract:

```java
import org.springframework.amqp.core.AmqpTemplate;

public class OrderNotifier {
    private final AmqpTemplate amqpTemplate;

    public OrderNotifier(AmqpTemplate amqpTemplate) {
        this.amqpTemplate = amqpTemplate;
    }

    public void notifyNewOrder(String orderId) {
        amqpTemplate.convertAndSend(
                "orders.events", "order.created", orderId);
    }
}
```

`AmqpTemplate` is an **interface**; it does not open a RabbitMQ connection by itself. For this example to run, Spring must provide an implementing bean, usually `RabbitTemplate` from `spring-rabbit`. Separating interface and implementation improves readability, makes mocking at appropriate boundaries easier, and reduces direct coupling of business logic to transport details.

## 4. `spring-rabbit`: Implementation and Operation with RabbitMQ

`spring-rabbit` adds the components tied directly to RabbitMQ:

| Component | Responsibility | Commonly Used When |
|---|---|---|
| `RabbitTemplate` | Sends, receives, and converts messages; supports publisher confirms/returns when configured | A producer emits events or commands |
| `RabbitAdmin` | Implements `AmqpAdmin` to declare topology on RabbitMQ | The application needs to create/inspect exchanges, queues, and bindings |
| `CachingConnectionFactory` | Manages connections and reuses channels via caching | Configuring connection infrastructure in a Spring application |
| `@RabbitListener` | Marks a message-handling method on the consumer side | Writing a handler that consumes from a queue |
| `SimpleRabbitListenerContainerFactory` / `DirectRabbitListenerContainerFactory` | Creates listener containers; configures concurrency, acknowledgment, retry, and consumption attributes | Controlling consumer behavior |
| RabbitMQ-specific callbacks and events | Tracks publish confirmations, returned messages, connection errors, and listener events | Monitoring and error handling |

For example, `RabbitTemplate` lives in the package `org.springframework.amqp.rabbit.core`; `@RabbitListener` lives in `org.springframework.amqp.rabbit.annotation`. They **are not in the core `spring-amqp` JAR**.

`spring-rabbit` uses the `spring-amqp` abstractions and connects to RabbitMQ through the Java client library. As a result:

- Producers typically call `RabbitTemplate.convertAndSend(...)` without manually acquiring a channel and calling `basicPublish`.
- Consumers declare `@RabbitListener(queues = "...")`; the listener container manages the consumer lifecycle, receives deliveries, and coordinates acknowledgments according to the configured mode.
- Applications can configure retries, error handlers, converters, publisher confirms, publisher returns, and transactions at the Spring layer; **that does not mean all of these mechanisms are enabled by default**.

### 4.1. Comparison with Plain RabbitMQ Java Client

With `com.rabbitmq:amqp-client`, developers work with concepts like `Connection`, `Channel`, `basicPublish`, and `basicConsume`. This gives low-level control, but also forces the application to handle lifecycle management, threading, payload conversion, and error handling itself.

`spring-rabbit` provides abstractions and Spring lifecycle integration; it **does not replace the RabbitMQ broker** and does not eliminate the responsibility to design delivery guarantees, retries, or idempotency.

## 5. Where Does `spring-boot-starter-amqp` Fit In?

For a **Spring Boot** application, the usual starting point is declaring the starter. The starter brings `spring-rabbit` (and through its transitive dependencies, `spring-amqp` and the RabbitMQ Java client) onto the classpath. Boot's auto-configuration can create beans such as `ConnectionFactory`, `RabbitTemplate`, `AmqpAdmin`, and listener infrastructure when configuration conditions are met.

### 5.1. Maven (Project Already Uses Spring Boot Parent/BOM)

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The version of the starter and its related dependencies is managed by the project's **Spring Boot dependency management**. If the project does not use a parent/BOM or equivalent version management, the snippet above is not sufficient to resolve the version.

### 5.2. Gradle (Project Already Imports Spring Boot BOM/Dependency Management)

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
```

This is a Gradle Kotlin DSL example. You need to apply the Spring Boot BOM via dependency management or `platform(...)` in your project configuration; the dependency line alone does not guarantee version resolution.

### 5.3. Sample Connection Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
```

This is a **local development environment** configuration. The application also needs a running RabbitMQ broker, valid credentials, and permissions to access queues/exchanges; production environments typically supply credentials via secrets and use secure connections. **Adding the starter does not install or start a RabbitMQ broker**.

When fine-tuning is needed, Spring Boot provides the `spring.rabbitmq.*` property group. Properties such as publisher confirms, capturing returned messages, acknowledgment mode, and concurrency should be chosen based on your Boot version and operational goals; do not assume all of them are enabled by default.

### 5.4. Without Spring Boot

In a **plain Spring Framework** application, you can typically declare `org.springframework.amqp:spring-rabbit` directly with a compatible version. This dependency usually pulls in `spring-amqp` and the RabbitMQ Java client. However, you must manually declare `ConnectionFactory`, `RabbitTemplate`, `RabbitAdmin` (if needed), a listener container factory, enable `@RabbitListener` infrastructure (e.g., `@EnableRabbit`), and configure the connection parameters.

| Scenario | Starting Dependency | Notes |
|---|---|---|
| New Spring Boot application | `spring-boot-starter-amqp` | Convenient due to dependency management and auto-configuration |
| Self-configured Spring Framework | `spring-rabbit` | Must wire the required infrastructure beans manually |
| Only need AMQP types/interfaces for a core module | `spring-amqp` | Interfaces/models only; no `RabbitTemplate` to talk to RabbitMQ |
| Need low-level Java client control of RabbitMQ | `amqp-client` | Must manage connections/channels/lifecycle yourself if not using the Spring layer |

In a Boot application that already uses the starter, you normally **do not need to re-declare** `spring-rabbit`, `spring-amqp`, and `amqp-client` with separate versions.

## 6. Combined Example: Sending and Receiving `order.created`

Suppose `Order Service` creates an order and emits a message for `Inventory Service` to reserve stock. The example below can be placed in **a single Spring Boot demo application** to clearly show where each API comes from. When split into two microservices, exchange/queue/binding configuration must be managed consistently and the consumer must live in the receiving service.

### 6.1. Declaring the Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfiguration {
    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue inventoryOrdersQueue() {
        return QueueBuilder.durable("inventory.order-created").build();
    }

    @Bean
    Binding inventoryOrdersBinding(Queue inventoryOrdersQueue,
                                   DirectExchange orderEventsExchange) {
        return BindingBuilder.bind(inventoryOrdersQueue)
                .to(orderEventsExchange)
                .with("order.created");
    }
}
```

**Most of the topology-describing classes above belong to `spring-amqp`**; `@Bean` and `@Configuration` belong to Spring Framework. If an active `RabbitAdmin` with sufficient permissions is present, the application can automatically declare these topology beans on the broker. A `durable` queue survives broker restarts; the durability of **messages** also depends on message properties, queue type, and broker storage guarantees.

### 6.2. Producer Sending a Message

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.created", orderId);
    }
}
```

`RabbitTemplate` belongs to **`spring-rabbit`**; `orders.events` is the exchange name, `order.created` is the routing key, and `orderId` is an illustrative payload. With a `DirectExchange`, the binding above routes messages with the matching routing key to the `inventory.order-created` queue.

Here `String` is used so it works with the default converter. When sending DTOs/JSON, the application should configure an appropriate message converter, maintain an event schema/version, and test both serialization and deserialization.

### 6.3. Consumer Processing the Message

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryOrderConsumer {
    @RabbitListener(queues = "inventory.order-created")
    public void handleOrderCreated(String orderId) {
        // Demo: replace with inventory reservation logic with duplicate control.
        System.out.println("Received order: " + orderId);
    }
}
```

`@RabbitListener` and the listener container belong to **`spring-rabbit`**. Spring Boot can auto-configure the infrastructure for the annotation to work when the starter and configuration conditions are satisfied. In self-configured Spring Framework, you must explicitly enable and configure the listener infrastructure.

This demo code only demonstrates **send → route → receive**. It does not yet include order-persistence transactions, idempotency, timeouts, publisher confirms, retries, DLQs, or business-outcome guarantee policies. Those parts must be implemented separately.

### 6.4. Who Is Responsible at Each Step?

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant T as RabbitTemplate (spring-rabbit)
    participant B as RabbitMQ broker
    participant L as Listener container (spring-rabbit)
    participant C as @RabbitListener
    P->>T: convertAndSend(exchange, key, payload)
    T->>B: Publish via RabbitMQ Java client
    Note over B: Exchange + binding route to queue
    B->>L: Deliver message
    L->>C: Convert message to handler arguments
    C-->>L: Finish processing or throw exception
    L-->>B: Ack/nack according to mode and policy
```

In this chain:

- `spring-amqp` defines `Queue`, `DirectExchange`, `Binding`, and `Message`.
- `spring-rabbit` provides `RabbitTemplate` and the listener container to use those concepts with RabbitMQ.
- The RabbitMQ broker performs routing and message storage/delivery according to its actual configuration.
- The Spring Boot starter shortens the setup of Spring beans; it does not implement inventory reservation logic for you.

## 7. Reliability Responsibility Boundaries

Libraries help implement technical mechanisms; **the application** must still define process correctness.

| Need | Related Component | What to Keep in Mind |
|---|---|---|
| Confirm producer delivery to broker | Publisher confirms with `RabbitTemplate` / connection config | Returning from `convertAndSend` does not mean a consumer has processed the message; nor is a confirm a business result |
| Detect unroutable messages | Mandatory publish and publisher returns | A successful confirm must still be distinguished from a message having no destination queue |
| Confirm consumer receipt/processing | Listener container and ack/nack | In `AUTO` mode, the container typically acks after the listener completes; exception behavior depends on configuration |
| Retry transient errors | Spring Retry/listener advice or broker-based retry | Must bound attempt count/duration; not every error is safe to retry by default |
| Isolate persistently failing messages | Dead-letter exchange/queue, policies, and error handling | DLQ/DLX must be declared/configured; adding the library does not create a complete policy |
| Avoid duplicate business side effects | Idempotency, `eventId` keys, database transactions | Messages can be redelivered on connection loss or unacknowledged deliveries |
| Synchronize DB writes with message publishing | Transactional outbox or suitable consistency design | Database transactions and RabbitMQ publishing do not become atomic merely via `@Transactional` |
| Observe processing behavior | Metrics, tracing, logs, RabbitMQ Management/Prometheus | Monitor queue depth, unacked messages, retries, DLQ, confirms, errors, and latency |

Do not confuse `AmqpAdmin`/**`RabbitAdmin`** (topology management) with the RabbitMQ Management UI (broker administration interface). An application successfully declaring a queue **does not** prove that authorization, backups, fault tolerance, or capacity requirements have been met.

## 8. Version Management: Choosing a Single Source of Dependency Management

In the **Versions and Libraries** chapter, the roles of `spring-amqp` and `spring-rabbit` tie directly into version selection. Because they belong to the same ecosystem and share tightly coupled internal APIs, mixing incompatible versions can cause compile errors or runtime errors such as `NoSuchMethodError` or `ClassNotFoundException`.

### 8.1. When Using Spring Boot

Start from a **Spring Boot version compatible with your project's Java and Spring Framework versions**, and let the Spring Boot BOM manage the versions of `spring-rabbit`, `spring-amqp`, and related dependencies.

Example:

```text
Spring Boot Application
└── spring-boot-starter-amqp
    └── spring-rabbit
        ├── spring-amqp
        └── RabbitMQ Java client (amqp-client)
```

This diagram is **simplified** and does not list all transitive dependencies. The actual resolved versions depend on your build configuration and dependency resolution; inspect the resolved dependency tree whenever you need exact versions.

In a Gradle project, you can check which `spring-rabbit` version is selected with:

```bash
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
```

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.amqp
```

These are **reference commands for working in a project**, not steps you need to run to read this lesson. On Windows with the Gradle Wrapper, use `gradlew.bat` instead of `./gradlew`.

### 8.2. When Using Self-Configured Spring Framework

Choose a `spring-rabbit` version **compatible** with the Spring Framework, Java, and RabbitMQ client versions your project uses. When declaring `spring-rabbit`, let dependency management resolve its companion libraries or pin their versions consistently according to the Spring AMQP project's compatibility matrix. Do not pick a `spring-amqp` from a different major version just because it looks newer.

### 8.3. When Upgrading

Before and after upgrading, verify:

1. Compatibility across **Java ↔ Spring Boot/Spring Framework ↔ Spring AMQP** and the RabbitMQ broker/client versions.
2. Changed or deprecated APIs and configurations, especially across major versions.
3. Actual runtime behavior of producer confirms/returns, listener acks, retries/DLQ, converters, transactions, and metrics.
4. The resolved dependency tree to catch versions forced downward or skewed by another dependency.

**There is no single fixed version number that fits every project.** The architectural concepts in this lesson use stable artifact names; exact version numbers should be taken from your active dependency set and the corresponding release compatibility documentation.

## 9. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "I added `spring-amqp`, so I can use `RabbitTemplate`." | `RabbitTemplate` is in `spring-rabbit`; core `spring-amqp` provides abstractions. |
| "The starter is a broker." | The starter is an application dependency/configuration bundle; the broker is a separate RabbitMQ service. |
| "Spring Boot requires declaring `spring-rabbit` explicitly too." | The starter already pulls in the required modules; only add a direct dependency when you have a clear reason. |
| "`@RabbitListener` is a feature of core `spring-amqp`." | The annotation and RabbitMQ listener execution infrastructure belong to `spring-rabbit`. |
| "Creating a `Queue` bean means the queue already exists on the broker." | An active declaration mechanism like `RabbitAdmin`, a live connection, and sufficient permissions are required. |
| "Using `RabbitTemplate` automatically sends to the right queue without losing messages." | You still need the right exchange, routing key, binding, delivery settings, confirms/returns, and error-handling design. |
| "Adding `@Transactional` makes the DB and RabbitMQ commit atomically together." | The two systems do not automatically participate in a shared atomic transaction; an appropriate consistency pattern like outbox is required. |
| "Using the newest version of each individual JAR is best." | Prefer a **compatible version set** managed by the Boot BOM or your project's dependency management process. |

## 10. Self-Check Exercises

**Scenario A.** A Spring Boot project needs to publish an `order.created` event to RabbitMQ. You only want to declare one primary dependency. What should you choose?

**Hint:** `spring-boot-starter-amqp`, with appropriate Spring Boot BOM/dependency management. Verify that the broker is running and connection settings are configured.

**Scenario B.** You can import `org.springframework.amqp.core.Queue`, but your IDE cannot find `org.springframework.amqp.rabbit.core.RabbitTemplate`. What should you check first?

**Hint:** The classpath may only contain `spring-amqp`; check for `spring-rabbit` or `spring-boot-starter-amqp` and inspect the dependency tree.

**Scenario C.** `RabbitTemplate.convertAndSend(...)` completes, yet the consumer does not receive the message. What is a sensible order of checks?

**Hint:** Check connection and broker → whether the exchange exists → routing key/binding → whether the queue received the message → publisher confirms/returns → listener status and errors. Do not assume that sending without throwing an exception proves a consumer processed it.

**Scenario D.** A consumer finishes processing successfully, yet the message is redelivered. Which library has a bug?

**Hint:** You cannot blame a library yet. Inspect acknowledgment timing, connection drops, listener exceptions, retry configuration, and business idempotency. Redelivery is a condition your system must be designed to handle safely.

## 11. Key Takeaways

- **`spring-amqp`** provides the **API contracts and models** for messages, exchanges, queues, bindings, and AMQP operations.
- **`spring-rabbit`** implements **communication with RabbitMQ**: `RabbitTemplate`, `RabbitAdmin`, `@RabbitListener`, listener containers, and RabbitMQ operational mechanisms.
- **`spring-boot-starter-amqp`** brings these libraries into Boot applications and leverages **auto-configuration**; it does not provide a RabbitMQ broker.
- Use **consistent dependency management**, verify resolved versions, and explicitly configure delivery confirmations, retries, dead-lettering, transactions, idempotency, and observability.
