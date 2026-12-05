# Fatal Errors Before Listener Invocation and Impact on MANUAL Ack

A Spring AMQP application uses `@RabbitListener(ackMode = "MANUAL")` to acknowledge messages itself. Normally, the handler reads `deliveryTag` from the message and calls `channel.basicAck(...)` or `channel.basicNack(...)`. However, if the JSON is malformed, metadata is invalid, or the framework fails to convert parameters **before the listener method is invoked**, the handler never gets a chance to ACK or NACK. Where does that message go?

Spring AMQP has a dedicated mechanism for this situation: **`ConditionalRejectingErrorHandler`** paired with a **fatal** error classification strategy. Under the default configuration, certain errors that cannot recover by redelivering the exact same message are **rejected without requeueing**, **even when the acknowledge mode is MANUAL**.

This is the core topic of **"Fatal Errors Before Listener Invocation and Impact on MANUAL Ack"**, in the **Error Handling** chapter of the **SPRING_AMQP** module. The lesson ties directly into the RabbitMQ flow with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, then examines retries, dead-lettering, transactions, publisher confirms, and observability for reliable asynchronous systems.

After studying this lesson, you will be able to:

1. Distinguish **errors occurring before listener invocation** from **errors thrown by the business handler itself**.
2. Explain why a container-level error handler is still needed in `MANUAL` mode.
3. Identify the default fatal exception group and the role of `FatalExceptionStrategy`.
4. Understand `rejectManual`, `discardFatalsWithXDeath`, and the conditions for messages to reach a DLQ.
5. Distinguish a container-level `ErrorHandler` from an annotation-bound `RabbitListenerErrorHandler`.
6. Build a Spring Boot example publishing valid and malformed JSON to observe cases where the handler is **never invoked**.
7. Design alerts, avoid redelivery loops, prevent duplicate processing, and safely recover malformed messages.

## 1. Two Places Where Errors Arise in the Consumption Flow

In Spring AMQP, RabbitMQ delivers bytes and message properties to the listener container. The container and Spring's adapters must convert that data into Java method arguments before your business logic runs.

```mermaid
flowchart TD
    P["Producer / RabbitTemplate"] --> X{"orders.events"}
    X -->|"order.created"| Q[("orders.input.q")]
    Q --> C["Listener container<br/>Receives delivery, holds channel"]
    C --> M["AMQP MessageConverter"]
    M --> A["Method argument conversion<br/>validation / handler selection"]
    A --> H["@RabbitListener<br/>business logic"]
    M -->|"Pre-handler error"| E["Container ErrorHandler"]
    A -->|"Pre-handler error"| E
    H -->|"In-handler exception"| E
    H -->|"Success / MANUAL"| ACK["Handler basicAck<br/>on receiving channel"]
    E --> R{"Fatal classification?<br/>Requeue/reject mechanism"}
    R -->|"Fatal, no requeue"| DLX["Reject / DLX if configured"]
    R -->|"Other errors"| RETRY["Retry / requeue per config"]
```

We must distinguish:

| Stage | Example | Does Business Handler Run? | Who Can Decide ACK/NACK? |
|---|---|---|---|
| Pre-conversion | Body invalid for JSON converter | **No** | Container/error handler |
| Parameter conversion | Cannot map payload to DTO | **No** | Container/error handler |
| Method argument validation | Data violates `@Valid` constraints | Usually **has not entered** method yet | Container/error handler |
| Listener method selection | No matching method found in adapter | **No** | Container/error handler |
| Inside method | Database timeout, business rule violation | **Yes** | MANUAL handler or error-management mechanism |
| After business commit | Connection drops before ACK reaches broker | Yes, may have finished | Broker may redeliver; requires idempotency |

Key takeaway: **A fatal error is how Spring classifies an exception by policy**, not an assertion that the JVM suffered a severe crash or RabbitMQ lost data. It usually designates errors that **retrying the exact same payload cannot fix**.

## 2. How Does MANUAL Ack Work Normally?

A listener managing ACKs manually:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = "orders.input.q", ackMode = "MANUAL")
public void handle(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    processBusinessOperation(message);
    channel.basicAck(tag, false);
}
```

This snippet assumes `processBusinessOperation(...)` is defined in the listener bean.

On the success path:

1. RabbitMQ sends a delivery with a tag scoped to a specific channel.
2. The listener container passes the message and channel to the handler.
3. The handler executes business logic.
4. The handler calls `basicAck(tag, false)` on the **exact channel that received the delivery**.

If the handler encounters a business error, it can choose `basicNack(tag, false, true)` or `basicNack(tag, false, false)` per retry/dead-letter policy. **Never ACK/NACK the same delivery twice or use a channel belonging to a different delivery.**

### 2.1. The Blind Spot of MANUAL Ack

Suppose the handler accepts an `OrderCreatedEvent` parameter:

```java
@RabbitListener(queues = "orders.input.q", ackMode = "MANUAL")
public void handle(OrderCreatedEvent event, Channel channel,
                   @Header(AmqpHeaders.DELIVERY_TAG) long tag)
        throws IOException {
    processBusinessOperation(event);
    channel.basicAck(tag, false);
}
```

If the message bytes cannot convert into `OrderCreatedEvent`, the framework cannot call `handle(...)` with a valid object. As a result:

- The handler never runs; an "entered listener" log inside the method will not appear.
- A `try/catch` **inside the method** cannot catch conversion errors either.
- No `channel.basicAck/basicNack` is sent by the handler.
- An **error handler before/around the handler** is needed to settle the delivery.

In older Spring AMQP versions, this scenario could leave the message **unacknowledged** in `MANUAL` mode because the listener itself was never invoked. Default rejection of fatal errors in MANUAL mode was introduced in **Spring AMQP 2.1.9** to keep deliveries from lingering indefinitely just because an error occurred before the method.

## 3. ConditionalRejectingErrorHandler: Primary Role

In standard Spring AMQP listener containers, **`ConditionalRejectingErrorHandler`** is the default `ErrorHandler`. It inspects the exception and determines whether the error belongs to the group that **should not be requeued**.

For errors classified as fatal, the handler uses the `AmqpRejectAndDontRequeueException` mechanism to request **reject without requeue**. RabbitMQ can route the message to a Dead Letter Exchange (DLX) if the queue is appropriately configured, or discard it if no dead-letter route exists.

### 3.1. Why Not Rely Solely on `defaultRequeueRejected`?

`defaultRequeueRejected=true` normally allows requeueing when a listener throws an exception. If the same rule applied to malformed JSON, the message would go back to the queue and fail conversion again:

```text
RabbitMQ delivers malformed JSON
  → converter throws
  → container requeues
  → RabbitMQ redelivers same malformed JSON
  → converter throws again
  → ...
