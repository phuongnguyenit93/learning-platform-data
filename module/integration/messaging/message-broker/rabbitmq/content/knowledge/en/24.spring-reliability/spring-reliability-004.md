# Listener Exceptions and Container Acknowledgement Decisions

> **Chapter:** Reliability in Spring  
> **Scope:** RabbitMQ AMQP 0-9-1, Java/Spring Boot applications using Spring AMQP and `@RabbitListener`.

## 1. Problem: Where Does a Message Go When a Listener Throws an Exception?

Suppose a payment service reads `order.created` events from RabbitMQ. During processing, data errors, database connection failures, or programming bugs can occur. If the listener throws an exception, Spring AMQP must decide whether the message will be **acknowledged as processed (ack)**, **returned to the queue (requeue)**, or **rejected without requeue (reject/nack)**.

This is a decision about **physical delivery** between the consumer and RabbitMQ—distinct from HTTP responses, Java return values, and publisher confirms. A `@RabbitListener` method returning normally does not automatically prove business data was durably persisted; conversely, throwing an exception does not automatically produce a bounded retry.

After this lesson, learners will be able to:

- Describe the path of an exception from `@RabbitListener` through the listener adapter, error handler, and listener container.
- Distinguish between `AcknowledgeMode.AUTO`, `MANUAL`, and `NONE`.
- Predict outcomes when changing `defaultRequeueRejected` or throwing `AmqpRejectAndDontRequeueException` / `ImmediateRequeueAmqpException`.
- Recognize errors occurring before the business method is invoked and the role of `ConditionalRejectingErrorHandler`.
- Write listeners with bounded error handling, routing malformed messages to a dead-letter queue (DLQ) while protecting idempotency.
- Design experiments to observe `ready`, `unacked`, `redelivered`, and `dead-lettered` message counts.

## 2. The Path of an Exception

```mermaid
flowchart TD
    A["RabbitMQ delivers a message"] --> B["Listener container receives message"]
    B --> C["Convert payload / select method"]
    C -->|"Success"| D["@RabbitListener executes business logic"]
    C -->|"Conversion error"| F["Container ErrorHandler"]
    D -->|"Returns normally"| E["Container acks if AUTO"]
    D -->|"Throws exception"| G["RabbitListenerErrorHandler if configured"]
    G -->|"Returns normally"| E
    G -->|"Rethrows error"| F
    D -->|"No handler configured"| F
    F --> H{"Exception + requeue config"}
    H -->|"requeue=true"| I["Broker returns delivery to queue"]
    H -->|"requeue=false"| J["Broker dead-letters if DLX exists, otherwise drops"]
```

The diagram illustrates **`AUTO` mode with synchronous processing**. With `MANUAL`, application code is responsible for `basicAck`, `basicReject`, or `basicNack`; with `NONE`, the broker considers the message acknowledged immediately upon delivery, so subsequent exceptions create no retry opportunity on that delivery.

In Spring AMQP, an exception thrown from a listener method is typically wrapped in `ListenerExecutionFailedException` so the container knows the message failed. The container-level `ErrorHandler` can classify the error before deciding whether to reject or requeue. Connection or protocol/channel failures follow a separate recovery path; not every error should be treated as a message-level business failure.

## 3. Three Acknowledgement Modes

| Mode in Spring AMQP | Who Sends ACK? | When Listener Method Succeeds | When Listener Method Throws Exception |
| --- | --- | --- | --- |
| `AUTO` (**default**) | Listener container | Container sends `basic.ack` per its policy | Container chooses reject/nack and requeue based on exception type, error handler, `defaultRequeueRejected`, and retry/recoverer |
| `MANUAL` | Application | Application must call `basicAck` itself | Application must handle ack/nack; certain pre-method fatal errors may still be auto-rejected by the container |
| `NONE` | Broker assumes acked upon delivery (`autoAck=true`) | No manual ack | Delivery is already considered acknowledged; exceptions cannot automatically return the same message to the queue |

**Misleading name:** `AcknowledgeMode.AUTO` in Spring is **not** RabbitMQ `autoAck=true`. With `AUTO`, the container sends ack after processing; with `NONE`, RabbitMQ considers the message acked immediately upon delivery.

Common choices:

- Use `AUTO` when you want the container to manage acks and classify errors via exceptions.
- Use `MANUAL` when you truly need to acknowledge each delivery after work finishes, or decide ack/nack explicitly in code. You must track the delivery tag and channel.
- Avoid `NONE` for business operations requiring redelivery on application failure, since deliveries are marked complete before processing succeeds.

