# AmqpTemplate, RabbitOperations, and RabbitTemplate

## 1. Why are there three API names for sending messages?

In the **Message Publishing** chapter of the **SPRING_AMQP** module, a Java application needs to send data asynchronously via RabbitMQ: the producer creates an event, the exchange routes it using a routing key, the queue holds the message, and `@RabbitListener` consumes it. When writing code, you may encounter three names:

- `AmqpTemplate`
- `RabbitOperations`
- `RabbitTemplate`

They are **not three independent sending mechanisms**, nor are they **three different AMQP protocols**. They are **abstraction and implementation classes** in Spring AMQP, used at different dependency levels.

This lesson helps you answer: which interface should you inject, when do you need the concrete class, how does `send` differ from `convertAndSend`, when should you use request/reply, and why a publish call returning normally still does not guarantee successful business processing.

### Objectives

After completing this lesson, you will be able to:

1. Explain the relationship between `AmqpTemplate`, `RabbitOperations`, and `RabbitTemplate`.
2. Choose the appropriate dependency injection type for a service that only sends/receives messages or needs RabbitMQ-specific features.
3. Send raw AMQP messages with `send` and send Java objects via `convertAndSend`.
4. Distinguish between one-way sending, pull receive, `@RabbitListener`, and request/reply.
5. Configure Spring Boot with an exchange, queue, binding, and template call in a minimal working example.
6. Add publisher confirms/returns, correlation IDs, and failure handling to evolve it into a reliable system.

## 2. API relationship: interface, extended interface, implementation

```mermaid
classDiagram
    class AmqpTemplate {
        <<interface>>
        +send(...)
        +convertAndSend(...)
        +receive(...)
        +receiveAndConvert(...)
        +sendAndReceive(...)
        +convertSendAndReceive(...)
    }
    class RabbitOperations {
        <<interface>>
        +invoke(...)
        +convertAndSend(..., CorrelationData)
        +waitForConfirmsOrDie(...)
    }
    class RabbitTemplate {
        <<class>>
        +ConnectionFactory
        +MessageConverter
        +ConfirmCallback
        +ReturnsCallback
    }
    AmqpTemplate <|-- RabbitOperations
    RabbitOperations <|.. RabbitTemplate
```

How to read the diagram:

- **`AmqpTemplate`** is Spring AMQP's high-level interface defining common AMQP operations such as sending, receiving, payload conversion, and request/reply.
- **`RabbitOperations`** is an interface that **extends `AmqpTemplate`** with RabbitMQ-specific operations and overloads, such as correlation data and scoped operations.
- **`RabbitTemplate`** is the class that **implements `RabbitOperations`**, using the RabbitMQ Java client and `ConnectionFactory` to perform the actual operations.

In a given Spring AMQP version, interfaces may include additional methods or extend other auxiliary interfaces; the core dependency model remains:

```text
AmqpTemplate                  common AMQP abstraction
    ^
    |
RabbitOperations              RabbitMQ-specific operations
    ^
    |
RabbitTemplate                implementation using RabbitMQ client
```

### Importing the right namespace

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.amqp.rabbit.core.RabbitOperations;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
```

`AmqpTemplate` is not in the same package as `RabbitTemplate`, whereas `RabbitOperations` and `RabbitTemplate` both belong to `org.springframework.amqp.rabbit.core`.

**Important:** `RabbitTemplate` here communicates using **AMQP 0-9-1** via the RabbitMQ Java client. It does not automatically become an **AMQP 1.0** or **RabbitMQ Stream protocol** client when you upgrade the broker. To use another protocol, you must choose the corresponding client/API.

## 3. When should you inject AmqpTemplate?

`AmqpTemplate` is suitable when a service only needs general messaging APIs without depending on RabbitMQ-specific extension mechanisms.

Example:

```java
package com.example.publishing;

