# Type Headers, DefaultClassMapper, and Trusted Packages

## Lesson Objectives

In the **SPRING_AMQP** module, an application can use **RabbitTemplate** to send a Java object and **@RabbitListener** to receive a DTO instead of manually reading byte arrays. Spring AMQP performs this transformation through **MessageConverter**. With JSON, converting from bytes to an object also requires knowing **the target Java type**. That is why **type headers**, **DefaultClassMapper**, and **trusted packages** exist.

After completing this lesson in the **Data Conversion** chapter, you will be able to:

1. Distinguish the JSON body, AMQP properties, **__TypeId__**, **__ContentTypeId__**, **__KeyTypeId__**, and a business **eventType** field.
2. Understand how Spring AMQP writes and reads type headers in JSON converters and why services should not depend on each other's Java package names.
3. Use **DefaultClassMapper** to map aliases to DTOs, and configure **defaultType** and **trustedPackages**.
4. Distinguish **DefaultClassMapper** from **DefaultJackson2JavaTypeMapper** (Jackson 2 line) or **DefaultJacksonJavaTypeMapper** (Jackson 3 line), especially regarding generics and type precedence.
5. Consistently configure the **RabbitTemplate** producer and **@RabbitListener** consumer, and design safe handling for mistyped or untrusted messages.
6. Combine JSON conversion with retries, dead-lettering, and idempotency when building a reliable asynchronous system.

## 1. Where Do Type Headers Live in an AMQP Message?

In Spring AMQP, **org.springframework.amqp.core.Message** consists of **byte[] body** and **MessageProperties**. When sent with a JSON converter, the body holds JSON while MessageProperties typically contains:

- **contentType**: e.g., **application/json**; indicates the body format.
- **contentEncoding** or charset on contentType: e.g., **UTF-8**.
- **headers**: auxiliary key/value entries such as **__TypeId__**, **__ContentTypeId__**, **__KeyTypeId__**, plus custom application headers.
- **messageId**, **correlationId**, **deliveryMode**, and other properties if set.

Example:

~~~text
RabbitMQ delivery
├── body (byte[])
│   └── {"eventId":"evt-101","orderId":"ORD-9","total":150000}
└── MessageProperties
    ├── contentType: application/json
    ├── contentEncoding: UTF-8
    ├── messageId: evt-101
    ├── correlationId: checkout-9
    └── headers
        ├── __TypeId__: order.created.v1
        └── schemaVersion: 1
~~~

**__TypeId__ is not a mandatory RabbitMQ broker property.** It is a metadata convention of the **Spring AMQP JSON converter** to help the consumer select a Java type. RabbitMQ does not use this header to deserialize JSON itself, nor does it verify that the header contents are accurate.

~~~mermaid
flowchart LR
    D["OrderCreatedV1 object"] --> C["JSON MessageConverter"]
    C --> M["AMQP Message<br/>JSON body + __TypeId__"]
    M --> T["RabbitTemplate"]
    T --> X{"Exchange"}
    X -->|"routing key + binding"| Q[("Queue")]
    Q --> L["@RabbitListener<br/>JSON converter"]
    L --> O["OrderCreatedV1 object"]
~~~

**Exchanges, routing keys, and bindings** decide **which queue receives a message**. **Type headers and converters** decide **which data type those `byte[]` bytes are interpreted into**. The two mechanisms belong to different layers.

## 2. The Three Key Type Headers

Spring AMQP defines header naming conventions for type mappers:

| Header | Primary Meaning | Example |
| --- | --- | --- |
| **__TypeId__** | Overall type of the payload (or container) | **order.created.v1**, **com.example.events.OrderCreatedV1**, **java.util.ArrayList** |
| **__ContentTypeId__** | Element type inside a collection or value type of a map, when the mapper has enough information | **com.example.events.OrderCreatedV1** |
| **__KeyTypeId__** | Key type of a map, when needed | **java.lang.String** |

**Not every JSON message carries all three headers.** A message for a single DTO typically needs only **__TypeId__**; type mappers for collections/maps may also emit **__ContentTypeId__** and **__KeyTypeId__**. Some generic types cannot be fully represented if the producer only holds an object whose generic type arguments were erased at runtime.

Illustrative metadata examples (not a mandatory wire format for every converter):

~~~text
Payload OrderCreatedV1:
  __TypeId__: order.created.v1

