# Role of the Listener Container in the Receive, Process, and Acknowledge Flow

When writing a `@RabbitListener` method, developers usually only see a few lines of Java: receive an object, call a business service, and return. However, for that method to be invoked, Spring AMQP needs a long-lived component that connects to RabbitMQ, registers a consumer, receives deliveries, converts data, dispatches work, handles exceptions, and acknowledges messages with the broker. That component is the **listener container**.

This article belongs to the **Listener container** chapter of the **SPRING_AMQP** module. It places the listener container within the RabbitMQ integration flow alongside `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, while explaining ACK/NACK, retry, dead-lettering, transactions, and observability to build reliable asynchronous processing.

> **Key takeaway:** `@RabbitListener` describes the **handler method**; the listener container manages the **consumer and message consumption lifecycle**; the RabbitMQ queue stores/distributes messages; and the business handler decides what counts as **successful processing**.

After studying this lesson, you will be able to:

1. Describe the path from `RabbitTemplate.convertAndSend(...)` to `@RabbitListener`, including the roles of the exchange, binding, queue, and listener container.
2. Distinguish between `@RabbitListener`, listener endpoint, listener container factory, container instance, and `RabbitListenerEndpointRegistry`.
3. Explain delivery reception, channel usage, message conversion, handler invocation, and ACK/NACK.
4. Distinguish between `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE` without confusing them with broker auto-ack.
5. Choose concurrency, prefetch, and container type appropriate for load, latency, and backpressure.
6. Predict what happens when a handler succeeds, fails, loses connection, or when the application shuts down.
7. Organize retry, dead-lettering, idempotency, publisher confirms, and observability according to the proper layer of responsibility.

## 1. What Problem Does the Listener Container Solve?

Suppose Order Service publishes an `order.created` event. Inventory Service needs to receive the event and reserve stock in the database.

If you manually write a loop calling `RabbitTemplate.receive(...)`, the application has to decide when to poll, how many workers to run, when to stop, what happens when the connection drops, and how to handle post-receive errors. For a consumer running 24/7, these responsibilities quickly become complex.

Spring AMQP uses a **listener container** to maintain consumers and invoke business code when messages arrive.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] -->|"order.created"| X{"orders.direct<br/>DirectExchange"}
    X -->|"binding key = order.created"| Q[("orders.created.q")]
    subgraph S["Inventory Service / Spring AMQP"]
      LC["Listener container<br/>connection, channel, consumer"]
      MC["Message conversion<br/>payload → Java"]
      H["@RabbitListener<br/>handle(orderId)"]
      LC --> MC --> H
      H -. "success / failure" .-> LC
    end
    Q -->|"RabbitMQ delivery"| LC
    LC -. "ACK / NACK" .-> Q
```

The diagram groups the consumer components together for clarity; in the actual protocol, ACK/NACK is sent over the **AMQP channel to the broker**, not as a direct Java call on a queue object.

A listener container is typically responsible for:

- Creating and maintaining consumers attached to the specified queues.
- Acquiring connections/channels from the Spring AMQP infrastructure.
- Applying concurrency, prefetch, and acknowledgement settings.
- Receiving messages delivered by the broker.
- Converting AMQP messages into the objects or parameters required by the handler.
- Invoking the handler method and classifying the result as success or failure.
- Sending ACK/NACK or coordinating retry/requeue policies when configured.
- Recovering from certain connection errors, consumer cancellations, or temporarily unavailable queues according to the container's strategy.
- Emitting lifecycle events, logs, and metrics for application observability.

**The container does not inherently know business criteria** such as "inventory was deducted accurately" or "the invoice was received by the customer." It can only rely on whether the handler returns normally, throws an exception, or uses a supported asynchronous result mechanism.

## 2. Components That Make Up @RabbitListener

When your code has:

```java
@RabbitListener(queues = "orders.created.q")
public void handle(String orderId) {
    inventoryService.reserve(orderId);
}
```

we are using an ecosystem composed of multiple objects:

| Component | Responsibility | Is it a RabbitMQ queue? |
|---|---|---|
| `@RabbitListener` | Marks a method to be registered as a message listener endpoint | No |
| Listener endpoint | Describes the handler, queue, listener ID, and configuration metadata | No |
| `RabbitListenerContainerFactory` | Creates a configured container for the endpoint | No |
| Listener container instance | Runs consumers, manages connections, deliveries, and ACK/NACK | No |
| `RabbitListenerEndpointRegistry` | Tracks containers created from listener endpoints; allows lookup/start/stop | No |
| `ConnectionFactory` | Provides RabbitMQ connections | No |
| `RabbitAdmin` | Declares topology including exchanges, queues, and bindings when configured | No |
| `Queue` on the broker | Stores routed messages and distributes them to consumers | **Yes** |

### 2.1. From Annotation to Actual Consumer

When the application starts with Rabbit listener support enabled, Spring processes `@RabbitListener` annotations, registers endpoints, and asks a container factory to create listener containers.

```mermaid
flowchart TD
    A["@RabbitListener method"] --> B["Annotation processing<br/>register listener endpoint"]
    B --> C["RabbitListenerContainerFactory"]
    C --> D["Listener container instance"]
    D --> E["ConnectionFactory / Channel"]
    E --> F["RabbitMQ consumer<br/>registered on queue"]
    F --> G["Broker delivers message"]
    G --> H["Convert data + invoke handler"]
    H --> I["ACK / reject / retry<br/>by mode and policy"]
```

