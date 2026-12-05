# AmqpException and Exception Translation

When a Spring AMQP application communicates with RabbitMQ, the same underlying failure can appear in several forms: an `IOException` from the RabbitMQ Java client, an `AmqpConnectException` at `RabbitTemplate`, a `ListenerExecutionFailedException` in the listener container, or a `MessageConversionException` before the `@RabbitListener` method is even invoked. Simply catching `Exception` and retrying everything easily traps the system in redelivery loops, hides configuration errors, or mistakenly marks an unsuccessful operation as complete.

This lesson belongs to the **Error Handling** chapter of the **SPRING_AMQP** module. It focuses on **`org.springframework.amqp.AmqpException` and exception translation**—how Spring converts low-level RabbitMQ errors into runtime exceptions with AMQP semantics, and how to distinguish this translation step from **error handling** inside a listener. Examples connect `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, dead-lettering, transactions, and observability to design reliable asynchronous flows.

After completing this lesson, you will be able to:

- Explain why `AmqpException` is an unchecked exception and why Spring translates RabbitMQ Java client errors into a unified exception hierarchy.
- Recognize classes such as `AmqpConnectException`, `AmqpIOException`, `AmqpAuthenticationException`, `AmqpTimeoutException`, and `UncategorizedAmqpException`.
- Inspect the `getCause()` chain and channel/broker details to diagnose issues instead of guessing from the exception name alone.
- Distinguish exceptions at the **producer**, **converter**, **listener adapter**, **listener method**, and **listener container**.
- Use `AmqpRejectAndDontRequeueException` and `ImmediateRequeueAmqpException` when controlling message requeue behavior.
- Understand the role of `ConditionalRejectingErrorHandler`, `FatalExceptionStrategy`, retry/recoverer, and DLX.
- Write integration tests to verify network failures, malformed payloads, business errors, ACK/requeue, and recovery when the broker comes back up.

> **Version note:** Examples use Java 17+, Spring Boot 3.x / Spring AMQP 3.x with RabbitMQ over AMQP 0-9-1. Classes and APIs may vary across Spring AMQP versions; cross-check the Javadoc for your exact project version. Patterns that simulate connection loss, delete queues, or inject faults should only be run on a **test** RabbitMQ instance, never on a production system holding important messages.

## 1. First Distinguish Three Things: Translation, Handling, and Recovery

These three concepts sound similar but operate at different layers:

| Concept | Input | Output | Example |
| --- | --- | --- | --- |
| **Exception translation** | Errors from the RabbitMQ Java client library, often checked exceptions or protocol errors. | A runtime exception in the Spring AMQP hierarchy, preserving cause details where possible. | `IOException` → a specific `AmqpException`. |
| **Exception handling** | Exceptions from a listener, converter, or container. | Decisions to log, classify as fatal, reject/requeue, invoke a recoverer, or rethrow. | `ConditionalRejectingErrorHandler` classifies data conversion errors. |
| **Recovery/retry** | A failed operation or message. | Bounded retries, routing to a DLQ, fixing configuration, or reporting a business error. | Retry with backoff, then reject with `requeue=false`. |

```mermaid
flowchart TD
    A[RabbitMQ Java client<br/>IOException / shutdown signal] --> T[Spring AMQP infrastructure<br/>exception translation]
    T --> E[AmqpException hierarchy]
    E --> P{Where did it fail?}
    P -->|RabbitTemplate| PC[Producer service<br/>handles send failure]
    P -->|Container| LC[Listener container error path]
    L[Listener method throws business error] --> W[ListenerExecutionFailedException]
    C[Converter fails before handler] --> W
    W --> LC
    LC --> F[ErrorHandler / retry / recoverer]
    F --> R{ACK, requeue, or reject?}
    R -->|Reject, requeue=false| D[DLX or discard]
    R -->|Requeue| Q[Queue ready for redelivery]
```

**Core point:** Translation **does not decide retries or DLQ routing on its own**. An `AmqpConnectException` failing a publish call does not mean the broker returned a NACK. Likewise, a `ListenerExecutionFailedException` does not guarantee the message will be requeued; the container still evaluates signal exceptions, error handlers, and the acknowledge mode.

## 2. What Is `AmqpException`?

`AmqpException` resides in package `org.springframework.amqp` and **extends `RuntimeException`**. It serves as the base class allowing Spring AMQP components to throw errors without forcing every application-layer method to declare `throws IOException` or `throws TimeoutException` for RabbitMQ client specifics.

```java
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderEventSender {
    private final RabbitTemplate template;

    public OrderEventSender(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String orderId) {
        try {
            template.convertAndSend(
                    "orders.events.x", "order.created", orderId);
        } catch (AmqpException ex) {
            // The local publish operation failed at invocation time.
            // Record the event as unconfirmed; do not treat it as sent.
            throw new IllegalStateException(
                    "Unable to publish order.created event", ex);
        }
    }
}
```

Because `AmqpException` is unchecked, `catch` is **optional**, not syntactically enforced. When you catch it, attach a clear purpose: contextual logging, translating into a domain contract, enabling controlled retries, or returning an asynchronous status. Never swallow the exception and mark the business event as successfully published.

### 2.1. Common Subclasses

| Class | Typical Meaning | Next Step |
| --- | --- | --- |
| `AmqpConnectException` | Failure connecting to the broker; may wrap `ConnectException`. | Check network, host, port, broker availability; retry with backoff if appropriate. |
| `AmqpIOException` | Wrapped I/O error from an AMQP operation. | Inspect `cause`, check if connection/channel closed; do not assume it is always retryable. |
| `AmqpAuthenticationException` | Authentication failure when connecting to the broker. | Check credentials/TLS/vhost; usually requires fixing configuration before retrying. |
| `AmqpTimeoutException` | A time-bounded operation did not complete in time. | Outcome may be unknown; do not assume the broker never received the message. |
| `AmqpResourceNotAvailableException` | A required resource is unavailable for the operation being performed. | Check channel/connection/resources and broker health. |
| `AmqpIllegalStateException` | Invalid execution state for an AMQP operation. | Verify lifecycle and container/template configuration. |
| `AmqpUnsupportedEncodingException` | Character encoding not supported in the operation flow. | Fix content encoding, converter, and payload contract. |
| `UncategorizedAmqpException` | Error that does not match a more specific branch. | Inspect cause chain and broker shutdown reason; do not classify blindly by class. |
| `AmqpRejectAndDontRequeueException` | Special listener signal requesting rejection without requeue. | Suitable for errors that should not be retried immediately; use DLX if error data must be retained. |
| `ImmediateRequeueAmqpException` | Special listener signal requesting requeue. | Use only when immediate retry will not cause loops or unbounded load spikes. |

This table is **not the entire hierarchy**. Modules such as Spring Rabbit may add `AmqpMessageReturnedException`, `AmqpNackReceivedException`, `ListenerExecutionFailedException`, or exceptions specific to request/reply, publisher recovery, and streams.

**Do not equate one exception class with a single physical cause.** For instance, a broker channel closed due to `PRECONDITION_FAILED` may surface in logs as a shutdown signal at the RabbitMQ client layer and get wrapped across multiple Spring layers. Inspect **causes and reply codes** to distinguish topology errors from network failures.

### 2.2. Exception Hierarchy Abstracts AMQP Details

By using `AmqpException`, application services can interact with `AmqpTemplate` or `RabbitTemplate` uniformly. They do not need to scatter `catch (IOException)` and `catch (ShutdownSignalException)` across every message-sending site.

Benefits:

1. Simplifies APIs for the business layer.
2. Allows code to catch the broad `AmqpException` or a specific subclass when specialized handling is needed.
3. Preserves the original exception in `getCause()` for investigation.
4. Gives Spring Retry and container error handling a more stable classification point than low-level errors.

**Limitation:** Exception translation does not make an error "safe" or "transient." Nor does it promise an exact fixed subclass for every error across every library version.

## 3. How Are RabbitMQ Java Client Exceptions Translated by Spring?

The RabbitMQ Java client can throw checked exceptions, such as `java.io.IOException` during channel operations or `java.util.concurrent.TimeoutException` when opening a connection. It also emits shutdown/closure signals when a channel or connection is closed by the broker.

Spring AMQP typically **catches and translates** these low-level exceptions at integration boundaries, such as `RabbitTemplate` and `SimpleMessageListenerContainer`, into runtime exceptions within the `AmqpException` hierarchy.

A supporting utility class is:

```java
org.springframework.amqp.rabbit.support.RabbitExceptionTranslator
```

with the method:

```java
public static RuntimeException convertRabbitAccessException(Throwable ex)
```

This signature is shown for API recognition—**you do not need to invoke it manually in every service** because Spring already applies translation at the boundary with the RabbitMQ client. It returns an appropriate `RuntimeException` for the given case; it does not guarantee that every arbitrary `Throwable` will always map to one fixed subclass.

```mermaid
sequenceDiagram
    participant B as Business service
    participant T as RabbitTemplate
    participant C as RabbitMQ Java client
    participant R as Broker
    B->>T: convertAndSend(...)
    T->>C: basicPublish(...)
    C->>R: AMQP frame
    alt Synchronous I/O or connection error observed
        C--xT: IOException / client exception
        T->>T: Rabbit exception translation
        T--xB: AmqpException (with cause)
    else No synchronous exception
        T-->>B: Method returns
        R-->>T: Asynchronous publisher confirm/return if enabled
    end
