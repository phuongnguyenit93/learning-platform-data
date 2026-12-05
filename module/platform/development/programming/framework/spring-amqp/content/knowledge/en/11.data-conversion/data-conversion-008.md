# Inferred Listener Type vs. Producer-Provided Type

When a producer sends JSON over RabbitMQ, **the JSON body does not carry a Java class name**. A producer may attach type headers such as `__TypeId__` to hint which class to use when decoding. On the consumer side, however, Spring AMQP also knows **the parameter type of the `@RabbitListener` method** and can prioritize that type. Consequently, the exact same message with identical headers can be deserialized into different Java objects depending on listener and message converter configuration.

This lesson belongs to the **Data Conversion** chapter of **SPRING_AMQP**. We will examine how types are inferred from listener parameters, how producers attach type metadata, and how the `INFERRED` and `TYPE_ID` modes of the Jackson JSON converter interact. This knowledge is essential when using `RabbitTemplate`, `@RabbitListener`, and exchanges/queues/bindings in multi-service systems: picking the wrong type can prevent message handling, cause continuous retries, or send messages to a dead-letter queue.

After this lesson, you will be able to:

- Distinguish the **JSON body**, **producer-supplied type headers**, and **listener-inferred types**.
- Explain the default behavior of `TypePrecedence.INFERRED` for concrete parameters, abstract/interface types, and cases lacking type information.
- Deliberately switch to `TypePrecedence.TYPE_ID` when the communication contract requires preserving dynamic or polymorphic types.
- Configure `Jackson2JsonMessageConverter` and `DefaultJackson2JavaTypeMapper` in Spring AMQP 3.x applications.
- Use stable type aliases to avoid coupling services via Java package names.
- Analyze conversion failures, security boundaries around type headers, and design integration tests to verify conversion.

> **Version note:** The API examples below use `Jackson2JsonMessageConverter` with Jackson 2 in the **Spring AMQP 3.x / Spring Boot 3.x** line. When using Spring AMQP 4.x and newer Jackson lines, check the corresponding converter/type mapper and migration guide before copying class names verbatim. The principles of type inference and data contracts remain foundational, though detailed APIs can vary by version.

## 1. Three Sources of Type Information to Distinguish

Suppose a producer emits an event:

```json
{
  "orderId": "O-204",
  "amount": 125000
}
```

The message might carry these properties and headers:

```text
contentType: application/json
headers:
  __TypeId__: com.producer.events.OrderCreated
body:
  {"orderId":"O-204","amount":125000}
```

On the receiving side, the consumer defines a listener:

```java
@RabbitListener(queues = "orders.created.q")
public void handle(ReceivedOrderCreated event) {
    // ReceivedOrderCreated is a DTO type belonging to the consumer application.
}
```

There are **three sources of type information** here:

| Source | Where Is It Produced? | Meaning |
| --- | --- | --- |
| **JSON body** | Producer serializes data. | Holds fields and values; does not necessarily contain any Java class name. |
| **Type metadata** (`__TypeId__`, etc.) | Producer/converter or upstream system attaches to AMQP headers. | Hints at the type used on the sending side or a contract type alias. |
| **Inferred argument type** | Receiving `@RabbitListener` adapter inspects method signature. | The Java type that the listener method expects to receive. |

`__TypeId__` is a **Spring AMQP JSON type mapper** header convention, **not** a mandatory AMQP 0-9-1 protocol property. A producer written in Python, Node.js, or another library may send JSON without this header, or follow an entirely different metadata convention.

```mermaid
flowchart TD
    P[Producer: Java object] --> S[Jackson JSON converter]
    S --> M["AMQP message<br/>JSON body + optional __TypeId__"]
    M --> X[Exchange + binding + queue]
    X --> L[Spring AMQP listener adapter]
    L --> A["Analyze @RabbitListener parameter<br/>→ inferredArgumentType"]
    A --> C{Which type does JSON converter choose?}
    M -.Type headers.-> C
    C --> O[Java payload object]
    O --> H[Listener method]
```

This is **the payload conversion process**. It is distinct from routing (exchanges, bindings, routing keys) and does not dictate whether a message is persistent, ACKed, or retried. Nonetheless, conversion failures can happen **before the listener method is invoked**, directly affecting ACK/reject and dead-letter behavior.

## 2. Default `INFERRED`: Prioritizing the Listener Parameter Type

When `Jackson2JsonMessageConverter` is paired with a listener adapter supporting type inference, the typical default mode is `TypePrecedence.INFERRED`.

Example with two independent services:

**Producer** defines record:

```java
package com.producer.events;

import java.math.BigDecimal;

public record OrderCreated(
        String orderId,
        BigDecimal amount) {}
```

Producer sends the object via `RabbitTemplate` with a JSON converter:

```java
var event = new OrderCreated(
        "O-204", new BigDecimal("125000"));

rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", event);
```

With the default type mapper, the JSON converter can populate `__TypeId__` with **the producer's class name**, such as `com.producer.events.OrderCreated`. The consumer does not need that exact class on its classpath as long as it has its own DTO and the adapter supplies an inferred type.

**Consumer** defines record:

```java
package com.consumer.contracts;

import java.math.BigDecimal;

public record ReceivedOrderCreated(
        String orderId,
        BigDecimal amount) {}
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedListener {

    @RabbitListener(queues = "orders.created.q")
    public void handle(ReceivedOrderCreated event) {
        System.out.println(
                event.orderId() + " = " + event.amount());
    }
}
```

When the adapter infers that **`ReceivedOrderCreated` is a concrete type**, the default converter can use that type directly to deserialize the body. The `__TypeId__=com.producer.events.OrderCreated` header **is not necessarily used**.

Expected result:

```text
Producer Java type: com.producer.events.OrderCreated
Header __TypeId__: com.producer.events.OrderCreated
Consumer listener argument: com.consumer.contracts.ReceivedOrderCreated
Selected target with INFERRED: ReceivedOrderCreated
Method argument: ReceivedOrderCreated("O-204", 125000)
```

Key requirements: the JSON structure must be deserializable into the consumer's DTO, the converter must be wired onto the listener container, and the method signature must allow the adapter to determine the payload type. Java class names across the two services **do not have to match** when inferred typing applies.

### 2.1. Why Is This Helpful for Microservices?

It allows each service to own DTOs tailored to its domain:

- Producer uses `com.sales.events.OrderCreated`.
- Billing consumes the same JSON into `com.billing.contracts.InvoiceOrder`.
- Analytics consumes it into `com.analytics.dto.OrderSnapshot`.

Three services can share **one unified JSON contract** without sharing the producer's exact Java classes or packages. This is usually the best default for listeners with a clear single responsibility and payload type, provided message schemas are properly managed and tested.

**Do not treat inference as automatic schema compatibility:** if the producer changes `amount` from a number to an object or drops a required field, conversion can still fail. JSON versioning and backward/forward compatibility are needed independently of using `INFERRED`.

### 2.2. When Does Inferred Typing Not Apply This Way?

For Spring AMQP 3.x JSON converters, the default rule generally favors the inferred type when it is a **suitable concrete type** providing enough information for Jackson to instantiate it. For abstract/interface types or certain `java.util` containers, the converter may fall back to producer type metadata.

| Listener Signature | Inferred Type Capability | Notes |
| --- | --- | --- |
| `handle(ReceivedOrderCreated event)` | Clear: concrete DTO. | Usually prioritizes the listener's DTO type. |
| `handle(String value)` | Clear: `String`. | JSON/converter must match payload expectations; do not force arbitrary JSON objects into strings. |
| `handle(OrderEvent event)` where `OrderEvent` is an interface | No concrete class to instantiate directly. | May require type headers, aliases, or Jackson polymorphic config. |
| `handle(AbstractOrderEvent event)` | Abstract classes cannot be instantiated directly. | Type metadata or a custom deserializer may be needed. |
| `handle(Object event)` | No concrete business DTO. | Converter must rely on headers/external contracts or fallback; never assume you will automatically get a subtype. |
| `handle(List<OrderLine> items)` | Carries generic info from the method. | Whether inferred generics apply depends on converter/version; test with real runs. |
| Method with ambiguous multiple payload parameters | Adapter may fail to identify a single payload type. | Distinguish `@Header`, `Message`, `Channel`, and `@Payload`. |

Normally, keep listener methods with **one clear payload parameter** and use `@Header` for separate metadata. If a class-level `@RabbitListener` has multiple `@RabbitHandler` methods, handler dispatch also depends on the **post-conversion payload type**, so you cannot assume type inference just by looking at one method.

## 3. Switching to `TYPE_ID`: Prioritizing Producer Type Metadata

Some systems need the consumer to preserve the **dynamic runtime type** supplied by the publisher, such as receiving subclasses of a shared base type or dispatching multiple event types on one queue. In those cases, you can configure `TypePrecedence.TYPE_ID` on the JSON type mapper.

### 3.1. Example Problem with a Concrete Base Class

Suppose the consumer accepts a base class:

```java
public class OrderEvent {
    private String eventId;

    public String getEventId() { return eventId; }
    public void setEventId(String eventId) {
        this.eventId = eventId;
    }
}
```

