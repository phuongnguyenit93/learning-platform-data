# Java Serialization Risks and Deserialization Allowlists in Spring AMQP

When using **RabbitMQ with Spring AMQP**, an application can send objects via `RabbitTemplate` and receive objects via `@RabbitListener`. However, Java objects cannot travel over the network as-is: the publisher must **convert the object into bytes** (*serialization*), and the consumer must **read the bytes and reconstruct the data** (*deserialization*).

If **Java native serialization** is used with `Serializable` objects, deserialization can construct a complex object graph and trigger unintended behavior. When a consumer receives data from a source that is not fully trusted, this becomes a critical security boundary that must be tightly controlled. Spring AMQP provides mechanisms to restrict which classes may be deserialized; even so, for inter-service message contracts, a simpler and easier-to-control choice is typically **JSON or a format with an explicit schema**, mapped into well-defined data types.

This lesson is part of the **Data Conversion** chapter. You will learn the payload path, Java deserialization risks, the purpose of allowlists, how to choose a converter, how to handle invalid messages, and how these relate to retries, dead-lettering, delivery confirmations, and observability.

After studying this lesson, you will be able to:

- Explain why `Serializable` and Java object deserialization carry security risks.
- Recognize scenarios where Spring AMQP may perform Java object deserialization.
- Establish the principle of **allowing only controlled data types**, understanding the limits of allowlists.
- Produce and consume JSON messages mapped to explicit types, avoiding arbitrary class instantiation from sender-supplied metadata.
- Design **poison message** handling and verify it before going to production.

## 1. Where Does Serialization Sit in the RabbitMQ Path?

RabbitMQ AMQP 0-9-1 routes messages based on **exchanges, routing keys, and bindings**. The broker generally treats the body as raw bytes and does not instantiate Java objects to perform routing. It is **the publisher and consumer** that decide how content is represented and read.

```mermaid
flowchart LR
    A["Java publisher<br/>OrderCreatedEvent"] --> S["MessageConverter<br/>serialize"]
    S --> M["AMQP Message<br/>byte[] body + properties"]
    M --> E["RabbitMQ exchange"]
    E --> Q["RabbitMQ queue"]
    Q --> D["MessageConverter<br/>deserialize"]
    D --> C["Java consumer<br/>@RabbitListener"]
```

A Spring AMQP message has two key parts:

| Component | Example | Meaning |
| --- | --- | --- |
| `body` | Bytes of JSON or a Java-serialized object | Actual content transmitted |
| `contentType` | `application/json`, `text/plain`, `application/x-java-serialized-object` | Hint telling the converter how to read the body |
| `contentEncoding` | `UTF-8` | Encoding convention for text data |
| `type`, `messageId`, `correlationId` | `order.created`, `evt-1001` | Classification, tracing, message correlation |
| `headers` | `schemaVersion=1` | Additional metadata supplied by the application |

**`contentType` is merely metadata**, not a trustworthy authentication mechanism. A buggy or compromised publisher can send a body that does not match the declared type. The consumer must validate payloads within an appropriate trust boundary.

### 1.1. Three Common Sending Patterns

| Sending approach | Conversion mechanism | What to control |
| --- | --- | --- |
| `RabbitTemplate.send(exchange, key, Message)` | Application already built the body bytes and `MessageProperties` | Payload type and consumer-side parsing limits |
| `RabbitTemplate.convertAndSend(exchange, key, Object)` | `MessageConverter` builds a `Message` from the object | Converter may use Java serialization, JSON, or another mechanism |
| `@RabbitListener` receiving a Java object | Listener adapter/converter maps message to method parameter | Untrusted data must never instantiate an arbitrary object graph |

Therefore, changing a converter means **changing the data contract** between publisher and consumer. Both sides must agree on format, schema, and accepted data types.

## 2. How Does Java Native Serialization Differ from JSON?

**Java native serialization** uses APIs such as `ObjectOutputStream` and `ObjectInputStream` to write/read a Java object graph. A class typically implements `java.io.Serializable` to opt into this mechanism.

Example describing a class that could be sent via Java native serialization:

```java
import java.io.Serializable;

public class LegacyOrderEvent implements Serializable {
    private static final long serialVersionUID = 1L;

    private String orderId;
    private String eventType;

    public String getOrderId() { return orderId; }
    public String getEventType() { return eventType; }
}
```