```

This is a **poison-message loop**: the consumer burns CPU, the broker wastes I/O, and valid messages behind it are delayed.

`ConditionalRejectingErrorHandler` isolates errors treated as **fatal** by default, because merely resending the same bytes rarely resolves them.

**Default requeueing for ordinary handler errors** and **reject without requeue for fatal errors** can coexist. Do not assume enabling `defaultRequeueRejected=true` forces every exception to requeue without exception.

### 3.2. Default Fatal Exception Group

Per Spring AMQP documentation, the default strategy classifies several error causes as follows:

| Cause | Layer Where It Usually Arises | Why Retrying the Same Message Rarely Helps |
|---|---|---|
| `org.springframework.amqp.support.converter.MessageConversionException` | AMQP `MessageConverter` | Body or metadata cannot be converted to expected payload |
| `org.springframework.messaging.converter.MessageConversionException` | Spring Messaging conversion | Cannot convert type when binding method argument |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentNotValidException` | Listener parameter validation | Data violates constraints before method begins |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentTypeMismatchException` | Argument resolution | Received type is incompatible with method parameter |
| `NoSuchMethodException` | Method selection/adapter | No suitable handler method found |
| `ClassCastException` | Adapter/type handling or another path | Incompatible type; check stack trace |

In Spring AMQP, the root exception is usually wrapped in **`ListenerExecutionFailedException`**; the default strategy walks the cause chain as defined by the library. Errors in this table **do not always occur before the handler** in every setup: for instance, `ClassCastException` can also happen inside business code. Always **check the stack trace and stage of occurrence** rather than guessing from the exception name alone.

### 3.3. Business Errors Are Not Fatal by Default

Errors such as:

- `IllegalStateException` when a downstream service is temporarily unavailable.
- Transient database or HTTP timeouts.
- Exhausted connection pools.
- Recoverable deadlocks.
- Custom business exceptions.

do not automatically enter the default fatal list merely because they are `RuntimeException`s. They may require bounded retries or a dedicated `FatalExceptionStrategy` if truly unrecoverable.

**Do not expand the fatal list recklessly:** misclassifying transient errors as fatal can push thousands of valid messages into the DLQ during a brief database blip.

## 4. Why Are Fatal Errors Still Rejected in MANUAL?

This is the most surprising behavior in this lesson.

With `acknowledge-mode=MANUAL`, many developers assume **only the listener is allowed to ACK/NACK**. That holds for normal receive/handler flows, with one **important exception**: if conversion or validation fails before the method is invoked, the framework cannot hand the delivery to the handler for manual acknowledgement.

By default since Spring AMQP 2.1.9, `ConditionalRejectingErrorHandler` sets **`rejectManual=true`**: when a fatal error is detected, the container can **reject without requeue even in MANUAL mode**.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ queue
    participant C as Listener container
    participant M as MessageConverter
    participant H as @RabbitListener
    P->>B: Publish invalid JSON
    B->>C: Deliver(tag=7, manual ack)
    C->>M: Convert bytes → DTO
    M-->>C: MessageConversionException
    Note over H: Handler is NOT called
    C->>C: ConditionalRejectingErrorHandler<br/>fatal + rejectManual=true
    C-->>B: Reject / NACK, requeue=false
    Note over B: Dead-letter if DLX exists;<br/>otherwise may be dropped
```

### 4.1. Behavior Matrix by ACK Mode

| Scenario | `AUTO` | `MANUAL` | `NONE` |
|---|---|---|---|
| Handler succeeds | Container ACKs | Handler or async mechanism owns ACK | Broker does not wait for consumer ACK |
| Ordinary business error | Follows retry/requeue/error handling | Application and error mechanisms must coordinate clearly | No ACK for broker to wait on |
| **Pre-handler fatal error** | Default error handler may reject without requeue | **Defaults to rejecting without requeue even though handler never called NACK** | Broker already treated delivery as no-ack; lacks MANUAL unacked/reject mechanics |
| Handler never runs | Cannot place handling logic inside method | **Cannot place catch/ACK inside method** | Cannot rely on consumer ACK for recovery |

The MANUAL column is the crux: **not seeing a method-entry log** does not guarantee the message is still waiting for a manual ACK later. The error handler may already have rejected it and the broker may have dead-lettered it.

### 4.2. Meaning of `rejectManual`

`ConditionalRejectingErrorHandler` provides the API:

```java
ConditionalRejectingErrorHandler handler =
        new ConditionalRejectingErrorHandler();

// Default is true in modern versions:
handler.setRejectManual(true);
```

When `rejectManual=true`:

- A pre-method fatal error can be routed by the container to reject without requeue.
- The business listener does not need to ACK/NACK because it was never invoked.
- To preserve failing messages for investigation, a properly configured **DLX/DLQ or quarantine mechanism** is required.

When `rejectManual=false`:

```java
handler.setRejectManual(false);
```

Fatal auto-rejection in MANUAL mode is turned off per the property's semantics; the message can remain **unacknowledged** instead of being decisively settled. When the channel/consumer closes, unacked deliveries may be redelivered, repeating the failure.

