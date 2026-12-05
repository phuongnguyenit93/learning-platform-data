# Payload, Message, Channel, @Header, and @Headers Parameters

In **Spring AMQP**, the simplest way to receive messages from RabbitMQ is to declare a method with **@RabbitListener**. That method does not have to accept only a **String** or DTO; Spring can also inject the raw **Message**, **MessageProperties**, **Channel**, a single header via **@Header**, or the header map via **@Headers**. Choosing the right parameters keeps business code concise while preserving control over routing, ACK/NACK, retry, and observability.

This lesson sits in the **Declarative Listeners** chapter of the **SPRING_AMQP** module, where **RabbitTemplate**, **@RabbitListener**, exchanges, queues, and bindings are used to build reliable asynchronous processing. The central topic is **listener method signatures**: which Java arguments a message is converted into, why there are two different classes named `Message`, and when you should touch RabbitMQ's `Channel`.

After this lesson, you will be able to:

1. Choose between **@Payload** and an unannotated payload parameter.
2. Distinguish **org.springframework.amqp.core.Message** from **org.springframework.messaging.Message<T>**.
3. Read **MessageProperties**, **@Header**, and **@Headers** properly for custom headers and broker-provided metadata.
4. Use **com.rabbitmq.client.Channel** together with the delivery tag to ACK/NACK in the right mode.
5. Design listeners with data validation, idempotency, retry, dead-lettering, and safe logging.

## 1. From a RabbitMQ Delivery to Java Parameters

Once a message is routed by an exchange into a queue, the listener container registers a consumer on the queue, receives the delivery, and passes it to the **@RabbitListener** method through a listener adapter:

~~~mermaid
flowchart LR
    P["RabbitTemplate<br/>publish"] --> E{"Exchange"}
    E --> Q[("Queue")]
    Q --> C["Listener container<br/>receives delivery"]
    C --> M["AMQP Message<br/>body + MessageProperties"]
    M --> V["Message conversion<br/>argument resolution"]
    V --> L["@RabbitListener<br/>payload / Message / Channel / headers"]
    L --> A["ACK / NACK per<br/>acknowledge mode"]
~~~

Each method can select the framework-supported arguments it needs instead of manually parsing every field from a byte array.

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BasicOrderListener {

    @RabbitListener(queues = "lab.orders.created")
    public void onOrder(String payload) {
        System.out.println("Received: " + payload);
    }
}
~~~

With this signature, **String** is the payload parameter. Even without **@Payload**, the framework treats a valid non-special parameter as the payload and applies the corresponding **MessageConverter**.

### Parameter Comparison Table

| Method Parameter | What It Receives | When to Use |
| --- | --- | --- |
| `String payload`, `OrderCreated payload` | Body converted to the appropriate Java type | Business logic only needs the data |
| `@Payload String payload` | Explicitly marked payload | Clearer intent, combined with validation |
| `org.springframework.amqp.core.Message` | **Raw AMQP Message**: bytes + MessageProperties | Need raw body or delivery metadata |
| `org.springframework.amqp.core.MessageProperties` | Properties from the raw AMQP Message | Need message properties without the entire raw body |
| `org.springframework.messaging.Message<T>` | Spring Messaging Message: converted payload + headers | Prefer a relatively transport-independent abstraction |
| `com.rabbitmq.client.Channel` | Channel of the delivery being processed | Manual ACK/NACK or controlled AMQP operations |
| `@Header("tenant-id") String tenant` | Value of **one** header | Only need one specific piece of metadata |
| `@Headers Map<String,Object> headers` | Headers mapped by Spring | Need to inspect multiple fields for observability/processing |

Raw `Message`, `MessageProperties`, Spring Messaging `Message<?>`, and `Channel` parameters receive special handling. The payload parameter should have a **well-defined type**, especially when using multiple handlers or a JSON converter.

## 2. @Payload: Focusing on Business Data

**@Payload** is a Spring Messaging annotation:

~~~java
import org.springframework.messaging.handler.annotation.Payload;
~~~

Example receiving a text message:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "lab.orders.created")
public void onOrder(@Payload String payload) {
    System.out.println(payload);
}
~~~

For simple listeners, `onOrder(String payload)` and `onOrder(@Payload String payload)` are normally equivalent. Adding the annotation improves clarity when the method also takes `Channel`, `@Header`, or `@Headers`.

### MessageConverter Determines the Payload Type

When a delivery arrives, Spring AMQP conceptually goes through two steps:

1. **Spring AMQP MessageConverter** converts the raw AMQP Message into the payload inside a Spring Messaging Message.
2. **Argument converter / resolver** converts that payload to the method parameter type if needed.

The default `SimpleMessageConverter` can decode a **String** when the content type matches, handle Java-serialized content in some cases, and preserve **byte[]** for other bodies. It **does not automatically turn arbitrary JSON into your DTO**. If you want `OrderCreated` to receive JSON, configure a JSON MessageConverter compatible with your Spring AMQP version.

Example DTO:

~~~java
public record OrderCreated(
        String eventId,
        String orderId,
        long totalMinor,
        String currency
) {}
~~~