> You cannot infer "exactly once" from acks alone. If a consumer writes to the database successfully and loses connection before ACK, the broker can redeliver the message. Consumers must be idempotent by event identifier.

## 4. Outcome Matrix When a Listener Throws in AUTO Mode

Under normal conditions, without a retry interceptor or special fatal errors:

| Scenario | Requeue? | Outcome at Broker |
| --- | --- | --- |
| Method completes without throwing | No | Container acks, delivery leaves the queue |
| Method throws `RuntimeException`, `defaultRequeueRejected=true` | **Yes** | Nack/reject with `requeue=true`, may be redelivered very quickly |
| Method throws `RuntimeException`, `defaultRequeueRejected=false` | **No** | Reject/nack with `requeue=false`; dead-lettered if queue has a DLX |
| Method throws `AmqpRejectAndDontRequeueException` | **No**, regardless of default | Broker dead-letters if valid DLX exists, or discards |
| Method throws `ImmediateRequeueAmqpException` | **Yes**, even if default is false | Delivery returns to the queue for redelivery |
| Payload triggers fatal error in `ConditionalRejectingErrorHandler` | **No** under default behavior | Rejected without requeue; special rules apply with `x-death` |

**Note:** The name `defaultRequeueRejected` expresses **the policy for messages rejected due to errors**, unrelated to publisher returns, consumer `prefetch`, or the application publishing a new copy.

Requeueing via `basic.nack(..., requeue=true)` **is not a delayed retry**. The broker can immediately redeliver the message to the same consumer or another one; a poison message can cause a tight processing loop, spiking CPU, logs, and network traffic.

## 5. Configuring an Example with a Dead-Letter Queue

The example uses main queue `orders.processing`; when errors are not requeued, the broker routes the message to `orders.failed` through a direct dead-letter exchange. Using the default exchange to publish directly to the main queue by queue name keeps the focus on the error flow.

### 5.1. Dependency

Add the RabbitMQ dependency matching your Spring Boot version:

```groovy
dependencies {
    // Example for Spring Boot 3.x:
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    // If the project runs Spring Boot 4.2+, select the RabbitMQ AMQP 0-9-1 starter
    // per the matching version's documentation, replacing the dependency above.
}
```

In Spring Boot 4.2+, the starter for `RabbitTemplate`/AMQP 0-9-1 is `spring-boot-starter-rabbitmq`. The `@RabbitListener`, `AcknowledgeMode`, and exception APIs below belong to Spring AMQP.

### 5.2. Declaring Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTopology {
    public static final String MAIN = "orders.processing";
    public static final String DLQ = "orders.failed";
    public static final String DLX = "orders.deadletters";
    public static final String FAILED_KEY = "orders.failed";

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(MAIN)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(FAILED_KEY)
                .build();
    }

    @Bean
    Queue failedQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Binding failedBinding(
            @Qualifier("failedQueue") Queue failedQueue,
            DirectExchange deadLetterExchange) {
        return BindingBuilder.bind(failedQueue)
                .to(deadLetterExchange)
                .with(FAILED_KEY);
    }
}
```

In production environments, DLXs are often managed via **RabbitMQ policies** so routing can be adjusted without deleting and recreating queues. The example above uses queue arguments for easy hands-on practice. If a queue with the same name already exists with different arguments, declaration may fail with `PRECONDITION_FAILED`; use a fresh test vhost or match the existing definition.

**A DLQ does not appear merely by throwing an exception.** The broker only dead-letters when the source queue has a DLX configured and a valid routing path. Without a DLX or if the dead-letter cannot be routed, the message may be dropped. Monitor target queues and configure appropriate durability protections.

### 5.3. Configuring the Container via Spring Boot

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 10
```

With this configuration, normal business exceptions enter the `requeue=false` branch, so messages reach the DLQ if the topology exists. This is a **no automatic broker retry** policy; when transient errors must be handled, add bounded retries as shown in a later section.

