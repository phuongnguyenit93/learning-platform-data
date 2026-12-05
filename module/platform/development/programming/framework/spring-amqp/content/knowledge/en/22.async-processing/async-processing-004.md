# Errors Before Creating a Future or Mono and Errors on Completion

In **Spring AMQP**, `@RabbitListener` can process a message asynchronously by returning `CompletableFuture<?>` or `Mono<?>`. RabbitMQ delivers the message to the listener first, while the business work may complete later on another thread or when a reactive stream emits a completion signal.

The most important distinction is **when the error occurs**. Some errors happen **before the listener creates/returns the Future or Mono**; others only appear **after the asynchronous result has been returned**. These two cases follow different execution paths and directly affect **ACK, NACK, requeue, retry, and dead-lettering**.

This lesson belongs to the **Asynchronous Processing** chapter of the **SPRING_AMQP** module: applying RabbitMQ, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and delivery acknowledgement mechanisms so messages are not lost when asynchronous processing fails.

## 1. Path of an Asynchronous Message

With a synchronous listener, the method ends at nearly the same time as the work finishes. With a listener returning `CompletableFuture` or `Mono`, **returning the object does not mean business processing succeeded**.

~~~mermaid
flowchart TD
    A["RabbitMQ delivers message"] --> B["Adapter: converts payload and binds parameters"]
    B -->|Error before method call| E0["Adapter / container error path"]
    B --> C["@RabbitListener is invoked"]
    C --> D{"Async result returned?"}
    D -->|No: thrown directly| E1["Listener synchronous error path"]
    D -->|"Yes: CompletableFuture / Mono"| W["Framework tracks result"]
    W --> S{"Completion signal"}
    S -->|Success / complete| ACK["ACK message"]
    S -->|Complete exceptionally / onError| NACK["NACK or reject per policy"]
    E0 --> EH["Error handler / container policy"]
    E1 --> EH
    NACK --> R{"Requeue?"}
    R -->|Yes| RE["Return to queue to retry"]
    R -->|"No, has DLX"| DLX["Dead-letter via DLX"]
    R -->|"No, no DLX"| DROP["Message is discarded"]
~~~

We need to distinguish three boundaries:

| Stage | Error examples | Does async result exist yet? | Who can handle it? |
|---|---|---|---|
| **Before entering the method** | JSON conversion, missing type info, parameter binding failure | Not yet | Listener adapter / container error handler |
| **Inside the method, before return** | Data validation throws an exception, synchronous API call, executor rejects task, calling `Mono.just(expensiveCall())` | Not necessarily | `try/catch` inside the method if it wraps the operation; otherwise, the synchronous error path |
| **After returning** | `CompletableFuture` task throws an exception, network timeout, `Mono` emits `onError`, async callback fails | Yes | Spring AMQP async completion mechanism and error policy |

Note: `Mono` is usually *lazy*; a method creating `Mono.defer(...)` can return normally, while the code inside the supplier only runs upon subscription. `CompletableFuture.runAsync(...)` usually **schedules immediately upon invocation**; submitting the task to an executor can also throw immediately.

## 2. Errors Before Creating the Async Result

### 2.1. Errors Directly Inside the Listener

For example:

~~~java
@RabbitListener(queues = "orders.async.q", ackMode = "MANUAL")
public CompletableFuture<Void> consume(String payload) {
    validate(payload); // May throw before the Future is created.
    return CompletableFuture.runAsync(
            () -> orderService.process(payload), executor);
}
~~~

If `validate(payload)` throws `IllegalArgumentException`, the method returns no `CompletableFuture`. Spring AMQP sees the exception along the synchronous listener invocation path; there is no Future completion callback for it to observe. Likewise, even when validation passes, `runAsync(...)` can throw `RejectedExecutionException` or an executor exception because the task queue is full.

A more controllable approach is to **convert exceptions occurring inside the method into a failed asynchronous result**:

~~~java
@RabbitListener(queues = "orders.async.q", ackMode = "MANUAL")
public CompletableFuture<Void> consume(String payload) {
    try {
        validate(payload);
        return CompletableFuture.runAsync(
                () -> orderService.process(payload), executor);
    } catch (RuntimeException ex) {
        return CompletableFuture.failedFuture(ex); // Java 9+
    }
}
~~~

Spring AMQP then still receives a `CompletableFuture`, but in the **completed exceptionally** state. Error handling and acknowledgement follow the same async completion path as errors originating inside the task. This is a major advantage when you want a consistent policy for both error timings.

On Java 8 without `CompletableFuture.failedFuture`, you can construct one manually:

~~~java
private static <T> CompletableFuture<T> failedFuture(Throwable ex) {
    CompletableFuture<T> future = new CompletableFuture<>();
    future.completeExceptionally(ex);
    return future;
}
~~~

However, a `try/catch` block only covers errors **after the method is called**. It cannot catch payload conversion errors occurring in the listener adapter before Spring invokes the method. Those errors must be handled at the container/error handler layer.

### 2.2. Conversion Errors Occurring Even Before the Method

For example, the method declares `consume(OrderCreated event)`, yet the message contains invalid JSON or cannot be converted to `OrderCreated`. In that case, the framework fails during conversion/parameter binding and **the method does not run**. Because no `Future` or `Mono` exists yet, handling depends on the listener adapter, error handler, and container settings.

Do not assume every error of this kind is automatically retried. Some severe conversion errors may be classified by the default error handler as non-requeueable. In Spring AMQP, `ConditionalRejectingErrorHandler` is an important component to know when configuring how errors considered *fatal* are handled. Test the malformed JSON scenario in the exact Spring AMQP version you use to verify the path to the dead-letter queue.

## 3. Errors When a Future Completes

`CompletableFuture` can finish in two ways:

- **Normal completion:** `complete(value)`, `runAsync` finishes, or a `then...` chain completes successfully.
- **Exceptional completion:** `completeExceptionally(ex)`, the task throws an exception, a `thenApply/thenCompose` callback throws an exception, or a timeout completes the Future with an error.

Suppose:

~~~java
CompletableFuture<Void> job =
        CompletableFuture.runAsync(() -> orderService.process(payload), executor);
return job;
~~~

If `orderService.process` throws an error on the executor thread, the listener method **has already returned**. The exception does not travel back to the `return` line or to a `try/catch` block outside `runAsync`; instead, `job` completes exceptionally. Spring AMQP observes this completion and performs error handling/negative acknowledgement per configuration.

Therefore, the following code **does not catch errors inside the task**:

~~~java
try {
    return CompletableFuture.runAsync(
            () -> orderService.process(payload), executor);
} catch (RuntimeException ex) {
    // Only catches Future creation/scheduling errors at this moment.
    return CompletableFuture.failedFuture(ex);
}
~~~

If you need to log async errors while still letting Spring AMQP observe the failure, use a callback that **does not alter the error state**:

~~~java
return CompletableFuture
        .runAsync(() -> orderService.process(payload), executor)
        .whenComplete((ignored, ex) -> {
            if (ex != null) {
                logger.error("Failed to process message", ex);
            }
        });
~~~

Conversely, there are operators that **turn errors into success**, thereby causing the framework to ACK the message:

~~~java
// Wrong if the goal is retry/dead-letter when process() fails:
return CompletableFuture
        .runAsync(() -> orderService.process(payload), executor)
        .exceptionally(ex -> {
            logger.error("An error occurred", ex);
            return null; // The new Future completes SUCCESSFULLY.
        });
~~~

`handle(...)` and `exceptionally(...)` are not wrong by themselves, yet if they return a normal value, the error flow is considered **resolved**. Use this approach only when the business logic genuinely accepts ignoring the error and ACKing the message.

Additionally, async exceptions may be wrapped in `CompletionException` or `ExecutionException` depending on the observing API; when logging, classifying retries, or reporting errors, unwrap the root cause in a controlled manner.