**Do not treat `setRejectManual(false)` as a way to "let the broker safely retry."** It provides no backoff, no retry cap, and no guarantee the message stays preserved or moves to a DLQ. Usually, keeping the default `true` alongside a monitored DLQ is much easier to operate.

### 4.3. `setRejectManual` Is Not a Per-Listener-Method Property

`rejectManual` belongs to the **container `ErrorHandler`**, not to `RabbitTemplate.convertAndSend(...)` or `@RabbitListener(ackMode="MANUAL")`.

To change the behavior, configure the error handler on the corresponding listener container factory or container. When multiple factories exist, changing one factory does not affect every listener.

## 5. `discardFatalsWithXDeath`: Avoiding DLQ → Main Queue Loops

One RabbitMQ retry pattern uses a TTL DLQ with a binding back to the main queue. When a message has a fatal error like malformed JSON, every trip back to the main queue fails identically.

RabbitMQ can attach an **`x-death`** header once a message goes through dead-lettering. Spring AMQP detects this header on fatal errors.

Since Spring AMQP 2.1, `ConditionalRejectingErrorHandler` offers **`discardFatalsWithXDeath`**, defaulting to `true` in modern versions. When receiving a message that already has `x-death` **and triggers a fatal error again**, the error handler can **log and discard** it instead of continuing the dead-letter/retry cycle.

```mermaid
flowchart TD
    Q[("Main queue")] --> C["Pre-listener converter"]
    C -->|"First fatal failure"| D{"DLX / DLQ"}
    D --> R[("Retry / TTL DLQ")]
    R -->|"Returns to main queue"| Q
    C -->|"Fatal and x-death already present"| H["ConditionalRejectingErrorHandler<br/>discardFatalsWithXDeath=true"]
    H --> STOP["Stops loop"]
```

### 5.1. Major Operational Impact

This mechanism prevents poison messages from spinning infinitely, **but it also means messages can be removed from processing without reappearing in the DLQ as you might expect**.

Therefore:

- If you use cycling retry queues, understand `x-death` and discard rules thoroughly.
- Track fatal-discard logs/counters separately rather than watching DLQ depth alone.
- For critical messages, consider a **parking-lot queue** (an isolated queue for investigation) and a controlled replay workflow after fixing the defect.
- Do not assume disabling `discardFatalsWithXDeath` makes the system safer; it can revive infinite failure loops.
- Never strip or mutate the `x-death` header to evade the policy. That header tracks dead-letter history managed by the broker.

Example configuration changing this behavior (illustrative only, not recommended as a default):

```java
ConditionalRejectingErrorHandler handler =
        new ConditionalRejectingErrorHandler();

handler.setDiscardFatalsWithXDeath(false);
```

If you re-enable cyclic retries, enforce strict attempt caps, backoff, alerts, and investigation workflows. Malformed messages do not magically turn valid by cycling through a DLQ.

## 6. The `stopListenerOnFatal` Option in Newer Spring AMQP

Starting in **Spring AMQP 4.1**, `ConditionalRejectingErrorHandler` also provides **`stopListenerOnFatal`**. When configured, the framework can throw `FatalListenerExecutionException` instead of `AmqpRejectAndDontRequeueException`, causing the listener container to stop consuming further and requeueing the message so another consumer can pick it up.

Its purpose and trade-offs differ from **rejecting fatals to a DLQ**:

| Strategy | On Pre-Listener Fatal Error | Trade-off to Consider |
|---|---|---|
| Default `rejectManual=true` | Rejects without requeue, via DLX if configured | Can drop messages if DLQ is missing |
| `rejectManual=false` | Does not actively reject fatals in MANUAL | Risks unacked/stuck messages and redelivery on channel close |
| `discardFatalsWithXDeath=true` on messages with `x-death` | Prevents loops by discarding per policy | Needs monitoring and proactive message protection |
| `stopListenerOnFatal=true` (4.1+) | Stops listener container on fatal; message requeues for another consumer | Reduces consumption capacity; other consumers may hit the same error |

**Do not enable `stopListenerOnFatal` to handle a malformed payload shared across all instances.** If every consumer uses the same converter/schema, all of them may fail and stop. This option fits scenarios where you want to isolate a consumer container with broken configuration or unsafe code; it requires alerting, recovery, and message isolation.

In the basic lab below, keep the **default** to observe fatal rejection without requeueing and delivery to the DLQ.

## 7. Container ErrorHandler vs. RabbitListenerErrorHandler

Spring AMQP has two hooks that are easy to confuse:

| Component | How Attached | Scope |
|---|---|---|
| **`org.springframework.util.ErrorHandler`** on listener container, usually `ConditionalRejectingErrorHandler` | `SimpleRabbitListenerContainerFactory.setErrorHandler(...)` or container configuration | Handles uncaught errors in the listener pipeline, including errors before the business method runs |
| **`RabbitListenerErrorHandler`** on annotated endpoints | `@RabbitListener(errorHandler = "beanName")` | Handles errors at the method listener adapter layer, with access to message/exception per adapter contract |

**Do not treat the two hooks as identical.** Very early conversion errors can happen before a Spring Messaging payload or complete arguments exist. The annotation-level error handler is not the sole mechanism guaranteed to catch every pre-method error; what matters in this lesson is the **container ErrorHandler**.

### 7.1. When to Use Which Hook?

- To classify fatal errors at the container level and control reject/requeue in `MANUAL`: **container ErrorHandler**.
- To turn a method-call exception into a reply or apply endpoint-specific logic: consider `RabbitListenerErrorHandler` per contract.
- To retry transient business exceptions: use a retry interceptor/recoverer or broker retry mechanism, rather than blindly altering fatal classification.
- To retain malformed messages for investigation: use DLX/DLQ or quarantine; error handlers do not create those broker resources.