The container is managed by the Spring application lifecycle. On startup, it can automatically start consumers; on shutdown, the container stops accepting new deliveries and finishes in-flight deliveries according to the appropriate shutdown configuration.

**Do not manually create consumers with `basicConsume(...)` on the same channel that the container manages.** Both mechanisms would compete for ownership of the channel, delivery tags, and acknowledgements.

### 2.2. Annotations Do Not Automatically Create Queues

`@RabbitListener(queues = "orders.created.q")` points to the name of the queue that the listener wants to consume from. This simple annotation **does not by itself guarantee that the queue has been created**.

Queues can be created via:

- Spring AMQP `Queue`, `Exchange`, and `Binding` beans for `RabbitAdmin` to declare.
- RabbitMQ infrastructure/deployment tooling.
- Topology-declaring annotations such as `@QueueBinding` when properly configured.

If the queue does not exist, or the application connects to the wrong vhost or uses an account lacking permissions, the container may fail to start consumers as expected. Investigating topology is the first step before assuming the handler has a bug.

## 3. Detailed Receive, Process, and Acknowledge Flow

A message is published to an exchange, routed by the broker to a queue, and delivered to a consumer belonging to the listener container.

```mermaid
sequenceDiagram
    participant P as Publisher / RabbitTemplate
    participant X as RabbitMQ exchange
    participant Q as RabbitMQ queue
    participant L as Listener container
    participant H as Business handler
    P->>X: Publish(exchange, routingKey, payload)
    X->>Q: Route according to binding
    X-->>P: Publisher confirm (if enabled)
    L->>Q: Register consumer + QoS/prefetch
    Q->>L: Deliver(message, deliveryTag)
    L->>L: Convert payload, resolve method arguments
    L->>H: Invoke @RabbitListener
    alt Handler succeeds
        H-->>L: Return normally
        L-->>Q: Consumer ACK (AUTO)
    else Handler throws error
        H-->>L: Exception
        L-->>Q: Retry or reject/NACK per configuration
    end
```

The diagram uses an arrow from the container to the queue to represent "register consumer" and an ACK arrow back to the broker. At the AMQP level, both travel over the channel. Publisher confirm and consumer ACK are **not the same signal**.

### 3.1. The Delivery Reception Step

The broker delivers messages routed to the queue to a consumer, subject to connection state, prefetch, and consumer readiness. A delivery carries the body bytes and metadata such as `deliveryTag`, headers, content type, redelivered flag, exchange, and routing key.

The container maintains channels used to receive those deliveries. If a container has multiple consumers, each consumer typically has a corresponding framework-managed channel.

### 3.2. The Conversion and Handler Invocation Step

Before invoking:

```java
public void handle(OrderCreatedEvent event)
```

Spring must convert `byte[]` together with message properties into the appropriate Java object. Spring AMQP converters, the listener adapter, and argument resolution participate in this step.

If the JSON is invalid, type headers do not match, or the payload cannot be converted, an error can occur **before the code inside `handle(...)` even runs**. Therefore, a queue with messages and a registered listener can still experience failed deliveries due to the converter.

### 3.3. The Result Acknowledgement Step

When the handler finishes:

- If the mode is `AUTO`, the container acknowledges based on the handler outcome and configured policy.
- If the mode is `MANUAL`, the application is responsible for ACK/NACK using the channel and delivery tag.
- If the mode is `NONE`, the broker does not wait for a consumer ACK under auto-ack mode.

Exception handling, retry, requeue, or dead-lettering depends on the mode and configuration, **not merely on having the `@RabbitListener` annotation**.

## 4. Three Acknowledgement Modes: AUTO, MANUAL, NONE

This is the most important part for avoiding message loss or duplicate processing.

| Spring Mode | Who acknowledges? | When handler succeeds | When handler fails | Suitable for |
|---|---|---|---|---|
| `AUTO` | Spring listener container | Container ACKs per mode/config | Container applies error handler, retry, reject/requeue | Most synchronous handlers |
| `MANUAL` | Handler or supported async mechanism | Application sends `basicAck` | Application must decide `basicNack`/`basicReject` or supported strategy | Fine-grained ACK control needed |
| `NONE` | Broker auto-ack, no consumer ACK waited | No manual ACK | Message may not be redelivered solely because the handler failed | Scenarios accepting delivery loss risk |

### 4.1. AUTO Is Not Broker Auto-Ack

Spring's name `AUTO` is easy to misinterpret. In `AcknowledgeMode.AUTO`, the container generally **does not use broker no-ack**: it receives the delivery, waits for the handler to process it, and sends an ACK upon success.

Conversely, `AcknowledgeMode.NONE` means the broker does not wait for a consumer ACK for the delivery. If the handler fails after the broker considers the message delivered, there is no failed ACK mechanism for RabbitMQ to automatically redeliver that message.

**Do not describe `AUTO` as "the broker automatically ACKs right after sending."** That is a confusion between Spring's terminology and AMQP-level auto acknowledgement.

### 4.2. AUTO on Success

Example:

```java
@RabbitListener(queues = "orders.created.q")
public void onMessage(String orderId) {
    inventoryService.reserve(orderId);
}
```

In AUTO mode:

1. The container receives the delivery.
2. The handler is invoked.
3. `inventoryService.reserve(...)` finishes without throwing an exception.
4. The container sends an ACK according to its configuration.

