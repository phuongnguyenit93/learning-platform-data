# receiveAndConvert() and Consumer-Side Data Conversion

## Learning Objectives

In **Spring AMQP**, producers typically use **RabbitTemplate.convertAndSend()** to turn a Java object into a message sent to RabbitMQ. Conversely, an application can **actively fetch a message from a queue** and convert it into Java data using **RabbitTemplate.receiveAndConvert()**. This is **on-demand synchronous consumption (polling)**, distinct from the continuous listener mechanism of **@RabbitListener**.

This lesson belongs to the **Message Consumption** chapter of the **SPRING_AMQP** module. Beyond data conversion, we will connect these concepts with exchanges, queues, bindings, delivery acknowledgements, retries, dead-lettering, and system observability to build reliable asynchronous processing.

After this lesson, you can:

1. Explain **receive()**, **receiveAndConvert()**, **receiveAndConvert(queue, timeout)**, and how they retrieve data.
2. Distinguish **no message available**, **connection errors**, **conversion errors**, and **business errors**.
3. Understand how **MessageConverter** handles **body byte[]**, **contentType**, **contentEncoding**, type headers, and the target Java type.
4. Receive **String**, **byte[]**, **JSON DTOs**, and generic types using an appropriate converter.
5. Decide when to poll with RabbitTemplate and when to use **@RabbitListener**.
6. Prevent message loss on conversion failure and handle duplicates using **idempotency**.

## 1. The Path from a RabbitMQ Message to a Java Object

RabbitMQ stores and delivers messages as body bytes alongside AMQP properties. It **does not automatically know which Java class represents that body**.

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate.convertAndSend"] --> X{"Exchange<br/>orders.events"}
    X -->|"routing key + binding"| Q[("Queue<br/>orders.created.receive")]
    Q --> R["RabbitTemplate.receiveAndConvert"]
    R --> M["AMQP Message<br/>byte[] + MessageProperties"]
    M --> C["MessageConverter<br/>fromMessage"]
    C --> O["String / byte[] / DTO"]
~~~

Functionally, **receiveAndConvert()** performs two tasks:

1. **Receive:** fetches a message from a RabbitMQ queue over the AMQP protocol.
2. **Convert:** invokes a converter to turn **org.springframework.amqp.core.Message** into a Java object.

You can visualize it as:

~~~java
Message message = rabbitTemplate.receive("orders.created.receive");
Object value = message == null
        ? null
        : rabbitTemplate.getMessageConverter().fromMessage(message);
~~~

This is a **logical illustration**, not the exact internal implementation of every version. It shows why you must separate **fetching the message** from **decoding the body** when diagnosing errors.

### Easily confused message types

| Type | Library | Primary Data |
| --- | --- | --- |
| **org.springframework.amqp.core.Message** | Spring AMQP | **byte[] body** and **MessageProperties** |
| **org.springframework.messaging.Message&lt;T&gt;** | Spring Messaging | **payload T** and MessageHeaders |
| **OrderCreatedEvent** | Application-defined DTO | Business data such as eventId, orderId |
| **com.rabbitmq.client.GetResponse** | RabbitMQ Java Client | Low-level result of a basic.get command |

**receive()** returns a raw AMQP Message. **receiveAndConvert()** returns whatever the converter produces; it does **not** return a DTO by default merely because the JSON looks like that DTO.

## 2. The receiveAndConvert() API in RabbitTemplate

Common calls:

~~~java
// Read from the default receive queue configured on RabbitTemplate.
Object a = rabbitTemplate.receiveAndConvert();

// Read from an explicitly specified target queue.
Object b = rabbitTemplate.receiveAndConvert("orders.created.receive");

// Read from the queue and wait up to about 2 seconds.
Object c = rabbitTemplate.receiveAndConvert(
        "orders.created.receive", 2_000L);
~~~

**receiveAndConvert() does not take an exchange/routing key** like **convertAndSend()**. It consumes from **an existing queue**. Exchanges and bindings determine which queue a message lands in **before** the consumer calls receive.

