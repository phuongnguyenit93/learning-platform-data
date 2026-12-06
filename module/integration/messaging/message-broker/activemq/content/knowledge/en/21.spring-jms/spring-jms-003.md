# MessageConverter for JSON, Data Types, and Header Mapping

> **Chapter:** Spring JMS  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Java/JMS integration with ActiveMQ Artemis and ActiveMQ Classic.  
> **Implementation scope:** Spring Boot **3.x** + Spring Framework **6.x** + Jakarta Messaging (`jakarta.jms.*`) + Jackson **2.x**. This lesson uses `MappingJackson2MessageConverter`; if your application uses Spring Framework **7.x / Jackson 3**, see the version compatibility section at the end.  
> **Goal:** Turn POJOs/records into JMS JSON messages and receive the exact Java type back, while separately controlling **body**, **JMS message properties**, **JMS standard headers**, and **Spring Messaging headers**.

## 1. Why Does Sending JSON Succeed While the Listener Still Fails to Receive the DTO?

An order service sends a Java object:

~~~java
OrderCreatedV1 event = new OrderCreatedV1(
    "evt-100", "ORD-100", 159900L, 1
);
jmsTemplate.convertAndSend("lab.spring.orders", event);
~~~

Authors often expect `@JmsListener` to automatically receive `OrderCreatedV1`. However, the outcome depends on which **MessageConverter** `JmsTemplate` and the listener container actually use:

- The default `SimpleMessageConverter` understands types such as `String` → `TextMessage`, `byte[]` → `BytesMessage`, `Map` → `MapMessage`. It is **not a Jackson JSON serializer for arbitrary DTOs**.
- `MappingJackson2MessageConverter` uses Jackson to convert Java objects into JSON inside a JMS `TextMessage` or `BytesMessage`. By default, this converter **sends `BytesMessage`**, not `TextMessage`.
- When converting JSON back to a Java object, the converter needs to know the **target Java type**; on the standard JMS converter path, it uses a **message property holding the type id** specified by `setTypeIdPropertyName(...)`.
- Having an `eventId` field in the JSON payload does not mean the broker automatically creates an `eventId` JMS property. For a consumer to use a selector or `@Header("eventId")`, the producer must attach mappable properties/headers explicitly.
- `JMSCorrelationID`, `JMSMessageID`, and `JMSPriority` are **JMS headers**, not JSON fields and not custom JMS properties.

An application may send completely valid JSON bytes and the broker may store the message successfully, yet receiving fails at the **type conversion stage** before business logic is ever called. If the listener uses a transacted session, a conversion failure can cause a rollback and redelivery; if unrecognized, the message can loop until reaching the DLQ.

### Path Model

~~~mermaid
flowchart LR
    A["OrderCreatedV1 Java record"] --> C["JMS MessageConverter / Jackson"]
    C --> M["JMS TextMessage: JSON body"]
    C --> T["JMS property: eventTypeId"]
    M --> B[(Artemis queue)]
    T --> B
    H["MessagePostProcessor: tenantId, eventId, JMSCorrelationID"] --> B
    B --> L["JMS MessageConverter on listener"]
    L --> D["OrderCreatedV1 Java record"]
    B --> J["JMS headers + properties via HeaderMapper / @Header"]
    J --> E["Metadata in listener"]
~~~

**Key mindset:** JSON conversion answers *what object the body content becomes*; header mapping answers *how metadata on the JMS message appears in Spring APIs*. They are related, **not identical**.

## 2. Two MessageConverter Hierarchies in Spring Do Not Share an Interface

Spring has two contracts that are easy to mis-import:

| API Layer | Interface/Converter | Input/Output Types | Where Used? |
|---|---|---|---|
| **Spring JMS** | `org.springframework.jms.support.converter.MessageConverter` | Java object ↔ `jakarta.jms.Message` | `JmsTemplate.convertAndSend/receiveAndConvert`, JMS listener adapter/container |
| **Spring Messaging** | `org.springframework.messaging.converter.MessageConverter` | Payload ↔ `org.springframework.messaging.Message<?>` / requested target type | General messaging abstractions; `JmsMessagingTemplate`, `JmsClient` depending on version and configuration |
| **Bridge between Spring Messaging and JMS** | `org.springframework.jms.support.converter.MessagingMessageConverter` | `org.springframework.messaging.Message<?>` ↔ JMS `Message` | Combines a **payload converter** and `JmsHeaderMapper` |
| **Header mapper** | `org.springframework.jms.support.JmsHeaderMapper` | Spring `MessageHeaders` ↔ JMS headers/properties | `SimpleJmsHeaderMapper` and messaging adapters |

This is why two classes share the name "MessageConverter" yet **cannot be substituted directly for each other**. In lab code, the imports must be:

~~~java
import org.springframework.jms.support.converter.MessageConverter;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageType;
~~~

Do not replace the first import with `org.springframework.messaging.converter.MessageConverter`: `JmsTemplate.setMessageConverter(...)` in Spring Framework 6.x requires the **Spring JMS converter**.

### Why Isn't Configuring a Jackson ObjectMapper Enough?

`ObjectMapper` knows how to serialize a Java object into a JSON string. But JMS sending also requires:

1. Creating the right **JMS message type**: `TextMessage` or `BytesMessage`.
2. Choosing an encoding/representation suitable for cross-language consumers.
3. Attaching a **type id** if the receiver uses a JMS-message-based type converter.
4. Setting **JMS properties and headers** needed for routing, correlation, and tracing.
5. Ensuring **producer and listener share the same wire contract**.

`ObjectMapper` is one component inside `MappingJackson2MessageConverter`; it does not configure `JmsTemplate`, `@JmsListener`, or JMS headers on its own.

## 3. MappingJackson2MessageConverter: Message Type and Type Information

### 3.1. TEXT vs BYTES Is a Deliberate Decision

In Spring Framework 6.2, `MappingJackson2MessageConverter`:

- **Defaults** to creating a `BytesMessage` containing JSON bytes.
- When `setTargetType(MessageType.TEXT)` is set, creates a `TextMessage` containing a JSON string.
- On receive, supports reading from both `TextMessage` and `BytesMessage` compatible with the converter.
- Can configure `setEncoding("UTF-8")` and `setEncodingPropertyName(...)` for bytes encoding context.
- Does **not** create a `MapMessage` or `ObjectMessage` just by switching `targetType` to an arbitrary value.

Key configuration example:

~~~java
MappingJackson2MessageConverter converter =
    new MappingJackson2MessageConverter(objectMapper);

converter.setTargetType(MessageType.TEXT);
converter.setTypeIdPropertyName("eventTypeId");
converter.setTypeIdMappings(
    Map.of("order-created-v1", OrderCreatedV1.class)
);
~~~

Logical outbound result:

~~~text
JMS Message class: TextMessage

JMS body:
  {"eventId":"evt-100","orderId":"ORD-100",
   "amountMinor":159900,"schemaVersion":1}

JMS properties:
  eventTypeId = "order-created-v1"   (String)
~~~

**Distinction:** `eventTypeId` here is a **JMS property**, not necessarily a field in the JSON body. The converter uses this property to choose the Java type when calling `fromMessage(...)`. If the JSON body has an `"eventTypeId"` field but the JMS property is missing, the converter will not inspect that JSON field to choose the type.

### 3.2. Type ID Aliases Reduce Coupling to Java Class Names

Without type id mappings, the converter may write the **fully qualified Java class name** into the property; that couples the message contract to the producer's package/class structure. If the producer renames a package, older consumers may fail to read existing messages.

Prefer versioned event aliases:

| JMS property | Value | Registered Java type |
|---|---|---|
| `eventTypeId` | `order-created-v1` | `OrderCreatedV1.class` |
| `eventTypeId` | `order-cancelled-v1` | `OrderCancelledV1.class` |
| `eventTypeId` | `order-created-v2` | `OrderCreatedV2.class` |

A new event type must be **explicitly registered** in the receiving system and rolled out according to a compatibility/backward-compatibility policy. Keep type IDs stable while messages can still reside in queues and DLQs.

**Important security note:** `setTypeIdMappings` makes outbound messages use aliases and lets the receiver resolve aliases; **do not rely on this map alone as a sufficient security filter** against untrusted type IDs. In some versions, the converter still falls back to resolving class names when a mapping is not found. For untrusted inputs, restrict message types/producers, enforce queue permissions, and validate type IDs against an allowlist before deserialization or use a custom converter that only accepts registered types.

### 3.3. A Missing Type ID Is a Contract Error

With the configuration above, inbound messages must carry:

~~~text
eventTypeId = "order-created-v1"
~~~

If an external producer sends only a JSON body without the `eventTypeId` JMS property, code calling `fromMessage()` may throw **MessageConversionException** rather than inferring `OrderCreatedV1` from the method signature on all code paths.

Do not fix this by enabling default polymorphic typing or deserializing class names supplied by arbitrary clients. The proper solutions are **agreeing on the header/type id**, or providing a **raw JSON receive path** that deserializes into a **known fixed type**. Section 9 illustrates both strategies.

## 4. Distinguishing JSON Body, Message Properties, Standard JMS Headers, and Spring Headers

### 4.1. Four Data Regions

| Region | Example | Read/Write API | Primary Semantics |
|---|---|---|---|
| **Body** | `{"amountMinor":159900}` | `TextMessage.getText()` or Jackson via converter | Schema-defined business data |
| **Custom JMS properties** | `tenantId="vn"`, `schemaVersion=1`, `eventTypeId="order-created-v1"` | `setStringProperty()`, `setIntProperty()`, `getObjectProperty()` | Application metadata; selectors typically evaluate here |
| **Standard JMS headers** | `JMSCorrelationID`, `JMSMessageID`, `JMSType`, `JMSReplyTo` | `setJMSCorrelationID()`, `getJMSMessageID()`… | JMS provider semantics |
| **Spring Messaging headers** | `jms_correlationId`, `tenantId`, `id`, `timestamp` | `@Header`, `MessageHeaders`, `JmsHeaderMapper` | Spring's unified abstraction, mapped across JMS |

**Different regions even with identical meaning:** `OrderCreatedV1.amountMinor` in JSON is a JSON number; `message.setLongProperty("amountMinor", 159900)` is a **long-typed JMS property**. The broker does not automatically copy fields from the body into properties.

### 4.2. Standard Headers Mapped to Spring Names

Common names in `org.springframework.jms.support.JmsHeaders` (Spring Framework 6.x):