```

### 3.1. Do Not Confuse "Synchronous Exception" with "Asynchronous Confirm"

If `convertAndSend(...)` returns normally, that **does not** confirm the broker has persisted the message. With publisher confirms, the ACK/NACK result can arrive **after** the method returns; if a published message cannot be routed and `mandatory` is enabled, the broker may send a **returned message**.

Similarly, an `AmqpTimeoutException` or connection loss during publish can leave the state **unknown as to whether the broker received the message**. Do not automatically treat a timeout as "definitely not sent" and retry blindly to create duplicates.

### 3.2. Inspecting `getCause()` and Root Cause

Example of a helper for safe logging:

```java
import org.springframework.amqp.AmqpException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AmqpFailureLogger {
    private static final Logger log =
            LoggerFactory.getLogger(AmqpFailureLogger.class);

    private AmqpFailureLogger() {}

    public static void logFailure(
            String operation, String eventId, AmqpException ex) {
        Throwable root = ex;
        while (root.getCause() != null && root.getCause() != root) {
            root = root.getCause();
        }
        log.error(
                "AMQP failure op={} eventId={} type={} rootType={} detail={}",
                operation, eventId, ex.getClass().getSimpleName(),
                root.getClass().getSimpleName(), root.getMessage(), ex);
    }
}
```

Include **event ID, exchange, routing key, vhost**, and correlation ID when available. Avoid logging full bodies containing sensitive data, passwords, access tokens, or URIs with credentials. The root cause is diagnostic context: if there is a broker reply code (such as `404 NOT_FOUND`, `403 ACCESS_REFUSED`, `406 PRECONDITION_FAILED`), record that code in a structured field when possible.

### 3.3. Broker Protocol Errors Can Be Asynchronous

A queue declared with a different `durable` flag or `x-queue-type` can cause the broker to close the channel with `PRECONDITION_FAILED`. This error does not always surface on the exact Java line calling `RabbitTemplate`; it may appear in shutdown listener logs, connection logs, or during declaration.

To investigate, correlate:

- Error timestamp and running operation.
- Exchange/queue name, virtual host, and existing resource state.
- Channel shutdown reason and AMQP reply code.
- The cause chain of the Spring exception.
- RabbitMQ server logs and metrics.

**Never automatically delete a production queue** simply because declaration failed: deleting it can wipe out a backlog and may only mask an unresolved migration issue.

## 4. Producer: Handle Exceptions While Still Tracking Publisher Confirms

The publish flow has **two failure points**:

1. **At invocation time:** `RabbitTemplate` encounters a synchronous error, such as being unable to open a connection. The application may receive an `AmqpException`.
2. **After invocation:** the broker sends a publisher confirm NACK, or a return notification if the message cannot be routed. This outcome must be correlated with the publish via `CorrelationData`, not inferred from `catch (AmqpException)`.

### 4.1. Configuring Publish Confirmations

With Spring Boot 3.x, for example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- `publisher-confirm-type: correlated` enables confirms correlated to each publish.
- `publisher-returns: true` enables receiving returned messages.
- `mandatory: true` requests a return when the broker cannot route the message under the corresponding AMQP conditions.

Simply enabling these three properties does not automatically retry a failed publish. The application must handle the future/callback, persist state, and decide on retries.

### 4.2. Attaching `CorrelationData` to Each Publish

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class ReliablePublisher {
    enum State { CONFIRMED, UNROUTABLE, NACK, UNKNOWN }

    record PublishResult(String eventId, State state, String detail) {}

    private final RabbitTemplate template;

    ReliablePublisher(RabbitTemplate template) {
        this.template = template;
    }

    CompletionStage<PublishResult> publish(
            String eventId, String orderId) {
        CorrelationData data = new CorrelationData(eventId);
        CompletableFuture<PublishResult> result = new CompletableFuture<>();

        try {
            template.convertAndSend(
                    "orders.events.x",
                    "order.created",
                    orderId,
                    message -> {
                        var props = message.getMessageProperties();
                        props.setMessageId(eventId);
                        props.setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    data);
        } catch (AmqpException ex) {
            // Do not conclude that the broker definitely did not receive it.
            result.complete(new PublishResult(
                    eventId, State.UNKNOWN,
                    "Local AMQP error: " + ex.getClass().getSimpleName()));
            return result;
        }

        data.getFuture().whenComplete((confirm, failure) -> {
            if (failure != null || confirm == null) {
                result.complete(new PublishResult(
                        eventId, State.UNKNOWN, "No clear confirm received"));
            } else if (!confirm.isAck()) {
                result.complete(new PublishResult(
                        eventId, State.NACK, confirm.getReason()));
            } else if (data.getReturned() != null) {
                result.complete(new PublishResult(
                        eventId, State.UNROUTABLE,
                        data.getReturned().getReplyText()));
            } else {
                result.complete(new PublishResult(
                        eventId, State.CONFIRMED,
                        "Broker ACK and no returned message"));
            }
        });

        return result;
    }
}
```