| Call | Queue Selection | Behavior |
| --- | --- | --- |
| **receiveAndConvert()** | Uses default receive queue on RabbitTemplate | Suitable when a template serves one specific queue |
| **receiveAndConvert(queueName)** | Queue name passed in | Fetches a message from that queue using the configured timeout |
| **receiveAndConvert(queueName, timeoutMillis)** | Queue name + timeout | Allows waiting for a message up to the specified duration |
| **receive(queueName)** | Queue name | Returns raw Message without conversion |
| **receiveAndConvert(queueName, ParameterizedTypeReference&lt;T&gt;)** | Queue + target type | Returns type T when the converter supports **SmartMessageConverter** |

### 2.1. What is returned when there is no message?

If the queue has no deliverable message within the wait window, receive/receiveAndConvert methods normally return **null**.

~~~java
Object result = rabbitTemplate.receiveAndConvert(
        "orders.created.receive");

if (result == null) {
    // No message received within the wait window.
    return;
}

System.out.println(result);
~~~

**null does not mean a connection error**. Authentication failures, an unavailable broker, or a nonexistent queue normally raise an exception rather than simply returning null. Do not write catch(Exception) and return null, as that hides operational failures.

If your application uses a custom converter that may return null from a valid message, consult that converter's contract. In learning examples using standard converters, null should be treated as a signal that no message was received.

### 2.2. Timeout: non-waiting and bounded waiting

In standard usage, **receiveTimeout=0** means not waiting for a message when the queue is empty. You can configure it as:

~~~java
rabbitTemplate.setReceiveTimeout(2_000L);
Object received =
        rabbitTemplate.receiveAndConvert("orders.created.receive");
~~~

Or pass a timeout for a single read:

~~~java
Object received = rabbitTemplate.receiveAndConvert(
        "orders.created.receive", 2_000L);
~~~

Timeout arguments are measured in **milliseconds**. With a positive timeout, a receive operation may **block the calling thread** until a message arrives or the timeout expires. **This is not a scheduler**: the application must still explicitly call it again to poll periodically.

Some APIs/branches support a special timeout value for indefinite waiting; in production applications, prefer **finite timeouts** and manage overall deadlines instead of holding threads indefinitely.

### 2.3. receiveAndConvert() is not peek

Most importantly: **receiveAndConvert is a message-consuming operation**, not a non-destructive read of a copy in the queue. Once a message is successfully retrieved, it is no longer a ready message for another worker to fetch intact via standard polling.

Do not use receiveAndConvert on a production queue just to "take a look at the payload." If you need to inspect messages, use a test queue, a copy routed to an audit queue, or an admin tool with appropriate requeue/ACK caution.

## 3. Default Converter: SimpleMessageConverter

If no other converter is configured, RabbitTemplate typically uses **SimpleMessageConverter**. This converter inspects the message's **contentType** and **contentEncoding** to decide how to decode it.

| Incoming Body/Properties | Typical SimpleMessageConverter Result | Things to Note |
| --- | --- | --- |
| **text/plain** with matching charset | **String** | Producer and consumer must agree on encoding |
| **byte[]** with non-text/non-serialization contentType | **byte[]** | Does not automatically turn JSON into a DTO |
| **application/json** without a JSON converter | Usually **byte[]** | JSON contentType does not make SimpleMessageConverter use Jackson automatically |
| **application/x-java-serialized-object** | May decode a Java serialized object if allowed by config | Do not use native Java serialization as an inter-service contract |

### 3.1. Example: sending and receiving a String

~~~java
// Producer.
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "Order ORD-1001 created");

// Consumer polling.
Object value = rabbitTemplate.receiveAndConvert(
        "orders.created.receive");

if (value instanceof String text) {
    System.out.println("Received text: " + text);
}
~~~

This example assumes exchange **orders.events** already binds routing key **order.created** to queue **orders.created.receive**, and both sides use compatible default converters.

### 3.2. Why do you get byte[] even when the producer sent JSON?

A producer can construct an AMQP Message with a JSON body and contentType **application/json**:

~~~java
String json = "{\"eventId\":\"e-101\",\"orderId\":\"ORD-1001\"}";
MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");

Message message = new Message(
        json.getBytes(StandardCharsets.UTF_8), props);

rabbitTemplate.send("orders.events", "order.created", message);
~~~

If the receiving side only has **SimpleMessageConverter**, the result of receiveAndConvert may still be **byte[]**. In that case:

~~~java
Object value = rabbitTemplate.receiveAndConvert(
        "orders.created.receive");