import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final AmqpTemplate amqpTemplate;

    public OrderEventPublisher(AmqpTemplate amqpTemplate) {
        this.amqpTemplate = amqpTemplate;
    }

    public void orderCreated(String orderId) {
        amqpTemplate.convertAndSend(
                "orders.events",
                "orders.created",
                orderId
        );
    }
}
```

This is **interface-based dependency injection**: the business class depends on the `AmqpTemplate` contract, while Spring Boot can provide the `RabbitTemplate` bean as the implementation.

Benefits:

- Reduces coupling of business classes to RabbitMQ-specific APIs.
- Easier to read: the service only needs general-purpose publish/receive operations.
- Easier to replace with an interface mock/stub in unit tests.
- Application code does not need to know about underlying connection, channel, or publisher callback management.

**Do not overinterpret this:** injecting the interface does not make the application automatically compatible with every AMQP broker. The actual configuration still uses `RabbitTemplate`, the RabbitMQ Java client, and that broker's capabilities.

### Pros and cons

| When using `AmqpTemplate` | Meaning |
| --- | --- |
| Only need `send`, `convertAndSend`, `receive`, basic request/reply | Usually sufficient |
| Want to make clear that the service depends on minimal APIs | Appropriate |
| Need overloads with `CorrelationData` | May need `RabbitOperations` |
| Need to configure `setConfirmCallback` or `setReturnsCallback` | Need access to `RabbitTemplate` |
| Need `invoke` to share a channel and wait for confirms | Use `RabbitOperations`/`RabbitTemplate` depending on API |

## 4. RabbitOperations: the interface when RabbitMQ-specific operations are needed

`RabbitOperations` extends `AmqpTemplate`. It lets a service keep programming against an interface while still using capabilities tied to `RabbitTemplate`.

For example, a publisher wants to attach a `CorrelationData` to track publisher confirms:

```java
package com.example.publishing;

import java.util.UUID;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitOperations;
import org.springframework.stereotype.Service;

@Service
public class ReliableOrderPublisher {

    private final RabbitOperations operations;

    public ReliableOrderPublisher(RabbitOperations operations) {
        this.operations = operations;
    }

    public CorrelationData publish(String orderId) {
        CorrelationData data =
                new CorrelationData(UUID.randomUUID().toString());

        operations.convertAndSend(
                "orders.events",
                "orders.created",
                orderId,
                data
        );

        return data;
    }
}
```

`CorrelationData` links a publish call to the broker's confirmation result. **Creating `CorrelationData` alone is not enough**: `CachingConnectionFactory`/Spring Boot must have publisher confirms enabled, and the application must observe the confirm result to know whether the broker acked or nacked.

For workloads that need to know **which publish was confirmed by the broker**, `RabbitOperations` is a more suitable abstraction level than `AmqpTemplate`.

### Scoped operations

`RabbitOperations` also supports `invoke(...)` with an `OperationsCallback` to execute a group of operations within a **dedicated channel scope**.

Illustrative example when you want to publish and then wait for broker confirms:

```java
operations.invoke(ops -> {
    ops.convertAndSend(
            "orders.events",
            "orders.created",
            "order-101"
    );
    ops.waitForConfirmsOrDie(10_000);
    return null;
});
```

This snippet requires **publisher confirms to be properly configured**. It demonstrates a RabbitMQ-specific operation that you would not have if the variable were declared only as `AmqpTemplate`. Do not use `invoke` for every publish out of habit: each channel scope and synchronous confirm wait has a cost; the choice should be based on throughput, latency, and desired delivery guarantees.

## 5. RabbitTemplate: the implementation communicating with RabbitMQ

In a Spring Boot application with the AMQP starter, `RabbitTemplate` is the most common implementation. It coordinates:

- **`ConnectionFactory`:** creates/provides connections and channels to RabbitMQ.
- **`MessageConverter`:** converts `String`, `byte[]`, or DTOs into an AMQP `Message` and vice versa.
- **Exchange/routing defaults:** stores the template's default exchange and default routing key when the caller does not pass them directly.
- **Publisher confirms/returns:** provides callbacks or result correlation when the corresponding features are enabled.
- **Request/reply:** sends requests, waits for replies, and tracks message correlation.
- **Retry, timeout, and transaction configuration:** serves specific scenarios with boundaries you need to understand.

Typically, `RabbitTemplate` is created as a **singleton bean** and used across multiple services/threads. The framework manages borrowing/returning channels through the connection factory. You should **not** manually share a single RabbitMQ Java client `Channel` across threads without proper synchronization, nor should you create a new `RabbitTemplate` per message.

### When to inject the concrete class?

When code needs methods/configurations available only on the implementation, you can inject `RabbitTemplate`:

```java
@Service
public class NotificationPublisher {