And the producer sends a subtype:

```java
public class OrderCreatedEvent extends OrderEvent {
    private String orderId;

    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
}
```

Listener:

```java
@RabbitListener(queues = "orders.events.q")
public void consume(OrderEvent event) {
    // Want to check event instanceof OrderCreatedEvent.
}
```

Because `OrderEvent` is **not abstract**, `INFERRED` may choose `OrderEvent` regardless of headers stating the payload is `OrderCreatedEvent`. Depending on Jackson settings, subclass-only fields may be ignored or trigger unknown-property errors, and the listener will not receive the actual subtype. To instantiate `OrderCreatedEvent`, select `TYPE_ID` and ensure the type header resolves to a trusted consumer subtype.

### 3.2. Configuring `DefaultJackson2JavaTypeMapper`

Example for Spring AMQP 3.x:

```java
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AmqpJsonTypeConfig {

    @Bean
    Jackson2JsonMessageConverter amqpJsonConverter() {
        var converter = new Jackson2JsonMessageConverter();
        var typeMapper = new DefaultJackson2JavaTypeMapper();
        typeMapper.setTrustedPackages("com.example.contracts");
        typeMapper.setTypePrecedence(
                Jackson2JavaTypeMapper.TypePrecedence.TYPE_ID);
        converter.setJavaTypeMapper(typeMapper);
        return converter;
    }
}
```

Meaning:

- `TYPE_ID` prioritizes type information in AMQP headers when valid headers are present.
- `setTrustedPackages(...)` restricts which packages the mapper may resolve from incoming class-name headers. Replace with your **actual contract packages** and verify any required nested type dependencies.
- When a producer sends a **fully qualified class name** as the type ID, the consumer must possess **that class or a compatible mapping**; if the class is missing or untrusted, conversion can fail.

> A custom converter bean is typically picked up by Spring Boot when auto-configuring `RabbitTemplate` and the default listener factory, though this depends on setup and version. If your application builds a custom `RabbitListenerContainerFactory` or `RabbitTemplate`, **wire the intended converter explicitly** in each place and verify with an integration test. Do not assume simply declaring a bean switches all custom listeners.

### 3.3. A Type-Decision Summary Table

| Scenario | With `INFERRED` | With `TYPE_ID` |
| --- | --- | --- |
| Listener `consume(OrderEvent event)`, where `OrderEvent` is concrete | Typically uses `OrderEvent`. | Uses subtype from type header if resolvable. |
| Listener `consume(AbstractOrderEvent event)` | May consult type metadata since abstract class cannot be instantiated. | Prioritizes type header. |
| Producer sends class name absent on consumer | Concrete listener can still deserialize via inferred type. | May fail on class mapping or trusted packages. |
| Message lacks type headers | Inferred concrete DTO handles it smoothly. | Must have valid fallback/mapper; cannot guarantee picking the right subtype. |
| Producer sends wrong or spoofed header | May be ignored if inferred type is concrete enough. | Higher risk of wrong-type conversion and security exposure; requires trust and schema validation. |

**`TYPE_ID` is a consumer decision** about metadata precedence, not a required property on every queue. Given the same producer and JSON body, two consumers can choose different strategies depending on the contracts they support.

## 4. Type Aliases: Decoupling Message Contracts from Java Class Names

Sending `__TypeId__=com.producer.events.OrderCreated` couples consumers to a producer package name whenever `TYPE_ID` is used. In microservices, Java packages are implementation details; a producer can refactor packages without changing the JSON contract.

One way to reduce coupling is using a stable **type alias**, for example:

```text
__TypeId__: order.created.v1
contentType: application/json
body:
  {"orderId":"O-204","amount":125000}
```

Here `order.created.v1` is a contract-level message type code, not a Java class. Each service maps this alias to **its own DTO**.

### 4.1. Producer Maps the Alias to Its Serialization Class

Assume `com.producer.events.OrderCreated` from the previous example belongs to the producer project. A dedicated configuration inside the **producer project**:

```java
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.producer.events.OrderCreated;

@Configuration
class ProducerMessageConfig {
    @Bean
    Jackson2JsonMessageConverter producerJsonConverter() {
        var mapper = new DefaultJackson2JavaTypeMapper();
        mapper.setIdClassMapping(
                Map.of("order.created.v1", OrderCreated.class));

        var converter = new Jackson2JsonMessageConverter();
        converter.setJavaTypeMapper(mapper);
        return converter;
    }
}
```

When the template uses this converter and publishes an `OrderCreated`, the mapper writes alias `order.created.v1` into `__TypeId__` instead of the full class name. This requires the mapping to be attached to the converter used by **the exact `RabbitTemplate` doing the publishing**.