If the handler **catches and swallows an error** and returns normally, the container may treat it as a success and ACK, even though the business work is incomplete:

```java
// Anti-pattern: logging and swallowing the error makes the container believe it succeeded.
@RabbitListener(queues = "orders.created.q")
public void unsafe(String orderId) {
    try {
        inventoryService.reserve(orderId);
    } catch (Exception failure) {
        System.err.println(failure.getMessage());
        // Not rethrown; handler returns normally.
    }
}
```

For critical processing, you must classify errors and report the outcome to the container through an intentional mechanism.

### 4.3. AUTO When the Handler Fails

If the handler throws an exception, the container passes the error through Spring AMQP's error-handling mechanism. Depending on configuration, there may be internal retries, reject/NACK with `requeue=true`, reject with `requeue=false`, or a custom error handler.

Several details need to be distinguished:

- Depending on configuration, ordinary exceptions may lead to **requeue**, causing the message to be redelivered.
- `AmqpRejectAndDontRequeueException` signals a request **not to requeue** within the appropriate error-handling mechanism.
- Data conversion errors classified by Spring as fatal in the default error handler can be rejected without requeue, even when the handler never ran.
- If the queue has a dead-letter exchange and the message is rejected without requeue, the broker can route the message to the DLX/DLQ.
- If there is no suitable DLX/binding, a message rejected without requeue may be discarded.

**Do not assume "throwing an exception = automatically retry three times then move to DLQ."** Retry count, backoff, DLX, and rejection behavior are separate configurations.

### 4.4. MANUAL and the Delivery Tag

With `MANUAL`, the handler can receive the RabbitMQ Java client `Channel` alongside Spring AMQP's `Message`:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        queues = "orders.created.q",
        ackMode = "MANUAL")
public void process(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    String orderId = new String(
            message.getBody(), StandardCharsets.UTF_8);

    try {
        processOrder(orderId);
        channel.basicAck(tag, false);
    } catch (IllegalArgumentException invalid) {
        channel.basicNack(tag, false, false);
    }
}
```

This is an **illustrative method** that needs to be placed inside a Spring bean with `processOrder(...)` defined. Do not run an AUTO listener concurrently on the same queue if you want to accurately test the MANUAL scenario.

Three rules:

1. `deliveryTag` is only meaningful on the **channel that delivered the message**. Sending an ACK on a different channel can cause a protocol error.
2. `basicAck(tag, false)` ACKs **a single delivery**. Setting `multiple=true` ACKs a range of unacknowledged deliveries up to that tag on the same channel, which is error-prone under concurrent processing.
3. After sending ACK/NACK successfully, **do not acknowledge the same delivery again**. Double ACK or an invalid tag can cause the broker to close the channel.

The channel passed into the listener is managed by the container: **never call `channel.close()`** inside the handler. If ACK/NACK throws a connection error, whether the broker received the ACK may be uncertain.

### 4.5. NONE and the Risk of Delivery Loss

In `NONE` mode, the broker treats the message as delivered under no-ack mode without waiting for a consumer ACK after processing. If the consumer crashes or the handler throws an exception, that delivery generally cannot be recovered by the broker based on a missing ACK, because the broker does not retain unacknowledged state for it.

Choose this mode only when business requirements genuinely tolerate losing deliveries, such as certain data that can be easily regenerated. For orders, payments, and events that cannot be lost, `AUTO` or `MANUAL` is usually the more justified choice.

## 5. Listener Container Factory: Where Consumer Behavior Is Defined

Container properties such as consumer count, prefetch, and ACK mode should be configured deliberately. Spring AMQP has two common implementations:

- **`SimpleMessageListenerContainer` (SMLC)**, created via `SimpleRabbitListenerContainerFactory`.
- **`DirectMessageListenerContainer` (DMLC)**, created via `DirectRabbitListenerContainerFactory`.

Both serve long-lived consumers, but differ in how they use threads, receive deliveries, and configure certain concurrency properties.

| Aspect | Simple listener container | Direct listener container |
|---|---|---|
| Concurrency configuration | `concurrentConsumers` and `maxConcurrentConsumers` | `consumersPerQueue` |
| Message dispatch model | Uses a container model with consumer tasks and internal queues | Invokes the listener closer to the RabbitMQ client's dispatch thread |
| Prefetch/ACK | Yes | Yes |
| Dynamic consumer scaling | Has SMLC-specific scaling mechanisms/properties | Different scaling configuration, based on consumers per queue |
| Runs `@RabbitListener` | Yes | Yes |
| When to use | Common default choice, easy to tune concurrency | When a direct dispatch model is desired and benchmarked as appropriate |

Neither container type is **always faster** across all workloads. Latency, throughput, and CPU also depend on handler duration, the database, queue count, connection/channel count, prefetch, and broker resources.

### 5.1. Configuring the Simple Container with Spring Boot

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: true
```

Meaning:

- `concurrency: 2`: starts with two consumers in the illustrative configuration.
- `max-concurrency: 4`: allows scaling up to four consumers via the container mechanism.
- `prefetch: 10`: limits the number of unacknowledged deliveries the broker can send ahead to each consumer under the applied QoS rules.
- `acknowledge-mode: auto`: when the handler finishes normally, the container ACKs.
- `default-requeue-rejected: true`: errors rejected along the default path can be requeued; special exceptions, error handlers, and other policies can alter the outcome.