    private final RabbitTemplate rabbitTemplate;

    public NotificationPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String payload) {
        rabbitTemplate.convertAndSend(
                "notifications.events",
                "notifications.email",
                payload
        );
    }
}
```

However, if a service only calls `convertAndSend`, injecting `AmqpTemplate` usually expresses a smaller dependency. Choose based on the **actual APIs needed**, not on the "most popular" class name.

## 6. Quick selection table for the three dependency types

| Criterion | `AmqpTemplate` | `RabbitOperations` | `RabbitTemplate` |
| --- | --- | --- | --- |
| Kind | Interface | Interface extending `AmqpTemplate` | Implementation class |
| Abstraction level | Basic AMQP | AMQP + RabbitMQ-specific operations | Concrete operational/config API |
| Send `send`/`convertAndSend` | Yes | Yes | Yes |
| Receive `receive`/`receiveAndConvert` | Yes | Yes | Yes |
| Basic request/reply | Yes | Yes | Yes |
| Overloads with `CorrelationData` | Not a general core capability | Yes | Yes |
| Scoped operations `invoke` | No | Yes | Yes |
| Configure confirms/returns callbacks via setters | No | Usually not manipulated directly as on the class | Yes |
| Suitable for business services | When only basic APIs are needed | When RabbitMQ-specific APIs are needed | When implementation configuration/capabilities are needed |

**Practical rule:** prefer the **narrowest** type sufficient for the business logic. An application can inject `AmqpTemplate` in regular services, `RabbitOperations` in reliable publishers, and centralize `RabbitTemplate` configuration in a `@Configuration` class.

## 7. Sending API group: send and convertAndSend

### 7.1. `send(...)` sends an AMQP Message that already has body bytes

`send` accepts `org.springframework.amqp.core.Message`, which contains:

- `byte[] body`;
- `MessageProperties` such as content type, encoding, headers, delivery mode, and message ID.

Example:

```java
byte[] body = "order-101".getBytes(StandardCharsets.UTF_8);

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
props.setContentEncoding(StandardCharsets.UTF_8.name());
props.setMessageId("event-101");

Message amqpMessage = new Message(body, props);

amqpTemplate.send(
        "orders.events",
        "orders.created",
        amqpMessage
);
```

This example requires imports:

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
```

**When to use?** When you already have body bytes, must control AMQP properties precisely, or need to send messages in a specialized format such as binary/Protobuf with a custom codec.

`send` does not validate on your behalf that the body is valid JSON. If you set `contentType=application/json` when the body is not JSON, a JSON consumer may hit conversion errors.

### 7.2. `convertAndSend(...)` sends a Java object

For business code, the usual approach is:

```java
amqpTemplate.convertAndSend(
        "orders.events",
        "orders.created",
        "order-101"
);
```

The template uses a `MessageConverter`:

```mermaid
flowchart LR
    A["Java payload<br/>String or DTO"] --> B["MessageConverter<br/>toMessage()"]
    B --> C["AMQP Message<br/>body bytes + properties"]
    C --> D["RabbitTemplate<br/>publish(exchange, routingKey)"]
    D --> E["RabbitMQ<br/>exchange → queue"]
```

This approach saves boilerplate code but carries a **configuration responsibility**: producer and consumer must agree on the wire format. `SimpleMessageConverter` works well for `String`/`byte[]`; for DTOs across services, use a JSON converter and stable schema instead of relying on Java native serialization.

DTO example:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        int schemaVersion
) {}
```

Using `convertAndSend` with a DTO requires a converter such as Jackson JSON properly configured on the template; otherwise, you may run into `MessageConversionException` or an unexpected wire format.

### 7.3. Adding a MessagePostProcessor

You can add headers and metadata after the conversion step:

```java
amqpTemplate.convertAndSend(
        "orders.events",
        "orders.created",
        "order-101",
        message -> {
            message.getMessageProperties()
                    .setHeader("event-type", "orders.created");
            message.getMessageProperties()
                    .setMessageId("evt-101");
            return message;
        }
);
```

`MessagePostProcessor` does not determine the destination queue. The destination queue is still decided by **exchange + routing key + binding**. Those headers serve as application metadata or are used in other routing scenarios such as headers exchanges, depending on the topology.

### 7.4. Three common overloads and default values

```java
// 1. Explicitly specify exchange and routing key.
amqpTemplate.convertAndSend("orders.events", "orders.created", payload);

