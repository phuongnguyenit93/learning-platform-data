# RabbitListenerErrorHandler for Asynchronous Return Values

In Spring AMQP, a method annotated with `@RabbitListener` can return `CompletableFuture<T>` or `Mono<T>`. The processing result and response to the sender can arrive **after the listener method has returned**. Consequently, an exception does not necessarily arise on the thread invoking the listener: it may appear when the `CompletableFuture` completes with an error or when the `Mono` emits an `onError` signal.

`RabbitListenerErrorHandler` helps handle these errors at the **`@RabbitListener`-annotated listener** level: converting an expected error into a structured response for the sender, or rethrowing the exception so the framework applies its reject/requeue/dead-letter mechanism. Starting from **Spring AMQP 3.0.5**, the configured error handler is also invoked when an **asynchronous** result fails; on older versions, you cannot assume this behavior by default.

This lesson belongs to the **Asynchronous Processing** chapter of the **SPRING_AMQP** module. Its scope lies in integrating RabbitMQ via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and delivery acknowledgement, retry, dead-letter, and observability mechanisms to build reliable processing flows.

## 1. The Problem to Solve

Consider an invoice-creation service using the request/reply pattern:

1. Service A uses `RabbitTemplate` to send an invoice creation request to exchange `invoice.rpc` with routing key `invoice.make` and waits for a response.
2. RabbitMQ routes the request to queue `invoice.rpc.requests`.
3. Service B receives it with `@RabbitListener`, running invoice generation asynchronously on an executor.
4. Processing can succeed or fail—for example, an invalid invoice ID or a temporarily unavailable database.
5. Service A needs an appropriate response for business errors, while infrastructure errors may need to be left to the broker for retry/DLQ handling.

Success flow:

```text
RabbitTemplate (request/reply)
        |
        | invoice.rpc / invoice.make
        v
  invoice.rpc.requests
        |
        v
@RabbitListener -> CompletableFuture<String> ----------+
        |                                              |
        | returns Future immediately                   | background processing
        |                                              v
        |                                         future SUCCESS
        |                                              |
        +----------------------------------------------+
                                                       |
                                    send reply to replyTo/correlationId
                                                       |
                                            ACK source delivery
```

Handled failure flow:

```text
@RabbitListener -> Future completes exceptionally
                             |
                             v
                   RabbitListenerErrorHandler
                         /           \
     return valid error result        rethrow exception
                 |                         |
       error reply to caller         container handles failure
       + complete delivery           NACK/requeue or DLX
```

**Two distinct mechanisms:** sending an `ERROR` reply to the requester is an intentional business outcome; throwing the exception to the container signals that the delivery was not processed successfully. The same exception may be classified differently depending on system requirements.

## 2. Version Requirements and Asynchronous Lifecycle

### 2.1. Version Support

| Spring AMQP version | Behavior to know |
|---|---|
| 2.0+ | `@RabbitListener(errorHandler = "...")` supports handling exceptions from listeners, originally mainly on the synchronous path |
| 2.1+ | Capable of returning async types such as `Mono` and `ListenableFuture` in earlier lines |
| 2.4.7+ | Adds `CompletableFuture<?>` for asynchronous replies |
| **3.0.5+** | **`RabbitListenerErrorHandler` is invoked after an asynchronous result fails**; also applies to Kotlin `suspend` listeners |
| 3.1.3+ | Handler API gains a variant accepting `Channel`, making controlled manual ack clearer |
| 3.2+/4.x | Can use the **four-argument** handler signature `(amqpMessage, channel, convertedMessage, exception)` as shown in this lesson's examples |

In older releases such as Spring AMQP 2.4.x, the error handler callback typically has **three arguments** `(amqpMessage, convertedMessage, exception)`. Check your project's dependency version before copying the four-argument example; the same source code signature cannot be used across all versions.

The commonly used types today are `CompletableFuture<?>` and `Mono<?>`. `ListenableFuture` has been removed from modern APIs. Kotlin `suspend` also follows the completion and acknowledgement rules of async listeners when the required coroutine integration dependency is present.

### 2.2. Why Must Acknowledgement Wait for Completion?