### 7.2. Customizing FatalExceptionStrategy Safely

Spring AMQP lets you pass a `FatalExceptionStrategy` into `ConditionalRejectingErrorHandler`'s constructor. Typically you extend `ConditionalRejectingErrorHandler.DefaultExceptionStrategy` and override `isUserCauseFatal(Throwable cause)` to add application exceptions defined as permanent.

Illustrative example:

```java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

public class OrderFatalExceptionStrategy
        extends ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof UnsupportedEventVersionException;
    }
}
```

`UnsupportedEventVersionException` is an **application-defined** business exception; this snippet omits that class. Only add an exception if the message truly cannot be processed via retry right now. If an event version might become supported after a consumer upgrade, route it to a DLQ/quarantine rather than discarding it.

Below, we use the **default strategy** for a runnable example without custom exceptions.

## 8. Hands-On Spring Boot Lab: Malformed JSON Rejected Before Handler Runs

The following lab creates a message source, a `MANUAL` listener accepting a DTO, and a DLQ. We will publish two messages:

1. Valid JSON → converter builds DTO → handler is invoked → handler ACKs.
2. Malformed JSON → converter throws fatal → **handler is not called** → container error handler rejects without requeue → message reaches DLQ.

### 8.1. Preparing RabbitMQ

In a lab environment with Docker:

```bash
docker run -d --rm --name rabbitmq-fatal-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

Connection details:

- AMQP: `localhost:5672`.
- RabbitMQ Management: `http://localhost:15672`.
- Demo-only credentials: `demo` / `demo-local-only`.

Never use demo credentials in production. Real systems require secret management, TLS, proper permissions, and minimal exposed ports.

### 8.2. Version-Appropriate Dependencies

With **Spring Boot 4.2.x** and RabbitMQ **AMQP 0-9-1**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-json'
}
```

With Spring Boot **3.x or 4.0–4.1**, the starter for RabbitMQ AMQP 0-9-1 is typically `spring-boot-starter-amqp` instead of the RabbitMQ starter above. The Jackson converter class in this example targets **Spring AMQP 4.x + Jackson 3**, so on Boot 3/AMQP 3.x switch to `Jackson2JsonMessageConverter` and compatible Jackson 2 libraries.

Choose **one** consistent dependency set. Avoid mixing Spring AMQP 4 into Boot 3 just to run sample code without verifying compatibility.

### 8.3. `application.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 5
        acknowledge-mode: manual
