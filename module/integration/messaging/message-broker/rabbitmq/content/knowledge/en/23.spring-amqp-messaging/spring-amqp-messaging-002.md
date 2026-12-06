# How convertAndSend Differs from send in Data Conversion

## Lesson Objectives

After this lesson, you can:

1. Distinguish `RabbitTemplate.send(...)` and `RabbitTemplate.convertAndSend(...)` based on **input object**, **payload conversion step**, and **metadata responsibility**.
2. Understand the role of `org.springframework.amqp.support.converter.MessageConverter` and `MessageProperties` in turning a Java object into an AMQP message and converting it back upon receipt.
3. Use the default `SimpleMessageConverter` for `String`/`byte[]`, and configure a JSON converter for business events.
4. Write two ways of sending **the same OrderCreated event**: `send` with pre-prepared JSON bytes and `convertAndSend` with a Java record.
5. Choose the sending method matching your data contract, handle conversion errors, and verify content type, encoding, headers, and publisher confirms.

In the **Messaging with Spring AMQP** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, we use Spring Boot to build asynchronous messaging on RabbitMQ: the publisher sends to an exchange, the broker uses routing keys/bindings to route into a queue, and the consumer processes messages via acknowledgements. The question for this lesson sits right **before the publish step**: where does Spring get the bytes to send, and who decides the data format?

## 1. Core Difference

`RabbitTemplate` supports both APIs:

~~~java
// 1. You have already prepared an AMQP Message (body is byte[]).
rabbitTemplate.send(exchange, routingKey, amqpMessage);

// 2. You have a Java object; Spring converts it into an AMQP Message.
rabbitTemplate.convertAndSend(exchange, routingKey, javaObject);
~~~

In both cases, the output goes through the same AMQP 0-9-1 publish pipeline of `RabbitTemplate` to RabbitMQ. The difference lies in the step that **creates the Spring AMQP Message**.

~~~mermaid
flowchart TD
    A["Java object<br/>OrderCreated"] --> B["convertAndSend"]
    B --> C["MessageConverter.toMessage(object, props)"]
    C --> D["Spring AMQP Message<br/>byte[] body + MessageProperties"]
    E["Application builds<br/>Message(byte[], props)"] --> F["send"]
    F --> D
    D --> G["RabbitTemplate publish pipeline"]
    G --> H["RabbitMQ exchange"]
    H --> I["Binding / routing key"]
    I --> J[("Queue")]
~~~

| Criterion | `send(...)` | `convertAndSend(...)` |
| --- | --- | --- |
| Input | `org.springframework.amqp.core.Message` | `Object`: can be `String`, `byte[]`, POJO/record, etc. |
| Who creates `byte[] body`? | Application or a serializer library invoked by the application beforehand | `MessageConverter.toMessage(...)` used by `RabbitTemplate` |
| Who sets `contentType`/`contentEncoding`? | Whoever constructs `MessageProperties` | The converter sets them according to the format; can be further adjusted via `MessagePostProcessor` |
| Calls converter before publishing? | **No**, because a `Message` is already provided | **Yes** |
| Manual JSON serialization needed? | Yes, if you want to send JSON bytes | No, if an appropriate JSON converter is configured |
| Shares exchange and routing key handling? | Yes | Yes |
| Supports publisher confirms/mandatory returns? | Yes, if configured | Yes, if configured |
| Strength | Exact control over body bytes and metadata | Concise business code, consistent formatting via converter |

**Two notes:**

- Calling `send` **does not skip** all message processing steps. Any `beforePublishPostProcessors` configured on `RabbitTemplate` can still run in the shared publish pipeline. What `send` skips is the `MessageConverter.toMessage(...)` step.
- Choosing `convertAndSend` **does not automatically make the payload JSON**. The format depends on the configured converter; the default converter of `RabbitTemplate` is `SimpleMessageConverter`.

## 2. What Does a Spring AMQP Message Contain?

Do not confuse `org.springframework.amqp.core.Message` with a business POJO or `org.springframework.messaging.Message<?>`. A Spring AMQP message contains:

~~~text
org.springframework.amqp.core.Message
├── byte[] body
└── MessageProperties
    ├── contentType       (text/plain, application/json, ...)
    ├── contentEncoding   (UTF-8, ...)
    ├── messageId
    ├── correlationId
    ├── deliveryMode      (PERSISTENT / NON_PERSISTENT)
    ├── headers           (schemaVersion, eventType, ...)
    └── other AMQP properties
~~~

RabbitMQ **does not know** what a Java record `OrderCreated` is. The broker receives body bytes and metadata, then routes based on **exchange + routing key + binding**. Decoding the bytes back into `OrderCreated` happens on the **consumer** using a matching converter.

With `send`, you can write:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;

byte[] body = "{\"orderId\":\"ORD-42\"}"
    .getBytes(StandardCharsets.UTF_8);

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding(StandardCharsets.UTF_8.name());
props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
props.setMessageId("evt-42");
props.setHeader("schemaVersion", 1);

Message message = new Message(body, props);
rabbitTemplate.send("shop.orders.x", "order.created", message);
~~~

If you set `contentType=application/json` while the body is Java serialized bytes or invalid JSON, the broker can still store the message; the consumer's JSON converter will only discover the decoding error later. **Metadata must reflect the actual content.**

## 3. Default Converter: SimpleMessageConverter

`RabbitTemplate` defaults to `SimpleMessageConverter` if no other converter is configured. It supports three main data groups:

| Value passed to `convertAndSend` | Typical `SimpleMessageConverter` behavior | Things to watch out for |
| --- | --- | --- |
| `String` | Encodes characters to bytes and attaches a text content type | Consumer needs compatible charset; default typically uses UTF-8. |
| `byte[]` | Uses bytes directly as body, attaches binary content type | Does not automatically treat bytes as JSON or XML. |
| `Serializable` | Can use **Java native serialization** | Tightly couples Java producer/consumer; unsuitable for polyglot contracts, carries deserialization risks. |
| Unsupported POJO | No suitable business conversion | Do not rely on fallback behavior; define the proper converter and verify output. |

Example:

~~~java
// With the default SimpleMessageConverter:
rabbitTemplate.convertAndSend(
    "shop.orders.x", "order.created", "ORD-42"
);
// The message carries a UTF-8 string body.

// Does NOT mean producing JSON from a POJO:
rabbitTemplate.convertAndSend(
    "shop.orders.x", "order.created", new OrderCreated("evt-1", "ORD-42", "CREATED")
);
// For an explicit JSON contract, configure a JSON MessageConverter.
~~~

In the example, `OrderCreated` is a record that does not declare `implements Serializable`. Do not assume `SimpleMessageConverter` will serialize this record to JSON. Even for `Serializable` objects, Java serialization is a poor choice for long-lived data exchange systems. In cross-service integrations, **JSON, Avro, or Protobuf with a schema** are much easier to maintain.

### The Receiving Side Also Uses the Converter

`RabbitTemplate` provides a corresponding pair of APIs:

~~~java
Message raw = rabbitTemplate.receive("shop.orders.q");
Object converted = rabbitTemplate.receiveAndConvert("shop.orders.q");
~~~

- `receive(...)` returns a `Message` (body bytes and metadata) or `null` if no message arrives within the configured timeout.
- `receiveAndConvert(...)` calls `MessageConverter.fromMessage(...)` before returning the object. The returned Java type depends on the converter, content type, and type information; it is **not** guaranteed to always be `OrderCreated` unless appropriate converter/type mapping is configured.
- `@RabbitListener` also uses the conversion mechanism when mapping messages to method parameters. The framework adds a separate method argument conversion step; therefore, listener binding errors sometimes originate from the listener container's converter rather than the publisher.

**Practice note:** the two `receive` calls above, if executed consecutively on the same queue, are **two separate message retrievals**. They do not re-read the same message that was already removed from the queue.

## 4. Spring Boot Example: Two Ways to Send the Same Event

This section uses **Spring Boot 3.x / Spring AMQP 3.x** and `Jackson2JsonMessageConverter`. With Spring AMQP 4.x, the JSON converter uses Jackson 3 and is named `JacksonJsonMessageConverter`; do not copy imports verbatim across the two version lines.

Suppose we have the event:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "status": "CREATED"
}
~~~

