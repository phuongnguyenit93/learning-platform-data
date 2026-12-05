# Before-Publish and After-Receive Post Processors

When integrating RabbitMQ through **Spring AMQP**, an application does more than just send and receive a message body. Before publishing, you may need to attach metadata, validate format, compress data, or apply payload protection. After receiving, you may need to decompress, inspect agreed properties, or record observability details before handing data to business logic. Spring AMQP supports these operations via **MessagePostProcessor** and processing hooks on **RabbitTemplate** as well as **listener containers**.

This lesson belongs to the **Message Publishing** chapter and focuses on two extension points:

- **Before-publish post processor:** processes the **Message** object right before `RabbitTemplate` publishes it to RabbitMQ.
- **After-receive post processor:** processes the **Message** after it is received from the broker but before subsequent processing stages, such as message conversion or listener invocation, depending on the receiving component.

The goal is to understand **where to place a processor**, distinguish the processing variants, and avoid turning post processors into a source of retry loops, broken metadata, or accidental duplicate messages.

After this lesson, you will be able to configure Spring AMQP to add headers before sending, observe properties after receiving, practice compression/decompression, understand the convert/receive flow, and verify behavior with RabbitMQ Management, publisher confirms, ACKs, retries, and dead-lettering.

## 1. What is MessagePostProcessor?

Spring AMQP defines the interface **org.springframework.amqp.core.MessagePostProcessor**. Its primary method receives a **Message** object and returns a **Message** object, allowing modification of payload bytes and/or **MessageProperties**.

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;

MessagePostProcessor tagSource = message -> {
    message.getMessageProperties()
           .setHeader("x-source-app", "order-service");
    return message;
};
~~~

A **Message** in Spring AMQP has two main parts:

~~~text
Message
├── body: byte[]
└── MessageProperties
    ├── contentType / contentEncoding
    ├── messageId / correlationId / type
    ├── deliveryMode / priority / expiration
    └── headers (extensible metadata)
~~~

A post processor can change both, but you must understand that **MessagePostProcessor is not a MessageConverter**:

| Component | Role |
| --- | --- |
| **MessageConverter** | Converts a Java object into a Message when sending and a Message into Java data when receiving |
| **MessagePostProcessor** | Intercepts Message and MessageProperties at a specific point in the pipeline |
| **RabbitTemplate** | Send/receive API responsible for invoking the corresponding converter and processors |
| **Listener container** | Receives deliveries, invokes after-receive processors, then passes the message to the listener adapter |
| **RabbitAdmin** | Declares exchanges, queues, and bindings; not a place for processing message bodies |

For example, if you need to convert a Java DTO to JSON, prefer configuring a **Jackson message converter**. If you need to attach **messageId**, **contentEncoding**, or compress data after it has already been converted to bytes, **MessagePostProcessor** is a suitable extension point.

## 2. Publishing flow and receiving flow

### 2.1. Before publishing

~~~mermaid
flowchart LR
    A["Java object<br/>or byte payload"] --> B["MessageConverter<br/>if using convertAndSend"]
    B --> C["Message + MessageProperties"]
    C --> D["Per-send post processor<br/>if provided"]
    D --> E["RabbitTemplate<br/>beforePublishPostProcessors"]
    E --> F["AMQP publish<br/>Exchange + routing key"]
    F --> G[("RabbitMQ queue<br/>via binding")]
~~~

With **RabbitTemplate.convertAndSend(...)**, the converter creates the **Message** first; the processor is called **on the Message**, not directly on the DTO. An overload of `convertAndSend` lets you provide a processor for a **single send call**. In addition, the template has a **beforePublishPostProcessors** list applied across publish operations of that template.

If you use **RabbitTemplate.send(...)** with a manually built **Message**, there is no Java-object-to-Message conversion step; the before-publish hook is still the place to intercept before publishing.

### 2.2. After receiving

~~~mermaid
flowchart LR
    R[("RabbitMQ queue")] --> A["AMQP delivery"]
    A --> B["Message bytes<br/>and properties"]
    B --> C["afterReceivePostProcessors<br/>on the right receiver"]
    C --> D["MessageConverter / listener adapter"]
    D --> E["Business handler"]
    E --> F["ACK / NACK / retry<br/>as configured"]