With Spring AMQP 3.x, one way to configure a JSON converter for `@RabbitListener`:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class JsonListenerConversionConfig {

    @Bean
    Jackson2JsonMessageConverter orderJsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(
    queues = "lab.orders.json",
    messageConverter = "orderJsonMessageConverter"
)
public void onOrderJson(@Payload OrderCreated event) {
    System.out.println("orderId=" + event.orderId());
}
~~~

The example above **assumes the `lab.orders.json` queue already exists**, the publisher sends valid JSON with `contentType=application/json`, and the Spring AMQP version supports `Jackson2JsonMessageConverter`. Newer versions may use a differently named Jackson converter class; verify the API for your version and configure Jackson accordingly. Never use **Java serialization** for untrusted payloads as a substitute for JSON.

### Where Does @Valid Apply?

You can combine it with validation:

~~~java
@RabbitListener(
    queues = "lab.orders.json",
    messageConverter = "orderJsonMessageConverter"
)
public void onOrderJson(@Payload @jakarta.validation.Valid OrderCreated event) {
    // Process if payload conversion and validation succeed.
}
~~~

For **@Valid** to take effect, you need a validator, validation integration on the handler factory, and a dependency like `spring-boot-starter-validation` in Spring Boot 3.x. Do not assume adding the annotation alone guarantees every JSON schema check runs. Parse/validation errors happen before business code executes; configure an error handler and dead-lettering properly so poison messages are not requeued indefinitely.

## 3. Two Message Classes with the Same Name but Different Purposes

This is a very easy place to import the wrong class:

| Class | Contents | Characteristics |
| --- | --- | --- |
| `org.springframework.amqp.core.Message` | Raw **byte[]** plus `MessageProperties` | Tied directly to AMQP representation; useful for debugging/routing/ACK |
| `org.springframework.messaging.Message<T>` | `T getPayload()` and `MessageHeaders getHeaders()` | Spring Messaging abstraction; convenient for code using converted payload and mapped metadata |

Because both share the name `Message`, examples here use **fully qualified names** whenever both types appear together.

### 3.1. Raw AMQP Message

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "lab.orders.created")
public void inspectRaw(org.springframework.amqp.core.Message raw) {
    byte[] body = raw.getBody();
    var props = raw.getMessageProperties();

    System.out.println("body=" +
            new String(body, StandardCharsets.UTF_8));
    System.out.println("messageId=" + props.getMessageId());
    System.out.println("exchange=" + props.getReceivedExchange());
    System.out.println("routingKey=" + props.getReceivedRoutingKey());
    System.out.println("consumerQueue=" + props.getConsumerQueue());
    System.out.println("redelivered=" + props.isRedelivered());
}
~~~

Advantage: you see the **original body bytes** and delivery **MessageProperties**. Disadvantage: the handler is responsible for decoding bytes and parsing the format. **Do not** use `new String(body, UTF_8)` when the body is compressed bytes or JSON with a different encoding without decoding/decompressing properly.

### 3.2. Spring Messaging Message<T>

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.Message;

@RabbitListener(queues = "lab.orders.created")
public void inspectConverted(Message<String> springMessage) {
    String payload = springMessage.getPayload();
    Object routingKey = springMessage.getHeaders()
            .get(AmqpHeaders.RECEIVED_ROUTING_KEY);

    System.out.printf("payload=%s routingKey=%s%n",
            payload, routingKey);
}
~~~

Here, the generic `Message<String>` indicates the payload has been converted to a `String`. If the converter returns bytes or another type that cannot be converted, the listener throws a conversion error; do not write `Message<String>` assuming every content type is text.

### 3.3. Receiving MessageProperties Directly

~~~java
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "lab.orders.created")
public void propertiesOnly(MessageProperties properties) {
    System.out.printf(
            "id=%s key=%s queue=%s%n",
            properties.getMessageId(),
            properties.getReceivedRoutingKey(),
            properties.getConsumerQueue()
    );
}
~~~

You do not need the entire raw Message if you only care about properties. Still, when the payload is the main data, prefer **@Payload** or typed `Message<T>` for clearer intent.

## 4. @Header: Extracting a Single Value

**@Header** belongs to `org.springframework.messaging.handler.annotation`, not a RabbitMQ-specific package.

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "lab.orders.created")
public void handle(
        @Payload String body,
        @Header("tenant-id") String tenantId,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

    System.out.printf("tenant=%s routingKey=%s body=%s%n",
            tenantId, routingKey, body);
}
~~~

If the publisher sends a message with custom header **tenant-id**, Spring maps that value into the message headers passed to the listener. Meanwhile, `AmqpHeaders.RECEIVED_ROUTING_KEY` is **delivery metadata** mapped by Spring from the AMQP delivery, not necessarily a custom header set by the publisher.

### What If a @Header Is Missing?

By default, `@Header` has `required=true`. If the broker message lacks a required header, argument resolution fails **before the handler is invoked**. To allow a header to be omitted:

~~~java
import org.springframework.messaging.handler.annotation.Header;

public void onOrder(
        @Header(name = "trace-id", required = false) String traceId) {
    // traceId may be null when omitted by publisher.
}
~~~

