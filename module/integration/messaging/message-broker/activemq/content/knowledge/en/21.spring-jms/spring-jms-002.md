# convertAndSend, receiveAndConvert, and MessagePostProcessor

> **Chapter:** Spring JMS  
> **Scope:** Spring Boot 3.x, Spring Framework 6.x, Java 17+ with `jakarta.jms` over ActiveMQ Classic or Artemis. This lesson analyzes **payload conversion, modifying metadata before sending, and synchronous receive**, without diving deep into routing, ACK, and DLQ except where they directly impact the API.

## 1. Three APIs, Three Responsibilities

Suppose an ordering service needs to send `OrderCreated` as JSON to the `orders.created` queue. In Spring JMS, the application does not necessarily have to manually create a JMS `Session`, `TextMessage`, and `MessageProducer` for every send. `JmsTemplate` handles the boilerplate; conversion in both directions uses `MessageConverter`.

```mermaid
flowchart LR
    A["Java Object"] --> B["MessageConverter.toMessage"]
    B --> C["JMS Message"]
    C --> D["MessagePostProcessor\nheaders / properties"]
    D --> E["JmsTemplate.send"]
    E --> F[("ActiveMQ queue")]
    F --> G["JmsTemplate.receive"]
    G --> H["MessageConverter.fromMessage"]
    H --> I["Java Object"]
```

| API | Primary Job | Key Takeaway |
| --- | --- | --- |
| `convertAndSend(destination, object)` | Convert object to JMS Message, then send | Does **not** automatically know a DTO must become JSON |
| `convertAndSend(destination, object, postProcessor)` | Convert, invoke `postProcessMessage`, then send | MPP runs **after convert, before send** |
| `receiveAndConvert(destination)` | Receive one JMS Message and convert to an object | **Synchronous polling**; consumes the message |
| `receiveSelectedAndConvert(destination, selector)` | Receive with a JMS selector, then convert | Selector filters **headers/properties**, not the body |

**Exact send order:**

1. `DestinationResolver` resolves the destination from its name or `Destination` argument.
2. `MessageConverter.toMessage(payload, session)` creates a `TextMessage`, `BytesMessage`, `MapMessage`, or another type.
3. If provided, `MessagePostProcessor.postProcessMessage(message)` modifies/returns the message.
4. `JmsTemplate` sends through the JMS provider; the provider assigns send-related headers.

**Receive order:** create consumer → wait up to receive timeout → receive message → `MessageConverter.fromMessage` → return object to caller. `MessagePostProcessor` **does not run on the receive path**.

## 2. Overloads and API Selection

```java
// jmsTemplate is org.springframework.jms.core.JmsTemplate

jmsTemplate.convertAndSend("orders.created", payload);

jmsTemplate.convertAndSend("orders.created", payload, message -> {
    message.setStringProperty("eventType", "OrderCreated");
    return message;
});

Object payloadAgain = jmsTemplate.receiveAndConvert("orders.created");

Object selected = jmsTemplate.receiveSelectedAndConvert(
    "orders.created", "eventType = 'OrderCreated'");
```

Besides a `String` destination name, the methods have overloads accepting `jakarta.jms.Destination`, or omitting the destination if the template has a default destination configured.

When you need to **manually create a raw Message**, use:

```java
jmsTemplate.send("orders.created", session -> {
    var m = session.createTextMessage("{\"orderId\":\"O-1001\"}");
    m.setStringProperty("eventType", "OrderCreated");
    return m;
});
```

`send` uses `MessageCreator` and skips the `MessageConverter.toMessage` step. Meanwhile, `convertAndSend` fits when the application wants consistent conversion from Java payloads.

**Destination scope:** in this lesson's examples, `pubSubDomain=false`, so destination names resolve to **queues**. Do not infer from a name like `orders.events` that it must be a topic; queue/topic domain depends on template and provider configuration.

