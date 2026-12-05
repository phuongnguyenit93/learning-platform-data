# `@RabbitListener` Returning `CompletableFuture` or `Mono` in Spring AMQP

In an application using RabbitMQ, `@RabbitListener` is often written as a synchronous method: a message arrives in a queue, Spring invokes the method, and once processing finishes, the method returns. This approach is easy to understand, though it is not always suitable when processing must wait for a database query, call an HTTP API, or coordinate with a task running on another thread.

Spring AMQP supports **listeners with asynchronous return types**, commonly Java's `CompletableFuture<T>` and Project Reactor's `Mono<T>`. Instead of requiring the result immediately when the method finishes, the listener returns an object representing a result that will be available in the future. Spring AMQP tracks the completion time to send a reply (if any) and decides message acknowledgement according to the async listener support mechanism.

This lesson belongs to the **Asynchronous Processing** chapter of **SPRING_AMQP**. The focus is on building reliable RabbitMQ consumers: understanding when work actually runs on another thread, how to send replies, when to ack/nack, and how to coordinate retries, dead-lettering, and system observability.

## 1. Why Do We Need Asynchronous Return Types?

Consider an Inventory service receiving requests to check stock availability. A synchronous listener can be written as:

```java
@RabbitListener(queues = "stock.requests.sync")
public String check(String productId) {
    return stockService.check(productId); // May wait on I/O
}
```

The consumer thread has to wait for `stockService.check()` to finish before leaving the method. If the operation is slow, the capacity to receive and process other messages is constrained by the number of consumer threads.

With an asynchronous return type:

```java
@RabbitListener(queues = "stock.requests.future")
public CompletableFuture<String> checkAsync(String productId) {
    return CompletableFuture.supplyAsync(
            () -> stockService.check(productId),
            stockExecutor
    );
}
```

The listener creates and returns a `CompletableFuture` early; the `check()` work runs on an executor. Spring AMQP keeps message processing in a pending state until the future completes. **Returning a future does not mean the broker has received an ack**, nor does it mean the business operation has succeeded.

### Distinguishing Three Concepts

| Concept | Meaning |
|---|---|
| RabbitMQ delivers messages asynchronously | The producer sends a message and the consumer processes it via a queue, possibly at a different time. |
| `@RabbitListener` returns `CompletableFuture`/`Mono` | The method returns an incomplete result; the framework tracks completion. |
| Client sends request–reply using `RabbitTemplate.convertSendAndReceive()` | **The caller still waits for the reply** and can time out, even when the receiving listener uses a future/Mono. |

If the goal is for the producer to send an event without needing a response, request–reply is not necessary. A listener can process messages without returning a reply while still ensuring proper processing and delivery acknowledgement.

## 2. Lifecycle of a Listener Returning an Async Result

```mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant A as Executor or Reactive Publisher
    P->>B: Request with replyTo
    B->>L: Deliver request
    L->>A: Create Future / Mono task
    L-->>B: Method returns async object
    Note over B,L: Message still awaits processing result
    A-->>L: Succeed or fail
    alt Success
        L->>B: Send reply (if reply address exists)
        L->>B: Acknowledge message via async mechanism
        B-->>P: Corresponding reply
    else Failure
        L->>B: Nack/reject per error policy
        Note over B: May requeue or dead-letter
    end
```

The diagram shows **logical relationships**, not a guarantee of the exact ordering of packets or callbacks across all Spring AMQP versions and configurations. What to remember is that a message's lifecycle **does not end just because the listener method has returned**.

When a listener receives a request with a `replyTo` property, Spring can send the completed result to the reply destination. If there is no recipient for the response, message processing can still complete, though you should avoid designing a listener that returns a result without a clear reply contract. `@SendTo` can be used if the application explicitly defines a fixed response destination.

### Acknowledge mode

Acknowledging a message with `basicAck` tells the broker that the message can be removed from the unacknowledged state. For a listener with an async result, **you must not ack right when the method returns the future/Mono**, because the actual work may fail later.

Spring AMQP uses a post-completion acknowledgement mechanism for supported async return types; newer versions may automatically set an appropriate acknowledge mode. When consistent and easily controlled configuration is needed, you can set `AcknowledgeMode.MANUAL` on the listener container factory (shown in a later section). In this async return usage, **the framework manages ack/nack based on completion**; avoid calling `channel.basicAck()` manually on top of it.