if (value instanceof byte[] bytes) {
    String jsonText = new String(bytes, StandardCharsets.UTF_8);
    // Parse JSON with your chosen JSON library and validate the schema.
}
~~~

**Do not cast directly** like **(OrderCreatedEvent) value** without knowing what type the converter returns. Java will throw **ClassCastException**, while the message may already have been removed from the queue.

### 3.3. Java native serialization: do not use as an event format

SimpleMessageConverter supports Serializable types and Java serialization/deserialization under certain conditions. This approach tightly couples services to Java classes and introduces security risks when reading untrusted data.

In multi-service systems, prefer **JSON, Protobuf, Avro**, or a format with an explicit contract and schema. Do not arbitrarily widen the deserialization class allowlist just to fix conversion errors.

## 4. Complete Example: JSON DTO with Spring AMQP 3.x

This example uses **Spring Boot 3.x**, **Spring AMQP 3.x**, and **Jackson2JsonMessageConverter**. If your project uses the Spring AMQP 4.x/Jackson 3 branch, converter APIs have different names; choose the right version rather than mixing code.

### 4.1. Dependencies

~~~xml
<!-- Spring Boot 3.x example: version is managed by Boot's BOM. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

The runtime environment requires RabbitMQ AMQP 0.9.1, typically on port **5672**, and an account with appropriate permissions. The project also needs Jackson JSON on the classpath; Spring Boot Web usually includes it, while minimal apps must check their actual dependencies.

### 4.2. DTO contract

~~~java
// OrderCreatedEvent.java
package com.example.contracts.orders;

public record OrderCreatedEvent(
        String eventId,
        String orderId,
        long totalAmount) {
}
~~~

Corresponding JSON body:

~~~json
{
  "eventId": "evt-101",
  "orderId": "ORD-1001",
  "totalAmount": 150000
}
~~~

In a real system, add **schemaVersion**, **occurredAt**, **currency**, and business validation. **eventId** must be stable enough to identify the event when the publisher retries or the consumer redelivers.

### 4.3. Declaring queue, exchange, binding, converter, and template

~~~java
package com.example;

