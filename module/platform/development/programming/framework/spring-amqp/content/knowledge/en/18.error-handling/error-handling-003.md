# ListenerExecutionFailedException and Failed Messages

In the **Error Handling** chapter of **SPRING_AMQP**, when a **@RabbitListener** method fails, Spring AMQP typically wraps the underlying cause in **ListenerExecutionFailedException**. This exception helps the system identify **why the listener failed** and **which delivery caused the failure**, even when the message is too malformed to be converted into a Java object.

Understanding this exception properly is essential in a complete RabbitMQ flow: the producer sends via **RabbitTemplate** through an exchange, routing key, and binding; the queue holds the message; the listener container receives the delivery, invokes the converter and business method; and then decides whether to ACK, requeue, or reject. If a malformed message is immediately requeued without limits, it can become a **poison message** causing infinite loops, burning CPU, and delaying valid messages.

This lesson explains **getCause()**, **getFailedMessage()**, **getFailedMessages()**, how to safely inspect the raw body and MessageProperties, classifying conversion/validation/business errors, the two layers of error handlers, retries, dead-lettering, and runnable Spring Boot examples.

> **Principle:** **ListenerExecutionFailedException** is information about a listener execution failure, **not** a retry or DLQ decision. The final outcome also depends on **RabbitListenerErrorHandler**, **ConditionalRejectingErrorHandler**, **defaultRequeueRejected**, acknowledgment mode, retry interceptors, and dead-letter topology.

## 1. Where Does the Exception Appear in the Message Path?

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["Exchange"]
    E --> Q[("Queue")]
    Q --> C["Listener container"]
    C --> V["Message converter<br/>argument validation"]
    V --> L["@RabbitListener"]
    V -->|"Conversion failed"| X["ListenerExecutionFailedException"]
    L -->|"Throw exception"| X
    X --> H{"Error handling"}
    H -->|"Requeue"| Q
    H -->|"Reject, requeue=false"| DLX["Dead-letter exchange"]
    DLX --> DLQ[("DLQ")]
~~~

Errors can arise at different layers:

| Stage | Example | Was the Listener Method Invoked? |
|---|---|---|
| Broker delivers message | Consumer receives delivery | Not yet |
| AMQP MessageConverter | Malformed JSON or mismatched contentType | **Possibly not** |
| Spring method argument resolution | Type mismatch, `@Valid` validation failure | **Possibly not** |
| Business listener | Invalid orderId, business rule violation | **Called** |
| Downstream | Database timeout, API returns HTTP 503 | **Called** |
| Channel/connection infrastructure | Broker disconnect, channel closed | Not necessarily related to a method error |

Key point: **a try/catch placed inside the listener method cannot catch all conversion errors that happen before the method is invoked**. In that scenario, you need an adapter/container-level error handler.

A typical stack trace looks like:

~~~text
org.springframework.amqp.rabbit.support.ListenerExecutionFailedException:
  Listener method could not be invoked
Caused by: org.springframework.amqp.support.converter.MessageConversionException:
  Cannot convert incoming message
Caused by: com.fasterxml.jackson.core.JsonParseException:
  Unexpected JSON token
~~~

Exact lines depend on the Spring and converter versions; **do not parse stack trace strings to decide retries**. Rely on the exception type and root cause instead.

## 2. What Information Does ListenerExecutionFailedException Provide?

Class name:

~~~java
org.springframework.amqp.rabbit.support.ListenerExecutionFailedException
~~~

Key APIs to remember:

| API | Returns | Purpose |
|---|---|---|
| **getCause()** | Underlying Throwable | Identify the actual failure |
| **getMessage()** | Wrapper exception description | Summary logging, not for use as an error enum |
| **getFailedMessage()** | org.springframework.amqp.core.Message | The AMQP message associated with the failure |
| **getFailedMessages()** | Collection of AMQP Messages | Inspect multiple messages when a batch fails |
| **getStackTrace()** | Call stack | Controlled debugging |

**getFailedMessage() returns the raw AMQP Message**, not the `@RabbitListener` method's DTO. It contains the **body as byte[]** and **MessageProperties**. This lets you inspect `contentType`, routing key, or `messageId` even when the failure happens before deserialization finishes.