The application declares a direct exchange and a queue to observe both sending approaches. Run RabbitMQ on `localhost:5672` with a test vhost; use `guest/guest` only for local lab exercises.

### 4.1. Dependencies

In a Spring Boot 3.x project managing dependency versions via a BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
~~~

`application.yml` file:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
~~~

In production, pass credentials via secrets/environment variables and grant appropriate `configure/read/write` permissions on the vhost.

### 4.2. Business Record

File `src/main/java/com/example/rabbitlab/OrderCreated.java`:

~~~java
package com.example.rabbitlab;

public record OrderCreated(
    String eventId,
    String orderId,
    String status
) {}
~~~

This is typed Java data. On the AMQP wire, it still must become `byte[]`. Avoid using an internal Java class as the sole "wire schema" when applications run different versions; define event names and schema versions in the integration contract.

### 4.3. Declaring Topology and JSON Converter

File `src/main/java/com/example/rabbitlab/MessagingConfig.java`:

~~~java
package com.example.rabbitlab;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingConfig {
    public static final String EXCHANGE = "shop.lab.orders.x";
    public static final String QUEUE = "shop.lab.orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    Declarables orderTopology() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();
        Binding binding = BindingBuilder
            .bind(queue).to(exchange).with(ROUTING_KEY);
        return new Declarables(exchange, queue, binding);
    }

    @Bean
    MessageConverter jsonConverter(ObjectMapper objectMapper) {
        return new Jackson2JsonMessageConverter(objectMapper);
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            MessageConverter jsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(jsonConverter);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            MessageConverter jsonConverter) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(jsonConverter);
        return factory;
    }
}
~~~

Here `Jackson2JsonMessageConverter` is explicitly configured for both the **publisher** and the **listener container**. On outbound conversion, the converter creates JSON bytes and matching metadata, optionally adding type headers. On receipt, it uses the content type and listener type info to map the data into `OrderCreated`.

This example uses the `ObjectMapper` bean created by Spring Boot/Jackson auto-configuration when Jackson 2 is on the classpath. If the project already has a custom JSON configuration (modules, naming strategy, custom serializers), share that configuration so the publisher and consumer do not decode differently.

### 4.4. Publisher: Both send and convertAndSend

File `src/main/java/com/example/rabbitlab/OrderPublisher.java`:

~~~java
package com.example.rabbitlab;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    // Approach A: manually prepare Message, then call send().
    public void publishWithSend(OrderCreated event)
            throws JsonProcessingException {
        byte[] jsonBody = objectMapper.writeValueAsBytes(event);

        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(event.eventId());
        props.setHeader("schemaVersion", 1);
        props.setHeader("eventType", "OrderCreated");

        Message message = new Message(jsonBody, props);
        rabbitTemplate.send(
            MessagingConfig.EXCHANGE,
            MessagingConfig.ROUTING_KEY,
            message
        );
    }

    // Approach B: pass Java object, converter handles serialization.
    public void publishWithConvertAndSend(OrderCreated event) {
        rabbitTemplate.convertAndSend(
            MessagingConfig.EXCHANGE,
            MessagingConfig.ROUTING_KEY,
            event,
            message -> {
                // MessagePostProcessor runs AFTER the object is converted.
                MessageProperties props = message.getMessageProperties();
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setMessageId(event.eventId());
                props.setHeader("schemaVersion", 1);
                props.setHeader("eventType", "OrderCreated");
                return message;
            }
        );
    }
}
~~~

**Both methods send JSON** because `send()` manually serializes using Jackson's `ObjectMapper`, while `convertAndSend()` goes through `Jackson2JsonMessageConverter`. The results are **equivalent in business data** though not necessarily identical byte-for-byte or header-for-header: the JSON converter may add type headers such as `__TypeId__`, whereas the manually constructed `Message` lacks those headers.

Calling both methods sends **two independent messages**; Spring does not automatically "deduplicate" messages just because `eventId` is the same.

### 4.5. Consumer: Reading Both Messages with One Java Type

File `src/main/java/com/example/rabbitlab/OrderListener.java`:

~~~java
package com.example.rabbitlab;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    @RabbitListener(queues = MessagingConfig.QUEUE)
    public void onOrderCreated(OrderCreated event, Message rawMessage) {
        System.out.printf(
            "eventId=%s orderId=%s contentType=%s%n",
            event.eventId(),
            event.orderId(),
            rawMessage.getMessageProperties().getContentType()
        );
        // When the method returns normally, the container performs AUTO ACK.
    }
}
~~~

The `OrderCreated` parameter is converted from the body using the listener factory's converter; the `Message` parameter keeps the raw message for observing metadata. With **method-level** `@RabbitListener`, Spring can infer the target type `OrderCreated` even when the message created by `send` has no type headers. If using a class-level multi-method listener, interface/abstract types, or non-Spring applications, manage type metadata/schemas more explicitly.

### 4.6. Running the Demo

File `src/main/java/com/example/rabbitlab/RabbitLabApplication.java`:

~~~java
package com.example.rabbitlab;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RabbitLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(RabbitLabApplication.class, args);
    }

    @Bean
    CommandLineRunner demo(OrderPublisher publisher) {
        return args -> {
            publisher.publishWithSend(
                new OrderCreated("evt-send-1", "ORD-1001", "CREATED")
            );
            publisher.publishWithConvertAndSend(
                new OrderCreated("evt-convert-1", "ORD-1002", "CREATED")
            );
        };
    }
}
~~~

Once the application establishes a connection, `RabbitAdmin` declares the exchange, queue, and binding from `Declarables`. The listener console is expected to receive two events:

~~~text
eventId=evt-send-1 orderId=ORD-1001 contentType=application/json
eventId=evt-convert-1 orderId=ORD-1002 contentType=application/json
~~~

Log order may depend on container scheduling. Re-running with the same `eventId` **still publishes** new messages; deduplication must be designed at the business layer. If the broker, binding, or listener is not ready, handle errors based on actual state rather than treating the example as a complete readiness check.

## 5. Roles of MessageConverter and MessagePostProcessor

### 5.1. MessageConverter Operates Bidirectionally

Main interface:

~~~java
public interface MessageConverter {
    Message toMessage(Object object, MessageProperties props)
        throws MessageConversionException;

    Object fromMessage(Message message)
        throws MessageConversionException;
}
~~~

The names above represent the Spring AMQP API (omitting package/imports and helper overloads in specific versions). `toMessage` is used when calling `convertAndSend`; `fromMessage` is used when calling `receiveAndConvert` or when the listener container decodes a message.

Example of an event lifecycle:

~~~text
Java record OrderCreated
    -- toMessage(Jackson2JsonMessageConverter) -->
AMQP Message(body = UTF-8 JSON, contentType = application/json)
    -- RabbitMQ routes via exchange/binding -->
AMQP Message(byte[] body + properties)
    -- fromMessage(Jackson2JsonMessageConverter) -->
OrderCreated (or configured target type)
~~~

If the sender uses a JSON converter while the receiver uses `SimpleMessageConverter`, the consumer may receive `byte[]` instead of an object. To prevent this error, align on the **wire format** (`application/json`), schema/version, and matching converter or parser on the consumer.

### 5.2. MessagePostProcessor Modifies Messages After Conversion

`convertAndSend(..., MessagePostProcessor)` invokes the post-processor **after `toMessage`, before sending**. Thus it is well-suited for adding metadata not present in the payload:

~~~java
rabbitTemplate.convertAndSend(
    "shop.orders.x",
    "order.created",
    event,
    message -> {
        message.getMessageProperties().setMessageId(event.eventId());
        message.getMessageProperties().setHeader("traceId", traceId);
        message.getMessageProperties().setHeader("schemaVersion", 1);
        return message;
    }
);
~~~

`MessagePostProcessor` can modify `body` or `contentType`, but if doing so, metadata must remain consistent with the data. You should not convert a JSON body into another format while leaving `contentType=application/json`.

`RabbitTemplate.setBeforePublishPostProcessors(...)` is a global pre-publish processing mechanism that can affect both `send` and `convertAndSend`; it is suitable for logging, compression, or shared processing when designed cleanly with the consumer contract.

### 5.3. When to Pass a Message Directly?

Choose `send` when you **already have exact wire bytes** or a custom serializer, such as:

- Avro/Protobuf payloads already encoded at the domain integration layer, with contract-defined schema ID/content type.
- Binary documents (PDF, images) that do not need conversion into POJOs.
- Messages forwarded from another system where most of the raw body/properties should be preserved, after safety checks and necessary metadata updates.
- Integration tests wanting exact control over bytes and headers to test converter error handling.

Choose `convertAndSend` when application logic has `OrderCreated`/`InvoicePaid` as Java objects and a standardized converter is in place. This usually keeps producer code simple and avoids each service writing its own divergent JSON logic.

## 6. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`convertAndSend` always sends JSON." | The converter decides; the default is `SimpleMessageConverter`, so a JSON converter must be configured. |
| "`send` sends a Java object directly to RabbitMQ." | `send` takes a Spring AMQP `Message` containing `byte[]`, not arbitrary domain POJOs. |
| "Just setting `contentType=application/json` turns the body into JSON." | `contentType` is metadata; the bytes must be produced by an appropriate serializer. |
| "`convertAndSend` automatically converts the message when the consumer receives it." | Outbound uses `toMessage`; the consumer must have a matching `fromMessage` or parser. |
| "Switching `send` to `convertAndSend` fixes a NO_ROUTE error." | NO_ROUTE is an exchange, routing key, and binding issue; converters do not create queues or bindings. |
| "`send` bypasses all post-processors." | It skips the object-to-message converter step, but still traverses the configured publish pipeline. |
| "`convertAndSend` returning means the consumer has processed it." | The method only finishes the send call; broker confirms, mandatory returns, and consumer acks are separate mechanisms. |
| "Java producer and consumer sharing a class is enough for compatibility." | Wire format, content type, encoding, schema, and data evolution must be agreed upon. |

### MessageProperties Are Not Business Headers

Metadata has two layers:

- **Dedicated AMQP properties:** `contentType`, `contentEncoding`, `messageId`, `correlationId`, `deliveryMode`, `expiration`, etc.
- **Application headers:** `schemaVersion`, `eventType`, `tenantId`, `traceId`, etc., defined by the application.

Do not abuse application headers to store large business payloads or secrets. Nor should you rely on `messageId` as a broker-side deduplication guarantee: it is just a property; idempotency must usually be implemented in the consumer or business system.

## 7. Impact on Reliability: Routing, Confirms, and Acknowledgements

Having Spring convert an object to JSON **does not alter RabbitMQ's delivery guarantees**. Whether calling `send` or `convertAndSend`, you still must design separately for:

1. **Exchange/binding:** the destination exists and the routing key matches.
2. **Mandatory returns:** detecting messages unroutable to any queue (if mandatory is set and callbacks are handled).
3. **Publisher confirms:** knowing whether the broker confirmed or rejected the publish; timeouts/connection drops can still leave an unknown state.
4. **Consumer acknowledgement:** telling the broker the consumer processed the delivery; unrelated to how the producer serialized it.
5. **Retry/DLX/idempotency:** reacting to processing failures, routing failed messages, and defending against redelivery.

~~~mermaid
sequenceDiagram
    participant Service as Producer Service
    participant Converter as MessageConverter
    participant Broker as RabbitMQ
    participant Listener as Consumer
    Service->>Converter: convertAndSend(OrderCreated)
    Converter-->>Service: Message(JSON bytes + properties)
    Service->>Broker: basic.publish(exchange, routingKey, Message)
    Broker-->>Service: publisher confirm (if enabled)
    Broker->>Listener: delivery
    Listener->>Listener: fromMessage + business processing
    Listener-->>Broker: consumer ACK/NACK per config
~~~

**Conversion failure scenario:** if the converter throws `MessageConversionException`/serialization error **before the publish step**, RabbitMQ may not have received any message for that call. This is a producer-side error; log the event details, check the schema, and decide on appropriate handling—**do not** equate it with a broker NACK. Conversely, once publishing has started and an I/O error occurs, the outcome may be indeterminate and retries must be idempotent.

### Data Durability and Content Type

`deliveryMode=PERSISTENT` works alongside durable queue configuration and proper confirmation mechanisms, but it does not eliminate all operational failures. To verify messages are not lost on broker restarts or processing failures, review queue type, producer confirms, retries, and data persistence mechanisms.