If a project has multiple listeners with different requirements, you can create a dedicated `SimpleRabbitListenerContainerFactory` instead of applying global configuration:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersListenerConfig {
    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

A manually constructed factory does not automatically inherit all Boot `spring.rabbitmq.listener.simple.*` options. Set all required properties explicitly or use the Boot-provided configurer. In the example below, the listener selects this factory explicitly.

## 6. Synchronous Listener: Classifying Errors with Exceptions

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    @RabbitListener(
            queues = OrdersTopology.MAIN,
            containerFactory = "ordersListenerFactory"
    )
    public void onOrder(String payload) {
        if (!payload.startsWith("order:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid event format: expected order:<id>"
            );
        }

        String orderId = payload.substring("order:".length());

        if ("TIMEOUT".equals(orderId)) {
            // Simulate a transient failure from an external dependency.
            throw new IllegalStateException("Payment service unavailable");
        }

        // In practice: call service to process and persist state durably.
        System.out.println("Processed order " + orderId);
    }
}
```

Send test messages using `RabbitTemplate` in a test method or `CommandLineRunner`:

```java
rabbitTemplate.convertAndSend("", OrdersTopology.MAIN, "order:123");
rabbitTemplate.convertAndSend("", OrdersTopology.MAIN, "bad-format");
rabbitTemplate.convertAndSend("", OrdersTopology.MAIN, "order:TIMEOUT");
```

With `AUTO`, `defaultRequeueRejected=false`, and valid topology:

| Payload | Listener Result | Expected Action |
| --- | --- | --- |
| `order:123` | Returns normally | Container acks, main queue decreases by 1 |
| `bad-format` | Throws `AmqpRejectAndDontRequeueException` | Rejected without requeue; moves to `orders.failed` |
| `order:TIMEOUT` | Throws `IllegalStateException` | Per default false setting, rejected without requeue; moves to `orders.failed` |

This is why **transient errors and unrecoverable errors must not be treated identically**. A timeout may need waiting and a few retries, whereas a schema-invalid payload generally cannot heal itself by repeating.

If you change `defaultRequeueRejected=true`, `IllegalStateException` can trigger continuous requeueing; `AmqpRejectAndDontRequeueException` still requires rejecting without requeue.

## 7. Do Not Catch Exceptions and Accidentally ACK

```java
@RabbitListener(queues = OrdersTopology.MAIN)
public void problematicListener(String payload) {
    try {
        saveToDatabase(payload);
    } catch (Exception ex) {
        log.error("Processing failed", ex);
        // Method finishes normally.
    }
}
```

In `AUTO`, the container sees the method **return normally** and can ACK the message even though business processing failed. Logging the error does not alter the acknowledgement outcome.

The fix depends on your requirements:

- If the error needs retry or DLQ, **rethrow** the exception so container policies apply.
- If the business operation is already cleanly handled (e.g., idempotency detects the event was already processed), returning normally and ACKing is appropriate.
- If you deliberately hand off the event to a separate error storage system before deciding to ACK, ensure the handoff/storage is durable so neither the event nor its trace is lost.

Better example:

```java
@RabbitListener(queues = OrdersTopology.MAIN)
public void safeListener(String payload) {
    try {
        saveToDatabase(payload);
    } catch (KnownInvalidDataException ex) {
        throw new AmqpRejectAndDontRequeueException(
                "Permanent business error", ex
        );
    }
    // Other exceptions continue propagating to retry/container.
}
```

`KnownInvalidDataException` and `saveToDatabase` are illustrative business elements; define them in your project when applying. Do not run two listeners simultaneously on the same queue just for comparison, because they act as competing consumers.

## 8. Two Exception-Handling Layers in Spring AMQP

### 8.1. `RabbitListenerErrorHandler` on `@RabbitListener` Methods

Declare `@RabbitListener(errorHandler = "orderExceptionHandler")` to intercept at the listener method **adapter** layer:

```java
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrdersErrorHandlingConfig {
    @Bean("orderExceptionHandler")
    RabbitListenerErrorHandler orderExceptionHandler() {
        return (rawAmqpMessage, convertedMessage, exception) -> {
            // Record eventId, correlationId, cause, and metrics here.
            // Do not log the full payload if it contains sensitive data.
            throw exception;  // Pass error to container to decide ack/nack.
        };
    }
}
```

```java
@RabbitListener(
        queues = OrdersTopology.MAIN,
        containerFactory = "ordersListenerFactory",
        errorHandler = "orderExceptionHandler"
)
public void onOrder(String payload) {
    processOrder(payload);
}
```

If `RabbitListenerErrorHandler` **returns normally** instead of rethrowing, the container generally treats the listener invocation as successful and ACKs in `AUTO` mode. For RPC, the return value may become the reply. Thus, logging and swallowing an error inside the handler forfeits retry/DLQ handling.

The `convertedMessage` argument can be `null` when a conversion failure happens before a Spring Messaging message is constructed. Never assume the converted payload is always accessible.

### 8.2. Listener Container `ErrorHandler`

At the container level, `org.springframework.util.ErrorHandler` (default implementation `ConditionalRejectingErrorHandler`) classifies exceptions that escape the listener adapter. It also applies to cases where the business method **was never invoked**, such as payload conversion errors or method argument binding failures.

| Layer | Where Configured? | Primary Role |
| --- | --- | --- |
| `@RabbitListener` method | `errorHandler = "beanName"` | Log, produce a reply, or throw a new exception for a specific listener |
| Container `ErrorHandler` | `factory.setErrorHandler(...)` | Classify unhandled exceptions, especially pre-method fatal errors |
| Retry advice / recoverer | `factory.setAdviceChain(...)` or Boot properties | Bound listener invocation count; decide action once retries are exhausted |
| Broker DLX | Policy / queue arguments + binding | Route messages rejected with `requeue=false` to a dead-letter queue |

These layers cooperate, but none replaces another. `ErrorHandler` does not create a DLQ; `@RabbitListener(errorHandler=...)` does not guarantee broker ACK.

## 9. `ConditionalRejectingErrorHandler` and Poison Messages

Spring AMQP uses `ConditionalRejectingErrorHandler` by default to prevent infinite loops on messages that cannot be processed due to **fatal** errors. The default list includes categories such as:

- `org.springframework.amqp.support.converter.MessageConversionException` when the converter cannot read the body.
- `org.springframework.messaging.converter.MessageConversionException` when converting input for a method parameter fails.
- `MethodArgumentNotValidException` or `MethodArgumentTypeMismatchException` due to validation or type mismatch.
- Certain reflection/type errors such as `NoSuchMethodException` or `ClassCastException` in the cause chain.

When classified as fatal, the default handler throws `AmqpRejectAndDontRequeueException`; the delivery is rejected **without requeue** even when `defaultRequeueRejected=true`. This list may vary across versions, so check your target version's documentation before extending rules.

Example: a listener expects a JSON DTO, but the publisher sends an invalid string. The converter can throw an error **before the listener method runs**. Putting `try/catch` inside the listener method will not catch this situation.

### 9.1. Fatal Errors with `MANUAL` and `x-death`

A few easily overlooked details:

- In modern Spring AMQP versions, fatal errors occurring before the method is called can be rejected by the container even under `MANUAL` mode (`rejectManual=true` by default on `ConditionalRejectingErrorHandler`), because no method ever received the delivery to ack it manually.
- If a message carrying `x-death` returns and hits a fatal error again, `ConditionalRejectingErrorHandler` can by default **discard** the message to break dead-letter/TTL loops. This behavior is controlled by `discardFatalsWithXDeath`. Check audits/metrics rather than assuming every poison message always lands in the DLQ.
- `x-death` reflects **broker-driven dead-lettering events**; it is not a universal counter of every `basic.nack(requeue=true)`. Starting in RabbitMQ 4, the broker does not trust client-supplied `x-death` headers as control headers.

When you want to treat your own project's business errors as fatal, you can supply a custom `FatalExceptionStrategy`, or extend `ConditionalRejectingErrorHandler.DefaultExceptionStrategy` and override `isUserCauseFatal(Throwable)`. Only do this when classification rules are clear; misclassifying a transient error as fatal removes the chance to retry.

## 10. MANUAL Acknowledgement: Deciding Every Delivery Explicitly

When you need explicit control over when a message is acked, configure the factory with `AcknowledgeMode.MANUAL`:

```java
@Bean("manualOrdersFactory")
SimpleRabbitListenerContainerFactory manualOrdersFactory(
        ConnectionFactory connectionFactory) {
    var factory = new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    factory.setPrefetchCount(5);
    return factory;
}
```

The listener receives `org.springframework.amqp.core.Message` and the RabbitMQ Java client channel:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrdersListener {
    @RabbitListener(
            queues = OrdersTopology.MAIN,
            containerFactory = "manualOrdersFactory"
    )
    public void onMessage(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String value = new String(message.getBody(), StandardCharsets.UTF_8);

        try {
            if (!value.startsWith("order:")) {
                throw new IllegalArgumentException("Wrong format");
            }
            if (value.equals("order:TIMEOUT")) {
                throw new IllegalStateException("Temporary dependency failure");
            }

            // Process successfully and persist business result before acking.
            persistOrder(value);
        } catch (IllegalArgumentException permanent) {
            channel.basicReject(tag, false);      // Do not requeue: DLX or drop
            return;
        } catch (IllegalStateException transientFailure) {
            channel.basicNack(tag, false, true);  // Requeue: may be redelivered immediately
            return;
        }

        channel.basicAck(tag, false); // Ack only the current delivery
    }

    private void persistOrder(String order) {
        // Illustrative: replace with DB persistence with idempotency control.
    }
}
```