Payload List<OrderCreatedV1>:
  __TypeId__: java.util.ArrayList
  __ContentTypeId__: com.example.events.OrderCreatedV1

Payload Map<String, OrderCreatedV1>:
  __TypeId__: java.util.HashMap
  __KeyTypeId__: java.lang.String
  __ContentTypeId__: com.example.events.OrderCreatedV1
~~~

Type headers are **distinct from** the following fields:

| Metadata | Purpose |
| --- | --- |
| **eventType: order.created** | Business event meaning per contract; may sit in body or headers |
| **schemaVersion: 1** | Version of the data structure; supports compatibility across upgrades |
| **__TypeId__: order.created.v1** | Token that a type mapper can map to a Java class |
| **routingKey: order.created** | String the producer supplies to the exchange for routing messages |
| **messageId: evt-101** | Message/event identifier for tracing and deduplication |
| **deliveryTag** | Identifier of a delivery on the current channel, used for ACK/NACK |

An event may reuse the same string for `eventType` and the type alias, but that is a **design choice**, not a rule enforced by RabbitMQ.

## 3. How Do Type Headers Appear?

### 3.1. Producer Using a JSON Converter

With a properly configured JSON converter, the following call can serialize a Java object to JSON and attach type-identification metadata:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events",        // exchange
        "order.created",        // routing key
        new OrderCreatedV1("evt-101", "ORD-9", 150_000));
~~~

With the default type mapper, the **__TypeId__** header is typically the **fully qualified Java class name**, such as **com.shop.orders.dto.OrderCreatedV1**. When alias mapping is configured, the converter can emit a stable token such as **order.created.v1**.

This happens inside **MessageConverter**, not as a standalone feature of `RabbitTemplate`. If `RabbitTemplate` still uses the default **SimpleMessageConverter**, you cannot expect arbitrary DTOs to serialize as JSON or carry type headers.

### 3.2. Consumer Decoding

Upon receiving a message, the JSON converter combines:

1. **contentType** and encoding to decode bytes as JSON;
2. **the type inferred from the listener parameter** if present and eligible for precedence;
3. **type headers** together with class/type mapper configuration if needed;
4. **defaultType** or an appropriate fallback when type metadata is absent.

The selected class must be deserializable by the JSON library under its active configuration. Even with a valid type header, decoding can still fail if the body lacks a required field, field names mismatch, `schemaVersion` is unsupported, or constructors/creators are incompatible.

## 4. What Does DefaultClassMapper Do?

**org.springframework.amqp.support.converter.DefaultClassMapper** implements the **ClassMapper** interface and maps between **Class&lt;?&gt;** and type IDs in **MessageProperties**.

| API | Direction | Purpose |
| --- | --- | --- |
| **fromClass(clazz, properties)** | Java → metadata | Writes the type ID for a class when publishing |
| **toClass(properties)** | Metadata → Java | Resolves the target class from type headers when receiving |
| **setIdClassMapping(map)** | Bidirectional | Maps stable aliases ↔ Java classes |
| **setDefaultType(clazz)** | When type ID is missing | Selects a default class if inbound message lacks type info |
| **setTrustedPackages(packages...)** | Class resolution guard | Restricts packages allowed when resolving class names from messages |
| **afterPropertiesSet()** | Mapper initialization | Builds reverse mappings when the mapper is not Spring-managed |

If **no aliases are declared**, the mapper may write the full class name into **__TypeId__**. When **setIdClassMapping** registers an entry for a class, publishing that class emits the matching token, and receiving that token resolves back to the registered class.

~~~text
     Producer-side class           __TypeId__             Consumer-side class
  OrderCreatedV1.class  --->   order.created.v1   --->   OrderCreatedV1.class

  The producer package may differ from the consumer package,
  provided both sides agree on the alias contract and JSON body.
~~~

### 4.1. Alias Mapping Instead of Sending Java Class Names

Suppose the producer has **com.shop.producer.events.OrderCreatedV1** and the consumer has **com.shop.audit.contract.OrderCreatedV1**. If **__TypeId__** carries the producer's class name, the consumer may lack that class and fail.

Instead, both applications agree on:

~~~text
__TypeId__: order.created.v1
contentType: application/json
~~~