With a listener returning a synchronous result and `AcknowledgeMode.AUTO`, the container typically acknowledges the delivery when the handler method finishes normally. With an asynchronous result, however:

```java
@RabbitListener(queues = "invoice.rpc.requests")
public CompletableFuture<String> createInvoice(String invoiceId) {
    return CompletableFuture.supplyAsync(() -> doWork(invoiceId));
}
```

At the moment `createInvoice` returns, `doWork` may **not be finished**. If ACKed immediately at this point, the source message is already acknowledged even though the work may fail later.

Spring AMQP uses an acknowledgement mechanism aligned with asynchronous completion:

- Configure the container with `AcknowledgeMode.MANUAL` to avoid ACKing on the consumer thread before a result exists.
- The framework tracks the future/reactive result; when it finishes, the completion branch ACKs or NACKs based on the outcome and error rules.
- Some Spring AMQP versions auto-switch to `MANUAL` when detecting an asynchronous return type, yet **explicitly declaring it** in the listener container factory helps readers and operators understand the rule.

In this mode, **do not manually call `basicAck` inside the listener while also letting the framework ACK when the future completes**: ACKing twice for the same delivery tag can put the channel into an error state. The handler should likewise avoid manual ACK/NACK duplicating the adapter's behavior.

## 3. RabbitListenerErrorHandler API and Possible Outcomes

`RabbitListenerErrorHandler` is a functional interface in package `org.springframework.amqp.rabbit.listener.api`. In Spring AMQP 3.2+/4.x, the signature means:

```java
Object handleError(
    org.springframework.amqp.core.Message amqpMessage,
    com.rabbitmq.client.Channel channel,
    org.springframework.messaging.Message<?> convertedMessage,
    ListenerExecutionFailedException exception
) throws Exception;
```

| Parameter | Meaning | Usage |
|---|---|---|
| `amqpMessage` | Original AMQP message | Read `messageId`, `correlationId`, `replyTo`, headers, raw body |
| `channel` | RabbitMQ channel | For cases needing controlled manual ACK/NACK |
| `convertedMessage` | Spring Messaging message after conversion | Retrieve payload, business headers; **may be `null` when conversion fails** |
| `exception` | `ListenerExecutionFailedException` | Find root cause; classify returnable errors vs. errors that must be rethrown |

When the handler is invoked, it generally has two options:

1. **`return` a result:** The framework uses the result as the `@RabbitListener` response per `replyTo`/`@SendTo` rules. This is how you send a business error object matching the caller's protocol instead of sending a raw Java exception.
2. **`throw` an exception:** The error continues along the listener/container pipeline. Requeue, reject, and dead-lettering depend on the exception, container configuration, and broker topology.

If the message has no `replyTo` and the listener has no matching fixed reply destination, do not expect the returned result to find a recipient automatically. `RabbitListenerErrorHandler` does not create reply exchanges or queues on its own.

### 3.1. Distinguishing Two Error Handler Layers

| Component | Processing level | What does it usually do? |
|---|---|---|
| `RabbitListenerErrorHandler` | `@RabbitListener` method adapter | Turns method errors into a reply or rethrows; can inspect the raw request and converted data |
| Container `ErrorHandler`, e.g., `ConditionalRejectingErrorHandler` | Listener container | Classifies errors at the consumer level; affects how the container rejects/requeues |
| `RabbitTemplate` callbacks / confirms / returns | Publish side | Tracks message send results and routing; does not handle errors inside listener methods |
| RabbitMQ DLX | Broker, after a message is dead-lettered | Routes failed messages to an exchange/queue if the topology is configured |

A method-level handler does not replace `RabbitTemplate` publisher confirms or broker dead-letter rules. In practice, all four can be used at different stages of a request.

## 4. End-to-End Example Using CompletableFuture

The example uses Spring AMQP **3.2+/4.x**, Java 17+, Spring Boot, and RabbitMQ. Replies are `String` to illustrate async semantics without depending on a specific JSON converter. In a real API, use response DTOs with a consistent schema.

### 4.1. Declaring Exchange, Queue, Binding, and Listener Factory

The application receives requests at `invoice.rpc.requests`. Errors **rethrown** by the handler, if not requeued, can route to `invoice.rpc.dead` via the DLX:

```java
@Configuration
@EnableRabbit
public class InvoiceAmqpConfiguration {

    @Bean
    Declarables invoiceTopology() {
        DirectExchange rpc = new DirectExchange("invoice.rpc");
        DirectExchange dlx = new DirectExchange("invoice.dlx");

        Queue requests = QueueBuilder.durable("invoice.rpc.requests")
                .deadLetterExchange("invoice.dlx")
                .deadLetterRoutingKey("invoice.failed")
                .build();
        Queue dead = QueueBuilder.durable("invoice.rpc.dead").build();

        return new Declarables(
                rpc, dlx, requests, dead,
                BindingBuilder.bind(requests).to(rpc).with("invoice.make"),
                BindingBuilder.bind(dead).to(dlx).with("invoice.failed"));
    }

    @Bean("invoiceExecutor")
    Executor invoiceExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("invoice-worker-");
        executor.initialize();
        return executor;
    }

    @Bean("invoiceAsyncListenerFactory")
    SimpleRabbitListenerContainerFactory invoiceAsyncListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setDefaultRequeueRejected(false);
        factory.setPrefetchCount(8);
        return factory;
    }
}
```

Key types to import:

```java
import java.util.concurrent.Executor;
import org.springframework.amqp.core.*;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
```

**Why choose `defaultRequeueRejected(false)`?** The example intentionally avoids an infinite redelivery loop when an error is thrown to the container. Because the source queue has a DLX, rejected non-requeued deliveries land in `invoice.rpc.dead`. In real systems, bounded retries with backoff are typically added before moving to a DLQ; not every infrastructure error should be dead-lettered immediately.

`prefetchCount=8` merely illustrates bounding unACKed deliveries per consumer. When futures take a long time, many messages can sit in `unacknowledged`; tune prefetch, concurrency, and executor thread counts based on real load.

### 4.2. Creating the RabbitListenerErrorHandler Bean

For input validation errors, the application returns a response like `ERROR:VALIDATION`. For other errors, the handler rethrows the exception for the container to handle. The four-parameter callback is the signature suited for Spring AMQP 3.2+/4.x.

```java
@Configuration
public class InvoiceErrorHandlingConfiguration {

    @Bean("invoiceAsyncErrorHandler")
    RabbitListenerErrorHandler invoiceAsyncErrorHandler() {
        return (raw, channel, converted, failure) -> {
            Throwable cause = unwrap(failure);

            if (cause instanceof IllegalArgumentException) {
                // A business error represented as a valid reply.
                return "ERROR:VALIDATION";
            }

            // Infrastructure/unexpected error: let the container decide NACK.
            throw failure;
        };
    }

    private static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while (current.getCause() != null
                && (current instanceof ListenerExecutionFailedException
                    || current instanceof CompletionException
                    || current instanceof ExecutionException)) {
            current = current.getCause();
        }
        return current;
    }
}
```

Imports for the snippet above:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.amqp.rabbit.support.ListenerExecutionFailedException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
```

The `unwrap` helper handles cases where the actual exception is wrapped in `CompletionException` (from `CompletableFuture`), `ExecutionException`, or `ListenerExecutionFailedException`. Do not classify errors by matching literal `exception.getMessage()` strings, as error messages can change and may contain sensitive data.

`raw` can still be used to fetch `correlationId` or `messageId` for tracking; `converted` may be `null` if the failure happened during message conversion. The example does not access these values because the fixed reply does not need them.

### 4.3. Listener Returning CompletableFuture

```java
@Component
public class InvoiceAsyncListener {

    private final Executor executor;

    public InvoiceAsyncListener(@Qualifier("invoiceExecutor")
                                Executor executor) {
        this.executor = executor;
    }

    @RabbitListener(
            queues = "invoice.rpc.requests",
            containerFactory = "invoiceAsyncListenerFactory",
            errorHandler = "invoiceAsyncErrorHandler")
    public CompletableFuture<String> makeInvoice(String invoiceId) {
        try {
            return CompletableFuture.supplyAsync(() -> {
                if ("INVALID".equals(invoiceId)) {
                    throw new IllegalArgumentException("Invalid invoice ID");
                }
                if ("DB_DOWN".equals(invoiceId)) {
                    throw new IllegalStateException("Database is not ready");
                }
                // Replace with real business logic.
                return "OK:" + invoiceId;
            }, executor);
        } catch (RuntimeException cannotSchedule) {
            // Example: executor cannot accept more tasks. Still return a failed Future.
            return CompletableFuture.failedFuture(cannotSchedule);
        }
    }
}
```

Key imports:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
```

