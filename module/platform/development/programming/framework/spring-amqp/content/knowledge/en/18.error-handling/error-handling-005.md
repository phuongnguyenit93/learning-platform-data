# ConditionalRejectingErrorHandler and FatalExceptionStrategy

A RabbitMQ consumer receives a JSON message but cannot convert it into a Java object because the JSON is malformed. The `@RabbitListener` method **never even ran**, so who decides whether that message should be redelivered, discarded, or moved to a dead-letter queue (DLQ)? If it is simply requeued, the consumer will receive the exact same bad payload and fail forever.

In **Spring AMQP**, `ConditionalRejectingErrorHandler` is an error handler at the **listener container layer**. It asks a **`FatalExceptionStrategy`** whether an exception is *fatal*. When classified as fatal, the handler typically translates the error into `AmqpRejectAndDontRequeueException` so the container **rejects the delivery without requeueing**; if the queue is configured with a dead-letter exchange (DLX), the broker can route the message to a DLQ.

This is a very useful mechanism, yet its limits must be clear: **fatal does not mean every exception**, **not requeueing does not mean the message always reaches a DLQ**, and **an error handler does not guarantee business work committed**. This lesson belongs to the **Error Handling** chapter of the **SPRING_AMQP** module. We will combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, dead-lettering, transactions, and observability to design reliable consumers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Locate `ConditionalRejectingErrorHandler` along the message path from RabbitMQ to `@RabbitListener`.
2. Distinguish errors occurring **before listener invocation** (such as conversion) from errors raised **inside the business method**.
3. Explain `FatalExceptionStrategy`, `DefaultExceptionStrategy`, `AmqpRejectAndDontRequeueException`, and how they affect requeueing.
4. Understand why fatal errors typically require rejecting without requeueing, whereas transient infrastructure errors need bounded retries with backoff.
5. Configure a Spring Boot listener with a custom error handler, JSON converter, queue/DLX/DLQ, and test failing messages.
6. Recognize edge cases involving `x-death`, `MANUAL` acknowledgement, and listener container recovery.
7. Observe, troubleshoot, and design idempotency/outbox when messages may be redelivered.

## 2. Where Does the Error Handler Sit in the Processing Path?

A typical processing path:

~~~mermaid
flowchart TD
    P["Producer / RabbitTemplate"] --> X["Exchange + binding"]
    X --> Q["RabbitMQ Queue"]
    Q --> C["Listener container<br/>SMLC or DMLC"]
    C --> V["Message conversion<br/>and argument binding"]
    V --> L["@RabbitListener<br/>business logic"]
    V -->|"Exception before calling listener"| H["ConditionalRejectingErrorHandler"]
    L -->|"Exception inside listener"| H
    H --> S{"FatalExceptionStrategy<br/>isFatal(exception)?"}
    S -->|"fatal=true"| R["AmqpRejectAndDontRequeueException<br/>no requeue"]
    S -->|"fatal=false"| N["Keep exception<br/>container applies reject/requeue policy"]
    R --> DX["DLX if queue configured<br/>or drop message"]
    N --> T["Retry/requeue/reject<br/>per container and advice"]
~~~

**Note:** This diagram is a conceptual model and does not depict every internal branch. Spring may use listener adapters, advice chains, method-level error handlers, and multi-layered exception wrappers. The final ACK/NACK decision also depends on container type, acknowledgement mode, and retry configuration.

### Two Error-Handling Places Easily Confused

| Mechanism | At Which Layer? | What Does It Typically Handle? |
|---|---|---|
| `ConditionalRejectingErrorHandler` | **Listener container** | Classifies exceptions and turns fatals into reject-without-requeue requests |
| `FatalExceptionStrategy` | **Strategy invoked by container error handler** | Determines which exceptions are considered fatal |
| `@RabbitListener(errorHandler = "...")` / `RabbitListenerErrorHandler` | **Listener adapter/endpoint** | Handles errors at the listener method level; depending on failure path, does not fully replace container error handler |
| Retry interceptor / advice chain | Wraps invocation per configuration | Retries with configured attempts, backoff, and recoverer |
| `basicNack` / `basicReject` | AMQP consumer acknowledgement | Decides requeue vs. no requeue at the broker |
| DLX/DLQ | **Broker topology** | Receives dead-lettered messages if routing succeeds |

**`ConditionalRejectingErrorHandler` does not handle `RabbitTemplate` errors on the producer** (such as publishing to a non-existent exchange). Producers need publisher confirms/returns and their own error policy. Nor does it decide which queue holds a message; that belongs to RabbitMQ exchanges, bindings, and DLXs.

## 3. Why Is Fatal Classification Necessary?

Consider three scenarios:

1. The producer sends bytes `{"eventId":`, truncated JSON. Putting it back on the queue every time repeats the deserialization failure.
2. The producer sends valid JSON, but the schema is missing a required field. Even if the handler runs, it finds unprocessable data. Retrying the exact same message will not fix the data.
3. The message is completely valid, but the database is timing out. The payload is not wrong; retrying **after a delay** may succeed.