## 3. End-to-End Example: Two Queues, Two Return Types

The example below uses Spring Boot and RabbitMQ. Two queues both receive requests to check an item code, while one listener returns `CompletableFuture<String>` and the other returns `Mono<String>`. Both use the same simple lookup service to compare how they execute.

### 3.1. Dependencies

In a Spring Boot project with Gradle and compatible dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'io.projectreactor:reactor-core'
}
```

`reactor-core` provides `Mono` and `Schedulers`. It is not mandatory to add Spring WebFlux just to use `Mono` in an AMQP listener. Choose a Spring AMQP version that supports asynchronous listener returns; when upgrading, check the documentation for your deployed version, especially regarding ack behavior and error handling.

Example connection to a locally running broker:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

The `guest/guest` account is only for local development under RabbitMQ's default configuration. Production environments require separately managed credentials and connections.

### 3.2. Exchange, Queue, Binding, Executor, and Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableRabbit
public class StockAsyncAmqpConfig {

    public static final String EXCHANGE = "demo.stock.rpc";
    public static final String FUTURE_QUEUE = "demo.stock.future.requests";
    public static final String MONO_QUEUE = "demo.stock.mono.requests";
    public static final String FUTURE_KEY = "stock.future";
    public static final String MONO_KEY = "stock.mono";

    @Bean
    public DirectExchange stockExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public Queue futureQueue() {
        return QueueBuilder.durable(FUTURE_QUEUE).build();
    }

    @Bean
    public Queue monoQueue() {
        return QueueBuilder.durable(MONO_QUEUE).build();
    }

    @Bean
    public Binding futureBinding(
            @Qualifier("futureQueue") Queue queue,
            DirectExchange stockExchange) {
        return BindingBuilder.bind(queue).to(stockExchange).with(FUTURE_KEY);
    }

    @Bean
    public Binding monoBinding(
            @Qualifier("monoQueue") Queue queue,
            DirectExchange stockExchange) {
        return BindingBuilder.bind(queue).to(stockExchange).with(MONO_KEY);
    }

    @Bean
    public ThreadPoolTaskExecutor stockExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(64);
        executor.setThreadNamePrefix("stock-async-");
        return executor;
    }

    @Bean
    public SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        return factory;
    }
}
```

**Role of the configuration:**

- `DirectExchange` routes by exact routing key. `futureQueue` receives `stock.future`; `monoQueue` receives `stock.mono`.
- `ThreadPoolTaskExecutor` is a pool with bounded threads and queue, dedicated to blocking tasks in the `CompletableFuture` example.
- `MANUAL` ensures the container does not auto-ack immediately when the listener method returns. For async return types supported by Spring AMQP, the framework's completion callback handles acknowledgement accordingly.
- `prefetchCount(8)` limits the number of unacked messages pushed by the broker to each consumer; tune it according to processing time, executor capacity, and number of consumers.

When an application already has a customized `rabbitListenerContainerFactory` bean, integrate the settings into the existing factory rather than declaring another bean with a duplicate name.

### 3.3. Shared Business Service

This is an in-memory version so the example can run without a database. In a real application, the method might call a repository, an HTTP client, or an inventory system:

```java
import org.springframework.stereotype.Service;

@Service
public class StockLookupService {

    public String lookup(String productId) {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        return "SKU-001".equals(productId) ? "AVAILABLE" : "OUT_OF_STOCK";
    }
}
```

### 3.4. Listener Returning `CompletableFuture<String>`

```java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.stereotype.Component;

@Component
public class StockFutureListener {

    private final StockLookupService stockLookupService;
    private final ThreadPoolTaskExecutor stockExecutor;

    public StockFutureListener(
            StockLookupService stockLookupService,
            @Qualifier("stockExecutor") ThreadPoolTaskExecutor stockExecutor) {
        this.stockLookupService = stockLookupService;
        this.stockExecutor = stockExecutor;
    }

    @RabbitListener(queues = StockAsyncAmqpConfig.FUTURE_QUEUE)
    public CompletableFuture<String> check(String productId) {
        return CompletableFuture.supplyAsync(
                () -> stockLookupService.lookup(productId),
                stockExecutor
        );
    }
}
```

Execution steps:

1. The container receives the message and invokes `check()` on the consumer thread.
2. `supplyAsync()` submits the work to `stockExecutor` and returns `CompletableFuture<String>`.
3. A thread from the executor calls `stockLookupService.lookup()` and completes the future with a String, or completes exceptionally if an exception occurs.
4. Spring AMQP observes completion, sends the reply to `replyTo` when appropriate, and acknowledges/rejects the message according to the processing result.

