# Unconvertible Messages and Pre-Listener Handling in Spring AMQP

Suppose `billing-service` consumes `orders.created` events from RabbitMQ and defines:

```java
@RabbitListener(queues = "billing.orders.inbox")
public void onOrderCreated(OrderCreatedEvent event) {
    // Business processing
}
```

Another producer sends the body `{"orderId": ` (incomplete JSON) with `contentType=application/json`. The message enters the queue and RabbitMQ delivers it to the consumer, yet Spring cannot instantiate `OrderCreatedEvent`. **Method `onOrderCreated` has not run yet**, so placing a `try/catch` inside the method will not catch this error.

This lesson belongs to the **Messaging with Spring AMQP** chapter, focusing on the message path prior to `@RabbitListener`, classifying conversion errors, how `ConditionalRejectingErrorHandler` decides to reject, and configuring a **dead-letter queue (DLQ)** to quarantine malformed data. Examples use Spring Boot and AMQP 0-9-1; Spring AMQP 4.x uses Jackson 3, while Spring AMQP 3.x projects may still use Jackson 2.

## 1. Learning Objectives

After this lesson, you can:

- Describe the stages from AMQP delivery to the `@RabbitListener` Java method.
- Distinguish JSON/`MessageConverter` failures, argument mapping failures, validation errors, and business exceptions occurring **after** the listener starts executing.
- Explain why certain messages are marked **fatal** and rejected without requeuing.
- Distinguish the listener container's `ErrorHandler` from a `RabbitListenerErrorHandler` attached to `@RabbitListener`.
- Configure a JSON converter, error handling, and DLX/DLQ with a runnable Spring Boot example.
- Understand the effects of `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, `x-death`, and acknowledge modes.
- Diagnose failing messages using logs, metadata, and the Management UI without exposing sensitive data.

## 2. Path of a Message Before Entering the Listener

RabbitMQ only stores and transports bodies as bytes alongside properties/headers; it does not convert JSON into Java DTOs. Conversion occurs **inside Spring AMQP on the consumer side**.

```mermaid
flowchart TD
    R["RabbitMQ queue<br/>AMQP body + properties"] --> C["Listener container<br/>receives delivery"]
    C --> MC{"AMQP MessageConverter<br/>body + contentType + type info"}
    MC -->|"JSON / encoding / class mapping error"| E["Pre-listener exception<br/>error handling"]
    MC -->|"Stage 1 conversion succeeds"| ARG{"Method argument conversion<br/>to @RabbitListener parameter"}
    ARG -->|"Type / validation error"| E
    ARG -->|"Success"| M["@RabbitListener method<br/>executes business logic"]
    M -->|"Success"| ACK["Ack per container"]
    M -->|"Throws exception"| E
    E --> H{"Fatal? Requeue policy?"}
    H -->|"Reject, requeue=false"| DLX["DLX/DLQ if configured"]
    H -->|"Requeue=true"| R
