# ParameterizedTypeReference and Generic Payloads

## 1. The Problem: Valid JSON, Yet Elements Become LinkedHashMap

In a **Spring AMQP** system connected to RabbitMQ, producers typically call `RabbitTemplate.convertAndSend(...)` to convert a Java object into a message routed through an exchange, binding, and queue; consumers use `@RabbitListener` or `RabbitTemplate.receiveAndConvert(...)` to read and convert bytes back into objects. For simple payloads like `OrderCreated`, a standard JSON message converter is usually sufficient.

Difficulty arises when payloads carry **generic types**, such as:

~~~java
List<OrderCreated>
EventEnvelope<List<OrderCreated>>
Map<String, List<OrderCreated>>
PageResult<EventEnvelope<OrderCreated>>
~~~

A JSON array does not carry each element's Java class name. Asking the converter to decode only into `List.class` or `EventEnvelope.class` can yield `List<LinkedHashMap>` instead of `List<OrderCreated>`. The code appears to run at first, then fails when accessing elements:

~~~java
// Easy mistake: passing only the raw class.
EventEnvelope raw = (EventEnvelope) rabbitTemplate.receiveAndConvert("orders.poll.q");
Object first = ((List<?>) raw.data()).get(0);
// first may be a LinkedHashMap, not OrderCreated.
~~~

Spring Framework's **`ParameterizedTypeReference<T>`** lets you declare the **complete** target type, including nested generics. Paired with a `SmartMessageConverter` supporting type-hint conversion (such as Spring AMQP's Jackson JSON converter), the converter knows to build `EventEnvelope<List<OrderCreated>>`.

The goals of this **Data Conversion** lesson are to:

1. Understand why Java type erasure strips `List<OrderCreated>` at runtime.
2. Distinguish `Class<T>` from `ParameterizedTypeReference<T>` and understand the role of `SmartMessageConverter`.
3. Read generic payloads via `RabbitTemplate.receiveAndConvert(...)` and generic responses via `convertSendAndReceiveAsType(...)`.
4. Handle generic payloads in `@RabbitListener` via inferred parameter types.
5. Diagnose JSON conversion errors while preserving retries, dead-lettering, delivery confirmations, and business idempotency.

## 2. Conversion Mechanics in Spring AMQP

An AMQP message consists of **body bytes** and **message properties/headers**. On send, the converter encodes the object to bytes and can set `contentType=application/json` and type metadata. On receive, the converter uses the bytes together with target type information to construct Java objects.

~~~mermaid
flowchart LR
    A["Producer<br/>EventEnvelope&lt;List&lt;OrderCreated&gt;&gt;"]
    B["JSON MessageConverter"]
    M["AMQP message<br/>body bytes + properties"]
    Q["RabbitMQ<br/>exchange → queue"]
    C["SmartMessageConverter"]
    D["Consumer<br/>EventEnvelope&lt;List&lt;OrderCreated&gt;&gt;"]
    T["ParameterizedTypeReference<br/>or inferred listener type"]
    A --> B --> M --> Q --> C --> D
    T --> C
~~~

| Component | Responsibility |
| --- | --- |
| `Message` | Spring's AMQP message representation: `byte[] body` and `MessageProperties`. |
| `MessageConverter` | Converts objects to `Message` and back; not every converter understands generic type hints. |
| `SmartMessageConverter` | Extends conversion with a **conversion hint**; APIs accepting `ParameterizedTypeReference` require a converter of this type. |
| `Jackson2JsonMessageConverter` | Spring AMQP 3.x JSON converter backed by Jackson 2; implements `SmartMessageConverter`. |
| `JacksonJsonMessageConverter` | Spring AMQP 4.x JSON converter backed by Jackson 3; replaces deprecated Jackson 2 APIs. |
| `ParameterizedTypeReference<T>` | **Java caller-side type token** capturing full generic info for `T`. Does not serialize itself or alter routing. |
| `@RabbitListener` | Can supply the target type inferred from the method parameter to the JSON converter, without manually building a `ParameterizedTypeReference`. |