The producer maps the token to **the producer's class**, and the consumer maps the same token to **the consumer's DTO**. The two classes do not need the same package or class name, though the JSON body must remain compatible in fields and semantics.

**Do not use aliases to hide schema incompatibility.** If one side interprets **order.created.v1** amounts in VND while the other interprets them in cents, the message is still semantically broken even if deserialization succeeds.

### 4.2. defaultType: For Queues with One Known Message Type

A queue receiving only **OrderCreatedV1** from an external system may receive JSON bodies **without __TypeId__**. You can configure:

~~~java
DefaultClassMapper mapper = new DefaultClassMapper();
mapper.setDefaultType(OrderCreatedV1.class);
~~~

When **no type header is present**, the mapper falls back to **OrderCreatedV1.class**. **defaultType does not repair a wrong or untrusted type header.** On a queue carrying multiple event types, forcing everything into one type can cause errors or misinterpretation; use clear contracts and alias mappings instead.

### 4.3. Limitations of DefaultClassMapper

`DefaultClassMapper` focuses on mapping **a single Class** via a type ID. For **generics** such as **List&lt;OrderCreatedV1&gt;**, **Map&lt;String, OrderCreatedV1&gt;**, or distinguishing **inferred types** from listener methods versus **header-supplied types**, Spring AMQP provides dedicated Jackson type mappers:

- **Spring AMQP 3.x / Jackson 2:** **DefaultJackson2JavaTypeMapper** and **Jackson2JavaTypeMapper**.
- **Spring AMQP 4.x / Jackson 3:** **DefaultJacksonJavaTypeMapper** and **JacksonJavaTypeMapper**.

These mappers can build richer **JavaType** metadata and govern **TypePrecedence**. Never assume configuring `DefaultClassMapper` alone solves all generics, collections, and polymorphic DTOs.

## 5. trusted packages: Restricting Type Selection During Deserialization

**Type headers are sender-supplied input.** If an untrusted publisher can set **__TypeId__** to any arbitrary class name, a converter attempting to deserialize into that class can introduce security risks. Spring AMQP provides **trustedPackages** on JSON class/type mappers to restrict which packages may be resolved from type metadata.

### 5.1. Minimal Configuration via an Allowlist

~~~java
DefaultClassMapper mapper = new DefaultClassMapper();
mapper.setTrustedPackages(
        "com.example.contracts.orders",
        "java.lang",
        "java.util");
~~~

Here:

- **com.example.contracts.orders**: package containing contract DTOs the application expects to receive.
- **java.lang** and **java.util**: foundational packages required for standard types if needed; verify actual requirements and how the mapper handles them.
- **setTrustedPackages("*")**: permits **every package**, nullifying package restrictions; **never use this** to patch conversion errors in real environments.

**Defaults and allowed handling can vary by converter, constructor, and library branch.** Documentation notes that converters commonly restrict type resolution to **java.lang** and **java.util**, though certain constructors/APIs apply different trust defaults. Configure an **explicit allowlist** on your active converter/type mapper and verify against your exact artifact version.

### 5.2. Trusted Packages Do Not Authenticate the Sender

Even when a class belongs to a trusted package, the payload can still contain:

- invalid business values or missing required fields;
- oversized or deeply nested JSON exhausting resources;
- spoofed `eventId`, `tenantId`, or `correlationId` values;
- a `schemaVersion` unsupported by the consumer;
- content triggering unintended outbound API calls in business logic.

Thus, **trustedPackages is a defense layer for type resolution, not access control, digital signatures, or business validation**. Restrict vhost/exchange publish permissions, use TLS where appropriate, validate bodies, harden parsers, and enforce message size limits.

### 5.3. Alias Mapping Does Not Automatically Lock Out Every Other Type ID

**setIdClassMapping** registers known tokens. However, do not assume **every token absent from the map is automatically rejected**: a mapper may still attempt to interpret the token as a class name, depending on `trustedPackages` configuration.

If a contract strictly requires **accepting only a fixed set of aliases**, the application should check **__TypeId__** against a business allowlist (or write a custom mapper/validator rejecting unknown tokens) before deserializing or processing. Never rely solely on an alias map to claim outsiders cannot supply other types.

### 5.4. Do Not Enable Broad Polymorphic Default Typing