```

The diagram shows the logical flow; exact ordering across adapters, message converters, method argument converters, and error handlers depends on the Spring AMQP version and configuration. What remains consistent is that **an error occurring before the user method is invoked cannot be caught by a `try/catch` inside that method**.

Spring AMQP separates two conversion stages for annotated listeners:

1. **AMQP message conversion:** `org.springframework.amqp.support.converter.MessageConverter` reads `org.springframework.amqp.core.Message` (body bytes + `MessageProperties`) and produces a Java payload/object.
2. **Method argument conversion:** Spring Messaging infrastructure binds the payload onto the method parameter—such as `OrderCreatedEvent`—and may run validation if configured.

This explains why a payload can parse cleanly yet still fail when Spring attempts to invoke a method with an incompatible parameter signature.

## 3. Errors Appearing at Each Stage

| Situation | Typical Failing Stage | Listener Ran? | Handling Approach |
| --- | --- | :---: | --- |
| Body `{"orderId":` is invalid JSON | Jackson JSON converter | No | Treat as malformed data; quarantine, fix producer/schema |
| Invalid `contentEncoding` declared | AMQP converter/decoding | No | Fix metadata/encoding |
| JSON numeric field mismatched with incompatible Java object/type | Jackson deserialization | No | Inspect contract, Jackson mapping |
| `contentType=text/plain` while listener expects DTO | Converter may return `byte[]`; fails in method argument binding | No | Align content type and converter |
| `@RabbitListener` declares an unmappable parameter | Spring Messaging method argument conversion | No | Fix signature or converter |
| `@Valid` fails when validation is enabled | Pre-invocation validation | No | Classify as contract error if invalid data |
| Valid JSON, DTO built, but `schemaVersion=99` unsupported | Usually in app validation/logic | Implementation-dependent | Reject without requeue per policy |
| Valid JSON; method running when DB hits transient failure | Business logic | **Yes** | Bounded retry/backoff, avoid infinite requeues |

**Crucial distinction:** invalid JSON usually triggers a parse error immediately; **a wrong `contentType` does not always make the JSON converter throw an exception**. Depending on version and config, the converter may return raw `byte[]` for the argument-binding stage to handle. Always inspect the full exception chain rather than assuming every case is a Jackson `MessageConversionException`.

Another nuance: `{"orderId":null}` is still valid JSON and can deserialize into a DTO with a null field. A converter **does not automatically enforce** business contract rules. Validation must be implemented explicitly.

## 4. `MessageConverter`, `contentType`, and DTO Types

The default `SimpleMessageConverter` handles `String`, `byte[]`, and certain Java `Serializable` data. To deserialize JSON into DTOs, configure a Jackson JSON converter.

### Spring AMQP 4.x

```java
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonMessageConfig {
    @Bean
    MessageConverter jsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
```

`JacksonJsonMessageConverter` uses Jackson 3 in Spring AMQP 4.x. **For Spring AMQP 3.x projects**, substitute `Jackson2JsonMessageConverter` (Jackson 2):

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
MessageConverter jsonMessageConverter() {
    return new Jackson2JsonMessageConverter();
}
```

These are **two version-specific alternatives**—do not register both beans in the same application. Under standard `spring-boot-starter-amqp` and Spring Boot auto-configuration, Spring attaches an eligible `MessageConverter` bean to `RabbitTemplate` and the default listener factory. If creating custom factories, attach the converter to them explicitly.

### Message Metadata

Messages sent by Java or non-Java producers should have consistent body and properties:

```text
exchange: orders.events
routingKey: orders.created
contentType: application/json
contentEncoding: UTF-8 (if setting this property)
messageId: 3c770cb5-7e58-4247-a09b-82b88ec38f25
body: {"eventId":"3c770cb5-7e58-4247-a09b-82b88ec38f25",
       "eventType":"orders.created","schemaVersion":1,
       "orderId":"ORD-1001"}
```

In Spring AMQP, Jackson converters can infer the Java class from a **concrete** parameter on a method-level `@RabbitListener`, even when the producer omits the `__TypeId__` header. When the type is an interface, abstract type, or multi-method listener, consult the corresponding type mapping/header rules.

Do not treat `__TypeId__` carrying a fully qualified Java class name as an inter-service data contract. If untrusted inputs influence which class gets deserialized, restrict trusted packages or use explicit alias mappings; never open deserialization to all classes arbitrarily.

## 5. Why Can't `try/catch` Inside the Listener Catch It?

Example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    @RabbitListener(queues = "billing.orders.inbox")
    public void handle(OrderCreatedEvent event) {
        try {
            // Reached only once Spring constructs OrderCreatedEvent
            // and parameter conversion/binding succeeds.
            createBillingRecord(event);
        } catch (RuntimeException failure) {
            // Cannot catch malformed JSON from before invocation.
            throw failure;
        }
    }

    private void createBillingRecord(OrderCreatedEvent event) {
        System.out.println("Order: " + event.orderId());
    }
}
```

```java
public record OrderCreatedEvent(
        String eventId,
        String eventType,
        int schemaVersion,
        String orderId) {
}
```

If Jackson fails to parse the body, Spring cannot create `event`, so `handle(...)` is never invoked. The failure propagates down the listener adapter/container exception chain to error handling. Thus **monitoring container-level logs** is essential to separate pre-listener errors from exceptions thrown inside the method itself.

## 6. How Does the Default `ConditionalRejectingErrorHandler` Behave?

In Spring AMQP, the default error handler for listener containers is **`ConditionalRejectingErrorHandler`**. It uses a `FatalExceptionStrategy` to identify errors that cannot self-heal if the broker redelivers **the exact same message**.

Exceptions classified as fatal by default include:

| Exception Type | Meaning |
| --- | --- |
| `org.springframework.amqp.support.converter.MessageConversionException` | Converting AMQP body/properties into an object failed |
| `org.springframework.messaging.converter.MessageConversionException` | Spring Messaging-layer conversion failed |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentNotValidException` | Method parameter validation failed |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentTypeMismatchException` | Payload does not match method parameter type |
| `NoSuchMethodException`, `ClassCastException` in relevant exception chains | Could not select a matching handler or target type |

When an exception is deemed **fatal**, the handler wraps/raises `AmqpRejectAndDontRequeueException`. The listener container then rejects the message with **`requeue=false`**. If the queue has a valid DLX configured, RabbitMQ can route the message to the DLQ; otherwise, the message may be dropped.

This makes sense for permanently malformed payloads: redelivering the exact same bytes will never turn broken JSON syntax into valid JSON.

### `defaultRequeueRejected` Does Not Override Every Decision

Normally, a listener container's `defaultRequeueRejected` defaults to `true`, meaning regular handler exceptions requeue the message. Yet **fatal conversion** errors are detected by `ConditionalRejectingErrorHandler` and translated into `AmqpRejectAndDontRequeueException`, so they are still rejected **without requeue**.

| Scenario | Common Policy | Consequence |
| --- | --- | --- |
| Fatal converter error | `ConditionalRejectingErrorHandler` → no requeue | Dead-lettered or discarded per broker config |
| Business throws regular exception | `defaultRequeueRejected=true` | Can requeue continuously without retry limits |
| Business throws `AmqpRejectAndDontRequeueException` | No requeue | Dead-lettered or discarded |
| Business throws `ImmediateRequeueAmqpException` | Forces requeue | Use carefully; avoid unbounded retries |
| `defaultRequeueRejected=false` | Regular errors also skip requeue | Appropriate only with DLQ/handling policy in place |

Do not disable `ConditionalRejectingErrorHandler` assuming `defaultRequeueRejected=true` handles everything: a poison or schema-broken message can trap consumers in an infinite loop.

### `AcknowledgeMode.MANUAL`

In manual ack mode, conversion failures can happen before the method ever has a chance to call `basicAck` or `basicNack`. In modern Spring AMQP releases, `ConditionalRejectingErrorHandler` **rejects fatal messages even in MANUAL mode** (the `rejectManual` property defaults to `true`). If customizing `rejectManual=false`, you must provide your own delivery-settlement path so messages do not stay stuck unacked.

With `spring.rabbitmq.listener.simple.acknowledge-mode: auto` in Spring Boot, `AUTO` means **the container acks after the method completes cleanly**—unlike raw RabbitMQ Java Client's `autoAck=true`.

### Beware the `x-death` Header

Messages that have passed through a DLX/DLQ carry an `x-death` header added by the broker. When a fatal message already carries `x-death`, `ConditionalRejectingErrorHandler` defaults to **discarding** it to break endless dead-letter/retry cycles; `discardFatalsWithXDeath` controls this behavior.

Operational consequence: never build a workflow assuming malformed messages will endlessly bounce back via TTL/DLX. Unfixed payloads continue failing; for fatal errors carrying `x-death`, the app may discard them on the next pass. Design a **quarantine queue** and a replay workflow run only after fixing the root cause.

## 7. Two Error Handler Levels: Container vs. `@RabbitListener`

Spring AMQP offers two similarly named extension points with different scopes:

| Component | Attached Where? | Handles What? | Notes |
| --- | --- | --- | --- |
| `org.springframework.util.ErrorHandler` (implemented by `ConditionalRejectingErrorHandler`) | `SimpleRabbitListenerContainerFactory` / listener container | Exceptions across receiving, conversion, and listener invocation; decides fatal/reject | Governs final requeue/ack decision |
| `RabbitListenerErrorHandler` | Bean referenced via `@RabbitListener(errorHandler="...")` | Errors in the listener adapter, receiving raw AMQP message and exception | Can return a reply or throw; does not cover all container/broker errors |
| `try/catch` in method | Inside the listener Java method | Exceptions thrown **after** method entry | Never sees pre-invocation conversion errors |
| Retry advice/interceptor | Listener container / advice chain | In-app retries with backoff and recovery policy | Must be bounded and distinguish retryable errors |

### 7.1. `RabbitListenerErrorHandler` Receives the Raw Message on Conversion Errors

In modern Spring AMQP, `@RabbitListener(errorHandler="...")` can also receive message conversion errors; when failure occurs before constructing `org.springframework.messaging.Message<?>`, the handler's `message` parameter **can be `null`**, while `amqpMessage` still exposes delivery metadata.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerErrorConfig {
    @Bean("conversionAuditHandler")
    RabbitListenerErrorHandler conversionAuditHandler() {
        return (amqpMessage, convertedMessage, exception) -> {
            var props = amqpMessage.getMessageProperties();
            System.err.printf(
                    "Rejected message: id=%s, contentType=%s, exception=%s%n",
                    props.getMessageId(),
                    props.getContentType(),
                    exception.getClass().getSimpleName());

            // Throw to instruct container to reject without requeuing.
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid event payload or listener conversion", exception);
        };
    }
}
```

Applying the bean to the method:

```java
@RabbitListener(
        queues = "billing.orders.inbox",
        errorHandler = "conversionAuditHandler")
public void onOrderCreated(OrderCreatedEvent event) {
    // Runs only after conversion succeeds.
    createBillingRecord(event);
}
```

Notice the snippet deliberately **does not read or print the raw body**: payloads may contain sensitive data or be huge. In production, log event ID, queue name, correlation ID, trace ID, payload fingerprint, error type, and timestamp according to safe logging policies.

Also note that this handler **rejects every exception passing through it**. In real systems, classify exceptions: transient DB outages may merit bounded retries, whereas invalid JSON syntax should be quarantined. Do not apply this snippet unchanged to a listener needing retries for transient failures.

**Scope limitation:** `RabbitListenerErrorHandler` handles errors passing through the listener adapter; it is not a callback for TCP/AMQP channel failures, broker outages, topology misconfigurations, or errors prior to the adapter. Those remain handled by the container, connection factory, and operations layer.

### 7.2. Customizing Fatal Rules at the Container Level

To flag a **permanent** business exception as fatal, Spring AMQP lets you implement `FatalExceptionStrategy` or extend `ConditionalRejectingErrorHandler.DefaultExceptionStrategy`:

```java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

class BusinessFatalStrategy
        extends ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof UnsupportedSchemaVersionException;
    }
}

// Attach to an application-created SimpleRabbitListenerContainerFactory:
factory.setErrorHandler(
        new ConditionalRejectingErrorHandler(new BusinessFatalStrategy()));
```

In this snippet, `UnsupportedSchemaVersionException` is an application-defined exception; `factory` is an instantiated `SimpleRabbitListenerContainerFactory` already configured with connection factory and converter. Review existing error policies before replacing the default error handler, especially on custom listener container factories. In Spring Boot, creating a custom factory may also require syncing configuration from `SimpleRabbitListenerContainerFactoryConfigurer`.

Never mark every `RuntimeException` as fatal: database timeouts and transient network errors normally need retries rather than immediate rejection like unfixable schema mismatches.

## 8. Creating a Quarantine Queue to Never Lose Track of Broken Messages

The goal is: when conversion fails, the message is **rejected without requeue** and dead-lettered by the broker to a dedicated queue for investigation. Use:

- Input exchange `orders.events` of type `topic`.
- Main queue `billing.orders.inbox`, bound to `orders.created`.
- Dead-letter exchange `billing.invalid.dlx`.
- Quarantine queue `billing.orders.invalid`, bound with routing key `invalid`.

```mermaid
flowchart LR
    P["Producer"] -->|"orders.created"| X{{"orders.events<br/>topic"}}
    X --> Q["billing.orders.inbox<br/>main queue"]
    Q -->|"conversion fails"| REJ["Reject<br/>requeue=false"]
    REJ -->|"dead-letter"| D{{"billing.invalid.dlx<br/>direct"}}
    D -->|"invalid"| DLQ["billing.orders.invalid<br/>quarantine"]
    Q -->|"conversion OK"| L["@RabbitListener"]
```

### Sample Topology in Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingQueueTopology {
    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange billingInvalidDlx() {
        return new DirectExchange("billing.invalid.dlx", true, false);
    }

    @Bean
    Queue billingInbox() {
        return QueueBuilder.durable("billing.orders.inbox")
                .deadLetterExchange("billing.invalid.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
    }

    @Bean
    Queue billingInvalidQueue() {
        return QueueBuilder.durable("billing.orders.invalid").build();
    }

    @Bean
    Binding inboxBinding(Queue billingInbox, TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingInbox)
                .to(ordersEvents).with("orders.created");
    }

    @Bean
    Binding invalidBinding(
            Queue billingInvalidQueue, DirectExchange billingInvalidDlx) {
        return BindingBuilder.bind(billingInvalidQueue)
                .to(billingInvalidDlx).with("invalid");
    }
}
```

This example targets a **fresh practice vhost**. `deadLetterExchange(...)` and `deadLetterRoutingKey(...)` hardcode `x-arguments` onto the queue definition. For production, **RabbitMQ recommends declaring DLXs via policies** so settings can evolve operationally without deleting/recreating queues. If `billing.orders.inbox` already exists with different arguments, redeclaring it fails with `406 PRECONDITION_FAILED`.

Do not confuse two facts:

1. `AmqpRejectAndDontRequeueException` only tells the container to **ask the broker not to requeue**.
2. **The broker is what actually dead-letters.** If the DLX is missing, bindings are wrong, permissions fail, or no destination queue exists, messages will not be retained as expected.

**Quarantine queues** should have restricted read/write permissions, defined retention, and a controlled manual or automated inspection process. Never let the primary consumer loop over broken messages silently without visibility.

## 9. Testing Broken JSON Without Passing Through a Converter

To test pre-listener failures, send **raw bytes** directly, because `RabbitTemplate.convertAndSend(...)` with a valid DTO produces valid JSON. `RabbitTemplate.send(...)` lets you publish a `Message` with an intentionally broken body.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class InvalidMessagePublisher {
    private final RabbitTemplate template;

    public InvalidMessagePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishMalformedJson() {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setMessageId(UUID.randomUUID().toString());

        byte[] badBody = "{\"orderId\": ".getBytes(StandardCharsets.UTF_8);
        template.send(
                "orders.events",
                "orders.created",
                new Message(badBody, props));
    }
}
```

