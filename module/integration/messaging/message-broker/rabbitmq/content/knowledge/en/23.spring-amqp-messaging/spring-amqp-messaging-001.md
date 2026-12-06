# RabbitTemplate, AmqpTemplate, and How to Send Messages

> **Chapter:** Messaging with Spring AMQP  
> **Scope:** RabbitMQ over AMQP 0-9-1, Java/Spring Boot applications.

## 1. Problem and Learning Objectives

An order service needs to publish an `order.created` event after creating an order. Services for sending emails, invoicing, or updating analytics can process the event at a later time without blocking the order service's HTTP thread waiting for each task to complete. RabbitMQ acts as the message broker; Spring AMQP provides the API for the Java application to publish messages to the broker.

After this lesson, you can:

- Distinguish the roles of `AmqpTemplate`, `RabbitTemplate`, `Message`, `MessageConverter`, and `ConnectionFactory`.
- Use `convertAndSend(...)` to send a Java value and `send(...)` to send a manually constructed message.
- Choose the right exchange, routing key, and binding; explain why a successful send method call can still result in no consumer receiving the message.
- Attach message properties/headers and choose an appropriate payload conversion approach.
- Recognize when publisher confirms, publisher returns, retry, and idempotency are needed in production systems.

## 2. Two Commonly Used APIs

`AmqpTemplate` is an **interface** declaring the basic set of AMQP operations, including `send`, `convertAndSend`, `receive`, `receiveAndConvert`, and request/reply variants. `RabbitTemplate` is the implementation class for RabbitMQ, implementing `RabbitOperations` (an interface extending `AmqpTemplate`) and adding RabbitMQ-specific capabilities such as publisher confirms/returns, correlation, and broker communication configuration.

| Component | Role | When to use |
| --- | --- | --- |
| `AmqpTemplate` | Abstraction-level API for sending/receiving messages | Inject into services that only need `send` or `convertAndSend` |
| `RabbitTemplate` | Implements operations over RabbitMQ, manages borrowing channels from the connection factory | When `CorrelationData`, confirm/return callbacks, or RabbitMQ-specific settings are needed |
| `Message` | `byte[]` body accompanied by `MessageProperties` | When exact control over payload bytes and metadata is required |
| `MessageConverter` | Converts Java objects into `Message` and vice versa | When using `convertAndSend` or `receiveAndConvert` |
| `CachingConnectionFactory` | Manages RabbitMQ connections and channel caching | Usually auto-configured by Spring Boot; customize when needed |

**Choose based on need:** If a service only needs to publish events, it can depend on `AmqpTemplate`. If you need to track publisher confirms per event using `CorrelationData`, inject `RabbitTemplate` directly. In a Spring Boot application with the appropriate RabbitMQ starter version, a `RabbitTemplate` is typically auto-configured and can be used in both injection points.

Path of a single send:

```mermaid
flowchart LR
    A["Business service"] --> B["AmqpTemplate / RabbitTemplate"]
    B --> C["MessageConverter"]
    C --> D["RabbitMQ exchange"]
    D -->|"binding + routing key"| E["Queue"]
    E --> F["Consumer"]
```

`RabbitTemplate` sends to an **exchange**; RabbitMQ uses bindings and the routing key to decide the target queue. The publisher does not send directly to the consumer. Specifically, the default exchange with an empty name (`""`) routes by **queue name**.

## 3. Project Setup and Connecting to RabbitMQ

This lesson uses Spring Boot and AMQP 0-9-1. The starter depends on the Spring Boot version:

| Spring Boot | Dependency to use `RabbitTemplate` |
| --- | --- |
| 3.x, 4.0, and 4.1 | `org.springframework.boot:spring-boot-starter-amqp` |
| 4.2 and later | `org.springframework.boot:spring-boot-starter-rabbitmq` (AMQP 0-9-1) |

Starting from Spring Boot 4.2, `spring-boot-starter-amqp` is for general AMQP 1.0; this lesson uses `RabbitTemplate` for AMQP 0-9-1. Always verify the starter against the documentation for the exact version you are running.

Gradle example—choose **one** RabbitMQ dependency matching the table above:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq' // Spring Boot 4.2+
    // For Spring Boot 3.x - 4.1, use spring-boot-starter-amqp instead of the line above
}
```

You can run a local broker for hands-on practice:

```bash
docker run -d --name rabbitmq-demo \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Port `5672` is for AMQP clients; `15672` is for the management UI at `http://localhost:15672`. The default `guest/guest` account is only suitable for local practice.