**Notes when applying:**

1. `basicAck`, `basicReject`, and `basicNack` are only valid when invoked on the **exact channel and delivery tag** of the message. A delivery tag is a sequence number **scoped to the channel**, not a global business ID.
2. `multiple=false` on `basicAck`/`basicNack` limits the action to the current delivery. Setting `multiple=true` affects **every unacked delivery up to that tag** on the same channel, which is dangerous when handling deliveries asynchronously or concurrently in-flight.
3. If an exception is thrown before ack/nack in `MANUAL` mode, do not assume the container will automatically settle it for you. An unacked delivery consumes prefetch capacity and can be redelivered when the channel/connection closes.
4. The demo snippet requeues `TIMEOUT` **immediately**. Production needs bounded retries, backoff/delay, and a dead-letter path when thresholds are exceeded.
5. If `basicAck` fails due to channel loss after DB commit, the acknowledgement state is ambiguous. Redelivery and idempotency must be planned for.

In real tests, keep only one active listener on `orders.processing` per experiment. Enabling both AUTO and MANUAL listeners on the same queue makes RabbitMQ split messages between competing consumers, producing inconsistent observations.

## 11. Bounded Retries Before Deciding to Reject

For network errors, database timeouts, or external API failures, repeatedly invoking `ImmediateRequeueAmqpException` is usually too fast. A bounded retry policy allows a few attempts with backoff, then transitions to recovery/DLQ.