**Warning:** if a handler always throws the same exception and messages are continuously requeued, there is a risk of a **hot redelivery loop**. For important data, you need bounded retries, backoff, and a DLQ.

### 5.2. Configuring the Direct Container

Another configuration for DMLC:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 10
        acknowledge-mode: auto
```

When switching `listener.type`, `simple.*` properties do not automatically become equivalent `direct.*` properties. You must use the property group matching the container type.

### 5.3. Creating a Named Factory

When groups of listeners require distinct policies, you can create separate container factories. For example, if a factory is registered with the bean name `inventoryListenerFactory`:

```java
@RabbitListener(
        queues = "orders.created.q",
        containerFactory = "inventoryListenerFactory")
public void handle(String orderId) {
    // ...
}
```

The name in `containerFactory` is a **Spring bean name**, not a RabbitMQ exchange or queue. Creating a factory requires configuring an appropriate `ConnectionFactory` and converter; avoid referencing a bean name without declaring the bean.

If `containerFactory` is omitted, Spring typically uses the default factory configured for annotation listeners. Spring Boot can pre-create a factory depending on auto-configuration conditions and the selected container type.

## 6. End-to-End Example: Producer, Topology, and Listener Container

The hands-on lab below shows exactly what the container does when a handler succeeds or throws an exception. It uses one main queue and one DLQ for verification.

### 6.1. Preparing RabbitMQ

On a machine with Docker, start a demo broker:

```bash
docker run -d --rm --name rabbitmq-listener-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

- AMQP: `localhost:5672`.
- RabbitMQ Management: `http://localhost:15672`.
- Lab credentials: `demo` / `demo-local-only`.

Do not use these credentials in production. If an existing broker already occupies those two ports, use your existing broker or reconfigure the ports.

### 6.2. Dependencies by Spring Boot Version

With **Spring Boot 4.2.x**, RabbitMQ AMQP 0-9-1 uses:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

With **Spring Boot 3.x or 4.0–4.1**, replace the RabbitMQ starter above with `spring-boot-starter-amqp`. In Spring Boot 4.2, the name `spring-boot-starter-amqp` is for a different AMQP 1.0 integration; do not pick it just because the name resembles older projects. Choose **the single** starter matching your project's Boot version.

To stay focused on lifecycle, the example uses a `String` message body. Systems using JSON DTOs must configure an AMQP message converter on both producer and consumer, along with schema versioning and type mapping.

### 6.3. application.yml

Use simple listener mode and two consumers:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        acknowledge-mode: auto
```

Enabling publisher confirms/returns extends producer observability. To actually determine whether the broker ACKed or returned a message, the application must also monitor callback results or `CorrelationData`; YAML settings alone do not build a reliable state machine.

### 6.4. Declaring a Queue with DLX to Observe Failures

Create `ListenerLabTopology.java` in a package scanned by `@SpringBootApplication`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerLabTopology {
    public static final String EXCHANGE = "listener.orders.direct";
    public static final String QUEUE = "listener.orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    public static final String DEAD_EXCHANGE = "listener.orders.dlx";
    public static final String DEAD_QUEUE = "listener.orders.dead.q";
    public static final String DEAD_ROUTING_KEY = "order.created.dead";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DEAD_EXCHANGE, true, false);
    }

    @Bean
    Queue createdQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_ROUTING_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_ROUTING_KEY);
    }
}
```

There are two routes:

```mermaid
flowchart LR
    P["Order Publisher"] -->|"order.created"| X{"listener.orders.direct"}
    X --> Q[("listener.orders.created.q")]
    Q -->|"handler processes"| L["@RabbitListener<br/>AUTO / MANUAL"]
    Q -. "reject, requeue=false" .-> DX{"listener.orders.dlx"}
    DX -->|"order.created.dead"| DLQ[("listener.orders.dead.q")]
```

The dashed line illustrates dead-lettering; it does not happen for every message. A dead-letter condition must occur and the DLX/binding topology must be valid. In production environments, consider using RabbitMQ policies to manage DLX when flexible changes are needed, rather than hardcoding every x-argument onto an active queue.

### 6.5. Producer with RabbitTemplate

Create `ListenerLabPublisher.java`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ListenerLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ListenerLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
                ListenerLabTopology.EXCHANGE,
                ListenerLabTopology.ROUTING_KEY,
                orderId
        );
    }
}
```

The producer does not need to know how many threads the consumer container has, what its prefetch is, or what its ACK mode is. The producer only knows the exchange, routing key, and payload. RabbitMQ uses bindings to route the message into the queue.

### 6.6. Default Listener: AUTO ACK

Create `OrderAutoAckListener.java`:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Profile("!manual-ack")
@Component
public class OrderAutoAckListener {

    @RabbitListener(
            id = "ordersAutoListener",
            queues = ListenerLabTopology.QUEUE)
    public void handle(String orderId) {
        if (orderId.startsWith("bad-")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order: " + orderId);
        }

        System.out.printf("[%s] processed order=%s%n",
                Thread.currentThread().getName(), orderId);
    }
}
```

With the default profile, the AUTO listener is active and the MANUAL listener in the next section is inactive.

- `order-101`: the handler returns normally; the container ACKs.
- `bad-102`: the handler throws `AmqpRejectAndDontRequeueException`; under Spring AMQP's appropriate error-handling mechanism, the container rejects without requeue. If the DLX/DLQ exist and are bound properly, the broker can route the message to the DLQ.