Do not assume every error branch always carries exactly one failed message. With batch or specialized adapters, multiple messages may be involved. In diagnostic code, handle a missing single object safely or use **getFailedMessages()** when appropriate.

### 2.1. Raw Body and MessageProperties

~~~text
org.springframework.amqp.core.Message
  body: byte[]
  messageProperties:
    messageId
    correlationId
    contentType / contentEncoding
    receivedExchange / receivedRoutingKey
    consumerQueue / deliveryTag
    redelivered
    headers (schema-version, x-death, ...)
~~~

| Metadata | Used to Find Out |
|---|---|
| messageId | Which event/job failed |
| correlationId | Which workflow or request it belongs to |
| consumerQueue | Which queue the listener received the delivery from |
| receivedExchange | Actual exchange used when sending |
| receivedRoutingKey | Routing key when the broker delivered it |
| contentType | Whether the body is declared as JSON/text/binary |
| contentEncoding | Whether charset or encoding convention matches |
| body.length | Message size without exposing contents |
| redelivered | Broker flag marking a redelivered delivery |
| deliveryTag | Delivery sequence number within the current channel |
| headers | Schema version, dead-letter history, or application metadata |

**deliveryTag is not an event ID**, and **redelivered is not an exact retry count**. A producer can publish two copies with the same `eventId`, where each copy is a fresh delivery and may not have `redelivered=true`.

### 2.2. Wrapper and Root Cause Are Two Different Layers

~~~mermaid
flowchart TD
    E["ListenerExecutionFailedException"] --> C["getCause() / cause chain"]
    C --> P["MessageConversionException"]
    C --> V["Validation exception"]
    C --> B["Business rule exception"]
    C --> T["Transient downstream exception"]
    P --> N["Usually do not retry the same message"]
    V --> N
    B --> D["Consult contract to decide"]
    T --> R["Bounded retry + backoff"]
~~~

Do not write logic along the lines of "if it is `ListenerExecutionFailedException`, reject it." The exact same wrapper appears for both unrecoverable JSON errors and temporary database failures.

Create meaningful domain exceptions, such as **InvalidOrderEventException** for permanently invalid payloads/contracts and **TemporaryBillingException** for dependency failures. Do not assume every `IllegalArgumentException` is permanent or every `IllegalStateException` is transient.

## 3. Spring AMQP's Two Error-Handling Layers

| Component | Where Configured | What It Receives | Role |
|---|---|---|---|
| **RabbitListenerErrorHandler** | **@RabbitListener(errorHandler="...")** | Raw AMQP Message, converted message if available, exception wrapper | Diagnose or build an error reply; can rethrow for container handling |
| **org.springframework.util.ErrorHandler** | Listener container/factory | Throwable | Container-level exception handling hook |
| **ConditionalRejectingErrorHandler** | Common default ErrorHandler | Throwable and FatalExceptionStrategy | Requests reject without requeue for fatal errors |
| **Retry interceptor/recoverer** | Advice chain if configured | Exception/attempts | Bounded retries followed by recover/reject choice |

**RabbitListenerErrorHandler is not the same as container ErrorHandler.** The annotation-level handler can return a reply object; if it returns normally, the listener may be considered to have handled the error and the container will ACK under AUTO mode. When the goal is only to **log and let retry/DLQ decide**, you must **rethrow the exception**, not merely return `null`.

In Spring AMQP 3.2.x, **RabbitListenerErrorHandler** has a four-parameter signature including **Channel**; in some older versions the signature had three parameters or a different overload. The Java examples below target **Spring AMQP 3.2.x / Spring Boot 3.x**; check the API if using Spring AMQP 4.x.

## 4. Spring Boot Example: Creating a Queue and DLQ to Observe Errors

### 4.1. Dependencies and Connection

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
~~~

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: local-demo-only
~~~

This example uses local credentials. Real environments must use environment variables or a secret manager and never commit passwords. The queues/exchanges below must belong to the proper vhost with appropriate declare/read/write permissions for the user.