When `@RabbitListener` expects `OrderCreatedEvent` and the factory has a Jackson converter, this body causes a parse error. Under the default `ConditionalRejectingErrorHandler`, the message is flagged fatal and rejected without requeue. If the Section 8 topology/DLX is declared, the message moves to `billing.orders.invalid`.

To run the send in a project, register `InvalidMessagePublisher` as a Spring bean or invoke it from a runner/controller in a **test environment**. Never inject malformed payloads into a live production queue serving business traffic.

### Sending the Wrong Content Type to Observe Another Branch

If you send a valid JSON body with `contentType=text/plain`, the JSON converter may **skip parsing it as JSON** and return `byte[]`, after which Spring fails to convert bytes into the method's DTO—or behave differently depending on converter/version/config. This is still a **pre-listener** error, though not necessarily a Jackson parse exception.

When diagnosing failures, log `contentType`, `contentEncoding`, exception class, and cause chain rather than just printing "Invalid JSON."

## 10. When to Retry, When to Reject?

Never apply a single retry policy to every exception.

| Failure | Likely to Self-Heal on Redelivery of *Same Bytes*? | Preferred Action |
| --- | :---: | --- |
| Malformed JSON syntax | No | Reject without requeue, DLQ, fix producer |
| Charset/`contentType` violates contract | Usually no | Quarantine and fix metadata/producer |
| Type header points to untrusted/missing Java class | No if consumer config unchanged | Restrict type mapping, fix contract |
| Unsupported schema version | No until service upgraded | DLQ / dedicated version handler |
| Missing required field | No | Validate + reject/DLQ |
| Database disconnected | Possibly | Bounded retry with backoff, then DLQ/alert |
| Downstream HTTP 503 | Possibly | Bounded retry, circuit breaker if appropriate |
| Message processed but ack lost on disconnect | Possibly redelivered | Idempotent handling keyed by `eventId` |

