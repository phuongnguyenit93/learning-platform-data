# Jackson XML, Marshalling, and Custom Converters When Needed

## Lesson Objectives

In **SPRING_AMQP**, applications use `RabbitTemplate` to send messages and `@RabbitListener` for asynchronous processing. Exchanges, queues, and bindings decide **where a message goes**; the **message converter** decides **how Java objects are represented as bytes** and **how the receiver reconstructs data from those bytes**.

JSON is a popular choice, yet many systems integrating with external partners, legacy software, or contracts backed by XML Schema (XSD) require **XML**. In those cases, you can use **Jackson XML**, **marshalling/unmarshalling** via Spring OXM, or write a custom **Spring AMQP `MessageConverter`** to govern conversion precisely.

After this lesson, you will be able to:

1. Explain `byte[]` bodies, `MessageProperties`, `contentType`, and the role of an AMQP `MessageConverter`.
2. Distinguish **Jackson `XmlMapper`**, **Spring OXM `Marshaller`/`Unmarshaller`**, and Spring AMQP's **`MarshallingMessageConverter`**.
3. Implement an XML converter with `XmlMapper` enforcing explicit payload types, encoding, content type, and input validation.
4. Configure the same converter on both `RabbitTemplate` and `@RabbitListener` so publisher and consumer share the same data contract.
5. Decide when to use Jackson XML, when to use JAXB/OXM, and when a custom converter is warranted.
6. Recognize wrong content types, deserialization errors, untrusted XML risks, and how conversion errors interact with retries and dead-lettering.

> **Version scope in examples:** The Jackson code uses `com.fasterxml.jackson.*` and JAXB uses `jakarta.xml.bind.*`, matching typical **Spring Boot 3.x / Jackson 2.x** integration. When targeting another Spring Boot or Jackson major version, verify packages, converter APIs, and dependencies for your project's exact version rather than copying class names verbatim.

## 1. Where Does Conversion Sit in the Message Path?

RabbitMQ transmits message bodies as **raw bytes**, without understanding `OrderCreated`, Java records, or XML DOMs defined by your application. AMQP carries metadata describing content, yet the broker never executes business-data deserialization rules itself.

```mermaid
flowchart LR
    A["OrderCreatedEvent<br/>Java object"] --> B["MessageConverter<br/>serialize"]
    B --> C["AMQP Message<br/>byte[] + properties"]
    C --> E{"Exchange → Queue<br/>RabbitMQ"}
    E --> F["AMQP Message<br/>byte[] + properties"]
    F --> G["MessageConverter<br/>deserialize"]
    G --> H["OrderCreatedEvent<br/>@RabbitListener"]
```

Here, two common Spring AMQP APIs are:

```java
// Already have a Message containing byte[] body and AMQP MessageProperties:
rabbitTemplate.send(exchange, routingKey, amqpMessage);

// Have a Java object and want the converter to build an AMQP Message:
rabbitTemplate.convertAndSend(exchange, routingKey, javaObject);
```

With `convertAndSend(...)`, Spring AMQP invokes the converter to turn the Java object into an `org.springframework.amqp.core.Message` before publishing. When a listener receives the message, the adapter uses the converter to turn the body bytes into the type expected by the handler method.

### Three Types to Distinguish

| Type/API | What Does It Hold? | Position in Flow |
|---|---|---|
| `org.springframework.amqp.core.Message` | `byte[] body` and `MessageProperties` | Represents AMQP messages sent/received with RabbitMQ |
| `org.springframework.amqp.support.converter.MessageConverter` | `toMessage(Object, MessageProperties)` and `fromMessage(Message)` | Converts between Java objects and AMQP `Message` |
| `org.springframework.messaging.Message<T>` | Payload of type `T` and `MessageHeaders` | Application-level abstraction; may appear inside listener adapters |

Do not confuse `MessageConverter` in `org.springframework.amqp.support.converter` with the identically named interface in **Spring Messaging**. The converter wired onto `RabbitTemplate` and the listener container in these examples is the **AMQP converter**.

## 2. Two Conversion Directions: Serialization and Deserialization

| Direction | Operation Name | Example | Risk If Misconfigured |
|---|---|---|---|
| Java object → body bytes | **Serialization / marshalling** | `OrderCreatedEvent` → UTF-8 XML | Wrong format, wrong element names, missing attributes, unsupported content |
| Body bytes → Java object | **Deserialization / unmarshalling** | UTF-8 XML → `OrderCreatedEvent` | Wrong encoding, missing fields, malformed XML, schema mismatch, malicious input |