// 2. Use the template's default exchange, passing the routing key.
amqpTemplate.convertAndSend("orders.created.q", payload);

// 3. Use both the template's default exchange and default routing key.
amqpTemplate.convertAndSend(payload);
```

Note: in example 2, `orders.created.q` is the **routing key**. If the template is using the **default exchange** (`""`), RabbitMQ can route directly to the queue whose name matches the routing key because every queue is typically bound by the broker to the default exchange under its queue name.

In example 3, if the template has not set a default routing key, the default value may be an empty string. **Do not assume a payload automatically finds the right queue**; you must understand the exchange and routing key configured on the template.

Explicit **exchange and routing key** arguments passed to the method override the corresponding template defaults for that call.

### Routing is not the same as payload conversion

| Action | Deciding parameter/object |
| --- | --- |
| Convert `OrderCreatedEvent` into JSON bytes | `MessageConverter` |
| Set event type and ID | `MessagePostProcessor` / message properties |
| Choose the exchange receiving the message | `exchange` at publish time |
| Choose the destination queue | Exchange type + routing key + bindings |
| Determine consumer processing success | Listener + business logic + acknowledgement |
| Know whether the broker confirmed the publish | Publisher confirms; not the converter |

## 8. Receiving messages: receive, receiveAndConvert, and @RabbitListener

Both `AmqpTemplate` and `RabbitOperations` provide a **proactive receive (pull/polling)** API group:

```java
Message message = amqpTemplate.receive("orders.work.q");

Object payload = amqpTemplate.receiveAndConvert("orders.work.q");
```

- `receive(queueName)` returns an AMQP `Message` containing body bytes and properties; when the queue has no message, the result can be `null`.
- `receiveAndConvert(queueName)` uses `MessageConverter` to return the converted object.
- `RabbitTemplate`'s `receiveTimeout` affects how long a pull waits; in standard default configuration, a `receive` call does not wait indefinitely.

Null-check example:

```java
Object payload = amqpTemplate.receiveAndConvert("orders.work.q");

if (payload == null) {
    System.out.println("No message available to receive");
} else {
    System.out.println("Received: " + payload);
}
```

**`receive(...)` is not the primary approach for continuous workers.** Each poll is an active fetch by the application; continuous polling can be less efficient than a listener container, and its acknowledgement semantics differ from a manually configured `@RabbitListener`.

For consumers performing continuous asynchronous processing, Spring AMQP typically recommends:

```java
@RabbitListener(queues = "orders.work.q")
public void onOrder(String orderId) {
    System.out.println("Processing " + orderId);
}
```

The listener container maintains the consumer subscription and manages lifecycle/channels, prefetch, concurrency, and acknowledgement as configured. **Producer uses template** and **consumer uses listener** is the standard API pair; a template is not required on the consuming side.

## 9. Request/reply: sendAndReceive and convertSendAndReceive

Besides one-way event publishing, `AmqpTemplate` can support **request/reply (RPC over RabbitMQ)**:

```java
Object reply = amqpTemplate.convertSendAndReceive(
        "pricing.rpc",
        "pricing.calculate",
        "order-101"
);
```

Meaning:

1. The client sends a request to the exchange/routing key.
2. The template provides the appropriate reply-to/correlation mechanism.
3. The server receives the request, processes it, and emits a reply.
4. The template waits for the result or until `replyTimeout` expires.

Diagram:

```mermaid
sequenceDiagram
    participant A as Caller (AmqpTemplate)
    participant B as RabbitMQ
    participant C as @RabbitListener
    A->>B: convertSendAndReceive(request)
    B->>C: deliver request
    C->>C: business processing
    C-->>B: reply
    B-->>A: correlated reply
    Note over A: receive result or timeout
```

Example of a listener handling a request and returning a result:

```java
@Component
public class PricingHandler {