### 4.2. Topology: Main Queue and Dead-Letter Queue

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ErrorHandlingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.placed";
    public static final String QUEUE = "billing.order-placed.q";
    public static final String DLX = "billing.errors.dlx";
    public static final String DLQ = "billing.order-placed.dlq";
    public static final String DEAD_KEY = "billing.order-placed.failed";

    @Bean
    public Declarables errorResources() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        DirectExchange dlx =
                new DirectExchange(DLX, true, false);

        Queue work = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue failed = QueueBuilder.durable(DLQ).build();

        return new Declarables(
                exchange,
                dlx,
                work,
                failed,
                BindingBuilder.bind(work).to(exchange).with(ROUTING_KEY),
                BindingBuilder.bind(failed).to(dlx).with(DEAD_KEY)
        );
    }
}
~~~

When the listener rejects with **requeue=false**, the broker can dead-letter the message to **billing.order-placed.dlq** if the DLX and binding are configured properly. Without a DLX, a rejected message may be discarded.

**Declaring a DLX does not automatically enable retries.** A dead-lettered queue is a storage path for failed messages, not an automatic retry loop unless an additional mechanism is designed.

### 4.3. DTO and Listener with Two Types of Errors

~~~java
public record OrderPlacedEvent(
        String eventId,
        String orderId,
        long totalCents
) {}
~~~

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {

    @RabbitListener(
            queues = ErrorHandlingTopology.QUEUE,
            containerFactory = "ordersListenerFactory",
            errorHandler = "diagnosticRabbitErrorHandler"
    )
    public void handle(OrderPlacedEvent event) {
        if (event.orderId() == null || event.orderId().isBlank()
                || event.totalCents() < 0) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid OrderPlaced contract"
            );
        }

        if ("temporary".equals(event.orderId())) {
            throw new IllegalStateException(
                    "Billing service temporarily unavailable"
            );
        }

        System.out.println("Accepted order " + event.orderId());
    }
}
~~~

**AmqpRejectAndDontRequeueException** requests not requeueing messages that violate the contract. **IllegalStateException** here only simulates a transient failure; real applications need dedicated domain exceptions and bounded retries. Malformed JSON errors can happen before the method runs, because Spring must convert bytes into **OrderPlacedEvent**.

### 4.4. JSON Converter and Container Error Handler

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ErrorListenerConfiguration {

    @Bean("ordersListenerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(new Jackson2JsonMessageConverter());
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);

        // Demo does not immediately retry all errors since bounded retry is not configured yet.
        factory.setDefaultRequeueRejected(false);
        factory.setErrorHandler(new ConditionalRejectingErrorHandler());
        return factory;
    }
}
~~~

**defaultRequeueRejected=false** is set here for **safe experimentation**, preventing failed messages from looping indefinitely. It also means **transient errors are not retried yet** and will be rejected, potentially going straight to the DLQ. In production, use a policy classifying permanent vs. transient errors with bounded retries/backoff instead of treating every exception alike.

If Spring Boot's `RabbitAdmin` declares the topology automatically, queues/exchanges/bindings are created when the connection is ready. If a queue with the same name already exists with different DLX arguments, durability, or queue type, active declaration may fail with **406 PRECONDITION_FAILED**; never delete a queue holding messages just to bypass the error.

## 5. Safely Diagnosing failedMessage Using RabbitListenerErrorHandler

This example uses the four-parameter **RabbitListenerErrorHandler** API from Spring AMQP 3.2.x. We inspect the raw failed Message, log metadata safely, and **rethrow the exception** so the container continues handling it according to policy.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DiagnosticErrorHandlerConfig {
    private static final Logger log =
            LoggerFactory.getLogger(DiagnosticErrorHandlerConfig.class);

    @Bean("diagnosticRabbitErrorHandler")
    public RabbitListenerErrorHandler diagnosticRabbitErrorHandler() {
        return (amqpMessage, channel, convertedMessage, exception) -> {
            Message failed = exception.getFailedMessage();
            if (failed == null) {
                failed = amqpMessage;
            }

            Throwable cause = exception.getCause() == null
                    ? exception : exception.getCause();

            if (failed == null) {
                log.error(
                        "Listener failed without raw message: errorType={}",
                        cause.getClass().getSimpleName()
                );
            } else {
                MessageProperties props = failed.getMessageProperties();

                log.error(
                        "Listener failed: id={}, queue={}, exchange={}, " +
                        "routingKey={}, contentType={}, bodyBytes={}, " +
                        "redelivered={}, errorType={}",
                        props.getMessageId(),
                        props.getConsumerQueue(),
                        props.getReceivedExchange(),
                        props.getReceivedRoutingKey(),
                        props.getContentType(),
                        failed.getBody() == null ? 0 : failed.getBody().length,
                        props.isRedelivered(),
                        cause.getClass().getSimpleName()
                );
            }

            // Do not swallow the error; let the container reject/requeue per policy.
            throw exception;
        };
    }
}
~~~