Do not use Java native deserialization for messages from untrusted sources. With JSON, restrict type mapping and configure allowed trusted packages; prefer explicit schema contracts rather than letting internal Java type headers become a public inter-service API.

## 8. Hands-on Practice

1. Run local RabbitMQ and the Spring Boot 3.x application from Section 4. Verify the queue receives two distinct messages, both with `contentType` equal to `application/json`.
2. Inspect the raw payload using the RabbitMQ Management UI or `rabbitTemplate.receive(...)` in **a separate lab consumer**. Confirm the body is genuinely UTF-8 JSON, not just by checking metadata.
3. Inspect the headers of messages sent via `send` and `convertAndSend`. Compare `messageId`, `schemaVersion`, `eventType`, and type headers added by the JSON converter.
4. Switch the publisher converter back to `SimpleMessageConverter` in a test vhost and try sending `OrderCreated`. Observe the unexpected behavior/exception/fallback to explain why a POJO does not automatically become JSON.
5. Send JSON using `send` while deliberately setting `contentType=text/plain` in the lab; observe the consumer receiving string/bytes or throwing a conversion error depending on the converter and listener configuration. Fix the metadata and retry.
6. Delete or modify the lab binding in the test environment and test both APIs. Explain why both suffer the exact same routing error regardless of data conversion.
7. Add a `MessagePostProcessor` to `convertAndSend` to attach `traceId`. Add a shared before-publish post-processor and verify it also sees messages created by `send`.

**Completion criteria:** identify who builds the bytes in each API, accurately state the effects of `MessageConverter` and `MessagePostProcessor`, describe how the consumer decodes the message, and explain why publish reliability does not depend on calling `send` vs. `convertAndSend`.

## 9. Quick Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Consumer receives `byte[]` instead of `OrderCreated` | Listener uses `SimpleMessageConverter` or lacks type mapping | Configure JSON converter on the listener, check content type and target type. |
| `MessageConversionException` before sending | POJO incompatible with converter or JSON serializer error | Check converter, model, and custom serializers; do not infinitely retry the same bad payload. |
| Consumer fails to parse JSON sent with `send` | Invalid JSON body or wrong `contentType` | Compare raw bytes with metadata and schema. |
| Consumer receives wrong object type | Type headers mismatch, converter trusts unsuitable metadata, or different inference | Configure explicit type mapping/inferred type; avoid blindly trusting type headers. |
| Publisher ACK received but no consumer log | Message unrouted, consumer not running, TTL/requeue, or backlog | Check exchange, binding, queue, and consumer status; use mandatory returns when needed. |
| Sending same event twice causes duplicate DB records | Two publish calls produce two messages, or retry on ambiguous confirm | Add stable event ID, idempotent consumer, and controlled retry. |
| Changing converter breaks only one direction | Publisher uses new converter, listener factory still uses old one | Configure both RabbitTemplate and listener container/adapter properly. |
| Breaks only after upgrading Spring AMQP to 4.x | JSON converter API name changed with Jackson 3 line | Use Spring AMQP 4.x `JacksonJsonMessageConverter` and update dependencies/imports. |

## 10. References

- [Spring AMQP – Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `send` overloads, `RabbitTemplate`, `Message`, and publish metadata.
- [Spring AMQP – Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `convertAndSend`, `SimpleMessageConverter`, and JSON converters.
- [Spring AMQP 3.2 – Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter` with Jackson 2.
- [Spring AMQP 4.x – Message Converters](https://docs.spring.io/spring-amqp/reference/4.0/amqp/message-converters.html): `JacksonJsonMessageConverter` using Jackson 3.
- [Spring AMQP – Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): conversion in `@RabbitListener` and method type inference.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): routing, mandatory flag, and publisher reliability.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): scope of publisher and consumer ACK/NACK.

> **Takeaway:** `send` accepts a **Spring AMQP `Message` with pre-built bytes and properties**; `convertAndSend` accepts a **Java object**, calls `MessageConverter` to build the message, and then enters the same publish pipeline. Choose the API based on where you want serialization responsibility to sit, while keeping content type, schema, and converters consistent at both ends.