Having `serialVersionUID` provides partial serialization compatibility across class versions; **it does not make the byte stream safe**, does not replace data validation, and does not resolve classpath mismatches on the consumer.

### 2.1. The Problem Is More Than "Reading Wrong Data"

When deserializing Java objects, the runtime may instantiate many objects, invoke special serialization hooks/methods, and follow internal graph references. If dangerous class chains or behaviors (*gadget chains*) exist on the classpath, crafted payloads can exploit that process.

Risk categories to recognize:

| Risk | Mechanism or Consequence |
| --- | --- |
| **Unintended behavior execution** | An object graph built from untrusted data can trigger hooks/gadgets in libraries present on the classpath; depending on the environment, consequences can be as severe as code execution |
| **Denial of Service (DoS)** | Deeply nested data, excessive object references, or oversized payloads exhaust CPU, RAM, or parse time |
| **Classpath coupling** | Consumer must possess compatible Java classes; changing library/class versions can break deserialization |
| **Internal structure leakage** | Java serialization bytes expose internal type/class details, coupling the message contract to implementation details |
| **Poor cross-language compatibility** | Consumers written in Go, Python, Node.js, etc. cannot easily process Java's object serialization format |
| **Business errors from forged data** | Even when deserialization succeeds, object fields still require validation and authorization checks |

Standard Java or third-party library classes are not inherently "malicious." The issue is that **a chain of legitimate classes can be abused when fed untrusted input**, with vulnerability depending on the exact version, runtime, and libraries on the classpath.

### 2.2. Why Does an Internal Broker Still Carry Risk?

Never assume every message in RabbitMQ is trustworthy solely because the broker runs on an internal network:

- Another producer might send the wrong format by mistake.
- RabbitMQ credentials might be leaked or publish permissions granted too broadly.
- Messages sitting in a retry queue/DLQ might be replayed after a new deployment.
- Third-party integration components might emit data at a lower trust level.
- When replaying old messages, the consumer's schema and classpath may have changed.

**Scoping RabbitMQ permissions by vhost/exchange, TLS, and authentication are necessary protective layers**, but they do not replace consumer-side deserialization controls.

## 3. When Can Spring AMQP Trigger Java Deserialization?

In the Spring Rabbit ecosystem, `SimpleMessageConverter` is commonly used for simple data types. It can handle:

- `String`: sent as bytes according to encoding and a text `contentType`.
- `byte[]`: sent as raw byte body.
- `Serializable`: uses Java object serialization when converting objects supporting that interface.

When a message carries a `contentType` such as **`application/x-java-serialized-object`**, a converter capable of deserializing Java objects may take the corresponding deserialization path. `SerializerMessageConverter` is another converter to audit when an application uses Java serialization or custom serializers.

```mermaid
flowchart TD
    IN["Incoming AMQP message"] --> CT{"Content type<br/>and configured converter"}
    CT -->|"text/plain"| TXT["Decode text by charset"]
    CT -->|"application/json"| JSON["JSON converter or parser<br/>mapped to fixed type"]
    CT -->|"application/x-java-serialized-object"| JAVA["Java object deserialization<br/>if permitted by converter"]
    CT -->|"unknown / octet-stream"| RAW["Keep byte[] or reject<br/>per app contract"]
    JAVA --> CHECK["Allowed-class controls<br/>+ resource limits"]
```

**This does not mean RabbitMQ executes Java objects.** The danger lies on the Java client side when a converter or application code actively opens a deserialization stream. Calling `new ObjectInputStream(...).readObject()` directly must likewise be controlled, even though it bypasses Spring's converter.

Some converters include version-specific protections such as **allowed-list patterns** (*allowed list patterns*) of classes permitted for deserialization. Exact property names or APIs must be verified against the Spring AMQP documentation for the **exact version** your project uses.

## 4. Restricting Deserializable Classes: Allowlists

An allowlist answers the question: **which classes are permitted to appear inside Java-serialized data when the consumer reconstructs objects?** It is a safer choice than trusting every class simply because it is on the classpath.

### 4.1. Minimal Permission per Contract

Suppose a legacy system must consume `LegacyOrderEvent`. Configuration principles:

```text
Valid business object:
  com.example.orders.contract.LegacyOrderEvent

Supporting classes genuinely needed in the graph:
  specific classes audited against actual payload structures

Not accepted:
  arbitrary classes outside the contract
  classpath-wide wildcards
  classes specified solely by a publisher-supplied header
```

In Spring AMQP, when using a converter that supports a deserialization allowlist, configure **`allowedListPatterns`** for the permitted classes and test both allowed and disallowed cases. Some versions provide APIs like `setAllowedListPatterns(...)` or `addAllowedListPatterns(...)`; check the Javadoc for your specific converter rather than assuming the same API across all versions.

Key rules:

1. **Start from the smallest set of classes** the message genuinely needs.
2. Prefer narrow contract class/package names; avoid broad patterns such as `*` or all internal packages.
3. Account for nested classes in the serialized object graph; a valid object might contain collections or standard types.
4. Test messages from legitimate producers and **deliberately test disallowed classes**.
5. Whenever modifying DTOs or libraries, re-evaluate the allowlist as part of the data contract review process.

### 4.2. Never Enable "Trust All" to Fix Production Errors

Spring AMQP versions supporting Java deserialization may offer a mechanism to bypass class restrictions, such as the `SPRING_AMQP_DESERIALIZATION_TRUST_ALL` environment variable or `spring.amqp.deserialization.trust.all` system property.

**Never enable trust-all in production** simply because a consumer hits an exception reading a new message. Doing so expands the trust boundary to every class on the classpath and can mask an unaligned format or schema between producer and consumer.

Instead:

- Verify whether the publisher is sending the agreed contract.
- Check `contentType`, body, and the converter configured on the consumer.
- Verify the classes actually required belong in the allowlist; check for nested serialized objects.
- If legacy data is no longer compatible, build a controlled migration step or adapter.
- Prefer eliminating Java native serialization when designing new contracts.

### 4.3. An Allowlist Is a Defense Layer, Not Absolute Immunity

Even when a class is on the allowlist, the deserialized object **still needs validation**. An allowed class could hold absurd values, excessive volume, or unsafe object-construction behavior if its code is not hardened.

Additional safeguards include limits on message size, element count, graph depth, reference count, timeouts, and CPU/RAM budgets. For Java serialization, the JDK provides **serialization filters (`ObjectInputFilter`)** to constrain types and graph limits contextually; verify that the filter actually applies to the deserialization path in use.

**DoS does not require a gadget chain.** A payload containing allowed structures that are excessively large can still slow down or crash the application via out-of-memory errors.

## 5. Difference Between Java Serialization Allowlists and JSON Trusted Packages

These two concepts are easily confused because both involve class names.

| Mechanism | When applied? | What does it block? |
| --- | --- | --- |
| **Java deserialization allowlist** | When the converter reads a Java-serialized byte stream | Classes outside the allowed set inside the Java object graph |
| **JSON type mapper trusted packages** | When the JSON converter uses type metadata to select a Java class | Untrusted packages/classes mapped from metadata |
| **Deserializing JSON into a fixed DTO** | Code explicitly supplies the target class, e.g., `OrderCreatedEvent.class` | Prevents the message from choosing arbitrary Java classes; data validation is still required |
| **Schema validation** | During or after parsing the payload | Missing fields, wrong types, business constraint violations |

A JSON converter such as `Jackson2JsonMessageConverter` (in Spring AMQP versions using that name) can inspect type headers and a type mapper. Other versions may use newer converter class names. Therefore, distinguish:

- **JSON parser** reads JSON content into Java objects according to the contract.
- **Type mapping** may use sender-provided type information if configuration allows it.
- **Java native serialization** reads a byte stream via Java Object Serialization, which is a completely different format.

Configuring trusted packages on a JSON converter **does not replace** an allowlist if another part of the application still uses `ObjectInputStream` or a Java serialization converter.

### 5.1. Restrict Sender-Controlled Type Metadata