**Avoid calling `CompletableFuture.supplyAsync(...)` without the executor argument** unless you have intentionally chosen `ForkJoinPool.commonPool` and understand its impact on shared resources. Pools used for blocking I/O should be bounded, monitored, and have an overload policy.

A method returning `CompletableFuture.completedFuture(value)` still has an async contract, yet is in fact already completed; that **does not make work done before returning asynchronous**. Similarly, writing `CompletableFuture.completedFuture(stockLookupService.lookup(productId))` still runs `lookup()` directly on the consumer thread.

### 3.5. Listener Returning `Mono<String>`

`Mono<T>` is a Reactor `Publisher` that emits at most **one** value upon completion. When you need to call a blocking API while presenting the result as a `Mono`, you can use:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Component
public class StockMonoListener {

    private final StockLookupService stockLookupService;

    public StockMonoListener(StockLookupService stockLookupService) {
        this.stockLookupService = stockLookupService;
    }

    @RabbitListener(queues = StockAsyncAmqpConfig.MONO_QUEUE)
    public Mono<String> check(String productId) {
        return Mono.fromCallable(() -> stockLookupService.lookup(productId))
                .subscribeOn(Schedulers.boundedElastic());
    }
}
```

`Mono.fromCallable()` **does not run** `lookup()` when the publisher is created. Spring AMQP subscribes to receive the completion signal of the returned `Mono`; upon subscription, `subscribeOn(Schedulers.boundedElastic())` shifts the blocking call to a scheduler better suited for blocking I/O.

If the service already has a truly reactive API, return that publisher directly:

```java
// stockReactiveService.findAvailability(productId) is Mono<Boolean>
@RabbitListener(queues = "stock.requests.reactive")
public Mono<String> checkReactive(String productId) {
    return stockReactiveService.findAvailability(productId)
            .map(available -> available ? "AVAILABLE" : "OUT_OF_STOCK");
}
```

The `checkReactive` snippet illustrates how to compose publishers; it assumes you have declared the corresponding queue and `stockReactiveService`. With a truly non-blocking data source, there is no need to move the entire pipeline onto `boundedElastic`. Conversely, `Mono.just(stockLookupService.lookup(productId))` **calls lookup immediately** on the consumer thread and does not solve the blocking problem.

Do not manually call `subscribe()` or `block()` inside a listener and then return a different `Mono`: doing so can detach the task's lifecycle from Spring AMQP's ack/reply mechanism, making errors hard to track or stalling threads.

## 4. How Does the Request Sender Receive the Result?

For this example, both the request payload and the reply are Strings, so the default `SimpleMessageConverter` suffices. The client can use `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class StockRpcCaller {

    private final RabbitTemplate rabbitTemplate;

    public StockRpcCaller(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String checkViaFuture(String productId) {
        return request(StockAsyncAmqpConfig.FUTURE_KEY, productId);
    }

    public String checkViaMono(String productId) {
        return request(StockAsyncAmqpConfig.MONO_KEY, productId);
    }

    private String request(String routingKey, String productId) {
        Object reply = rabbitTemplate.convertSendAndReceive(
                StockAsyncAmqpConfig.EXCHANGE,
                routingKey,
                productId
        );
        if (reply == null) {
            throw new IllegalStateException("Timed out waiting for reply from Inventory");
        }
        if (!(reply instanceof String)) {
            throw new IllegalStateException("Unexpected reply type");
        }
        return (String) reply;
    }
}
```

When calling `checkViaFuture("SKU-001")` or `checkViaMono("SKU-001")`, the expected result is `"AVAILABLE"`. For other codes, the result is `"OUT_OF_STOCK"`.

In this RPC flow, `RabbitTemplate` automatically manages reply routing information, typically including `replyTo` and correlation to match responses. **The client above is still synchronous**, because `convertSendAndReceive()` waits for the reply or times out. If the caller itself also needs a non-blocking API, consider `AsyncRabbitTemplate` or a design that sends a command and receives results via events/callbacks.

The examples use String to focus on async returns. When using DTOs, you need to align the `MessageConverter` (for example JSON), type mappings, payload versions, and error contracts across both producer and consumer.

## 5. How Do `CompletableFuture` and `Mono` Differ?

| Criterion | `CompletableFuture<T>` | `Mono<T>` |
|---|---|---|
| Ecosystem | Java `java.util.concurrent` | Project Reactor |
| When work starts | Depends on how the future is created; `supplyAsync` usually submits work immediately | Pipelines are usually **lazy**, starting when subscribed |
| Result representation | Succeeds with a value, completes exceptionally, or is cancelled | Emits 0 or 1 value, completes with an error, or completes empty |
| Running blocking I/O | Use a dedicated executor and manage thread bounds | Use `fromCallable` + `boundedElastic` if a blocking API must be called |
| Error-handling API | `handle`, `exceptionally`, `whenComplete` | `onErrorResume`, `onErrorMap`, `doOnError` |
| Well suited for | Java services using Future/Executor, async libraries returning `CompletionStage` | Systems using Reactor/WebFlux or services returning reactive publishers |

**Do not treat `Mono` as a thread.** It describes a stream of result signals; which thread the processing runs on depends on the publisher source and scheduler configuration. Likewise, the `CompletableFuture` type itself does not guarantee that business code has been offloaded from the consumer thread.

If a reactive API returns `Mono.empty()` or a future completes with `null`, verify the reply contract: a caller waiting for a value might not receive a useful response payload. For RPCs that require an explicit status, design a non-empty response containing a result code.

## 6. Ack/Nack, Retry, and Dead-Letter: The Most Critical Part of Async Listeners

### 6.1. Success and Failure After the Method Returns

Suppose a listener returns a future after 1 ms, while the inventory lookup task finishes after 2 seconds:

- Only when the future completes successfully does the framework process the success outcome accordingly: it can send the reply and ack the message.
- If the future completes with an exception, failure handling must follow the container/broker's nack/reject, requeue, or dead-letter policy.
- If an error occurs **before the future or Mono is created**, the method throws a synchronous exception; that error goes through the listener container's normal error-handling mechanism. Do not assume all errors always come from the completion callback.

`MANUAL` in the example configuration is meant to keep the ack tied to when processing finishes. Do not write:

```java
@RabbitListener(queues = "stock.requests.unsafe")
public CompletableFuture<String> unsafe(String productId,
        com.rabbitmq.client.Channel channel,
        @org.springframework.messaging.handler.annotation.Header(
                org.springframework.amqp.support.AmqpHeaders.DELIVERY_TAG) long tag)
        throws java.io.IOException {
    channel.basicAck(tag, false); // Wrong: the task has not finished running
    return CompletableFuture.supplyAsync(() -> stockService.check(productId));
}
```

This is an **anti-pattern**, not code to deploy. Acking too early can forfeit the broker's ability to redeliver the message if the task fails later, and manually acking when the framework also manages async completion can cause duplicate acknowledgements.

### 6.2. Do Not Turn Every Error into a Successful Reply

For example:

```java
return CompletableFuture.supplyAsync(() -> stockLookupService.lookup(productId),
                                     stockExecutor)
        .exceptionally(ex -> "OUT_OF_STOCK");
```

This snippet **swallows all exceptions**, including network failures, DB timeouts, or bugs, and turns them into a normal reply. Spring AMQP will treat the future as having completed successfully; the business logic might mistakenly think the item is genuinely out of stock.

If you want to return an expected business error, use a dedicated response contract, such as:

```json
{
  "requestId": "stock-req-203",
  "success": false,
  "errorCode": "PRODUCT_NOT_FOUND",
  "message": "Product ID not found"
}
```

Transient system errors should be classified and handled according to an appropriate retry/dead-letter policy. Similarly, `Mono.onErrorResume()` should only convert an error into a value when that is an intentionally defined business behavior.

### 6.3. Retries, Requeue, and DLQ Must Be Bounded

If a message fails during async execution, the broker or listener container can apply a requeue policy depending on the exception type and configuration. A message that gets requeued repeatedly can create an error loop.

Design these together:

1. **Bounded retries:** retry transient errors using backoff to avoid piling load onto downstream services.
2. **Dead-letter exchange/queue:** route messages that cannot be processed after retries to a place where they can be observed and investigated; configure the appropriate DLX/binding/dead-letter conditions.
3. **Idempotency:** use a stable business request ID so reprocessing the same message does not duplicate side effects.
4. **Client timeout:** `RabbitTemplate.replyTimeout` may expire before the listener finishes retrying; a timeout does not prove that the business operation did not complete.

There is no automatic distributed transaction spanning database operations, work inside a future, and RabbitMQ acks. For critical data-mutation tasks, account for transaction boundaries and duplicate-processing safeguards.

## 7. Resource Limits, Backpressure, and Observability

Returning an async result from a listener lets the consumer thread exit the method early, yet **it does not create infinite processing capacity**. Delivered messages still occupy unacked slots until completion.

A simple estimation model:

```text
Max in-flight messages granted by the broker
≈ number of consumers × prefetch per consumer

Example: 3 consumers × prefetch 8 = max ~24 unacked messages
```

That is only the limit of unacked delivered messages per prefetch, not a guarantee that all 24 operations run concurrently. Actual capacity also depends on thread pools, connection pools, downstream services, and scheduler limits.

You should monitor:

- **Queue depth / unacked:** how many messages are waiting and how many have been delivered but not yet acknowledged.
- **Latency:** time from message receipt to completion, reply send time, and caller timeout rate.
- **Executor:** active threads, queue size, and number of tasks rejected under overload.
- **Outcomes:** counts of successful, failed, retried, redelivered, and dead-lettered tasks; categorize business errors vs. system errors.
- **Correlation:** request ID, correlation ID, message ID, routing key, and trace spans when tracing is enabled. Avoid logging payloads containing sensitive data.

With `CompletableFuture`, a full pool can throw `RejectedExecutionException` as soon as `supplyAsync` submits the task; this is an error to handle as an overload condition, not a normal business outcome. With Reactor, `boundedElastic` also has execution and queue limits; avoid spawning tasks beyond capacity or relying on `subscribeOn` to solve every system capacity problem.

Thread-local context such as MDC or tracing data may not automatically follow work moved onto an executor/scheduler; use context-propagation mechanisms supported by your application stack instead of assuming the thread stays the same.

## 8. Testing Essential Scenarios

For an application using a real RabbitMQ instance or broker-backed integration tests, verify at least:

| Case | What to verify |
|---|---|
| `SKU-001` sent to routing key `stock.future` | The Future listener returns `AVAILABLE` as the proper reply and the message is acked after completion |
| Same request sent to `stock.mono` | The Mono listener emits one result and the client receives the proper reply |
| Lookup service throws an exception | Failed completion is recorded; nack/requeue/DLQ behavior matches policy |
| Executor is overloaded | Task submission failure is detected; the message is not acked as if processed successfully |
| Consumer takes longer than `replyTimeout` | Client times out; verify business processing may still continue and finish afterward |
| Same request is redelivered | Idempotency prevents duplicate data writes |
| No consumer or wrong binding | Observe queue/messages and timeouts instead of assuming a DTO error |

A common mistake is running tests against only the Java method, such as calling `listener.check()` directly and then `future.join()`. Such tests are useful for computation logic, but **do not test** Spring AMQP's replyTo, correlation, ack/nack, and dead-letter mechanisms. Real integration tests are needed to verify those properties.

## 9. Choosing by Scenario

**Scenario A — Existing synchronous, blocking service:** Return `CompletableFuture.supplyAsync(..., executor)` when you need to free up consumer threads for other messages. Configure a bounded executor and ensure tasks are not acked before completion.

**Scenario B — Downstream service returns `Mono`:** Return the `Mono` mapped with business data; let Spring AMQP subscribe and manage completion. Do not call `block()` to force synchronous execution.

**Scenario C — Multi-minute command where the producer does not need to wait:** Better suited for commands/events, job status tracking, and result callbacks/events. Keeping an RPC reply waiting for minutes easily causes timeouts and is hard to handle once the client has gone away.

### Self-Check Questions

1. Why can `CompletableFuture.completedFuture(blockingCall())` still block the consumer thread?
2. Why does `Mono.fromCallable(...)` often need `subscribeOn(...)` when the lambda calls a blocking API?
3. Why should you not call `basicAck` immediately when the listener returns a future?
4. When an RPC client times out, is it guaranteed that the consumer has not updated data?
5. Which parts need integration tests with a real RabbitMQ broker instead of only calling the method directly?

**Key takeaway:** `@RabbitListener` returning `CompletableFuture` or `Mono` allows Spring AMQP to track a result completed later. A sound design ties **completion, reply, ack/nack, resource limits, retries, and idempotency** into a single message lifecycle; merely changing the return type is not enough to achieve reliable asynchronous processing.