| Error Group | Examples | Typically Appropriate Handling |
|---|---|---|
| **Fatal at listener infrastructure** | JSON conversion exception, listener argument conversion/type mismatch | Reject without requeue; DLQ to investigate or fix/replay |
| **Fatal by business contract** | Unsupported event version, invalid order code unfixable by retry | Classify intentionally, reject without requeue or persist appropriate business state |
| **Transient error** | Database/network timeout, downstream returns 503 | **Bounded retry with backoff**, then recovery/DLQ |
| **Unknown outcome** | DB committed, but channel dropped before ACK | Redelivery possible; check idempotency, do not blindly treat as fatal |
| **Programming bug** | `NullPointerException` from a code defect | Do not assume every bug is bad data; classify, alert, and prevent hot retries |

The word *fatal* here refers to **how the strategy classifies an exception in the message-receiving path**, not an assertion that the JVM crashed or the entire broker is down.

### The Final Decision Depends on Multiple Factors

~~~text
Exception
   ├─ Error handler treats as fatal
   │    └─ AmqpRejectAndDontRequeueException
   │         └─ reject/nack requeue=false
   │              └─ DLQ if DLX/binding valid; otherwise may be dropped
   │
   └─ Not fatal
        └─ container/retry advice continues handling
             ├─ may requeue if policy permits
             └─ may reject without requeue if configuration requires
~~~

Therefore, **`isFatal(exception)==false` does not guarantee the broker will requeue**, and `isFatal(exception)==true` alone does not guarantee the message reaches a DLQ. You must inspect the entire processing path.

## 4. How Does `ConditionalRejectingErrorHandler` Work?

### 4.1. General Mechanism

In modern Spring AMQP containers, `ConditionalRejectingErrorHandler` is typically the default error handler. When it receives an exception from the listener execution path, the handler:

1. Logs error details at an appropriate log level.
2. Checks whether the cause chain already contains `AmqpRejectAndDontRequeueException`, avoiding unnecessary re-wrapping.
3. Calls `FatalExceptionStrategy.isFatal(Throwable)`.
4. If classified as fatal, creates or propagates a **do-not-requeue** signal to the container.
5. If not fatal, lets the container/retry infrastructure handle the exception per current policy.

In Java terms, you can picture it as:

~~~java
// Conceptual model, NOT the full library source code:
if (exceptionStrategy.isFatal(exception)) {
    throw new AmqpRejectAndDontRequeueException(
            "Fatal listener exception", exception);
}
// Other cases are handled according to container configuration.
~~~

In reality, there is also special handling for the `x-death` header, acknowledgement modes, exception chains, and library-version settings. Do not treat this pseudocode as a substitute for Spring's infrastructure.

### 4.2. Exceptions Commonly Considered Fatal by the Default Strategy

`ConditionalRejectingErrorHandler.DefaultExceptionStrategy` primarily recognizes a set of errors **unlikely to self-heal by simply requeueing the same message**:

| Exception / Error Group | When Commonly Encountered | Why Usually Fatal? |
|---|---|---|
| `org.springframework.amqp.support.converter.MessageConversionException` | Converting AMQP body to application data | Body cannot be decoded/converted in expected format |
| `org.springframework.messaging.converter.MessageConversionException` | Converting payload at Spring Messaging layer | Cannot map content into listener parameter type |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentNotValidException` | Validating listener parameters | Data fails validation constraints |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentTypeMismatchException` | Binding parameter types | Incompatible data type |
| `NoSuchMethodException` | Resolving message handler method | No matching handler found |
| `ClassCastException` | Type cast error in dispatch path | Cannot invoke with expected type |

This list reflects the fatal groups commonly documented in Spring AMQP for `DefaultExceptionStrategy`; specific versions may differ. The strategy inspects the **exception and its inner causes**, not only the outermost exception class name.

**Do not assume `IllegalArgumentException`, `IOException`, or every `RuntimeException` is fatal under the default strategy.** If an application wants a specific business error treated as fatal, declare that explicitly in a custom strategy or throw `AmqpRejectAndDontRequeueException` directly.

### 4.3. Conversion Errors Can Happen Before the Listener Method Runs

Example:

~~~java
@RabbitListener(queues = "orders.work")
public void receive(OrderCreatedEvent event) {
    // If body is not valid JSON, execution may never reach this line.
    orderService.process(event);
}
~~~

With a JSON converter, Spring must parse the body and populate `OrderCreatedEvent` **before** calling `receive`. If parsing fails, a `try/catch` placed **inside** the method cannot catch it. The container error handler is the crucial place to handle such pre-listener errors.

## 5. `FatalExceptionStrategy` and Extending `DefaultExceptionStrategy`

`FatalExceptionStrategy` is the interface used to ask: **is the given exception fatal?** Implementing `isFatal(Throwable)` directly from scratch is possible, but you must carefully handle wrapper exceptions (like `ListenerExecutionFailedException`) and the default fatal error types.

In many applications, a safer approach is to **extend `ConditionalRejectingErrorHandler.DefaultExceptionStrategy`**, keeping built-in classifications and adding only the business exceptions you know cannot recover via retry.

### 5.1. Defining a Business Exception

~~~java
public class InvalidOrderEventException extends RuntimeException {
    public InvalidOrderEventException(String message) {
        super(message);
    }
}
~~~