If supplying a custom **ObjectMapper** to a converter, never casually enable **Jackson default typing** on RabbitMQ messages. That is a separate type-selection mechanism that unnecessarily expands the deserialization attack surface. For business events, prefer known DTOs, explicit aliases, schema versions, and allowlists; use polymorphism only when truly required and strictly controlled.

## 6. Complete Example: Aliases + Trusted Packages + RabbitTemplate + @RabbitListener

This example uses **Java 17**, **Spring Boot 3.x**, and **Spring AMQP 3.x** with **Jackson2JsonMessageConverter**. The Java classes below belong to the same application, assuming RabbitMQ is running with configured connections and permissions to declare exchanges, queues, and bindings.

### 6.1. Defining the Contract DTO

~~~java
// OrderCreatedV1.java
package com.example.contracts.orders;

public record OrderCreatedV1(
        String eventId,
        String orderId,
        long totalAmount) {
}
~~~

Real-world events may also need **occurredAt**, **currency**, **schemaVersion**, **aggregateVersion**, and domain-specific fields. To keep the example concise, only three properties are included. Records require a compatible Java runtime and a JSON converter capable of handling records.

### 6.2. Topology and Converters Sharing the Same Class Mapper

~~~java
package com.example;

import com.example.contracts.orders.OrderCreatedV1;
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class OrderAmqpConfig {

    @Bean
    public TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    public Queue auditQueue() {
        return QueueBuilder.durable("orders.audit").build();
    }

    @Bean
    public Binding auditBinding(Queue auditQueue,
                                TopicExchange ordersExchange) {
        return BindingBuilder.bind(auditQueue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    public DefaultClassMapper eventClassMapper() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(
                Map.of("order.created.v1", OrderCreatedV1.class));
        mapper.setTrustedPackages(
                "com.example.contracts.orders",
                "java.lang",
                "java.util");
        // Spring calls afterPropertiesSet() because this is a @Bean.
        return mapper;
    }

    @Bean
    public Jackson2JsonMessageConverter jsonEventConverter(
            DefaultClassMapper eventClassMapper) {
        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setClassMapper(eventClassMapper);
        return converter;
    }

    @Bean
    public RabbitTemplate eventRabbitTemplate(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter jsonEventConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(jsonEventConverter);
        return template;
    }

    @Bean
    public SimpleRabbitListenerContainerFactory orderListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter jsonEventConverter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(jsonEventConverter);
        return factory;
    }
}
~~~

**Important points:**

- **setIdClassMapping(...)** maps **order.created.v1 → OrderCreatedV1.class**.
- **setTrustedPackages(...)** permits only the expected packages; this example avoids wildcards.
- **Spring manages the DefaultClassMapper bean**, so it invokes the **afterPropertiesSet()** lifecycle callback to build the reverse mapping. When instantiating the mapper outside Spring, invoke **afterPropertiesSet()** explicitly as required by the API.
- Both the producer template and consumer factory use **the same converter**, preventing mismatched type-header interpretations across sides.
- To isolate this example, **eventRabbitTemplate** is explicitly named. If your application already defines another `RabbitTemplate` or listener factory, choose the appropriate bean/configuration rather than assuming auto-configuration will always pick the right converter.

### 6.3. Producer Publishing the Event

~~~java
package com.example;

import com.example.contracts.orders.OrderCreatedV1;
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Qualifier;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(
            @Qualifier("eventRabbitTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String orderId, long totalAmount) {
        String eventId = UUID.randomUUID().toString();
        OrderCreatedV1 event =
                new OrderCreatedV1(eventId, orderId, totalAmount);

        template.convertAndSend(
                "orders.events",
                "order.created",
                event,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setHeader(
                            "schemaVersion", 1);
                    return message;
                });
    }
}
~~~

The converter serializes **OrderCreatedV1** to JSON and uses the class mapper to set **__TypeId__=order.created.v1**. `MessagePostProcessor` adds **messageId** and **schemaVersion**. The **routing key** remains **order.created** as passed to `convertAndSend`; it is never derived from **__TypeId__**.

When re-publishing the same event after a timeout or network failure, **`eventId` must remain unchanged** so the consumer can detect duplicates. Generating a UUID inside `publish()` is for demonstration; when events originate from an outbox table, reuse the ID from the outbox record instead of generating a new UUID on every retry.

### 6.4. Consumer Receiving the Converted DTO

~~~java
package com.example;

