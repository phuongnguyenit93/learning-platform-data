# JmsTemplate and JmsMessagingTemplate in the Send/Receive Layer

> **Chapter:** Spring JMS  
> **Scope:** Java/Spring Boot applications sending and receiving messages through ActiveMQ Classic or Apache Artemis using **Jakarta Messaging** (`jakarta.jms`). This lesson focuses on the two abstractions `JmsTemplate` and `JmsMessagingTemplate`: send/receive APIs, payload/header conversion, provider configuration, resource management, and transaction boundaries. Examples use **Spring Boot 3.5.x / Spring Framework 6.2.x / Java 17**; Spring Framework 7 still includes both templates and adds the fluent `JmsClient`.

## 1. Two Abstraction Levels on Top of the Same JMS Provider

`JmsTemplate` and `JmsMessagingTemplate` are not two wire protocols. Both use `jakarta.jms.ConnectionFactory` and the corresponding broker client; they differ in **the object that the business layer operates on**.

```text
                       Business service / adapter
                                  │
                  ┌───────────────┴────────────────┐
                  ▼                                ▼
            JmsTemplate                     JmsMessagingTemplate
          jakarta.jms.Message              Spring Message<T>
           MessageCreator                  payload + headers
                  │                                │
                  │                    (delegates to JmsTemplate)
                  └───────────────┬────────────────┘
                                  ▼
                    jakarta.jms.ConnectionFactory
                                  │
                  Classic client      Artemis client
                    (OpenWire)             (Core)
                                  │
                             Queue / Topic
```

| Criterion | `JmsTemplate` | `JmsMessagingTemplate` |
|---|---|---|
| Package | `org.springframework.jms.core.JmsTemplate` | `org.springframework.jms.core.JmsMessagingTemplate` |
| Model | JMS `Message`, `Session`, `MessageCreator` | Spring `org.springframework.messaging.Message<T>` |
| Simple send | `convertAndSend("queue", payload)` | `convertAndSend("queue", payload)` |
| Send with metadata | `send(..., MessageCreator)` or `MessagePostProcessor` | `send("queue", MessageBuilder.withPayload(...).build())` |
| Synchronous receive | `receive` / `receiveAndConvert` | `receive` / `receiveAndConvert("queue", Target.class)` |
| Conversion | JMS `MessageConverter` | Spring Messaging converter + JMS message converter |
| Runtime exception | `org.springframework.jms.JmsException` hierarchy | `org.springframework.messaging.MessagingException` hierarchy |
| Best suited for | Working close to JMS headers/properties and Session callbacks | Services wanting a `Message<?>` envelope consistent with Spring Messaging |

**Both manage creating/closing the JMS resources required for a single operation.** They do not implement background consumers on their own, do not automatically provision required queues on the broker, and do not guarantee sending a message together with a DB transaction.

### Do Not Use Both Templates Mechanically

`JmsMessagingTemplate` is built on top of `JmsTemplate`. It adds the Spring Messaging layer with payload and headers, but when you need to interact with `jakarta.jms.Session`, `BytesMessage`, JMS correlation IDs, or message selectors, `JmsTemplate` is usually clearer. Choose **one primary abstraction per business flow**, and configure `ConnectionFactory` in one place.

## 2. Connecting ActiveMQ Classic or Artemis with Spring Boot

Spring Boot auto-configures `ConnectionFactory` and the templates when a valid starter is present. Both templates can be injected as shared beans; do not `new Connection` or `new JmsTemplate` on every send.

### 2.1. Choose One Starter, Do Not Mix Providers

**ActiveMQ Classic 6.x**:

```xml
<!-- Spring Boot dependency management manages the version. -->
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

**Apache Artemis 2.x** (alternative):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

The Classic client defaults to **OpenWire**; the Artemis client defaults to **Core**. Both clients may use `jakarta.jms`, but that does not mean you can switch brokers just by changing the URI when the listener does not support the protocol. With Spring Boot 3.x, a Jakarta client is required; do not mistakenly mix in the legacy `javax.jms` dependency from Classic 5.x.

### 2.2. `application.yml` for a Classic Application

```yaml
spring:
  activemq:
    broker-url: ${JMS_BROKER_URL:tcp://127.0.0.1:61616}
    user: ${JMS_BROKER_USER}
    password: ${JMS_BROKER_PASSWORD}
  jms:
    pub-sub-domain: false
    cache:
      session-cache-size: 5
    template:
      receive-timeout: 2s
```

`spring.activemq.broker-url` points to a separate broker; avoid accidentally using the Classic embedded broker when `activemq-broker` is added to the classpath. `pub-sub-domain: false` selects **queue** as the default destination type when resolving names. In production, fetch secrets from the deployment's secret management mechanism and do not commit passwords to Git.

### 2.3. `application.yml` for an Artemis Application

```yaml
spring:
  artemis:
    mode: native
    broker-url: ${JMS_BROKER_URL:tcp://127.0.0.1:61616}
    user: ${JMS_BROKER_USER}
    password: ${JMS_BROKER_PASSWORD}
  jms:
    pub-sub-domain: false
    cache:
      session-cache-size: 5
    template:
      receive-timeout: 2s
```

`mode: native` connects to a separately running broker over TCP. The actual queue/address must already exist, or the broker must have appropriate auto-create enabled and the user must have sufficient permissions; a Java queue name does not replace production provisioning procedures.

**Lifecycle:** Spring Boot typically wraps the native factory with `CachingConnectionFactory`, which reuses Connections/Sessions/Producers up to configured limits. Tuning cache or pool sizes requires measuring real load; do not create a new ConnectionFactory per HTTP request.

### 2.4. Manual Spring Framework Configuration Without Boot

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsMessagingTemplate;
import org.springframework.jms.core.JmsTemplate;

@Configuration(proxyBeanMethods = false)
public class TemplateConfig {
    @Bean
    JmsTemplate appJmsTemplate(ConnectionFactory cf) {
        JmsTemplate template = new JmsTemplate(cf);
        template.setReceiveTimeout(2_000L);
        return template;
    }

    @Bean
    JmsMessagingTemplate appMessagingTemplate(JmsTemplate appJmsTemplate) {
        return new JmsMessagingTemplate(appJmsTemplate);
    }
}
```

This is a **manual bean creation approach**, used only when not letting Boot auto-create the two beans or when intentionally replacing specific beans. The `JmsMessagingTemplate(JmsTemplate)` constructor reuses the base template's configuration. Avoid creating multiple templates of the same type without qualifiers and hitting `NoUniqueBeanDefinitionException`.

## 3. `JmsTemplate`: Sending Strings, JMS Headers, and Synchronous Receive

### 3.1. Using `convertAndSend` and `MessagePostProcessor`

```java
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@Component
public final class OrderTextGateway {
    private static final String QUEUE = "lab.spring.orders.raw";
    private final JmsTemplate jms;

    public OrderTextGateway(JmsTemplate jms) {
        this.jms = jms;
    }

    public void publish(String eventId, String payload) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }
        jms.convertAndSend(QUEUE, payload, message -> {
            message.setStringProperty("eventId", eventId);
            message.setJMSCorrelationID(eventId);
            return message;
        });
    }

    public String pollOnce() {
        Object received = jms.receiveAndConvert(QUEUE);
        if (received == null) {
            return null; // receiveTimeout elapsed without a message.
        }
        if (received instanceof String text) {
            return text;
        }
        throw new IllegalStateException(
            "Expected TextMessage, got " + received.getClass().getName());
    }
}
```

`convertAndSend` converts `String` to a JMS `TextMessage` using the default converter. `MessagePostProcessor` runs **after conversion but before send**, making it suitable for setting JMS properties/headers. `JMSCorrelationID` is a **standard header**; `eventId` is an **application property**. Setting both to the same value is an application convention, not a JMS requirement.

**The default `SimpleMessageConverter`** handles `String` ↔ `TextMessage`, `byte[]` ↔ `BytesMessage`, and `Map` ↔ `MapMessage`. Do not assume `convertAndSend(new OrderDto(...))` automatically produces portable JSON across all Java versions or brokers.

### 3.2. When You Need the `MessageCreator` Callback

```java
public void publishBinary(JmsTemplate jms, String eventId, byte[] bytes) {
    jms.send("lab.spring.binary", session -> {
        jakarta.jms.BytesMessage message = session.createBytesMessage();
        message.writeBytes(bytes);
        message.setStringProperty("eventId", eventId);
        return message;
    });
}
```

`MessageCreator` is invoked by Spring with a valid `Session` for **the current operation**. Do not retain the `session` or `MessageProducer` from the callback for later use; do not call `close()` or `commit()` inside the callback because they are managed by the template/transaction manager.

### 3.3. Synchronous Receive Methods

| Method | Result | When to use |
|---|---|---|
| `jms.receive("queue")` | `jakarta.jms.Message` or `null` | Need to read JMS headers/properties and message type |
| `jms.receiveAndConvert("queue")` | Converted Java payload or `null` | Only need the body |
| `jms.receiveSelected("queue", "eventId = 'abc'")` | JMS message matching selector | Only interested in one ID (must build a valid selector) |
| `jms.receiveSelectedAndConvert(...)` | Converted payload | Need selector + body |

Calling `receive()` on an HTTP request path can block threads; `JmsTemplate` defaults to **indefinite receive** if no timeout is set. `spring.jms.template.receive-timeout: 2s` causes an empty poll to return `null` after the timeout, which is **not** a broker error. Synchronous receive under `AUTO_ACKNOWLEDGE` does not automatically cover a database write occurring after `receive`; see the transaction section.

## 4. `JmsMessagingTemplate`: Spring `Message<T>` with Payload and Headers

`org.springframework.messaging.Message<T>` wraps **payload** and **headers** as an envelope. `JmsMessagingTemplate` converts the envelope to JMS and delegates the send/receive operation to `JmsTemplate`.

### 4.1. Sending an Envelope and Receiving Headers Back

```java
import java.util.Map;
import org.springframework.jms.core.JmsMessagingTemplate;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Component;

@Component
public final class OrderEnvelopeGateway {
    private static final String QUEUE = "lab.spring.orders.envelope";
    private final JmsMessagingTemplate messaging;

    public OrderEnvelopeGateway(JmsMessagingTemplate messaging) {
        this.messaging = messaging;
    }

    public void publish(String eventId, String payload) {
        Message<String> envelope = MessageBuilder.withPayload(payload)
            .setHeader("eventId", eventId)
            .setHeader("schemaVersion", "1")
            .build();
        messaging.send(QUEUE, envelope);
    }

    public void publishConverted(String eventId, String payload) {
        messaging.convertAndSend(
            QUEUE, payload, Map.of("eventId", eventId, "schemaVersion", "1"));
    }

    public Message<?> pollEnvelope() {
        return messaging.receive(QUEUE); // null if no message is available.
    }

    public String pollBody() {
        // This is a DIFFERENT receive call, consuming a different message.
        return messaging.receiveAndConvert(QUEUE, String.class);
    }
}
```

Example reading an envelope:

```java
Message<?> msg = gateway.pollEnvelope();
if (msg != null) {
    String eventId = (String) msg.getHeaders().get("eventId");
    Object payload = msg.getPayload();
    System.out.println("eventId=" + eventId +
        " payloadType=" + payload.getClass().getSimpleName());
}
```

`pollEnvelope` and `pollBody` are **two alternatives**, not two reads of the same message. Each call may consume a separate message. Custom headers such as `String`-typed `eventId` and `schemaVersion` are typically mapped to JMS properties. Do not assume arbitrary object/UUID headers or names with special characters will be transported intact; JMS property names and types have their own constraints.

### 4.2. Two Different `MessageConverter` Interfaces

```text
Spring Message<String>
  ├── payload = "ORDER_CREATED"
  └── headers = {eventId: "o-123", schemaVersion: "1"}
                       │
                       ▼
            MessagingMessageConverter
             ├── payload converter ─▶ JMS TextMessage
             └── header mapper      ─▶ JMS headers/properties
                       │
                       ▼
                   JMS provider
```

| Where configured | Interface | Responsibility |
|---|---|---|
| `JmsTemplate.setMessageConverter` | `org.springframework.jms.support.converter.MessageConverter` | `Object ⇄ jakarta.jms.Message` |
| `JmsMessagingTemplate.setMessageConverter` | `org.springframework.messaging.converter.MessageConverter` | Java payload ⇄ Spring Messaging representation |
| `JmsMessagingTemplate.setJmsMessageConverter` | `org.springframework.jms.support.converter.MessageConverter` | Spring `Message<?>` ⇄ JMS `Message`, defaults to `MessagingMessageConverter` |
| `MessagingMessageConverter` | `org.springframework.jms.support.converter` | Combines payload conversion and header mapping |

**Same interface name, different packages.** For simple Strings, the default converter is sufficient. For JSON DTOs, you must agree on the schema, version/type ID, and verify which converter is used on **both the send and receive paths**; do not assume the two templates configure converters identically in all customized setups.

Example **JMS JSON converter on Spring Framework 6.2** (optional, with compatible Jackson):

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.support.converter.MappingJackson2MessageConverter;
import org.springframework.jms.support.converter.MessageConverter;
import org.springframework.jms.support.converter.MessageType;

@Configuration(proxyBeanMethods = false)
class JmsJsonConfig {
    @Bean
    MessageConverter jmsMessageConverter() {
        MappingJackson2MessageConverter converter =
            new MappingJackson2MessageConverter();
        converter.setTargetType(MessageType.TEXT);
        converter.setTypeIdPropertyName("_type");
        converter.setTypeIdMappings(
            Map.of("OrderCreatedV1", OrderCreatedV1.class));
        return converter;
    }
}
```

`OrderCreatedV1` is a **project-defined** DTO, not a built-in Spring class. Spring Boot 3.5 can attach a JMS converter bean to the auto-configured `JmsTemplate`. When creating `JmsMessagingTemplate` manually or using a custom converter, **you must verify** that the envelope conversion path also uses appropriate type mappings. For Spring Framework 7, check the corresponding converter/Jackson API; the example above targets 6.2 compatibility. Avoid `ObjectMessage` for cross-language contracts and do not enable trust-all deserialization to work around classpath errors.

## 5. Configuration Knobs That Directly Affect Send/Receive

| Property | Purpose | Pitfall to avoid |
|---|---|---|
| `spring.jms.template.receive-timeout: 2s` | Timeout **waiting during synchronous receive** | Do not mistake it for a send timeout |
| `spring.jms.template.default-destination` | Destination when calling methods without a name | Do not set one vague default for every service |
| `spring.jms.template.time-to-live: 30s` | TTL for newly sent messages | Not a connection or send timeout |
| `spring.jms.template.delivery-mode: persistent` | Delivery mode on send | Requires a durable broker/queue to achieve desired durability |
| `spring.jms.template.qos-enabled: true` | Use QoS values specified by the template | May override provider defaults |
| `spring.jms.template.session.transacted` | Transacted session for standalone operations | Two separate calls do **not** automatically share the same local transaction |
| `spring.jms.cache.session-cache-size` | Reuse sessions per session type | Do not share a Session concurrently across threads |
| `spring.jms.pub-sub-domain` | Default queue/topic for the destination resolver | Do not confuse queue with topic |

Example setting fixed QoS for **one message type**:

```yaml
spring:
  jms:
    template:
      receive-timeout: 2s
      qos-enabled: true
      delivery-mode: persistent
      time-to-live: 30s
```

This TTL applies to sends via that template and is **not** suitable if the deadline varies per message. Do not call `setTimeToLive(...)` on a singleton `JmsTemplate` inside individual HTTP requests because shared configuration can be mutated by other threads. Use a dedicated template or per-call QoS sending mechanisms.

### Request/Reply with Timeout

Both templates support send-and-receive; the Spring Messaging version can convert the reply to a target type:

```java
String response = messaging.convertSendAndReceive(
    "lab.spring.requests", "PING", String.class);
if (response == null) {
    throw new IllegalStateException("Reply not received before timeout");
}
```

This requires an **actual responder** and permission to create temporary destinations; otherwise it waits until `receiveTimeout` or fails. Request/reply is a synchronous operation that can hold threads for a long time and should not be overused to turn asynchronous pipelines into multi-hop RPC chains.

## 6. Resource Lifecycle, Conversion Errors, and Template Limitations

- Templates are **shared Spring beans**, safe once configured and injected into multiple components. Do not retain a JMS `Session`/`MessageProducer` obtained from a callback for later use.
- `JmsMessagingTemplate` shares the underlying `JmsTemplate`/`ConnectionFactory`. Do not create a new factory per message just to instantiate a template.
- Template APIs typically translate checked JMS exceptions into **Spring runtime exceptions**; classify broker/protocol, conversion, authorization, and timeout errors at the service boundary. A send timeout may be **IN_DOUBT**—do not blindly retry by generating a new ID.
- `receiveAndConvert` is suited for conditional polling; for long-running consumers, use `@JmsListener` and listener containers to manage threads, rollback/recovery, and shutdown.
- A message received under `AUTO_ACKNOWLEDGE` does not automatically roll back if a subsequent DB/REST step fails; for atomic JMS receive/send, use transactions as described in Section 7.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot inject `JmsTemplate` | Missing starter/provider, auto-config not running | Check dependency tree and `ConnectionFactory` bean |
| Cannot connect to broker | Classic OpenWire vs Artemis Core client/acceptor mismatch | Align provider and protocol listener |
| `receiveAndConvert` always returns `null` | Empty queue, timeout, or another consumer took the message | Inspect broker queue metrics and target destination |
| `receive` hangs indefinitely | Receive timeout not configured | Set `spring.jms.template.receive-timeout` |
| Converter throws exception or returns wrong type | Default converter, schema, or type ID mismatch | Inspect raw JMS body and each converter's configuration |
| Some Spring headers missing in JMS | Unsuitable header type, ignored by mapper | Use String/primitive headers and check actual properties |
| TTL/priority has no effect | QoS config not enabled or overridden | Check `qos-enabled` and QoS used by provider |
| Retrying sends causes duplicates | Mistaking every send exception as unsent | Keep a stable `eventId` and enforce idempotency |

## 7. Receive–Process–Forward: Transactions That Templates Do Not Create Automatically

Two operations `jms.receiveAndConvert("input")` followed by `jms.convertAndSend("output", result)` are **not inherently atomic**. If the application crashes between them, the input may already be acknowledged without an output being sent.

To group JMS operations within **a single local transaction**, use Spring's `JmsTransactionManager` with the same `ConnectionFactory`:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.connection.JmsTransactionManager;

@Configuration(proxyBeanMethods = false)
class LocalJmsTxConfig {
    @Bean("jmsTransactionManager")
    JmsTransactionManager jmsTransactionManager(ConnectionFactory cf) {
        return new JmsTransactionManager(cf);
    }
}
```

```java
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderRelay {
    private final JmsTemplate jms;

    public OrderRelay(JmsTemplate jms) {
        this.jms = jms;
    }

    @Transactional("jmsTransactionManager")
    public boolean moveOne() {
        Object body = jms.receiveAndConvert("lab.spring.orders.input");
        if (body == null) {
            return false;
        }
        jms.convertAndSend("lab.spring.orders.output", body);
        return true;
    }
}
```

For the transaction to take effect, the call to `moveOne()` must go **through the Spring proxy**, the manager must actually be used, and the operations must use **the same ConnectionFactory** as the manager so `JmsTemplate` obtains the thread-bound Session. The manager commits both input and output when the method succeeds, and rolls back if an exception matches the rollback rules. **Merely setting `spring.jms.template.session.transacted=true` and calling two methods outside a Spring transaction does not guarantee they share the same Session.**

Do not assume an unqualified `@Transactional` will select the right manager when a `DataSourceTransactionManager` is also present. Specify `jmsTransactionManager` explicitly as shown above; a local JMS transaction **does not cover the database**. If you need DB + JMS consistency, use a transactional outbox / idempotent consumer or properly configured XA/JTA. When a commit loses its response, the transaction state may still remain **indeterminate**, even with Spring.

## 8. Verifying Both Templates Against a Lab Broker

### 8.1. Preparation

- Start **one Classic or Artemis broker** dedicated to the lab; pick **one** starter and configure the matching URI/protocol.
- Provision the queues `lab.spring.orders.raw` and `lab.spring.orders.envelope`. For Artemis, confirm the address/queue exists or auto-create is permitted, and the user has send/consume permissions.
- Stop any other `@JmsListener`/consumers on these two queues during testing so they do not compete for messages.
- Set `receive-timeout: 2s`; do not run experiments on queues containing real business data.

### 8.2. Simple Integration Test

Add `spring-boot-starter-test` via the Spring Boot BOM; in the Spring Boot application containing both gateways above:

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.messaging.Message;

@SpringBootTest
class SpringJmsGatewayIT {
    @Autowired OrderTextGateway raw;
    @Autowired OrderEnvelopeGateway envelope;

    @Test
    void jmsTemplateRoundTrip() {
        String eventId = "raw-" + UUID.randomUUID();
        raw.publish(eventId, "ORDER_A");
        assertThat(raw.pollOnce()).isEqualTo("ORDER_A");
    }

    @Test
    void messagingTemplateRoundTrip() {
        String eventId = "env-" + UUID.randomUUID();
        envelope.publish(eventId, "ORDER_B");
        Message<?> received = envelope.pollEnvelope();
        assertThat(received).isNotNull();
        assertThat(received.getPayload()).isEqualTo("ORDER_B");
        assertThat(received.getHeaders().get("eventId")).isEqualTo(eventId);
    }
}
```

**Test limitations:** `@SpringBootTest` only starts the Spring context; it **does not guarantee an external broker is running**. Test infrastructure must start the broker and wait until it is ready; use empty lab queues or per-run dedicated queues to avoid picking up unrelated messages. Never purge queues that may contain other people's messages. This lesson provides sample code that has not been executed during Markdown authoring.

### 8.3. Required Test Matrix

| Test | Operation | Expected Result |
|---|---|---|
| Simple payload | `JmsTemplate.convertAndSend` String | Receives exact `TextMessage`/String |
| Spring envelope | `JmsMessagingTemplate.send` with headers | Receives exact payload and `eventId` |
| Empty queue | Call `receiveAndConvert` | Returns `null` after roughly 2 seconds |
| Wrong provider | Classic client connecting to Core-only acceptor | Handshake/connection error |
| Mismatched converter | Send DTO without configured serializer | Exception/wrong type conversion; must fix converter |
| Disconnected send | Cut network during publish | Exception, but outcome may be **IN_DOUBT**; do not assert message does not exist |
| JMS rollback | Throw exception after sending output in `OrderRelay` | Input can be redelivered; output is not committed |

## 9. Abstraction Selection Checklist

| Requirement | Preferred Choice |
|---|---|
| Send/receive String, byte[], JMS headers/properties | `JmsTemplate` |
| Need `MessageCreator`/`MessagePostProcessor`/`SessionCallback` | `JmsTemplate` |
| Service API uses Spring `Message<T>` and custom headers | `JmsMessagingTemplate` |
| Receive payload with target type `receiveAndConvert("queue", Type.class)` | `JmsMessagingTemplate`, with matching converter |
| Long-running asynchronous consumer | `@JmsListener` and listener container |
| Framework 7 wanting the new fluent API | Also consider `JmsClient`, no need to remove both templates |

**Acceptance criteria:** JMS provider dependency matches Classic/Artemis; template beans share the factory; send/receive body matches; Spring headers map to JMS properties; polling has a timeout; payload converter is explicitly configured; two separate calls are never assumed to share a transaction.

**Conclusion:** `JmsTemplate` operates close to the JMS API and fits when you need fine-grained control over messages, selectors, and callbacks. `JmsMessagingTemplate` adds Spring `Message<T>` with payload/headers, which is convenient when the service layer already uses Spring Messaging. Both **share the same JMS foundation** and do not replace broker reliability, transactions, or idempotency.

## Official Documentation

1. [Spring Framework 6.2 — Using Spring JMS](https://docs.spring.io/spring-framework/reference/6.2/integration/jms/using.html): `JmsTemplate`, `JmsMessagingTemplate`, resource lifecycle, and thread safety.
2. [Spring Framework 6.2 — Sending a Message](https://docs.spring.io/spring-framework/reference/6.2/integration/jms/sending.html): `MessageCreator`, `MessagePostProcessor`, converters, and request/reply.
3. [Spring Framework — Receiving a Message](https://docs.spring.io/spring-framework/reference/integration/jms/receiving.html): synchronous receive, `receiveTimeout`, and `@JmsListener`.
4. [Spring Framework 6.2 Javadoc — JmsTemplate](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/jms/core/JmsTemplate.html): `convertAndSend`, `receiveAndConvert`, QoS, and timeout.
5. [Spring Framework 6.2 Javadoc — JmsMessagingTemplate](https://docs.spring.io/spring-framework/docs/6.2.5/javadoc-api/org/springframework/jms/core/JmsMessagingTemplate.html): `send`, `receiveAndConvert`, and JMS message converters.
6. [Spring Boot 3.5 — JMS](https://docs.spring.io/spring-boot/3.5/reference/messaging/jms.html): Classic/Artemis starters, template beans, and listeners.
7. [Spring Boot 3.5 — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): `spring.jms.template.*`, `spring.activemq.*`, and `spring.artemis.*`.