### 4.2. Consumer Maps the Same Alias to Its Own DTO

In the **consumer project**, the alias can point to `com.consumer.contracts.ReceivedOrderCreated`:

```java
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import com.consumer.contracts.ReceivedOrderCreated;

@Configuration
class ConsumerMessageConfig {
    @Bean
    Jackson2JsonMessageConverter consumerJsonConverter() {
        var mapper = new DefaultJackson2JavaTypeMapper();
        mapper.setTrustedPackages("com.consumer.contracts");
        mapper.setIdClassMapping(Map.of(
                "order.created.v1", ReceivedOrderCreated.class));
        mapper.setTypePrecedence(
                Jackson2JavaTypeMapper.TypePrecedence.TYPE_ID);

        var converter = new Jackson2JsonMessageConverter();
        converter.setJavaTypeMapper(mapper);
        return converter;
    }
}
```

These are **two configurations in two independent applications**, not two converter beans required together in one Spring context. When deploying, verify which bean gets injected into `RabbitTemplate` and the listener container. Configuring an alias on only the producer or consumer **is not enough** if the other side fails to emit or recognize that alias.

**Benefits of aliases:**

- Producers can refactor Java packages while keeping `order.created.v1`.
- Consumers can name DTOs differently without importing producer classes.
- Breaking schema changes can introduce a new alias such as `order.created.v2`.
- The list of supported aliases can be explicitly governed and reviewed in code reviews.

**Limitations:** Aliases only select **the Java type**. They do not guarantee JSON schema compatibility, prevent alias collisions across domains, or replace validation. Always test real payloads on both sides.

### 4.3. When Are Type Aliases Unnecessary?

If each queue receives **only one specific payload type** and listeners have signatures like `handle(ReceivedOrderCreated event)`, `INFERRED` is usually simpler. The cross-service contract can look like:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "eventId": "evt-204",
  "data": {
    "orderId": "O-204",
    "amount": 125000
  }
}
```

The consumer reads the contract **envelope/schema** and maps `data` into a known DTO. `eventType` and `schemaVersion` are **application business or protocol fields**, not necessarily identical to Spring-specific `__TypeId__`. This approach spares non-Java producers from needing to understand Spring AMQP class mapping.

## 5. Headers for Generic Types and Collections

When a producer publishes a `List<OrderLine>` or `Map<String, OrderLine>`, knowing only the outer container class such as `ArrayList` or `HashMap` is insufficient to deserialize elements into the right DTOs.

Spring AMQP Jackson type mappers use conventional headers:

| Header | Typical Role |
| --- | --- |
| `__TypeId__` | ID of the primary payload type or outer container type. |
| `__ContentTypeId__` | ID of the element type inside the container, e.g., List value type. |
| `__KeyTypeId__` | ID of the Map key type, when the mapper needs it. |

These headers may be emitted by the converter based on actual data and mapper settings; **not every JSON message carries all three**. If a producer sends a generic collection whose element type was lost to type erasure or serialized as a raw map, the consumer may fail to reconstruct `List<OrderLine>` from headers alone.

Example listener:

```java
@RabbitListener(queues = "orders.lines.q")
public void handleLines(java.util.List<OrderLine> lines) {
    for (OrderLine line : lines) {
        System.out.println(line.sku());
    }
}
```

With an appropriate listener setup, Spring AMQP can infer the parameterized type from `List<OrderLine>`. However, **generic containers require integration tests**, as choosing listener-inferred types vs. headers depends on the converter, method signature, and framework version. If your app handles multiple element types, a concrete envelope DTO (such as `OrderLinesBatch`) is usually easier to version and debug than publishing a bare `List<?>`.

## 6. Class-Level `@RabbitListener` and Multiple `@RabbitHandler` Methods

A single listener with multiple handler methods per event type:

```java
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = "orders.multi-events.q")
class OrderEventHandlers {
    @RabbitHandler
    void handleCreated(OrderCreatedEvent event) {
        // Handle order.created
    }