**Version scope:** the main Java examples below use **Spring Boot 3.x / Spring AMQP 3.x / RabbitMQ AMQP 0-9-1** with `Jackson2JsonMessageConverter`. For **Spring AMQP 4.x**, use `JacksonJsonMessageConverter` backed by Jackson 3 and the starter matching your project version; the type-token concepts and `RabbitTemplate` overloads still apply. Never mix Jackson 2 and Jackson 3 packages arbitrarily in the same example.

## 3. Why Can't Class<T> Express Nested Generics?

### 3.1. Java Type Erasure

In Java, generics primarily enforce compile-time type checking. At runtime, holding only a `Class<?>` leaves type argument details erased:

~~~java
Class<?> a = List.class;
Class<?> b = EventEnvelope.class;

// Cannot write:
// List<OrderCreated>.class
// EventEnvelope<List<OrderCreated>>.class
~~~

`List.class` does not say whether elements are `OrderCreated` or `PaymentCreated`. `EventEnvelope.class` likewise does not say whether `data` is `String` or `List<OrderCreated>`.

When Jackson deserializes JSON using a raw type, nested JSON objects inside maps/lists can be represented as `LinkedHashMap` or other generic Java structures. Casting the outer container does not convert the inner elements into DTOs:

~~~java
// Raw type example: no type arguments at deserialization time.
List<?> list = (List<?>) someConvertedObject;
Object element = list.get(0);
// element may be java.util.LinkedHashMap.
~~~

The main hazard is not creating the list, but calling a DTO method such as `((OrderCreated) element).orderId()`, which triggers a `ClassCastException`.

### 3.2. ParameterizedTypeReference Preserves Full Type Information

Spring Framework provides `org.springframework.core.ParameterizedTypeReference`. The standard idiom creates an anonymous subclass:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<List<OrderCreated>> listType =
        new ParameterizedTypeReference<List<OrderCreated>>() {};

ParameterizedTypeReference<EventEnvelope<List<OrderCreated>>> envelopeType =
        new ParameterizedTypeReference<EventEnvelope<List<OrderCreated>>>() {};
~~~

The trailing `{}` creates an **anonymous subclass**, enabling the token instance to retain its generic superclass type via reflection. You cannot replace it with `new ParameterizedTypeReference<...>()` because the class follows the super type token pattern and its constructor is not meant for direct instantiation.

| Deserialization Target | Required Type Token |
| --- | --- |
| Single concrete DTO | Can infer from `OrderCreated.class` or listener parameter. |
| `List<OrderCreated>` | `new ParameterizedTypeReference<List<OrderCreated>>() {}` |
| `Map<String, List<OrderCreated>>` | `new ParameterizedTypeReference<Map<String, List<OrderCreated>>>() {}` |
| `EventEnvelope<List<OrderCreated>>` | `new ParameterizedTypeReference<EventEnvelope<List<OrderCreated>>>() {}` |
| `EventEnvelope<Map<String, List<OrderCreated>>>` | Type token enclosing the entire nested structure. |

Declaring the token merely **describes the desired type**. The converter must actively use that type hint to deserialize; `RabbitTemplate`'s default `SimpleMessageConverter` cannot handle generic JSON payloads this way.

### 3.3. Sample Java DTOs and JSON

Using Java 17+ records:

~~~java
public record OrderCreated(String orderId, long amount) {}

public record EventEnvelope<T>(
        String eventId,
        String schemaVersion,
        T data
) {}
~~~

A producer can send:

~~~java
EventEnvelope<List<OrderCreated>> batch = new EventEnvelope<>(
        "evt-1001",
        "1",
        List.of(
                new OrderCreated("ORD-1001", 250_000L),
                new OrderCreated("ORD-1002", 500_000L)
        )
);
~~~

Corresponding JSON:

~~~json
{
  "eventId": "evt-1001",
  "schemaVersion": "1",
  "data": [
    { "orderId": "ORD-1001", "amount": 250000 },
    { "orderId": "ORD-1002", "amount": 500000 }
  ]
}
~~~

There is no `OrderCreated` class name in the JSON. The converter can only reconstruct this record reliably when it learns the target type from **a caller type hint, an inferred listener type, or trusted type metadata**.

## 4. Configuring a Jackson JSON Converter in Spring AMQP

### 4.1. Dependencies and Broker

For **Spring Boot 3.x**:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-json'
}
~~~