## 3. The Default Converter: `SimpleMessageConverter`

Without a custom `MessageConverter`, `JmsTemplate` typically uses `SimpleMessageConverter`.

| Java Input | JMS Message Type | Typical Returned Object |
| --- | --- | --- |
| `String` | `TextMessage` | `String` |
| `byte[]` | `BytesMessage` | `byte[]` |
| `Map` with JMS-supported values | `MapMessage` | `Map` |
| `Serializable` | `ObjectMessage` | Deserialized Java object |

### Two Common Misconceptions

**Misconception 1 — A JSON string automatically becomes a DTO:**

```java
String json = "{\"eventId\":\"evt-1\",\"orderId\":\"O-1001\"}";
jmsTemplate.convertAndSend("orders.created", json);

// Default converter: JMS TextMessage, not a Java OrderCreated.
Object received = jmsTemplate.receiveAndConvert("orders.created");
// Actual type is typically a String containing JSON, not OrderCreated.
```

**Misconception 2 — A DTO automatically becomes JSON:** if `OrderCreated` implements `Serializable`, the default converter may produce an `ObjectMessage`. Java serialization depends on classpath/trusted packages and carries deserialization and schema-evolution risks; do not choose it just because the method accepts `Object`.

To convert DTO objects ↔ JSON, configure a JSON `MessageConverter` on **both producer and consumer**, as in Section 7. `MapMessage` is a JMS format with primitive/string types, **not JSON**.

A converter can throw `MessageConversionException` before `send` if the payload is unsupported; this does not mean the broker received the message.

## 4. `MessagePostProcessor`: Modifying the Message After Conversion

Spring defines the interface:

```java
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import org.springframework.jms.core.MessagePostProcessor;

public final class OrderMetadataProcessor implements MessagePostProcessor {
    private final String eventId;

    public OrderMetadataProcessor(String eventId) {
        this.eventId = eventId;
    }

    @Override
    public Message postProcessMessage(Message message) throws JMSException {
        message.setStringProperty("eventType", "OrderCreated");
        message.setIntProperty("schemaVersion", 2);
        message.setStringProperty("eventId", eventId);
        message.setJMSCorrelationID(eventId);
        return message;
    }
}
```

An MPP can set **application properties** such as `eventType`, `region`, `schemaVersion`, and application-owned headers such as `JMSCorrelationID`, `JMSType`, `JMSReplyTo` (when the reply destination is valid).

**Do not use MPP to force provider-managed headers:** `JMSMessageID`, `JMSTimestamp`, and `JMSExpiration` are typically set by the provider during send. Setting `JMSExpiration` before `send` is not equivalent to configuring time-to-live on the producer.

Example using a lambda per message:

```java
String json = "{\"eventId\":\"evt-1001\",\"orderId\":\"O-1001\"}";

jmsTemplate.convertAndSend("orders.created", json, message -> {
    message.setStringProperty("eventType", "OrderCreated");
    message.setIntProperty("schemaVersion", 2);
    message.setStringProperty("contentType", "application/json");
    message.setJMSCorrelationID("trace-123");
    return message;
});
```

- `json` → **body** of the `TextMessage`.
- `eventType`, `schemaVersion`, `contentType` → **JMS properties**.
- `JMSCorrelationID` → **JMS header**.
- `contentType` is an **application-defined convention** property, not a mandatory standard header.

**Need data for a selector?** Put it in a property *with the right type*. The selector `eventType = 'OrderCreated' AND schemaVersion = 2` does not read the JSON body, and a `String "2"` `schemaVersion` is not equivalent to `int 2`.

### 4.1. Should You Inspect the Body Inside an MPP?

You can, as long as you know which converter is running:

```java
jmsTemplate.convertAndSend("orders.created", json, message -> {
    if (!(message instanceof jakarta.jms.TextMessage)) {
        throw new IllegalArgumentException("Expected TextMessage");
    }
    message.setStringProperty("eventType", "OrderCreated");
    return message;
});
```