| JMS API header | Spring Messaging header key | Notes |
|---|---|---|
| `JMSCorrelationID` | `JmsHeaders.CORRELATION_ID` = `jms_correlationId` | Used to correlate request/reply; settable by the application |
| `JMSMessageID` | `JmsHeaders.MESSAGE_ID` = `jms_messageId` | Usually generated by the provider; **do not use** as a business event id |
| `JMSType` | `JmsHeaders.TYPE` = `jms_type` | JMS type label; **not** Jackson's `eventTypeId` |
| `JMSReplyTo` | `JmsHeaders.REPLY_TO` = `jms_replyTo` | Reply destination |
| `JMSPriority` | `JmsHeaders.PRIORITY` = `jms_priority` | Send QoS attribute; not a JSON field |
| `JMSRedelivered` | `JmsHeaders.REDELIVERED` = `jms_redelivered` | Redelivery indicator; not an idempotency key |

You can use `@Header(JmsHeaders.CORRELATION_ID)` in a listener when working with Spring Messaging headers. However, **reading raw `jakarta.jms.Message.getJMSCorrelationID()` is the most reliable way to inspect the actual wire header** while debugging mappings.

**Do not confuse:** Spring `MessageHeaders.ID`/`MessageHeaders.TIMESTAMP` are generated within Spring's abstraction; they do not automatically match the broker's `JMSMessageID`/`JMSTimestamp`.

### 4.3. HeaderMapper Is Not a JSON Converter

`SimpleJmsHeaderMapper` maps compatible JMS headers and custom properties between JMS `Message` and Spring `MessageHeaders`. Meanwhile, `MappingJackson2MessageConverter` handles **Java object payload ↔ JMS body** and its own type id property.

When using `JmsMessagingTemplate`/`MessagingMessageConverter`, there are two steps:

~~~text
Spring Message<OrderCreatedV1>
    ├── payload (OrderCreatedV1)
    │      └── Jackson JMS MessageConverter
    │              └── JMS TextMessage body
    └── headers (tenantId, jms_correlationId...)
           └── SimpleJmsHeaderMapper
                   └── JMS properties + standard headers
~~~

In the main examples using `JmsTemplate`, we set metadata via `MessagePostProcessor` to illustrate **the exact JMS API** without depending on complex default mappers.

### 4.4. Do Not Attach Arbitrary Objects to JMS Properties

JMS message properties only accept JMS-supported primitive/basic types, such as boolean, byte, short, int, long, float, double, and String. Structures like `Map<String,Object>`, DTOs, `UUID`, or `Instant` should not be passed directly to `setObjectProperty()` expecting every JMS provider to accept them.

Use:

~~~java
message.setStringProperty("eventId", event.eventId());
message.setIntProperty("schemaVersion", event.schemaVersion());
message.setStringProperty("tenantId", tenantId);
message.setLongProperty("amountMinor", event.amountMinor());
~~~

Do not use:

~~~java
// Not portable and violates the JMS property contract:
message.setObjectProperty("event", event);
message.setObjectProperty("createdAt", java.time.Instant.now());
~~~

For date/time values, pass a UTC ISO-8601 string inside the JSON body, or as a string property if genuinely needed for a selector.

## 5. Preparing Artemis and Spring Boot Dependencies

### 5.1. Destination and Routing Type

The example chooses **one anycast queue** `lab.spring.orders`. Place the following snippet inside the **existing `<addresses>` section** of `ARTEMIS_INSTANCE/etc/broker.xml`, only if the address/queue does not yet exist:

~~~xml
<address name="lab.spring.orders">
    <anycast>
        <queue name="lab.spring.orders">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

This is only an XML fragment; do not replace the entire `broker.xml`. The broker needs a Core/JMS acceptor at `tcp://127.0.0.1:61616` and an account with `send`/`consume` permissions on the address. In the lab, restart the broker after editing the config and confirm the queue exists. `JmsTemplate.convertAndSend()` only sends to a destination; **it does not define the proper address/queue or grant permissions on the broker**.

### 5.2. Maven in a Spring Boot 3.x Project