This is a **method signature snippet**; place it inside an actual `@RabbitListener` method. Choose reference types like `String` or `Long` for optional headers to avoid unboxing `null` into primitive `long`/`boolean`.

**Header data must be validated.** RabbitMQ does not guarantee that a custom `tenant-id` header follows the right format, Java type, or comes from a trusted party. Never treat an arbitrary publisher-set header as proof of authorization; perform authentication/authorization per your application's security architecture.

### Useful Standard Headers

Spring AMQP provides `org.springframework.amqp.support.AmqpHeaders` to avoid hardcoding `amqp_...` strings:

| Constant | Meaning on Receipt | Purpose |
| --- | --- | --- |
| `AmqpHeaders.MESSAGE_ID` | `messageId` from MessageProperties if present | Trace or reference `eventId` per contract |
| `AmqpHeaders.CORRELATION_ID` | Message correlation if set by publisher | Trace workflows/requests |
| `AmqpHeaders.RECEIVED_EXCHANGE` | Exchange the delivery was routed through | Debug topology |
| `AmqpHeaders.RECEIVED_ROUTING_KEY` | Received routing key | Debug routing and dispatch |
| `AmqpHeaders.CONSUMER_QUEUE` | Queue the consumer is reading from | Observe multi-queue setups |
| `AmqpHeaders.CONSUMER_TAG` | Consumer subscription tag | Observe consumers |
| `AmqpHeaders.DELIVERY_TAG` | Delivery tag on the channel | Manual ACK/NACK for the exact delivery |
| `AmqpHeaders.REDELIVERED` | Broker flag indicating redelivery | Diagnostics; does not replace deduplication |
| `AmqpHeaders.CONTENT_TYPE` | Content type from MessageProperties | Choose/verify appropriate converter |

Fields such as `CONSUMER_QUEUE`, `RECEIVED_ROUTING_KEY`, and `DELIVERY_TAG` are **delivery-time metadata**. They should not be mistaken for application headers sent by the publisher and can change across queues, consumers, or redeliveries.

## 5. @Headers: Receiving the Entire Header Map

If a handler needs multiple metadata entries, use **@Headers** on a parameter assignable to `java.util.Map`:

~~~java
import java.util.Map;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Headers;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "lab.orders.created")
public void inspectHeaders(
        @Payload String payload,
        @Headers Map<String, Object> headers) {

    Object tenantId = headers.get("tenant-id");
    Object routingKey = headers.get("amqp_receivedRoutingKey");

    System.out.printf("tenant=%s key=%s payload=%s%n",
            tenantId, routingKey, payload);
}
~~~

Even better, replace the hardcoded standard key with `AmqpHeaders.RECEIVED_ROUTING_KEY` in code. This map contains **mapped headers** in Spring Messaging, including custom headers and certain AMQP metadata; do not assume every raw RabbitMQ property is always present as an entry.

### @Header or @Headers?

| Criterion | @Header | @Headers |
| --- | --- | --- |
| Number of values | One | Many |
| Parameter type | Target converted type, e.g., String/Long | `Map`-compatible type |
| Required headers | Supports `required=true/false` | Must manually check `containsKey`, type, and value |
| Explicitness | Very clear when a few known fields are needed | Good for diagnostics or dynamic metadata handling |
| Risks | Missing header / conversion error | Wrong casts, leaking data in logs, weak contract |

If you only need `tenant-id` and routing key, using **two @Header parameters** defines a clearer contract. Use **@Headers** when handling variable metadata sets or writing diagnostics. Avoid logging the full map in production since it may contain sensitive or user data.

## 6. Channel: When Do You Actually Need Access?

`com.rabbitmq.client.Channel` represents the **actual AMQP channel receiving the delivery**. Spring can inject it into a `@RabbitListener` method:

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "lab.orders.created")
public void inspectChannel(@Payload String body, Channel channel) {
    System.out.printf("channel=%d body=%s%n",
            channel.getChannelNumber(), body);
}
~~~

Valid reasons to accept `Channel`:

- Need **manual ACK/NACK** via `basicAck`, `basicNack`, or `basicReject`.
- Need to access a specific AMQP channel property within the scope of the current delivery.
- Integrating with a specialized library that requires the RabbitMQ Java client `Channel` and safely manages its lifecycle/operations.

**You do not need `Channel`** if the listener only parses the payload and saves data while the container is in **AUTO acknowledge mode**. Injecting `Channel` into every method couples your code tighter to RabbitMQ without real benefit.

### A Channel Is Not a Connection

~~~text
RabbitMQ Connection (TCP)
    |
    +-- Channel 1: consumer for orders.queue
    +-- Channel 2: RabbitTemplate publisher
    +-- Channel 3: another consumer
~~~

Delivery tags and ACK/NACK operations belong to **the channel assigned to that consumer**. Never take a delivery tag from one channel and ACK it on another, and never store `Channel` in a singleton to reuse arbitrarily across threads. A `Channel` is managed by the container; application code should not close it after handling a single message.

## 7. Manual ACK: Combining Channel with @Header(AmqpHeaders.DELIVERY_TAG)