`spring-boot-starter-json` ensures the required Jackson 2 components are on the classpath for the examples; many projects already get them via a web starter. In `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
~~~

These are demo settings for a local RabbitMQ broker. Real deployment environments should use dedicated users/vhosts, credentials, and TLS; by default, the `guest` account is typically restricted to loopback connections.

### 4.2. Defining a Consistent JSON Converter for Sending and Receiving

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonConversionConfiguration {
    @Bean
    Jackson2JsonMessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

In Spring Boot 3.x with auto-configuration, the `MessageConverter` bean can be applied to `RabbitTemplate` and Boot's listener container factory. When an application defines a custom `RabbitTemplate` or container factory, **configure the converter explicitly on those beans** and verify that the producer is not sending JSON while the consumer still uses `SimpleMessageConverter`.

Manual configuration example if not relying on Boot's wiring:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExplicitConverterWiring {

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter converter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(converter);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter converter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        return factory;
    }
}
~~~

This is an **alternative** to auto-wiring; there is no need to add `ExplicitConverterWiring` if Boot auto-configuration already wires the right converter bean. Avoid defining competing `RabbitTemplate` beans or duplicate container factory names in the same application context.

### 4.3. Note for Spring AMQP 4.x

In Spring AMQP 4.x, switch to the Jackson 3–backed converter:

~~~java
// Spring AMQP 4.x: update the import and bean when the project uses Jackson 3.
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

@Bean
JacksonJsonMessageConverter jsonMessageConverter() {
    return new JacksonJsonMessageConverter();
}
~~~

**Use examples from only one compatible version.** `Jackson2JsonMessageConverter`/`AbstractJackson2MessageConverter` from the Jackson 2 branch are deprecated in favor of the Jackson 3 APIs in Spring AMQP 4.x; keep Spring Framework, Boot, and Jackson versions aligned in your build.

## 5. Declaring Queues and Publishing Generic Payloads

To keep each flow distinct, this example uses **two separate queues**:

- `orders.generic.listener.q`: consumed by `@RabbitListener`.
- `orders.generic.poll.q`: has no listener attached, used for testing `RabbitTemplate.receiveAndConvert(...)`.

Both queues receive messages via a **direct exchange** with distinct routing keys. Never share a single queue between polling and a listener when deterministic observation is needed: they will **compete for deliveries**, making results timing-dependent.

### 5.1. Topology

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GenericPayloadTopology {
    public static final String EXCHANGE = "orders.generic.events";
    public static final String LISTENER_QUEUE = "orders.generic.listener.q";
    public static final String POLL_QUEUE = "orders.generic.poll.q";

    @Bean
    DirectExchange genericExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue genericListenerQueue() {
        return QueueBuilder.durable(LISTENER_QUEUE).build();
    }

    @Bean
    Queue genericPollQueue() {
        return QueueBuilder.durable(POLL_QUEUE).build();
    }

    @Bean
    Binding listenerBinding(
            Queue genericListenerQueue, DirectExchange genericExchange) {
        return BindingBuilder.bind(genericListenerQueue)
                .to(genericExchange)
                .with("orders.batch.listener");
    }

    @Bean
    Binding pollBinding(
            Queue genericPollQueue, DirectExchange genericExchange) {
        return BindingBuilder.bind(genericPollQueue)
                .to(genericExchange)
                .with("orders.batch.poll");
    }
}
~~~

`RabbitAdmin` can declare the topology beans once a RabbitMQ connection is established. With a direct exchange, routing key `orders.batch.poll` delivers only to the poll queue without creating extra queues or reaching the listener queue.

### 5.2. Producer Sending Objects with Generic Data

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class GenericBatchPublisher {

    private final RabbitTemplate template;

    public GenericBatchPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishToPollQueue() {
        EventEnvelope<List<OrderCreated>> envelope = new EventEnvelope<>(
                "evt-1001",
                "1",
                List.of(
                        new OrderCreated("ORD-1001", 250_000L),
                        new OrderCreated("ORD-1002", 500_000L)
                )
        );

        template.convertAndSend(
                GenericPayloadTopology.EXCHANGE,
                "orders.batch.poll",
                envelope
        );
    }

    public void publishToListenerQueue() {
        EventEnvelope<List<OrderCreated>> envelope = new EventEnvelope<>(
                "evt-1002",
                "1",
                List.of(new OrderCreated("ORD-1003", 750_000L))
        );

        template.convertAndSend(
                GenericPayloadTopology.EXCHANGE,
                "orders.batch.listener",
                envelope
        );
    }
}
~~~

The Jackson JSON converter encodes the payload to bytes and sets the JSON content type. Calling `convertAndSend(...)` **does not emit a `ParameterizedTypeReference` onto the wire**: the type token is how the reader **specifies the target type**. If producer and consumer have different DTO versions, standardize the JSON schema/contract instead of relying solely on Java class names in headers.

## 6. Using ParameterizedTypeReference with RabbitTemplate.receiveAndConvert

### 6.1. Reading Exact Generic Types

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Service;

@Service
public class GenericBatchPoller {
    private final RabbitTemplate template;

    private static final ParameterizedTypeReference<
            EventEnvelope<List<OrderCreated>>> ENVELOPE_TYPE =
            new ParameterizedTypeReference<
                    EventEnvelope<List<OrderCreated>>>() {};

    public GenericBatchPoller(RabbitTemplate template) {
        this.template = template;
    }

    public EventEnvelope<List<OrderCreated>> receiveOnce() {
        return template.receiveAndConvert(
                GenericPayloadTopology.POLL_QUEUE,
                ENVELOPE_TYPE
        );
    }
}
~~~

How to test:

1. Call `GenericBatchPublisher.publishToPollQueue()`.
2. Call `GenericBatchPoller.receiveOnce()`.
3. If the returned value is non-null, read `result.data().get(0).orderId()`: with the right converter configuration, the element must be an `OrderCreated`.

`receiveAndConvert(...)` can return **`null`** if no message is ready in the queue. It is an **active polling** API, not a continuously running listener. Do not attach an `@RabbitListener` to `orders.generic.poll.q` if the exercise expects polling to receive the published message.

### 6.2. Reading with a Timeout

To wait for a short period instead of returning immediately:

~~~java
EventEnvelope<List<OrderCreated>> result = template.receiveAndConvert(
        GenericPayloadTopology.POLL_QUEUE,
        3_000L, // wait up to 3 seconds
        ENVELOPE_TYPE
);

if (result == null) {
    System.out.println("No matching message within the timeout");
} else {
    for (OrderCreated order : result.data()) {
        System.out.println(order.orderId() + " = " + order.amount());
    }
}
~~~

This snippet assumes **`template` and `ENVELOPE_TYPE` are already declared in the class**. Using `receiveAndConvert` with a type token requires a `SmartMessageConverter` wired onto `RabbitTemplate`; with the default `SimpleMessageConverter`, it cannot decode complex generic JSON into the target DTOs.

### 6.3. Comparing Against Reading Without a Type Hint

~~~java
// When the converter lacks sufficient type metadata,
// raw conversion output may contain LinkedHashMap.
Object raw = template.receiveAndConvert(GenericPayloadTopology.POLL_QUEUE);

// This does NOT guarantee elements are OrderCreated:
@SuppressWarnings("unchecked")
EventEnvelope<List<OrderCreated>> castOnly =
        (EventEnvelope<List<OrderCreated>>) raw;
~~~

The cast only satisfies the compiler; it **does not re-deserialize** elements that already became `Map`s. To see the difference clearly, publish **two equivalent messages**, reading one raw and one with a type reference; each `receiveAndConvert` call consumes one message from the queue.

Operational note: `RabbitTemplate.receiveAndConvert` uses RabbitMQ's polling/`basic-get` mechanism; when you need structured handling of conversion failures, requeues, and business retries/acks, **`@RabbitListener` with an error handler and dead-lettering** is usually a better fit. Never assume a failed poll automatically routes messages to a DLQ.

## 7. Using ParameterizedTypeReference for Generic RPC Responses

`RabbitTemplate.convertSendAndReceiveAsType(...)` supports the **request/reply** pattern: send a request, await a reply, and instruct the converter to build the exact response type. Suppose a client requests a list of orders:

~~~java
public record OrderQuery(String customerId) {}
~~~

The server runs a listener on `orders.generic.rpc.q` returning a generic object:

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersQueryHandler {

    @RabbitListener(queues = "orders.generic.rpc.q")
    public EventEnvelope<List<OrderCreated>> lookup(OrderQuery query) {
        return new EventEnvelope<>(
                "reply-" + query.customerId(),
                "1",
                List.of(
                        new OrderCreated("ORD-9001", 350_000L),
                        new OrderCreated("ORD-9002", 200_000L)
                )
        );
    }
}
~~~

Declare the queue for RPC (place this bean in an appropriate `@Configuration` class):

~~~java
@Bean
Queue genericRpcQueue() {
    return QueueBuilder.durable("orders.generic.rpc.q").build();
}
~~~

For RPC, the example uses the **default exchange `""`** with the queue name as the routing key, so no separate binding bean is needed for the RPC queue. Producer/client:

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Service;

@Service
public class OrdersQueryClient {
    private final RabbitTemplate template;

    private static final ParameterizedTypeReference<
            EventEnvelope<List<OrderCreated>>> RESPONSE_TYPE =
            new ParameterizedTypeReference<
                    EventEnvelope<List<OrderCreated>>>() {};

    public OrdersQueryClient(RabbitTemplate template) {
        this.template = template;
    }

    public EventEnvelope<List<OrderCreated>> find(String customerId) {
        return template.convertSendAndReceiveAsType(
                "",
                "orders.generic.rpc.q",
                new OrderQuery(customerId),
                RESPONSE_TYPE
        );
    }
}
~~~

The RPC server replies to the reply destination managed by Spring/RabbitMQ. `RESPONSE_TYPE` **applies to the response**, not the request type. Both the request handler and reply receiver require converters compatible with these DTOs.

**Cases returning `null`:** no reply arrived within `replyTimeout`, the message was unroutable, or the service returned no response as expected. Distinguish timeouts from valid business responses. Spring's `RabbitTemplate` manages correlation for request/reply; this correlation does not give RPC **exactly-once** semantics.

If a network failure occurs after the server finishes processing but before the client receives the reply, the client may retry and issue a duplicate request. For operations with side effects, use request IDs/idempotency on the server alongside publisher confirms/returns and suitable timeouts.

## 8. Does @RabbitListener Need ParameterizedTypeReference?

**Not necessarily.** A listener is declared as a method with concrete parameter types; Spring AMQP can **infer the target type** from the payload parameter and pass that hint to the Jackson converter. For example, a listener handling `orders.generic.listener.q`:

~~~java
import java.util.List;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class GenericBatchListener {

    @RabbitListener(queues = GenericPayloadTopology.LISTENER_QUEUE)
    public void handle(EventEnvelope<List<OrderCreated>> envelope) {
        for (OrderCreated order : envelope.data()) {
            System.out.println(
                    "Processed " + envelope.eventId()
                            + " / " + order.orderId()
            );
        }
    }
}
~~~

When the converter and listener factory are wired properly, the method signature `EventEnvelope<List<OrderCreated>>` serves as the **inferred target type**, letting the converter instantiate `OrderCreated` inside `List`.

Important caveats:

- Type inference works cleanest with **a single payload parameter** (or one `@Payload` parameter), while framework parameters like raw `Message` follow separate rules.
- Inferred types normally take precedence over producer type headers when the target is concrete or in `java.util`; configuring `TypePrecedence.TYPE_ID` can reverse this precedence.
- When a listener accepts `Object`, `Map<String, Object>`, raw `List`, wildcards, or overly abstract types, element type information may be insufficient.
- Generic methods/DTOs must match the JSON contract: field names, constructors, record component names, enum values, and versioning.
- With multi-method listeners (`@RabbitHandler`), handler dispatch differs from single-method listeners; do not assume every generic signature dispatches unambiguously when type headers are sparse.

When using a listener like this, do not also call `receiveAndConvert(...)` on the same queue. The listener container owns receiving deliveries and settling ACK/NACKs per policy; polling alongside it creates **competing consumers**.

### Listener Returning a Generic Response

In request/reply flows such as `OrdersQueryHandler` in section 7, Spring converts the return value into the reply message. The client still uses `ParameterizedTypeReference` to specify **the expected response type**. The two sides complement each other: **the server uses its method signature**, while **the client supplies a type token** in `convertSendAndReceiveAsType(...)`.

## 9. Message Type Headers and Trustworthiness of Type Metadata

Spring's Jackson converters can attach metadata like `__TypeId__` and related type headers to assist deserialization on the receiving side. Distinguish these:

| Artifact | Who Provides It? | Purpose |
| --- | --- | --- |
| `__TypeId__` (and related type headers) | Converter/producer | Hints Java type or type mapping for the message. |
| `ParameterizedTypeReference<EventEnvelope<List<OrderCreated>>>` | **Reading caller** | Explicitly specifies full target type, including nested generics. |
| Inferred parameter type | `@RabbitListener` method signature | Informs the listener converter of the target type. |
| `contentType=application/json` | Message converter/producer | Indicates JSON body format; says nothing about generic type arguments. |
| `type` (standard AMQP property, if set) | Application producer | Business label; does not replace Java type headers. |

When publishers and consumers are written in different languages, **never rely on Java class names in `__TypeId__`** as an inter-service contract. Standardize JSON schemas, versions, and safe type mappings for easier long-term maintenance.

Likewise, **never blindly trust class names declared by external messages**. Jackson converters provide trusted packages and type mappers; restrict accepted classes when consuming from untrusted sources. Reflectively instantiating classes from uncontrolled type headers creates security and operational risks.

### What If Type Headers Differ from the Listener's Type?

If a service publishes `EventEnvelope<LegacyOrder>` while the listener expects `EventEnvelope<List<OrderCreated>>`, conversion can fail. Setting a type reference cannot "repair" missing JSON fields, incompatible field value types, or breaking schema changes.

In many cases, Spring AMQP favors the listener's inferred type over `__TypeId__` headers. If you need producer type IDs to take precedence, the converter lets you adjust type precedence. Only change that policy after auditing type mappings and sender trustworthiness; the default is usually safer when the consumer owns the contract.

## 10. Diagnosing Common Errors

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| `List<LinkedHashMap>` instead of `List<OrderCreated>` | Converted to raw `List.class` or missing generic info. | Use `ParameterizedTypeReference<List<OrderCreated>>` or a concrete listener parameter. |
| `ClassCastException` accessing elements of `EventEnvelope.data` | Casting raw object afterward without deserializing elements. | Supply the type hint during **conversion**, not via a post-conversion cast. |
| `IllegalStateException` / error requiring `SmartMessageConverter` | Template still uses a converter without conversion-hint support. | Attach an appropriate Jackson JSON converter to `RabbitTemplate`. |
| Listener receives `byte[]` instead of DTO | `contentType` is not JSON or converter does not accept incoming format. | Check producer `contentType`, JSON converter, `assumeSupportedContentType`, and logs. |
| `MessageConversionException` | Malformed JSON, fields mismatch constructor/record, invalid type headers, undeserializable values. | Record message ID and cause; compare schema and converter versions. |
| `receiveAndConvert(...)` returns `null` | Queue has no ready messages or timeout elapsed. | Check queue, routing key, consumer count, ready count, and timeout. |
| RPC returns `null` or times out | Request never reached worker, worker failed, or reply failed to return. | Check reply queue, `replyTimeout`, correlation, publisher returns/confirms, and listener logs. |
| Correct DTO yet duplicate business execution | Message redelivered/retried after failure. | Use stable event IDs and idempotency; type references do not prevent duplicates. |

Never try to solve **schema incompatibility** by increasing retries indefinitely. If a message carries malformed JSON or permanently invalid fields, immediately redelivering the exact same message rarely makes it valid.

## 11. Retries, Dead-Lettering, and Delivery Confirmations on Generic Conversion Errors

Safe generic typing prevents deserialization bugs, yet **does not replace** message reliability layers:

~~~mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate producer
    participant B as RabbitMQ
    participant L as @RabbitListener + JSON converter
    participant DB as Database
    P->>B: Publish JSON + contentType + eventId
    B-->>P: Publisher confirm (if enabled)
    B->>L: Delivery from queue
    alt Valid JSON, matching type
        L->>L: Convert generic payload
        L->>DB: Write business data + processedEventId
        DB-->>L: Commit
        L-->>B: Consumer ACK
    else Invalid JSON/type
        L-->>B: Reject/NACK per error handler
        B->>B: Requeue or DLX/DLQ per config
    end
~~~

### 11.1. Error Classification

- **Permanent serialization/conversion errors:** malformed JSON, schema missing required fields, unsafe type headers. Do not hot-retry; route via error handler and dead-lettering for investigation.
- **Transient business errors:** database timeout, temporary downstream service outage. Apply bounded retries with backoff, then dead-letter when exhausted.
- **Uncertain publish outcome:** producer lost connection before confirm. Does not mean the converter failed or the consumer missed it; reconcile and replay in a controlled manner.
- **Lost consumer ACK:** message may be redelivered after DB commit. Use a fixed event ID, check processed markers inside the transaction, and ACK after completion.

### 11.2. Using Metadata for Observability

When sending `EventEnvelope<List<OrderCreated>>`, log `eventId`, `schemaVersion`, `contentType`, exchange, routing key, and correlation ID. On listener failure, log **the conversion error category** with IDs while avoiding full payloads containing private data.

When listener conversion fails **before the method is invoked**, the exception normally flows through the listener container's error handler. Depending on configuration and exception type, Spring AMQP may reject without requeue or requeue; verify the behavior for your exact version. For rejected messages to land in a DLQ, declare the matching DLX/DLQ topology. A `try/catch` inside `@RabbitListener` cannot catch every conversion exception if conversion fails prior to method invocation.

### 11.3. Transactions and Outbox

A cleanly deserialized message can still fail inside a database transaction. If a producer must commit DB state and publish an event as one atomic business step, consider **transactional outbox**: persist the business record and event record in the same DB transaction, then let a worker publish from the outbox. Keep event IDs stable across publish retries.

RabbitMQ publisher confirms do not turn the DB and RabbitMQ into a single distributed transaction; consumer acknowledgements likewise do not guarantee exactly-once side effects.

## 12. When Should You Use ParameterizedTypeReference?

| Scenario | Manual type reference needed? | Explanation |
| --- | --- | --- |
| `RabbitTemplate.receiveAndConvert` returning `EventEnvelope<List<OrderCreated>>` | **Use it** | Caller must specify the full generic structure when reading. |
| `RabbitTemplate.convertSendAndReceiveAsType` receiving generic RPC reply | **Use it** | Allows deserializing the reply into its full generic type. |
| `@RabbitListener void handle(EventEnvelope<List<OrderCreated>> body)` | **Usually unnecessary** | The listener method provides the inferred type to the JSON converter. |
| Producer calling `convertAndSend` with a generic object | **Not needed just to send** | Jackson serializes the runtime value to JSON; receiver still needs the right contract/type. |
| Consumer receiving `byte[]` and parsing JSON manually | Not used directly with `RabbitTemplate` | Can use Jackson `TypeReference`/`JavaType`, which is a separate API when manually deserializing. |
| Payload is just `String` or a concrete DTO | Usually unnecessary | No nested generics to preserve. |
| Cross-language event streaming | Use contracts/schemas rather than relying only on Java tokens | Java type tokens do not travel over the wire as a universal schema. |

**Specifically:** Spring's `org.springframework.core.ParameterizedTypeReference` and Jackson's `com.fasterxml.jackson.core.type.TypeReference` are **two different APIs**. For `RabbitTemplate` overloads, use **Spring's `ParameterizedTypeReference`**; if invoking `ObjectMapper.readValue` directly, Jackson uses its own type constructs.

## 13. Verifiable Hands-On Exercises

Experiment on a local RabbitMQ broker with the Management UI and a Spring Boot 3.x project configured with a Jackson 2 JSON converter.

1. **Setup:** declare both queues and the exchange from section 5; start the listener from section 8. Confirm both queues exist before publishing.
2. **Send generic envelope:** call `publishToPollQueue()`. Verify the ready message count on `orders.generic.poll.q` increments by 1 before polling.
3. **Read with type token:** call `receiveOnce()`, verify `data().get(0)` is `OrderCreated`, and confirm `orderId()` returns `ORD-1001`.
4. **Try raw conversion:** publish another message and call the overload without a type reference; observe the runtime type of elements. If the converter emits detailed type headers, results may differ; record headers and converter config rather than assuming every raw conversion always produces a map.
5. **Test @RabbitListener:** call `publishToListenerQueue()`; the listener should decode `EventEnvelope<List<OrderCreated>>` without using a type reference directly.
6. **Test RPC:** add `orders.generic.rpc.q`, run `OrdersQueryHandler`, and call `OrdersQueryClient.find("CUST-1001")`. Record behavior both when a reply arrives and when the server does not respond before timeout.
7. **Simulate schema error:** send a JSON payload with `"amount": "not-a-number"` in the test environment; observe conversion failure, requeue/reject, and DLQ behavior per config.
8. **Verify reliability:** resend the same `eventId` and add a deduplication table in the listener; verify business side effects do not repeat across multiple deliveries.

### Observation Log Template

~~~text
Spring Boot / Spring AMQP version:
RabbitMQ version:
JSON converter:
Payload JSON:
contentType:
Type headers (if any):
Receiver target (listener / poll / RPC):
ParameterizedTypeReference used:
Runtime type of data:
Runtime type of List elements:
Conversion exception:
Publisher confirm / returned message:
Consumer ACK / reject / requeue / DLQ:
Idempotency result:
~~~

If you encounter `ClassCastException`, record **the actual runtime type** of the element before casting. If you encounter `MessageConversionException`, record the schema version, content type, converter, and type headers before altering error-handling code.

## 14. Self-Check Questions

**Question 1.** Why is `List<OrderCreated>.class` invalid in Java?

**Answer:** Java has no class literal for parameterized generic types; type arguments are erased at the runtime `Class` level. Use `ParameterizedTypeReference<List<OrderCreated>>` to supply a type token.

**Question 2.** Does casting a `List<LinkedHashMap>` to `List<OrderCreated>` re-deserialize its elements?

**Answer:** No. Casting does not convert individual elements; the converter needs the type hint when reading bytes.

**Question 3.** Why is `ParameterizedTypeReference` still insufficient if `RabbitTemplate` uses `SimpleMessageConverter`?

**Answer:** Overloads taking a type token require a `SmartMessageConverter` capable of using conversion hints. The default `SimpleMessageConverter` does not decode generic JSON with this mechanism.

**Question 4.** Must a listener `handle(EventEnvelope<List<OrderCreated>> data)` manually construct a type reference?

**Answer:** Typically no. Spring AMQP can infer the generic type from the method parameter and pass it to the Jackson converter; exact behavior depends on signature, converter, and listener setup.

**Question 5.** Does the type reference in `convertSendAndReceiveAsType` apply to the request or the reply?

**Answer:** To the **reply** that the client wants to deserialize. Sending the request still uses the configured converter.

**Question 6.** When a JSON message fails conversion before entering the `@RabbitListener` method, will a `try/catch` inside the method handle it?

**Answer:** Not reliably, because the method may never be invoked. Configure and check the converter, listener container error handler, and DLQ.

**Question 7.** Does using a type token guarantee exactly-once processing?

**Answer:** No. Type tokens only help decode payloads. Publisher confirms, consumer acknowledgements, retries/DLQ, idempotency, and transactions must still be designed independently.

## 15. References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SmartMessageConverter`, Jackson JSON converters, and generic conversion with `ParameterizedTypeReference`.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter` for Spring AMQP 3.x projects.
- [Spring AMQP — Annotation-driven Listener Conversion](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): type inference from `@RabbitListener` methods.
- [Spring AMQP — RabbitTemplate API](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `receiveAndConvert(...)` and `convertSendAndReceiveAsType(...)` overloads.
- [Spring Framework — ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html): type token pattern and retaining generic info via reflection.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): distinguishing publish outcomes from consumer deliveries and ACK/NACKs.

**Remember:** `ParameterizedTypeReference<T>` enables **Spring AMQP to accurately deserialize generic structures** like `EventEnvelope<List<OrderCreated>>` when `RabbitTemplate` works with a compatible `SmartMessageConverter`. With `@RabbitListener`, the method parameter type usually provides the same information without manually instantiating a type token. Accurately converted data still belongs inside a RabbitMQ flow with clear routing/bindings, conversion error handling, retries/dead-lettering, publisher confirms, consumer acknowledgements, and idempotency for reliable asynchronous processing.