~~~

**Important distinction:** `RabbitTemplate` and **@RabbitListener** do not share the same receiving path.

- **RabbitTemplate.setAfterReceivePostProcessors(...)** affects receive operations through **RabbitTemplate** (e.g., `receive`/`receiveAndConvert`, and reply paths where applicable).
- Listeners created from **@RabbitListener** receive messages through a **listener container**. To post-process messages before the listener, configure **afterReceivePostProcessors on the container or factory** used by that listener.

Configuring after-receive only on `RabbitTemplate` **does not mean all `@RabbitListener`s will automatically run that processor**.

## 3. Three ways to attach post processors and their scope

| API or configuration | Location | Typical scope |
| --- | --- | --- |
| **convertAndSend(..., MessagePostProcessor)** | Send-call argument | Only the message of that specific `convertAndSend` call |
| **RabbitTemplate.setBeforePublishPostProcessors(...)** | Template publisher | Messages published through that template |
| **RabbitTemplate.setAfterReceivePostProcessors(...)** | Template receiver | Messages received via the template's `receive` APIs |
| **SimpleRabbitListenerContainerFactory.setAfterReceivePostProcessors(...)** | Listener container factory | Listener containers created by that factory |
| **SimpleMessageListenerContainer.setAfterReceivePostProcessors(...)** | A specific container | Deliveries handled by that container |

These attachment points help separate **shared policy** from **event-specific metadata**.

**Shared policy:** attaching a service-name header, measuring message size, or compressing bodies across an entire publisher channel with an agreed contract.

**Per-send information:** setting an **eventId** generated when the business event occurred, `correlationId`, event type, or a header that applies only to that event.

## 4. Per-call post processor with convertAndSend

Suppose an order-creation event already has a stable identifier. We want to send a string payload while setting **messageId** and **correlationId** before publishing.

~~~java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String correlationId
) {}
~~~

~~~java
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OrderCreatedEvent event) {
        String body = "order.created:" + event.orderId();

        rabbitTemplate.convertAndSend(
                "lab.order.events",
                "order.created",
                body,
                message -> {
                    MessageProperties props = message.getMessageProperties();
                    props.setMessageId(event.eventId());
                    if (event.correlationId() != null) {
                        props.setCorrelationId(event.correlationId());
                    }
                    props.setType("order.created");
                    props.setHeader("x-event-schema", 1);
                    return message;
                }
        );
    }
}
~~~

**Why set the ID here:** the processor uses the existing **event.eventId()**. If the publisher times out and resends the same event, calling **publish(event)** again preserves the exact same `messageId`. Do not call **UUID.randomUUID()** inside this processor on every retry of the same event.

**Note:** **messageId** in AMQP properties is publisher-managed metadata; RabbitMQ does not use it as a deduplication guarantee. An idempotent consumer must rely on an agreed stable identifier and its own persisted processing state.

## 5. Shared before-publish post processor on RabbitTemplate

A template can publish many kinds of messages. To apply a shared rule, register a processor via **setBeforePublishPostProcessors**.

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;

public final class SourceHeaderProcessor implements MessagePostProcessor {
    private final String source;

    public SourceHeaderProcessor(String source) {
        this.source = source;
    }

    @Override
    public Message postProcessMessage(Message message) {
        message.getMessageProperties().setHeader("x-source-app", source);
        return message;
    }
}
~~~

Using it in **Spring Boot 3.x** configuration with Boot's auto-configured template:

~~~java
import org.springframework.boot.autoconfigure.amqp.RabbitTemplateCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OutgoingProcessorConfig {

    @Bean
    RabbitTemplateCustomizer outgoingCustomizer() {
        return template -> template.setBeforePublishPostProcessors(
                new SourceHeaderProcessor("order-service")
        );
    }
}
~~~

For Spring Boot projects whose customizer API differs across versions, or when explicitly creating a `RabbitTemplate`, you can configure it directly:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

RabbitTemplate template = new RabbitTemplate(connectionFactory);
template.setBeforePublishPostProcessors(
        new SourceHeaderProcessor("order-service")
);
~~~