This is the most common case requiring both `Channel` and `@Header`. The broker assigns a **delivery tag** to each delivery on a channel; Spring maps it to the `AmqpHeaders.DELIVERY_TAG` header.

### 7.1. Three Acknowledge Modes You Must Distinguish

| Container Mode | Who Acknowledges the Message? | Should Listener Call Channel.basicAck? |
| --- | --- | --- |
| **AUTO** | Spring listener container ACKs after the handler returns normally; handles errors per config | **No**; risks duplicate ACKs and closing the channel |
| **MANUAL** | Listener code must call ACK/NACK/REJECT appropriately | **Yes**, using the delivery tag of the received message |
| **NONE** | Broker treats delivery as acknowledged on send (*auto-ack/no-ack*) | **No**; there is no manual ack left to send |

In Spring Boot, `acknowledge-mode: auto` means the container manages ACKs **after the listener succeeds**. It is **not** RabbitMQ's `basic.consume(autoAck=true)`; `NONE` is what corresponds to requiring no ACK.

### 7.2. Enabling MANUAL on the Listener Container

If all simple listeners in your application use manual ACK:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
~~~

If only **one listener** needs MANUAL, create a dedicated factory instead of enabling manual mode globally:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualListenerFactoryConfig {

    @Bean("manualAckFactory")
    SimpleRabbitListenerContainerFactory manualAckFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        return factory;
    }
}
~~~

This example targets **Spring Boot 3.x**; package/configurer names may vary across Boot generations. `configurer.configure(...)` preserves Boot-managed container settings before overriding the acknowledge mode for this factory.