import com.example.contracts.orders.OrderCreatedV1;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AuditOrderConsumer {

    @RabbitListener(
            queues = "orders.audit",
            containerFactory = "orderListenerFactory")
    public void onOrderCreated(OrderCreatedV1 event) {
        // Validate eventId/orderId/totalAmount before saving.
        // Persist eventId to the DB in the same transaction as the audit record
        // to prevent duplicate processing if the broker redelivers.
        System.out.println("Audit order " + event.orderId());
    }
}
~~~

Here **@RabbitListener** infers the parameter type **OrderCreatedV1**. The Spring JSON converter also shares the alias mapping, keeping decoding consistent. **The method does not need to parse JSON `byte[]` manually.**

If two listeners read from **orders.audit**, they act as competing consumers; each message goes to one consumer, not both. When multiple business functions each need every event, declare separate queues with matching bindings.

### 6.5. Inspecting Raw Type Headers

For diagnostics, you can invoke the converter directly:

~~~java
import com.example.contracts.orders.OrderCreatedV1;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

OrderCreatedV1 event = new OrderCreatedV1(
        "evt-101", "ORD-9", 150_000);

Message raw = jsonEventConverter.toMessage(
        event, new MessageProperties());

System.out.println(raw.getMessageProperties().getContentType());
System.out.println(raw.getMessageProperties().getHeader("__TypeId__"));
System.out.println(raw.getBody().length);
~~~

With the alias mapping above, **__TypeId__** is expected to be **order.created.v1**. To inspect actual received messages, use a **@RabbitListener** accepting **org.springframework.amqp.core.Message** or RabbitMQ Management in a test environment. Avoid logging raw bodies and sensitive headers in production logs.

## 7. Type Precedence: When Are Headers Not Used?

A common source of confusion: a listener declaring a concrete parameter type allows Spring to **infer the target type from the method signature**, and by default the inferred type can take **precedence over the producer-supplied __TypeId__**.

Suppose the producer sends:

~~~text
body:       {"eventId":"evt-101","orderId":"ORD-9","totalAmount":150000}
__TypeId__: order.created.v1
~~~

And the consumer defines:

~~~java
@RabbitListener(queues = "orders.audit",
                containerFactory = "orderListenerFactory")
public void handle(OrderCreatedV1 event) {
    // Type can be inferred from the method parameter.
}
~~~

In this case, Spring already knows **OrderCreatedV1** is the target type. Therefore, **a message missing __TypeId__ can still be decoded cleanly** if the converter and JSON are compatible. Conversely, when the listener accepts **Object**, an interface/abstract class, or uses a class-level listener with multiple handlers, type selection may depend on headers and extra configuration.

### 7.1. INFERRED vs. TYPE_ID

| Mode | Primary Precedence | When Appropriate |
| --- | --- | --- |
| **TypePrecedence.INFERRED** (default) | Type inferred from method argument when concrete or supported | Consumer has a fixed target DTO; reduces coupling to producer class names |
| **TypePrecedence.TYPE_ID** | Type header when both header and inferred type exist | Genuine polymorphism needed, e.g., listener takes base type and instantiates concrete subclasses |

**Caveat to remember:** inferred types do not win in every case. When a listener uses an interface/abstract type or hits generic erasure limits, the converter may fall back to type headers. Exact behavior also depends on converter APIs and versions.

In Spring AMQP **3.x**, type precedence is configured on **Jackson2JsonMessageConverter** or **DefaultJackson2JavaTypeMapper**, for example:

~~~java
import org.springframework.amqp.support.converter.Jackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

Jackson2JsonMessageConverter converter =
        new Jackson2JsonMessageConverter();
converter.setTypePrecedence(
        Jackson2JavaTypeMapper.TypePrecedence.TYPE_ID);
~~~

**Do not enable `TYPE_ID` globally just to "force the converter to read headers."** Doing so increases coupling to sender-supplied headers. For untrusted messages, first verify type allowlists, trusted packages, and polymorphic contracts. If your app supplies a custom `JavaTypeMapper`, configure precedence directly on that mapper using its API.

**Distinction:** **DefaultClassMapper** only maps class IDs; **TypePrecedence** belongs to **Jackson Java type mappers/converters**. The two concepts interact, yet they are not the same setting.

## 8. Collections, Maps, and Generics: Using the Right Type Mapper