    @RabbitHandler
    void handleCancelled(OrderCancelledEvent event) {
        // Handle order.cancelled
    }
}
```

Unlike a method-level listener with one concrete DTO parameter, a class-level listener must **choose the target method after conversion**. If the body deserializes into a `Map` or a generic type matching none of the handlers, the framework may fail to select a method even when the JSON fields are valid.

For this topology, one of the following is typically needed:

1. The producer attaches a type alias/header understood by the consumer.
2. The consumer configures a mapper translating each alias into a distinct concrete DTO.
3. `@RabbitHandler` signatures are sufficiently distinct to avoid ambiguous method selection.
4. A fallback handler may record unsupported message types, though it should not swallow errors and ACK if doing so silently drops business work.

Remember that attaching type metadata at the producer **does not guarantee** class-level listener dispatch works if the consumer lacks a configured JSON converter or mapper. Verify the actual post-conversion object type and handler selection logic in integration tests.

## 7. Configuring Converters Consistently Across Templates and Listeners

Spring Boot can auto-configure `RabbitTemplate`, `RabbitListenerContainerFactory`, and converters when matching beans and conditions are present. When multiple `RabbitTemplate` instances or custom factories exist, explicitly define which converter applies to each send/receive path.

### 7.1. Configuring a Converter on a Dedicated Listener Factory

Example for Spring AMQP 3.x creating a factory dedicated to listeners requiring `TYPE_ID`:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpecificListenerFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory typeIdListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter consumerJsonConverter) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(consumerJsonConverter);
        return factory;
    }
}
```

Listener using this factory:

```java
@RabbitListener(
        queues = "orders.multi-events.q",
        containerFactory = "typeIdListenerFactory")
public void onEvent(OrderEvent event) {
    // Applies the converter/type mapper from the specified factory.
}
```

This snippet assumes the project already defines **a `Jackson2JsonMessageConverter` bean** named `consumerJsonConverter` properly configured for your Spring version. If the container requires additional Spring Boot settings (concurrency, retries, acknowledgements, transactions, advice chains, etc.), configure them equivalently or apply Boot's configurer so existing defaults are not accidentally dropped.

### 7.2. Which Converter Does the Producer Use?

`RabbitTemplate` exposes a `messageConverter` property. You can inject a specific converter when constructing a custom template:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
RabbitTemplate orderEventTemplate(
        ConnectionFactory connectionFactory,
        Jackson2JsonMessageConverter producerJsonConverter) {
    RabbitTemplate template = new RabbitTemplate(connectionFactory);
    template.setMessageConverter(producerJsonConverter);
    return template;
}
```

If creating `RabbitTemplate` manually, also check other settings provided by Boot's default template such as publisher confirms, mandatory/returns, retries, and observations. **Choosing the right type mapper only solves payload conversion**, not delivery guarantees.

### 7.3. What If the System Uses the Default Converter?

Having `spring-boot-starter-amqp` does not mean every POJO automatically converts into JSON via Jackson under your contract. Without a registered JSON converter, Spring AMQP may use `SimpleMessageConverter`, which behaves differently: handling `String`, `byte[]`, and certain `Serializable` objects under its own rules.

Therefore, to test JSON objects:

- Add the Jackson library matching your Spring Boot line if not already present.
- Declare the JSON converter and verify both producer and listener use compatible converters.
- Publish a real DTO and inspect `contentType`, body, and headers in RabbitMQ.
- Ensure the consumer has the DTO/converter or type mapping needed to deserialize.

Do not use Java native serialization as a long-term inter-service message contract; it couples Java classes, complicates versioning, and introduces security risks if untrusted data is deserialized.

## 8. Security: Type Headers Are Untrusted Input by Default

A consumer using `TYPE_ID` allows sender-supplied metadata to influence which Java class is instantiated. If a producer, middleware, or anyone with exchange/queue publish permissions is compromised, type headers can be tampered with. Never blindly trust a class name appearing in `__TypeId__`.

### 8.1. Restricting `trustedPackages`

In Spring AMQP 3.x, `DefaultJackson2JavaTypeMapper` supports restricting trusted packages:

```java
var mapper = new DefaultJackson2JavaTypeMapper();
mapper.setTrustedPackages(
        "com.example.contracts",
        "com.example.events");
mapper.setTypePrecedence(
        Jackson2JavaTypeMapper.TypePrecedence.TYPE_ID);