The last snippet illustrates the API in a configuration block that already has a **connectionFactory**; if you declare your own **@Bean RabbitTemplate** in Spring Boot, watch out for other settings Boot normally applies to the template such as converters, retries, publisher returns, and observation. Do not accidentally lose them just to add a processor.

### When does before-publish run?

With **convertAndSend**, the conceptual sequence is converting the Java payload into a **Message**, applying the per-call processor (if any), and then running the registered before-publish processors before sending the message to the broker. Exact ordering details among multiple processors of the same kind can be influenced by framework ordering configuration; do not implicitly assume an order-sensitive transformation always runs before another without testing.

With the current example, the message leaving the publisher contains:

~~~text
Body: order.created:O-1001
MessageProperties:
  messageId: <existing eventId>
  type: order.created
  correlationId: <if present>
  headers:
    x-event-schema: 1
    x-source-app: order-service
~~~

In an environment with multiple publishers, **x-source-app** is self-declared application metadata, not identity verification. Consumers should not treat an arbitrary header as security proof.

## 6. After-receive on RabbitTemplate

`RabbitTemplate` also has APIs that actively pull messages from a queue, such as **receive(...)** and **receiveAndConvert(...)**. You can configure processing right after the template receives a `Message`:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;

public final class IncomingObservationProcessor
        implements MessagePostProcessor {

    private static final Logger log =
            LoggerFactory.getLogger(IncomingObservationProcessor.class);

    @Override
    public Message postProcessMessage(Message message) {
        var props = message.getMessageProperties();
        log.info(
                "AMQP receive messageId={} type={} bytes={}",
                props.getMessageId(),
                props.getType(),
                message.getBody().length
        );
        return message;
    }
}
~~~

Register it on the template:

~~~java
rabbitTemplate.setAfterReceivePostProcessors(
        new IncomingObservationProcessor()
);

// Pull a message through RabbitTemplate itself:
Object payload = rabbitTemplate.receiveAndConvert(
        "lab.order.handlers"
);
~~~

The processor sees the **Message and MessageProperties** before the template converts the body into an object, when the receive call gets a message. If there is no message, `receive` may return **null**; there is no object for the processor to run on. Handle the null case when calling `receive`.

**Do not confuse:** a `@RabbitListener` sharing the same `ConnectionFactory` as `RabbitTemplate` still **does not automatically run** after-receive processors set on the template. The listener has an independent pipeline.

## 7. After-receive before @RabbitListener

To intercept messages arriving at a **@RabbitListener**, configure it on the listener container or the **factory** creating the container.

Spring Boot **3.x** example with **SimpleRabbitListenerContainerFactoryConfigurer**:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class IncomingListenerConfig {

    @Bean(name = "rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Preserve Spring Boot's default listener configuration:
        configurer.configure(factory, connectionFactory);

        // Run before the listener's handler/conversion step:
        factory.setAfterReceivePostProcessors(
                new IncomingObservationProcessor()
        );
        return factory;
    }
}
~~~

With a listener:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import java.nio.charset.StandardCharsets;

@Component
public class OrderEventListener {

    @RabbitListener(queues = "lab.order.handlers")
    public void onOrder(Message message) {
        String payload = new String(
                message.getBody(),
                StandardCharsets.UTF_8
        );
        System.out.println("Business received: " + payload);
    }
}
~~~

When a message arrives, the log from **IncomingObservationProcessor** appears before the log from **onOrder** in the same processing turn:

~~~text
AMQP receive messageId=evt-001 type=order.created bytes=20
Business received: order.created:O-1001
~~~

The byte count in the example is illustrative. For listener methods accepting **String/DTO** instead of **Message**, conversion occurs after the processor at the listener adapter layer.

### When there are multiple listener container factories

An application may define different factories, for example:

~~~java
@RabbitListener(
    queues = "lab.order.handlers",
    containerFactory = "observedListenerFactory"
)
public void onOrder(String payload) {
    // ...
}
~~~

In that case, attach the after-receive processor to **observedListenerFactory**, not to the default factory while expecting every listener to pick it up. Similarly, if using **DirectRabbitListenerContainerFactory**, configure the processor on the factory actually used by the listener.

## 8. Complete example: topology, publish, and observation