If you switch the converter to `BytesMessage`, the check will reject the message before send. This is one way to catch contract mismatches; do not stuff full parsers, HTTP requests, or database side effects inside an MPP.

MPP runs **before the broker confirms the send**. If you use MPP to write to a separate database and the send fails, the DB effect may have occurred while the message never reached the broker. Use an outbox/transaction strategy when business effects must be tied to event emission.

### 4.2. Delivery Mode, Priority, and TTL Are Producer QoS

If the template needs to apply delivery mode/priority/TTL, use the appropriate QoS configuration:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration
class JmsQosConfig {
    @Bean
    JmsTemplate jmsTemplate(ConnectionFactory factory) {
        JmsTemplate template = new JmsTemplate(factory);
        template.setExplicitQosEnabled(true);
        template.setDeliveryMode(DeliveryMode.PERSISTENT);
        template.setPriority(6);
        template.setTimeToLive(60_000L);
        template.setReceiveTimeout(2_000L);
        return template;
    }
}
```

The snippet above configures **all send calls through that bean**, not a single message. When declaring a custom `JmsTemplate` bean, Spring Boot may **back off** its template auto-configuration; `spring.jms.template.*` properties will not necessarily apply to this bean. Do not add this sample configuration alongside the auto-configured template example later unless specifically needed.

## 5. Spring Boot 3.x Example: Sending a JSON String and Receiving Synchronously

Use **one** starter matching your broker/protocol. For Artemis native CORE:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

For ActiveMQ Classic OpenWire, **replace** it with:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

The starters are managed by the Spring Boot BOM; do not manually mix an old `javax.jms` client into Spring Boot 3, which uses `jakarta.jms`.

Example `application.yml` for an external Artemis broker:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: ${BROKER_USER}
    password: ${BROKER_PASSWORD}
  jms:
    pub-sub-domain: false
    template:
      receive-timeout: 2s
```

Assume the test queue `lab.orders` is declared or the broker allows auto-create, and the user has send/receive permissions. If using Classic, switch to the `spring.activemq.*` namespace and OpenWire URI; **do not** include both starters.

### 5.1. Service: Using Default Converter and MPP

File `OrderMessageGateway.java`:

```java
package demo.springjms;

import java.util.Optional;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderMessageGateway {
    private static final String QUEUE = "lab.orders";

    private final JmsTemplate template;

    public OrderMessageGateway(JmsTemplate template) {
        this.template = template;
    }

    public void sendOrderCreated(String eventId, String orderId) {
        // Simple demo with controlled values;
        // production must use a JSON serializer, not arbitrary string concatenation.
        String json = "{\"eventId\":\"" + eventId
                + "\",\"orderId\":\"" + orderId + "\"}";

        template.convertAndSend(QUEUE, json, message -> {
            message.setStringProperty("eventType", "OrderCreated");
            message.setIntProperty("schemaVersion", 2);
            message.setStringProperty("eventId", eventId);
            message.setJMSCorrelationID(eventId);
            return message;
        });
    }

    public Optional<String> pollOrderCreated() {
        Object converted = template.receiveSelectedAndConvert(
                QUEUE,
                "eventType = 'OrderCreated' AND schemaVersion = 2");

        if (converted == null) {
            return Optional.empty();
        }
        if (!(converted instanceof String json)) {
            throw new IllegalStateException(
                    "Expected String, got " + converted.getClass());
        }
        return Optional.of(json);
    }
}
```

`receiveSelectedAndConvert` receives and filters with a selector; if no selector is needed:

```java
Object anyPayload = jmsTemplate.receiveAndConvert("lab.orders");
```

**Remember:** `receiveAndConvert` returns the payload, **not JMS headers/properties**. If the application needs `JMSCorrelationID` or `JMSMessageID` on the receiving side, use raw `receive`/listener with `Message` or an explicit metadata-mapping mechanism.