    @RabbitListener(queues = "pricing.requests.q")
    public String calculate(String orderId) {
        return "estimated-price-for-" + orderId;
    }
}
```

In a matching topology, the listener's return value can be used by Spring AMQP as the reply according to the request's reply-to information. The RPC producer requires the `pricing.rpc` exchange and a binding to `pricing.requests.q` with `pricing.calculate`; both sides also need compatible converters.

**Things to understand before using RPC:**

- `convertSendAndReceive` **blocks waiting** for a response; it is no longer a pure fire-and-forget model.
- On timeout, the return value may be `null` in default configuration; **a timeout does not prove the server has not processed the request**.
- RabbitMQ supports **direct reply-to**, and Spring AMQP can use it automatically when appropriate; you do not need to create a separate reply queue for a basic demo.
- Reply correlation must be handled accurately, especially if you configure a fixed reply queue manually.
- Retrying a request after a timeout can cause the server work to execute **twice**. Use a request ID/idempotency key if the operation has side effects.
- RPC does not completely replace HTTP/gRPC; choose based on latency, operational, and fault-tolerance requirements.

For long-running background processing or work that should be decoupled from the request lifecycle, prefer **one-way publishing and receiving result events** instead of holding a thread waiting on RPC for too long.

## 10. Spring Boot demo: configuring, sending, and receiving the first message

This example uses only basic AMQP APIs and `String` to focus on template differences. Use Java 17+, a compatible Spring Boot version, and a running RabbitMQ instance.

### 10.1. Run a local broker

```bash
docker run -d --name rabbitmq-publishing-demo \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

If RabbitMQ is already running on `localhost:5672`, you do not need a second container. The management UI (when the management plugin is enabled) is at `http://localhost:15672`; the default `guest/guest` credentials are only for local labs under default configuration.

### 10.2. Maven dependency

For a Spring Boot Maven project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

If using Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

The starter includes RabbitMQ integration and auto-configuration. With appropriate defaults, Spring Boot creates a `ConnectionFactory` and `RabbitTemplate` to inject into services.

### 10.3. application.yml

```yaml
spring:
  application:
    name: spring-amqp-publishing-demo
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
```

This configuration is for Spring Boot running **directly on the host machine**, with RabbitMQ exposed from Docker. If both run in two containers, you must use RabbitMQ's host/service name on the Docker network instead of `localhost` inside the application container.

### 10.4. Declare exchange, queue, and binding

Create `MessagingTopology.java` in package `com.example.publishing`:

```java
package com.example.publishing;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessagingTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "orders.created.q";

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderBinding(
            Queue orderQueue,
            DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

In a standard Spring Boot setup, `RabbitAdmin` declares these topology beans on the broker when connecting. `DirectExchange` performs an exact match between the routing key and the binding key.

### 10.5. Publisher injecting AmqpTemplate

Create `DemoPublisher.java`:

```java
package com.example.publishing;

import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final AmqpTemplate template;

    public DemoPublisher(AmqpTemplate template) {
        this.template = template;
    }

    public void publish(String orderId) {
        template.convertAndSend(
                MessagingTopology.EXCHANGE,
                MessagingTopology.ROUTING_KEY,
                orderId
        );
        System.out.println("[PUBLISH] requested: " + orderId);
    }
}
```

In standard Spring Boot AMQP auto-configuration, the injected implementation bean is a `RabbitTemplate`, while the service only depends on `AmqpTemplate`.

**Meaning of the log:** `[PUBLISH] requested` is not a publisher confirm; it only indicates that the call completed in application code without throwing a synchronous exception.

### 10.6. Consumer using @RabbitListener

Create `DemoListener.java`:

```java
package com.example.publishing;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoListener {

    @RabbitListener(queues = MessagingTopology.QUEUE)
    public void onMessage(String orderId) {
        System.out.println("[CONSUMER] received: " + orderId);
    }
}
```

In Spring listener container's `AUTO` acknowledge mode, the framework acks **after the listener finishes processing successfully**. Do not confuse this with `autoAck=true` at the RabbitMQ Java client level, which acknowledges immediately upon delivery.

### 10.7. Run the application

Create `PublishingApplication.java`:

```java
package com.example.publishing;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class PublishingApplication {

    public static void main(String[] args) {
        SpringApplication.run(PublishingApplication.class, args);
    }

    @Bean
    ApplicationRunner firstPublish(DemoPublisher publisher) {
        return args -> publisher.publish("order-101");
    }
}
```

Start from the project directory:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

Expected output is similar to:

```text
[PUBLISH] requested: order-101
[CONSUMER] received: order-101
```

Actual log order may vary because the listener processes asynchronously. Every time the application starts, `ApplicationRunner` publishes another new message.

You can open the RabbitMQ Management UI to inspect `orders.events`, the `orders.created` binding, queue `orders.created.q`, and the consumer count. If messages are processed very quickly, the queue may show `Ready=0`; that does not mean no message passed through the queue.

## 11. Changing the injected interface without changing send behavior

This is a simple experiment to recognize the relationship among the three APIs.

### Option A — Inject AmqpTemplate

```java
private final AmqpTemplate template;