Here:

- `AmqpException` describes an error caught **synchronously** from the send call.
- `CorrelationData.getFuture()` returns the **publisher confirm** result for that specific send.
- `getReturned()` detects an **unroutable** message even when the broker sends a confirm ACK.
- `UNKNOWN` captures the reality that for certain network/timeout errors, the publish may have been accepted by the broker without the application knowing.

This example focuses on separating error channels and does **not** include future deadlines, outbox persistence, request lifecycle, or backpressure. In production, add deadlines, durable state updates, and bounded retries. Do not run heavy blocking database operations directly inside the callback.

### 4.3. Do Not Use Exception Type as the Sole Retry Criterion

| Scenario | Right Perspective |
| --- | --- |
| `AmqpConnectException` at send time | Broker may be offline; retry with backoff and monitor availability; do not hot-retry. |
| `AmqpAuthenticationException` | Usually misconfigured credentials/settings; fix permissions or configuration before retrying. |
| `AmqpTimeoutException` | Outcome may be unknown; keep message ID and accept that retries may duplicate. |
| Publisher confirm NACK | Broker response for a publish; does not necessarily surface through `catch (AmqpException)`. |
| Return `NO_ROUTE` | Exchange could not route under mandatory condition; not automatically a confirm NACK. |
| Payload conversion error inside producer | Check schema, converter, content type, and data; not a broker error. |

Critical producers should write events to a **transactional outbox** alongside business state changes. There are cases where the database commits and the process dies before `convertAndSend`, leaving no exception for the producer to catch and no chance for publisher confirms to run.

## 5. Listener: How Are Handler Exceptions Wrapped?

When a `@RabbitListener` method throws an exception, the framework typically wraps it in `org.springframework.amqp.rabbit.support.ListenerExecutionFailedException` to add listener context and the failed message.

```mermaid
flowchart TB
    B[Broker delivery] --> M[AMQP Message]
    M --> CV[MessageConverter + method argument resolution]
    CV -->|Success| H[@RabbitListener handler]
    H -->|Throws business error| W[ListenerExecutionFailedException]
    CV -->|Conversion error before handler| W
    W --> E[Container ErrorHandler]
    E --> D{Fatal? / retry / container config}
    D -->|Requeue| R[Broker redelivery]
    D -->|Reject requeue=false| DL[DLX or discard]
    D -->|Recovered / handled validly| ACK[Container may ACK]
```

Example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaymentListener {

    @RabbitListener(queues = "payments.commands.q")
    public void handle(String paymentId) {
        if (paymentId.startsWith("BAD-")) {
            throw new IllegalArgumentException(
                    "Invalid payment ID");
        }

        // In a real app: idempotent processing and DB transaction.
        System.out.println("Payment: " + paymentId);
    }
}
```

An `IllegalArgumentException` from the business method may appear in the container as:

```text
ListenerExecutionFailedException: Listener method could not be invoked / failed
  caused by: IllegalArgumentException: Invalid payment ID
  failedMessage: AMQP Message (metadata and body)
```

This is an **illustrative representation**, not a fixed stack trace format. Error messages and wrapper depth vary by adapter/converter and Spring version.

### 5.1. Reading the Exception Chain to Classify Correctly

| Exception Class | Hint |
| --- | --- |
| `ListenerExecutionFailedException` | Wrapper from listener infrastructure; may carry `failedMessage`. |
| `org.springframework.amqp.support.converter.MessageConversionException` | Spring AMQP converter failed to convert the raw AMQP message. |
| `org.springframework.messaging.converter.MessageConversionException` | Error in Spring Messaging's conversion step while mapping method arguments. |
| `MethodArgumentNotValidException` | Listener parameter validation failed. |
| `MethodArgumentTypeMismatchException` | Argument type does not match the method signature. |
| `IllegalArgumentException` or business exception | Thrown by handler logic; requires business-specific classification rules. |

**The same `MessageConversionException` name exists in different packages.** When investigating, check the fully qualified class name, not just the class suffix in logs.

### 5.2. Failed Messages Aid Diagnosis but Require Security

`ListenerExecutionFailedException` can carry the failed message. That metadata is valuable for tracing:

- Message ID and correlation ID.
- Exchange/routing key and consumer queue (if present).
- Delivery tag and redelivery flag.
- Content type, content encoding, type headers.

Do not dump entire message bodies containing sensitive data into default logs or metrics. Log the event ID, hash, schema version, and error code; keep payloads for inspection inside a DLQ or an appropriately access-controlled store when needed.

### 5.3. The Listener Method May Never Have Been Called

Spring can fail before invoking the method:

1. The broker delivers a message with a malformed body or headers.
2. `MessageConverter` fails to deserialize JSON or encounters an invalid content encoding.
3. The listener adapter cannot construct valid Java arguments.
4. The container catches the exception and the error handler classifies it.

Because the method never ran, a `try/catch` **inside the method** cannot handle this error. That is why a container error handler and a dedicated poison-message strategy are needed.

## 6. `ConditionalRejectingErrorHandler`: Avoiding Infinite Loops on Permanent Errors

A dangerous failure mode is a **poison message**: a message with schema-invalid JSON is redelivered repeatedly and fails deserialization on every attempt.

In Spring AMQP, the default error handler for listener containers is typically `ConditionalRejectingErrorHandler`. When the cause is classified as **fatal**, it throws `AmqpRejectAndDontRequeueException` so the message is rejected with `requeue=false` (or undergoes equivalent container handling) instead of being requeued forever.

Default fatal error types in the 3.x line typically include:

| Error Type | When It Occurs |
| --- | --- |
| Spring AMQP `MessageConversionException` | Reading/converting raw AMQP payload. |
| Spring Messaging `MessageConversionException` | Converting to method arguments. |
| `MethodArgumentNotValidException` | Validation while binding to handler. |
| `MethodArgumentTypeMismatchException` | Argument type incompatible with handler. |
| `NoSuchMethodException` | No matching handler method found. |
| `ClassCastException` | Invalid cast in the relevant invocation path. |

**Do not assume every `RuntimeException` is fatal by default.** An `IllegalStateException` from a temporarily unavailable payment service might be transient, whereas an `IllegalArgumentException` indicating a permanently invalid business code needs explicit classification.

### 6.1. Default Requeue and Fatal Exceptions

In a container using `AcknowledgeMode.AUTO`, a failed listener is normally handled according to `defaultRequeueRejected`. Spring AMQP documentation states this property defaults to `true`, meaning failed messages may be requeued. However, `ConditionalRejectingErrorHandler` can **override that path** for fatal errors and trigger a reject without requeue.

| Scenario | Typical Behavior with Container Using AUTO |
| --- | --- |
| Handler succeeds | Container ACKs. |
| Handler throws a regular error with no special retry/recoverer | Follows `defaultRequeueRejected`; typically requeues by default. |
| Handler throws `AmqpRejectAndDontRequeueException` | Rejects with `requeue=false`, regardless of default requeue. |
| Handler throws `ImmediateRequeueAmqpException` | Requeues immediately, regardless of default requeue (within applicable scope). |
| Fatal conversion error recognized by default `ConditionalRejectingErrorHandler` | Rejects/no requeue to prevent a loop. |
| Handler/recoverer catches the error and **returns normally** | Container may ACK because it sees the error as handled; be intentional about this behavior. |

The final outcome is also influenced by the listener container factory, advice chain, transactions, acknowledge mode, batch/async listeners, and Spring AMQP version. **Do not apply this table as a rigid contract for `AcknowledgeMode.MANUAL`.**

### 6.2. Notes on `x-death` and DLX Cycles

Some systems use TTL + DLX to return failed messages to the main queue after a pause. For a poison message, this can create an infinite **main queue → DLQ → main queue** cycle.

Since Spring AMQP 2.1, `ConditionalRejectingErrorHandler` includes a mechanism to detect certain fatal errors carrying an `x-death` header so it can **log and discard** the message, preventing endless dead-letter cycles. The `discardFatalsWithXDeath` property lets you adjust this behavior in supported versions.

**Operational risk:** If you expect every invalid message to remain in a DLQ for inspection, test the discard/fatal behavior against your retry topology. Do not assume every rejection leaves a message sitting in the DLQ.

### 6.3. Fatal Errors in `MANUAL` Mode Also Matter

In Spring AMQP 2.1.9 and later, the default handler also rejects without requeue for fatal errors even when the acknowledge mode is `MANUAL`, because some errors happen **before the listener is invoked**, leaving the listener code with no chance to ACK/NACK itself. The `rejectManual` property adjusts this in supported versions.

Therefore, when using `MANUAL`, **do not** assume all ACK/NACK decisions stay inside listener method code; conversion errors still require container-layer handling.

## 7. Controlling Requeue with Dedicated Signal Exceptions

Spring AMQP provides two key signal exceptions for listeners:

| Exception | Handler Intent | Expected Container-Layer Result |
| --- | --- | --- |
| `AmqpRejectAndDontRequeueException` | Payload should not be reprocessed immediately on the current path. | Reject/NACK with `requeue=false`; may dead-letter if the queue has a DLX configured. |
| `ImmediateRequeueAmqpException` | Wants the broker to put the message back on the queue for redelivery. | Immediate requeue, even if `defaultRequeueRejected=false`. |

### 7.1. Example: Data Contract Error vs. Transient Error

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceJobListener {

    @RabbitListener(queues = "invoices.commands.q")
    public void process(String invoiceId) {
        if (invoiceId == null || invoiceId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Empty invoiceId: cannot process");
        }

        if ("TEMP-UNAVAILABLE".equals(invoiceId)) {
            // Illustrates API only, not a production retry strategy.
            throw new ImmediateRequeueAmqpException(
                    "Downstream temporarily unavailable");
        }

        System.out.println("Invoice ID: " + invoiceId);
    }
}
```