When `makeInvoice` returns `CompletableFuture`, invoice creation may not yet be complete. In Spring AMQP 3.0.5+, when the future completes exceptionally, the framework can invoke the `invoiceAsyncErrorHandler` bean specified via `errorHandler`.

**Common pitfall:** `CompletableFuture.supplyAsync(...)` can also throw an exception **right at scheduling time** if the executor rejects the task. The `try/catch` block in the example turns this case into `failedFuture`; as a result, every branch returns an asynchronous outcome that the framework can track.

### 4.4. Request Sender Using RabbitTemplate

`RabbitTemplate.convertSendAndReceive` sends a request and waits for a reply via the request/reply mechanism. For simplicity, the caller uses strings and the default converter:

```java
@Component
public class InvoiceClient {

    private final RabbitTemplate rabbitTemplate;

    public InvoiceClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String request(String invoiceId) {
        Object reply = rabbitTemplate.convertSendAndReceive(
                "invoice.rpc",
                "invoice.make",
                invoiceId);
        if (reply == null) {
            throw new IllegalStateException("No reply received before timeout");
        }
        return (String) reply;
    }
}
```

Related imports:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
```

With `convertSendAndReceive`, Spring AMQP manages request/reply properties such as `replyTo` and correlation to match responses with requests. In practice, the caller should configure `replyTimeout` to fit processing time limits. A timeout **does not guarantee** that the background task or the delivery at the consumer has been cancelled.

If you want the caller to be asynchronous as well, consider `AsyncRabbitTemplate` or the request/reply API matching your version. That is asynchronicity on the **caller side**, separate from `@RabbitListener` returning `CompletableFuture` on the consumer side.

## 5. Comparing Outcomes of Three Sample Requests

Assuming the topology and configuration above are declared successfully, the client calls:

| Request | Listener Future | Error handler | Possible reply received | Source delivery handling |
|---|---|---|---|---|
| `INV-100` | Completes normally | Not invoked | `OK:INV-100` | Framework ACKs after completion |
| `INVALID` | Completes with `IllegalArgumentException` | Returns `ERROR:VALIDATION` | `ERROR:VALIDATION` | Error turned into reply; delivery completed |
| `DB_DOWN` | Completes with `IllegalStateException` | Rethrows | No successful reply; caller may time out | Container handles error; with `defaultRequeueRejected=false` and valid DLX, message is dead-lettered |

The table describes **expected behavior** when exchanges, bindings, listener adapter, reply path, and acknowledgements operate normally. Broker disconnection, reply send failures, closed channels, or additional handling policies can alter observed results.

In the `INVALID` scenario, the error handler returning an error string does not mean invoice generation succeeded; it means the system has **decided and finished replying** to an expected business error. If the workflow requires auditing or compensation, the application must execute those per its own requirements.

## 6. Subtle Bugs in Asynchronous Processing

### 6.1. Exception Occurs After the Listener Method Returns

```java
public CompletableFuture<String> handle(String value) {
    return CompletableFuture.supplyAsync(() -> {
        throw new IllegalArgumentException("late failure");
    }, executor);
}
```

The error arises on the executor thread. A `try/catch` wrapping the listener call in another layer cannot catch this error, because when the call finishes, the task has not finished running. `CompletableFuture` holds the failed state; the framework registers completion handling and invokes `RabbitListenerErrorHandler` accordingly on supported versions.

### 6.2. Error Before Creating the Future

```java
public CompletableFuture<String> handle(String value) {
    validateBeforeFuture(value); // may throw immediately!
    return remoteCallAsync(value);
}
```

If `validateBeforeFuture` throws an exception, the method has not returned a Future. Spring AMQP documentation warns to be careful with errors preventing the async object from being created, because acknowledgement may not follow the expected completion branch. The safe approach is to return an explicitly failed Future:

```java
public CompletableFuture<String> handle(String value) {
    try {
        validateBeforeFuture(value);
        return remoteCallAsync(value);
    } catch (RuntimeException ex) {
        return CompletableFuture.failedFuture(ex);
    }
}
```

### 6.3. Handler Returns `null` or Calls ACK/NACK Manually

`null` is not a clear error response for RPC, especially when the sender awaits a reply. Furthermore, Spring AMQP versions have default behavior that ACKs the message when an error handler returns `null` in manual mode; starting in Spring AMQP 3.2.11, `setAcknowledgeOnError(false)` is available on the adapter to avoid auto-ACK if you want the handler to reject manually. Do not mix manual ACK/NACK in the callback with automatic ACK/NACK of the async branch without verifying the running API and version.

In this lesson, the handler either returns a **non-null error value** or rethrows the exception; delivery acknowledgement is managed by the framework.

### 6.4. Turning Every Error into an `ERROR` Reply

If the handler returns an error JSON/string even for database outages, the message may be **ACKed** and never enter the DLQ for retry, even though the business work did not complete. Define a clear contract:

- **Replyable validation/business failures:** return structured error codes, such as `VALIDATION_FAILED` or `NOT_FOUND`.
- **Retryable infrastructure errors:** rethrow, organize bounded retries with backoff; after exhausting retries, dead-letter or park.
- **Unknown errors:** prioritize controlled observability and recovery; do not send raw stack trace details to the caller.

The handler must not swallow exceptions just so every request always gets a response string if doing so sacrifices message recoverability.

### 6.5. Reply Strings and JSON

The example uses `String` to minimize configuration. When moving to DTOs:

```java
public record InvoiceReply(
        String requestId,
        String status,
        String errorCode,
        String detail) {}