### 7.3. Listener Performing ACK or REJECT

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {

    @RabbitListener(
        queues = "lab.orders.manual",
        containerFactory = "manualAckFactory"
    )
    public void process(
            @Payload String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        if (!payload.startsWith("order.created:")) {
            // Cannot process this payload under the current contract.
            channel.basicReject(deliveryTag, false);
            return;
        }

        try {
            // Illustration; replace with idempotent business logic.
            System.out.println("Processed " + payload);

            // ACK the single delivery after processing succeeds.
            channel.basicAck(deliveryTag, false);
        } catch (RuntimeException ex) {
            // false: do not requeue. Only enters DLQ if a matching DLX is configured.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
~~~

**Note:** The `lab.orders.manual` queue in this example must exist and be bound properly. It is kept separate from `lab.orders.created` so learners do not accidentally run two different acknowledge modes on the same queue.

API meanings:

| Call | Meaning |
| --- | --- |
| `channel.basicAck(tag, false)` | Acknowledge **only the delivery with that tag** |
| `channel.basicNack(tag, false, true)` | Reject and request **requeue** |
| `channel.basicNack(tag, false, false)` | Reject **without requeuing**; can dead-letter if the queue has a DLX configured |
| `channel.basicReject(tag, false)` | Reject a single delivery without requeuing |
| `multiple=true` in basicAck/basicNack | Applies to all matching delivery tags **up to that tag on the same channel**, potentially affecting other messages |

In per-message listeners, **multiple=false** is normally used. If `multiple=true` is used while the channel holds several unacked deliveries, you could accidentally acknowledge messages still being processed.

**Important note on demo code:** `System.out.println` is not a transactional business side effect. With a database, a service should commit its transaction/idempotency record before ACKing. If it also publishes a follow-up event, evaluate outbox or appropriate transaction patterns; manual ACK alone does not provide a shared exactly-once transaction across DB and RabbitMQ.

### Mistakes That Easily Lose Messages or Close Channels

- **Calling ACK in AUTO mode:** the container also ACKs, risking double-ack; the broker may close the channel due to an unknown delivery tag.
- **MANUAL mode but forgetting ACK/NACK:** messages stay **Unacked**, consuming prefetch slots and stalling throughput.
- **Calling ACK twice for the same tag:** invalid; the broker can return `PRECONDITION_FAILED - unknown delivery tag`.
- **Storing `deliveryTag` as an event identifier:** the tag is scoped to one channel and is not stable across redeliveries.
- **REJECT with `requeue=false` without a DLX:** messages can be dropped; **no DLQ is created automatically**.
- **NACK with `requeue=true` for every error:** poison messages loop infinitely; bounded retries and dead-letter policies are required.
- **Passing `Channel` to another thread to ACK later:** requires proper async acknowledgement management instead of using `Channel` arbitrarily outside the container lifecycle.

If a MANUAL method has already called **basicNack** for a delivery, avoid rethrowing the same error to let the container/error handler act on that delivery again unpredictably. Also avoid code paths that call ACK and then fall into a catch block calling NACK if a post-ACK exception occurs.

## 8. Combining Payload, MessageProperties, @Header, @Headers, and Channel

Spring AMQP allows a listener to mix multiple supported parameters in a single signature:

~~~java
import com.rabbitmq.client.Channel;
import java.util.Map;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Headers;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "lab.orders.created")
public void auditDelivery(
        @Payload String payload,
        MessageProperties properties,
        Channel channel,
        @Header("tenant-id") String tenantId,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey,
        @Headers Map<String, Object> headers) {

    System.out.printf(
            "tenant=%s key=%s id=%s channel=%d body=%s headerCount=%d%n",
            tenantId,
            routingKey,
            properties.getMessageId(),
            channel.getChannelNumber(),
            payload,
            headers.size()
    );

    // AUTO mode: do not call basicAck/basicNack manually here.
}
~~~

This is a **signature example**, not a recommendation to force every listener to accept all six parameters. Good business handlers usually ask only for what they actually need, such as `@Payload OrderCreated` and `@Header("tenant-id")`. Add raw `Message`/`MessageProperties`/`Channel` only when debugging routing or performing manual ACK.

**Practice note:** the `@RabbitListener` examples in earlier sections are **alternative implementations**, not meant to all run simultaneously. If you register multiple listeners on **the same queue**, RabbitMQ distributes messages across competing consumers; each listener does not automatically receive a copy. When multiple functional groups need every event, use **separate queues** with matching exchanges/bindings.

## 9. Runnable Example: Publisher Sets Headers, Listener Reads Parameters

This example uses **Spring Boot 3.x**, Java 17, RabbitMQ AMQP 0-9-1, and **spring-boot-starter-amqp**. To avoid JSON converter setup here, the payload is a `String`; once you understand parameter resolution, you can switch to a DTO using the JSON configuration from Section 2.

### 9.1. Dependencies and Connection

Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

`application.yml` for a local RabbitMQ instance with a corresponding lab account:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 5
~~~

These credentials are illustrative only; replace them with real broker credentials. In production, supply credentials through environment variables or a secret manager, and never commit passwords to source control.

### 9.2. Exchange, Queue, and Binding

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class DemoTopology {
    public static final String EXCHANGE = "lab.orders.exchange";
    public static final String QUEUE = "lab.orders.created";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange demoExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue demoQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding demoBinding(Queue demoQueue, DirectExchange demoExchange) {
        return BindingBuilder.bind(demoQueue)
                .to(demoExchange)
                .with(ROUTING_KEY);
    }
}
~~~

With an active `RabbitAdmin` and sufficient permissions, Spring AMQP can declare these resources when the connection opens. **Creating beans does not guarantee the queue exists** if the broker is unreachable or auto-declare is disabled. Verify the exchange/queue/binding in RabbitMQ Management.

### 9.3. Publisher Creating Payload and Headers

~~~java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DemoOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendOrderCreated(String orderId, String tenantId) {
        String eventId = UUID.randomUUID().toString();
        String body = "order.created:" + orderId;

        rabbitTemplate.convertAndSend(
                DemoTopology.EXCHANGE,
                DemoTopology.ROUTING_KEY,
                body,
                message -> {
                    var p = message.getMessageProperties();
                    p.setMessageId(eventId);
                    p.setCorrelationId("checkout-123");
                    p.setType("order.created");
                    p.setHeader("tenant-id", tenantId);
                    p.setHeader("schema-version", 1);
                    return message;
                }
        );
    }
}
~~~

This example generates `eventId` when **creating a new event**. If your system retries publishing the same event, generate and persist `eventId` **before the first send attempt** and reuse it; do not invoke a new-event generator on every retry, or each attempt will get a different UUID.

### 9.4. Listener Reading Body and Metadata

~~~java
import java.util.Map;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Headers;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class DemoOrderListener {

    @RabbitListener(queues = DemoTopology.QUEUE)
    public void handle(
            @Payload String body,
            @Header("tenant-id") String tenantId,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey,
            @Header(name = "trace-id", required = false) String traceId,
            @Headers Map<String, Object> headers,
            MessageProperties properties) {

        System.out.printf(
                "messageId=%s tenant=%s routingKey=%s body=%s " +
                "traceId=%s headerCount=%d%n",
                properties.getMessageId(),
                tenantId,
                routingKey,
                body,
                traceId,
                headers.size()
        );
    }
}
~~~

In this example:

- `body` is converted to `String` based on the content type sent by `RabbitTemplate`.
- `tenant-id` is a **custom header** set by the publisher.
- `RECEIVED_ROUTING_KEY` is delivery metadata.
- `trace-id` is marked **required=false**, so it can be `null` because the sample publisher did not set it.
- `headers` is the mapped header collection, while `properties` holds raw properties.
- With **AUTO ACK**, the container ACKs once the handler finishes normally. `Channel` is unnecessary if you only want to log these fields.

To publish a message on lab startup, add a runner bean:

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class DemoSenderConfig {

    @Bean
    ApplicationRunner sendDemo(DemoOrderPublisher publisher) {
        return args -> publisher.sendOrderCreated("O-1001", "store-a");
    }
}
~~~

After running the application, logs will look similar to:

~~~text
messageId=7b77... tenant=store-a routingKey=order.created
body=order.created:O-1001 traceId=null headerCount=...
~~~

Do not assume a fixed **headerCount** value, as the framework may map additional metadata. If you want to inspect the body/headers in RabbitMQ Management, stop the consumer before publishing; otherwise the message may be processed and ACKed so quickly that Ready stays at 0.

## 10. Producer Metadata and Delivery Metadata Differ

When a publisher uses **RabbitTemplate**:

~~~java
rabbitTemplate.convertAndSend(
        "lab.orders.exchange",
        "order.created",
        "order.created:O-1001",
        message -> {
            message.getMessageProperties()
                    .setHeader("tenant-id", "store-a");
            message.getMessageProperties()
                    .setMessageId("evt-order-1001-created");
            return message;
        }
);
~~~

The consumer can receive the **tenant-id** header, **messageId**, and delivery metadata like **consumerQueue** or **receivedRoutingKey**. However, their origins differ:

~~~mermaid
flowchart TD
    P["Publisher"] --> H["Custom headers, messageId,<br/>correlationId, contentType"]
    H --> E["Exchange routing"]
    E --> Q[("Queue")]
    Q --> D["Delivery metadata:<br/>deliveryTag, receivedRoutingKey,<br/>consumerQueue, redelivered"]
    D --> R["@RabbitListener<br/>@Header / @Headers / MessageProperties"]
~~~

| Field | Who Determines It? | Can It Change Across Deliveries? |
| --- | --- | --- |
| Custom **tenant-id** | Publisher/application | Unchanged unless altered on republish |
| **messageId** | Usually set by publisher | Unchanged if the application uses stable IDs |
| **receivedRoutingKey** | Protocol/broker delivery; mapped by Spring | Can differ if republished with another key |
| **consumerQueue** | Receiving container/queue | Can differ across queues receiving the same event |
| **deliveryTag** | Broker per channel | **Yes**; not a logical message ID |
| **redelivered** | Set by broker | Can change when a message is redelivered |

**Design takeaway:** use `eventId` or a stable business ID as your deduplication key; never use delivery tag, queue name, or consumer tag as the event identity. Custom headers are useful for business routing inside a consumer, provided you validate the data and control publish permissions.

## 11. When a Listener Handles Multiple Payload Types and Handlers

Spring AMQP supports class-level **@RabbitListener** combined with multiple **@RabbitHandler** methods to dispatch based on the converted payload type:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = "lab.orders.mixed")
public class OrderEventHandlers {