Both directions must share a **compatible data contract**. A publisher emitting XML while a consumer expects JSON by default will not recover the DTO simply because the queue name and binding match.

Sample XML payload:

```xml
<orderCreated>
    <orderId>ORD-42</orderId>
    <occurredAtEpochMillis>1760000000000</occurredAtEpochMillis>
</orderCreated>
```

The actual AMQP body is an encoded byte array, such as UTF-8. Alongside the body sit basic properties:

```text
AMQP Message
├── body: byte[] of the XML
└── MessageProperties
    ├── contentType: application/xml
    ├── contentEncoding: UTF-8
    ├── messageId: ...
    ├── correlationId: ...
    └── headers:
        └── schemaVersion: 1
```

**`contentType = application/xml` is metadata, not an XML parser.** It helps the consumer decide how to read the body. Both valid XML and malformed XML can carry this content type if a publisher sets it inaccurately.

## 3. XML Conversion Options in Spring AMQP

| Option | Mechanism | Best Suited When | What You Must Prepare |
|---|---|---|---|
| **Jackson XML + custom converter** | Jackson `XmlMapper` reads/writes XML; an adapter implements AMQP `MessageConverter` | Already using Jackson, Java DTOs/records, wanting tight schema/type/header control | `jackson-dataformat-xml` dependency; strongly typed adapter code |
| **Spring OXM + `MarshallingMessageConverter`** | Spring OXM `Marshaller`/`Unmarshaller`, such as `Jaxb2Marshaller`, wrapped as an AMQP converter | Systems using JAXB, XML contracts, and annotations | `spring-oxm`, JAXB annotations/runtime, or matching OXM provider |
| **`SimpleMessageConverter` with `String`/`byte[]`** | Sends/receives text or bytes; app parses XML manually | Simply forwarding XML or keeping XML parsing outside messaging layer | Set metadata manually and parse inside business layer |
| **Custom multi-format converter** | Branches on `contentType`/schema version and delegates to matching parser | JSON ↔ XML migrations, multiple producers or partners | Clear rules, restricted formats/types, consistent error handling |

RabbitMQ **never requires** an application to use Jackson XML or JAXB. The broker only stores and routes bytes and properties. Choosing a conversion technology is up to the producer, consumer, and their data contract.

### Key Point About Class Names

`XmlMapper` belongs to **Jackson XML**. It handles XML data, yet it **does not automatically become an `org.springframework.amqp.support.converter.MessageConverter` bean** simply by adding the dependency to your project.

Conversely, `MarshallingMessageConverter` is a **Spring AMQP** adapter built to invoke **Spring OXM** APIs. It is not the same as `Jackson2JsonMessageConverter` (a JSON converter) and will not turn arbitrary XML into arbitrary POJOs without a properly configured unmarshaller.

## 4. Using Jackson XML and `XmlMapper`

### 4.1. Adding Dependencies

With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'com.fasterxml.jackson.dataformat:jackson-dataformat-xml'
}
```

With Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-xml</artifactId>
    </dependency>
</dependencies>
```

Add these to your existing build file. When managed by the Spring Boot BOM, let the BOM manage compatible versions; avoid forcing a Jackson XML major version different from the Jackson line Boot uses. Check your dependency tree if organizational XML/StAX libraries are also pulled in.

### 4.2. Defining the XML DTO

Example `OrderCreatedEvent.java`:

```java
package com.example.amqp.xml;

import com.fasterxml.jackson.dataformat.xml.annotation.JacksonXmlRootElement;

@JacksonXmlRootElement(localName = "orderCreated")
public record OrderCreatedEvent(
        String orderId,
        long occurredAtEpochMillis) {
}
```

The `@JacksonXmlRootElement` annotation sets the root element name. The record itself only describes Java structure; the converter performs serialization/deserialization. This example keeps two simple fields to focus on XML mechanics rather than complex XML features like attributes, namespaces, or mixed content.

### 4.3. Testing XML with `XmlMapper` First

```java
import com.fasterxml.jackson.dataformat.xml.XmlMapper;

XmlMapper xmlMapper = new XmlMapper();

OrderCreatedEvent event =
        new OrderCreatedEvent("ORD-42", 1760000000000L);

byte[] xmlBytes = xmlMapper.writeValueAsBytes(event);
OrderCreatedEvent reconstructed =
        xmlMapper.readValue(xmlBytes, OrderCreatedEvent.class);
```