`application.yml` configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
```

Spring Boot automatically creates the connection factory, template, and topology declaration components when the appropriate dependency is present. For deployed environments, use dedicated accounts, vhost permissions, and TLS configuration according to system policy.

## 4. Declaring Exchanges, Queues, and Bindings

Example of an order event routed through a direct exchange. Create `OrderMessagingConfig.java`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderMessagingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.queue";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderCreatedBinding(Queue orderQueue, DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

In the example above:

- `orders.events` is a **direct** exchange; the routing key must match the binding key exactly.
- `orders.created.queue` is a **durable** queue whose definition survives broker restarts (depending on queue type, configuration, and cluster state).
- `orders.created` is the routing key, **not the queue name**.
- `Binding` connects the exchange to the queue so the broker routes messages to the right destination.

The `Queue`, `Exchange`, and `Binding` beans are declared on the broker by Spring Boot's `RabbitAdmin` when a connection is established, provided auto-declaration is enabled and the account has permission. In environments with dedicated infrastructure-managed topology, agree on declaration ownership to avoid configuration conflicts.

## 5. Simple Sending with AmqpTemplate

Inject the interface into your service so business code only depends on basic sending operations. Create `OrderEventPublisher.java`:

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final AmqpTemplate amqpTemplate;

    public OrderEventPublisher(AmqpTemplate amqpTemplate) {
        this.amqpTemplate = amqpTemplate;
    }

    public void publishCreated(String orderId) {
        String payload = "order-created:" + orderId;

        amqpTemplate.convertAndSend(
                OrderMessagingConfig.EXCHANGE,
                OrderMessagingConfig.ROUTING_KEY,
                payload
        );
    }
}
```

`convertAndSend(exchange, routingKey, payload)` performs three steps on the publisher side:

1. Calls `MessageConverter` to convert the Java payload (`String` in the example) into a `Message`.
2. Sends the `Message` content and properties to the exchange with the specified routing key.
3. Returns control to the caller after the client-side publish operation; **it does not wait for the consumer to process it successfully**.

To observe the message being received, create a demonstration consumer:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {
    @RabbitListener(queues = OrderMessagingConfig.QUEUE)
    public void onOrderCreated(String text) {
        System.out.println("Received: " + text);
    }
}
```

You can trigger the event once on application startup:

```java
import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

@Component
public class DemoPublisher implements CommandLineRunner {
    private final OrderEventPublisher publisher;