To run the two processor examples above, we need a corresponding exchange, queue, and binding.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class LabTopology {

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange("lab.order.events", true, false);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable("lab.order.handlers").build();
    }

    @Bean
    Binding orderBinding(Queue orderQueue,
                         DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with("order.created");
    }
}
~~~

RabbitMQ credentials and broker address go in **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
~~~

These are example lab credentials; do not hardcode them in production. You need a running RabbitMQ broker and the **spring-boot-starter-amqp** dependency:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

Spring AMQP normally uses `RabbitAdmin` to auto-declare `Queue`/`Exchange`/`Binding` beans when an appropriate connection is available; if you disable auto-declare or use resources managed externally, create the topology beforehand.

Test publishing with an **eventId** generated exactly once:

~~~java
OrderCreatedEvent event = new OrderCreatedEvent(
        "e5b8a51a-50fa-4c38-a7d7-67dc9318c7fd",
        "O-1001",
        "request-abc"
);

orderEventPublisher.publish(event);

// If testing resending the exact same event:
orderEventPublisher.publish(event);
~~~

Those two calls intentionally publish **two deliveries of the same logical event**. The consumer will receive two messages if both are accepted by the broker; having the same `messageId` **does not make RabbitMQ automatically deduplicate them**. If business logic cannot allow side effects twice, the consumer needs its own **idempotency** mechanism.

In RabbitMQ Management, open queue **lab.order.handlers** to inspect **Ready**, **Unacked**, **Consumers**, and message rates. If the listener is running, messages may be received/ACKed so quickly that Ready stays 0; watch logs and rate charts rather than assuming the message was never published.

## 9. Compressing before publish and decompressing after receive

A prominent example of post processors is **compression**. When the publisher compresses body bytes with GZIP, the consumer must decompress them **before** the message converter tries to interpret the data as text/JSON.

Spring AMQP provides compression/decompression processors, for example:

~~~java
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;
import org.springframework.amqp.support.postprocessor.GUnzipPostProcessor;
~~~

On the publisher:

~~~java
rabbitTemplate.setBeforePublishPostProcessors(
        new GZipPostProcessor()
);
~~~

If receiving via **RabbitTemplate.receiveAndConvert(...)**:

~~~java
rabbitTemplate.setAfterReceivePostProcessors(
        new GUnzipPostProcessor()
);
~~~

If receiving via **@RabbitListener**, configure decompression on the listener factory:

~~~java
factory.setAfterReceivePostProcessors(
        new GUnzipPostProcessor()
);
~~~

The three snippets above are configuration pieces **at different locations**, not a single standalone Java program. When applying them to the lab example, decide **which receiver actually uses the compression pipeline** and configure that receiver properly.

~~~mermaid
flowchart LR
    A["Java object"] --> B["MessageConverter"]
    B --> C["GZipPostProcessor<br/>before publish"]
    C --> Q[("RabbitMQ queue<br/>compressed body")]
    Q --> U["GUnzipPostProcessor<br/>after receive"]
    U --> D["MessageConverter"]
    D --> L["Listener / business"]
~~~

### Things to watch out for when compressing

- **Protocol agreement between producer and consumer:** if the publisher compresses but the consumer does not decompress, the listener may receive unreadable bytes or hit conversion errors.
- **Content encoding:** compression/decompression processors typically use metadata to describe the algorithm and preserve the original content details. Do not arbitrarily overwrite **contentEncoding** after compression, as that can cause the receiver to decode incorrectly.
- **Processing order:** when combining compression and encryption, you normally compress first and encrypt second; when receiving, you must decrypt first and decompress second. Configure and test the actual processor order.
- **Small payloads:** compression may not reduce size noticeably and can even increase overhead and CPU; benchmark with real payloads.
- **Resource protection:** bound message sizes and decompressed sizes; untrusted compressed data can cause excessive memory consumption risks.
- **Contract changes:** before enabling compression on a queue with existing consumers, verify compatibility, especially if a DLQ still holds messages in the old format.

**Compression is not encryption and does not replace TLS**. If data confidentiality on the wire is required, configure AMQPS/TLS, broker permissions, and protect sensitive information in logs.

## 10. Multiple post processors: ordering and safety

Sometimes an application needs to combine:

1. Attaching **eventId**, type, and correlation headers.
2. Validating the `MessageProperties` contract.
3. Recording observability metadata (without printing entire sensitive payloads).
4. Compressing the body.
5. Encrypting or signing the message via a custom mechanism if required.