### 5.2. Running the Demo with ApplicationRunner

File `SpringJmsDemoApplication.java`:

```java
package demo.springjms;

import java.util.UUID;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class SpringJmsDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(SpringJmsDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner demo(OrderMessageGateway gateway) {
        return args -> {
            String eventId = UUID.randomUUID().toString();
            gateway.sendOrderCreated(eventId, "O-1001");
            gateway.pollOrderCreated().ifPresentOrElse(
                json -> System.out.println("Received " + json),
                () -> System.out.println("No matching message"));
        };
    }
}
```

With a lab queue that has no other consumers, the app sends JSON as a `TextMessage` and receives a `String`. This is an end-to-end conversion test; it is **not** a complete production consumer. If the queue has a backlog of other messages also matching the selector, those may be received first; to test each event precisely, select by unique `eventId`.

## 6. `receiveAndConvert` Is Polling: Timeout, Null, and Message Consumption

### 6.1. Receive Timeout Is Not Broker Liveness

```yaml
spring:
  jms:
    template:
      receive-timeout: 2s
```

| Result | Interpretation |
| --- | --- |
| `String` or object | `MessageConverter.fromMessage` converted the message |
| `null` | No message returned within the deadline (with standard converters) |
| `JmsException` | JMS error, selector error, conversion error, or connection error depending on context |
| Wrong object type | Receiving converter did not follow the expected contract |

By default `JmsTemplate` can wait **indefinitely**: `RECEIVE_TIMEOUT_INDEFINITE_WAIT = -1`. `receiveTimeout=0` means **no wait**, not indefinite wait. Set a finite receive timeout when polling from an HTTP request or a job with a deadline.

`null` **does not prove the broker is dead**; the queue might be empty, the selector might not match, or another consumer may have received the message. A custom converter can return `null` for a special payload, so do not rely on `null` as the sole business signal if the contract allows null.

### 6.2. Polling Consumes the Message, It Does Not Browse

`receiveAndConvert` creates a consumer, receives a JMS message, and passes it to the converter. With the default acknowledgment mode and synchronous receive, the message may already be **ACKed before caller business logic completes**:

```java
Object payload = jmsTemplate.receiveAndConvert("orders.created");
// If the DB call below fails, you cannot assume
// the broker will redeliver the message just received.
databaseService.apply(payload);
```

If conversion throws an exception **after receive**, the message may also already be ACKed depending on the session mode; test the specific failure mode. For business processing requiring reliable transactions/retries, use `@JmsListener` with listener container transaction setup or manage a transacted JMS session properly. Do not use auto-ack `receiveAndConvert` as a default reliable consumer solution.

`receiveAndConvert` reads only **one message per call**; it does not create a background subscriber daemon. If a `@JmsListener` runs on the same queue, the two act as competing consumers. Keep test queues separate from business queues.

### 6.3. When Should You Use Selected Receive?

If a queue carries multiple message types and metadata is properly attached:

```java
Object order = jmsTemplate.receiveSelectedAndConvert(
        "lab.orders",
        "eventType = 'OrderCreated' AND schemaVersion >= 2");
```

Selectors only filter permitted JMS headers/properties and cannot read an `orderId` that exists only in the JSON body. Non-matching messages remain in the queue; repeated polling with an overly narrow selector can build up a backlog.

## 7. DTO → JSON TextMessage via `MappingJackson2MessageConverter`

To have `convertAndSend` accept `OrderCreated` and `receiveAndConvert` return that exact DTO, use a JSON converter with type mappings. The following example uses **Spring Framework 6.x** with Jackson 2 and should not be mixed into the same context as the default converter demo in Section 5.

### 7.1. Model and Dependency

File `OrderCreated.java`:

```java
package demo.springjms;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalVnd) {
}
```