In Java, generics are subject to type erasure at runtime. If a converter receives a **List** or **Map** carrying only the container's type header, it may produce **List&lt;Map&lt;String,Object&gt;&gt;** instead of **List&lt;OrderCreatedV1&gt;**.

To express element or map key/value types, **DefaultJackson2JavaTypeMapper** (Jackson 2) or **DefaultJacksonJavaTypeMapper** (Jackson 3) supports dedicated metadata:

~~~text
__TypeId__         = java.util.ArrayList
__ContentTypeId__  = order.created.v1

__TypeId__         = java.util.HashMap
__KeyTypeId__      = java.lang.String
__ContentTypeId__  = order.created.v1
~~~

This illustrates header semantics; when serializing real objects, generated headers depend on the **JavaType known to the converter**, the send API, and the version in use.

In Spring AMQP 3.x, you can configure the mapper explicitly:

~~~java
import com.example.contracts.orders.OrderCreatedV1;
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultJackson2JavaTypeMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;

DefaultJackson2JavaTypeMapper mapper =
        new DefaultJackson2JavaTypeMapper();
mapper.setIdClassMapping(
        Map.of("order.created.v1", OrderCreatedV1.class));
mapper.setTrustedPackages(
        "com.example.contracts.orders", "java.lang", "java.util");

Jackson2JsonMessageConverter converter =
        new Jackson2JsonMessageConverter();
converter.setJavaTypeMapper(mapper);
~~~

This is an **alternative configuration** to **setClassMapper(DefaultClassMapper)** in section 6 when full `JavaType` mapping is required; do not configure two separate mappers and assume they merge as expected.

If the consumer already knows the generic type when calling `RabbitTemplate`, using the **ParameterizedTypeReference** API (with `SmartMessageConverter`) is another way to specify the target type explicitly:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

// Use with a RabbitTemplate configured with a JSON SmartMessageConverter.
List<OrderCreatedV1> events = rabbitTemplate.receiveAndConvert(
        "orders.audit",
        new ParameterizedTypeReference<List<OrderCreatedV1>>() {});
~~~

This snippet illustrates syntax for supporting versions; **`receiveAndConvert` consumes messages from the queue**, so do not use it for ad-hoc test peeking on business queues with active consumers. In production designs, it is usually cleaner to standardize on **one event per message** unless batching a collection is strictly justified.

## 9. When Messages Lack or Have Wrong Type Headers

Key scenarios to distinguish:

| Scenario | Likely Behavior | Resolution |
| --- | --- | --- |
| **Missing __TypeId__**, listener expects concrete DTO | Converter can infer type from parameter | Verify JSON schema and converter wiring |
| **Missing __TypeId__**, no target type | Jackson may return **Map/List** instead of DTO | Configure `defaultType` on single-contract queues, or specify target type |
| **__TypeId__ is a mapped alias** | Mapper instantiates the registered DTO | Still validate body and `schemaVersion` |
| **__TypeId__ is producer class name absent on consumer** | Class resolution fails | Use stable aliases; do not copy producer classpath |
| **__TypeId__ belongs to untrusted package** | Converter may reject resolution | Audit allowlist; never patch with `trustedPackages("*")` |
| **Valid __TypeId__, malformed JSON structure** | Parse/bind/validation error | Classify failed message and route to recovery channel |
| **Non-JSON contentType** | Converter may return raw `byte[]` or throw conversion error | Set `application/json` properly; check charset and converter |
| **TypePrecedence.INFERRED overrides header** | Result matches listener DTO despite differing header | Inspect method signature, type mapper, and listener style |
| **Valid aliased header but unsupported schemaVersion** | Deserialization may succeed with wrong semantics | Reject unsupported versions; do not trust headers alone |

**Note on contentType:** in some Spring AMQP versions, JSON converters default to **assuming `application/json`** when `contentType` is missing or defaults to **application/octet-stream**. Behavior can be adjusted via **assumeSupportedContentType**. Never rely on that fallback as an inter-service contract; producers should set **application/json** explicitly.

### A Spoofed Header Is Not a Routing Error

If a message carries an untrusted **__TypeId__**, it may have **already been routed into the queue by RabbitMQ** and only fail when the consumer converts bytes into a Java object. That is a **conversion failure**, not an **exchange/routing key** error.