These two calls are **pure Jackson APIs**. They do not send messages to RabbitMQ, build `MessageProperties`, or choose an exchange/routing key. To use `RabbitTemplate.convertAndSend(...)`, bridge `XmlMapper` to Spring AMQP's converter interface.

## 5. Writing a Custom `MessageConverter` for a Specific XML Event

When the data contract covers a single DTO or a well-defined set of DTOs, a strongly typed converter prevents trusting arbitrary headers to dictate **which class gets deserialized**.

### 5.1. Implementing the AMQP Adapter

Create `OrderCreatedXmlMessageConverter.java`:

```java
package com.example.amqp.xml;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

import com.fasterxml.jackson.dataformat.xml.XmlMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.converter.MessageConversionException;
import org.springframework.amqp.support.converter.MessageConverter;

public final class OrderCreatedXmlMessageConverter
        implements MessageConverter {

    private static final String CONTENT_TYPE = "application/xml";
    private static final String SCHEMA_VERSION = "1";
    private final XmlMapper xmlMapper;

    public OrderCreatedXmlMessageConverter(XmlMapper xmlMapper) {
        this.xmlMapper = Objects.requireNonNull(xmlMapper);
    }

    @Override
    public Message toMessage(Object object, MessageProperties properties)
            throws MessageConversionException {

        if (!(object instanceof OrderCreatedEvent event)) {
            throw new MessageConversionException(
                    "Only OrderCreatedEvent is supported");
        }
        validate(event);

        try {
            byte[] body = xmlMapper.writeValueAsBytes(event);
            properties.setContentType(CONTENT_TYPE);
            properties.setContentEncoding(
                    StandardCharsets.UTF_8.name());
            properties.setHeader("schemaVersion", SCHEMA_VERSION);
            return new Message(body, properties);
        } catch (IOException ex) {
            throw new MessageConversionException(
                    "Cannot serialize OrderCreatedEvent as XML", ex);
        }
    }

    @Override
    public Object fromMessage(Message message)
            throws MessageConversionException {

        MessageProperties properties = message.getMessageProperties();
        if (!CONTENT_TYPE.equals(properties.getContentType())) {
            throw new MessageConversionException(
                    "Unexpected contentType: " + properties.getContentType());
        }
        if (!StandardCharsets.UTF_8.name().equalsIgnoreCase(
                properties.getContentEncoding())) {
            throw new MessageConversionException(
                    "Only UTF-8 XML is supported");
        }
        if (!SCHEMA_VERSION.equals(
                properties.getHeaders().get("schemaVersion"))) {
            throw new MessageConversionException(
                    "Unsupported schemaVersion");
        }

        try {
            OrderCreatedEvent event = xmlMapper.readValue(
                    message.getBody(), OrderCreatedEvent.class);
            validate(event);
            return event;
        } catch (IOException ex) {
            throw new MessageConversionException(
                    "Cannot deserialize OrderCreatedEvent XML", ex);
        }
    }

    private static void validate(OrderCreatedEvent event) {
        if (event == null || event.orderId() == null
                || event.orderId().isBlank()) {
            throw new MessageConversionException(
                    "orderId is required");
        }
    }
}
```

**Technical breakdown:**

1. `toMessage(...)` produces `byte[]` from the object using `XmlMapper`, while populating `contentType`, `contentEncoding`, and the schema version header.
2. `fromMessage(...)` verifies metadata before deserializing, parses bytes into the **fixed `OrderCreatedEvent.class`**, and validates critical fields.
3. `MessageConversionException` fails at the conversion boundary rather than passing a wrong object type into the handler and making errors hard to diagnose.
4. XML body, AMQP message properties, and application headers sit in three distinct places; exchange and routing key are still decided by the publish call.
5. `validate(...)` here performs only minimal business checks. For full XML contracts, also check required fields, value bounds, namespaces, versions, and optionally XSD schemas.

**Encoding note:** This sample assumes UTF-8 and rejects other metadata. When multiple charsets must be supported, convert bytes with the proper charset, ensure any XML encoding declaration matches the body, and enforce an allowlist of safe charsets. Never blindly assume all XML is UTF-8 if partners emit other encodings.

**Untrusted XML note:** This converter illustrates business mechanics; before accepting external XML, configure the underlying StAX/Jackson parser to disable DTDs and external entities, enforce input size/depth limits, and run maintained library versions. Never assume XML parser defaults automatically protect against XXE or entity expansion attacks. See the security section near the end of this lesson.

### 5.2. Spring Boot Configuration for Both Publisher and Listener