These two signals express **listener intent**, unlike `AmqpConnectException`, which is an infrastructure error reported by Spring when communicating with the broker.

**Warning:** With the `TEMP-UNAVAILABLE` message in this example, if the downstream service keeps failing and the broker redelivers immediately, one message can be reprocessed continuously, burning CPU, network, and causing overload. In production, use **retries with backoff and max attempts**, or route to a delayed retry queue.

### 7.2. Requeue Is Not Backoff Retry

`ImmediateRequeueAmqpException` lets the broker redeliver the message as soon as a consumer is ready. It does **not** apply exponential backoff and does **not** cap redelivery attempts at the application level.

If the failure is an `HTTP 503` from a downstream service, consider:

1. Bounded in-process retries with backoff and timeouts.
2. If it still fails, a delayed retry topology or policy-driven retry queue.
3. A stopping condition, alerts, and a DLQ for unrecoverable cases.
4. Idempotent consumer design because each attempt may produce side effects before failing.

### 7.3. `ImmediateAcknowledgeAmqpException` Is Not a Cure-All for Errors

Spring AMQP also provides `ImmediateAcknowledgeAmqpException` to emit a special ACK signal in appropriate listener/batch scenarios. Using it to ignore unknown errors can mark a message as processed even though business logic failed.

Use it only when you understand the exact semantics of the running mode/container. If a message cannot be processed and needs investigation, **reject + DLQ** is usually far more transparent than ACKing to drop it.

## 8. Configuring Requeue and Error Handlers on the Listener Container

Default requeue behavior can be configured via Spring Boot:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 10
```

`default-requeue-rejected=false` means errors not recovered by another path will normally trigger rejection **without requeue**, even if they are not classified as fatal. If the queue has no DLX or the DLX cannot route, messages can be discarded—**do not enable this globally without understanding the data-loss risk**.

### 8.1. Creating a Listener Factory with Custom Rules

For example, when a service wants a dedicated factory for an invoice-processing queue:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceListenerErrorConfig {

    @Bean
    SimpleRabbitListenerContainerFactory invoiceListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setDefaultRequeueRejected(false);
        factory.setErrorHandler(new ConditionalRejectingErrorHandler());
        return factory;
    }
}
```

Listener using this factory:

```java
@RabbitListener(
        queues = "invoices.commands.q",
        containerFactory = "invoiceListenerFactory")
public void handleInvoice(String invoiceId) {
    // Process invoice and let exceptions propagate if unfinished.
}
```

The `InvoiceJobListener` and `handleInvoice` examples are **two separate alternatives**; do not register both on the same queue in a lab if you want to observe a single consumer. When creating a custom container factory, other Spring Boot settings such as retry, converters, concurrency, and observation **are not automatically inherited in full**. You can use Boot's `SimpleRabbitListenerContainerFactoryConfigurer` or equivalent setup, then override only what needs to change.

### 8.2. Adding a Fatal Rule for Business Errors

If `BadInvoicePayloadException` is a business error that cannot recover by retrying the same message, you can add it to `FatalExceptionStrategy`:

```java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

final class BadInvoicePayloadException extends RuntimeException {
    BadInvoicePayloadException(String message) {
        super(message);
    }
}

final class InvoiceFatalStrategy
        extends ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof BadInvoicePayloadException
                || super.isUserCauseFatal(cause);
    }
}
```

Replace the factory's error handler configuration:

```java
factory.setErrorHandler(new ConditionalRejectingErrorHandler(
        new InvoiceFatalStrategy()));
```

This is a **replacement line** for `factory.setErrorHandler(new ConditionalRejectingErrorHandler())` in the factory example above, not a second configuration applied simultaneously to one factory. The custom strategy preserves default fatal rules by calling `super.isUserCauseFatal(cause)`.

**Caution:** Classifying a domain exception as fatal does not mean the data should be discarded. Before changing classification, establish the DLX and investigation/replay workflow. For queues with `x-death`, check `discardFatalsWithXDeath` behavior to avoid surprises.

### 8.3. `@RabbitListener(errorHandler=...)` Differs from Container `ErrorHandler`

Spring AMQP supports error handlers at **multiple levels**:

- **Container error handler**: handles errors in the container lifecycle, including pre-method conversion, fatal classification, and reject/requeue signals.
- **`RabbitListenerErrorHandler`** set via the `errorHandler` attribute on `@RabbitListener`: handles exceptions from annotated listeners at the method-adapter layer, able to return a response or rethrow.

Annotation example:

```java
@RabbitListener(
        queues = "invoices.commands.q",
        errorHandler = "invoiceMethodErrorHandler")
public void handle(String invoiceId) {
    // If an exception is thrown, the adapter can invoke this method error handler.
}
```

The name `invoiceMethodErrorHandler` in the example is the **bean name of a `RabbitListenerErrorHandler` that must be defined separately**; adding the string to the annotation without a matching bean is not enough.

**Do not confuse the two handler types:** An error occurring **before the adapter constructs method arguments** may never reach the method handler. For fatal converter errors, the container error handler is the right place to look. When a method-level error handler **returns normally** to "swallow the error," the container may treat processing as successful, which affects ACK. To reject/retry, the handler must throw an appropriate exception and clearly define response/acknowledge semantics.

## 9. Bounded Retries and Recoverers

Beyond direct container handling, Spring AMQP can integrate with **Spring Retry** to retry listener operations before making a final decision.

### 9.1. Stateless and Stateful Retry

| Strategy | Model | Key Considerations |
| --- | --- | --- |
| **Stateless retry** | Retries the operation within the same delivery cycle via an interceptor. | Convenient for short-lived errors; requires bounded attempts/backoff. |
| **Stateful retry** | Retains retry state across deliveries or transaction rollbacks per configuration. | Requires stable message identity; requires understanding transactions/ACK. |
| **Broker-level delayed retry** | Message is dead-lettered or routed to a retry queue and returns after TTL/delay. | Requires valid retry topology, `x-death` tracking, and cycle prevention. |

Stateful retry typically requires stable message identity. If a message lacks a `messageId` or the ID changes across redeliveries, the retry strategy may not behave as expected; check the retry policy and message key generator for your version.

### 9.2. Recovery When Attempts Are Exhausted

Once max attempts are reached, a **recoverer** can decide to:

- Log and treat the message as handled (risks **ACKing even though business logic failed**).
- Throw `AmqpRejectAndDontRequeueException` so the broker rejects without requeue.
- Republish the message to a dedicated error exchange/queue, then handle confirmation of that republish.
- Request requeue via `ImmediateRequeueAmqpException` if that is genuinely the policy.

Illustrative example using a Spring Retry interceptor (verify exact API for your version):

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

var retryInterceptor = RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .backOffOptions(500, 2.0, 5000)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();

// Attach to the listener container factory/adviceChain per application config:
// factory.setAdviceChain(retryInterceptor);
```

This snippet configures up to three attempts, an initial backoff of 500 ms capped at 5 seconds, and a recoverer signaling reject/no requeue. When using Boot, ensure the Spring Retry dependency and corresponding factory wiring are present. Do not stack multiple retry mechanisms simultaneously without analyzing total attempts, as retries can multiply unexpectedly.

**Watch out:** A recoverer that only logs and **returns normally** can cause the container to ACK the message. For critical data, explicitly decide whether the error has been resolved functionally or merely recorded for investigation.

### 9.3. Distinguish Publisher Retry from Consumer Retry

| Error | Where to Retry? |
| --- | --- |
| Producer cannot connect to broker | Publisher retry/outbox dispatcher. |
| Unknown whether broker accepted message | Publisher reconciliation + retry with stable ID; consumer idempotency. |
| Consumer database call times out | Consumer retry with backoff or retry topology. |
| Invalid JSON, cannot deserialize | No hot retry; reject/DLQ, fix schema or data. |
| Missing queue/exchange or mismatched properties | Fix provisioning/migration instead of continuously retrying listener messages. |

**Do not use DLX as a substitute for publisher confirms.** DLX applies after a message has entered a queue and is dead-lettered; a publish returning `NO_ROUTE` from an exchange will not automatically land in a DLQ declared on another queue.

## 10. Combining Exception Handling with a Dead-Letter Exchange

A message can be dead-lettered when the broker handles conditions such as consumer reject/NACK with `requeue=false`, message TTL expiration, queue limits, or queue-type-specific conditions. **A listener exception does not create a DLX on its own**; the broker must have an exchange and binding to route failed messages.

```mermaid
flowchart LR
    P[Producer] -->|payment.request| X[payments.commands.x]
    X --> Q[(payments.commands.q)]
    Q --> L[@RabbitListener]
    L -->|Success| ACK[Consumer ACK]
    L -->|Unrecoverable error| REJ[reject requeue=false]
    REJ --> DLX[payments.dlx]
    DLX -->|payment.failed| DLQ[(payments.dead.q)]
    DLQ --> OPS[Investigation / controlled replay]
```

### 10.1. Example Topology Declaration

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PaymentErrorTopology {
    @Bean
    DirectExchange paymentCommandsExchange() {
        return new DirectExchange("payments.commands.x", true, false);
    }

    @Bean
    DirectExchange paymentDeadLetterExchange() {
        return new DirectExchange("payments.dlx", true, false);
    }

    @Bean
    Queue paymentCommandsQueue() {
        return QueueBuilder.durable("payments.commands.q")
                .withArgument("x-queue-type", "classic")
                .deadLetterExchange("payments.dlx")
                .deadLetterRoutingKey("payment.failed")
                .build();
    }

    @Bean
    Queue paymentDeadQueue() {
        return QueueBuilder.durable("payments.dead.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Binding commandsBinding(
            @Qualifier("paymentCommandsQueue") Queue queue,
            @Qualifier("paymentCommandsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("payment.request");
    }

    @Bean
    Binding deadBinding(
            @Qualifier("paymentDeadQueue") Queue queue,
            @Qualifier("paymentDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("payment.failed");
    }
}
```

This is a **lab-only topology**. For an existing queue declared without DLX arguments, adding them in code and restarting can cause an inequivalent declaration error. In production, TTL/DLX should typically be managed via **RabbitMQ policies** if flexibility is needed. Queue type and structural properties must be chosen at creation time.