Consequently, monitor two distinct metric groups: **publisher confirms/returns** for publishing/routing, and **message conversion exceptions/retries/dead-lettering** for consumers.

## 10. Integrating with Retries, Dead-Lettering, and Idempotency

Wrong type headers, classes outside trusted packages, and invalid JSON are typically **non-self-healing data errors**. Immediately retrying the exact same message multiple times will not fix its headers or body.

A sound processing flow:

~~~mermaid
flowchart TD
    P["RabbitTemplate publishes JSON event"] --> B["Exchange + queue"]
    B --> C["JSON converter<br/>type header → DTO"]
    C --> D{"Conversion valid?"}
    D -->|"No"| E["Record eventId / failure reason<br/>DLQ or error queue"]
    D -->|"Yes"| V["Validate schemaVersion<br/>and business fields"]
    V --> R{"Valid?"}
    R -->|"No"| E
    R -->|"Yes"| H["Idempotent business<br/>transaction processing"]
    H --> A{"Succeeded?"}
    A -->|"Yes"| K["Consumer ACK"]
    A -->|"Transient error"| T["Bounded retry<br/>with backoff"]
    T --> H
    T -->|"Attempts exhausted"| E
~~~

**Spring does not construct this entire pipeline automatically.** You must configure the listener error handler, retry interceptor/recoverer, DLX/DLQ (or dedicated error channel), acknowledgements, and monitoring according to your requirements.

With **@RabbitListener**, conversion failures can occur **before the method is invoked**, meaning a `try/catch` inside the method will not catch them. Handle them at the **container/error handler** layer with an appropriate reject/dead-letter policy. Never let poison messages requeue endlessly into a hot loop.

**Type headers do not solve idempotency.** When Order Service publishes the same event twice or a consumer redelivers due to a lost ACK, both messages can carry identical valid **__TypeId__** headers. Consumers must enforce **stable `eventId`** values and deduplication in the DB or downstream store.

### Baseline Safeguards When Receiving Messages

1. **Scope publisher permissions:** isolate vhosts/users, restrict exchange publish rights, and secure connections appropriately.
2. **Define the contract:** standardize `contentType`, type aliases, `schemaVersion`, required fields, and max payload size.
3. **Restrict type resolution:** configure explicit `trustedPackages`, alias mappings, and strict alias rejection where required.
4. **Validate the body:** never assume a valid Java class implies valid business data; check schemas, nulls, sizes, and ranges.
5. **Bounded error handling:** separate permanent vs. transient failures, retry with backoff, and route unrecoverable messages per policy.
6. **Idempotency and observability:** track `eventId`/`correlationId`, processed state, converter error counts, DLQ depth, and duplicate counts.

## 11. Spring AMQP Version Differences

JSON conversion APIs changed across release lines:

| Branch | JSON Converter | Mapper for JavaType |
| --- | --- | --- |
| **Spring AMQP 3.x** | **Jackson2JsonMessageConverter** (Jackson 2) | **DefaultJackson2JavaTypeMapper**, **Jackson2JavaTypeMapper.TypePrecedence** |
| **Spring AMQP 4.x** | **JacksonJsonMessageConverter** (Jackson 3) | **DefaultJacksonJavaTypeMapper**, **JacksonJavaTypeMapper.TypePrecedence** |
| **Simple ClassMapper usage** | **DefaultClassMapper** (where supported by converter API) | Type ID ↔ Class, alias map, `defaultType`, `trustedPackages` |

The primary code examples in this lesson target **Spring AMQP 3.x** for consistency across **Jackson2JsonMessageConverter**, **DefaultClassMapper**, and **DefaultJackson2JavaTypeMapper**. If your application runs **Spring AMQP 4.x**, consult the API documentation for that exact version; never rename only the converter class while ignoring Jackson 2/Jackson 3 differences.

**Do not pin library versions arbitrarily:** Spring Boot normally manages Spring AMQP via its BOM. Inspect the **dependency tree** to confirm the exact versions of **spring-rabbit**, **spring-amqp**, Jackson, and starters before copying examples.

## 12. Hands-On Exercises

### Exercise 1 — Inspecting Type Headers

Create **OrderCreatedV1**, configure a JSON converter, and publish via **RabbitTemplate.convertAndSend**. Inspect the raw message in a test environment: `contentType`, **__TypeId__**, `messageId`, `schemaVersion`, and body. Compare a converter without aliases against one mapping **order.created.v1**.