If the second transformation depends on the output of the first, **order is part of the contract**. Spring AMQP supports multiple processors in the before-publish and after-receive lists; ordering can rely on framework ordering mechanisms in your version. When order is mandatory, declare explicit priorities and write an **integration test** asserting the final body and properties rather than relying on incidental registration order.

Example of the difference:

~~~text
Correct for compress-then-encrypt contract:
  JSON bytes -> gzip -> encrypt -> broker
  broker -> decrypt -> gunzip -> JSON decode

Broken if receiver reverses the order:
  broker -> gunzip ciphertext -> processing failure
~~~

### Processors should be stateless and thread-safe

A **MessagePostProcessor** bean can be used concurrently by multiple publishing/consuming threads. Therefore:

- Avoid storing the **last eventId** or current body in mutable shared fields.
- If counters are needed, use a metric registry or thread-safe structures instead of unsynchronized globals.
- Avoid blocking network/database calls inside a processor for every message; heavy work increases latency or stalls consumers.
- If creating a new `Message`, preserve essential metadata (`messageId`, `correlationId`, `deliveryMode`, headers) and do not corrupt the body.
- Never alter event identifiers in **after-receive** to mask invalid input data.
- Never place secrets such as tokens or card numbers in headers, traces, or logs.

### Can you return a different Message?

**Yes.** `MessagePostProcessor` takes a **Message** and returns a **Message**, so it can construct a new `Message` with transformed body bytes. However, if you replace the body, you must keep **MessageProperties** consistent, especially **contentType**, **contentEncoding**, **messageId**, **deliveryMode**, correlation, and headers. For compression/decompression, prefer Spring AMQP's built-in processors instead of rolling custom byte manipulation unnecessarily.

## 11. Distinguishing processors from interceptors, confirms, and listener advice

A reliable system may use multiple extension points, but they are **not equivalent**:

| Mechanism | Problem solved | How it differs from post processors |
| --- | --- | --- |
| **MessagePostProcessor** | Modify/inspect Message before publish or after receive | Directly intercepts body/properties at a pipeline point |
| **MessageConverter** | Java object ↔ AMQP Message | Type conversion and serialization, not message-handling policy |
| **Publisher confirm** | Broker confirms publish on producer side | Does not alter body; does not confirm consumer finished processing |
| **Publisher returns** | Reports mandatory message could not be routed to a queue | Does not fix consumer parse/decompression/deserialization errors |
| **Listener advice/retry interceptor** | Retries, transactions, or cross-cutting logic during listener execution | Wraps handler invocation; distinct from transforming incoming AMQP Message |
| **Consumer ACK/NACK** | Confirms or rejects a delivery | Does not add metadata and does not guarantee exactly-once |
| **Dead-letter exchange** | Routes dead-lettered messages per queue rules | Handles failed/expired message flows; does not replace validation |

**Example:** attaching **messageId** via a post processor and enabling publisher confirms are both useful, yet they do not guarantee a message is processed only once. If a publish retries after a timeout or a consumer loses its connection before ACKing, the message can appear again. You need an **idempotent consumer**, potentially backed by a durable `eventId` stored alongside the business side effect.

## 12. What happens if a post processor fails?

### Before publish

If a before-publish processor throws an exception, the publish operation can fail **before the message is successfully sent**. Callers should distinguish local serialization/validation errors from broker errors or timeouts. Do not retry a definitely invalid payload infinitely. If the publisher is uncertain whether a message was sent, retries must **preserve a stable eventId**.

### After receive

If a listener's after-receive processor throws an exception, the message never enters the normal handler. The resulting ACK/NACK/requeue behavior depends on the **listener container**, acknowledge mode, error handler, advice, retry configuration, and DLQ setup. Configuring unbounded requeues for un-decompressable data can create a **poison message** loop.

Example:

~~~text
message has contentEncoding=gzip but body is corrupted
    |
    v
GUnzipPostProcessor throws error
    |
    v
Listener method is not invoked
    |
    v
Container applies configured exception/ACK/NACK handling
    |
    +-- Infinite requeue -> loop risk
    +-- Reject/nack without requeue -> DLQ if configured