To demonstrate reject/no requeue:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaymentValidationListener {

    @RabbitListener(queues = "payments.commands.q")
    public void process(String paymentId) {
        if (!paymentId.startsWith("PAY-")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid payment ID format");
        }
        // Real business logic must be idempotent.
    }
}
```

On an unrecoverable error, the container and broker can route the message to `payments.dead.q` per the declared binding. If the DLX or binding does not exist, a rejected message may reach no DLQ at all—**never assume a DLQ is guaranteed by default**.

### 10.2. Why Dead-Lettering Does Not Mean Data Is Safe

Dead-lettering is **another routing action**. Possible failure modes include:

- The DLX does not exist or the routing key matches no binding.
- The DLQ has not been declared, was deleted, or is full.
- The broker hits resource, permission, or internal errors during dead-lettering.
- Different queue types and dead-letter modes have different guarantees; verify broker semantics for critical workloads.
- Replaying from the DLQ back to the main queue can create cycles, especially for permanently invalid data.

For workflows that must retain failed messages, verify the DLQ, check publish/consumer confirmations if the app republishes, and test the recovery procedure. Do not stake total correctness on a single exception signal.

### 10.3. Do Not Create Infinite Dead-Letter Loops

A configuration missing a stop condition can produce:

```text
main queue --reject--> DLQ
DLQ --TTL expired--> main queue
main queue --conversion fatal--> DLQ
... repeats
```

Cap attempt counts and provide a **parking queue** or manual investigation path for poison messages. The `x-death` header helps inspect broker-recorded dead-letter history; do not rely on arbitrary producer-supplied headers as a source of truth across broker versions. RabbitMQ and Spring may evolve `x-death` semantics across releases.

### 10.4. `RepublishMessageRecoverer` Differs from Broker Dead-Lettering

Spring AMQP also provides `RepublishMessageRecoverer` to have the **application republish** a failed message to an error exchange/queue, usually attaching exception details. This is an **application republish** mechanism, distinct from the broker automatically dead-lettering upon receiving a reject with `requeue=false`.

Comparison:

| How Failed Messages Are Routed | Who Performs It? | Notes |
| --- | --- | --- |
| Broker DLX | RabbitMQ when a message is dead-lettered. | Depends on queue arguments/policy and target binding. |
| `RepublishMessageRecoverer` | Spring application sends a new publish. | Publish can fail; check publisher confirms and header contents. |
| `RepublishMessageRecovererWithConfirms` | Spring application republishes and checks confirms per supported API. | Reduces risk of assuming republish succeeded before broker confirmation; still test returns/NACKs. |
| Writing to a DB error table | Business application. | Useful for investigation, but does not replace queue/ACK transaction boundaries. |

If the recoverer fails to republish, exception handling must preserve retryability/observability; never silently ACK the source message if the failed copy has not reached its destination per business criteria.

## 11. ACK, Transactions, and Idempotency When Exceptions Occur

**Proper exception handling does not equal exactly-once.** If a listener updates the database successfully and the process dies before the broker receives the ACK, RabbitMQ may redeliver the message.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant DB as Business database
    B->>L: Deliver event E-501
    L->>DB: Idempotent insert/update
    DB-->>L: Commit succeeded
    L--xB: ACK does not reach broker
    B->>L: Redelivery E-501 (possible)
    L->>DB: Check whether event was processed
    DB-->>L: E-501 already exists
    L-->>B: ACK without repeating side effects
```

In a critical handler, you should:

1. Include a **stable event/job ID** in the message.
2. Enforce a unique constraint or inbox/deduplication table where duplicate protection is required.
3. Record side effects and the "processed" state in the **same database transaction** where appropriate.
4. Let the listener complete only when business logic truly satisfies success criteria.
5. For transient errors, retry with deadlines and backoff; if unrecoverable, reject/DLQ with diagnostic visibility.

### 11.1. `@Transactional` Does Not Make RabbitMQ and the Database Atomic

Suppose:

```java
@RabbitListener(queues = "payments.commands.q")
@org.springframework.transaction.annotation.Transactional
public void pay(String paymentId) {
    // Write to database and possibly call another service...
}
```

`@Transactional` in this example depends on the configured transaction manager, usually a database transaction manager. It **does not create a distributed two-phase commit** across the DB, RabbitMQ, and downstream services. If the DB commit succeeds and the ACK is lost, redelivery can still occur.

Spring AMQP supports channel transactions and transaction synchronization under specific configurations, yet you should not assume all operations roll back atomically across systems. For publishing alongside DB updates, consider a transactional outbox; on the consumer side, use idempotent processing.

### 11.2. AUTO, MANUAL, and NONE Have Different Semantics

| Acknowledge Mode | Who Decides ACK? | Error-Handling Risks |
| --- | --- | --- |
| `AUTO` in Spring | Listener container ACKs after the method finishes normally per policy. | Exceptions must be classified; retry/requeue/DLQ depends on container config. |
| `MANUAL` | Listener/app code or special infrastructure must ACK/NACK with the exact delivery tag. | Forgetting to ACK leaves messages unacked; ACKing wrong tag can close the channel; fatal conversion errors before the method still need a handler. |
| `NONE` | Broker auto-acks upon delivery per AMQP semantics. | Consumer dying after delivery and before processing loses the chance for redelivery. |

Unless there is a specific reason, **AUTO + explicit error handler/retry configuration** is usually easier to operate for most applications. If MANUAL is required, write tests covering success, conversion errors, business exceptions, retries, and consumer shutdown.

## 12. Designing an Error Classification Strategy

An exception class name is **one signal**, but retry decisions should weigh *error source*, *recoverability*, and *impact of retrying*.

| Error Source | Examples | Recoverable on Retry? | Recommended Action |
| --- | --- | --- | --- |
| Broker connection | `AmqpConnectException`, socket refused | Possibly, once broker/network recovers. | Backoff + circuit breaker; outbox if producer. |
| Authentication/permissions | `AmqpAuthenticationException`, broker `ACCESS_REFUSED` | No without fixing config. | Alert, fix credentials/vhost permissions; no hot loop. |
| Topology/protocol | `NOT_FOUND`, `PRECONDITION_FAILED` | No while names/types remain wrong. | Provision/migrate resources. |
| Conversion/schema | Spring AMQP/Messaging `MessageConversionException` | Usually no for the same payload and converter. | Fatal/reject/DLQ, fix contract, controlled replay. |
| Business validation | Invalid ID format, disallowed values | Usually no if payload is unchanged. | Reject/DLQ, record reason, trace sender. |
| Transient DB/dependency | Timeout, 503, exhausted connection pool | Possibly, after load subsides. | Bounded retry, backoff, idempotency. |
| Broker resource limits | Memory/disk alarm, queue overflow | May require throttling or scaling capacity. | Backpressure, handle NACK/unknown, alert. |
| Missing publisher confirm | Deadline expired, network reset | **Unknown** whether broker received it. | Keep UNKNOWN state, idempotent retry. |
| Listener logic bug | `NullPointerException`, broken invariant | Usually needs a code fix. | Report error, avoid hot retry; define DLQ/replay rules post-fix. |

**Do not recommend** a blanket `catch (Exception ex) { throw new ImmediateRequeueAmqpException(...); }` for all errors. That turns permanent schema errors and code bugs into endless redelivery loops.

### 12.1. Do Not Turn Every `AmqpException` into `IllegalArgumentException`

An application may translate infrastructure errors into domain responses, but it must **preserve the cause chain** and distinguish error categories. For example:

```java
public record PublishFailure(
        String eventId,
        String category,
        boolean retryable) {}
```

An `AmqpAuthenticationException` is not the same as an `AmqpTimeoutException`. Do not return `400 Bad Request` to an HTTP client simply because an AMQP error bubbled up from a service; that is usually an infrastructure issue. Likewise, returning HTTP 5xx immediately is insufficient if the business event must be persisted for later retry.

### 12.2. Do Not Promise a 1-to-1 Exception Subclass for Every Broker Error

A single log entry may span multiple exception wrappers, and a failure may not be detected right on the sending line. During an incident, prioritize concrete evidence:

- AMQP reply code / shutdown signal;
- broker node, vhost, queue/exchange, and binding state;
- exception class and full cause chain;
- publisher confirm/return or consumer ACK/NACK;
- publish/delivery/retry/dead-letter timeline;
- message ID, correlation ID, and business state.

For instance, **`PRECONDITION_FAILED 406`** will not be fixed by retrying 1,000 more times if the application keeps declaring the same queue with conflicting arguments. Fix the migration or align resource ownership first.