**Why not log failed.getBody() directly?** The payload may contain customer names, addresses, payment tokens, or secrets. Logging raw bytes, `Message.toString()`, and sometimes full exception messages can expose sensitive data.

**convertedMessage** can be null when conversion fails before a Spring Messaging `Message` is created. In that case, the raw **amqpMessage** can still help determine the data type and routing metadata.

If a listener error handler **returns normally** instead of throwing an exception, Spring may treat the method as handled and send a reply if the request has **replyTo/@SendTo**. Under AUTO mode, the message may be ACKed. Therefore, a logging-only handler must **rethrow the exception**.

### 5.1. Do Not Infer Retry Count from redelivered

The **redelivered** flag indicates the broker marked this delivery as having been delivered before and returned. It does not tell you the exact attempt number. A producer could publish the same `eventId` twice on its own, and neither delivery would necessarily have `redelivered=true`.

When you need to cap retries, use a **reliably managed attempt count** within the retry mechanism or controlled message metadata, paired with an **idempotency key** to protect side effects.

## 6. Sending Valid and Failing Messages

Use **RabbitTemplate.send** to pass raw JSON bytes with an explicit contentType:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderTestPublisher {
    private final RabbitTemplate template;

    public OrderTestPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId, String json) {
        Message message = MessageBuilder.withBody(
                json.getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding("UTF-8")
                .setMessageId(eventId)
                .build();

        template.send(
                ErrorHandlingTopology.EXCHANGE,
                ErrorHandlingTopology.ROUTING_KEY,
                message
        );
    }
}
~~~

In a test or runner with the **OrderTestPublisher** bean, call:

~~~java
publisher.publish(
        "evt-good-1",
        "{\"eventId\":\"evt-good-1\",\"orderId\":\"ord-1\",\"totalCents\":1200}"
);

publisher.publish(
        "evt-bad-1",
        "{\"eventId\":\"evt-bad-1\",\"orderId\":\"\",\"totalCents\":1200}"
);

publisher.publish(
        "evt-json-1",
        "{\"eventId\":\"evt-json-1\",\"orderId\":"
);

publisher.publish(
        "evt-temp-1",
        "{\"eventId\":\"evt-temp-1\",\"orderId\":\"temporary\",\"totalCents\":1200}"
);
~~~

Expected results table when configured properly:

| Event | Cause | Does Listener Method Run? | Demo Policy |
|---|---|---|---|
| **evt-good-1** | No error | Yes | Process and ACK |
| **evt-bad-1** | Invalid domain event | Yes | Reject without requeue → DLQ |
| **evt-json-1** | Malformed JSON | Possibly not | Fatal conversion → reject → DLQ |
| **evt-temp-1** | Simulated downstream exception | Yes | With defaultRequeueRejected=false: reject → DLQ |

Both the JSON error and business error examples may surface as **ListenerExecutionFailedException**, yet their **getCause()** and failure stage differ.

**Note:** A DTO using a primitive `long` field may receive `0` if the field is missing, depending on Jackson settings. Real applications must validate presence, types, and values of required fields against a schema; the code above only illustrates the listener failure path.

## 7. ConditionalRejectingErrorHandler and Fatal Errors

Spring AMQP uses **ConditionalRejectingErrorHandler** by default in many listener containers. This handler consults **FatalExceptionStrategy** to identify errors that should not be requeued.

In Spring AMQP 3.x, error groups typically classified as fatal include:

- **org.springframework.amqp.support.converter.MessageConversionException**.
- **org.springframework.messaging.converter.MessageConversionException**.
- **MethodArgumentNotValidException** from validation.
- **MethodArgumentTypeMismatchException** during argument resolution.
- **NoSuchMethodException**.
- **ClassCastException**.