**Do not use this exception to treat every error as permanent.** Database timeouts, transient connection drops, or rate limits require a different retry/backoff policy rather than sending straight to the DLQ.

### 6.7. MANUAL Listener for Comparison

Create `OrderManualAckListener.java`:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Profile("manual-ack")
@Component
public class OrderManualAckListener {

    @RabbitListener(
            id = "ordersManualListener",
            queues = ListenerLabTopology.QUEUE,
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        if (orderId.startsWith("bad-")) {
            channel.basicNack(tag, false, false);
            return;
        }

        // Minimal example: replace with a business transaction with idempotency.
        System.out.println("MANUAL processed " + orderId);
        channel.basicAck(tag, false);
    }
}
```

In the `manual-ack` profile, `OrderAutoAckListener` is not created; the MANUAL listener is activated. Thus the lab has **one listener type active at a time**.

Note:

- `Message` is passed into the handler with metadata, including the delivery tag.
- `channel.basicAck(tag, false)` sends an ACK for a single delivery.
- `channel.basicNack(tag, false, false)` requests no requeue, suitable for inspecting the DLQ in the demo when the topology is complete.
- Do not call `channel.close()`. The channel is owned by the listener container.
- In production, `basicAck/basicNack` can fail; you need monitoring, duplicate protection, and a design for handling uncertain ACK outcomes.

### 6.8. REST Endpoint to Publish Messages

Create `ListenerLabController.java`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ListenerLabController {
    private final ListenerLabPublisher publisher;

    public ListenerLabController(ListenerLabPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/lab/orders/{orderId}/created")
    public ResponseEntity<Void> send(@PathVariable String orderId) {
        publisher.publish(orderId);
        return ResponseEntity.accepted().build();
    }
}
```

Run the Spring Boot application with `@SpringBootApplication` in the same package or an appropriate parent package. Try these requests in order:

```bash
curl -X POST http://localhost:8080/lab/orders/order-101/created

curl -X POST http://localhost:8080/lab/orders/bad-102/created
```

Expected outcome:

- `order-101` is processed and ACKed by the listener. If the listener runs quickly, ready queue count usually returns to 0.
- `bad-102` is rejected without requeue and can appear in `listener.orders.dead.q`, provided the DLX is declared/bound properly.
- There is no handler for the DLQ in the demo so learners can observe the message in the dead-letter queue.

To test manual acknowledgement, restart the application with the `manual-ack` profile and send two more events:

```bash
java -jar app.jar --spring.profiles.active=manual-ack
```

The name `app.jar` is illustrative; use your project's actual JAR name. Do not run two instances concurrently with the two profiles if you want to compare ACKs in a "one listener at a time" manner.

## 7. Concurrency, Prefetch, and Processing Limits

Listener containers often manage multiple consumers to increase message processing capacity. However, increasing concurrency does not mean throughput scales linearly: the handler, database, downstream HTTP services, and broker resources also have limits.

### 7.1. Concurrency vs. In-Flight Unacknowledged Messages

Suppose SMLC has:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 3
        prefetch: 10
```

A rough estimate is up to about **3 × 10 = 30 unacknowledged deliveries** distributed by the broker across the three consumers under how the prefetch limit is applied. This is not an exact guarantee at every instant; batching, ACK mode, concurrency changes, and QoS settings can affect it.

| Parameter | What it adjusts | Risk when set too high |
|---|---|---|
| Concurrency | Number of concurrent consumers | Increases DB pressure, contention, and channel/thread count |
| Prefetch | Number of deliveries that can be sent ahead before ACK | Many messages sit unacknowledged, increasing memory usage and unfairness |
| Batch size / batch processing | Number of messages grouped for processing/acknowledgement per config | Harder to isolate per-message failures and wait times |
| Handler timeout | Business deadline designed by the application | Unmanaged timeouts can hold deliveries for too long |

**Prefetch does not mean the container spawns an extra thread per message.** It only controls how many deliveries the broker can send before receiving the corresponding ACK.

### 7.2. Multiple Consumers on the Same Queue

When three instances or three consumers listen to `orders.created.q`, they usually act as **competing consumers**. One delivery is given to one consumer at a time, not broadcast to all three.

If three independent services need to receive `order.created`, create **three separate queues** with appropriate routing-key bindings rather than having three different handler types read from one queue.

### 7.3. Business Completion Order Is Not Guaranteed

Even if the producer sends `order-1` then `order-2`, with multiple consumers:

- Consumer A may receive `order-1` and process it slowly.
- Consumer B may receive `order-2` and commit first.
- Messages can be redelivered after errors, altering the observed order.

If strict processing order is required for the same order, you must design partitioning/sharding keys, consumer counts, sequence/version validation, or appropriate business logic; simply increasing concurrency is not safe by default.

## 8. Listener Container and Lifecycle Management

A listener container is a long-running component, typically with these states:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Starting : Application startup / start()
    Starting --> Running : consumer registered successfully
    Running --> Recovering : connection/channel/consumer error
    Recovering --> Running : reconnect and re-register
    Running --> Stopping : stop() / shutdown
    Recovering --> Stopping : shutdown
    Stopping --> Stopped : shutdown complete
    Stopped --> Starting : start()
```

The diagram is a conceptual model; actual states, events, and retries depend on the container implementation, connection factory, and recovery configuration.