For business events, use explicit, scoped DTO classes:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        int schemaVersion
) {}
```

The consumer reads the payload as **`OrderCreatedEvent.class`**. That way, the sender cannot arbitrarily dictate a Java class simply via a header like `__TypeId__`. With Jackson, do not enable broad default typing or polymorphic deserialization for untrusted data, especially when the type identifier arrives from the message.

This is a general rule: **accepted data types are decided by the consumer and the approved contract**, not by an open-ended request from the payload.

## 6. Safer Example: Sending and Receiving JSON with an Explicit DTO

This example uses the JSON format and parses into a fixed DTO. To avoid relying on converter APIs that vary across Spring AMQP generations, we explicitly use `ObjectMapper` for JSON and send a `Message` containing a byte body via `RabbitTemplate.send(...)`.

Assume the project has Spring AMQP and Jackson, with `RabbitTemplate`, `@RabbitListener`, broker connection, and vhost permissions configured. The code below targets Java 17+.

### 6.1. Defining the Contract

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        int schemaVersion
) {}
```

In real systems, add the required business fields and validation. The event ID must stay **stable when resending the same event** to support consumer idempotency.

### 6.2. Declaring Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";
    public static final String KEY = "order.created";

    @Bean
    public TopicExchange eventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue eventsQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding eventsBinding(
            Queue eventsQueue,
            TopicExchange eventsExchange) {
        return BindingBuilder.bind(eventsQueue)
                .to(eventsExchange)
                .with(KEY);
    }
}
```

`RabbitAdmin` can declare these topology beans when configured appropriately. Queues, exchanges, and bindings only exist within the **connection's virtual host**. Ensure both producer and consumer connect to the same vhost with an account holding the required permissions.

### 6.3. Publisher: Serializing DTO to JSON Bytes and Sending Message

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public OrderEventPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    public void publishCreated(OrderCreatedEvent event)
            throws JsonProcessingException {
        byte[] json = objectMapper.writeValueAsBytes(event);

        Message message = MessageBuilder.withBody(json)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding(StandardCharsets.UTF_8.name())
                .setType("order.created")
                .setMessageId(event.eventId())
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setHeader("schemaVersion", event.schemaVersion())
                .build();

        rabbitTemplate.send(
                OrderMessagingConfig.EXCHANGE,
                OrderMessagingConfig.KEY,
                message);
    }
}
```

Here, the body is JSON produced by `ObjectMapper`, not bytes from `ObjectOutputStream`. `contentType=application/json` accurately describes the format, while `messageId` and `schemaVersion` assist contract verification.

**Returning from `send(...)` does not mean the broker persisted the message durably or that the consumer finished processing.** When confirmation is needed, the publisher must handle publisher confirms/returns per the appropriate Spring AMQP configuration.

### 6.4. Consumer: Rejecting Invalid Formats, Parsing to the Exact Type

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {
    private final ObjectMapper objectMapper;

    public OrderCreatedConsumer(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @RabbitListener(queues = OrderMessagingConfig.QUEUE)
    public void onMessage(Message incoming) throws IOException {
        MessageProperties props = incoming.getMessageProperties();

        if (!MessageProperties.CONTENT_TYPE_JSON
                .equals(props.getContentType())) {
            throw new IllegalArgumentException(
                    "Unsupported content type: " + props.getContentType());
        }

        OrderCreatedEvent event = objectMapper.readValue(
                incoming.getBody(), OrderCreatedEvent.class);

        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Invalid event contract");
        }

        // In a real application, record the event ID/idempotency within the
        // business data transaction before completing the listener.
        System.out.println("Handle order: " + event.orderId());
    }
}
```

Key point: the consumer **never deserializes an arbitrary Java object**. It reads JSON into `OrderCreatedEvent.class` and then checks constraints. For overly large payloads, add **a size check before parsing** and configure appropriate parser limits.

To use `@RabbitListener` directly with a DTO parameter, you can configure a controlled JSON `MessageConverter`. In that case, explicitly verify the converter on the listener container, the type mapper, and the trusted-packages rules for your Spring AMQP version. This example uses `Message` to make the deserialization boundary explicit.

### 6.5. RabbitMQ Connection Configuration

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
```

This configuration assumes the `/orders` vhost already exists. In Spring's listener container `AUTO` mode, an ACK is sent after the listener succeeds according to container policy. It is not the AMQP protocol's `autoAck=true`.

When the listener throws an error due to malformed JSON or an unsupported schema, retry, requeue, or DLX routing behavior **depends on error-handling configuration**, not solely on `ObjectMapper`. In reliable systems, define an explicit policy for data that **cannot be fixed by retrying**.

## 7. What If Legacy Java Serialization Must Be Maintained?

Not every system can switch formats overnight. If legacy producers/consumers rely on Java serialization, design a transitional phase that narrows the attack surface.