When the fatal strategy returns `true`, the handler typically produces **AmqpRejectAndDontRequeueException**. The broker can then route the message to a DLQ if the queue declares a DLX.

### 7.1. defaultRequeueRejected and Special Exceptions

| Case | defaultRequeueRejected=true | defaultRequeueRejected=false |
|---|---|---|
| Normal non-fatal listener error | May requeue | Typically rejects without requeue |
| **AmqpRejectAndDontRequeueException** | Rejects without requeue | Rejects without requeue |
| **ImmediateRequeueAmqpException** | Requests requeue | May request requeue even when default is false |
| Recognized fatal conversion/validation error | Typically rejects without requeue | Rejects without requeue |
| Handler succeeds | ACKs per acknowledgment mode | ACKs per acknowledgment mode |

**Immediate requeue** has no backoff and can create rapid failure loops. Use a retry interceptor with bounded attempts, delay/backoff, and a recoverer—or a cycle-limited retry queue—to handle transient errors.

### 7.2. Adding Business Errors to FatalExceptionStrategy

In Spring AMQP 3.x, you can extend **ConditionalRejectingErrorHandler.DefaultExceptionStrategy**:

~~~java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FatalDomainPolicy {

    @Bean
    public ConditionalRejectingErrorHandler domainFatalHandler() {
        return new ConditionalRejectingErrorHandler(
                new ConditionalRejectingErrorHandler.DefaultExceptionStrategy() {
                    @Override
                    protected boolean isUserCauseFatal(Throwable cause) {
                        return cause instanceof InvalidOrderEventException
                                || super.isUserCauseFatal(cause);
                    }
                }
        );
    }
}
~~~

**InvalidOrderEventException** is an application-defined business exception; it should represent **permanent** errors only. For this configuration to take effect, assign the bean or an equivalent instance to the listener container factory. **Merely declaring the bean does not guarantee replacing every default error handler.**

Do not mark HTTP timeouts, database connection refused errors, or similar transient failures as fatal if they can recover.

### 7.3. Notes on x-death and DLQ Loops

RabbitMQ attaches an **x-death** header to certain messages that have been dead-lettered. In modern Spring AMQP, ConditionalRejectingErrorHandler has a **discardFatalsWithXDeath** mechanism to prevent fatal messages from endlessly bouncing back to the main queue and dead-lettering again.

That stops the loop, but it also means a fatal message redriven repeatedly may be **discarded**, leaving it absent from the expected queue for investigation. Therefore:

1. Avoid configuring main queue ↔ DLQ as an infinite retry loop.
2. Monitor fatal message counts and discard counts.
3. Build a **parking/quarantine queue** when preserving failed data is mandatory.
4. Design meaningful retry limits instead of inferring attempt counts from `redelivered`.
5. Verify policy behavior against your actual Spring AMQP/RabbitMQ versions.

## 8. Batch Listeners: getFailedMessages() vs. getFailedMessage()

When processing batches, a single invocation can involve multiple AMQP messages. **getFailedMessages()** provides the corresponding collection:

~~~java
import java.util.Collection;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.support.ListenerExecutionFailedException;

public void inspectBatch(ListenerExecutionFailedException exception) {
    Collection<Message> messages = exception.getFailedMessages();

    for (Message message : messages) {
        if (message == null) {
            continue;
        }
        System.out.println(
                "messageId=" + message.getMessageProperties().getMessageId()
                + ", bytes=" + message.getBody().length
        );
    }
}
~~~

This snippet is for technical inspection in a test environment. In production, use a logger and avoid printing raw bodies directly.

**Do not conclude that every message in a batch is corrupt simply because a batch execution failed.** A single message at a specific index may be the culprit. With **BatchListenerFailedException**, some container types can handle failures by index/message to manage ACK/NACK accordingly; verify behavior for your version.

## 9. Choosing Retry, Reject, or DLQ by Cause

| Error Type | Example | Strategy |
|---|---|---|
| **Invalid schema / malformed JSON** | Missing required field, wrong contentType | Usually reject without requeue → DLQ |
| **Permanent business rule** | Order not eligible for processing | Business response or DLQ per contract |
| **Transient downstream** | DB timeout, HTTP 503 | Bounded retry with backoff |
| **Code bug** | Unexpected NullPointerException | Alert, avoid infinite retry |
| **Broker/channel issue** | Connection loss | Let container reconnect/recover |
| **Duplicate** | eventId already processed | Skip repeated side effects, ACK safely |