```

These are **sample packages**; replace them with audited DTO packages. Avoid using:

```java
// Do not use for messages from untrusted sources:
mapper.setTrustedPackages("*");
```

`setTrustedPackages("*")` opens class resolution from metadata broadly, increasing the attack surface when combined with unsafe libraries or Jackson configurations. Trusted packages **do not replace** schema validation, vhost publish permissions, deserialization policies, or classpath hygiene.

Additional safeguards:

- Use **finite type aliases** rather than letting consumers resolve arbitrary FQCNs.
- Grant `write` permissions on exchanges only to trusted producers; scope `configure` and `read` by role.
- Validate business fields and versions even after deserialization succeeds.
- Keep Jackson, Spring AMQP, and related dependencies updated on supported patch lines.
- Avoid exposing deserialization exceptions in public responses/logs if they leak class names, personal data, or message bodies.

### 8.2. Why Does `INFERRED` Sometimes Reduce Security Exposure?

When a listener only accepts one concrete `OrderCreated` DTO chosen by the application, the converter can deserialize into **a predetermined target** and ignore the producer's class name. That reduces reliance on externally supplied type headers.

Still, `INFERRED` **is not a complete security mechanism**. Payloads can still be oversized, mistyped, contain invalid values, or exploit deserializer bugs. Enforce message size limits, validation, broker permissions, and monitoring.

## 9. When Conversion Fails, Is the Listener Invoked?

Not every JSON deserialization error reaches the body of `@RabbitListener`. If the converter cannot construct the argument, the handler method may **never run**; thus, a `try/catch` inside the handler cannot catch all conversion failures.

Suppose the producer sends:

```json
{
  "orderId": {
    "unexpected": "object"
  },
  "amount": "not-a-number"
}
```

And the consumer expects:

```java
public record ReceivedOrderCreated(
        String orderId,
        java.math.BigDecimal amount) {}
```

If Jackson cannot convert a field under its settings, the adapter/container can raise a conversion error, such as `MessageConversionException` or an exception wrapped in `ListenerExecutionFailedException`. When the type mapper uses `TYPE_ID`, an unmapped or untrusted `__TypeId__` can likewise fail before the handler receives any payload.

```mermaid
flowchart TD
    M[AMQP delivery] --> C[Converter reads contentType, inferred type, type headers]
    C --> D{Conversion succeeds?}
    D -->|Yes| H[@RabbitListener method]
    H --> R{Business logic succeeds?}
    R -->|Yes| ACK[Container ACK]
    R -->|No| B[Retry / reject / requeue per config]
    D -->|No| E[Listener container error handler]
    E --> P[Reject / DLQ / error handling per policy]
```

In practice, applications must configure and test the listener container error handler, `defaultRequeueRejected`, retry interceptors, or fatal exception handling for their version. Conversion errors are usually **deterministic data errors**: infinitely retrying the exact same unchanging bytes only creates a loop, spikes redeliveries, and can stall valid messages.

**Never claim** "the message definitely goes to the DLQ" solely because the converter throws an exception. Dead-lettering also depends on whether the queue declares a DLX, routing key, reject/requeue settings, and broker routing to the DLQ.

### 9.1. Controlling Errors with an Explicit Policy

For messages with invalid schemas:

1. Log event ID, queue, routing key, correlation ID, and exception type; avoid logging sensitive bodies.
2. Mark permanently broken payloads as unrecoverable via normal retries.
3. Apply an appropriate error handler/rejection rule, configure DLX, and monitor the DLQ for controlled recovery.
4. Classify transient errors separately (database timeouts, broker/network glitches) for bounded retries with backoff.
5. Add producer-side validation before publishing, without relying solely on producers since consumers may receive historical messages.

When using `TYPE_ID`, distinguish **unresolvable alias**, **untrusted package**, **invalid JSON schema**, and **handler mismatch for subtype**. They have different symptoms even though all prevent message processing.

### 9.2. Risk of Unintended ACKs

If an error callback merely logs and treats the delivery as handled, the message may be ACKed even though business logic never ran. Conversely, infinitely requeuing a schema-invalid message can trap the queue in an endless loop.

Design must clearly specify:

| Error Type | Suggested Handling |
| --- | --- |
| Unparseable JSON | Data error: reject/DLQ, retain safe metadata/sample for investigation. |
| Unsupported type alias | Contract error: DLQ and alert, update consumer/mapping cleanly. |
| Version-incompatible JSON field | Fix schema or support both versions, consider controlled replay after update. |
| Transient DB connection failure post-conversion | Bounded retry with backoff, idempotency. |
| DB committed but ACK lost | Redelivery possible; deduplicate by event ID. |

## 10. Debugging with Raw Messages and Metadata

When you need to verify what headers a publisher actually sent, use a dedicated listener reading `org.springframework.amqp.core.Message`:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class DebugRawMessageListener {
    @RabbitListener(queues = "orders.debug.q")
    public void inspect(Message message) {
        var props = message.getMessageProperties();
        System.out.println("contentType=" + props.getContentType());
        System.out.println("__TypeId__=" +
                props.getHeaders().get("__TypeId__"));
        System.out.println("__ContentTypeId__=" +
                props.getHeaders().get("__ContentTypeId__"));
        System.out.println("body=" +
                new String(message.getBody(), StandardCharsets.UTF_8));
    }
}
```