Required dependencies (versions managed by the project's **Spring Boot 3.x BOM/parent**, e.g., the 3.5.x branch):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

- `spring-boot-starter-artemis` provides Spring JMS and the appropriate Artemis client for Boot.
- `spring-boot-starter-json` adds Jackson 2.x per the Boot 3.x BOM, including `ObjectMapper`.
- Do not mix `javax.jms.*` and `jakarta.jms.*` dependencies arbitrarily. Spring Boot 3.x uses Jakarta Messaging.
- Spring Boot 4.x / Framework 7 introduce changes around Jackson 3 and converters; see Section 12 before copying code verbatim.

### 5.3. Connection Settings

`application.yml`:

~~~yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
  jms:
    pub-sub-domain: false
~~~

`native` means connecting to an already-running Artemis broker rather than starting an embedded broker inside the application. Never hardcode real passwords in source; use environment variables or the deployment's secret mechanism.

## 6. Complete Example: Record, Converter, Publisher, and Listener

The example uses Spring Framework 6.2 / Jackson 2.x. Place each block in a separate Java file in the same package (such as `com.example.jmsjson`). Imports are shown explicitly to avoid confusing the two converter types.

### 6.1. Defining the Application Schema

File `OrderCreatedV1.java`:

~~~java
package com.example.jmsjson;

public record OrderCreatedV1(
    String eventId,
    String orderId,
    long amountMinor,
    int schemaVersion
) {}
~~~

Expected JSON contract:

~~~json
{
  "eventId": "evt-100",
  "orderId": "ORD-100",
  "amountMinor": 159900,
  "schemaVersion": 1
}
~~~

`amountMinor` is an **integer in the smallest currency unit** to avoid floating-point error. Producer and consumer must agree on units, currency, and schema; Jackson parsing a `long` does not by itself guarantee business validity.

### 6.2. Configuring the Same Converter for Both Send and Receive

File `JmsJsonConfiguration.java`:

~~~java
package com.example.jmsjson;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageType;

import java.util.Map;

@Configuration
@EnableJms
public class JmsJsonConfiguration {

    @Bean
    MappingJackson2MessageConverter jmsJsonMessageConverter(
            ObjectMapper objectMapper) {

        var converter =
            new MappingJackson2MessageConverter(objectMapper);

        // Default is BYTES: intentionally choose TEXT for JSON readability.
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("eventTypeId");
        converter.setTypeIdMappings(
            Map.of("order-created-v1", OrderCreatedV1.class)
        );
        return converter;
    }

    @Bean(name = "jmsListenerContainerFactory")
    DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            ConnectionFactory connectionFactory,
            MappingJackson2MessageConverter converter) {

        var factory = new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        factory.setSessionTransacted(true);
        factory.setPubSubDomain(false);
        factory.setConcurrency("1");
        return factory;
    }

    @Bean
    JmsTemplate jmsTemplate(
            ConnectionFactory connectionFactory,
            MappingJackson2MessageConverter converter) {

        var template = new JmsTemplate(connectionFactory);
        template.setMessageConverter(converter);
        template.setPubSubDomain(false);
        template.setSessionTransacted(true);
        template.setExplicitQosEnabled(true);
        template.setDeliveryMode(DeliveryMode.PERSISTENT);
        return template;
    }
}
~~~

**Why configure both ends explicitly?**

1. `JmsTemplate` must know how to convert `OrderCreatedV1` → JSON `TextMessage`.
2. `@JmsListener` must use **the same converter** to read back the type id and map JSON → `OrderCreatedV1`.
3. `sessionTransacted=true` causes conversion/handler errors to trigger JMS rollback when the listener is managed by the container. It does **not** automatically extend the JMS transaction to a business DB.
4. `concurrency("1")` makes lab output easy to verify; it is **not** how to optimize production throughput.
5. On `JmsTemplate`, `setExplicitQosEnabled(true)` applies the configured delivery mode; local transacted sends are committed by the template after the operation. Real applications must account for any surrounding Spring transaction manager.
6. Spring Boot provides auto-configuration for converter beans in default scenarios, but this code **does not rely on implicit auto-wiring**, preventing sending with converter A and receiving with converter B.

### 6.3. Sending JSON Body and Metadata

File `OrderPublisher.java`:

~~~java
package com.example.jmsjson;

import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private static final String QUEUE = "lab.spring.orders";

    private final JmsTemplate jmsTemplate;

    public OrderPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publish(
            OrderCreatedV1 event,
            String tenantId,
            String correlationId) {

        if (event == null || event.eventId() == null
                || event.eventId().isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }

        jmsTemplate.convertAndSend(QUEUE, event, message -> {
            // Custom JMS properties: DISTINCT from JSON body.
            message.setStringProperty("eventId", event.eventId());
            message.setStringProperty("tenantId", tenantId);
            message.setIntProperty(
                "schemaVersion", event.schemaVersion());
            message.setLongProperty("amountMinor", event.amountMinor());

            // Content type is a convention property, not an official
            // standard JMS header across all protocols.
            message.setStringProperty(
                "content_type", "application/json");

            // Standard JMS header, not a custom property.
            message.setJMSCorrelationID(correlationId);
            return message;
        });
    }
}
~~~

When `convertAndSend` is called:

1. The Jackson converter serializes `event` into a JSON `TextMessage` and sets `eventTypeId=order-created-v1`.
2. `MessagePostProcessor` is invoked **after conversion, before send** to set `eventId`, `tenantId`, `schemaVersion`, `amountMinor`, and `JMSCorrelationID`.
3. `JmsTemplate` sends to the queue via a JMS producer. Once the local transaction completes, the persistent message is stored on the broker for consumers.

Note that `content_type` is a **custom JMS property** recognized by Spring JMS `JmsHeaderMapper` by convention; it does **not** mean every AMQP/STOMP/MQTT client will automatically see a protocol-native content-type header. Cross-protocol interoperability still requires contracts and integration tests.

### 6.4. Reading DTO and Headers via @JmsListener

File `OrderListener.java`:

~~~java
package com.example.jmsjson;