### 9.1. In-Container Retry vs. Queue-Based Retry

A Spring-level **retry interceptor** can retry several times before the recoverer picks a final action. It may keep the consumer thread waiting between attempts.

A **retry queue** can hold messages for a delay interval before returning them to the main queue. This design requires TTL/dead-letter policies, cycle limits, history tracking, and loop prevention.

No strategy guarantees exactly-once delivery. If business changes committed but the ACK was lost, the same event may be redelivered. Use **eventId, unique constraints, and transactions** to prevent duplicate side effects.

### 9.2. A DLQ Only Receives Messages if the Topology Is Right

If a listener throws **AmqpRejectAndDontRequeueException** and the container rejects with `requeue=false`, the message **can** be routed to a DLQ. For that to happen, you need:

- The main queue configured with a **dead-letter-exchange**.
- The DLX existing and the target queue **bound** with the right routing key.
- Appropriate user/broker permissions and dead-letter publishing conditions satisfied.
- No conflicting policy altering the behavior.

If any link is missing, the message may be dropped or fail to appear in the expected DLQ. Always cross-check logs with the **RabbitMQ Management UI** and actual queue metrics.

## 10. Logging Failed Messages Without Exposing Data

A conversion failure may involve customer payloads or confidential data. Never log the full **Message.toString()** or JSON body in production without proper authorization and safeguards.

| Safe to Log | Should Not Log by Default |
|---|---|
| messageId/eventId | Entire body |
| correlationId | Tokens, passwords, API keys |
| consumerQueue, receivedRoutingKey | Personal data / addresses |
| contentType, contentEncoding | Payment details |
| body byte length | Headers containing secrets |
| Cause class / standardized error code | Exception messages echoing parts of the payload |
| redelivered, managed attempt count | Guessing retry count from redelivered |

A sensible log line:

~~~text
listenerId=billingOrderListener
messageId=evt-json-1
queue=billing.order-placed.q
exchange=orders.events
routingKey=order.placed
contentType=application/json
bodyBytes=45
redelivered=false
errorType=MessageConversionException
decision=REJECT_NO_REQUEUE
~~~

**Do not assume a log line with decision=REJECT_NO_REQUEUE means the message is sitting in the DLQ.** Check the broker to confirm dead-letter routing succeeded.

### 10.1. Which Metrics Should You Monitor?

| Metric | Purpose |
|---|---|
| Listener errors by cause type | Distinguish schema errors from downstream failures |
| Fatal rejects | Track poison messages |
| Retry attempts, backoff time | Spot overly aggressive retries |
| DLQ depth / oldest age | Detect lingering unprocessed messages |
| Ready / Unacked | Backlog and deliveries awaiting ACK |
| Redelivery rate | Signal for requeue loops |
| Consumer count | Confirm listeners remain active |
| Processing latency | Check whether downstream is slowing down |

If conversion errors spike right after a new producer deployment, inspect **schema versions and MessageConverters on both producer and consumer**, rather than just scaling concurrency.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only using try/catch inside @RabbitListener | Misses errors before method invocation | Use listener/container-level error handlers |
| Checking only the wrapper class | Cannot classify the true root cause | Inspect `getCause()` and the cause chain |
| Logging raw failedMessage body | Risks leaking sensitive data | Log a metadata whitelist |
| Handler logs and returns normally | May accidentally ACK | Rethrow the exception when unfinished |
| Unbounded requeue on every exception | Poison loop, high CPU | Bounded retry, fatal classification |
| Rejecting all errors immediately | Cannot recover from transient DB outages | Retry transient errors per policy |
| defaultRequeueRejected=false without a DLX | Messages may be discarded | Declare DLX/DLQ and monitor |
| Confusing redelivered with retry count | Inaccurate diagnostics | Use reliable attempt metadata |
| MANUAL ACK without ACKing/NACKing | Unacked count grows | Manage `deliveryTag` and channel properly |
| Not inspecting batch messages | Misses failing items in a batch | Use `getFailedMessages()` and batch-specific handling |
| Requeueing after DB commit without dedup | Repeated side effects | `eventId` + idempotent consumer |