### 8.1. Application Startup and Shutdown

When the Spring context starts, listener containers can auto-start; when the context closes, Spring requests them to stop. During shutdown, consider:

- Are there messages already delivered but not yet ACKed?
- Will long-running handlers finish before the channel closes?
- Is there a reasonable graceful shutdown timeout?
- Does the container accept new messages while the application is shutting down?
- On a forced kill, how will unacknowledged messages be redelivered by the broker?

**Never call `System.exit(0)` or close the RabbitMQ channel directly inside a handler** to stop a consumer. Abrupt termination can cause redeliveries and leave business state out of sync.

### 8.2. Looking Up a Listener via the Registry

Set an ID on the annotation:

```java
@RabbitListener(
        id = "ordersAutoListener",
        queues = ListenerLabTopology.QUEUE)
public void handle(String orderId) {
    // ...
}
```

The application can look up the container via `RabbitListenerEndpointRegistry`:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerOperations {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerOperations(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopOrderListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersAutoListener");
        if (container != null) {
            container.stop();
        }
    }

    public void startOrderListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersAutoListener");
        if (container != null) {
            container.start();
        }
    }
}
```

This is a lifecycle-management example; **do not expose an unauthenticated public HTTP endpoint** allowing anyone to stop consumers. In the MANUAL profile, the listener ID is different, so look up the ID of the active listener.

Stopping a container does not delete the queue. Messages already routed by the broker to the queue remain ready and wait until a consumer becomes active again, subject to TTL, queue length, and retention limits.

### 8.3. Deleted Queues or Interrupted Connections

If a queue is deleted, a broker node disconnects, or permissions change, the container has mechanisms to detect the issue and attempt recovery per configuration. However, not all misconfigurations can self-heal:

- A missing queue without `configure` permission can cause repeated failures.
- A queue whose type or arguments changed incompatibly can cause `RabbitAdmin` declaration to fail.
- Wrong virtual host or credentials prevent connection altogether.
- A healthy broker with wrong bindings prevents the listener from receiving messages, even though the consumer is running.

Therefore, monitor **container startup/recovery** and **routing/topology** as two separate layers.

## 9. Failures, Retry, and Dead-Lettering: Who Is Responsible?

An event can fail at several different stages:

| Failure stage | Example | Component responsible for handling |
|---|---|---|
| Producer failed to publish | Connection lost before receiving confirm | Publisher, retry/outbox |
| Not routed to queue | Exchange has no matching binding | Publisher returns/mandatory, topology |
| Container failed to register consumer | Queue missing or lacking permissions | Listener container recovery, broker operations |
| Message conversion error | Malformed JSON body or invalid type header | Listener adapter/error handler; DLQ |
| Transient handler error | Database timeout | Bounded retry/backoff, container error handling |
| Permanent handler error | Event violates schema/business rules | Reject without requeue, DLQ/quarantine |
| ACK lost after DB commit | Connection/channel dropped | Broker redelivery, consumer idempotency |

### 9.1. Consumer-Side Retry Is Not Publish Retry

Once a message enters a queue, there are two common retry approaches:

1. **Retry inside the listener/container:** re-invoke processing according to a retry policy; can use backoff and a recoverer.
2. **Retry via the broker:** reject/requeue or route through retry/dead-letter queues with appropriate TTL and routing.

Both approaches have trade-offs. Hot requeueing can cause a failing message to consume CPU/IO continuously; long local retries can tie up a consumer thread from processing other messages; retry queues add topology complexity.

Do not apply infinite retries to deserialization errors, invalid schemas, or unrecoverable business conditions. Set clear retry limits and a DLQ investigation path.

### 9.2. Dead-Lettering Is the Broker's Responsibility After Specific Conditions

When a listener determines a message must be rejected without requeue, the broker can route it to a DLX if the queue is configured for it. The container **does not automatically create the DLQ** and does not guarantee dead-letter delivery if the exchange, binding, permissions, or configuration are wrong.

Dead-lettering conditions may include:

- The message is rejected/NACKed with `requeue=false`.
- The message expires due to queue/message TTL.
- The queue reaches certain length limits with an appropriate overflow policy.
- Quorum queue delivery limits according to broker features and configuration.

Exact behavior depends on queue type and RabbitMQ version. Specifically for quorum queues, redelivery limits and dead-letter guarantees can differ from classic queues; always verify against your actual configuration.

### 9.3. Error Handlers Should Not Swallow Exceptions Improperly

When a handler catches an `Exception` and only logs it, an AUTO container does not know business processing failed and may ACK. Conversely, if a handler continuously throws exceptions while the default configuration requeues, the message can be redelivered forever.

A good strategy is classification:

- **Transient failure:** bounded retry with backoff.
- **Permanent failure:** reject without requeue for investigation/DLQ.
- **Unknown outcome:** do not blindly guess success or failure; use idempotency and investigate by event ID.
- **Malformed message:** usually cannot be fixed by retrying the exact same payload.

## 10. Database Consistency, Transactions, and Idempotency

The listener container knows whether the handler returned or threw an error; it **has no built-in way to guarantee** that an external database's data and RabbitMQ's ACK commit atomically together.

A real-world scenario:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Listener container
    participant DB as Database
    B->>L: Deliver(eventId=evt-101)
    L->>DB: BEGIN / write data / COMMIT
    Note over L,B: AMQP connection drops before ACK reaches broker
    B-->>L: Redeliver(evt-101) when consumer recovers
    L->>DB: Check eventId already processed
    L-->>B: ACK new delivery
```