To prevent a publisher from emitting XML while the consumer uses the default converter, declare the converter and wire it explicitly on both sides. Example `XmlMessagingConfiguration.java`:

```java
package com.example.amqp.xml;

import com.fasterxml.jackson.dataformat.xml.XmlMapper;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class XmlMessagingConfiguration {

    public static final String QUEUE = "demo.order.created.xml";

    @Bean
    Queue orderCreatedXmlQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    XmlMapper orderXmlMapper() {
        return new XmlMapper();
    }

    @Bean
    MessageConverter orderXmlConverter(XmlMapper orderXmlMapper) {
        return new OrderCreatedXmlMessageConverter(orderXmlMapper);
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            @Qualifier("orderXmlConverter") MessageConverter converter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(converter);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory xmlListenerContainerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("orderXmlConverter") MessageConverter converter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        return factory;
    }
}
```

In this configuration:

- `RabbitTemplate` emits XML when receiving `OrderCreatedEvent` via `convertAndSend(...)`.
- `xmlListenerContainerFactory` uses **the same converter** to turn the message body into `OrderCreatedEvent` for the listener.
- The queue is declared as a `Queue` bean; in a Spring Boot setup with `RabbitAdmin`, the queue is declared on the broker upon connecting.
- If the project already has a `RabbitTemplate` bean, update the active bean or use explicit names/`@Qualifier`s rather than creating competing beans and relying on Spring's default selection.

The snippet intentionally keeps a minimal listener factory to demonstrate conversion. In real applications using retry advice, concurrency, acknowledgement modes, prefetch, or observation, preserve those settings on the active factory (or use the appropriate Boot factory configurer) when setting the converter.

### 5.3. Publisher and Listener

`OrderXmlPublisher.java`:

```java
package com.example.amqp.xml;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderXmlPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderXmlPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        OrderCreatedEvent event =
                new OrderCreatedEvent(orderId, System.currentTimeMillis());

        rabbitTemplate.convertAndSend(
                "", // default exchange
                XmlMessagingConfiguration.QUEUE,
                event
        );
    }
}
```

`OrderXmlListener.java`:

```java
package com.example.amqp.xml;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderXmlListener {

    @RabbitListener(
            queues = XmlMessagingConfiguration.QUEUE,
            containerFactory = "xmlListenerContainerFactory")
    public void handle(OrderCreatedEvent event) {
        System.out.println("Received XML order: " + event.orderId());
    }
}
```

`XmlApplication.java`:

```java
package com.example.amqp.xml;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class XmlApplication {

    public static void main(String[] args) {
        SpringApplication.run(XmlApplication.class, args);
    }

    @Bean
    ApplicationRunner sendOnce(OrderXmlPublisher publisher) {
        return args -> publisher.publish("ORD-42");
    }
}
```

The application uses the **default exchange** `""` with the queue name `demo.order.created.xml` as the routing key so the example focuses on data conversion. In projects using topic or direct exchanges, supply the matching exchange and routing key per your bindings. **XML formatting does not alter routing mechanics.**

Expected output:

```text
Received XML order: ORD-42
```

If another consumer reads the same queue or messages remain from an earlier converter version, results may differ. Use a dedicated lab environment and queue when testing.

## 6. Spring OXM: Marshalling, Unmarshalling, and JAXB

Jackson XML is not the only option. **Spring OXM (Object/XML Mapping)** provides an abstraction for converting objects ↔ XML:

- `org.springframework.oxm.Marshaller`: writes an object to XML.
- `org.springframework.oxm.Unmarshaller`: reads XML into an object.
- `org.springframework.oxm.jaxb.Jaxb2Marshaller`: a JAXB-backed implementation serving as both marshaller and unmarshaller.
- `org.springframework.amqp.support.converter.MarshallingMessageConverter`: a **Spring AMQP** adapter using OXM to convert Object ↔ AMQP `Message`.

```mermaid
flowchart LR
    OBJ["JAXB annotated object"] --> MAR["Jaxb2Marshaller<br/>Spring OXM"]
    MAR --> AMC["MarshallingMessageConverter<br/>Spring AMQP"]
    AMC --> WIRE["AMQP Message<br/>XML byte[]"]
    WIRE --> AMC2["MarshallingMessageConverter"]
    AMC2 --> UNM["Jaxb2Marshaller<br/>unmarshal"]
    UNM --> OBJ2["JAXB annotated object"]
```

### 6.1. When Is Marshalling via OXM Appropriate?