    public DemoPublisher(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public void run(String... args) {
        publisher.publishCreated("ORD-001");
    }
}
```

When the application connects to the broker successfully, the consumer log is expected to show `Received: order-created:ORD-001`. This is an example within the **same application** for verification; when splitting the publisher and consumer into two separate services, both must agree on the exchange, routing key, and payload format.

## 6. When to Use send(), When to Use convertAndSend()?

| API | Input | Characteristics |
| --- | --- | --- |
| `convertAndSend(exchange, key, object)` | Java object | Converter chooses body encoding and content type |
| `convertAndSend(exchange, key, object, postProcessor)` | Object + properties processing | Allows attaching headers/properties after conversion |
| `send(exchange, key, message)` | `Message` already containing `byte[]` and properties | Full control over the AMQP payload |
| `convertAndSend(key, object)` | Routing key + object | Uses the default exchange configured on the template |
| `convertAndSend(object)` | Object | Uses both the template's default exchange and default routing key |

Example of **sending via the default exchange** to the queue `orders.created.queue` (the queue must exist):

```java
amqpTemplate.convertAndSend(
        "",                            // RabbitMQ's default exchange
        "orders.created.queue",        // routing key equals the queue name
        "order-created:ORD-002"
);
```

Do not confuse `convertAndSend("orders.created", payload)` with passing an exchange name. In the two-argument overload, `"orders.created"` is interpreted as the **routing key**, while the exchange still comes from the template.

### Building a Message Manually

If integrating with another system and needing to set content type, encoding, and message ID according to a contract, `send()` is clearer:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class RawMessageExample {
    private final RabbitTemplate rabbitTemplate;

    public RawMessageExample(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        byte[] body = ("order-created:" + orderId)
                .getBytes(StandardCharsets.UTF_8);

        Message message = MessageBuilder.withBody(body)
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding(StandardCharsets.UTF_8.name())
                .setMessageId(UUID.randomUUID().toString())
                .setHeader("eventType", "OrderCreated")
                .build();

        rabbitTemplate.send(
                OrderMessagingConfig.EXCHANGE,
                OrderMessagingConfig.ROUTING_KEY,
                message
        );
    }
}
```

`send()` does not automatically run the message converter for a payload that is already a `Message`. Therefore, the publisher must ensure encoding and content type match what the consumer expects.

### Adding Headers While Still Using the Converter

```java
amqpTemplate.convertAndSend(
        OrderMessagingConfig.EXCHANGE,
        OrderMessagingConfig.ROUTING_KEY,
        "order-created:ORD-003",
        message -> {
            message.getMessageProperties().setHeader("source", "order-service");
            message.getMessageProperties().setHeader("schemaVersion", 1);
            message.getMessageProperties().setMessageId("evt-ORD-003");
            return message;
        }
);
```

The `MessagePostProcessor` in this overload is called **after object conversion** and before publishing. It is suitable for per-message metadata; avoid using headers as a place to store full business data.

## 7. Converting Java Objects to JSON

The default converter is typically `SimpleMessageConverter`: it directly handles `String`, `byte[]`, and certain `Serializable` objects. Using Java native serialization for inter-service events is unsuitable because it depends on the Java language and class versions, and introduces risks when deserializing untrusted data. For cross-service events, **JSON with an explicit schema** is typically chosen.

Java 17+ DTO example:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String occurredAt
) {}
```

Registering the JSON converter for **Spring AMQP 4.x** (typically used with Spring Boot 4.x):

```java
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JsonMessagingConfig {
    @Bean
    MessageConverter jsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
```

With **Spring AMQP 3.x** (typically paired with Spring Boot 3.x), use `Jackson2JsonMessageConverter` instead of `JacksonJsonMessageConverter`. Starting in Spring AMQP 4.x, the legacy Jackson 2 APIs are marked for removal, so select the converter matching your project version.

When Spring Boot auto-configuration uses this `MessageConverter` bean, you can send a POJO:

```java
OrderCreatedEvent event = new OrderCreatedEvent(
        "evt-001", "ORD-004", "2026-11-28T06:00:00Z");

amqpTemplate.convertAndSend(
        OrderMessagingConfig.EXCHANGE,
        OrderMessagingConfig.ROUTING_KEY,
        event
);
```

The JSON converter generates a JSON body and sets the appropriate content type. Producer and consumer must agree on the schema, data types, version compatibility policy, and usage of type headers; do not automatically trust class names supplied by an uncontrolled sender. If you only need to send an already-formatted JSON string, you can also use `send()` with `contentType=application/json`.

## 8. What Does a Successful Send Mean?

A call to `convertAndSend()` usually returns `void`. Not throwing an exception **does not** guarantee the message entered a queue or was processed by a consumer. Separate the stages:

| Stage | Signal / Guarantee |
| --- | --- |
| Client executes publish | The send method does not fail immediately on the client |
| Broker confirms to publisher | Publisher **confirm** `ack/nack` confirms the broker handled the publish at the protocol level |
| Exchange routes to queue | **Publisher return** indicates a `mandatory` message could not be routed |
| Consumer receives and processes | Consumer acknowledgement and consumer business logic; independent of publisher confirm |

For example, if a `DirectExchange` exists but the `routingKey` does not match any binding, the broker can still send a publisher-confirm `ack` even though no queue received the message. Therefore, **confirms and returns complement each other**.

### Enabling Confirms and Returns

Add the following configuration under `spring.rabbitmq` in `application.yml`:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Enable `mandatory` and `publisher-returns` to receive callbacks when a message cannot be routed to a queue. Enable `publisher-confirm-type: correlated` to receive confirms that can be matched to a specific publish call.

Register callbacks on the shared template:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublishCallbacks {
    private static final Logger log =
            LoggerFactory.getLogger(PublishCallbacks.class);

    public PublishCallbacks(RabbitTemplate template) {
        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "unknown" : correlation.getId();
            if (ack) {
                log.info("Broker confirmed event={}", id);
            } else {
                log.error("Broker nacked event={} cause={}", id, cause);
            }
        });

        template.setReturnsCallback(returned ->
                log.error(
                        "Unroutable exchange={} key={} reason={}",
                        returned.getExchange(),
                        returned.getRoutingKey(),
                        returned.getReplyText()
                )
        );
    }
}
```

To correlate a confirm with an actual event, use the **`RabbitTemplate`** overload taking `CorrelationData`:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

String eventId = "evt-005";
rabbitTemplate.convertAndSend(
        OrderMessagingConfig.EXCHANGE,
        OrderMessagingConfig.ROUTING_KEY,
        "order-created:ORD-005",
        new CorrelationData(eventId)
);
```

Callbacks are invoked asynchronously, so do not assume `ack` immediately after the send call. Each `RabbitTemplate` has only one `ConfirmCallback` and one `ReturnsCallback`; centralize callback configuration in one place to avoid overwriting another component's behavior. If you need per-message tracking via `CompletableFuture`, use `CorrelationData.getFuture()` according to the API of your Spring AMQP version.

**Limitations of confirms:** A broker `ack` does not mean the consumer has processed the business logic or that data has been written to the target system. When zero event loss is required, combine durable queues, persistent messages, publisher confirms, error handling, and an appropriate business data persistence mechanism.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `AmqpConnectException`, `Connection refused` | Broker not running, wrong host/port | Check connectivity to `5672`, host, port, and container |
| `ACCESS_REFUSED` | Wrong credentials or vhost permissions | Check user, password, vhost, configure/write permissions |
| Channel closed during publish | Exchange does not exist or invalid topology parameters | Check exchange existence, name, type, and broker logs |
| Publish succeeds without error but queue is empty | Wrong routing key/binding; message is unroutable | Enable mandatory returns; compare exchange, key, and binding |
| Consumer receives `byte[]` instead of DTO | Mismatched content type/converter or schema | Check converters on both sides and the `contentType` header |
| Duplicate events received | Publisher retried after timeout/disconnect or consumer redelivery | Design an idempotent consumer keyed by event ID |

**Retry:** Spring Boot can enable retries for transient send failures via `spring.rabbitmq.template.retry.enabled=true`. However, if a connection drops after the broker receives the message but before the publisher receives the result, retrying can emit the same event again. Use a stable `eventId` and implement idempotency on the consumer; do not treat calling `convertAndSend()` once as an exactly-once guarantee.

**Transaction boundary:** If business logic both commits to a database and publishes to RabbitMQ, the two actions do not automatically form a single shared transaction. For strong consistency requirements, explore the transactional outbox pattern: write business data and the outbox event in one DB transaction, then have a publisher relay the event to RabbitMQ and handle confirms/retries.

**Performance:** Typically use a single Spring-managed `RabbitTemplate` to leverage channel caching; do not create a new connection or template for every message. Do not use `receiveAndConvert()` for continuous polling when a `@RabbitListener` is better suited for asynchronous message consumption.

## 10. Hands-on Practice with Verification Criteria

1. Run RabbitMQ and the application containing `OrderMessagingConfig`, `OrderEventPublisher`, `OrderEventListener`, and `DemoPublisher`. Verify the logs show `order-created:ORD-001` received and check the exchange/queue/binding in the Management UI.
2. Change the publish routing key to `orders.unknown`, keep the exchange unchanged, and enable `mandatory` and publisher returns. Verify the callback reports `NO_ROUTE` and confirm the queue message count does not increase.
3. Restore the routing key, enable correlated publisher confirms, and pass `CorrelationData("evt-005")`. Verify the callback logs the exact correlation ID when the broker confirms.
4. Replace the `String` payload with `OrderCreatedEvent` and configure the JSON converter matching your version. Verify the body, content type, and received data.
5. Try sending an event with the same `eventId` twice. Discuss why the consumer needs to prevent duplicate processing instead of assuming a message arrives only once.

**Self-check questions:**

- How does `AmqpTemplate` differ from `RabbitTemplate` in terms of API level and configuration capabilities?
- What do the two parameters of `convertAndSend(String, Object)` represent?
- Why can a broker publisher-confirm `ack` still occur alongside a publisher return?
- When should you choose `send(Message)` instead of `convertAndSend(Object)`?
- What design prevents duplicate processing when retrying after an ambiguous confirm state?

## References

- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 4.2 Release Notes — AMQP 0.9 Support Moved](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