### 7.1. Isolate the Legacy Ingestion Path

Instead of allowing every listener to read every message format:

1. Use **dedicated queues/vhosts** for legacy messages where feasible, restricting which publishers can write to them.
2. Separate legacy listeners from services handling new data; strip unnecessary libraries from the deserializing component's classpath.
3. Accept only the expected `contentType`; check payload size and origin before invoking the converter.
4. Enforce a **class allowlist** on converters capable of Java deserialization; never enable trust-all.
5. Validate the reconstructed object, including required fields, lengths, and business invariants.
6. Set retry limits and route invalid messages to a DLQ/quarantine for inspection.
7. Establish a migration roadmap for publishers to emit JSON/new schemas, consumers to support both versions during a controlled transition, and then retire legacy serialization.

### 7.2. Never Check Safety by "Test-Deserializing" First

Do not take an untrusted message, call `ObjectInputStream.readObject()`, and only afterward check whether the class is on the allowlist. **By the time you inspect the instantiated object, dangerous behavior may already have executed.**

Class restrictions must be enforced **during deserialization** inside the converter or serialization filter. Post-deserialization inspection is a supplementary check, never a substitute for pre-instantiation filtering.

### 7.3. Enforce Resource Limits

Set size, depth, and reference limits at the appropriate layer, cap raw message size before parsing, and bound processing time. For example, a permitted structure containing millions of elements can still cause a DoS.

Note that the JVM's `ObjectInputFilter` and Spring's class allowlist can be **two separate mechanisms**; verify that they work together properly in your exact runtime, library versions, and conversion path. No sample list of pattern strings replaces testing with real payloads.

## 8. Handling Poison Messages, Retries, and Dead-Lettering

A **poison message** is a message that repeatedly fails processing due to invalid format, schema, or content. Infinite retries generally cannot cure it.

```mermaid
flowchart TD
    Q["Queue receives order.created"] --> L["Listener receives Message"]
    L --> VALID{"Format, schema,<br/>and limits valid?"}
    VALID -->|"Yes"| HANDLE["Idempotent business<br/>processing"]
    HANDLE --> OK{"Succeeded?"}
    OK -->|"Yes"| ACK["ACK"]
    OK -->|"Transient error"| RETRY["Bounded retry + backoff"]
    VALID -->|"No"| DLX["Reject without requeue<br/>to DLX/quarantine if configured"]
    RETRY -->|"Attempts exhausted"| DLX
    RETRY -->|"Retry"| L
```

| Error Type | Example | Appropriate Handling |
| --- | --- | --- |
| **Contract error** | Sending Java-serialized bytes to a JSON-only queue; unknown schema version | Reject, record, quarantine/DLQ; do not hot-retry |
| **Validation error** | Missing `orderId`, payload exceeds limit | Reject per policy; do not log sensitive payloads |
| **Transient error** | Database or external service interruption | Bounded retry with backoff; manage ACK/requeue |
| **Programming bug** | Null pointer or incomplete enum handling | Investigate and fix code; avoid infinite loops |
| **Duplicate message** | Publisher resend or consumer redelivery | Idempotency via event ID/business key |

For a message to actually reach a DLQ, the main queue must have a **dead-letter exchange and matching binding** (or an explicit quarantine mechanism). Simply throwing an exception from a listener **does not automatically guarantee** the message went to a DLQ; the default error handler, retry interceptor, and requeue policy dictate the final outcome.

For conversion exceptions, failures may occur **before the `@RabbitListener` method is invoked**, especially when the listener accepts a DTO instead of `Message`. Configure container-level error handlers and observability to capture errors at the right layer, rather than putting a `try/catch` inside the listener method and assuming it covers all deserialization errors.

**Do not handle untrusted messages by adding classes to the allowlist every time an exception appears.** Verify origin, contract, and necessity before relaxing restrictions.

## 9. Hands-On Verification of Deserialization Boundaries

Below are experiments you can run in a dedicated learning RabbitMQ environment. Each experiment should observe **publish, routing, conversion, consumer ACK, and DLQ** as distinct stages.

### 9.1. Scenarios to Test