Add Jackson databind if not already included in the application:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
```

### 7.2. Explicit Converter and JmsTemplate Configuration

File `OrderJsonJmsConfig.java`:

```java
package demo.springjms;

import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.jms.ConnectionFactory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageConverter;
import org.springframework.jms.support.converter.MessageType;

@Configuration
public class OrderJsonJmsConfig {
    @Bean
    MessageConverter orderJsonConverter(ObjectMapper mapper) {
        MappingJackson2MessageConverter converter =
                new MappingJackson2MessageConverter();
        converter.setObjectMapper(mapper);
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("_type");
        converter.setTypeIdMappings(
                Map.of("order-created-v1", OrderCreated.class));
        return converter;
    }

    @Bean
    JmsTemplate jmsTemplate(
            ConnectionFactory factory,
            MessageConverter orderJsonConverter) {
        JmsTemplate template = new JmsTemplate(factory);
        template.setMessageConverter(orderJsonConverter);
        template.setReceiveTimeout(2_000L);
        return template;
    }
}
```

**Version note:** `MappingJackson2MessageConverter` fits Spring Framework 6.x / Jackson 2 examples. When upgrading to another framework/Jackson line, check which converter API is supported; do not force old classes onto newer dependencies. `_type` is a **JMS property** for converter type information, not automatically a business `schemaVersion`.

### 7.3. Sending and Receiving the DTO

```java
OrderCreated event =
        new OrderCreated("evt-1001", "O-1001", 125_000L);

jmsTemplate.convertAndSend("lab.orders.json", event, message -> {
    message.setStringProperty("eventType", "OrderCreated");
    message.setIntProperty("schemaVersion", 1);
    message.setStringProperty("eventId", event.eventId());
    message.setStringProperty("contentType", "application/json");
    return message;
});