## 4. Errors with Mono: Publisher Creation vs. Emitting onError

Reactor distinguishes **creating the publisher** from **executing the pipeline when subscription occurs**.

### 4.1. Eager Operators Easily Throw Too Early

~~~java
@RabbitListener(queues = "orders.reactive.q", ackMode = "MANUAL")
public Mono<String> consume(String payload) {
    return Mono.just(orderService.lookup(payload));
}
~~~

`orderService.lookup(payload)` runs **before** `Mono.just(...)` is called. If `lookup` throws an exception, the listener has not yet returned a `Mono`. If the result is `null`, `Mono.just(null)` also fails; it does not mean `Mono.empty()`.

To defer invoking the function until subscription time, you can use:

~~~java
@RabbitListener(queues = "orders.reactive.q", ackMode = "MANUAL")
public Mono<String> consume(String payload) {
    return Mono.fromCallable(() -> orderService.lookup(payload));
}
~~~

Upon subscription, `lookup` executes; if it throws, Reactor turns the error into an **`onError`** signal. Note that `Mono.fromCallable` completes empty if the callable returns `null`, so clarify whether "data not found" should be treated as success or as a business exception.

### 4.2. Mono.defer for Pipeline-Setup Code That Can Also Fail

~~~java
@RabbitListener(queues = "orders.reactive.q", ackMode = "MANUAL")
public Mono<Void> consume(String payload) {
    return Mono.defer(() -> {
        validate(payload);  // Error is emitted on subscribe.
        return reactiveOrderService.process(payload);
    });
}
~~~

`Mono.defer(...)` defers both validation and calling the pipeline-creating method until subscription. If `validate` throws an exception or `process` throws while building the publisher, Reactor translates it into `onError`; if `process` returns a valid `Mono` that later fails while running, it also emits `onError`.

Errors can also be returned explicitly:

~~~java
@RabbitListener(queues = "orders.reactive.q", ackMode = "MANUAL")
public Mono<Void> consume(String payload) {
    if (payload == null || payload.isBlank()) {
        return Mono.error(new IllegalArgumentException("Empty payload"));
    }
    return reactiveOrderService.process(payload);
}
~~~

This is a readable option if the check is simple and guaranteed not to throw unexpectedly before returning. `Mono.error(...)` is a **publisher signaling failure**, not an instruction that throws an exception at that line.

If the service actually performs blocking I/O, do not run blocking operations directly on the reactive pipeline thread:

~~~java
return Mono.<Void>fromRunnable(() -> blockingOrderService.process(payload))
        .subscribeOn(Schedulers.boundedElastic());
~~~

`boundedElastic` is intended for bounded blocking work; for external resources like databases or HTTP, a truly reactive client is usually preferable. Whether using an executor or a scheduler, monitor the number of running tasks and processing duration.

### 4.3. Do Not Swallow onError or Call subscribe() Manually

~~~java
// Wrong if errors should lead to retry/dead-letter:
return reactiveOrderService.process(payload)
        .onErrorResume(ex -> {
            logger.error("Processing error", ex);
            return Mono.empty(); // Completes normally -> ACK.
        });
~~~

To only log and still emit `onError`:

~~~java
return reactiveOrderService.process(payload)
        .doOnError(ex -> logger.error("Processing error", ex));
~~~

At the same time, avoid:

~~~java
@RabbitListener(queues = "orders.reactive.q")
public void consume(String payload) {
    reactiveOrderService.process(payload).subscribe();
    // The void method has returned: the container does not track pipeline completion.
}
~~~

In the pattern above, the subscription runs independently of the message lifecycle. The container may acknowledge delivery before the business operation completes; late errors in the pipeline will not automatically result in a NACK of the original message.

**Rule:** when using `@RabbitListener` with `Mono`, **return the publisher** so Spring AMQP integration manages completion. Do not call `subscribe()` yourself just to kick it off and return `void`.

## 5. ACK/NACK Must Be Tied to Completion Results