### Exercise 2 — Changing Consumer Packages

Create a consumer whose DTO lives in **com.example.audit.contract**, distinct from the producer DTO's package. Use the same **order.created.v1** alias with a separate class mapping. Prove the consumer still deserializes cleanly when the JSON contract is compatible.

### Exercise 3 — Trusted Packages and Unknown Aliases

Send test messages where:

- type ID is a registered alias;
- type ID is a class name outside trusted packages;
- type ID is an unregistered alias.

Observe the results with **DefaultClassMapper**. Explain why `setIdClassMapping` alone does not guarantee blocking every unknown alias if the mapper still permits class names inside trusted packages; propose a strict alias validation layer.

### Exercise 4 — TypePrecedence.INFERRED vs. TYPE_ID

Create a base DTO **OrderEvent** and subclass **OrderCreatedV1** in a test setup. Configure `@RabbitListener` to accept the concrete base class, then test both precedence modes. Record the resulting object type, compare type headers, and explain why `TYPE_ID` must be paired with an allowlist.

### Exercise 5 — Collections and JavaType

Send a JSON array message for **List&lt;OrderCreatedV1&gt;**. Try deserializing with a mapper that only knows the container class, then use **DefaultJackson2JavaTypeMapper** or **ParameterizedTypeReference**. Compare whether elements become **Map** or DTOs and explain generic type erasure limits.

### Exercise 6 — Poison Messages

Send an event with a valid **__TypeId__** yet malformed JSON body or **schemaVersion=999**. Configure a container error-handling policy that avoids infinite requeuing, logs readable **eventId/correlationId** metadata, and routes the failed message to a DLQ/error queue. Verify that the consumer continues processing subsequent valid messages.

### Self-Check Questions

1. Is the **__TypeId__** header generated by RabbitMQ or by the Spring converter/producer?
2. How do **__TypeId__**, **eventType**, **schemaVersion**, and **routing key** differ?
3. How does **DefaultClassMapper.setIdClassMapping** eliminate Java package coupling between services?
4. When should **setDefaultType** be used? Does it repair a wrong header?
5. Why is **trustedPackages("*")** dangerous for untrusted messages?
6. Why can a listener with a concrete DTO ignore **__TypeId__** in `INFERRED` mode?
7. How do `DefaultClassMapper` and `DefaultJackson2JavaTypeMapper` differ regarding generics and type precedence?
8. At which layer is a conversion error handled if it occurs before the listener method runs?
9. If two publishes share the same `eventId` and both carry valid headers, does the converter prevent duplicate processing?

## 13. Official References

- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): `Jackson2JsonMessageConverter`, `DefaultClassMapper`, alias mapping, inference, and `trustedPackages`.
- [Spring AMQP 4.x — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `JacksonJsonMessageConverter`, Jackson 3 transition, and corresponding mapper types.
- [Spring AMQP API — DefaultClassMapper](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/support/converter/DefaultClassMapper.html): `setIdClassMapping`, `setDefaultType`, `setTrustedPackages`, `afterPropertiesSet`.
- [Spring AMQP API — DefaultJackson2JavaTypeMapper](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/support/converter/DefaultJackson2JavaTypeMapper.html): `JavaType`, `TypePrecedence`, trusted packages.
- [Spring AMQP API — AbstractJackson2MessageConverter](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/support/converter/AbstractJackson2MessageConverter.html): `setClassMapper`, `setJavaTypeMapper`, `setTypePrecedence`.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): `@RabbitListener` inference, annotation-driven conversion, and method signatures.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): scope of delivery confirmations, separate from data conversion.

---

**Remember:** **Type headers** help Spring AMQP turn JSON into Java types; **__TypeId__** identifies the class/alias, while **__ContentTypeId__** and **__KeyTypeId__** describe certain collection/map structures. **DefaultClassMapper** manages aliases, `defaultType`, and trusted packages; **DefaultJackson2JavaTypeMapper** or **DefaultJacksonJavaTypeMapper** handles `JavaType` and type precedence per version. For cross-service messages, use **stable aliases, explicit trusted packages, schema versions, validation, error handling, and idempotency**. A valid type header does not mean the message routed successfully, came from a trusted source, or was processed exactly once.