## 13. Observability: When Exceptions Are Symptoms of a Failing System

Exceptions pinpoint failures, yet stack traces alone rarely reveal blast radius. Combine signals across three layers: **producer**, **broker**, and **consumer**.

| Metric / Signal | Layer | Question Answered |
| --- | --- | --- |
| `publish_attempt_total` | Producer | How many times did the application attempt to send? |
| `publish_amqp_exception_total` by class | Producer | Which AMQP error classes are spiking? |
| `publisher_confirm_ack/nack` | Producer | How many publishes were confirmed or rejected by the broker? |
| `publisher_return_total` | Producer | How many messages were unroutable per configuration? |
| `publish_unknown_total` | Producer | How many attempts have an unknown broker outcome? |
| `messages_ready` | Broker | Is the backlog waiting for delivery growing? |
| `messages_unacknowledged` | Broker | Are unacknowledged deliveries piling up? |
| `consumer_count` | Broker | Are consumers actually online? |
| `message_redeliveries` | Broker/consumer | Is there a requeue loop or consumer disconnect churn? |
| `listener_conversion_failure_total` | Consumer | How often are poison messages and schema errors occurring? |
| `listener_business_failure_total` | Consumer | Are handler failures trending upward? |
| `dead_letter_total` / DLQ depth | Broker/consumer | Where are failed messages accumulating? |
| `process_latency_p95` | Consumer | Is downstream slowing down toward timeouts? |

Metric names in this table are **suggested metric contract names**. Actual metric names in Spring Boot, Micrometer, and RabbitMQ vary by plugin and version. Map them to your existing dashboards rather than assuming these exact names are emitted by default.

### 13.1. Logging That Separates Original Exception from Handling Outcome

A structured log entry might look like:

```json
{
  "eventId": "evt-501",
  "queue": "payments.commands.q",
  "consumerTag": "payments-worker-1",
  "attempt": 3,
  "exceptionClass": "MessageConversionException",
  "rootCauseClass": "JsonMappingException",
  "classification": "FATAL_PAYLOAD",
  "action": "REJECT_NO_REQUEUE",
  "dlx": "payments.dlx"
}
```

This log captures the **application's decision**; the `dlx` field only states the configured target, **not** proof that the message reached the DLQ. To verify dead-letter delivery, check target queue metrics or inspect the broker directly.

In production, also log trace/correlation IDs, vhost, exchange/routing key, listener ID, broker reply code, and exception chain where appropriate. Never log plaintext message payloads containing secrets or personal data.

### 13.2. Useful Alerts

- `MessageConversionException` spikes after deployment: producer and consumer may have drifted on schema or converter configuration.
- `AmqpConnectException` rises while `consumer_count` drops: check RabbitMQ nodes, DNS, TLS/network, and connection factory health.
- `PRECONDITION_FAILED` appears after a rolling deploy: compare queue type, durability, and arguments between old and new versions.
- `messages_ready` climbs while consumer count = 0: listener may have failed to start, queue lacks read permissions, or the app is offline.
- `messages_unacknowledged` rises alongside processing latency: prefetch/timeout/downstream bottleneck.
- Redeliveries climb while DLQ stays empty: container may be requeueing instead of rejecting, or DLX routing is misconfigured.
- Publisher returns rise while confirm ACKs stay normal: check bindings, routing keys, and alternate exchanges.

## 14. Integration Testing: Verifying Exception Translation and Broker Outcomes

A unit test calling `handle(...)` directly only sees the raw Java exception. It **does not verify** listener adapter conversion, `ListenerExecutionFailedException`, `ConditionalRejectingErrorHandler`, ACK/NACK, DLX routing, or publisher confirms. Maintain integration tests against a real RabbitMQ instance in an isolated vhost.

### 14.1. Test Matrix

| Test | Fault Injected | What to Observe |
| --- | --- | --- |
| T1 — Broker unreachable | Stop test broker before publisher connects. | Exception within `AmqpException` hierarchy, clear cause, no hot retry. |
| T2 — Wrong credentials | Connect to test vhost with bad credentials. | Appropriate authentication/connection error, not classified as bad payload. |
| T3 — Missing exchange | Publish to a non-existent exchange name. | Channel/protocol error; inspect shutdown reason and publish state. |
| T4 — Inequivalent queue arguments | Redeclare same queue name with different `durable` or queue type. | Broker `PRECONDITION_FAILED`; do not delete queue to "fix" the test. |
| T5 — Malformed JSON | Publish raw message with `contentType=application/json` and invalid body. | Conversion fails before listener, default fatal handling, DLQ per config. |
| T6 — Listener business exception | Handler throws `IllegalStateException`. | `ListenerExecutionFailedException` and `defaultRequeueRejected`/retry behavior. |
| T7 — Explicit reject | Handler throws `AmqpRejectAndDontRequeueException`. | No requeue; DLQ receives message if topology is valid. |
| T8 — Explicit requeue | Handler throws `ImmediateRequeueAmqpException` in a bounded lab test. | Delivery returns to queue; hot-loop risk observed. |
| T9 — Bounded retry | Downstream fails twice, then succeeds. | Retries match configured count; ACK occurs only after success. |
| T10 — Retry exhaustion | Downstream keeps failing, recoverer rejects. | Message rejected/dead-lettered or recovered per config. |
| T11 — Consumer crash before ACK | Handler commits DB then drops test connection before ACK. | Message may redeliver; idempotency prevents duplicate side effects. |
| T12 — Publisher return | Publish with `mandatory=true` and an unbound routing key. | Returned message and publisher confirm are distinct signals. |
| T13 — Restart in DLX cycle | Fatal message routed via retry queue and returned. | Observe `x-death` and `discardFatalsWithXDeath` behavior. |
| T14 — MANUAL + conversion error | Send payload unmappable to DTO under MANUAL container. | Does not stay unacked forever; verify `rejectManual` for your version. |

### 14.2. Example Spring Boot Resource Verification Test

Assuming `PaymentErrorTopology` from section 10 is loaded and the test broker is up:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PaymentTopologyTest {
    @Autowired
    AmqpAdmin amqpAdmin;

    @Test
    void deadLetterQueueIsDeclared() {
        assertNotNull(
                amqpAdmin.getQueueProperties("payments.dead.q"));
    }
}
```

This test only verifies that the **target queue exists**. It does not prove DLX/binding correctness or listener reject/no-requeue behavior. To verify end-to-end, publish a failing message to `payments.commands.x` via `RabbitTemplate`, wait for the consumer to process it, and observe the message arriving in `payments.dead.q` with the expected correlation/message ID.

If both a test listener and a test consumer read from the same queue, they can **compete for messages**. In integration tests, avoid unnecessary extra consumers or use isolated test queues for deterministic results.

### 14.3. Example Testing Application-Layer Exception Translation

In a unit test, you can stub an `AmqpException` from `RabbitTemplate` to verify the service **does not swallow errors**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.amqp.AmqpConnectException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

class OrderEventSenderTest {
    @Test
    void sendFailureDoesNotLookSuccessful() {
        RabbitTemplate template = Mockito.mock(RabbitTemplate.class);

        doThrow(new AmqpConnectException(
                new java.net.ConnectException("broker unavailable")))
                .when(template)
                .convertAndSend(
                        Mockito.eq("orders.events.x"),
                        Mockito.eq("order.created"),
                        Mockito.eq("O-1"));

        var sender = new OrderEventSender(template);
        assertThrows(
                IllegalStateException.class,
                () -> sender.send("O-1"));
    }
}
```