For listeners returning a `CompletableFuture` or `Mono` supported by Spring AMQP, the framework can track completion to perform acknowledgement **after the asynchronous operation ends**. To use this mechanism properly, ensure the listener container is in a **manual acknowledgement** mode compatible with your Spring AMQP version.

In modern Spring AMQP versions, the framework supports auto-selecting `MANUAL` for listeners returning recognized async types; older versions require manual configuration. Explicitly declaring `ackMode = "MANUAL"` clearly expresses intent. Calling `channel.basicAck(...)` yourself while also letting the framework ACK the async result can cause **double ACK** or channel errors.

Illustrative Spring Boot configuration:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        default-requeue-rejected: false
        prefetch: 16
~~~

In this example, `default-requeue-rejected: false` directs processing errors toward **reject without requeue**; if the work queue has a properly declared dead-letter exchange and binding, the broker can route failed messages to the dead-letter queue. Without a DLX, rejected non-requeued messages are dropped. Changing this policy should be based on error classification and a concrete retry design.

| Listener outcome | Meaning | Delivery expectation |
|---|---|---|
| `CompletableFuture` completes normally | Business operation succeeded | ACK |
| `CompletableFuture` completes exceptionally | Business operation failed | NACK/reject and requeue decision per policy |
| `Mono` emits `onComplete`, including `Mono.empty()` | Publisher finished successfully | ACK |
| `Mono` emits `onError` | Publisher failed | NACK/reject and requeue decision per policy |
| `Mono.never()` or Future never completes | Hung work | Message may remain unacked; consumes prefetch quota |
| Method throws before returning async result | No result to track | Synchronous error path; test against container and error handler |

If your code uses **manual ACK by managing `Channel` directly** instead of an async return type, you must ensure the channel, delivery tag, and ACK timing are all correct yourself. Do not mix the two acknowledgement styles in the same listener.

### Relationship to DLX, Retries, and Attempt Limits

A transient error like HTTP 503 may be worth retrying, whereas a schema-invalid payload should usually be isolated immediately. A Future/Mono failing **does not automatically create backoff retries**. Retries depend on listener configuration, advice, broker requeue, or a designed DLX/TTL topology.

Example of a work queue with DLX:

~~~java
@Bean
Queue asyncWorkQueue() {
    return QueueBuilder.durable("orders.async.q")
            .deadLetterExchange("orders.failed.x")
            .deadLetterRoutingKey("orders.failed")
            .build();
}
~~~

To retain failed messages, you must also declare `orders.failed.x`, the target queue, and the corresponding binding. If implementing delayed retries via TTL, cap the number of retry cycles and include a final quarantine queue; direct requeue can create a rapid loop on permanently failing messages.

Do not confuse **retries inside Future/Mono** with **RabbitMQ redelivery**. For example, Reactor's `retry(2)` can re-execute the operation within **the same RabbitMQ message delivery**; only after the final pipeline emits `onError` does the container consider NACKing. Thus, actual business invocation count can exceed the number of broker redeliveries.

## 6. A Complete CompletableFuture Example in a Listener

The snippet below demonstrates both error groups in one listener: validation or executor rejection happens **before returning**, while failures in `orderService.process` happen **after returning**.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class AsyncOrderListener {
    private final OrderService orderService;
    private final Executor orderExecutor;

    public AsyncOrderListener(
            OrderService orderService,
            @Qualifier("orderExecutor") Executor orderExecutor) {
        this.orderService = orderService;
        this.orderExecutor = orderExecutor;
    }

    @RabbitListener(queues = "orders.async.q", ackMode = "MANUAL")
    public CompletableFuture<Void> onMessage(String payload) {
        try {
            if (payload == null || payload.isBlank()) {
                throw new IllegalArgumentException("Invalid payload");
            }

            // Task submission may throw immediately if the executor is overloaded.
            return CompletableFuture.runAsync(
                    () -> orderService.process(payload), orderExecutor);
        } catch (RuntimeException ex) {
            // Keep the async contract: always return a Future reporting success/failure.
            return CompletableFuture.failedFuture(ex);
        }
    }
}
~~~