**Problem:** the database committed, but the broker never received the ACK, so the message can be redelivered. If the handler performs non-idempotent side effects such as charging money or sending emails without safeguards, duplicate side effects can occur.

### 10.1. Idempotent Consumer

One design pattern is assigning a stable `eventId` to each event and recording processed markers and business outcomes within the same database transaction when feasible.

Conceptual example:

```text
BEGIN TRANSACTION

INSERT INTO processed_events(event_id = 'evt-101')
  with UNIQUE(event_id)

If event_id already exists:
    skip duplicate business changes
Else:
    update inventory / write business state

COMMIT

Handler returns normally -> container ACKs
```

Use a unique constraint to handle race conditions across multiple consumers. Do not merely check "does it exist?" and insert separately across two different transactions.

### 10.2. Why @Transactional Does Not Turn ACK into a Distributed Transaction

`@Transactional` on a service usually manages a database transaction (e.g., JDBC/JPA). A RabbitMQ AMQP channel has its own transaction mechanism; an annotation will not by default make the database and broker **commit atomically across systems**.

For publishing events from a database, the transactional outbox pattern writes business rows and outbox events in the same transaction, then publishes via a worker that tracks confirms. On the receiving side, idempotency + database transactions are usually the core defense against redelivery.

### 10.3. Asynchronous Processing Inside a Handler

Anti-pattern:

```java
@RabbitListener(queues = "orders.created.q")
public void unsafe(String orderId) {
    executor.submit(() -> reserveInventory(orderId));
    // Handler returns immediately.
    // AUTO may ACK while the background task is still running.
}
```

The snippet above is illustrative code assuming `executor`/`reserveInventory(...)` exist. With AUTO mode and a synchronous handler, the container sees the method return normally and can ACK **before the task finishes**.

When asynchronous processing is truly needed, use async return types and acknowledgement mechanisms supported by your Spring AMQP version, or design an internal workflow with durable persistence before ACKing. Avoid passing a container-owned `Channel` reference into a thread pool to call ACK/NACK arbitrarily without controlling threads, tags, and lifecycle.

## 11. Observing the Listener Container in Operations

The listener container is a key bridge connecting business logs with broker metrics.

### 11.1. Signals Worth Observing

| Metric / signal | Question it answers |
|---|---|
| Queue consumer count | Are consumers registered with the broker? |
| Container running/recovery events | Is the listener running steadily or reconnecting repeatedly? |
| Queue messages ready | How many messages are waiting to be delivered? |
| Queue messages unacknowledged | How many deliveries are in flight without ACK? |
| Deliver/ACK rate | Are consumers receiving and completing work? |
| Listener invocation duration | Is the handler slow due to database/downstream calls? |
| Exception/retry/redelivery rate | Are there failing messages or requeue loops? |
| DLQ depth and message age | Are there messages needing investigation? |
| Prefetch/concurrency/channel count | Are too many deliveries or resources being held? |
| Publisher confirms/returns | Are producers reaching the broker and routing properly? |
| eventId/traceId/correlationId | Can the flow be traced from producer to handler? |

You can use the RabbitMQ Management UI, RabbitMQ metrics endpoints, application logs, Micrometer/Actuator, and distributed tracing when properly enabled.

### 11.2. Diagnostic Scenarios

| Symptom | Possible cause | Verification steps |
|---|---|---|
| Listener never runs | Wrong queue name/vhost, container not started, missing permissions | Check beans, registry, consumer count, and topology |
| Publisher ACKs but listener has no logs | Message routed to another queue, listener failing or not registered | Inspect bindings, returns, queue ready/unacked counts |
| Queue ready grows continuously | Consumer too slow, no consumers, or processing errors | Measure throughput, handler duration, consumer count |
| Unacknowledged grows and never drops | Handler holds deliveries long, blocked, or forgot manual ACK | Check thread dumps, timeouts, prefetch, and ACK mode |
| DLQ grows | Poison message, conversion error, retries exhausted | Inspect exceptions and raw payload safely |
| Duplicate business records | Redelivery after lost ACK, producer retries | Check eventId, unique constraints, idempotency |
| Listener restarts repeatedly | Broker connection failure, queue deleted, channel exception | Inspect container recovery events and broker logs |
| Messages lost after exceptions | Error swallowed in handler, `NONE` mode, or reject without DLX | Verify ACK mode, error handler, and DLX |
| Scaling instances doesn't speed up | Database bottleneck, poorly tuned prefetch, lock contention | Measure stage-by-stage; avoid blindly raising concurrency |

### 11.3. Evaluating Real Readiness

A Spring Boot application starting up and returning HTTP 200 does not necessarily mean listeners are connected to RabbitMQ with active consumers. For services dependent on queue processing, readiness may need to check consumer/container state, required queues, and broker connectivity separately.