import jakarta.jms.JMSException;
import jakarta.jms.Message;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @JmsListener(
        destination = "lab.spring.orders",
        containerFactory = "jmsListenerContainerFactory"
    )
    public void handle(
            @Payload OrderCreatedV1 event,
            @Header("tenantId") String tenantId,
            Message rawMessage) throws JMSException {

        String eventIdHeader =
            rawMessage.getStringProperty("eventId");
        String typeId =
            rawMessage.getStringProperty("eventTypeId");
        int schemaHeader =
            rawMessage.getIntProperty("schemaVersion");

        if (!event.eventId().equals(eventIdHeader)) {
            throw new IllegalArgumentException(
                "eventId in JSON and JMS property do not match");
        }
        if (!"order-created-v1".equals(typeId)
                || event.schemaVersion() != schemaHeader) {
            throw new IllegalArgumentException(
                "Invalid event type/schema version");
        }

        System.out.printf(
            "received event=%s tenant=%s type=%s "
            + "correlation=%s jmsMessageId=%s%n",
            event.eventId(),
            tenantId,
            typeId,
            rawMessage.getJMSCorrelationID(),
            rawMessage.getJMSMessageID()
        );

        // Real business handlers must be idempotent by eventId.
        // When the method finishes without throwing an exception,
        // the transacted listener container commits the JMS delivery.
    }
}
~~~

The parameters demonstrate three mechanisms **simultaneously**:

- `@Payload OrderCreatedV1 event`: Jackson JMS converter processes the JSON body and type id.
- `@Header("tenantId")`: Spring extracts the custom JMS property as metadata.
- `jakarta.jms.Message rawMessage`: receives the raw JMS message to inspect standard headers and actual properties.

Do not guess `@Header("JMSCorrelationID")` by name: in the Spring abstraction use `JmsHeaders.CORRELATION_ID`, whereas here we call `rawMessage.getJMSCorrelationID()` directly to avoid ambiguity.

### 6.5. Differences Between Body and Properties on Read

Given the payload:

~~~json
{"eventId":"evt-100","orderId":"ORD-100",
 "amountMinor":159900,"schemaVersion":1}
~~~

the receiver observes:

| Field | Inside `OrderCreatedV1` | Inside raw JMS message |
|---|---|---|
| `eventId` | `event.eventId() = "evt-100"` | `getStringProperty("eventId") = "evt-100"` when set by producer |
| `amountMinor` | `event.amountMinor() = 159900L` | `getLongProperty("amountMinor") = 159900L` when set by producer |
| `tenantId` | Not in the example record | `getStringProperty("tenantId") = "vn"` |
| `eventTypeId` | Not in the example record | `getStringProperty("eventTypeId") = "order-created-v1"` |
| `JMSCorrelationID` | Not in the record | `getJMSCorrelationID()` from JMS header |
| `JMSMessageID` | Not in the record | `getJMSMessageID()` assigned by provider |

Another receiver reading a raw `TextMessage` can still parse the JSON body according to the schema. However, for Spring's Jackson converter to automatically instantiate `OrderCreatedV1`, the receiver needs the type-id contract shown above.

## 7. Sending Test Data and Observing with the Broker

Once the broker and application are running, invoke `OrderPublisher.publish(...)` from a `CommandLineRunner`, test, or another service. Example one-shot test component:

~~~java
package com.example.jmsjson;

import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DemoSendConfiguration {

    @Bean
    CommandLineRunner sendSample(OrderPublisher publisher) {
        return args -> publisher.publish(
            new OrderCreatedV1("evt-100", "ORD-100", 159900L, 1),
            "vn",
            "corr-100"
        );
    }
}
~~~

**Use this `CommandLineRunner` only in the lab.** Every application restart will send a new message with the same `eventId`. In real systems, use controlled endpoints/commands and an outbox to avoid unintended duplicate publishing.

### Expected Results

1. Producer uses a JMS `TextMessage`; the broker queue `lab.spring.orders` receives the message.
2. Raw body is JSON containing `eventId`, `orderId`, `amountMinor`, and `schemaVersion`.
3. Custom JMS properties include `eventTypeId=order-created-v1`, `tenantId=vn`, `eventId=evt-100`, `schemaVersion=1`, `amountMinor=159900`, and `content_type=application/json`.
4. `JMSCorrelationID=corr-100`, while `JMSMessageID` is assigned by the provider (does not need to match `eventId`).
5. Listener receives `OrderCreatedV1` and logs the fields; when the handler completes, the container commits the JMS transaction.
6. If the listener runs immediately, the queue may empty before you can inspect it in the console. Observe via logs or temporarily disable the listener when inspecting the raw queue.

**Do not call `receiveAndConvert()` from another consumer while `@JmsListener` is running on the same queue** expecting both to receive the same message: a JMS queue has competing-consumer semantics, so once a message is ACKed by one consumer, it is gone for others.

## 8. Types and Selectors: Data in JSON Does Not Mean Selectors Can Access It

Someone writes a selector:

~~~sql
amountMinor >= 100000 AND tenantId = 'vn'
~~~

JMS selectors evaluate **message properties and eligible headers**, not the JSON body. In the publisher example, the selector matches because we called:

~~~java
message.setLongProperty("amountMinor", event.amountMinor());
message.setStringProperty("tenantId", tenantId);
~~~

If you only send:

~~~java
jmsTemplate.convertAndSend(
    "lab.spring.orders",
    new OrderCreatedV1("evt-101", "ORD-101", 159900L, 1)
);
~~~

the converter still produces the JSON body and `eventTypeId`, but **does not automatically add `amountMinor` or `tenantId` properties**; a selector on those two properties will not match.

### Numeric Types in JMS Properties Are Not Guessed from Strings

Two different ways of sending:

~~~java
message.setLongProperty("amountMinor", 159900L);   // Numeric
message.setStringProperty("amountMinor", "159900"); // String
~~~

With the numeric selector `amountMinor >= 100000`, the numeric property satisfies the expected contract. If sent as a String, do not expect the JMS broker to coerce it into a number automatically. Some STOMP clients treat headers as text; across protocols, test exact property-type mapping.

**Recommendation:** Explicitly agree on which fields are required as **routing/filtering metadata**. Do not copy every JSON field into message properties; doing so creates multiple sources of truth that can drift. Duplicate only fields needed for selectors, validate that they match the body, and use the correct property types.

## 9. Receiving JSON from Non-Spring Producers

If the producer is a Node.js, Python, STOMP, or plain Java JMS application creating a `TextMessage`, it may not know Spring's `eventTypeId` convention:

~~~text
Valid JSON body: yes
JMS property eventTypeId: absent
~~~

Using `MappingJackson2MessageConverter.fromMessage(...)` directly on such a message can fail because the type cannot be resolved. There are two **distinct** strategies:

### Strategy A — Standardize the Type ID Across Producers

The sender sets:

~~~java
TextMessage message = session.createTextMessage(json);
message.setStringProperty("eventTypeId", "order-created-v1");
message.setStringProperty("tenantId", "vn");
~~~

The receiver registers the matching type mapping in its converter. This is the cleanest approach when services agree on the contract and are under your control.

### Strategy B — Read the Raw Message, Choose the Java Type in Application Code

If external messages lack a type id, do not spoof properties to force the converter. Read with a **transacted JMSContext** and Jackson, selecting a **fixed known type per destination**:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSConsumer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