Object converted = jmsTemplate.receiveAndConvert("lab.orders.json");
if (!(converted instanceof OrderCreated received)) {
    throw new IllegalStateException("Unexpected payload: " + converted);
}
System.out.println(received.orderId());
```

Verification points:

1. The raw body is a **JSON `TextMessage`**, not an `ObjectMessage`.
2. The converter attaches the `_type` property to map `order-created-v1` back to Java `OrderCreated`.
3. MPP runs after conversion, so it adds `eventId` and `eventType` without losing the JSON body.
4. Both ends must use compatible converters. If the receiver uses `SimpleMessageConverter`, the result is a **JSON String**.
5. Type mapping only resolves classes: schema changes require versioning and a backward-compatibility plan; never let external messages specify arbitrary Java class names to deserialize.

**Recommendation:** use stable metadata such as `schemaVersion` or `eventType` to route business handling; avoid relying on package/class names on the wire. In complex integrations, write a custom converter to enforce the schema contract.

## 8. Where Should Each Responsibility Live?

| Need | Tool | Do Not Confuse With |
| --- | --- | --- |
| Object → JMS body | `MessageConverter.toMessage` | `MessagePostProcessor` |
| JMS body → Object | `MessageConverter.fromMessage` | `@JmsListener` automatically decoding any JSON |
| Typed properties/correlation ID before send | `MessagePostProcessor` | Provider-level message ID |
| Target queue/topic | `JmsTemplate`, destination resolver | JMS selector |
| Selecting eligible messages on receive | JMS message selector | Parsing JSON body |
| Priority/TTL/delivery mode | Producer/`JmsTemplate` QoS | Setting `JMSExpiration` in MPP |
| Raw BytesMessage/custom message | `send(..., MessageCreator)` | Forcing DTOs through SimpleMessageConverter |
| Business/DB processing | Consumer/transaction boundary | MPP or auto-ack polling |

Raw binary example using `MessageCreator`:

```java
byte[] encoded = encodeBinaryPayload();
jmsTemplate.send("orders.binary", session -> {
    var message = session.createBytesMessage();
    message.writeBytes(encoded);
    message.setStringProperty("contentType", "application/x-protobuf");
    message.setIntProperty("schemaVersion", 3);
    return message;
});
```

Here `encodeBinaryPayload()` is an application-provided business codec, not a JMS API.

## 9. Verification and Common Pitfalls

### 9.1. Diagnostic Matrix

| Symptom | Cause | Check |
| --- | --- | --- |
| `convertAndSend(dto)` produces `ObjectMessage` | Using SimpleMessageConverter with a `Serializable` DTO | Inspect raw JMS message type; configure JSON converter |
| `receiveAndConvert` returns String instead of DTO | Receiver uses default converter | Check `JmsTemplate` and `MessageConverter` beans |
| `MessageConversionException` on receive | Malformed JSON, missing/unmapped `_type`, wrong body type | Browse raw message, verify type map/schema |
| Selector does not match message | Missing property or wrong type | Check MPP, `propertyExists`, `setIntProperty` |
| Poll hangs for a long time | Receive timeout not set | `spring.jms.template.receive-timeout` / `setReceiveTimeout` |
| Poll returns null | No matching message or taken by another consumer | Queue depth, selectors, active consumers |
| MPP runs but message not visible | Send/transaction not committed, wrong destination, or exception | Broker metrics, logs, transaction outcome |
| Wrong TTL | Used header setter instead of template QoS | `setExplicitQosEnabled`, `setTimeToLive` |
| Different `JMSMessageID` after send | Provider assigns ID on send | Inspect header of actually received message |
| DB fails after poll without redelivery | Auto-ack happened before business processing | Design proper listener/transaction |
| Boot YAML timeout has no effect | Custom `JmsTemplate` bean declared | Inspect actual bean and configure directly |
| Smoke test steals production messages | Called `receive` on shared queue | Separate test queue; use QueueBrowser if only inspecting |

### 9.2. Integration Test with Unique-ID Selector

Use `spring-boot-starter-test`, a running test broker, and **the default converter setup from Section 5**, without simultaneously enabling the JSON configuration from Section 7:

```java
package demo.springjms;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jms.core.JmsTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(properties = "spring.jms.template.receive-timeout=2s")
class SpringJmsRoundTripIT {
    @Autowired JmsTemplate template;

    @Test
    void roundTripTextWithProperties() {
        String eventId = UUID.randomUUID().toString();

        template.convertAndSend("lab.orders", "order:" + eventId,
                message -> {
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderCreated");
                    return message;
                });

        Object received = template.receiveSelectedAndConvert(
                "lab.orders", "eventId = '" + eventId + "'");

        assertEquals("order:" + eventId, received);
    }
}
```

This test only verifies **convert → MPP → send → receive → convert**; it does not prove broker persistence or business transactions. It requires a test queue with no competing consumers; otherwise the test can be flaky. If you declare a custom `JmsTemplate` bean, set the timeout directly on the bean since Boot properties may not be applied.

### 9.3. Inspecting Raw Messages Without Converting

```java
import jakarta.jms.Message;
import jakarta.jms.TextMessage;