public void publish(String id) {
    template.convertAndSend("orders.events", "orders.created", id);
}
```

### Option B — Inject RabbitOperations

```java
private final RabbitOperations operations;

public void publish(String id) {
    operations.convertAndSend("orders.events", "orders.created", id);
}
```

### Option C — Inject RabbitTemplate

```java
private final RabbitTemplate template;

public void publish(String id) {
    template.convertAndSend("orders.events", "orders.created", id);
}
```

When all three types resolve in Spring to the **same `RabbitTemplate` bean** and use the same exchange/queue/converter configuration, **a `convertAndSend` call is equivalent in sending semantics**.

The difference lies in the **APIs that code is allowed to call** and the **dependency level**:

- `AmqpTemplate`: only general AMQP APIs.
- `RabbitOperations`: adds RabbitMQ-specific capabilities.
- `RabbitTemplate`: gives direct access to implementation-specific configuration/lifecycle.

**Do not cast from `AmqpTemplate` to `RabbitTemplate` in every service** just to access more APIs. Choose the right dependency type or wrap RabbitMQ-specific logic inside a dedicated service.

## 12. Turning publishing into a reliable workflow

`RabbitTemplate` does not automatically guarantee a message reaches a consumer just because `convertAndSend` did not throw an error. Multiple milestones must be distinguished.

```mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant E as RabbitMQ exchange
    participant Q as Queue
    participant C as @RabbitListener
    P->>E: publish(exchange, routingKey, message)
    E->>Q: route by binding
    E-->>P: publisher confirm (ack/nack)
    Q->>C: deliver
    C->>C: business processing
    C-->>Q: consumer ack
```

### 12.1. Publisher confirms

A confirm reports that the broker has handled the publish according to the broker's confirmation conditions; it does **not** prove the consumer has finished processing.

Example Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
```

When the publisher uses `CorrelationData`, it can await or attach a callback/future to receive the result:

```java
CorrelationData data = new CorrelationData("event-101");

rabbitOperations.convertAndSend(
        "orders.events",
        "orders.created",
        "order-101",
        data
);

data.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        System.err.println("Confirm failed: " + error.getMessage());
    } else if (!confirm.isAck()) {
        System.err.println("Broker nack: " + confirm.getReason());
    } else {
        System.out.println("Broker confirmed event-101");
    }
});
```

This is an example of asynchronous confirm handling logic. You must ensure proper application lifecycle handling and a strategy to persist/track unconfirmed messages, especially if the process exits before the callback runs.

**A confirm ack does not prove the message reached the destination queue.** The exchange can accept the message even if the routing key matches no binding.

### 12.2. Publisher returns when a message is unroutable

You can enable:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`mandatory=true` together with publisher returns configuration lets you receive notification when a message is not routed to any queue and return conditions are met.

With `RabbitTemplate`, you can register a `ReturnsCallback` during configuration:

```java
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.printf(
            "Unroutable: exchange=%s key=%s reply=%s%n",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyText()
    );
});
```

The callback should be registered **once in bean configuration**, not re-registered on every publish; a template supports only one returns callback at a time. When multiple components need the information, use a centralized handler to dispatch events.

In systems using correlated confirms, `CorrelationData` can also support checking returned message details depending on the API version. Both **confirm and return** results should be checked before marking a publish as delivered to its destination.

### 12.3. Consumer ack and redelivery

After the broker places a message in a queue and delivers it to a listener, the consumer may:

- Process successfully, then ack.
- Throw an exception or lose connection before acking; the broker may redeliver depending on mode.
- Reject the message with requeue or send it to a dead-letter queue according to policy.

If a consumer has already written to the DB and then loses connection before acking, the message may be processed again. Therefore, **idempotency** by business ID is required; a payment command must not charge twice merely because a message was redelivered.

### 12.4. Retry and dead-letter are outside the scope of a template alone

You can configure retries when template publishing encounters connection errors and retries on the listener when processing fails, but those are **two distinct problems**.

| Error | Primary responsible side | Strategy |
| --- | --- | --- |
| Broker unreachable at publish time | Producer / RabbitTemplate | Bounded retry, backoff, keep job/outbox |
| Message is unroutable | Producer + topology | Publisher returns/alternate exchange, fix binding |
| Queue full and broker rejects publish | Producer + broker policy | Handle nack, backpressure, retry/outbox |
| Listener cannot deserialize JSON | Consumer/converter | Quarantine/DLQ; avoid infinite requeue |
| DB timeout after receiving | Consumer | Retry/backoff, DLQ when retries exhausted |
| Consumer crashes after DB write but before ack | Consumer + business DB | Idempotency/deduplication |

Do not choose "retry everything" without classifying errors. An invalid schema error will not fix itself after ten retries.

## 13. RabbitTemplate, @Transactional, and transaction boundaries

When service code has `@Transactional` for a database, that does **not automatically make** RabbitMQ publish operations part of the same DB transaction.

Example of a flawed expectation:

```java
@Transactional
public void createOrder(Order order) {
    orderRepository.save(order);
    rabbitTemplate.convertAndSend(
            "orders.events",
            "orders.created",
            order.getId()
    );
    // There is no guarantee that DB commit and RabbitMQ publish are atomic.
}
```

If publishing succeeds but the DB rolls back, consumers may observe an event for a non-existent order. If the DB commits while the broker loses connection, the event may never be emitted.

For business workflows requiring consistency, a common solution is the **transactional outbox**:

1. Within the **same DB transaction**, write the entity and an outbox record containing the event ID/payload.
2. After commit, a worker reads the outbox and publishes via RabbitMQ.
3. Track publisher confirms, mark the outbox record as sent, or perform bounded retries.
4. Consumers use the event ID for idempotent processing.

Spring AMQP also supports channel transactions and transaction synchronization configurations within certain limits, but those should not be treated as a distributed atomic transaction across a broker and arbitrary databases.

## 14. Thread, resource, and performance notes

### 14.1. Sharing RabbitTemplate is normal

A singleton `RabbitTemplate` is designed to be shared across many parts of the application. `CachingConnectionFactory` helps manage and cache connections and channels. You do not need to create a template per message; doing so increases pressure on the broker and resource management.

**Do not overuse manual channel operations**. If you need multiple publishes on a controlled channel, look at `RabbitOperations.invoke`; if you only publish independent events, `convertAndSend` is usually simpler and more appropriate.

### 14.2. MessageConverter and payload

For `String`, `SimpleMessageConverter` is usually enough. For DTOs, configure a JSON converter and compatible schemas between producer and consumer. The template does not know the business semantics of the body in advance:

- Content type and encoding must match the wire format.
- Avoid Java native serialization between services due to coupling and security risks.
- Do not log sensitive message data on errors.
- For large bodies, evaluate message size limits and memory/network impact; consider sending an ID/URI instead of the entire file.

### 14.3. Timeouts in request/reply differ from one-way publishing

- `replyTimeout` applies to waiting for a **reply** when calling `convertSendAndReceive`.
- `receiveTimeout` applies to **polling receive** operations.
- A reply timeout **does not indicate** that the broker did not receive the request or that the server did not process it.
- Publisher confirms have their own timing and handling mechanisms and should not be conflated with reply timeout.