This exception represents a **message violating the data contract** (for example, an invalid ID), not temporary database/network failures.

### 5.2. Extending the Default Strategy

~~~java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

public class OrderFatalExceptionStrategy extends
        ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof InvalidOrderEventException
                || super.isUserCauseFatal(cause);
    }
}
~~~

Key points to remember:

- `isUserCauseFatal` is a hook on `DefaultExceptionStrategy` in compatible Spring AMQP lines. It lets you add **application-specific error types** while retaining default classifications.
- Mark an exception fatal only when **retrying the exact same event cannot make it valid**. A temporary synchronization race or missing prerequisite data is not necessarily fatal.
- If you implement `FatalExceptionStrategy` completely from scratch, you must handle wrappers and framework conversion exceptions yourself; otherwise, naturally fatal conversion errors could accidentally be treated as retryable.
- Verify the API against your project's exact Spring AMQP version. Do not mix classes/imports from different library versions.

### 5.3. Comparing Alternative Approaches

| Approach | When to Use | Trade-off |
|---|---|---|
| Extend `DefaultExceptionStrategy` | A few business exceptions need to join the fatal group | Preserves default fatal handling with minimal code |
| Implement `FatalExceptionStrategy` directly | Complex error taxonomy requiring full control | Must inspect full cause chains and framework conversion errors |
| Throw `AmqpRejectAndDontRequeueException` in handler | Business code knows exactly when not to requeue | Does not catch conversion errors happening before handler runs |
| Retry advice + recoverer | Need to retry transient errors with backoff/attempt limits | Must configure retry boundaries, recovery, and loss prevention |

**Do not dump an arbitrary list of exceptions into the fatal group just to "keep the queue clean."** That can reject valid messages during brief DB hiccups without giving them needed retries.

## 6. Frequently Overlooked Configuration Settings

### 6.1. `defaultRequeueRejected` Is Not `FatalExceptionStrategy`

On a listener container, `defaultRequeueRejected` sets the default requeue policy when a listener fails. In Spring Boot, for example:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: true
~~~

With `true`, an ordinary exception not converted to **no-requeue** can cause the broker to put the message back onto the queue. However, **`AmqpRejectAndDontRequeueException` can override this decision** to reject without requeueing.

If you set `default-requeue-rejected: false`, **even many non-fatal errors may be rejected without requeueing**. That makes it hard in a lab to distinguish "fatal per strategy" from "non-fatal." In production, do not rely on `true` or `false` as your sole retry solution: retries need **limits and backoff**.

### 6.2. `discardFatalsWithXDeath` and Dead-Letter Loops

Once a message has been dead-lettered, RabbitMQ may attach `x-death` history to its headers. If an application or topology moves messages from the DLQ **back to the origin queue** while keeping this metadata, and the message keeps triggering a fatal error, bouncing back and forth can create a loop.

`ConditionalRejectingErrorHandler` provides the **`discardFatalsWithXDeath`** option (usually enabled by default in modern versions): on the appropriate path, a **fatal message carrying an `x-death` header** can be **discarded/ACKed to stop repeated dead-lettering**, rather than bouncing endlessly.

**Important consequence:** a message replayed from a DLQ may **not be dead-lettered a second time** if it still fails fatally and retains `x-death`. If your replay workflow must keep every message, design a dedicated quarantine store, audit trail, controlled replay, and matching configuration. Never disable loop protection blindly without evaluating the topology.

~~~java
// Configure only for special requirements, not toggled arbitrarily by default.
ConditionalRejectingErrorHandler handler =
        new ConditionalRejectingErrorHandler(
                new OrderFatalExceptionStrategy());
// handler.setDiscardFatalsWithXDeath(false);
// Consider only once an alternative dead-letter loop prevention mechanism is in place.
~~~

The `x-death` header is **dead-letter history**, not an exact counter of every `basicNack(..., requeue=true)`. Do not use it as an idempotency key or infer application retry counts from it.

### 6.3. `rejectManual` and Errors Before `@RabbitListener`

In `AcknowledgeMode.MANUAL`, normal listener code calls `basicAck`/`basicNack`. However, if **JSON conversion fails before the method runs**, it never gets the chance to ACK or NACK.

Modern Spring AMQP versions let `ConditionalRejectingErrorHandler` **reject fatal messages even in manual mode**, via the `rejectManual` option (typically defaulting to `true` in supported versions). When using manual ack, verify your actual version and configuration instead of assuming a `catch` inside the listener will handle every conversion error.

~~~java
ConditionalRejectingErrorHandler handler =
        new ConditionalRejectingErrorHandler(
                new OrderFatalExceptionStrategy());
handler.setRejectManual(true);
~~~

**Do not assume manual mode allows ACKing twice.** For deliveries where the listener **was invoked**, the application must use the current channel/tag and make exactly one acknowledgement decision; do not ACK on your own if the container already handled a pre-listener fatal rejection.

## 7. Spring Boot Lab: Topology and Error-Handling Setup

The following lab demonstrates **both conversion errors and business errors classified as fatal**.

We use:

- Direct exchange: `demo.error.events`.
- Work queue: `demo.error.work`.
- Routing key: `order.created`.
- Dead-letter exchange: `demo.error.dlx`.
- Dead-letter queue: `demo.error.dlq`.
- Consumer: `@RabbitListener` receiving DTO `OrderCreatedEvent`.
- JSON converter: converts UTF-8 JSON body to the record.
- Error handler: `ConditionalRejectingErrorHandler` with `OrderFatalExceptionStrategy`.

### 7.1. RabbitMQ and Dependencies

To run a local broker:

~~~bash
docker run -d --name rabbitmq-error-handler-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

Management UI: `http://localhost:15672`, lab credentials `lab/lab123456`. Use these credentials **in learning environments only**, never in production. If another broker already occupies those ports, reuse it or change port mappings.

Example targets **Java 17+, Spring Boot 3.x / Spring AMQP 3.x**, and Jackson 2:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-json</artifactId>
    </dependency>
</dependencies>
~~~

These dependencies belong in a Spring Boot project with parent/BOM version management. Exact APIs may change in newer Spring Boot/Spring AMQP lines using Jackson 3; pick `MessageConverter` and Jackson imports matching your project version.

`src/main/resources/application.yml`:

~~~yaml
server:
  port: 8080

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: true
~~~

**`default-requeue-rejected: true` is used solely to clearly highlight the effect of the fatal strategy in this lab.** Do not deliberately publish messages that trigger continuous non-fatal exceptions with this setting, as it can create a **hot requeue loop**. In real operations, configure bounded retries/backoff and a recoverer.

### 7.2. Exchange, Queue, and DLX

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ErrorLabTopology {

    @Bean
    DirectExchange errorEventsExchange() {
        return new DirectExchange("demo.error.events", true, false);
    }

    @Bean
    DirectExchange errorDlx() {
        return new DirectExchange("demo.error.dlx", true, false);
    }

    @Bean
    Queue errorWorkQueue() {
        return QueueBuilder.durable("demo.error.work")
                .deadLetterExchange("demo.error.dlx")
                .deadLetterRoutingKey("order.invalid")
                .build();
    }

    @Bean
    Queue errorDlq() {
        return QueueBuilder.durable("demo.error.dlq").build();
    }

    @Bean
    Binding errorWorkBinding(Queue errorWorkQueue,
                             DirectExchange errorEventsExchange) {
        return BindingBuilder.bind(errorWorkQueue)
                .to(errorEventsExchange)
                .with("order.created");
    }

    @Bean
    Binding errorDeadBinding(Queue errorDlq,
                             DirectExchange errorDlx) {
        return BindingBuilder.bind(errorDlq)
                .to(errorDlx)
                .with("order.invalid");
    }
}
~~~

Spring Boot can auto-configure `RabbitAdmin` to declare these beans on the broker upon connecting. If a queue with the same name already exists with different arguments, RabbitMQ may return `PRECONDITION_FAILED - inequivalent arg`; never delete a queue holding data as a hasty fix.

~~~mermaid
flowchart LR
    P["RabbitTemplate"] --> E["demo.error.events"]
    E -->|"order.created"| Q["demo.error.work"]
    Q --> C["@RabbitListener<br/>OrderCreatedEvent"]
    C -->|"Valid"| A["Container AUTO ACK"]
    C -->|"Fatal exception"| R["Reject, requeue=false"]
    R --> DX["demo.error.dlx"]
    DX -->|"order.invalid"| DLQ["demo.error.dlq"]
~~~

### 7.3. DTO and Business Exception

~~~java
public record OrderCreatedEvent(
        int schemaVersion,
        String eventId,
        String orderId) {
}
~~~

When Jackson encounters invalid syntax, converting the payload into the record can fail **before entering the listener**. When JSON is syntactically valid but `orderId` starts with `BAD-`, the listener itself throws `InvalidOrderEventException`.

~~~java
public class InvalidOrderEventException extends RuntimeException {
    public InvalidOrderEventException(String message) {
        super(message);
    }
}
~~~

In real applications, thoroughly validate `schemaVersion`, `eventId`, `orderId` format, and required fields. A record with `String` fields can deserialize with `null` if fields are omitted; **successful deserialization does not prove a valid data contract**.

### 7.4. Configuring JSON Converter and Error Handler on the Exact Factory

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ErrorLabListenerConfig {

    @Bean("errorOrdersFactory")
    SimpleRabbitListenerContainerFactory errorOrdersFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Inherit Boot settings: connection, prefetch, ack mode, etc.
        configurer.configure(factory, connectionFactory);

        // Explicitly configure converter on the factory in use.
        factory.setMessageConverter(new Jackson2JsonMessageConverter());

        // Fatal = default conversion errors + InvalidOrderEventException.
        ConditionalRejectingErrorHandler handler =
                new ConditionalRejectingErrorHandler(
                        new OrderFatalExceptionStrategy());

        factory.setErrorHandler(handler);
        return factory;
    }
}
~~~

And the strategy class introduced in section 5:

~~~java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

public class OrderFatalExceptionStrategy extends
        ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof InvalidOrderEventException
                || super.isUserCauseFatal(cause);
    }
}
~~~