### 11.1. Configuring via Spring Boot

Example for **Spring Boot 3.x** with the simple listener container using Boot's default factory:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          initial-interval: 500ms
          multiplier: 2
          max-interval: 2s
          max-attempts: 3
```

**For Spring Boot 4.x**, the `retry.max-attempts` property was renamed to `retry.max-retries`. To execute a total of three listener calls (one initial call and two retries), replace the final configuration line with:

```yaml
          max-retries: 2  # Spring Boot 4.x: number of retries after the first attempt
```

This configuration applies to Boot's auto-configured default factory; the custom `ordersListenerFactory` bean from Section 5 does not automatically inherit these retry settings. When deploying, verify the configuration metadata for your exact Spring Boot version because property names and counting semantics differ between 3.x and 4.x.

Meaning of `max-attempts: 3`: up to three executions in one consumer-side retry cycle, **including the first attempt**, with short waits between tries. The retry interceptor runs retry logic inside the application; RabbitMQ does not create three new messages.

Spring Boot typically configures `RejectAndDontRequeueRecoverer` when listener retries are exhausted, unless the application overrides the recoverer. Verify which `MessageRecoverer` is active if messages must reach the DLQ; a recoverer that handles the failure and returns normally causes an ACK, so the broker will **not** dead-letter that message.

### 11.2. Explicit Retry Configuration for a Custom Factory

To avoid relying on auto-configuration when using a custom `ordersListenerFactory`, attach advice directly to the factory:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

// Inside ordersListenerFactory(...) from Section 5:
factory.setAdviceChain(
        RetryInterceptorBuilder.stateless()
                .maxAttempts(3)                // 1 initial attempt + up to 2 retries
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
);
```

`spring-retry` must be on the classpath if your starter/project version does not already provide it. `RejectAndDontRequeueRecoverer` throws `AmqpRejectAndDontRequeueException` once retries are exhausted so the container rejects with `requeue=false`. If a DLX is configured, the broker routes the delivery to the DLQ.

**Classify before retrying:** Default stateful/stateless retry can apply to many exception types, including unrecoverable data errors. Configure a retry policy with root-cause classification and `traverseCauses` when you want to **retry only transient exceptions**; listener method exceptions are normally wrapped in `ListenerExecutionFailedException`. Avoid long-running retries while holding transactions/channels or keeping consumer threads busy.

### 11.3. Recovery Is Not Synonymous with Dead-Lettering