Message raw = jmsTemplate.receive("lab.orders");
if (raw != null) {
    System.out.println(raw.getJMSMessageID());
    System.out.println(raw.getStringProperty("eventType"));
    System.out.println(raw instanceof TextMessage);
}
```

`receive` still **consumes the message**. If you only want to observe, use `QueueBrowser` or the broker console; do not confuse receiving with peeking.

## 10. Focused Practice Exercises

1. **Default conversion:** send `String`, `byte[]`, and `Map` to separate lab queues. Receive with `receiveAndConvert` and compare Java types/bodies.
2. **Properties after converter:** send a JSON `TextMessage` via `convertAndSend` with an MPP setting `eventType` and `schemaVersion`; use `receiveSelectedAndConvert` to receive it.
3. **Wrong property type:** change `setIntProperty("schemaVersion", 2)` to `setStringProperty("schemaVersion", "2")`. Observe that a numeric comparison selector no longer matches.
4. **Without MPP:** send the same JSON without `eventType`. The message may stay in the queue if the poller's selector does not match.
5. **Timeout:** test `receive-timeout=2s` and no-wait `0` on an empty queue. Confirm `null` does not mean the broker is down.
6. **Raw vs converted:** inspect the raw `TextMessage` and typed properties with `receive`; compare with the data returned from `receiveAndConvert`.
7. **Jackson converter:** switch to Section 7, send `OrderCreated`; verify the `TextMessage` has JSON and `_type`, and receive back the record.
8. **Type ID error:** send a message with an invalid `_type` or malformed JSON. Observe the conversion exception and check ack/transaction state on the test broker.
9. **QoS:** use a template with `setExplicitQosEnabled(true)`, TTL/priority; inspect the received message's headers. Do not set `JMSExpiration` in MPP.
10. **Competing consumers:** run a test `@JmsListener` on the same queue; observe that `receiveAndConvert` does not necessarily get the message once the listener takes it.

### Self-Check Questions

1. **Does MPP run before or after the converter?** — After `toMessage`, before `send`.
2. **Does `convertAndSend(dto)` serialize to JSON by default?** — No.
3. **When does `receiveAndConvert` return a DTO from a JSON TextMessage?** — When a matching converter is configured on the receiving side.
4. **Does `receiveAndConvert` returning null mean the broker is dead?** — No.
5. **Is `receiveAndConvert` a peek?** — No; it receives/consumes the message.
6. **Can a JMS selector read the JSON body directly?** — Not under standard JMS selectors.
7. **Should you set TTL in MPP using `JMSExpiration`?** — No; use producer QoS.
8. **Why shouldn't you write to the DB inside MPP?** — The hook runs before send and has no atomicity with the broker.
9. **When needing a special BytesMessage, which API fits?** — `send` with `MessageCreator` or a custom converter.
10. **Why not use auto-ack polling for critical DB processing?** — The message may already be ACKed before DB processing succeeds.

## 11. Implementation Checklist

- [ ] Choose a `MessageConverter` matching the contract and apply it consistently on both ends.
- [ ] Do not assume a `Serializable` DTO will be sent as JSON.
- [ ] Set typed metadata in `MessagePostProcessor`; do not parse the body in selectors.
- [ ] Do not force headers generated by the JMS provider on send.
- [ ] Configure priority/TTL/delivery mode properly through template/producer QoS.
- [ ] For polling, set a finite receive timeout, and handle `null` and converter errors.
- [ ] Distinguish `receive`, `receiveAndConvert`, and `QueueBrowser`.
- [ ] Do not let smoke tests compete with production consumers.
- [ ] When reliable processing is required, choose listener/session transactions instead of ad-hoc auto-ack polling.
- [ ] Verify the actual `JmsTemplate` bean when Spring Boot auto-config and custom config coexist.
- [ ] Test body types, JSON type mappings, selectors, headers/properties, and failure cases on a test broker.

## References

- [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): `JmsTemplate`, message converters, listeners, and transactions.
- [Spring Framework 6.2 API — JmsTemplate](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/jms/core/JmsTemplate.html): `convertAndSend`, `receiveAndConvert`, `receiveSelectedAndConvert`.
- [Spring Framework 6.2 API — MessagePostProcessor](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/jms/core/MessagePostProcessor.html): post-conversion callback contract.
- [Spring Framework 6.2 API — MappingJackson2MessageConverter](https://docs.spring.io/spring-framework/docs/6.2.0/javadoc-api/org/springframework/jms/support/converter/MappingJackson2MessageConverter.html): JSON conversion, type mappings.
- [Spring Boot — JMS Messaging](https://docs.spring.io/spring-boot/reference/messaging/jms.html): ActiveMQ Classic/Artemis starters and template auto-configuration.