    @RabbitHandler
    public void created(
            @Payload OrderCreated event,
            @Header("tenant-id") String tenantId) {
        System.out.println("Created order for " + tenantId);
    }

    @RabbitHandler(isDefault = true)
    public void unexpected(Object payload) {
        System.out.println("Unhandled payload type: " + payload.getClass());
    }
}
~~~

This is an additional example: it assumes queue **lab.orders.mixed** exists and a JSON converter maps the payload to the **OrderCreated** DTO. If the converter only returns **byte[]** or **String**, the `OrderCreated` handler will not be selected. Dispatch in **@RabbitHandler** relies on the **converted payload type**, not just `eventType` or routing key.

When you need direct access to raw **org.springframework.amqp.core.Message** as the primary processing argument, use a **method-level @RabbitListener** rather than expecting handler selection by raw message in a multi-method class. Avoid defining multiple handlers with ambiguous payload types that cause method resolution failures.

## 12. Where Do Parse Errors, Missing Headers, and Exceptions Go?

Not all errors occur inside the listener method body.

~~~mermaid
flowchart TD
    A["Delivery from RabbitMQ"] --> B{"Can MessageConverter<br/>parse?"}
    B -->|"No"| ERR["Conversion error"]
    B -->|"Yes"| H{"All required @Header present?<br/>Payload valid?"}
    H -->|"No"| ERR
    H -->|"Yes"| L["Invoke business handler"]
    L -->|"Exception"| ERR2["Listener exception"]
    L -->|"Complete"| OK["Container ACK if AUTO"]
    ERR --> POLICY["Container error handling<br/>requeue/reject/retry/DLQ"]
    ERR2 --> POLICY
~~~

Typical scenarios:

| Symptom | Where Does the Error Occur? | What to Check |
| --- | --- | --- |
| **Malformed JSON** | Message conversion or argument conversion | Converter, content type, schema, error handler |
| **Missing required @Header** | Argument resolution | `required=false` if optional, fix producer contract |
| **Header type cannot be converted** | Argument conversion | Type sent by producer, `String` vs `Long`, validate |
| **IllegalArgumentException thrown in handler** | Business logic | Should it retry or be dead-lettered |
| **MANUAL mode without ACK/NACK** | Delivery control logic | Inspect Unacked count and every exit branch |
| **ACK on wrong channel/tag** | RabbitMQ protocol | Can close the channel with unknown delivery tag |
| **Infinite requeue of a poison message** | Error policy | Bounded retries, DLX/DLQ, monitoring |

### Choosing AUTO or MANUAL?

**AUTO** is usually the simplest and safest choice when handlers are synchronous: returning normally ACKs, and throwing an exception delegates to the container's error policy. When fine-grained control over ACK/NACK timing or integration with special side effects is required, choose **MANUAL**, taking responsibility for **every exit path of the handler**.

`AUTO` mode does not mean **exactly once**. After a DB commit but before the broker receives the ACK, the connection can drop and the message can be redelivered. Thus **idempotency** is still required, typically using a stable `eventId`/`messageId`, unique constraints, and transactional business state.