OXM fits well if the project already uses JAXB annotations, must match partner XML structures, or relies on XML schema/document binding. If the project already models DTOs with Jackson and wants lightweight configuration, Jackson XML is often easier to adapt.

| Criterion | Jackson XML | Spring OXM + JAXB |
|---|---|---|
| Data type declaration | POJOs/records with Jackson XML annotations | JAXB annotations and JAXB mapping rules |
| Reading/writing XML | `XmlMapper` | `Jaxb2Marshaller` |
| Wiring to `RabbitTemplate` | Write a `MessageConverter` adapter or use a project-specific adapter | Use `MarshallingMessageConverter` |
| Traditional XML schema fit | Works depending on mapping/validation setup | Typically convenient when JAXB/XSD is already in use |
| Things to watch | XML parser config, target types, namespaces, record support, Jackson version | JAXB runtime, `jakarta` vs. `javax` namespace, JAXB context/annotations |

### 6.2. Additional Dependencies for Spring OXM/JAXB

For a Spring Boot 3.x application, Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework:spring-oxm'
    implementation 'jakarta.xml.bind:jakarta.xml.bind-api'
    runtimeOnly 'org.glassfish.jaxb:jaxb-runtime'
}
```

With Maven, the corresponding dependencies are:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-oxm</artifactId>
</dependency>
<dependency>
    <groupId>jakarta.xml.bind</groupId>
    <artifactId>jakarta.xml.bind-api</artifactId>
</dependency>
<dependency>
    <groupId>org.glassfish.jaxb</groupId>
    <artifactId>jaxb-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

Add these lines to your existing `<dependencies>`. Leave versions omitted when managed by your project's Spring Boot BOM. On Java 17, JAXB is no longer bundled in the JDK as in older Java versions; ensure a compatible runtime is on the classpath.

If a Spring Boot 2.x project still uses `javax.xml.bind.*`, **do not blindly copy `jakarta.xml.bind.*` imports from Boot 3.x examples**. Pick JAXB and Spring OXM packages compatible with your active framework generation.

### 6.3. DTO with JAXB Annotations

File `JaxbOrderCreated.java`:

```java
package com.example.amqp.xml;

import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(name = "orderCreated")
@XmlAccessorType(XmlAccessType.FIELD)
public class JaxbOrderCreated {

    private String orderId;
    private long occurredAtEpochMillis;

    // JAXB requires an accessible no-arg constructor.
    public JaxbOrderCreated() {
    }

    public JaxbOrderCreated(String orderId, long occurredAtEpochMillis) {
        this.orderId = orderId;
        this.occurredAtEpochMillis = occurredAtEpochMillis;
    }

    public String getOrderId() {
        return orderId;
    }

    public long getOccurredAtEpochMillis() {
        return occurredAtEpochMillis;
    }
}
```

Unlike the record in the Jackson example, the JAXB DTO here is a class with a no-arg constructor and field-mapping annotations. If the XML contract involves namespaces, attributes, or complex schemas, add the appropriate annotations and test the emitted XML against a real fixture.

### 6.4. Configuring `MarshallingMessageConverter`

```java
package com.example.amqp.xml;