import com.example.contracts.orders.OrderCreatedEvent;
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderReceiveConfig {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue orderReceiveQueue() {
        return QueueBuilder.durable("orders.created.receive").build();
    }

    @Bean
    Binding orderReceiveBinding(
            Queue orderReceiveQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(orderReceiveQueue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    DefaultClassMapper orderClassMapper() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(
                Map.of("order.created.v1", OrderCreatedEvent.class));
        mapper.setTrustedPackages(
                "com.example.contracts.orders",
                "java.lang",
                "java.util");
        // With @Bean, Spring invokes afterPropertiesSet() as needed.
        return mapper;
    }

    @Bean
    Jackson2JsonMessageConverter orderJsonConverter(
            DefaultClassMapper orderClassMapper) {
        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setClassMapper(orderClassMapper);
        return converter;
    }

    @Bean
    RabbitTemplate orderRabbitTemplate(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter orderJsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(orderJsonConverter);
        template.setReceiveTimeout(2_000);
        return template;
    }
}
~~~

**Role of each bean:**

- **ordersExchange** and **orderReceiveQueue** are RabbitMQ resources linked by **orderReceiveBinding**.
- **orderClassMapper** maps the alias **order.created.v1** to **OrderCreatedEvent.class** and restricts packages used when reading type metadata.
- **orderJsonConverter** serializes objects to JSON on send and decodes JSON on receive.
- **orderRabbitTemplate** uses that converter for both **convertAndSend** and **receiveAndConvert**, with a default 2-second polling wait.

The application assumes **RabbitAdmin** or a provisioning tool declares the topology. If Boot already created another RabbitTemplate, **select the right bean with @Qualifier**; do not assume every template in the ApplicationContext automatically picks up the new converter.

### 4.4. Producer publishing the DTO

~~~java
package com.example;

import com.example.contracts.orders.OrderCreatedEvent;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderProducer {
    private final RabbitTemplate template;

    public OrderProducer(
            @Qualifier("orderRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void send(OrderCreatedEvent event) {
        template.convertAndSend(
                "orders.events",
                "order.created",
                event,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(event.eventId());
                    message.getMessageProperties()
                            .setHeader("schemaVersion", 1);
                    return message;
                });
    }
}
~~~

Because the converter uses **DefaultClassMapper**, sending **OrderCreatedEvent** may attach the header **__TypeId__=order.created.v1** to the JSON message. **messageId** and custom header **schemaVersion** are supplementary metadata; they do not automatically make a DTO compatible if the schema evolves incompatibly.

**Reliability note:** **convertAndSend** does not return the consumer's processing outcome. To know whether the broker confirmed the publish and routed it successfully, handle **publisher confirms, mandatory returns**, and proper topology.

### 4.5. Consumer polling with receiveAndConvert

~~~java
package com.example;

import com.example.contracts.orders.OrderCreatedEvent;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderPollingConsumer {
    private final RabbitTemplate template;

    public OrderPollingConsumer(
            @Qualifier("orderRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void pollOnce() {
        Object converted = template.receiveAndConvert(
                "orders.created.receive", 2_000);

        if (converted == null) {
            System.out.println("No message available");
            return;
        }

        if (!(converted instanceof OrderCreatedEvent event)) {
            throw new IllegalStateException(
                    "Unexpected converted type: "
                    + converted.getClass().getName());
        }

        validate(event);
        System.out.println("Received order " + event.orderId());
        // Production: write to DB idempotently keyed by event.eventId().
    }

    private void validate(OrderCreatedEvent event) {
        if (event.eventId() == null
                || event.orderId() == null
                || event.totalAmount() < 0) {
            throw new IllegalArgumentException("Invalid event");
        }
    }
}
~~~

This method **actively polls once**; it does not run continuously on its own. The application can call it from a scheduled job or a coordinated maintenance operation. Repeated execution requires a scheduler, rate limits, and dedicated error management; a **while(true)** loop without backoff, shutdown signals, or thread limits easily wastes resources.

**Important warning about the polling example:** with common usage of RabbitTemplate.receiveAndConvert(), fetching/ACKing the message is performed by the template during the receive lifecycle, **not atomically** with validate() or saving to the DB after the method returns. If validate() fails after the converter returns the object, the message may **already have been removed from the queue**; do not expect RabbitMQ to redeliver it automatically as when @RabbitListener throws an exception inside a container.

## 5. Receiving Generic Types with ParameterizedTypeReference

A single DTO can often be identified via the **__TypeId__** type header. With JSON arrays or generic objects, receiving only **Object** may produce a **List/Map** containing elements that are not your DTO.

Example body:

~~~json
[
  {"eventId": "evt-201", "orderId": "ORD-201", "totalAmount": 1000},
  {"eventId": "evt-202", "orderId": "ORD-202", "totalAmount": 2000}
]
~~~

To supply the target type **List&lt;OrderCreatedEvent&gt;**, you can use **ParameterizedTypeReference** when **MessageConverter** supports **SmartMessageConverter**:

~~~java
import com.example.contracts.orders.OrderCreatedEvent;
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<OrderCreatedEvent>> type =
        new ParameterizedTypeReference<>() {};

List<OrderCreatedEvent> events =
        rabbitTemplate.receiveAndConvert(
                "orders.created.receive", type);

if (events != null) {
    for (OrderCreatedEvent event : events) {
        System.out.println(event.orderId());
    }
}
~~~

**Usage requirements:**

- RabbitTemplate's converter must implement **SmartMessageConverter** and understand type hints (such as the corresponding Jackson JSON converter).
- The body must actually be a **JSON array** of matching events; do not use a List type for a message containing a single JSON object.
- If the converter does not support typed conversion, the API may raise an error rather than safely inferring generics.
- A caller-supplied type hint does not replace checking **schemaVersion, contentType, required fields, and size limits**.

**Architectural choice:** in RabbitMQ, most events should be published **one event per message** for independent ACKs/retries. Packing a large list into one message means one bad item can force reprocessing the entire batch and makes messages heavier.

## 6. contentType, contentEncoding, and Type Headers

JSON conversion does not look at the body alone. For converters, three metadata sources are typically important:

| Metadata | Purpose | Example |
| --- | --- | --- |
| **contentType** | Identifies whether data is JSON or a matching format | **application/json** |
| **contentEncoding** / charset | Specifies how to decode byte sequences | **UTF-8** |
| **__TypeId__** | Java type/alias hint following Spring AMQP conventions | **order.created.v1** |
| **__ContentTypeId__**, **__KeyTypeId__** | Element type hints for collections/maps | Alias or class name |
| **schemaVersion** | Business contract for validation/evolution | **1**, **2** |

### 6.1. RabbitMQ does not generate Java type headers automatically

The **__TypeId__** header is typically produced by a **Spring JSON converter on the publisher side**. If the producer is Go, Node.js, Python, or another non-Spring system, the message may contain only JSON and **no __TypeId__**.

In that case, receiveAndConvert() without an explicit target DTO may convert to a **Map** or struggle to pick a class. Solutions:

1. Configure **defaultType** if the queue only receives one explicit contract.
2. Use the overload with **ParameterizedTypeReference** when supported by the converter.
3. Receive the raw **Message** and parse using a shared schema registry/serializer.
4. Use an **alias mapping** agreed upon by both sides instead of depending on producer class names.

### 6.2. Aliases are more stable than Java package names

If a producer sends **__TypeId__=com.producer.internal.OrderCreatedEvent**, the consumer might not have that exact class. An alias **order.created.v1** can be mapped to each service's internal DTO, even across different packages.

**DefaultClassMapper** provides **setIdClassMapping**, **setDefaultType**, and **setTrustedPackages**. Java type headers belong to the conversion layer and should not be confused with **eventType** and **schemaVersion** in the business contract.

### 6.3. Trusted packages and data from publishers

**Type headers are sender-controlled data.** With JSON class mapping, allow only expected packages; never fix errors by opening **trustedPackages("*")** in environments where message sources are not strictly controlled.

A package allowlist is **not** sender authentication. You must still enforce publish permissions on vhosts/exchanges, use TLS where appropriate, limit message sizes, and validate DTOs before writing to a DB or calling external APIs.

### 6.4. Why can @RabbitListener work while receiveAndConvert does not?

~~~java
@RabbitListener(queues = "orders.created.receive")
public void onEvent(OrderCreatedEvent event) {
    // Spring can infer the type from this method signature.
}
~~~

With a listener method, Spring can **infer the target type OrderCreatedEvent from the method parameter**, depending on the converter and TypePrecedence configuration. Meanwhile, **receiveAndConvert("orders.created.receive")** has no method argument to infer from; it relies primarily on the converter, type headers, defaultType, or a caller-provided type.

So do not diagnose "the converter is broken" just because one approach receives a DTO and the other returns a Map/byte[]: **the target type selection context is different**.

## 7. Conversion Errors and ACK Timing: Risk of Message Loss

During receiveAndConvert, you may encounter:

- Malformed JSON syntax.
- **contentType** mismatching the body or an unsuitable converter.
- Type header pointing to a disallowed alias/class or one missing from the classpath.
- DTO missing a constructor/creator or having required fields in the wrong format.
- JSON parses cleanly, but violates business rules.

### 7.1. Distinguishing error categories

| Situation | Outcome | Should you immediately retry the same message? |
| --- | --- | --- |
| Queue empty during wait window | **null** | Not an error; continue the polling cycle |
| Broker temporarily disconnected | **AmqpException** or connection error | Retry connection with backoff and limits |
| Malformed JSON body, converter errors | **MessageConversionException** or corresponding conversion error | Do not retry the same payload infinitely |
| Deserialized into unexpected type | May be Map/byte[] or cast error | Fix converter/contract; do not treat as network error |
| Valid DTO but DB temporarily offline | Business/infrastructure error | Needs controlled retry **while preserving the message** |
| Publisher sends duplicate event | Two valid messages with the same eventId | Idempotent consumer; do not rely on redelivered |

### 7.2. Why try/catch inside pollOnce is not enough

On the standard non-transactional receive path, **RabbitTemplate may ACK/remove the message from the queue during the receive step, before application code completes conversion and business processing**. If the converter or handler throws an exception, a retry loop that merely calls receiveAndConvert again **does not guarantee retrieving the failed message again**.

~~~text
T0  RabbitTemplate receives message M from queue
T1  Message M is acknowledged/removed from queue per template mechanism
T2  MessageConverter attempts to parse M's body
T3  JSON / type mapping error
T4  Application catches exception
T5  Next poll: no guarantee M is still on the queue
~~~

**Do not confuse receiving a message with succeeding in business processing.** For a reliable system, design **acknowledgement tied to processing outcome** or durable error-handling channels.

### 7.3. Three options for critical workloads

1. **Prefer @RabbitListener** with an appropriate acknowledge mode. The container can ACK after the handler succeeds, or NACK/reject via error handlers and retry/DLQ policies.
2. **Use properly managed transactions/channels** for polling when AMQP-scoped rollback is required, clearly understanding limitations with database transactions and performance. Do not assume **channelTransacted=true** provides an atomic distributed transaction with the DB.
3. **Build low-level consumption with manual ACK** if step-by-step direct control is mandatory. You must ACK/NACK on the exact channel and deliveryTag, and handle connection-drop lifecycles, prefetch, and exceptions. This is usually more complex than a listener container.

**Do not just combine receiveAndConvert + catch exception + RabbitTemplate retry and claim at-least-once processing.** Template retry mainly handles infrastructure operation failures; it cannot recover a message that was already ACKed and removed from the queue.

### 7.4. Poison message errors

A message containing **schemaVersion=999** when the consumer only understands versions 1 and 2 is a **non-recoverable** error. Repeatedly requeuing it can create a hot loop.

Recommended design:

- Classify **permanent** errors (schema, JSON, permissions) vs. **transient** errors (temporary DB/API failures).
- Retry transient errors with **bounded attempts**, backoff, and metrics.
- For permanent errors, record metadata and route the message to a **dead-letter queue** or managed error queue.
- Do not log sensitive payloads; keep **eventId**, **correlationId**, routing key, and error reason for investigation.

Conversion errors occurring **before the @RabbitListener method is invoked** must also be handled at the **container/error handler** layer, rather than expecting a try/catch inside the listener to catch everything.

## 8. Polling or @RabbitListener?

| Factor | **RabbitTemplate.receiveAndConvert()** | **@RabbitListener** |
| --- | --- | --- |
| Execution style | Application **actively calls**, typically one at a time | Container registers a consumer and invokes the method on arrival |
| Retrieval mechanism | Polling/receive, with configurable timeout | Push delivery via broker consumer callback |
| Concurrency | Managed by your own code/scheduler | Container manages concurrent consumers |
| Conversion | RabbitTemplate's MessageConverter | Listener container/adapter converter and type inference |
| Target type | Type header/defaultType/type hint; otherwise may be Object | Can be inferred from listener method parameters |
| ACK/business errors | Requires special care around when ACK happens and post-receive code | Built-in AcknowledgeMode, error handler, reject/requeue, retry interceptor |
| Retry/DLQ | Must be explicitly designed to avoid losing fetched messages | Easily integrates container retry/recoverer/DLX |
| Use case | Internal tools, controlled batch operations, paced polling, or demos | Continuous workers, business workloads requiring reliability |

**Recommendation:** use **@RabbitListener** for a production consumer processing a queue continuously that needs ACK management, retries, backpressure, concurrency, and graceful shutdown. Use **receiveAndConvert()** when the application genuinely wants to pull a message on demand, understands ACK limitations, and has an appropriate error-handling plan.

### Code comparison

~~~java
// Polling: the application decides when to fetch a message.
Object value = rabbitTemplate.receiveAndConvert("orders.created.receive");
if (value != null) {
    // Hand off to processing workflow and coordinate subsequent polling.
}
~~~

~~~java
// Listener: the container receives and invokes the method when a message arrives.
@RabbitListener(
        queues = "orders.created.receive",
        containerFactory = "orderListenerFactory")
public void onOrderCreated(OrderCreatedEvent event) {
    // Process business logic; throw an exception on failure.
}
~~~

The listener example assumes **orderListenerFactory** is configured with a JSON converter and appropriate ACK policy. **Do not run a polling consumer and @RabbitListener on the same queue expecting both to receive every event**: they are competing consumers; each message is normally delivered to only one of them.

### 8.1. When both polling and listener exist concurrently

~~~mermaid
flowchart TB
    Q[("orders.created.receive")] --> P["Polling RabbitTemplate"]
    Q --> L["@RabbitListener container"]
    P --> A["Takes some messages"]
    L --> B["Receives the other messages"]
~~~

Adding more consumers does not turn a queue into a broadcast stream. If each service must receive a **copy** of an event, create **a separate queue per group** with corresponding bindings to the exchange.

## 9. Designing Idempotent Processing After Conversion

Suppose event **OrderCreated(eventId=evt-101)** is published twice because the publisher lost a confirm and retried. Either a polling consumer or a listener may see two independent copies, even when **redelivered=false**.

A simple deduplication table (PostgreSQL):

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Illustrative business handler:

~~~java
@Transactional
public void saveOrderProjection(OrderCreatedEvent event) {
    int inserted = jdbcTemplate.update(
        """
        INSERT INTO processed_events (consumer_name, event_id)
        VALUES (?, ?)
        ON CONFLICT DO NOTHING
        """,
        "order-projection", event.eventId());

    if (inserted == 0) {
        return; // This event was already processed in this consumer group.
    }

    orderProjectionRepository.insertFromEvent(event);
}
~~~

Here **jdbcTemplate** and **orderProjectionRepository** are application-defined components. **Inserting into processed_events and updating the projection must happen in the same DB transaction** so you never record an event as processed while the business side-effect fails.

For side-effects outside the DB such as sending emails or calling a payment gateway, that transaction does not automatically span external systems; consider a **notification outbox, idempotency keys, reconciliation**, and step-by-step tracking.

**Idempotency prevents duplicate effects**, but **does not recover a message lost after being ACKed due to a conversion error**. You still need proper ACK/retry/DLQ policies.

## 10. Observability: Distinguishing Empty Polls from Failures

Because receiveAndConvert is often invoked on a polling schedule, track these metrics:

| Metric | What It Tracks | Meaning |
| --- | --- | --- |
| **poll_attempt_total** | Number of queue read attempts | Shows polling cadence |
| **poll_empty_total** | Number of null results | Can be normal when the queue is quiet |
| **receive_error_total** | Network, channel, or broker errors | Surfaces infrastructure issues |
| **conversion_error_total** | Invalid JSON or type mapping | Detects poison messages and schema issues |
| **business_error_total** | Business logic/DB failures | Must not be lumped into conversion errors |
| **poll_duration_seconds** | Wait time per receive call | Monitors timeouts and held threads |
| **queue_ready / unacked** | Backlog and in-flight messages | Checks consumption capacity |
| **duplicate_event_total** | EventIds skipped as already processed | Measures publisher retries/redeliveries |
| **DLQ/error_queue_count** | Unhandled failed messages | Supports operations and controlled replay |

**An empty queue is not an incident** when polling periodically under sparse traffic. Conversely, if the queue has a backlog while poll_empty_total keeps rising, check **correct queue/vhost**, whether another consumer is taking messages, unacked message states, and access permissions.

Useful logs should include **queueName**, **eventId**, **schemaVersion**, **contentType**, converter type, processing duration, and correlationId when present. Do not log the full body if it contains sensitive user data.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling receiveAndConvert to "peek" at a production queue | Messages may be consumed | Use a test environment, mirror/audit queue, or proper admin tools |
| Assuming **null** means broker failure | False alerts, excessive retries | Distinguish empty polling from exceptions |
| Casting directly to **(OrderCreatedEvent)** while using SimpleMessageConverter | **ClassCastException** | Use a JSON converter or check type first |
| Setting **contentType=application/json** and expecting a DTO to appear | Still gets byte[] with a non-JSON converter | Configure a JSON converter on the consumer side |
| Producer and consumer using mismatched type mappers | Unresolved alias, Map, or conversion exception | Align aliases, schemaVersion, and trusted packages |
| Using **trustedPackages("*")** to fix errors | Unnecessarily widens type resolution | Use an allowlist and explicit contracts |
| Forgetting that receiveAndConvert consumes messages | Message loss if validation/DB fails after receive | Prefer a listener with ACK/error policy or transactional/manual ack design |
| Polling and running @RabbitListener on the same queue | Consumers split messages unpredictably | Pick one consumption model or separate queues |
| Polling continuously when the queue is empty | Wastes CPU, connections/channels, loads broker | Finite timeout, backoff, scheduler |
| Retrying exceptions without checking ACK | No guarantee of retrieving the original message | Design receive and acknowledgement lifecycle properly |
| Assuming redelivered=false means the first occurrence of an event | Misses duplicates from publisher retries | Deduplicate by eventId |
| Not measuring conversion errors | Poison messages silently drop data | Metrics, alerts, and error queue/DLQ |

## 12. Hands-On Exercises

### Exercise 1 — Receiving String and body bytes

Declare **orders.events** and queue **orders.created.receive** per Section 4. Send a String message using **convertAndSend** with SimpleMessageConverter and read it with **receiveAndConvert**. Print the actual runtime class of the object. Next, send a raw JSON message with contentType **application/json** and receive it with SimpleMessageConverter; explain why the result can be byte[].

### Exercise 2 — Timeout and null

Call **receiveAndConvert(queue, 0)** on an empty queue and measure return duration; then call **receiveAndConvert(queue, 2000)**. Compare wait times. Send a message while waiting and observe the result. Try a nonexistent queue name to distinguish **null** from an exception.

### Exercise 3 — JSON DTO and type alias

Configure Jackson2JsonMessageConverter with DefaultClassMapper as in Section 4. Send **OrderCreatedEvent**, receive it with receiveAndConvert, and verify the actual class and fields. Observe **__TypeId__=order.created.v1** by reading the raw Message in a separate send on a test queue.

### Exercise 4 — Generic types

Send a JSON array containing two order events, test **receiveAndConvert(queue)**, and compare with the **ParameterizedTypeReference&lt;List&lt;OrderCreatedEvent&gt;&gt;** overload. Document the converter capabilities required and why one event per message is usually easier to retry independently than a list.

### Exercise 5 — Conversion error and message loss

On a test queue, send malformed JSON. Call receiveAndConvert with a JSON converter and record the exception. Check whether the message remains in the queue after the error, comparing against ACK/transaction configuration. **Do not run this experiment on a real data queue.** Propose protection using a listener error handler and DLQ.

### Exercise 6 — Polling vs. listener

Create two consumers reading the same queue: one polling, one using @RabbitListener. Publish 20 events and record which consumer receives each event. Explain why the total events are distributed across both consumers rather than each receiving all 20 copies.

### Exercise 7 — Preventing duplicate processing

Publish the same **eventId** twice across separate producer attempts; have the consumer record processed_events and the projection in a single DB transaction. Verify only one business state change occurs. Explain why this mechanism does not replace retry/DLQ on conversion errors.

### Self-Check Questions

1. At which step does **receive()** differ from **receiveAndConvert()**?
2. Why does **receiveAndConvert()** not accept an exchange/routing key?
3. When do you get **null**, and when do you get **AmqpException**?
4. Does SimpleMessageConverter automatically turn **application/json** into a DTO?
5. Why can **@RabbitListener(OrderCreatedEvent event)** convert without a type header, whereas receiveAndConvert without a type hint returns a Map?
6. When should you use **ParameterizedTypeReference**? What capability must the converter have?
7. Why is a JSON error in polling not automatically retried like an exception from an @RabbitListener method?
8. If a producer sends two copies with the same eventId and redelivered=false, how does the consumer deduplicate?
9. If you must guarantee DB processing finishes before ACK, would you choose simple polling or a listener with an appropriate acknowledgement mechanism?

## 13. Official References

- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): RabbitTemplate.receive/receiveAndConvert, timeouts, polling, and listeners.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): SimpleMessageConverter, JSON converters, contentType, and type mapping.
- [Spring AMQP — Annotated Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): @RabbitListener, conversion, and method arguments.
- [Spring AMQP API — RabbitTemplate](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): receiveAndConvert overloads, receiveTimeout, and MessageConverter.
- [Spring AMQP API — MessageConverter](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/support/converter/MessageConverter.html): toMessage and fromMessage.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK, redelivery, and publisher confirms.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): competing consumers, queue properties, and consumption characteristics.

---

**Key Takeaway:** **RabbitTemplate.receiveAndConvert() polls a message from a queue and converts its body into a Java object via MessageConverter**. When the queue is empty, it can return **null**; the resulting data type depends on **contentType, encoding, converter, type headers, and type hints**. **SimpleMessageConverter does not automatically turn JSON into a DTO**; typed JSON requires an appropriate converter. **Polling is not a peek**, and conversion/DB errors after fetching a message can cause data loss if ACKs are not designed properly. For critical workloads, prefer **@RabbitListener with explicit acknowledgement, retry/DLQ, and idempotency**.