**Why configure a dedicated factory?** This guarantees you know exactly which listeners use this error handler. Defining a standalone `ErrorHandler` `@Bean` and assuming every container picks it up automatically is unreliable, especially when the app defines multiple custom container factories. In this example, the handler is wired **directly onto the factory** and `@RabbitListener` must reference that factory name.

If your project uses Jackson 3, the converter API may be `JacksonJsonMessageConverter` instead of `Jackson2JsonMessageConverter`. Adjust to match your project's managed libraries.

### 7.5. Listener Handling Valid Data and Fatal Business Errors

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ErrorLabOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(ErrorLabOrderListener.class);

    @RabbitListener(
            id = "errorLabOrderListener",
            queues = "demo.error.work",
            containerFactory = "errorOrdersFactory")
    public void receive(OrderCreatedEvent event) {

        // If JSON is malformed, Spring may fail before calling this.
        log.info("LISTENER_INVOKED eventId={} orderId={}",
                event.eventId(), event.orderId());

        if (event.schemaVersion() != 1
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.orderId().startsWith("BAD-")) {
            throw new InvalidOrderEventException(
                    "Invalid message or unsupported schema");
        }

        // Production: idempotent processing, DB commit, then container AUTO ACK.
        log.info("PROCESSED eventId={}", event.eventId());
    }
}
~~~

Under `AUTO`:

- Listener completes without throwing → container ACKs delivery.
- Malformed JSON → conversion error occurs, default strategy typically treats it as fatal → reject without requeue.
- Valid JSON, `InvalidOrderEventException` thrown → custom strategy treats it as fatal → reject without requeue.

In both fatal branches, the **DLQ can receive the message** if the DLX and binding are valid. Note that a rejected message may fail to reach the DLQ if the DLX does not exist, routing mismatches, permissions are missing, or broker operational errors occur; always observe actual outcomes.

### 7.6. Publisher Generating Three Test Cases

To intentionally send **raw JSON bytes** and simulate malformed bodies, use `RabbitTemplate.send` with `Message`/`MessageProperties`. This avoids relying on the producer-side converter when crafting invalid JSON.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/error-handler")
public class ErrorLabPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper objectMapper;

    public ErrorLabPublisher(RabbitTemplate rabbitTemplate,
                             ObjectMapper objectMapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.objectMapper = objectMapper;
    }

    @PostMapping("/send")
    public ResponseEntity<Map<String, String>> send(
            @RequestParam(defaultValue = "valid") String mode)
            throws JsonProcessingException {

        if (!mode.equals("valid")
                && !mode.equals("malformed")
                && !mode.equals("invalid")) {
            return ResponseEntity.badRequest()
                    .body(Map.of("error", "mode must be valid/malformed/invalid"));
        }

        String eventId = UUID.randomUUID().toString();
        byte[] body;

        if (mode.equals("malformed")) {
            // Intentionally missing value and closing JSON brace.
            body = "{\"schemaVersion\":1,\"eventId\":"
                    .getBytes(StandardCharsets.UTF_8);
        } else {
            String orderId = mode.equals("invalid")
                    ? "BAD-1002" : "ORD-1001";
            OrderCreatedEvent event =
                    new OrderCreatedEvent(1, eventId, orderId);
            body = objectMapper.writeValueAsBytes(event);
        }

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding("utf-8");
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setHeader("eventId", eventId);

        rabbitTemplate.send(
                "demo.error.events",
                "order.created",
                new Message(body, properties));

        return ResponseEntity.accepted()
                .body(Map.of("eventId", eventId, "mode", mode));
    }
}
~~~

HTTP `202 Accepted` only indicates the application invoked the send call without a synchronous error in the endpoint; **it does not prove the broker returned a publisher-confirm ACK**, routed the message, or that a listener ACKed it. Enable publisher confirms/mandatory returns when business logic requires observing those stages. In the lab, avoid flooding malformed requests automatically since they accumulate in the DLQ.

## 8. Experiment: Which Error Goes Where?

Start RabbitMQ first, then Spring Boot. Ensure the application has `@SpringBootApplication` scanning the package containing the configs/DTO/controller/listener.

### 8.1. Valid Message

~~~bash
curl -X POST "http://localhost:8080/lab/error-handler/send?mode=valid"
~~~

Expected logs similar to:

~~~text
LISTENER_INVOKED eventId=... orderId=ORD-1001
PROCESSED eventId=...
~~~

Once the container ACKs successfully, the message leaves Unacked state; there is no reason for it to enter the DLQ.

### 8.2. JSON Corrupted Before Calling Listener

~~~bash
curl -X POST "http://localhost:8080/lab/error-handler/send?mode=malformed"
~~~

Expected behavior:

- JSON converter hits a parse/conversion error.
- Logs may show the conversion exception and the handler classifying it as fatal.
- **No `LISTENER_INVOKED` line for this event**, because the failure happened before the DTO-accepting method was called.
- Handler triggers **reject without requeue**; with valid topology, the message appears in `demo.error.dlq`.

To match the exact event, use `messageId`/header `eventId` across producer, logs, and DLQ messages. Do not rely on log ordering across threads or distinct messages.

### 8.3. Valid JSON, Business Error Marked Fatal