**Note:** `orders.debug.q` is a dedicated lab queue. If you attach a debug listener to **the same queue** as a business consumer, the two listeners will **compete** for messages, allowing the debug listener to ACK messages before the main consumer sees them. To observe the same events, bind a separate debug queue to the exchange.

In production, never dump full bodies indiscriminately: payloads may contain sensitive data or be very large. Log message ID, event type, schema version, correlation ID, queue, exception, and aggregate metrics instead.

### 10.1. Distinguishing Wire Headers from Inferred Arguments

`__TypeId__` travels in **AMQP message headers**; with Spring's JSON converter, it is visible when inspecting messages in the RabbitMQ Management UI or a raw consumer.

`inferredArgumentType` is a hint **populated internally** by the listener adapter so the converter knows the method parameter signature. It does not become a required header on the wire, and a non-Java publisher cannot know every consumer's inferred Java type.

Both concepts participate in conversion, yet at **different stages**. That is why "the producer says type X" while the listener receives an object of type Y is often expected behavior rather than a bug.

## 11. Recommended Integration Test Matrix

Test against a real RabbitMQ broker in a test environment with explicit exchanges, queues, and bindings. Simply mocking Java methods cannot verify content types, type headers, converters, and listener adapters.

| Test | Producer | Listener / Converter | What to Verify |
| --- | --- | --- | --- |
| T1: Concrete DTO, different packages | JSON + producer FQCN in `__TypeId__` | `INFERRED`, parameter `ReceivedOrderCreated` | Converts to consumer DTO if JSON matches; producer class not needed. |
| T2: `TYPE_ID` matching contract FQCN | JSON + trusted FQCN | `TYPE_ID` and class on classpath | Converts to class specified by header. |
| T3: `TYPE_ID` unknown FQCN | Header points to class absent on consumer | `TYPE_ID` | Mapping/deserialization error handled cleanly; no wrong business handler runs. |
| T4: Stable alias | Header `order.created.v1` | Consumer maps alias → own DTO | Receives proper DTO despite differing producer package. |
| T5: Missing type header | Valid JSON without `__TypeId__` | Concrete listener + `INFERRED` | Receives proper DTO when inference has enough information. |
| T6: Interface/abstract argument | JSON + concrete alias | Listener expects interface/abstract | Works with mapper using type headers or custom deserializer. |
| T7: Subclass | Producer sends subtype and type header | Listener expects concrete base class | Compare actual runtime type under `INFERRED` vs. `TYPE_ID`. |
| T8: Class-level handlers | JSON + aliases for two events | `@RabbitHandler` overloads | Picks right method unambiguously; clear error if type unsupported. |
| T9: Generic payload | `List<OrderLine>` or envelope | Specific list/DTO listener | Element fields get proper Java types, not unexpected `LinkedHashMap`. |
| T10: Spoofed header | Alias/FQCN outside allowlist | `TYPE_ID` with trusted packages | Rejects/errors per design without instantiating untrusted class. |
| T11: Schema-invalid JSON | Missing required field or wrong type | Concrete DTO listener | Converter fails; DLQ/metrics follow error policy. |
| T12: Post-conversion listener error | Valid JSON and type | Handler throws exception | Separates business errors from converter errors; no infinite requeue. |

### 11.1. Minimal Hands-On Steps

1. Initialize a Spring Boot 3.x project with `spring-boot-starter-amqp` and compatible Jackson. Configure the JSON converter on both send and receive paths.
2. Create direct or topic exchange `orders.events.x`, queue `orders.created.q`, and binding `order.created`.
3. Create **two distinct Java packages** as in the example: `com.producer.events` and `com.consumer.contracts`.
4. Publish an `OrderCreated` via `RabbitTemplate.convertAndSend(...)`; inspect the JSON body and `__TypeId__` on a debug queue.
5. Add a listener taking `ReceivedOrderCreated` and verify `INFERRED` converts cleanly even without the producer's class.
6. Switch the consumer to `TYPE_ID` **without** adding classes/mappings; record the expected failure. Then add alias mappings on both producer and consumer and confirm success.
7. Test a listener taking a base class with a subtype, observing the resulting object type and received fields under each precedence mode.
8. Send a schema-invalid payload or unknown alias; verify error handler, DLQ, retry policy, and converter error metrics.

### 11.2. Self-Check Questions