import org.springframework.amqp.support.converter.MarshallingMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class JaxbConverterConfiguration {

    @Bean
    Jaxb2Marshaller orderJaxbMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(JaxbOrderCreated.class);
        marshaller.setSupportDtd(false);
        marshaller.setProcessExternalEntities(false);
        return marshaller;
    }

    @Bean
    MessageConverter jaxbOrderMessageConverter(
            Jaxb2Marshaller orderJaxbMarshaller) {
        return new MarshallingMessageConverter(
                orderJaxbMarshaller, orderJaxbMarshaller);
    }
}
```

`MarshallingMessageConverter` invokes the OXM marshaller when sending and the OXM unmarshaller when receiving. **This configuration is an alternative to the Jackson converter in section 5**, not something you must register simultaneously in the same demo app.

If you use this JAXB converter for publishing/consuming, wire it onto `RabbitTemplate.setMessageConverter(...)` and `SimpleRabbitListenerContainerFactory.setMessageConverter(...)` just like the Jackson example, and update the publisher/listener DTO to `JaxbOrderCreated`. In applications with multiple converters, use `@Qualifier` to select the exact bean and clearly define who chooses the format per queue.

**Regarding content type:** Check the `MessageProperties.contentType` produced by your specific converter and standardize XML metadata (typically `application/xml`), encoding, and schema version per your system's contract. Never assume every OXM setup emits identical metadata to a hand-written Jackson converter.

## 7. When Do You Truly Need a Custom Converter?

Writing a new converter is not always necessary. Review inputs, outputs, and conversion rules first:

| Requirement | Recommended Solution |
|---|---|
| Sending XML as text and parsing in the consumer's application layer | Use `SimpleMessageConverter` with `String` or send `byte[]` with an accurate content type |
| XML for a single fixed DTO type | Strongly typed `XmlMapper` adapter such as `OrderCreatedXmlMessageConverter` |
| XML already using JAXB/XSD in the project | `Jaxb2Marshaller` + `MarshallingMessageConverter` |
| Must read both XML and JSON during a system migration | Converter or routing layer dispatching by **allowlisted** content type and version |
| Payload is compressed, encrypted, or wrapped in an internal envelope | Dedicated converter or processing stage with explicit decrypt/decompress/deserialize ordering |
| Only adding correlation/tracing metadata | Use `MessagePostProcessor` or header mapper when sufficient; no need to rewrite a converter |

### 7.1. When Different Conversions Are Needed per Content Type

Suppose a system is migrating from JSON to XML. There are two message groups:

```text
contentType=application/json, schemaVersion=1 -> JSON parser -> OrderCreatedEvent
contentType=application/xml,  schemaVersion=2 -> XML parser  -> OrderCreatedEvent
```

A composite converter can delegate to sub-converters:

```java
@Override
public Object fromMessage(Message message) {
    String contentType =
            message.getMessageProperties().getContentType();

    return switch (contentType) {
        case "application/json" -> jsonConverter.fromMessage(message);
        case "application/xml"  -> xmlConverter.fromMessage(message);
        default -> throw new MessageConversionException(
                "Unsupported contentType: " + contentType);
    };
}
```

This is **an illustrative snippet inside a composite converter class**; it assumes `jsonConverter` and `xmlConverter` are injected AMQP `MessageConverter`s. Add checks for schema version, encoding, size limits, and payload type. Never deserialize arbitrary class names taken directly from untrusted headers.

In many systems, separating queues or routing keys by event version is **simpler and easier to observe** than handling every format in one converter on a single queue.

### 7.2. Using `MessagePostProcessor` When Only Adding Metadata

When an XML converter already fits and you only need to attach a correlation ID or trace headers:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        event,
        amqpMessage -> {
            amqpMessage.getMessageProperties()
                    .setCorrelationId("request-42");
            amqpMessage.getMessageProperties()
                    .setHeader("sourceService", "order-service");
            return amqpMessage;
        });
```

`MessagePostProcessor` receives the **AMQP `Message` already created by the converter**. You can add headers without building a new converter for that task. However, if you alter the body bytes, update `contentType`, encoding, and related properties simultaneously so you do not break the data contract.

## 8. Security and Resilience of XML Messages

XML is a data representation format, **not a trust boundary**. When consuming XML from external producers, the converter can be the first component exposed to invalid or malicious payloads.

### 8.1. Preventing XXE and Entity Expansion

For the underlying XML or StAX parser used by Jackson or JAXB, control:

- **DTDs** if the system does not strictly require them.
- **External entity resolution**, preventing unintended local file reads or outbound URL calls.
- Body size, nested element depth, element counts, and total text length.
- Polymorphic/deserialization features that could instantiate disallowed Java types.

In the OXM example above, `Jaxb2Marshaller.setSupportDtd(false)` and `setProcessExternalEntities(false)` express the intent to disable dangerous features. For Jackson XML, configure the underlying StAX/XML parser backing `XmlMapper` according to your library version and test with DTD/external-entity payloads. **Never rely solely on a body claiming `application/xml` as proof that it is safe.**

### 8.2. Validating Schema, Version, and Encoding

| What to Check | Risk If Skipped |
|---|---|
| `contentType` | JSON or raw bytes could enter the XML parser and cause obscure failures |
| `contentEncoding` and XML declaration | Unicode content may be misread or rejected |
| Schema version header | Producer changes structure while consumer still uses the old DTO |
| Required fields and value bounds | Message deserializes successfully yet carries invalid business data |
| Body size limits | Consumer may burn excessive CPU/RAM on anomalous payloads |
| XML namespaces, attributes, element ordering | Different receivers may fail compatibility even on well-formed XML |

For strict XML contracts, consider **XSD validation** on incoming payloads plus versioned test fixtures. Successfully deserializing into a Java record or class **does not prove** the payload satisfies all business constraints.

### 8.3. How Conversion Failures Affect Retries and Dead-Lettering

Suppose a listener receives an invalid XML message:

1. The broker delivers the message from the queue to the listener container.
2. The converter throws `MessageConversionException` while reading the body.
3. The `@RabbitListener` method **is never invoked** because there is no valid Java payload.
4. The listener container/error handler handles the exception per configuration: reject, requeue, retry, or dead-letter depending on the setup.

```mermaid
flowchart TD
    Q[("Inbound queue")] --> C{"XML conversion"}
    C -->|"Valid"| H["@RabbitListener processes"]
    C -->|"Parse / schema error"| E["Container error handling"]
    E -->|"Requeue per policy"| Q
    E -->|"Reject without requeue"| DLX{"DLX if configured"}
    DLX --> DLQ[("Dead-letter queue")]
```

Spring AMQP includes mechanisms classifying certain severe conversion errors as **fatal**, yet exact behavior depends on version, listener container, error handler, and requeue/retry settings. **Never assume** a malformed XML message automatically lands in a DLQ if you have not declared the DLX, bindings, and error-handling policy.

A message that consistently fails to parse will usually **keep failing** when redelivered unchanged. With infinite retries, the system enters a resource-draining loop. Separate **transient failures** (downstream service unavailable) from **permanent data errors** (malformed XML/incompatible schema) to choose the right handling strategy.

### 8.4. Conversion Does Not Guarantee Delivery

A converter only governs **data representation**; it does not guarantee:

- Whether the broker acknowledged publishing (**publisher confirms**).
- Whether the message routed into a target queue (**returns**, bindings, alternate exchanges).
- Whether the message survives broker crashes (durability, persistence, queue type).
- Whether the consumer completed business processing (**acknowledgements**, idempotency, transactions).

Thus, a system with an accurate XML converter still needs reliable delivery mechanisms and observability just like any other Spring AMQP application.

## 9. Hands-On Practice with RabbitMQ

### 9.1. Preparing a Local Broker

If Docker is installed, you can run RabbitMQ Management:

```bash
docker run -d --name rabbitmq-xml-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Port `5672` serves AMQP; manage via `http://localhost:15672`. If an environment already provides a broker, reuse it with matching connection settings.

Sample `application.yml` for local Spring Boot runs:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

`guest/guest` is a local test credential, not a production configuration. In real environments, use proper credentials and secret management.

### 9.2. Verifying the XML Converter

1. Place `OrderCreatedEvent`, `OrderCreatedXmlMessageConverter`, `XmlMessagingConfiguration`, `OrderXmlPublisher`, `OrderXmlListener`, and `XmlApplication` in the same root package.
2. Start the application and verify queue `demo.order.created.xml` exists with an active listener connected.
3. Confirm the log shows `Received XML order: ORD-42`.
4. Pause the listener if you want to inspect queued messages in RabbitMQ Management. While an active consumer runs, messages may be delivered and acked immediately.
5. Publish malformed XML or a mismatched content type in a **dedicated lab environment**. Observe conversion error logs and the listener's requeue policy.
6. Change `schemaVersion` from `1` to `2` on a message; the sample converter must reject payloads with unsupported versions.

In RabbitMQ Management, "Get messages" can consume messages from the queue, altering delivery/ack state depending on the chosen mode. To inspect untouched messages cleanly, use a separate test queue and note any administrative actions performed.

### 9.3. Input Verification Matrix and Expected Outcomes

| Scenario | Expected Outcome of Section 5 Converter |
|---|---|
| `OrderCreatedEvent("ORD-42", timestamp)` object | Serializes to XML bytes; sets `application/xml`, `UTF-8`, `schemaVersion=1` |
| Valid XML message with matching metadata | Deserializes to `OrderCreatedEvent` |
| `contentType=application/json` | Rejected before XML parsing |
| Missing `schemaVersion` header | Rejected due to incomplete data contract |
| `schemaVersion=2` | Rejected because sample consumer only supports version `1` |
| Malformed XML | Throws `MessageConversionException` |
| XML missing `orderId` | Rejected by `validate(...)` |
| Producer sends `String` instead of `OrderCreatedEvent` | `toMessage(...)` rejects unsupported type |

If you must stay backward-compatible with legacy producers omitting `contentEncoding` or version headers, define a controlled compatibility policy (e.g., temporary defaults during migration) and test with fixtures. Never silently accept arbitrary unverified formats.

## 10. Common Errors When Integrating XML