| Recovery After Retries Exhausted | Action on Original Delivery |
| --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws reject without requeue; broker may use DLX |
| `RepublishMessageRecoverer` | Application publishes **a new message** to an error exchange; when the recoverer returns normally, the original delivery may be ACKed |
| Recoverer only logs and returns | Container may ACK; original message does not automatically go to DLQ |
| Requeue via special exception | Broker may redeliver; loops must be bounded |

With `RepublishMessageRecoverer`, consider publisher confirms and the risk of failed duplicate publishing. If republish fails while the original delivery gets acked, an event can be lost. When high reliability is required, use an appropriate recoverer and confirmation mechanism.

## 12. ACK, Transactions, and Asynchronous Processing

### 12.1. Database Transactions Do Not Automatically Share Atomicity with RabbitMQ Acknowledgements

```text
Consumer receives event E
    -> INSERT/UPDATE database
    -> database COMMIT
    -> container sends ACK
```

If the process stops **after COMMIT but before ACK**, RabbitMQ can redeliver event `E`. Spring's `@Transactional` for a database does not automatically create a distributed atomic transaction with RabbitMQ. A listener can re-run after a failure even though side effects already took place.

The design needs:

- A stable `eventId`; a unique constraint or `processed_events(event_id)` inbox table.
- Idempotency check/write inside the **same DB transaction** as the business mutation.
- ACK only after the required business state is durable.
- For multi-system workflows, consider transactional outbox, sagas, or idempotent operations instead of promising exactly-once solely through acks.

### 12.2. Async Listeners

When `@RabbitListener` returns `CompletableFuture` or `Mono`, the method **returning a future** does not mean processing is finished. Spring AMQP supports deferring ACK/NACK until the async result completes and has mechanisms to switch to appropriate MANUAL acknowledgement in supported versions. Configure and test for your exact version, including the branch where the future completes exceptionally.

Do not write a listener that submits a task to another thread and immediately returns `void`, assuming the container knows when the task finishes: under `AUTO`, it can ACK before the background task completes.

### 12.3. Batch Listeners and Multiple Deliveries

When a listener aggregates multiple messages into a `List`, one exception can affect the whole batch of deliveries currently handled by the container. For producer-created batches, the broker sees a single physical AMQP message. For consumer-created batches, the broker sees multiple physical messages, yet retry/recovery does not automatically isolate the exact failing element.

Carefully evaluate transaction boundaries, partial-failure ACK behavior, and idempotency before applying a retry interceptor to a batch listener. Do not assume only the failing item will be nacked individually.

## 13. Making Error Decisions Based on Business Characteristics

A guideline table for organizing policies rather than catching all exceptions identically:

| Error Type | Examples | Typically Appropriate Handling |
| --- | --- | --- |
| Unfixable by retrying | Bad schema, missing required field | Reject without requeue; DLQ and alert |
| Transient, recoverable | Database timeout, HTTP 503 | Bounded retries with backoff, then DLQ |
| Duplicate already-processed event | Same `eventId` already committed | Skip side effects; return normally to ACK |
| Business state conflict needing investigation | Missing order, conflicting state | Classify by likelihood of late-arriving data; delayed retry or DLQ per contract |
| Programming bug repeating on every message | `NullPointerException`, converter bug | Alert, curb loop, investigate and patch |
| Broker/channel connection loss | TCP reset, broker restart | Container reconnect/recovery; distinguish from business errors |

Do not classify solely by the `RuntimeException` class. For example, `IllegalStateException` might represent a temporary network outage or a permanently violated invariant. Define clear business exceptions, include logging/correlation IDs, and bound execution counts.

### A Pragmatic Decision Tree

```mermaid
flowchart TD
    A["Listener failed"] --> B{"Business work already done previously?"}
    B -->|"Yes, eventId already processed"| C["Return normally -> ACK"]
    B -->|"No"| D{"Can the error clear after waiting?"}
    D -->|"No"| E["Reject without requeue -> DLQ"]
    D -->|"Yes"| F{"Retry budget remaining?"}
    F -->|"Yes"| G["Bounded backoff / retry"]
    F -->|"Exhausted"| E
    G --> H{"Succeeded?"}
    H -->|"Yes"| I["Commit and ACK"]
    H -->|"No"| F
```

## 14. Observability and Troubleshooting

A wrong ACK decision often only surfaces during production errors. In operations, correlate application logs with RabbitMQ state:

| Signal | Likely Indication | What to Check |
| --- | --- | --- |
| High `messages_ready` | Consumers falling behind or messages being requeued | Throughput, consumer count, backpressure |
| High `messages_unacknowledged` | Messages delivered but not acked | Processing latency, prefetch, missing manual ack |
| Spiking redeliveries | Requeue loop or crashing/restarting consumers/channels | `defaultRequeueRejected`, retry policy, crashes |
| Rapidly growing DLQ | Data errors or persistent downstream dependency failure | `x-death`, reason, schema, exception types |
| Listener logs errors yet queue drains normally | Exceptions swallowed or recoverer returning normally | Catch blocks, `RabbitListenerErrorHandler`, recoverers |
| Main queue empty and DLQ empty despite errors | Rejected without DLX or accidentally acked | DLX topology, bindings, return logic |

When logging errors, include `eventId`, queue, routing key, exception type, application retry count, and `redelivered` (if available), but **do not log sensitive payloads**. `redelivered=true` only indicates the broker delivered the message at least once before; it is not an exact attempt counter.

Quorum queues have their own broker-side delivery limits and dead-lettering mechanisms. Distinguish broker delivery counts from retries occurring **inside the application** before ack/nack, as these two counters and two policy layers are not identical.

## 15. Hands-On Lab: Verifying Each Decision

Perform on a lab vhost/queue. Enable **one listener** on the main queue per experiment.

1. **Successful ACK.** With `acknowledge-mode=AUTO`, send `order:123`. Verify the listener processes it, the main queue decreases by one message, and the DLQ does not grow.
2. **Reject without requeue.** Send `bad-format`. Verify the message moves from `orders.processing` via broker dead-lettering to `orders.failed` with `x-death` metadata.
3. **Change default policy.** With `defaultRequeueRejected=false`, send `order:TIMEOUT` and inspect the DLQ. Switch to `true` for a brief test, observe rapid redeliveries; stop the consumer immediately after confirming the behavior.
4. **Special exceptions.** While `defaultRequeueRejected=true`, throw `AmqpRejectAndDontRequeueException` for a format-valid payload; confirm it still takes the reject-without-requeue branch. When default is false, test `ImmediateRequeueAmqpException` in a controlled setup to confirm requeue still occurs.
5. **Bounded retry.** Apply the 3-attempt config with backoff and `RejectAndDontRequeueRecoverer`. Simulate a permanent timeout, count listener invocations, and verify the original delivery finally enters the DLQ.
6. **MANUAL ack.** Using `ManualOrdersListener`, send valid and invalid messages. Observe ack, reject, and nack. In a separate test, intentionally omit ack to observe `unacked`; close the consumer/channel to verify redelivery.
7. **Idempotency.** Send two messages with the same `eventId`, simulating successful DB write while ACK fails to reach the broker; verify data is updated only once despite redelivery.

**Outputs to record:** listener invocation count, requeue policy, `ready/unacked` fluctuations, DLQ contents, exceptions, and business state. Do not check only for stack traces: verify messages are handled properly **after errors**.

## 16. Self-Assessment Questions

1. How does Spring AMQP's `AUTO` differ from RabbitMQ's `autoAck=true`?
2. When `defaultRequeueRejected=true`, why can a schema-invalid JSON message still be rejected without requeue?
3. If a listener catches `Exception`, logs it, and returns, does the container automatically treat that as a failure?
4. Which decisions do `AmqpRejectAndDontRequeueException` and `ImmediateRequeueAmqpException` override?
5. Why is `basicNack(tag, false, true)` not considered a backoff retry?
6. If no DLX is configured and a listener rejects with `requeue=false`, what happens?
7. When `@RabbitListener(errorHandler=...)` returns normally, how does it affect ACK?
8. At which layer is a message error handled when it fails before the listener method is invoked?
9. Why can a successful database commit still lead to message redelivery?
10. When using a custom `MessageRecoverer` after retries are exhausted, what must you verify to guarantee messages reach the DLQ?

## References

- [Spring AMQP — Exception Handling (ConditionalRejectingErrorHandler)](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — @RabbitListener: Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience, Retry and Recoverers](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring Boot 3.5 — Application Properties (RabbitMQ retry.max-attempts)](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot 4.1 — Application Properties (RabbitMQ retry.max-retries)](https://docs.spring.io/spring-boot/4.1/appendix/application-properties/)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