1. Why doesn't a JSON body inherently specify which Java class to use during deserialization?
2. Who creates `__TypeId__`, and is it a mandatory AMQP 0-9-1 header?
3. With `TypePrecedence.INFERRED` and a listener taking a concrete DTO, does the producer's type header always dictate the Java class?
4. When a listener accepts an interface or abstract class, why does the consumer typically need extra type metadata or custom mapping?
5. How does `TYPE_ID` handle subtypes, and what new risks does it introduce?
6. Why does putting FQCNs in `__TypeId__` tightly couple two services?
7. Using the same `order.created.v1` alias, can producer and consumer use Java classes in different packages?
8. With multiple `@RabbitHandler` methods on a class-level listener, which step governs handler selection?
9. Why can JSON deserialization errors happen before a `try/catch` inside the listener method executes?
10. Why should you avoid `setTrustedPackages("*")` for messages from untrusted sources?
11. If a listener experiences redelivery after a failed ACK, does choosing `INFERRED` or `TYPE_ID` replace idempotency?
12. Can a unit test calling the listener method directly verify AMQP type headers and inferred type precedence?

## 12. Common Errors and Fixes

| Symptom | Suspected Cause | Resolution |
| --- | --- | --- |
| Listener receives `LinkedHashMap` instead of DTO | Message converted to `Object`/`Map`; missing or wrong type mapping. | Use concrete DTO, check converter, inferred type, and headers. |
| Class not found from `__TypeId__` | Producer FQCN does not exist on consumer. | Use `INFERRED` with concrete DTO or map stable aliases. |
| Rejected due to untrusted package | Type mapper blocks resolving class from header. | Declare contract-scoped allowlist; never open all packages with `*`. |
| Subtype fields missing or unknown-field error | `INFERRED` chose concrete base class even though producer sent subtype. | Use `TYPE_ID` when dynamic types are genuinely needed; add mapping and tests. |
| A `@RabbitHandler` method is never selected | Payload converted to a type matching no handler signature. | Check type aliases, converter, and handler method resolution. |
| Listener runs with `byte[]` or wrong body type | Expected JSON converter not used, or content type mismatched. | Verify the actual `MessageConverter` wired to container and template. |
| Malformed JSON makes consumer retry endlessly | Conversion errors trigger inappropriate requeue/retry config. | Classify errors, bound retries, reject/DLQ, and monitor. |
| Changing converter updates template but not listener | Custom listener factory still holds old converter. | Inspect `setMessageConverter` on each factory, bean wiring, and Boot configurer. |
| Producer renames package and consumer breaks abruptly | Contract relied on FQCN as type ID. | Stabilize aliases or use inferred DTOs with schema versions. |
| Missing payload fields cause no error | Jackson assigns defaults/nulls; no validation enforced. | Enforce required checks and bean validation in business logic. |

## 13. Designing More Resilient Data Contracts

In multi-service systems, choosing inferred types vs. producer-supplied types must align with your data architecture:

| Requirement | Usually Appropriate Approach |
| --- | --- |
| One queue carries a single concrete event schema | Listener concrete DTO + `INFERRED`. |
| Multiple event versions on the same exchange | Explicit routing key/`eventType` and `schemaVersion`, tested across versions. |
| One queue carries multiple subtypes needing dispatch | Type aliases + `TYPE_ID` or an explicit envelope dispatcher; never rely on arbitrary FQCNs. |
| Non-Java producer | Standardized JSON schema/envelope without requiring producers to know Spring Java classes. |
| Consumer does not fully trust publishers | Inferred DTOs or finite alias list, trusted packages, and schema validation. |
| Events stored for repeated replay | Consider retention and event logs/streams with long-lived stable payload contracts. |

**Principle:** A listener method signature is part of the consumer-side contract; `__TypeId__` is a converter metadata mechanism. Both must align with the **actual JSON schema**, versioning strategy, and inter-service trust boundaries. Even when conversion succeeds, publisher confirms, consumer ACKs, retries, dead-lettering, and idempotency remain separate mechanisms required for reliable delivery and processing.

## 14. References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): JSON converters, type headers, inference, and precedence.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): listener type inference, `@RabbitListener`, and `@RabbitHandler`.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, message conversion, and error handling.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, `MessageConverter`, and `MessagePostProcessor`.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): configuring RabbitMQ, templates, listeners, and converters in Boot apps.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing data conversion from delivery confirmation.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling rejected/dead-lettered failed messages.

**Key takeaway:** With `Jackson2JsonMessageConverter`, a `@RabbitListener` method taking a **concrete** payload type usually gives the converter enough information to favor `INFERRED`, even when the producer supplies a different class name in `__TypeId__`. When subtypes or polymorphic dispatch are needed, `TYPE_ID` lets producer metadata take precedence, provided explicit mappings, trusted packages, and schema contracts are in place. Both strategies must be verified through integration tests on real messages and paired with proper error handling, retry/DLQ policies, idempotency, and observability.