This test verifies that the service translates and preserves the error as designed; **it does not test whether the RabbitMQ Java client actually throws `ConnectException` or which Spring subclass it translates into**. To verify real translation, write an integration test against a test broker and inspect the received exception chain.

## 15. Exercises: Building an Operable Error-Handling Pipeline

### Exercise 1 — Inspecting the Exception Hierarchy

Create a Spring Boot project with `spring-boot-starter-amqp`. Write an `OrderEventSender` service sending via `RabbitTemplate`. When the test broker is stopped, catch `AmqpException` and log:

- Outer exception class;
- Root cause class;
- Operation, exchange, routing key, and event ID;
- Next action: retry with backoff or fix configuration.

Do not record `SENT` merely because the method was called or an exception was caught.

### Exercise 2 — Mismatched Queue/Exchange Declaration

In a test vhost, create `lab.errors.q` with `durable=true`. Try redeclaring the same name with `durable=false`. Observe `PRECONDITION_FAILED` in broker/client logs and compare it with `AmqpIOException` or the returned Spring wrapper. Explain why this error should not be retried infinitely.

### Exercise 3 — Conversion Failure Before the Listener Method

Create a `@RabbitListener` accepting a concrete DTO (e.g., `OrderCreated`) with a Jackson JSON converter. Publish an invalid JSON body. Verify the method does not run while the container error handler still records the error. Observe whether the message is rejected with `requeue=false` and whether a valid DLX receives it.

### Exercise 4 — Two Signal Exceptions

In a lab listener, throw `AmqpRejectAndDontRequeueException` for ID `INVALID`, and test `ImmediateRequeueAmqpException` for ID `TEMP`. Observe the difference between reject-without-requeue and immediate requeue. **Cap the test duration/attempts** to avoid an infinite hot loop.

### Exercise 5 — Adding a Custom `FatalExceptionStrategy`

Create `BadInvoicePayloadException` and register `InvoiceFatalStrategy` per section 8.2. Send a message triggering this error and verify reject/DLQ behavior. Send another transient error and confirm it is not misclassified as fatal. Describe the consequences if every exception were marked fatal.

### Exercise 6 — Retry and Recoverer

Simulate a downstream service rejecting twice and succeeding on the third attempt; measure actual execution count. Next, simulate continuous failures and let the recoverer reject. Record: max attempts, backoff, broker outcome, DLQ, and business state—do not check method invocation counts alone.

### Exercise 7 — Handling Duplicates After DB Commit

Have a consumer process event `E-777`, write to the database, and then drop the test connection before ACK. Allow the broker to redeliver and verify that using event ID + a unique constraint ensures the side effect occurs only once. This demonstrates why exception handling and ACKs alone do not provide exactly-once delivery.

### Exercise 8 — Publisher Confirms and Asynchronous Errors

Send a persistent message to a durable queue with publisher confirms and returns enabled. Compare:

1. Publishing to a valid binding, receiving confirm ACK.
2. Publishing with an unmatched routing key, potentially receiving a return while still getting ACK.
3. Disconnecting the broker mid-flight, yielding publish state `UNKNOWN`.

Explain why `catch (AmqpException)` is not enough to know whether the broker received a message.

### Exercise 9 — Preventing DLX Cycles

In a test topology, create a TTL retry queue + DLX pointing back to the main queue. Send a permanently malformed JSON payload and observe `x-death`, the default fatal strategy, and the corresponding discard mechanism. Propose how to route the message to a parking queue instead of creating a loop.

## 16. Review Questions and Design Decisions

1. Why does `AmqpException` extend `RuntimeException` instead of forcing every application method to declare `throws IOException`?
2. At which layer does `RabbitExceptionTranslator` operate, and is it responsible for deciding DLQ routing?
3. How do `AmqpConnectException` and `AmqpAuthenticationException` differ in terms of appropriate response?
4. Why does a `PRECONDITION_FAILED` error require a topology fix or migration rather than retries?
5. What information does `ListenerExecutionFailedException` carry that the original business exception lacks?
6. Why can `MessageConversionException` occur before `@RabbitListener` runs?
7. How does `ConditionalRejectingErrorHandler` handle certain fatal conversion errors differently from ordinary business errors?
8. How do `AmqpRejectAndDontRequeueException` and `ImmediateRequeueAmqpException` differ?
9. If a queue has no DLX, does rejecting with `requeue=false` guarantee the message is retained?
10. Why can setting `defaultRequeueRejected=false` globally cause message loss?
11. How do `@RabbitListener(errorHandler=...)` and container `ErrorHandler` differ?
12. When a Spring Retry recoverer only logs and returns normally, can the container still send an ACK?
13. Why does a publisher confirm timeout not prove the broker never received the message?
14. Why does a consumer still need idempotency even when retries and a DLQ are configured?
15. In `MANUAL` mode, why do converter errors still require a container error handler?
16. What does the `x-death` header help investigate, and why should infinite DLX loops be avoided?
17. What happens if a producer publishes with a wrong routing key yet the broker still confirms ACK?
18. What signals must you observe to distinguish a system that **never received a message** from one that **received it and failed processing**?

## 17. Official Documentation

- [Spring AMQP — Exception Handling (3.2)](https://docs.spring.io/spring-amqp/reference/3.2/amqp/exception-handling.html): how RabbitMQ client errors are translated to `AmqpException` and fatal conversion errors are handled.
- [Spring AMQP — `AmqpException` Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/AmqpException.html): base hierarchy and subclasses.
- [Spring AMQP — `RabbitExceptionTranslator` Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/support/RabbitExceptionTranslator.html): API for translating Rabbit client errors.
- [Spring AMQP — `ConditionalRejectingErrorHandler` Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/ConditionalRejectingErrorHandler.html): mechanism for signaling rejection on fatal errors.
- [Spring AMQP — Resilience: Recovering from Errors](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): retries, recoverers, dead-lettering, and broker failures.
- [Spring AMQP — Handling Listener Exceptions](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/async-annotation-driven/error-handling.html): `RabbitListenerErrorHandler` and method-level errors.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/async-consumer.html): ACK, requeue, and container lifecycle.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): how publish confirmations and delivery acknowledgements differ.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering conditions, DLX, and routing.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection drops, recovery, and publisher/consumer failures.

**Key takeaway:** `AmqpException` is the foundational runtime class for AMQP errors in Spring; **exception translation** turns low-level RabbitMQ client failures into exceptions that are easier to handle at application boundaries, but it **does not automatically retry, ACK, or dead-letter**. On the listener side, `ListenerExecutionFailedException`, `ConditionalRejectingErrorHandler`, and the `AmqpRejectAndDontRequeueException`/`ImmediateRequeueAmqpException` signals help steer failure handling. Classify errors by recoverability, preserve cause chains, use bounded retries and verified DLQs, and maintain publisher confirms, consumer ACKs, idempotency, and observability to avoid losing or duplicating messages.