~~~bash
curl -X POST "http://localhost:8080/lab/error-handler/send?mode=invalid"
~~~

Expected behavior:

- Converter successfully constructs the DTO.
- Listener **is invoked** and logs `LISTENER_INVOKED` with `BAD-1002`.
- Listener throws `InvalidOrderEventException`.
- `OrderFatalExceptionStrategy` classifies this exception as fatal; the error handler triggers reject without requeue.
- Message can route to `demo.error.dlq`.

If replaced by a non-fatal exception with `default-requeue-rejected: true` and no retry/backoff, the message could redeliver continuously. **Never run such loop experiments on brokers carrying important traffic.**

### 8.4. Observation Matrix

| Mode | Enters `@RabbitListener`? | Cause of Error | Expected Decision | Queue Result |
|---|---|---|---|---|
| `valid` | Yes | None | Container ACK | Not in DLQ |
| `malformed` | **No** | Jackson/message conversion | Default fatal → reject without requeue | DLQ if routing valid |
| `invalid` | Yes | `InvalidOrderEventException` | Custom fatal → reject without requeue | DLQ if routing valid |

On Windows PowerShell, use `curl.exe` instead of the `curl` alias if needed. The outcomes in the table assume **one** listener consumer on the lab queue, healthy broker/topology, and no interfering external policies.

## 9. Why Not Use `default-requeue-rejected=false` Instead of a Fatal Strategy?

Setting `default-requeue-rejected: false` can indeed cause many exceptions to be rejected without requeue. However, it **does not replace** proper error classification:

| Choice | Advantage | Limitation |
|---|---|---|
| Only set `default-requeue-rejected=false` | Easily stops requeue loops for unhandled errors | Even transient DB/network errors get pushed straight to DLQ unless separate retry is configured |
| Use default `ConditionalRejectingErrorHandler` | Classifies many pre-listener errors where retrying is futile | Does not know application-specific business errors |
| Extend `DefaultExceptionStrategy` | Adds fatal business errors while keeping conversion/type-mismatch detection | Requires maintaining a clear exception taxonomy |
| Retry interceptor with backoff + recoverer | Retries transient errors finitely before terminal handling | Must pick right exception scope, attempts, delay, and recovery action |

Reliable designs usually **combine fatal classification with bounded retry/recovery policies**, rather than picking one boolean flag and ignoring error types.

### Suggested Bounded Retry Policy

~~~text
If conversion error or invalid event contract:
    -> fatal, reject without requeue, DLQ/quarantine

If transient network/DB error:
    -> bounded retry, backoff
    -> once threshold exhausted: recoverer, DLQ, or wait-for-intervention state

If business state already committed but ACK lost:
    -> redelivery may occur
    -> verify eventId already processed and ACK new delivery
~~~

Options include a Spring Retry advice chain, delay queue/TTL+DLX, delayed-message exchange (with appropriate plugin), or application-coordinated retry. Choose based on broker version, ordering guarantees, throughput, observability, and loop prevention.

**Never auto-retry conversion errors forever**: the same malformed JSON bytes will keep failing. Nor should you consider a DLQ message "successfully handled"; DLQs need investigation, remediation, or safe replay mechanisms.

## 10. What to Watch Out for with `MANUAL` Acknowledgement?

In `MANUAL` mode, the listener uses `com.rabbitmq.client.Channel` and the delivery's `deliveryTag`:

~~~java
@RabbitListener(queues = "demo.error.work", ackMode = "MANUAL")
public void receive(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        orderService.processIdempotently(message);
        channel.basicAck(tag, false);
    } catch (InvalidOrderEventException e) {
        channel.basicReject(tag, false);
    } catch (TemporaryProcessingException e) {
        // Illustrative only. Production must cap retries/backoff.
        channel.basicNack(tag, false, true);
    }
}
~~~

**This is an alternative pattern** and should not run concurrently with the lab's `AUTO` listener on the same queue. `orderService` and `TemporaryProcessingException` are application-defined types.

For errors occurring **inside the handler**, you control ACK/NACK directly. However, for **pre-listener conversion errors**, `receive` never runs, so the container error handler must handle the fatal delivery; this is why `rejectManual` matters.

Never ACK using a `deliveryTag` on a different channel or ACK twice. Tags are scoped to **one channel**; ACKing incorrectly can make RabbitMQ close the channel with `unknown delivery tag`. Once the application explicitly rejects/ACKs, do not let another layer confirm the same delivery.

## 11. `x-death`, DLQ Replay, and "Disappearing Messages"

A DLQ workflow might look like this:

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant Q as Work queue
    participant C as Consumer
    participant D as DLQ
    P->>Q: Publish invalid message
    Q->>C: Deliver
    C-->>Q: Fatal → reject requeue=false
    Q->>D: Dead-letter (x-death metadata)
    Note over D: Operator inspects/fixes data
    D->>Q: Replay unfixed message, still carrying x-death
    Q->>C: Deliver again
    C-->>Q: Fatal + x-death → may be discarded per config
~~~

If after replaying a message the operator sees it **does not return to the DLQ a second time**, check:

1. Does the message carry an `x-death` header from the prior dead-letter cycle?
2. Does `ConditionalRejectingErrorHandler` have `discardFatalsWithXDeath` enabled?
3. Is the exception on the new delivery still classified as fatal?
4. Did the broker route the message to another queue/vhost, or did the application ACK it?

This is not a reason to disable `discardFatalsWithXDeath` by default. If a replay sends back the exact same unfixed payload, a DLQ → work queue → DLQ loop wastes resources and obscures failures. Good designs maintain a **quarantine queue**, processing history, payload repair tools, replay caps, approvals, and audit trails.

When preserving evidence of failed messages is required, **store/record content and metadata according to security policy** in an investigative layer rather than relying on an infinite DLQ loop.

## 12. Error Handlers Cannot Guarantee Exactly-Once

Suppose a consumer:

1. Receives event `E-101`.
2. Updates the database and commits successfully.
3. Loses its connection to RabbitMQ **before the broker receives the consumer ACK**.
4. The broker redelivers the event, potentially with `redelivered=true`.

This scenario is **not a fatal conversion error**. `ConditionalRejectingErrorHandler` cannot deduce on its own that the database committed. The consumer must persist processing state by **`eventId` or business key** and perform durable duplicate checks, typically via transactions and unique constraints.

~~~text
BEGIN DATABASE TRANSACTION
    if eventId already processed:
        skip side effects
    else:
        apply business changes
        insert processed_event(eventId)
COMMIT
ACK current RabbitMQ delivery
~~~

If the ACK is lost, redelivery sees `processed_event(eventId)`, skips side effects, and ACKs the new delivery. This is **idempotent processing**, not exactly-once delivery from RabbitMQ.

When a producer both updates a DB and publishes events, consider a **transactional outbox** to reduce the risk of "DB committed but event never sent." Publisher confirms/returns handle producer-side observability; consumer acknowledgements/error handlers handle consumer-side delivery. Both complement each other without replacing one another.

## 13. Monitoring via RabbitMQ Management

Open RabbitMQ Management at `http://localhost:15672` (if plugin enabled), select **Queues and Streams / Queues**, and inspect `demo.error.work` and `demo.error.dlq`.

| Metric / Indicator | Interpretation | What to Watch Out For |
|---|---|---|
| `Ready` on work queue | Messages waiting for delivery | Growth may mean no consumers or consumers falling behind |
| `Unacked` | Deliveries sent by broker without terminal confirmation | Staying high may indicate hung listeners, forgotten ACKs, or connection issues |
| `Consumers` | Active consumers registered on queue | 0 may mean listener failed to start, wrong vhost/queue, or connection error |
| `demo.error.dlq` Ready | Messages awaiting investigation | DLQ growth is an alert, **not successful processing** |
| `Redeliver rate` | Rate of redelivered messages | Sustained high rate may mean requeue loops or connection drops |
| `x-death` on DLQ message | Dead-letter history | Does not equal total deliveries or in-listener retries |

For every error, log:

~~~text
time, eventId/messageId, queue, consumerTag, deliveryTag,
redelivered, exceptionClass, fatalClassification,
ackDecision, requeueFlag, xDeathPresent, traceId
~~~

**Security:** do not log full bodies or sensitive tokens by default. Use event IDs and sanitized error excerpts for tracing. If exceptions contain PII, normalize logs and restrict access.

### Limitations of UI Observation

Management does not keep a per-event ACK/NACK history. A snapshot showing `Ready=0, Unacked=0` **does not prove** an event succeeded functionally: it could have been ACKed, rejected and dead-lettered, discarded, or routed to another queue. Combine logs/error metrics, database state, and the DLQ.

## 14. Common Errors and Troubleshooting

| Symptom | Likely Cause | Fix |
|---|---|---|
| Malformed JSON keeps redelivering | Missing proper handler/strategy, requeue config, or exception wrapped/classified differently than expected | Inspect exception chain, listener factory, and reject policy |
| `InvalidOrderEventException` still requeues | Default strategy does not know custom exceptions | Extend `isUserCauseFatal` or throw a reject-specific exception where appropriate |
| DB timeout goes straight to DLQ | `default-requeue-rejected=false` with no bounded retry/recoverer | Redesign retries for transient errors; do not classify timeouts as fatal |
| Failing message disappears, missing from DLQ | Wrong DLX/binding, missing DLQ, or fatal with `x-death` discarded per config | Inspect topology, `x-death`, `discardFatalsWithXDeath` |
| No listener logs for malformed JSON message | Conversion error occurred **before** `@RabbitListener` invocation | Check container error handler, converter, and DLQ |
| Custom handler seems inactive | Listener uses default factory instead of `errorOrdersFactory` | Check `containerFactory`, bean name, and active factory |
| `rejectManual` seems not to handle poison messages | Different version, error handler not wired to container, wrong ACK mode | Check version, `setRejectManual`, container logs |
| `unknown delivery tag` | Double manual ACK, wrong channel, or mixing AUTO and MANUAL | Use exact channel/tag, acknowledge once per delivery |
| DLQ keeps growing despite deployed fix | Old events still malformed, producer still sending bad data, replay without fix | Group by `eventId`/`schemaVersion`, stop bad source, verify pipeline |
| Publisher confirm ACK received yet consumer fails | Confirms only mean broker accepted the publication | Monitor consumer ACK/error/DLQ and business state separately |
| Error handler floods logs | Hot poison-message requeue or logging huge bodies | Break loop, bound retries/backoff, standardize logging |