| Scenario | Input / Action | Expected Outcome |
| --- | --- | --- |
| **Valid JSON** | Send `OrderCreatedEvent` version 1 with `contentType=application/json` | Listener parses into fixed DTO, validates, and processes |
| **Invalid content type** | JSON body with `contentType=application/x-java-serialized-object` | JSON-only consumer rejects before invoking Java deserialization |
| **Malformed JSON** | Body missing closing JSON brace | Parser fails; invalid-message policy takes effect |
| **Unknown schema** | `schemaVersion=999` | Consumer rejects unsupported contract |
| **Missing required field** | Blank `orderId` | Validation fails |
| **Allowed Java-serialized class** | Valid legacy message matching a narrow allowlist | Parsed only by the controlled legacy listener |
| **Disallowed Java-serialized class** | A class outside the allowlist sent to the legacy listener | Deserialization blocked inside converter |
| **Oversized / deeply nested message** | Payload exceeding configured limits | Rejected or quarantined per configured limits without exhausting memory |
| **Redelivery** | Consumer crashes after side effect before ACK | Idempotency prevents executing business action twice |

### 9.2. Observing RabbitMQ

Select the right virtual host, such as `/orders`, then inspect topology and backlog:

```bash
rabbitmqctl list_exchanges -p /orders name type
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

In the Management UI, monitor queue depth, unacked messages, redeliveries, and DLQs. Keep in mind that broker metrics **do not reveal every reason an application rejected deserialization**; consumer-side logs and metrics are required to see conversion/validation errors. Never dump entire Java-serialized byte streams or bodies containing personal data into logs just for debugging.

### 9.3. Common Troubleshooting Symptoms

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| `InvalidClassException` on legacy payload | Blocked class, incompatible class version, or mismatched `serialVersionUID` | Inspect stack trace safely, class allowlist, and producer/consumer versions |
| `ClassNotFoundException` | Consumer lacks a class referenced by the byte stream | Check contract and classpath; avoid dynamically loading classes from external data |
| JSON parse error even though body is readable | Schema or content type mismatch | Inspect payload, type mapping, encoding, and converter |
| Listener is never called | Exception occurred in converter before method dispatch | Check listener container error handler and converter |
| Message processed repeatedly | Listener retry/requeue or publisher resend | Check event ID, ACK, retry policy, and DLQ |
| No messages appear in DLQ | DLX not declared, wrong binding, or error is triggering requeue | Check queue arguments/policies, error handling, and routing |
| Spike in CPU/RAM upon receiving payload | Oversized payload, deep nesting, or too many objects | Enforce size/depth limits, inspect metrics, check consumer configuration |

## 10. Data Conversion Design Checklist

- [ ] Choose an explicit wire format: JSON or controlled schema-backed serialization for new contracts.
- [ ] Identify which converter is actually active on `RabbitTemplate` and the listener container.
- [ ] Do not allow Java native deserialization by default from arbitrary queues or publishers.
- [ ] If legacy serialization must remain, enforce a **narrow class allowlist** at the deserialization boundary and never enable trust-all.
- [ ] Distinguish a Java deserialization allowlist from JSON trusted packages/type mappers.
- [ ] Prefer concrete DTOs; never allow the sender to choose arbitrary Java classes via headers.
- [ ] Enforce appropriate limits on body size, depth/element count, and parsing resources.
- [ ] Validate schema and business fields after reading the body.
- [ ] Configure a retry/quarantine/DLQ policy for unparseable messages; avoid infinite requeues.
- [ ] Use stable event IDs, idempotency, publisher confirms, and consumer acknowledgements matching reliability requirements.
- [ ] Audit vhost/exchange permissions, message origins, and sensitive-data logging practices.
- [ ] Test with malformed data, disallowed classes, oversized payloads, redeliveries, and legacy formats during migration.

**Remember:** The danger of Java serialization does not come from exchanges or queues, but from the step where **the consumer turns untrusted bytes into a Java object graph**. Spring AMQP lets you set boundaries via converters and allowlists, yet an allowlist is only one defensive layer. For new systems, use a schema-backed format, parse into explicit DTOs, validate data, and combine retries/DLQ, ACKs, idempotency, business transactions, and observability to build reliable asynchronous processing.

### References

- [Spring AMQP Reference — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP Reference — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP Reference — Listener Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP Reference — Message Converters API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/support/converter/package-summary.html)
- [Oracle — Serialization Filtering](https://docs.oracle.com/en/java/javase/17/core/serialization-filtering1.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