```

A single consumer and small prefetch make unacknowledged messages and DLQ activity easy to observe. Publisher confirms/returns enable publish-path diagnostics; the application **must actually inspect callbacks or futures** to learn confirm results rather than just setting YAML keys.

### 8.4. Declaring Exchange, Source Queue, and DLQ

Create `FatalLabTopology.java` in package `com.example.fatal`:

```java
package com.example.fatal;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FatalLabTopology {
    public static final String EXCHANGE = "fatal.orders.events";
    public static final String QUEUE = "fatal.orders.input.q";
    public static final String KEY = "order.created";

    public static final String DLX = "fatal.orders.dlx";
    public static final String DLQ = "fatal.orders.quarantine.q";
    public static final String DEAD_KEY = "order.created.invalid";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue quarantineQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersBinding(
            @Qualifier("ordersQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(KEY);
    }

    @Bean
    Binding quarantineBinding(
            @Qualifier("quarantineQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

**Important:** The DLQ is a **separate** queue and does not configure a DLX pointing back to the main queue in this lab; we want to keep failing messages for inspection and investigation.

### 8.5. Target DTO for the Listener

Create `OrderCreatedEvent.java`:

```java
package com.example.fatal;

public record OrderCreatedEvent(
        String eventId,
        String orderId,
        int schemaVersion
) {}
```

A concrete record lets the converter infer the target type from the listener method signature. Production requires schema contracts, stable event IDs, and compatibility tests across version upgrades; this example simply triggers a clean conversion failure.

### 8.6. Declaring JSON Converter and Manual Listener Factory

Create `FatalLabListenerConfiguration.java`:

```java
package com.example.fatal;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FatalLabListenerConfiguration {

    @Bean
    JacksonJsonMessageConverter fatalLabJsonConverter() {
        return new JacksonJsonMessageConverter("com.example.fatal");
    }

    @Bean
    SimpleRabbitListenerContainerFactory manualFatalFactory(
            ConnectionFactory connectionFactory,
            JacksonJsonMessageConverter fatalLabJsonConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(fatalLabJsonConverter);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);

        var errorHandler = new ConditionalRejectingErrorHandler();
        // Default rejectManual=true in modern Spring AMQP.
        // Set explicitly to highlight the lab's objective.
        errorHandler.setRejectManual(true);
        factory.setErrorHandler(errorHandler);

        return factory;
    }
}
```

**Meaning:**

- `JacksonJsonMessageConverter` deserializes JSON bodies into the DTO.
- `SimpleRabbitListenerContainerFactory` builds the receiving container.
- `AcknowledgeMode.MANUAL` requires the handler to acknowledge deliveries on the normal path.
- `ConditionalRejectingErrorHandler` classifies pre-handler fatal failures.
- `setRejectManual(true)` highlights that fatals can be rejected without requeue even under MANUAL.
- `setPrefetchCount(5)` limits unacked messages for easy experimentation.

Spring AMQP auto-configures default factories and converters; here we create an **explicitly named** factory and reference it in `@RabbitListener` to avoid relying on another customized factory in the project.

**Never configure `setRejectManual(false)` just to "avoid losing messages" without understanding unacked states**, and never attach conflicting error-handler policies to the same container.

### 8.7. MANUAL Listener with Logs Proving Whether It Was Called

Create `FatalLabListener.java`:

```java
package com.example.fatal;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class FatalLabListener {
    private static final Logger log =
            LoggerFactory.getLogger(FatalLabListener.class);

    @RabbitListener(
            queues = FatalLabTopology.QUEUE,
            containerFactory = "manualFatalFactory",
            ackMode = "MANUAL")
    public void onEvent(
            OrderCreatedEvent event,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag)
            throws IOException {

        log.info("HANDLER_ENTERED eventId={} orderId={} tag={}",
                event.eventId(), event.orderId(), tag);

        // Illustrates successful business processing.
        // Production: ACK only after an idempotent transaction.
        channel.basicAck(tag, false);
    }
}
```

This is the main observation log of the lab: **`HANDLER_ENTERED` appears only when Spring has successfully converted the body into the DTO**. Invalid JSON causes the converter to fail before the method, so adding a `catch` inside `onEvent(...)` cannot intercept that error.

Never call `channel.close()` yourself: the channel belongs to the listener container. Delivery tags are valid only on their receiving channel.

### 8.8. Publisher Sending Two Message Types

Create `FatalLabPublisher.java`:

```java
package com.example.fatal;

import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class FatalLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public FatalLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishValid() {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setMessageId("valid-001");

        byte[] body = """
                {"eventId":"evt-001","orderId":"order-001","schemaVersion":1}
                """.getBytes(StandardCharsets.UTF_8);

        rabbitTemplate.send(
                FatalLabTopology.EXCHANGE,
                FatalLabTopology.KEY,
                new Message(body, props)
        );
    }

    public void publishMalformed() {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setMessageId("malformed-001");

        // Intentionally truncated JSON, cannot deserialize into OrderCreatedEvent.
        byte[] body = "{\"eventId\":".getBytes(StandardCharsets.UTF_8);

        rabbitTemplate.send(
                FatalLabTopology.EXCHANGE,
                FatalLabTopology.KEY,
                new Message(body, props)
        );
    }
}
```

Here we intentionally use `RabbitTemplate.send(...)` with a raw `Message` instead of `convertAndSend(...)` to control the exact malformed JSON bytes on the wire. For normal producers, `convertAndSend(eventDto)` with a proper JSON converter is more convenient; it also needs publisher confirms/returns when business logic requires verifying broker acceptance.

### 8.9. HTTP Endpoints to Run Both Tests

Create `FatalLabController.java`:

```java
package com.example.fatal;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class FatalLabController {
    private final FatalLabPublisher publisher;

    public FatalLabController(FatalLabPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/lab/fatal/valid")
    public ResponseEntity<Void> valid() {
        publisher.publishValid();
        return ResponseEntity.accepted().build();
    }

    @PostMapping("/lab/fatal/malformed")
    public ResponseEntity<Void> malformed() {
        publisher.publishMalformed();
        return ResponseEntity.accepted().build();
    }
}
```

Run the Spring Boot application with `@SpringBootApplication` in `com.example.fatal` or an appropriate parent package. Then:

```bash
curl -X POST http://localhost:8080/lab/fatal/valid

curl -X POST http://localhost:8080/lab/fatal/malformed
```

### 8.10. Expected Observations

For the valid message, listener logs look like:

```text
HANDLER_ENTERED eventId=evt-001 orderId=order-001 tag=1
```

For the malformed message, **no `HANDLER_ENTERED` line appears for that message**. Instead, Spring AMQP logs a conversion exception handled by `ConditionalRejectingErrorHandler`. Even in MANUAL mode, the container rejects without requeue and RabbitMQ routes the message to `fatal.orders.quarantine.q` via the declared DLX/binding.

Expected comparison:

| Check | Valid Message | Malformed Message |
|---|---|---|
| Converter builds `OrderCreatedEvent` | Succeeds | Fails |
| `onEvent(...)` invoked | Yes | **No** |
| Listener code calls `basicAck` | Yes | **No** |
| Container error handler classifies fatal | Not needed | **Yes** |
| Message enters DLQ | No | Yes, if DLX/binding/broker operate properly |
| Publisher can receive confirm ACK | Possible | Possible, since broker acceptance differs from consumer deserialization |

**HTTP 202 is not proof that the consumer finished**, and a broker publisher-confirm ACK does not prove the JSON body is valid. Publisher ACKs apply between producer ↔ broker; manual ACKs/fatal rejects apply between broker ↔ consumer.

### 8.11. Inspecting in the RabbitMQ Management UI

Open `http://localhost:15672` and inspect:

- Source queue `fatal.orders.input.q`: ready/unacknowledged messages and consumer count.
- DLQ `fatal.orders.quarantine.q`: failed messages accumulate since no listener consumes the DLQ.
- Message body in DLQ: the invalid JSON remains preserved as bytes for inspection.
- Headers such as `x-death`: broker records dead-lettering metadata per policy.
- Application logs: conversion exception and fatal classification messages.

If the DLQ is empty, do not assume the error handler safely ACKed the message. Check queue arguments, exchanges/bindings, which exact queue is consumed, and any active broker policies altering behavior.

## 9. Advanced Experiment: `rejectManual=false` and Unacked Risks

Instead of keeping the default on the factory, you can test **in an isolated lab environment**:

```java
ConditionalRejectingErrorHandler errorHandler =
        new ConditionalRejectingErrorHandler();

errorHandler.setRejectManual(false);
factory.setErrorHandler(errorHandler);
```

When a fatal error occurs before the listener, `MANUAL` has no handler method running to ACK/NACK; disabling automatic fatal rejection in the error handler can leave deliveries **unacknowledged**.

Suggested observation scenario:

1. Set `rejectManual=false` on the **lab factory**.
2. Restart the app so the factory picks up the setting.
3. Publish malformed JSON.
4. Watch `messages_unacknowledged` on the queue and inspect error logs.
5. Stop the listener/connection per lab procedure and watch redelivery upon container recovery.
6. Restore `rejectManual=true` and verify normal reject/DLQ flow.

**Never run this experiment in production.** With a small prefetch, fatal messages stuck unacked can block the consumer from receiving further deliveries. When the channel closes, they redeliver and fail conversion all over again.

### 9.1. Why Not Handle It Inside the Method with `try/catch`?

An anti-example:

```java
@RabbitListener(queues = "fatal.orders.input.q",
                ackMode = "MANUAL")
public void onEvent(OrderCreatedEvent event, Channel channel,
                    @Header(AmqpHeaders.DELIVERY_TAG) long tag) {
    try {
        // This code runs only if Spring already constructed OrderCreatedEvent.
        process(event);
    } catch (Exception ex) {
        // Can never catch conversion errors that happened
        // before onEvent was called.
    }
}
```

To observe conversion failures, rely on logs/metrics from the **container error handler** and DLQ—or write a lower-level listener accepting raw `Message` if your architecture intentionally wants to parse, validate, classify, and ACK itself (taking on more responsibility).

## 10. Handling Dead-Lettering Properly

A message rejected without requeue will not magically appear in a DLQ simply because the app uses `ConditionalRejectingErrorHandler`.

Minimum requirements usually include:

1. Source queue configured with an appropriate dead-letter exchange.
2. The DLX exists.
3. Dead-letter routing key is defined and bound to the DLQ.
4. Publisher/consumer and broker have required permissions/resources per model.
5. Target queue is ready; consider dead-letter guarantees by queue type and RabbitMQ version.

### 10.1. Fatal Errors Without a DLX

If the queue has no DLX or no route to a DLQ, rejecting without requeue **can discard the message**. Enabling poison-message rejection without an inspection destination creates data-loss risk.

For important business data, maintain a dedicated quarantine/parking-lot queue so unparseable messages neither enter hot retry loops nor vanish without a trace.

### 10.2. A DLQ Is Not an Infinite Dumping Ground

A DLQ also needs:

- Capacity and TTL aligned with retention/compliance policies.
- Metrics for message count, age, and dead-letter rate.
- Ability to inspect error details without exposing sensitive payloads.
- A workflow to triage root causes and repair data/schemas.
- Bounded replay mechanics with idempotency and auditing.
- Alerts when DLQ depth spikes or messages sit unhandled too long.

Never blindly move all DLQ messages back to the main queue immediately. For fatal conversion failures, the root cause may be a schema mismatch; replaying before updating the converter just reproduces the failure.

### 10.3. The `x-death` and Cyclic Retry Trap

If you use a DLQ TTL to return messages to the main queue:

```text
main queue → fatal reject → DLX → retry queue
retry queue TTL → dead-letter again → main queue
main queue → conversion fatal again
```

When a message has `x-death` and the default `discardFatalsWithXDeath=true` is active, the error handler may discard it instead of letting it enter another loop. Monitor this behavior, and route to an intentional parking lot instead of unbounded cyclic retries.

## 11. Different Error Categories Need Different Strategies

| Error Category | Examples | Should You Immediately Retry Same Message? | Recommended Handling |
|---|---|---|---|
| **Fatal conversion** | Truncated JSON, wrong content encoding | Usually **no** | Reject without requeue → DLQ/quarantine; fix producer/schema |
| **Fatal argument validation** | `@Valid` fails | Usually no, unless system/schema can fix | Quarantine or explicit business workflow |
| **Consumer code mismatch** | Wrong method selection/type mapping | Not before fixing code/config | Alert; fix consumer and replay |
| **Permanent business error** | Event disallowed by business rules | No hot retry | Business DLQ/intentional rejection |
| **Transient error** | Database timeout, HTTP 503 | Yes, **bounded** | Retry/backoff, circuit breaker, or delayed retry |
| **ACK lost before broker** | DB committed, connection dropped | Message may redeliver | Idempotent consumer, commit before ACK |
| **Publish/route error** | Wrong exchange/binding | Not a consumer fatal | Publisher confirms/returns and fix topology |

**Never use a blanket "requeue=true for every exception" rule.** It easily triggers fatal retry loops and conflates data errors with infrastructure glitches.

### 11.1. ErrorHandler and RetryInterceptor Are Distinct

The listener container's `ErrorHandler` classifies unhandled pipeline exceptions. `RetryInterceptor`/recoverers (when configured) retry listener execution under their own policy.

However, very early conversion errors happen at a stage that handler-wrapping retry interceptors cannot fix. Adding three retries around the handler will not turn malformed JSON into a valid DTO.

### 11.2. `defaultRequeueRejected=false` Differs from `rejectManual=false`

Two flags with nearly opposite implications in different contexts:

| Configuration | Effect |
|---|---|
| `defaultRequeueRejected=false` | When container rejects due to an exception on the default path, usually **no requeue** |
| `rejectManual=true` | Lets error handler reject fatal errors **even in MANUAL mode** |
| `rejectManual=false` | Error handler does not auto-reject fatals in MANUAL, potentially leaving deliveries **unacked** |
| `discardFatalsWithXDeath=true` | For fatals with `x-death`, stops retry cycles by discarding |
| `stopListenerOnFatal=true` (4.1+) | Container-stopping strategy distinct from rejecting to a DLQ |

Setting `defaultRequeueRejected=false` globally can push **transient errors** straight to the DLQ without requeueing. Prefer explicit classification over flipping one broad flag to "fix" fatal JSON errors.

## 12. Producer Confirmations and Consumer Acknowledgements: Two Different Guarantees

Even when the consumer hits a fatal error, the producer can still receive a publisher-confirm ACK for a message accepted by RabbitMQ.

```mermaid
sequenceDiagram
    participant P as Order Service
    participant B as RabbitMQ
    participant C as Listener container
    participant D as DLQ
    P->>B: Publish malformed JSON
    B-->>P: Publisher confirm ACK
    B->>C: Deliver, tag=12
    C->>C: Pre-handler conversion fatal
    C-->>B: Reject without requeue (MANUAL + default)
    B->>D: Dead-letter if configuration is valid
```

Therefore:

- A publisher-confirm ACK does **not** mean the listener ran.
- `mandatory=true` and publisher returns catch unroutable messages, yet **do not validate JSON schemas**.
- A successful consumer ACK confirms the consumer/container settled the delivery per its mechanism, **not** that every cross-system side effect succeeded.
- Retrying after a lost publisher confirm can produce duplicate messages even when the consumer converter never fails.
- Outbox + idempotency solve distributed risks at another layer beyond fatal classification.

## 13. Business Consistency and Replayability

A message might be saved in a producer outbox, published multiple times due to timeouts, and then consumed and processed. If the consumer commits to the database and loses its ACK, RabbitMQ may redeliver the same event.

Thus, **delivery tag is not a business key**. For reliable processing, use:

```text
eventId = evt-500    // preserved across publish retries and redeliveries

BEGIN DATABASE TRANSACTION
    INSERT processed_events(event_id) with UNIQUE(event_id)
    if duplicate: do not apply business changes again
    if new: update order/inventory and record processed_events
COMMIT

ACK current delivery on the right channel
```

When a malformed message lands in the DLQ, fixing the schema/serializer and replaying can bring the message back. **Preserving the event ID** and idempotent handling ensure replays do not repeat side effects if partial work already succeeded earlier.

### 13.1. Producer Transactional Outbox

Producers should persist business state changes and event records in the same database transaction, then publish via `RabbitTemplate` while tracking publisher confirms/returns. When no confirm arrives, resend with the **exact same event ID** (even with a new publish attempt ID).

An outbox reduces the risk of committing DB state without emitting events; **it does not teach `ConditionalRejectingErrorHandler` how to fix malformed messages**. Consumers still need proper converters/schemas, DLQ/quarantine, and idempotency.

## 14. Observing Pre-Handler Fatal Errors

A key monitoring problem here is: **the handler produces no logs**, yet messages vanish from the main queue. Counting errors solely inside business code will miss fatal conversion failures.

### 14.1. Signals to Monitor

| Signal | Meaning |
|---|---|
| `MessageConversionException`, `MethodArgumentNotValidException` | Conversion/validation errors potentially before handler |
| `ConditionalRejectingErrorHandler` warnings | Error handler classified failure; correlate with reject/discard |
| Container consumer count / restarts | Is the container staying up or hitting infrastructure failures? |
| Main queue `messages_ready` | Are messages waiting to be processed? |
| Main queue `messages_unacknowledged` | Are deliveries piling up unacked, especially if `rejectManual=false`? |
| DLQ depth / dead-letter rates | How many failing messages are quarantined? |
| `x-death` / discarded-fatal counts | Are cyclic retries running or messages being discarded before returning to DLQ? |
| Handler-entered metric | Separates pre-handler from in-handler failures |
| Message IDs / `schemaVersion` / `contentType` | Pinpoints offending producer/schema |
| Publisher confirms and returns | Separates send/routing issues from consumption errors |
| Redelivery count, retry depth | Is there a poison-message loop or unstable connection? |

Do not log raw payloads containing sensitive data by default. When messages must be retained for investigation, use an access-controlled DLQ/quarantine with appropriate TTL/capacity and auditing.

### 14.2. Incident Diagnostic Tree

```text
Publisher reports message sent
    |
    +-- No consumers / queue ready growing?
    |      → Check queue, vhost, binding, container startup
    |
    +-- Consumer running, yet handler never called?
           |
           +-- Container logs conversion/argument fatal?
           |      → Check JSON body, contentType, schema, type headers
           |      → Check ConditionalRejectingErrorHandler
           |
           +-- Main queue drops, DLQ grows?
           |      → Fatal reject without requeue via DLX
           |
           +-- Unacknowledged grows and never drops?
           |      → Missed MANUAL ACK or rejectManual=false
           |
           +-- Main queue drops, yet DLQ stays flat?
                  → Check DLX/binding, x-death discard,
                    auto-ack, queue policies, and other listeners
```

### 14.3. Why Log `eventId` Before the Handler?

If the converter cannot instantiate the DTO, you may **not be able to access `eventId` as a Java field**. Producers should therefore place identifying metadata such as `messageId`, schema version, and correlation ID under a safe contract so error handling/DLQs can trace failures without fully deserializing payloads.

However, never implicitly trust headers from external producers; they may be wrong or spoofed. Record queue name, exchange, routing key, content type, and error code alongside controlled trace IDs.

## 15. Common Misconceptions

| Misconception | Reality |
|---|---|
| "MANUAL means **nobody** can reject if the handler hasn't run." | The default container error handler can reject fatals in MANUAL |
| "JSON errors will be caught inside the listener method." | Conversion can fail **before the method is called** |
| "Pre-handler errors definitely go unacked/unnacked." | Container-level error handlers can reject/nack per mechanism |
| "`defaultRequeueRejected=true` makes every failing message requeue." | Fatal classification can enforce reject without requeue |
| "Fatal means the database or JVM broke." | Fatal is a policy classification of an exception |
| "Every `RuntimeException` is fatal." | Default strategy treats only specific error types as fatal |
| "`rejectManual=false` guarantees no message loss." | It can leave messages unacked, stall consumers, and trigger redelivery on channel close |
| "Without a DLX, fatal messages just stay in the queue." | Reject without requeue can cause messages to be discarded |
| "The DLQ is always the final home of every fatal message." | `discardFatalsWithXDeath` can discard messages already carrying `x-death` |
| "Disabling `discardFatalsWithXDeath` is always safer." | It can revive an infinite DLQ → queue → DLQ fatal loop |
| "`RabbitListenerErrorHandler` catches all converter errors." | Understand adapter vs. container layers; pre-method errors need container `ErrorHandler` |
| "Publisher confirm ACK means valid JSON." | Publisher confirm only covers broker acceptance of publish |
| "ACK and DB commit form an atomic transaction." | Two systems require idempotency/outbox and transaction policies |
| "Scaling concurrency fixes fatal errors." | Adding workers just makes conversion failures happen faster |
| "DLQ messages can be replayed infinitely without harm." | Replays require schema checks, retry caps, and idempotency |

## 16. Hands-On Exercises

### Exercise 1 — Tracing Malformed JSON

A message has body `{"eventId":`, `contentType=application/json`, and the listener expects `OrderCreatedEvent`. Identify which step fails, whether the listener method runs, and why a `try/catch` inside the listener cannot catch it.

### Exercise 2 — MANUAL Yet Still Rejected

A listener has `ackMode=MANUAL` and logs no `HANDLER_ENTERED`. The main queue drops by 1 and the DLQ grows by 1. Explain the roles of `ConditionalRejectingErrorHandler`, `rejectManual`, and DLX in this outcome.

### Exercise 3 — Comparing Two Flags

Explain the difference between `defaultRequeueRejected=false` and `rejectManual=false`. Which flag broadly affects processing errors and which governs fatal rejection in MANUAL mode? Why should neither be toggled without measuring consequences?

### Exercise 4 — Fatal Errors and `x-death`

A DLQ uses TTL to route messages back to the main queue. A message carries `x-death` and still fails conversion upon returning. With `discardFatalsWithXDeath=true`, describe the possible outcome and propose how to preserve critical messages for investigation without creating a loop.

### Exercise 5 — Designing Quarantine

Build a topology with a main queue, DLX, and quarantine queue for schema-invalid messages. Quarantine must not auto-route back to main. Describe retention, alerts, access control, schema remediation, and idempotent replay.

### Exercise 6 — Custom Fatal Classification

Suppose `UnsupportedEventVersionException` always represents a version the current consumer does not understand. Should it be added to `FatalExceptionStrategy`? What happens if an hour later a new consumer deploys support for that version? Propose a quarantine and replay strategy.

### Exercise 7 — Diagnosing Unacknowledged Messages

In MANUAL mode with prefetch 5, five malformed messages arrive, the listener never runs, and `rejectManual=false`. RabbitMQ Management shows `messages_unacknowledged=5`. Why might the consumer stop receiving more messages? What action triggers redelivery? What configuration must be fixed?

### Exercise 8 — Pre-Handler vs. In-Handler Errors

A message has valid JSON, yet the handler throws `IllegalStateException` due to a temporary database outage. Is it classified as fatal by default like `MessageConversionException`? Design bounded retries with backoff to avoid infinite requeueing.

### Exercise 9 — Acknowledgements at Both Ends

A producer receives a publisher-confirm ACK for malformed JSON. The listener never runs and the message enters the DLQ. Why is there no contradiction? Identify where the broker confirms publishing, where the container rejects the consumer delivery, and where unprocessed messages must be monitored.

### Exercise 10 — When to Use `stopListenerOnFatal`?

In Spring AMQP 4.1+, one consumer instance has a broken mapping configuration while sibling instances remain healthy. Compare `stopListenerOnFatal=true` against rejecting all messages to the DLQ. What are the alerting, restart, workload redistribution, and cascading-failure considerations?

### Exercise 11 — Consistency During Replay

A producer resends an event after missing a confirm; a DLQ operator fixes the schema and replays a message with the same event ID. Design a `processed_events(event_id UNIQUE)` table within the business transaction and explain why `deliveryTag` cannot serve as a deduplication key.

### Exercise 12 — Production Observability

After a new deploy, `handler_invocations` drops sharply, `dlq_depth` climbs, and logs show `MethodArgumentTypeMismatchException`. Outline an investigation sequence from schema/type headers, converter, and method signature to rollback; why is raising consumer concurrency not a fix?

## 17. Official References

- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): default fatal list, `ConditionalRejectingErrorHandler`, `rejectManual`, `discardFatalsWithXDeath`, and `stopListenerOnFatal`.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `defaultRequeueRejected`, `errorHandler`, prefetch, and container attributes.
- [Spring AMQP — Handling Exceptions in @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): distinguishing annotated listener error handlers from container-level handling.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener mechanics, ACKs, and container lifecycle.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, delivery tags, and two-hop guarantee boundaries.

When implementing, always cross-check exact Spring Boot, Spring AMQP, and RabbitMQ versions, especially newer options in Spring AMQP 4.1+.

## 18. Summary

- **Errors can occur before `@RabbitListener` is invoked.** Thus `try/catch` and `basicAck/basicNack` inside the method cannot handle early conversion/validation failures.
- **`ConditionalRejectingErrorHandler`** is the default error handler in many Spring AMQP listener containers, classifying certain exceptions as **fatal** and requesting rejection without requeue.
- **Since Spring AMQP 2.1.9, pre-method fatal errors can still be rejected in `MANUAL` mode** because `rejectManual=true`. This does not violate manual ACK ownership; it resolves cases where the handler never had a chance to acknowledge.
- **`rejectManual=false`** can leave deliveries unacked and stall prefetch; it is not a safe retry mechanism.
- **`discardFatalsWithXDeath=true`** prevents fatal loops after dead-lettering, yet may discard messages that previously passed through the DLQ. Use a parking lot, alerts, and controlled replay for critical data.
- **`stopListenerOnFatal` (4.1+)** is a different operational choice, used to halt a container and give other consumers a chance at the message; it does not fix broken schemas.
- **DLX/DLQ do not appear automatically.** Rejecting without requeue when no dead-letter route exists can discard messages.
- **Publisher confirms, consumer ACKs, retries, outboxes, and idempotency** are independent reliability layers. Combining them with logging and metrics builds trustworthy asynchronous systems.

Understanding the boundary between **pre-handler errors**, **in-handler errors**, and **container responsibility in MANUAL ACK** helps you avoid both dangerous extremes: messages stuck unacknowledged forever, or corrupted messages silently dropped without an investigation path.