// Inside a service injected with ConnectionFactory and ObjectMapper:
try (JMSContext context = connectionFactory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {

    Queue queue = context.createQueue("lab.spring.external");
    JMSConsumer consumer = context.createConsumer(queue);
    Message received = consumer.receive(5000);

    if (received != null) {
        try {
            if (!(received instanceof TextMessage text)) {
                throw new IllegalArgumentException(
                    "Expected JSON TextMessage");
            }
            OrderCreatedV1 event = objectMapper.readValue(
                text.getText(), OrderCreatedV1.class);

            // Validate schema/version and handle idempotently here.
            process(event);
            context.commit();
        } catch (Exception error) {
            context.rollback();
            throw error;
        }
    }
}
~~~

The block above is a **method-body snippet**, with `connectionFactory`, `user`, `password`, `objectMapper`, and `process(event)` supplied by the service; it is not a standalone Java file. Queue `lab.spring.external` is a separate destination and must be pre-provisioned if the broker does not auto-create it.

**Security point:** `readValue(..., OrderCreatedV1.class)` selects the type **from trusted code**, never reading a class name directly from an external header. The transaction must roll back if parsing/validation/processing fails; never ACK first and parse JSON afterward. If you want `@JmsListener` to receive raw messages, configure a **separate listener container factory** without the Jackson JMS converter that requires a type id, preventing conversion failures before the handler sees the raw message.

### When Should You Write a Custom Converter?

When multiple message schemas share a destination and the type id is defined by a **dedicated protocol contract**, you can implement `org.springframework.jms.support.converter.MessageConverter` to:

- Read the event type/version from an allowlisted property.
- Select a Java type from a registered set without loading arbitrary classes from headers.
- Validate content type/charset, payload size, and schema version.
- Create consistent text/bytes message types.
- Enforce clear error rules: reject invalid payloads, bounded rollback/retry, then DLQ.

This is when a custom converter is warranted—not enabling uncontrolled Jackson polymorphic default typing.

## 10. Testing MessageConverter Without a Broker

Before testing Artemis end-to-end, you can verify **converter wire-contract correctness** with Mockito. The project uses `spring-boot-starter-test` and the record from Section 6.

File `JmsJsonConverterTest.java`:

~~~java
package com.example.jmsjson;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageType;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

class JmsJsonConverterTest {

    @Test
    void jsonTextAndTypeIdRoundTrip() throws Exception {
        Session session = mock(Session.class);
        TextMessage jmsMessage = mock(TextMessage.class);
        when(session.createTextMessage(anyString()))
            .thenReturn(jmsMessage);

        var converter =
            new MappingJackson2MessageConverter(new ObjectMapper());
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("eventTypeId");
        converter.setTypeIdMappings(
            Map.of("order-created-v1", OrderCreatedV1.class)
        );

        var payload = new OrderCreatedV1(
            "evt-test", "ORD-test", 100_000L, 1
        );

        assertThat(converter.toMessage(payload, session))
            .isSameAs(jmsMessage);

        ArgumentCaptor<String> body =
            ArgumentCaptor.forClass(String.class);
        verify(session).createTextMessage(body.capture());
        assertThat(body.getValue())
            .contains("\"eventId\":\"evt-test\"");
        assertThat(body.getValue())
            .contains("\"amountMinor\":100000");

        verify(jmsMessage).setStringProperty(
            "eventTypeId", "order-created-v1");

        // Mock simulating the broker returning the same body and type id.
        when(jmsMessage.getText()).thenReturn(body.getValue());
        when(jmsMessage.getStringProperty("eventTypeId"))
            .thenReturn("order-created-v1");

        assertThat(converter.fromMessage(jmsMessage))
            .isEqualTo(payload);
    }
}
~~~

This test **does not prove broker routing/ACK**, but it proves the converter:

1. Called `Session.createTextMessage(json)` instead of creating a BytesMessage.
2. Serialized the expected JSON fields and numeric types.
3. Wrote the JMS type id using the alias.
4. Used the alias to deserialize JSON back into the exact record.

Additional tests you should include:

| Test | Input | Expected Result |
|---|---|---|
| Missing `eventTypeId` | TextMessage with JSON body only | Converter rejects or reports missing type id per implementation |
| Unknown type id | `eventTypeId=unknown-v9` | Does not deserialize arbitrary classes; validation/allowlist rejects it |
| Malformed JSON | Body `{"eventId":` | Conversion fails; business handler is never called |
| New schema v2 | `eventTypeId=order-created-v2` | Must map to v2 DTO or follow an explicit compatibility policy |
| Numeric custom JMS property | `setLongProperty("amountMinor", 100000)` | `getObjectProperty("amountMinor")` is of type `Long` |
| Custom content type | `content_type=application/json` | Header is present; does **not** automatically change JMS message type |
| Correlation ID | `setJMSCorrelationID("corr-123")` | Raw message returns the exact `getJMSCorrelationID()` |

Do not assert `JMSMessageID` against a hardcoded provider string; only verify that it is present when allocated appropriately by the broker.

## 11. Common Conversion Errors and Diagnosis

| Symptom | Typical Cause | How to Check |
|---|---|---|
| `convertAndSend(dto)` throws `MessageConversionException` | `SimpleMessageConverter` does not convert DTO to JSON as expected | Inspect `JmsTemplate.getMessageConverter()` bean/config |
| Listener does not receive `OrderCreatedV1` | Listener factory uses a different converter than producer | Set the same converter via `setMessageConverter(...)` on the factory |
| Valid JSON but listener fails before handler | Missing/wrong `eventTypeId` | Use raw message browser to inspect actual JMS properties |
| Receiver expects `TextMessage` but sees `BytesMessage` | Jackson JMS converter defaults to BYTES | Set `MessageType.TEXT` or support both |
| JSON body has `tenantId` but `@Header("tenantId")` is empty | Custom JMS property `tenantId` was not attached | Use `MessagePostProcessor.setStringProperty` |
| `@Header("JMSCorrelationID")` does not get the value | Confusing Spring header name with native JMS name | Use `JmsHeaders.CORRELATION_ID` or raw JMS getter |
| Numeric selector does not match | Numeric property not set, or sent as String | Print `getObjectProperty` and Java class; fix producer |
| Spring MessageHeaders ID differs from JMSMessageID | The two header systems have separate ID lifecycles | Distinguish `MessageHeaders.ID` from `JmsHeaders.MESSAGE_ID` |
| Listener loops on invalid payload | Conversion throws exception, transacted listener rolls back | Check redelivery/DLQ; fix schema/contract before replay |
| `JMSCorrelationID` changes after bridge | Provider/protocol header mapping differs | Test on the exact Core/AMQP/STOMP broker/client version |
| Body parsed but key numeric field is 0 | Primitive `long/int` DTO with missing field in JSON | Add schema validation; consider wrapper types to detect missing fields |
| No `ObjectMapper` to inject | Missing Jackson dependency or auto-config | Add JSON starter in Spring Boot 3.x, verify config |
| Spring 7 app lacks matching API | Uses Jackson 3 and newer converter | Use `JacksonJsonMessageConverter` matching the API/version |

### 11.1. Classifying Conversion Failures and Retries

Do not allow malformed JSON or unsupported type IDs to **roll back indefinitely** without isolation. With `sessionTransacted=true`, exceptions from the converter/handler usually cause a JMS rollback and broker redelivery per the redelivery policy. You should:

- Distinguish **permanent** errors (invalid schema, unknown type alias) from **transient** errors (DB timeout, 503 dependency).
- Configure delivery attempt limits / DLQ on Artemis or the equivalent policy on ActiveMQ Classic.
- Log `eventId`, `JMSMessageID`, type id, exception class, and schema version for diagnostics.
- Move messages from the DLQ back to the main queue only after fixing the producer/consumer or payload through a controlled process.
- Never ACK conversion failures just to "clear the queue" unless business rules permit dropping messages; if discarding, audit it.

**Transaction boundary note:** The listener's local JMS transaction is not atomic with external DB/HTTP calls. When a DB write succeeds but JMS commit fails, the message may be redelivered. An idempotent handler keyed by `eventId` remains necessary independently of the JSON converter.

### 11.2. Schema and Deserialization Notes

- Include `schemaVersion` in the body and validate it alongside the type id; do not rely solely on Java class names.
- For primitive `long`, Jackson may populate a default value when the field is absent depending on configuration. If you need to detect a "missing amount", consider nullable `Long` and validation before processing.
- Never allow external producers to dictate arbitrary class names via type id for deserialization. Never enable uncontrolled Jackson default typing.
- Cap payload size and property count; valid JSON can still be oversized or deeply nested.
- When supporting event schema v1/v2 in parallel, register compatible converters and DTOs, and plan for queue/DLQ backlogs before removing older types.
- Do not treat the `content_type` custom JMS property as payload validation: **always parse and validate**.

## 12. Versions, Artemis/Classic, and Other Protocols

**Spring Framework 6.x + Jackson 2.x:** this example uses `org.springframework.jms.support.converter.MappingJackson2MessageConverter`, suited for Spring Boot 3.x.

**Spring Framework 7.x + Jackson 3.x:** `MappingJackson2MessageConverter` is marked deprecated/for removal, replaced by **`JacksonJsonMessageConverter`** in the JMS converter package. Do not copy imports, constructors, or ObjectMapper types from Spring 6.x blindly; check the API of your exact Spring/Boot/Jackson version when upgrading.

**ActiveMQ Artemis and ActiveMQ Classic:** Spring JMS converters operate over the **JMS API**, so the body/header/type-id principles apply to both; however, ConnectionFactory, broker configuration, destination provisioning, redelivery, and protocol mapping differ. Spring Boot uses `spring.artemis.*` for Artemis and `spring.activemq.*` for Classic; do not put Artemis `broker.xml` settings into a Classic broker.

**Heterogeneous communication:** if producers use native STOMP/MQTT/AMQP, they have their own header/body mechanisms. Readable JSON bodies do not guarantee that `eventTypeId` and numeric JMS property types appear automatically. Define the wire contract and test consumers receiving from the exact protocol.

### Self-Check Questions

1. Why doesn't `SimpleMessageConverter` automatically convert arbitrary Java DTOs to JSON?
2. Does Spring Framework 6.x `MappingJackson2MessageConverter` create a `BytesMessage` or `TextMessage` by default? Which setter selects TEXT?
3. Why is `setTypeIdPropertyName("eventTypeId")` important when you want `fromMessage()` to return a Java object?
4. How does `eventTypeId` set by the Jackson converter differ from `JMSType`?
5. `tenantId` is in the JSON body, but the producer did not attach it as a JMS property. Can `@Header("tenantId")` read it automatically?
6. Explain the difference between `MessagePostProcessor` and `JmsHeaderMapper`.
7. Why doesn't `amountMinor >= 100000` in a JMS selector read the JSON field directly?
8. When a type alias is absent in a new consumer, should it load a Java class from an externally supplied header or enforce an allowlist?
9. `@JmsListener` throws an exception due to malformed JSON in a transacted session. Where does the message typically go, and what must be configured to prevent infinite loops?
10. Why shouldn't you assume the Jackson 2 converter remains the recommended API when upgrading from Spring Boot 3.x to 4.x?

**Answer guide:** (1) it only provides basic conversions for standard JMS message types; (2) BYTES, use `MessageType.TEXT`; (3) metadata is needed to choose the Java type on deserialization; (4) custom type-id contract vs standard JMS header; (5) no, the property/header must be mapped; (6) modifying the raw JMS message after conversion vs mapping Spring Messaging ↔ JMS metadata; (7) selectors evaluate properties/headers, not the body; (8) allowlist and fixed types; (9) bounded rollback/redelivery/DLQ; (10) Spring Framework 7 moves to Jackson 3 converters.

## 13. Official Documentation

- [Spring Framework 6.2 — Sending a Message / Using JMS Message Converters](https://docs.spring.io/spring-framework/reference/6.2/integration/jms/sending.html): `JmsTemplate.convertAndSend`, `receiveAndConvert`, `MessagePostProcessor`, and `SimpleMessageConverter`.
- [Spring Framework 6.2 — Annotation-driven JMS Listener Endpoints](https://docs.spring.io/spring-framework/reference/6.2/integration/jms/annotated.html): `@JmsListener`, `@Payload`, `@Header`, raw `jakarta.jms.Message`, and listener containers.
- [Spring Framework 6.2 — MappingJackson2MessageConverter API](https://docs.spring.io/spring-framework/docs/6.2.15/javadoc-api/org/springframework/jms/support/converter/MappingJackson2MessageConverter.html): `MessageType.TEXT/BYTES`, `setTypeIdPropertyName`, and `setTypeIdMappings`.
- [Spring Framework 6.2 — SimpleJmsHeaderMapper API](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/jms/support/SimpleJmsHeaderMapper.html): mapping rules for standard JMS headers and custom properties.
- [Spring Framework 6.2 — JmsHeaders API](https://docs.spring.io/spring-framework/docs/6.2.7/javadoc-api/org/springframework/jms/support/JmsHeaders.html): Spring header constants such as `jms_correlationId`.
- [Spring Boot — JMS / ActiveMQ Artemis](https://docs.spring.io/spring-boot/reference/messaging/jms.html): starters, `spring.artemis.*` configuration, and listener/container auto-configuration; check the docs matching your Boot 3.x branch before copying.
- [Spring Framework 7 — JacksonJsonMessageConverter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/support/converter/JacksonJsonMessageConverter.html): Jackson 3 line and Spring upgrade changes.

**Conclusion:** A JSON message in Spring JMS has **three contracts to verify independently**: *(1) body ↔ Java type*, *(2) type id and custom JMS properties*, and *(3) standard JMS headers ↔ Spring headers*. Use `MappingJackson2MessageConverter` explicitly configured with `MessageType.TEXT` and type-id aliases; use `MessagePostProcessor` to set properly typed properties/headers; configure the same converter on both `JmsTemplate` and `@JmsListener`; and test both the happy path and missing type-id / invalid-schema cases before going to production.