### A DLQ Does Not Appear Automatically Just Because of basicReject(false)

If you call:

~~~java
channel.basicReject(deliveryTag, false);
~~~

The broker **does not requeue**. A message is only **dead-lettered** if the queue or policy has a matching DLX configured; otherwise, the message is dropped. Below is an example topology for a manual queue with a DLQ:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ManualOrderDeadLetterTopology {

    @Bean
    DirectExchange demoDlx() {
        return new DirectExchange("lab.orders.dlx", true, false);
    }

    @Bean
    Queue manualOrdersQueue() {
        return QueueBuilder.durable("lab.orders.manual")
                .deadLetterExchange("lab.orders.dlx")
                .deadLetterRoutingKey("order.failed")
                .build();
    }

    @Bean
    Queue manualOrderDlq() {
        return QueueBuilder.durable("lab.orders.manual.dlq").build();
    }

    @Bean
    Binding manualOrderDlqBinding(
            Queue manualOrderDlq, DirectExchange demoDlx) {
        return BindingBuilder.bind(manualOrderDlq)
                .to(demoDlx)
                .with("order.failed");
    }
}
~~~

This example shows queue **lab.orders.manual** configured with a DLX. To actually send a message to that queue in the lab, publish via the **default exchange** with the queue name as the routing key, or add a binding from another business exchange. When a message is rejected/nacked with `requeue=false` and a valid DLX is present, check the DLQ in RabbitMQ Management; never assume dead-lettering succeeded if the configuration or destination is broken.

In production, consider configuring DLX via policies instead of hardcoding queue arguments, because modifying arguments on existing queues is restricted; the choice depends on how your system manages topology.

## 13. Observing Headers and Channels Safely

In **RabbitMQ Management**, open the queue and inspect **Ready**, **Unacked**, **Consumers**, and deliver/ack rates. If a consumer uses manual ACK and forgets to ACK, **Unacked** will climb up to the prefetch limit.

If RabbitMQ runs in a Docker Compose service named **rabbitmq**, run:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
~~~

When troubleshooting, log fields that aid traceability:

~~~text
eventId=evt-1001 tenant=store-a
queue=lab.orders.created routingKey=order.created
redelivered=false outcome=PROCESSED
~~~

Good practices:

- Set a stable **messageId/eventId** on the publisher and preserve it across retries of the same event.
- Log **consumerQueue, receivedRoutingKey, eventType, outcome** without dumping full bodies or sensitive headers.
- When using `@Headers`, never put all header values into metric labels; arbitrary values like `eventId` cause **high cardinality**.
- Track conversion/missing-header errors separately from business errors: some failures occur **before the handler is ever called**.
- Monitor publisher confirms/returns to verify messages entered the broker/routed properly; those signals **do not replace consumer ACKs**.
- If using `Channel` for manual ACK, never pass the channel or delivery tag to another thread to act on arbitrarily after the listener has returned.

**Security note:** `tenant-id`, `user-id`, or `source-service` set by a producer **are not proof of authentication**. Use RabbitMQ permissions, TLS, application-layer authentication, and anti-spoofing measures. Never authorize access to tenant data based solely on an untrusted header.

## 14. Hands-On Practice and Expected Results

Follow this sequence to avoid sample listeners competing on the same queue:

1. Start RabbitMQ locally, create an appropriate account, and enable the Management UI.
2. Enable only **DemoOrderListener** from Section 9 along with its topology/publisher; keep other sample listeners unregistered.
3. Publish `order.created:O-1001` with header **tenant-id=store-a**.
4. Verify logs include **body**, **tenant**, **receivedRoutingKey=order.created**, **messageId**, and `traceId=null`.
5. Add `trace-id` on the producer and publish a new event; verify the optional header resolves to the actual value.
6. Temporarily remove `tenant-id` while it is a required `@Header`; observe the resolution error before the handler and the container policy, then restore it.
7. Run a raw `org.springframework.amqp.core.Message` listener **in place of** the demo listener to inspect `body` bytes and `MessageProperties`.
8. Configure `manualAckFactory` for **lab.orders.manual** and publish a message to that queue; watch **Unacked** drop after `basicAck`.
9. Send an invalid payload to the manual queue; verify `basicReject(tag,false)` and inspect **lab.orders.manual.dlq** if DLX is configured properly.
10. Simulate a handler failure and redelivery in the lab; confirm **deliveryTag can change** while the logical event ID stays the same.

### Checklist for Each Parameter