`OrderService` is an application-provided business component with a `void process(String payload)` method. `orderExecutor` is a capacity-managed Executor bean (such as `ThreadPoolTaskExecutor` with bounded threads and queue). Configure an appropriate rejection policy, rather than letting an unbounded executor accumulate work when message rate exceeds processing speed.

In the same `MANUAL` configuration for async results, **there is no need to add a `Channel` parameter or call `basicAck` manually**: Spring AMQP tracks the Future. This also avoids a late callback trying to use a channel under assumptions from the original listener thread.

If timeout is a business requirement, you can use `orTimeout(...)` or a client timeout mechanism so the Future does not hang forever. However, a Future timeout **does not guarantee the background task has been cancelled**: after the message is retried, the old task can still cause side effects. Therefore, you need idempotency (for instance by `eventId`, or `orderId` + event type) and timeouts on the actual I/O resources.

## 7. Testing Errors at Every Boundary

Test both processing outcomes and message state on the broker, because tests that only assert method invocation counts can miss ACK/NACK bugs.

| Test scenario | How to trigger error | What to verify |
|---|---|---|
| Validation before Future | Empty payload | Listener returns a failed Future; message follows error-handling policy |
| Executor reject before Future | Set a tiny executor queue and apply load | Does not silently drop messages; logs error, performs appropriate NACK/reject |
| Error inside Future task | `process` throws after listener returns | Future completes exceptionally; broker records processing failure |
| Slow successful Future | Task sleeps for test duration then completes | No ACK before completion; ACK after success |
| Eager Mono fails | `Mono.just(service.call())` where call throws | Synchronous error detected before Mono exists |
| Deferred Mono fails | `Mono.defer` or `fromCallable` throws on subscribe | `onError` signal received; negative ack handled |
| Swallowed error | `exceptionally(... → null)` or `onErrorResume(... → Mono.empty())` | Future/Mono becomes successful, message may be ACKed |
| JSON conversion error | Send payload unbindable to parameter type | Method does not run; error handler/DLX works properly |
| Non-terminating pipeline | Future never completes or `Mono.never()` | Unacked count rises; timeout and alerts trigger |
| Connection loss / consumer restart | Stop consumer while Future is running | Broker redelivers unACKed message; business deduplication stays safe |

Operational signals to monitor include: *ready* and *unacked* message counts, time from receipt to ACK, failed completion rate, executor rejection rate, task queue length, timeouts, retry counts, and dead-letter queue counts. Attaching `messageId`/`correlationId`, attempt number, and error code to logs or traces helps correlate business execution with RabbitMQ records.

## 8. Checklist to Avoid Common Mistakes

1. Identify the **failure point**: before invoking the method, inside the method before returning, or on Future/Mono completion.
2. With `CompletableFuture`, wrap validation and task submission in `try/catch`; convert early exceptions into `failedFuture` when a uniform async contract is needed.
3. With `Mono`, use `defer`/`fromCallable` to delay operations that can throw; avoid executing business calls directly as arguments to `Mono.just(...)`.
4. **Return** the Future or Mono so the framework observes completion; do not fire-and-forget with `subscribe()` or background tasks outside the message lifecycle.
5. Avoid `exceptionally` or `onErrorResume` accidentally turning failures into successes, unless ACKing is the explicit business intent.
6. Configure and test the acknowledgement mode, requeue, DLX/bindings, and timeouts on the actual running container.
7. Bound in-flight work via prefetch, concurrency, and executors; add idempotency to tolerate redelivery and late-finishing prior tasks.

Key point: **returning a Future or Mono only creates a promise to process**. Spring AMQP needs to observe **the final state of that promise** to decide whether to ACK or handle failure. Errors occurring before the promise exists should be turned into failed async results where appropriate, or handled at the adapter/container layer if the method has not been called yet. Clearly separating these two error paths makes RabbitMQ retries, dead-lettering, and operations much more reliable.