~~~

In reliable asynchronous system design, you should:

- **Classify non-retryable errors** (invalid schema, corrupted compressed payload, missing required fields).
- Configure **bounded retry/backoff** for potentially transient errors, paired with **dead-lettering** for messages that must exit the main flow.
- Log **messageId/eventId**, queue, error reason, and attempt count (avoiding sensitive data in logs).
- Verify failed messages actually land in the DLQ rather than just being rejected/dropped per queue policy.
- Monitor **Ready/Unacked**, retry rates, DLQ backlog, and consumer lag.

## 13. Performance and observability

Post processors run on the message-handling hot path, so a small per-message cost **multiplied by message volume** can become significant.

| Factor | Impact | Recommendation |
| --- | --- | --- |
| Compression/decompression | Increases CPU and allocations | Measure real payloads; enable only where genuinely beneficial |
| Logging every message | I/O, latency, and log storage cost | Use sampling or purposeful logging |
| Copying body bytes | Increases GC pressure and memory use | Minimize unnecessary copies |
| HTTP/DB calls inside processor | Can stall publish/consume pipelines | Move to business services or controlled async pipelines |
| Too many chained processors | Harder to trace order, errors, and metadata | Standardize contracts and test each stage |
| Infinite retries on parse errors | Messages block processing throughput | Classify errors and route to DLQ |

Use **Micrometer Observation/Tracing** or your application's configured tracing system to instrument send/receive, using dimensions with reasonable cardinality such as **eventType**, **queue**, and **result**. Do not use **per-message unique messageId** as a metric label, as it explodes time-series cardinality. `messageId` belongs in **logs/traces** in compliance with data policies.

In **RabbitMQ Management**, monitor exchanges, queues, bindings, consumer counts, Ready/Unacked counts, and publish/deliver/ack rates. You cannot prove a processor ran merely by seeing a message in a queue; inspect **headers/body/properties** or application logs.

## 14. Verification workflow

A suggested verification sequence:

1. Start RabbitMQ with the Management UI and a Spring Boot application with **spring-boot-starter-amqp**.
2. Create exchange **lab.order.events**, queue **lab.order.handlers**, and binding key **order.created** as configured in Section 8.
3. Enable **SourceHeaderProcessor** via **RabbitTemplate.setBeforePublishPostProcessors(...)** and publish an event.
4. To inspect the message in the Management UI, temporarily stop the consumer so the message stays in the queue; check the **x-source-app** header and **messageId**. Avoid **Get messages** with ACK/requeue-off if you want to keep the lab data.
5. Enable **IncomingObservationProcessor** on the factory used by `@RabbitListener`, start the consumer, and check the `messageId`/type/body-size log.
6. Test **rabbitTemplate.receiveAndConvert(...)** in a separate scenario; configure the processor via **RabbitTemplate.setAfterReceivePostProcessors(...)** to observe that the template's receive path is independent of the listener container.
7. Enable **GZipPostProcessor** on the publisher and **GUnzipPostProcessor** on the matching receiver; verify the handler still reads the original body.
8. Intentionally send a malformed compressed message **only in the lab environment**; inspect the error handler and DLQ policy without causing an infinite requeue loop.
9. When testing republishing the same event, keep the `eventId` unchanged; verify the consumer needs its own idempotency rather than relying on `messageId` for automatic broker deduplication.