For transient errors, use **bounded retries** at the consumer or a properly delayed retry queue; once exhausted, move to a DLQ or raise an alert. For unconvertible payloads, never use TTL/DLX to bounce them right back into the same main queue repeatedly.

### A Spring Boot Configuration to Understand Clearly

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: true
        retry:
          enabled: false
```

This keeps default requeue behavior for normal handler exceptions and **does not enable retry advice**. Even with `default-requeue-rejected: true`, `ConditionalRejectingErrorHandler` still rejects fatal conversion errors with `requeue=false`. If enabling retry advice, define which exceptions should retry and how exhaustion is handled; Spring Retry can repeat processing attempts even before the listener method executes.

**Never simply set `default-requeue-rejected: false` and assume you have a DLQ.** Without a configured DLX, failing messages may be discarded. Always provision and verify the dead-letter route first.

## 11. Observability to Distinguish Pre-Listener Errors from Business Errors

Monitor at least four signal groups:

| Group | Example Metric / Log | Meaning |
| --- | --- | --- |
| Message validity | `message_conversion_failed_total`, content type, schema version | Contract mismatch between producer and consumer |
| Listener activity | `listener_invoked_total`, `listener_failed_total` | When conversion fails, method invocation counts do not rise |
| Broker handling | `messages_ready` on DLQ, reject/dead-letter events | Where failing messages landed |
| Infrastructure stability | Channel/connection shutdowns, redeliveries, consumer count | Separate data errors from broker/network issues |

Some monitoring stacks do not expose all of these out of the box; the `_total` names in the table are **suggested application-defined metrics**, not a claim that RabbitMQ/Spring exports those exact names by default.

Safe log format suggestion:

```text
level=WARN
queue=billing.orders.inbox
messageId=3c770cb5-7e58-4247-a09b-82b88ec38f25
contentType=application/json
schemaVersion=1
stage=amqp-conversion
exception=MessageConversionException
action=reject-no-requeue
```

Never log full raw payloads by default. Malformed messages can contain sensitive data, massive payloads, or control characters intended to corrupt log structure. When raw bodies must be retained for debugging, use an access-controlled quarantine with bounded retention.

### Diagnostic Checklist When Troubleshooting

1. Did RabbitMQ actually route the message to the right queue/vhost?
2. Is the body UTF-8 JSON matching the published contract? Is `contentType` accurate?
3. Is the listener container using `SimpleMessageConverter` or a Jackson converter?
4. Did the exception originate in Jackson, Spring Messaging argument conversion, or the Java method?
5. Did `ConditionalRejectingErrorHandler` mark it fatal? Was the message rejected, requeued, or moved to DLQ?
6. Are the DLX, binding, permissions, and destination queue properly configured to retain it?
7. If the message already traversed a DLX (`x-death`), is the handler discarding fatals to prevent loops?

## 12. Hands-On Lab: Verifying Failures Before the Listener Runs

**Prerequisites:** Test RabbitMQ, Spring Boot with `spring-boot-starter-amqp`, the converter bean from Section 4, topology/DLQ from Section 8, and a listener receiving `OrderCreatedEvent` as in Section 5. For Spring AMQP 3.x, use `Jackson2JsonMessageConverter`; for Spring AMQP 4.x, use `JacksonJsonMessageConverter`.

### Experiment A — Valid JSON

1. Publish valid raw JSON:

   ```json
   {
     "eventId": "evt-1001",
     "eventType": "orders.created",
     "schemaVersion": 1,
     "orderId": "ORD-1001"
   }
   ```

2. Set `contentType=application/json` and send to `orders.events` with routing key `orders.created`.
3. Verify `BillingListener.handle(...)` runs once for that delivery; in real consumers, still prepare for redeliveries.

### Experiment B — Malformed JSON Syntax

1. Use `InvalidMessagePublisher.publishMalformedJson()` to send `{"orderId": `.
2. Place a breakpoint/log at the top of `BillingListener.handle`; confirm the method **is never invoked** because conversion fails.
3. Inspect the exception chain and `ConditionalRejectingErrorHandler`.
4. Check that the message was dead-lettered to `billing.orders.invalid` when DLX is configured; confirm broker metadata includes the `rejected` reason.
5. Inspect `messageId` and metadata from the raw message; avoid dumping full payloads in production logs.

### Experiment C — Mismatched Content Type

1. Publish a **valid JSON body** with `contentType=text/plain`.
2. Record what the converter returns and which conversion step fails on your version.
3. Fix `contentType=application/json` and resend **on the test vhost**, confirming the DTO builds properly.
4. Explain why a type conversion exception differs from a JSON parse exception.

### Experiment D — Separating Business Errors from Pre-Listener Errors

1. Send valid JSON so the method is actually invoked.
2. Temporarily make the method throw an exception simulating a database timeout; observe requeue/retry policy.
3. Restore desired `default-requeue-rejected` and configure bounded retries if needed.
4. Send a message with `schemaVersion=99` and validate inside the method (or at pre-invocation validation if configured); reject without requeue for unsupported version.
5. Never replay syntactically invalid messages from the DLQ back to the main queue until fixing the data or producer.

### Completion Criteria

You can pinpoint whether **an error occurred at conversion, argument binding, or inside the listener**, explain why `try/catch` inside the listener misses pre-invocation errors, and demonstrate fatal messages being quarantined in a DLQ when topology is configured.

## 13. Self-Check Questions

1. Why can RabbitMQ deliver a message while `@RabbitListener` is never invoked?
2. How do the two conversion stages of an annotated listener differ?
3. Does a valid JSON body with `contentType=text/plain` always cause Jackson to throw a parse exception?
4. Which exceptions does the default `ConditionalRejectingErrorHandler` treat as fatal?
5. Why can `defaultRequeueRejected=true` still result in `requeue=false`?
6. How does `RabbitListenerErrorHandler` differ in scope from the container's `ErrorHandler`?
7. When `convertedMessage` is `null` in `RabbitListenerErrorHandler`, which object provides the message ID and content type?
8. Why doesn't rejecting without requeue automatically guarantee the message is stored in a DLQ?
9. How does the `x-death` header relate to infinite loop risks for fatal messages?
10. When using `AcknowledgeMode.MANUAL`, who settles the delivery if an error occurs before the listener method?
11. At which layer can adding a new required field to the JSON contract cause failures?
12. When should you use retry with backoff vs. quarantining the message immediately?

## References

- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversions, `defaultRequeueRejected`, `x-death`, and manual ack.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): two conversion stages before invoking `@RabbitListener`.
- [Spring AMQP — Handling Exceptions in Annotated Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): `RabbitListenerErrorHandler` and raw AMQP messages on conversion failures.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): Jackson JSON converters, content type, and type mapping.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration for `RabbitTemplate`, `MessageConverter`, and listener factories.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering triggers, policy configuration, DLX/bindings, `x-death`, and operational limits.

**Takeaway:** Not every consumer failure happens inside the `@RabbitListener` body. If the body or metadata causes conversion to fail, Spring can reject the message **before the method starts**, governed by listener container policy. Safe operations require pinpointing where errors happen, distinguishing fatal from transient failures, provisioning verified DLX/DLQ routes, and replaying broken messages only after fixing their root cause.