```

Configure compatible converters on both listener and caller (e.g., a JSON converter matching your Spring AMQP line), and align schema, content type, and handling of missing fields. Do not rely on Java exceptions auto-serializing to JSON; `returnExceptions=true` uses `RemoteInvocationResult`, which is mainly suited for Java serialization with `SimpleMessageConverter` rather than a safe, stable JSON error contract.

### 6.6. No Reply Recipient

If a message arrives at `@RabbitListener` without `replyTo` and without a valid `@SendTo`, the object returned by the handler is not guaranteed to be delivered to any requester. For fire-and-forget flows, consider using an error handler only for classification/logging and letting retry/DLQ decide reprocessing, instead of trying to produce an RPC reply.

## 7. Ack, Nack, Retry, and Dead-Letter: Decision Rules

Asynchronous outcomes carry clear implications for acknowledging the incoming message:

| Processing state | Typical action | What to verify |
|---|---|---|
| Future completes successfully | Framework ACKs | Did business work actually complete before Future success? |
| Future fails, handler produces business reply | Error reply sent and delivery treated as resolved | Are business errors separated from infrastructure failures? |
| Future fails, handler rethrows | Container NACKs/rejects per exception and config | `defaultRequeueRejected`, special exceptions, retry interceptor |
| Consumer rejects with `requeue=false` | Broker may dead-letter | Source queue must declare proper DLX and binding |
| Consumer requeues | Message may be redelivered | Retry cap, backoff, idempotency |
| Caller times out waiting for reply | Caller reports timeout | Do not infer that the source message was NACKed or the background task stopped |

Several exceptions recognized by Spring AMQP carry requeue-control semantics:

- `AmqpRejectAndDontRequeueException`: requests no requeue even when default configuration allows it.
- `ImmediateRequeueAmqpException`: requests immediate requeue even when default configuration disables requeue.
- `defaultRequeueRejected`: default container setting during error handling.

By default, `defaultRequeueRejected` is typically `true`; continuous requeuing can make a queue hot. For bounded retries, separate retry counts and delay strategy from error-reply logic. If using a DLX, observe `x-death` without treating it as the execution count of every internal application step.

**There is no automatic single transaction spanning** database updates, sending a reply, and ACKing the source message. A reply sent while the ACK fails can cause the request to be reprocessed. Attach a business ID and design an idempotent consumer; for critical operations, consider a transactional outbox and result recording rules.

## 8. Observing and Testing Asynchronous Branches

### 8.1. Minimal Testing Checklist

| Test case | Trigger | Outcome to verify |
|---|---|---|
| Success | Send `INV-100` | Reply `OK:INV-100`, error handler not invoked, delivery ACKed |
| Late business error | Send `INVALID` | Future fails, error handler invoked after completion, reply `ERROR:VALIDATION` |
| Late infrastructure error | Send `DB_DOWN` | Handler rethrows, no success reply, request goes to DLQ when DLX is configured |
| Executor overloaded | Fill task queue or use rejecting executor | Listener still returns failed Future; container does not hang on scheduling exception |
| Reply timeout | Use task slower than `replyTimeout` | Caller times out, while consumer can still finish and ACK afterward |
| Converter error | Send payload incompatible with expected DTO | Distinguish conversion error; `convertedMessage` in handler may be `null` |
| Broker interruption | Drop connection while task is running | Observe ACK/NACK, redelivery, duplicates, and when reply is actually sent |

You do not need integration tests for every illustrative configuration class; the cases to prioritize in real applications are **broker-backed** verifications, since they involve queues, reply routing, ACK/NACK, and DLQs.

### 8.2. Metrics to Measure

- Total listener starts and completions; duration from delivery to Future success/failure.
- `RabbitListenerErrorHandler` invocation counts, broken down by business `errorCode` or exception type.
- Source queue depth, `messages_ready`, `messages_unacknowledged`, retry/DLQ queues, and redelivery counts.
- Request `messageId`, `correlationId`, and business ID in both caller and consumer logs; avoid logging raw payloads or stack traces containing sensitive information.
- Executor active threads, queue capacity, rejected tasks, and caller timeout rate.

When `unacknowledged` grows, background processing may be slow, the executor may be congested, or channels may be failing. Do not blindly increase prefetch or thread pools without measuring actual throughput and load on dependent services.

## 9. Self-Check Questions

1. **Future returns normally but later completes exceptionally:** which thread does the error occur on, and why is a regular synchronous `try/catch` insufficient?
2. **Spring AMQP 3.0.4:** can you assume by default that `RabbitListenerErrorHandler` runs when a `CompletableFuture` fails? Which version changed this?
3. **Handler returns `ERROR:VALIDATION`:** why does the caller receive a business error while the source delivery can still be ACKed?
4. **Handler rethrows `IllegalStateException` with `defaultRequeueRejected=false`:** what happens if the source queue has no DLX configured?
5. **Caller `replyTimeout`:** does timing out mean the task was cancelled or the message went to the DLQ?
6. **Handler calls `basicReject` itself while the framework still ACKs the same delivery tag:** what consequence can happen on the channel?

Short answers: (1) on Future completion / executor thread; (2) no, invoking the handler for async failures starts from 3.0.5; (3) the handler turned the error into a valid reply; (4) the message may be dropped without entering a dead-letter queue; (5) no; (6) duplicate acknowledgement, which can cause a channel error.

## 10. Takeaways for System Design

`RabbitListenerErrorHandler` is an extension point for turning **listener exceptions** into an intentional reply. Starting from Spring AMQP **3.0.5**, it can participate in handling errors occurring **after** a `@RabbitListener` method returns `CompletableFuture`/`Mono`, making it very useful for asynchronous RPC. It does not by itself replace acknowledgements, retries, dead-lettering, or publisher confirms.

A reliable design aligns three decisions: **which errors become replies**, **which errors must be rethrown for reprocessing**, and **when the incoming delivery is ACKed/NACKed**. Configure the ack mode for asynchronous completion, bound retries, monitor unacknowledged queues, and ensure idempotency when the same request is redelivered.

### References

- [Spring AMQP — Asynchronous `@RabbitListener` Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async return types, Future completion, ACK/NACK, and changes since 3.0.5.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): `RabbitListenerErrorHandler`, `returnExceptions`, handler replies, and message conversion errors.
- [RabbitListenerErrorHandler API (Spring AMQP 3.2.x)](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/api/RabbitListenerErrorHandler.html): callback signature with `Channel`.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): reject/requeue, recovery, listener containers, and DLX.