## 15. Common errors and diagnostics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot inject `AmqpTemplate` | Missing starter, auto-configuration not applied, or broken custom config | Check `spring-boot-starter-amqp`, `RabbitTemplate` bean, connection factory |
| Multiple candidates when injecting interface | Application defines multiple template beans | Use `@Qualifier` or `@Primary` appropriately |
| `RabbitOperations` lacks callback setters | Setters belong to the `RabbitTemplate` implementation API | Register callbacks in `RabbitTemplate` config, or structure a wrapper service |
| `convertAndSend` succeeds but consumer does not receive | Wrong exchange/routing/binding, different vhost, consumer not running | Inspect topology, confirms, returns, and queues |
| `NOT_FOUND - no exchange` | Exchange not declared or misspelled name | Check `RabbitAdmin`, actual broker exchanges, and broker permissions |
| Sending DTO throws converter error | JSON converter not configured or schema mismatch | Check `MessageConverter` on both template and listener |
| `receive` returns `null` | Queue empty or timeout elapsed | Check Ready count, other consumers, `receiveTimeout` |
| `convertSendAndReceive` returns `null` | Reply timeout, server error, or misrouted/uncorrelated reply | Check RPC listener, reply-to/correlation, logs, and timeout |
| Publisher gets confirm ack but destination queue is empty | Message is unroutable, or consumer already consumed it very quickly | Check publisher returns, bindings, and delivery/ack rates |
| Message processed multiple times | Redelivery/retry or publisher resending after timeout | Use event ID, publisher correlation, and idempotency |
| Client gets connection refused | Broker not running, wrong host/port, or container connecting to wrong address | Check `localhost:5672`, Docker network, and broker logs |

## 16. Self-check exercises

### Exercise 1 — Choose the interface

A service only needs to publish `OrderCreated` using `convertAndSend`. Which dependency should be declared? **`AmqpTemplate`** is usually sufficient. If it needs to pass `CorrelationData` and receive per-message confirms, consider **`RabbitOperations`**.

### Exercise 2 — Use the default exchange

Create queue `tasks.email.q`. Try:

```java
amqpTemplate.convertAndSend("tasks.email.q", "email-job-1");
```

Condition: the template is using the **default exchange**. Explain why a routing key equal to the queue name can deliver the message to `tasks.email.q` without declaring a separate exchange.

### Exercise 3 — send or convertAndSend?

You receive Protobuf data already serialized into `byte[]` and must set a specific content type. You should use `send` to control the `Message` and its properties, or configure an appropriate converter. If you have a Java DTO and a configured JSON converter, `convertAndSend` is usually more natural.

### Exercise 4 — Three kinds of outcomes

A producer publishes a message with a wrong routing key; the listener does not receive it. Determine:

1. Why can `convertAndSend` not throw an exception yet still fail routing?
2. Which question does a publisher **confirm** answer?
3. Which question does a publisher **return** answer?
4. Which question does a **consumer ack** answer?

### Exercise 5 — Waiting for reply and deduplication

An RPC `convertSendAndReceive` call times out after a few seconds. Should the caller immediately resend a charge command? No, unless an **idempotency key/state-checking logic** is in place, because the server may have already completed the command before the reply was lost or delayed.

## 17. Key takeaways

- **`AmqpTemplate`:** basic interface for sending, receiving, and request/reply.
- **`RabbitOperations`:** interface extending `AmqpTemplate` with RabbitMQ-specific APIs such as correlation data and scoped operations.
- **`RabbitTemplate`:** class implementing `RabbitOperations`, using the RabbitMQ connection factory/client and providing concrete configuration capabilities.
- **`send`** uses a prepared `Message` with body bytes; **`convertAndSend`** uses a `MessageConverter` to turn a Java object into an AMQP message.
- **`receive`/`receiveAndConvert`** are pull APIs; for long-lived asynchronous workers, `@RabbitListener` is usually a better fit.
- **`sendAndReceive`/`convertSendAndReceive`** are used for request/reply with timeouts; they do not guarantee "exactly-once RPC execution".
- **A returned publish call is not a broker confirm, and a broker confirm is not a consumer ack.** You need routing visibility via returns, retry handling, DLQs, and idempotency for a reliable system.

In code design, **inject the narrowest abstraction that suffices**, and centralize `RabbitTemplate` configuration in one place. For reliability, combine exchange/queue/binding design, publisher confirms/returns, `@RabbitListener` acknowledgements, retries/dead-lettering, transactions/outbox, and end-to-end monitoring according to business requirements.

### Official documentation

- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html)
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#_correlated_publisher_confirms_and_returns)
- [Spring AMQP — API RabbitOperations](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitOperations.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