**Recommended diagnostic workflow:** locate the `eventId` → inspect topology/queue/vhost → verify listener factory and converter → read exception root cause → check fatal strategy → check ACK/requeue policy → inspect DLQ and `x-death` → cross-check business state.

## 15. Hands-On Exercises

**Exercise A — Comparing Conversion Errors and Handler Errors.** Send all three modes `valid`, `malformed`, `invalid`. Record which modes log `LISTENER_INVOKED`, their exceptions, and `demo.error.dlq` status. Explain why a `try/catch` inside the listener cannot catch malformed JSON errors.

**Exercise B — Disabling Custom Fatal Classification.** In an isolated lab copy, remove the `InvalidOrderEventException` check from the custom strategy. With `default-requeue-rejected=true`, predict the outcome if no bounded retry exists. **Never create sustained requeue loops on a broker serving real applications.**

**Exercise C — Testing a DLQ Without a Binding.** In an isolated test environment, change the DLX routing key to one with no bound queue. Send a malformed message. Explain why `reject without requeue` does not guarantee the message will be saved in a DLQ.

**Exercise D — Recovering Messages from the DLQ.** Simulate a message carrying `x-death` and replay it without fixing the payload. Outline policies for loop prevention, auditing, and controlled replay; explain the role of `discardFatalsWithXDeath`.

**Exercise E — MANUAL Acknowledgement.** Design a manual-ack listener receiving raw `Message`, processing idempotently, and ACKing only after DB commit. Analyze pre-listener conversion failures, ACK failures from closed channels, and the container error handler's role.

**Exercise F — Designing Retries.** For a 5-second database timeout on valid JSON, propose backoff, max attempts, DLQ/alerting, and idempotency. Compare this approach against infinite `basicNack(requeue=true)`.

## 16. Self-Check Questions

**Question 1.** Does `ConditionalRejectingErrorHandler` run inside the `@RabbitListener` method?

**Answer:** No. It is a **listener-container-layer** error handler, so it can handle exceptions occurring during conversion/argument binding **before** the listener is invoked.

**Question 2.** Does a fatal exception automatically create a DLQ?

**Answer:** No. Fatal errors typically result in rejecting without requeueing. The **queue's DLX and binding** must be validly configured for the message to reach a DLQ.

**Question 3.** Does `isFatal(exception)==false` guarantee requeueing?

**Answer:** No. Final behavior also depends on `defaultRequeueRejected`, retry advice, special exception types, and the container's ACK mode.

**Question 4.** Why should you avoid marking every `RuntimeException` as fatal?

**Answer:** Because that can include transient infrastructure errors. Without intentional classification, valid messages hitting temporary faults get rejected without requeueing before getting a chance to retry.

**Question 5.** When JSON is invalid, why doesn't `catch (Exception e)` inside the listener run?

**Answer:** Because the converter usually fails before the framework invokes the method. The error follows the container/adapter error-handling path.

**Question 6.** Does `x-death` prove how many times a message was NACKed with requeue?

**Answer:** No. It records **dead-letter** history, not every requeue of a delivery on the queue.

**Question 7.** Why are fatal messages carrying `x-death` sometimes discarded instead of re-entering the DLQ?

**Answer:** `ConditionalRejectingErrorHandler` has the `discardFatalsWithXDeath` option to break DLQ↔work-queue loops. Inspect your configuration and actual replay flow.

**Question 8.** Can this handler fix a producer publishing with the wrong routing key?

**Answer:** No. That belongs to producer routing/exchange/binding and publisher returns; consumer error handlers only process messages **already delivered by the broker** to the listener container.

**Question 9.** If a consumer commits to the DB and disconnects before ACKing, does `FatalExceptionStrategy` prevent duplicate processing?

**Answer:** No. The broker may redeliver. Persist processed event IDs and implement durable idempotency.

## 17. Key Takeaways

- **`ConditionalRejectingErrorHandler` classifies errors at the listener container layer**, including conversion errors that occur before `@RabbitListener`; `FatalExceptionStrategy` determines which exceptions are fatal.
- **`DefaultExceptionStrategy` recognizes many conversion/argument-binding errors**, but does not understand custom business exceptions by default. Extend `isUserCauseFatal` or throw explicit rejection exceptions for unrecoverable payloads.
- **Fatal typically triggers reject without requeue, which is not synonymous with being saved in a DLQ.** Proper DLX/bindings are required, and check `discardFatalsWithXDeath` behavior during replays.
- **`defaultRequeueRejected`, MANUAL ACK, retry interceptors, and error handlers are distinct policy layers.** Transient errors need bounded retries with backoff; permanent errors need monitored quarantine/DLQ handling.
- **Reliable processing still depends on proper exchanges/queues/bindings, publisher confirms/returns, consumer ACKs, idempotency, transactions/outbox, and observability**; an error handler alone does not create exactly-once processing.