## 12. Hands-On Exercises

### Exercise A — Business Exception

1. Start RabbitMQ with the topology from section 4 on a test vhost.
2. Send **evt-bad-1** with an empty `orderId`.
3. Inspect logs from the diagnostic error handler and the cause type.
4. Verify the message is rejected and appears in the DLQ when configured properly.
5. Explain why retrying this exact JSON does not fix the error.

### Exercise B — Conversion Failure Before Listener

1. Send **evt-json-1** containing malformed JSON.
2. Confirm the listener method does not process it as an `OrderPlacedEvent`.
3. Read `messageId`, routing key, `contentType`, and body size from the failed `Message`.
4. Compare with Exercise A in terms of cause type and stage of failure.
5. Verify the error handler and DLQ behave as expected.

### Exercise C — Transient Failure

1. Send **evt-temp-1**.
2. Observe that with **defaultRequeueRejected=false**, the message is not immediately retried.
3. Design a bounded three-attempt retry with backoff for downstream failures.
4. Propose the action once the retry budget is exhausted.
5. Describe the idempotency mechanism when the listener commits data but the ACK is lost.

### Exercise D — Handler Swallowing Exceptions

1. In a test environment, temporarily change the handler to **return null** instead of throwing.
2. Send a failing message and observe ACK/queue/DLQ behavior.
3. Explain why merely logging the exception is insufficient.
4. Restore the handler to rethrow the exception.

### Exercise E — Batch and x-death

1. Write a batch listener on a test queue; produce three messages with the second element malformed.
2. Inspect **getFailedMessages()** and discuss how to isolate the failing item.
3. Research **BatchListenerFailedException** for controlling batch error handling by version.
4. Test replaying a fatal message with a single `x-death` entry in a test environment.
5. Design a parking queue/retry limit to avoid infinite dead-letter loops.

## 13. Self-Assessment Questions

1. Why does `ListenerExecutionFailedException` not mean every error is permanent?
2. How does `getFailedMessage` differ from the DTO parameter of `@RabbitListener`?
3. When JSON is malformed, why might a `try/catch` inside the listener never run?
4. How can returning normally from `RabbitListenerErrorHandler` affect ACKs?
5. Which error types does `ConditionalRejectingErrorHandler` typically classify as fatal?
6. Does `defaultRequeueRejected=false` automatically create a dead-letter queue?
7. Why does `redelivered` not accurately represent how many times an event was sent?
8. In batch mode, when should you inspect `getFailedMessages`?
9. Why should you avoid logging raw bodies in systems handling payment data?
10. When a message with `x-death` is returned to the main queue repeatedly, what can happen with the fatal handler?

## 14. Summary

- **ListenerExecutionFailedException** links a listener execution failure with the **failing message**, accessible via **getCause()**, **getFailedMessage()**, or **getFailedMessages()**.
- **Conversion/validation** errors can happen before the `@RabbitListener` method actually executes.
- **RabbitListenerErrorHandler** helps observe errors at the annotated endpoint layer; **ConditionalRejectingErrorHandler** enforces fatal rejection policy at the container layer.
- **Do not swallow exceptions just to log them** if you want the container to continue rejecting/retrying.
- **Poison messages** typically need rejection and a DLQ; transient errors need bounded retries, backoff, and alerts.
- **defaultRequeueRejected** does not create a DLX/DLQ on its own; proper RabbitMQ topology is required.
- Metadata from `failedMessage` is useful, but avoid logging sensitive data from bodies and headers.
- Spring AMQP reliability still rests on **RabbitTemplate, exchange/queue/binding, @RabbitListener, publisher confirms, ACK, retry, dead-lettering, and idempotency**.

### Official References

- [Spring AMQP — ListenerExecutionFailedException API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/support/ListenerExecutionFailedException.html): `getFailedMessage` and `getFailedMessages`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler` and `FatalExceptionStrategy`.
- [Spring AMQP — @RabbitListener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): `RabbitListenerErrorHandler` and converted messages.
- [Spring AMQP — RabbitListenerErrorHandler Javadoc (3.2)](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/api/RabbitListenerErrorHandler.html): signature with `Channel`.
- [RabbitMQ — Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): ACK and NACK.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter mechanics on reject without requeue.