| Symptom | Common Cause | Resolution |
|---|---|---|
| `ClassCastException` when listener receives payload | Publisher and consumer use different converters, or expected DTO mismatches reality | Wire the right converter on template and listener factory; inspect type mapping |
| Listener receives `byte[]`/`String` instead of DTO | Default converter has no XML → DTO rule | Register an appropriate XML converter or unmarshaller |
| `MessageConversionException` on send | Converter supports only a fixed DTO while publisher passed another type | Align message contract and permitted Java types |
| XML parsing fails on Vietnamese characters | Body and encoding mismatch | Standardize UTF-8 and align `contentEncoding`/XML declaration |
| JAXB fails unable to locate context/root | Missing `@XmlRootElement`, wrong mapping, or class not bound | Check annotations and `setClassesToBeBound(...)` |
| `ClassNotFoundException` or JAXB runtime error | Missing JAXB runtime or mixing `javax`/`jakarta` across major versions | Align Spring Boot/Spring OXM/JAXB and runtime dependencies |
| Handler never runs even though broker delivered message | Conversion fails before invoking `@RabbitListener` | Inspect container error handler and converter logs |
| Message redelivered continuously | Requeuing/retrying permanent XML errors | Classify fatal data errors, bound retries, and configure DLQ |
| Switching Jackson version causes API errors | Manually overriding dependencies outside the BOM | Inspect dependency tree and Spring Boot–supported versions |
| XML parses yet lacks business data | Converter skipped field validation or contract drifted | Validate DTO, `schemaVersion`, and XSD if needed |
| Using XML serializer yet messages never reach queue | Wrong exchange/routing key/binding | Check topology; converters do not govern routing |
| `__TypeId__` header causes deserialization of arbitrary classes | Blindly trusting uncontrolled type metadata | Allow only explicit classes/allowlist and avoid unsafe polymorphism |

## 11. Self-Check Exercises

### Question 1. Is adding the Jackson XML dependency enough for `RabbitTemplate` to send XML automatically?

**Answer:** No. `XmlMapper` is a Jackson XML API; `RabbitTemplate` requires an explicitly configured **AMQP `MessageConverter`**, such as a custom adapter wrapping `XmlMapper`.

### Question 2. Does `contentType=application/xml` guarantee the body is valid XML?

**Answer:** No. It is metadata set by the publisher or adapter. The consumer must parse, validate schema/version, and protect against untrusted payloads.

### Question 3. What does `MarshallingMessageConverter` use to read objects from XML?

**Answer:** It uses a **Spring OXM `Unmarshaller`**, such as a `Jaxb2Marshaller` aware of bound JAXB classes. It has no generic mechanism to auto-detect arbitrary DTOs.

### Question 4. A publisher sends XML while the listener uses a JSON converter. Can changing the exchange fix this?

**Answer:** No. Exchanges and bindings handle routing. Publisher and consumer must agree on **data format** and converters.

### Question 5. XML deserialization fails before `@RabbitListener` runs. Should you retry infinitely?

**Answer:** Usually no. Syntax-invalid XML or schema mismatches are permanent data errors that keep failing endlessly. Classify errors, bound retries, configure reject/dead-lettering, and inspect root causes.

### Question 6. To add `correlationId` to an XML message, must you write a brand-new converter?

**Answer:** No. When the XML converter already handles the body properly, use a `MessagePostProcessor` after conversion to set `MessageProperties.correlationId` without altering serialization logic.

### Question 7. Should an XML message from RabbitMQ choose an arbitrary Java class name from a header?

**Answer:** No. Headers can be controlled by external producers. Only deserialize into allowed target types with schema controls, never letting arbitrary class names dictate deserialization.

## Takeaways

- RabbitMQ transports **`byte[]`**; Spring AMQP's `MessageConverter` converts **Java objects ↔ AMQP `Message`**.
- **Jackson `XmlMapper`** reads/writes XML; to integrate with `RabbitTemplate.convertAndSend(...)` and `@RabbitListener`, build a matching AMQP converter or bridge.
- **Spring OXM `Marshaller`/`Unmarshaller`** paired with **`MarshallingMessageConverter`** is convenient when systems already rely on JAXB/XML contracts.
- Custom converters shine when enforcing strict **payload types**, **content types**, **UTF-8**, **schema versions**, validation, and multi-format dispatch. Never open arbitrary class deserialization from untrusted headers.
- Both **publisher and consumer** must share the same data contract; exchange/queue/binding routing cannot fix format mismatches.
- XML conversion must be paired with parser hardening, error controls, publisher confirms, consumer acknowledgements, retries, dead-lettering, transactions, and monitoring to build reliable asynchronous processing.