Do not rely solely on a ready queue count of 0 to conclude the system is healthy: an empty queue could mean everything is fine, or that producers are sending with the wrong routing key. Cross-check publisher confirms/returns, consumer count, and handler metrics.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "`@RabbitListener` is itself a RabbitMQ consumer." | The annotation describes an endpoint; the container creates and manages the actual consumer |
| "Spring automatically creates every queue when `@RabbitListener(queues=...)` is present." | The queue must already exist or be declared via matching topology |
| "The container decides message routing by routing key." | Broker exchanges/bindings decide the target queue; the container reads from the queue |
| "`AUTO` means RabbitMQ auto-ACKs upon delivery." | In Spring AUTO, the container ACKs based on processing outcome |
| "Throwing an exception always retries three times then goes to DLQ." | Retry, requeue, reject, and DLX are separate mechanisms that must be configured |
| "`MANUAL` means the container ACKs on your behalf." | The handler or supported logic must acknowledge explicitly |
| "`NONE` still holds messages waiting for ACK." | The broker does not wait for ACK in no-ack mode |
| "Having multiple consumers means every consumer receives the same event." | Consumers on the same queue compete for deliveries |
| "Prefetch = number of handler threads." | Prefetch is the limit of unacknowledged deliveries, not thread count |
| "Adding concurrency always makes handlers faster." | Throughput is bounded by downstream dependencies and contention |
| "Publisher confirm proves the listener finished running." | Confirm is producer → broker, distinct from consumer ACK |
| "Adding `@Transactional` makes ACK and DB commit atomically." | Database and RabbitMQ are two separate transaction domains |
| "A successful ACK guarantees zero duplicate processing." | Lost ACKs or connection drops can still trigger redelivery |
| "Stopping a listener deletes the queue." | Queues belong to the broker, independent of consumer lifecycle |

## 13. Practice Exercises

### Exercise 1 — Redraw the Message Flow

Starting from `RabbitTemplate.convertAndSend("listener.orders.direct", "order.created", "order-1")`, draw the flow to `@RabbitListener` and then ACK. Mark where routing happens, where bytes are converted to String, and where ACK/NACK is decided.

### Exercise 2 — Distinguish the Three ACK Modes

For `AUTO`, `MANUAL`, and `NONE`, describe what happens when the handler succeeds; when the handler throws an exception; and when the process dies after receiving the delivery but before writing to the database.

### Exercise 3 — Spot the Swallowed-Exception Bug

Given a listener that catches `Exception`, logs it, and returns normally: why might the message be ACKed even though inventory was not updated? Fix how errors are propagated to the container or design error classification.

### Exercise 4 — Verify Dead-Lettering

Run the example in section 6. Send `bad-102` and observe the main queue, DLX, and DLQ. Try changing the DLQ binding's routing key to a mismatching value to see why dead-lettered messages fail to reach the destination. Perform changes only in a lab environment, never against production topology.

### Exercise 5 — Prefetch and Concurrency

You have 4 consumers, each with a prefetch of 20. Estimate the total number of unacknowledged deliveries the broker can dispatch to that consumer group under typical QoS behavior. If each message takes the handler 2 seconds and the database handles at most 10 concurrent requests well, how would you weigh concurrency and prefetch limits?

### Exercise 6 — Manual ACK on the Correct Channel

A listener receives delivery tag `17` on channel A. A background task tries to use channel B to call `basicAck(17, true)`. What are the two problems? Explain why the tag must belong to the same channel and why caution is needed with `multiple=true`.

### Exercise 7 — Controlled Listener Stop/Start

Assign an ID to a listener, retrieve its container via `RabbitListenerEndpointRegistry`, and test stopping/starting it in a lab environment. While the listener is stopped, keep the producer publishing. Observe ready queue depth, consumer count, and state after restarting.

### Exercise 8 — Redelivery and Idempotency

A consumer updated the database successfully but failed to ACK due to a connection drop. The broker redelivers the same event. Design a `processed_events(event_id UNIQUE)` table, the business update transaction, and the ACK after handler completion; explain why checking an in-memory variable alone is insufficient.

### Exercise 9 — Simple or Direct?

An application processes 50,000 events/minute, and the handler mainly waits on HTTP calls. What should you measure before choosing Simple vs. Direct container, increasing consumers, and raising prefetch? Why is looking solely at "events/minute" not enough to decide?

### Exercise 10 — Propose a Reliable System

Design an Order Service → Inventory Service pipeline using transactional outbox, publisher confirms/returns, a direct exchange, quorum queues if required, a listener container, bounded retry, DLQ, idempotency, and metrics. Identify the guarantee boundary of each mechanism.

## 14. Summary

The listener container is the **consumer execution engine** in Spring AMQP. It turns a `@RabbitListener` declaration into real RabbitMQ consumers, manages connections/channels, receives deliveries, converts payloads, invokes handlers, and coordinates ACK/NACK, retry, and recovery lifecycles.

The most important points to remember are:

- **RabbitMQ exchanges and bindings decide which queue a message enters.**
- **The listener container decides how consumers receive, convert, and invoke handlers.**
- **The handler determines the business outcome**; the container only infers success from the handler's return/exception or supported async mechanisms.
- **Spring's `AUTO` is not synonymous with broker auto-ack**; `MANUAL` requires managing tags/channels and ACK/NACK; `NONE` trades away delivery safety.
- **Concurrency and prefetch must be measured**, not arbitrarily increased when downstream bottlenecks exist.
- **There is no end-to-end exactly-once guarantee from the listener container alone.** Combine publisher confirms/returns, retries, DLQs, outbox, database transactions, idempotency, and monitoring.

When you clearly understand the listener container's boundary of responsibility, you can write clean handlers, configure consumers appropriately, and predict what the system will do on both the happy path and failure paths.