| To Verify | How to Verify |
| --- | --- |
| **@Payload String** | Log the decoded payload content |
| **Raw Message** | Compare raw body bytes and MessageProperties with the sent message |
| **Spring Messaging Message<T>** | Use `getPayload()` and `getHeaders()` instead of decoding `byte[]` manually |
| **MessageProperties** | Read `messageId`, `consumerQueue`, `receivedExchange`/`routingKey` |
| **@Header** | Test required headers, optional headers, and mismatched types |
| **@Headers Map** | Inspect custom headers and mapped metadata without assuming every property is present |
| **Channel** | In MANUAL mode, ACK/NACK with the exact delivery tag, watching Unacked and DLQ |

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Without @Payload, Spring won't recognize the body" | A single compatible payload parameter can be resolved **without @Payload** |
| "Message in all examples is the same class" | **org.springframework.amqp.core.Message** and **org.springframework.messaging.Message<T>** are two distinct types |
| "JSON always converts to a DTO automatically" | Requires a compatible converter and type contract |
| "@Headers is raw MessageProperties" | It is a **mapped headers Map**; `MessageProperties` is a different object |
| "All headers come from the publisher" | **receivedRoutingKey, consumerQueue, deliveryTag** are receiver-side metadata |
| "Adding @Header turns missing values into null" | Default is **required=true**; use `required=false` only when appropriate |
| "Having Channel means you should ACK manually" | Only ACK/NACK manually when the container is in **MANUAL** mode |
| "basicAck(tag,true) only ACKs the current message" | `multiple=true` can ACK **multiple prior deliveries** on the same channel |
| "Delivery tag is the event ID" | The tag belongs to the **channel/delivery** and changes on redelivery |
| "Reject without requeue creates a DLQ automatically" | The queue must have a DLX and valid destination route configured |
| "Two @RabbitListener methods on the same queue both get every message" | They act as **competing consumers**, splitting deliveries |
| "Handler returning normally means exactly once" | ACKs and side effects can still be interrupted; idempotency is still required |

## 16. Self-Check Questions

**Question 1.** In `@RabbitListener`, what is the difference between `@Payload OrderCreated` and `org.springframework.amqp.core.Message`?

**Question 2.** A method accepts `@Header("tenant-id") String tenantId`. A message arrives without that header. Why isn't the method invoked? How do you fix it if the header is optional?

**Question 3.** To read the queue name, routing key, and delivery tag, which **@Header** constants should you use? Is `Channel` strictly necessary?

**Question 4.** You have `@Headers Map<String,Object>`. Should you treat every field in the map as a trusted custom header supplied by the producer?

**Question 5.** Why must manual ACK via `channel.basicAck(tag,false)` be called on the channel tied to the current delivery?

**Question 6.** A listener has `acknowledge-mode=auto` and calls `channel.basicAck(tag,false)` inside. What is the risk?

**Question 7.** A consumer NACKs with `requeue=false`. Is the message guaranteed to land in a DLQ? What conditions are required?

**Question 8.** Two `@RabbitListener(queues="same.queue")` methods run at the same time; is each message guaranteed to invoke both methods?

**Suggested Answers:**

1. **@Payload DTO** receives business data **after conversion**; raw AMQP **Message** provides the original body bytes and `MessageProperties`.
2. **@Header** defaults to `required=true`; use `@Header(name="tenant-id", required=false)` with a nullable type and validate per contract.
3. **AmqpHeaders.CONSUMER_QUEUE**, **RECEIVED_ROUTING_KEY**, **DELIVERY_TAG**; `Channel` is unnecessary if you only read/log them, but required for manual ACK/NACK.
4. **No.** The map contains both custom headers and Spring-mapped metadata; validate and authorize independently.
5. A delivery tag is only meaningful **on that exact channel**; ACKing on another channel or ACKing twice causes errors.
6. The container will also attempt to ACK, risking double ACK / unknown delivery tag and closing the channel.
7. **Not guaranteed.** The queue needs a DLX and proper routing to a DLQ; otherwise the message may be dropped.
8. **No.** They are competing consumers on one queue; if each business logic needs a copy, use separate queues with appropriate bindings.

## 17. Checklist Before Taking a Listener to Production

A clean listener signature clarifies responsibilities:

1. **Payload:** define data types and `MessageConverter`; validate schema and version.
2. **Message:** use raw AMQP `Message` only when body bytes/properties are needed; avoid confusing it with Spring Messaging `Message`.
3. **@Header:** extract only necessary metadata; declare optionality accurately and validate types.
4. **@Headers:** do not log sensitive fields, do not blindly trust values, and never use `eventId` as a metric label.
5. **Channel:** perform manual ACK only when needed; never retain across threads/channels or double-ACK.
6. **Delivery tag:** never use as an event identifier; ACK/NACK the right tag under the right container mode.
7. **Failure path:** classify parse, validation, business, and I/O errors; provide bounded retries, dead-lettering, and observability.
8. **Reliability:** use stable `eventId`, idempotency, transactions, and publisher confirms/returns where the business flow requires them.
9. **Topology:** ensure exchanges/queues/bindings exist; verify consumers connect to the right broker/vhost and queue.

**Conclusion:** `@RabbitListener` flexibly supports everything from simple **@Payload** parameters to **raw AMQP Message**, **Spring Messaging Message**, **Channel**, **@Header**, and **@Headers**. Choose **the fewest parameters needed for your business logic**, access `Channel` only when delivery control is required, and combine converters, validation, ACK/NACK, retry/dead-lettering, and idempotency to build reliable Spring AMQP consumers.

### References

- [Spring AMQP – Annotated Endpoint Method Signature](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable-signature.html)
- [Spring AMQP – Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP – Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html)
- [Spring AMQP – Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP – AmqpHeaders API](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/support/AmqpHeaders.html)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