When testing compression, **do not** use a single queue holding a mix of old uncompressed messages and new compressed messages if the receiver only supports one fixed format. If migrating gradually, design a compatibility phase or separate queues/versions by data contract.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting afterReceive only on **RabbitTemplate** and expecting `@RabbitListener` to run it | Processor is never invoked for listener deliveries | Register it on the right listener container factory |
| Assuming **MessagePostProcessor** automatically deserializes JSON into a DTO | Misplaced pipeline responsibility | Use `MessageConverter` for type conversion |
| Generating a new UUID in before-publish on every retry | One logical event gets multiple IDs | Generate `eventId` at the source and pass it per send |
| Compressing before publish but forgetting to decompress after receive | Parse errors or unreadable data | Enable GUnzip on the matching consumer component |
| Decompressing after the message converter | Converter reads compressed bytes instead of original data | Run after-receive before conversion |
| Doing slow network I/O inside a processor | Blocks publishing/consuming flow | Keep processors lightweight and separate business logic |
| Treating **x-source-app** header as authentication proof | Headers can be self-declared by senders | Use TLS, broker accounts, and ACLs |
| Logging full message bodies | Data exposure risk and resource waste | Log minimal metadata and redact sensitive data |
| Assuming `messageId` makes RabbitMQ deduplicate automatically | Retried publishes can produce duplicate messages | Implement idempotency in the consumer |
| Processor throws parse errors with no DLQ | Messages may retry forever or be silently dropped | Define retry/nack/dead-letter strategy |
| Registering multiple order-dependent processors without testing | Inconsistent compression/encryption/validation | Configure explicit order and write integration tests |
| Replacing body without updating `contentEncoding`/`contentType` | Receiver decodes incorrectly | Keep metadata aligned with actual bytes |

## 16. Self-check questions

**Question 1.** In a Spring Boot application, you called **rabbitTemplate.setAfterReceivePostProcessors(new GUnzipPostProcessor())**, yet `@RabbitListener` still cannot read compressed messages. Why?

**Question 2.** To set **messageId** to the business-generated `eventId` for each event, should you use a per-send processor or a shared processor that generates a fresh UUID?

**Question 3.** Why can't a Jackson `MessageConverter` be replaced by a simple before-publish processor that sets headers?

**Question 4.** If the publisher compresses and then encrypts, in what order must the listener transform the message before JSON conversion?

**Question 5.** A message is published twice with the same AMQP `messageId`. Does RabbitMQ automatically drop one copy?

**Question 6.** An after-receive processor throws an exception due to corrupted data. Can you be certain the message goes to a DLQ solely because a processor was configured?

**Suggested answers:**

1. Because **@RabbitListener receives via a listener container**, not via `RabbitTemplate`'s receive path. You must configure **afterReceivePostProcessors** on the container/factory actually in use.
2. Use **the per-send `convertAndSend` processor** to pick up the existing `eventId` from the event, or preserve the ID stored in an outbox. Never generate a new ID on publish retries.
3. Because **MessageConverter** performs Java object ↔ bytes/message conversion, whereas a post processor intercepts a `Message` that has already been created.
4. **Decrypt first, decompress second, then convert JSON**, reversing the exact order of publishing.
5. **No.** `messageId` is metadata; consumers need idempotency based on logical identifiers.
6. **No.** It also depends on acknowledge mode, error handler, retry/requeue settings, and DLX/DLQ configuration.

## 17. Production readiness checklist

Before deploying, confirm:

- **Which path does the processor run on:** per-send, `RabbitTemplate` before-publish, `RabbitTemplate` after-receive, or listener container after-receive?
- **Which `MessageConverter` is used?** Do byte transformations occur **before or after the converter**?
- **Which metadata must be preserved**, especially `eventId`/`messageId`, `correlationId`, `contentType`, encoding, `deliveryMode`, and headers?
- **Do publish retries** preserve `eventId`? Are consumers idempotent?
- **Is compression/encryption** consistently understood by every producer and consumer on the queue?
- **Is processor order** explicitly configured and tested when multiple steps exist?
- **Are post-processor failures** classified and handled with bounded retries, ACK/NACK, and DLQs per policy?
- **Are latency and resources** measured, and do logs avoid sensitive payloads and high-cardinality metrics?
- **Are publisher confirms/returns and consumer acknowledgements** configured and monitored where reliability is needed?
- **Does RabbitMQ Management** help verify headers, queue/backlog, connections, and corresponding rates?

**Conclusion:** **before-publish** is the hook to adjust a `Message` on the **sending side**, while **after-receive** is the hook to adjust a `Message` on the **receiving side** before further processing. In Spring AMQP, attach processors to the right **RabbitTemplate** or **listener container**; do not assume one configuration covers all send/receive paths. Post processors help standardize metadata and payload handling, while end-to-end reliability still requires proper exchanges/queues/bindings, publisher confirms/returns, consumer ACKs, retries, dead-lettering, transactions, idempotency, and observability.

### Further reading

- [Spring AMQP – RabbitTemplate: Message Post Processing](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP – Asynchronous Consumer: Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP – Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
