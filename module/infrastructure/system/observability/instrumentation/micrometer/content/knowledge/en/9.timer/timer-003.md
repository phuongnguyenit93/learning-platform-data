# Measuring Runnable, Callable, and Code Blocks with Return Values

Micrometer `Timer` measures the execution time of an operation and the number of times that operation is recorded. When you need to measure a synchronous block of code, you can pass the block directly to the Timer instead of manually capturing the start time, end time, and computing the difference.

Timer provides measurement methods matching common Java task types:

- `record(Runnable)` measures a code block that returns no result.
- `record(Supplier<T>)` measures a code block that returns a result without declaring checked exceptions.
- `recordCallable(Callable<T>)` measures a code block that returns a result and may throw checked exceptions.

These methods return the operation's result when one exists while simultaneously recording the duration into the Timer. They help preserve business calling patterns and establish clear measurement boundaries.

## 1. How Does Timer Measure an Execution?

When a measurement method is called, Timer captures the start time using a monotonic clock, executes the passed-in code block, and records the duration when the block finishes. The duration is recorded even if the operation throws an exception; the exception is still propagated to the caller.

The flow can be illustrated as follows:

```mermaid
flowchart TD
    A["Call Timer.record(...)"]
    B["Capture start timestamp"]
    C["Execute Runnable / Supplier / Callable"]
    D{"Operation finishes?"}
    E["Record duration and increment count"]
    F["Return result to caller"]
    G["Propagate exception to caller"]
    A --> B --> C --> D
    D -->|Completed| E --> F
    D -->|Throws exception| E --> G
```

A Timer normally records at least the execution count and total time. When configured with appropriate histograms or percentiles, it also supports duration distribution analysis. Recording an execution does not mean the Timer stores the full return value or exception stack trace.

## 2. Measuring a Runnable Without a Return Value

`Runnable` represents an operation that does not return a value. Use `Timer.record(Runnable)` when you need to measure a code block that performs an action and finishes.

Example measuring a notification-sending operation:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.stereotype.Component;

@Component
public class NotificationService {

    private final Timer sendTimer;
    private final NotificationClient client;

    public NotificationService(
            MeterRegistry registry,
            NotificationClient client
    ) {
        this.client = client;
        this.sendTimer = registry.timer(
            "notification.send",
            "channel", "email"
        );
    }

    public void send(Notification notification) {
        sendTimer.record(() -> client.send(notification));
    }
}
```

The lambda `() -> client.send(notification)` is compatible with `Runnable` if `send(...)` returns `void`. The Timer measures the interval from the start of calling `client.send(...)` until that method returns.

The `record(Runnable)` method returns `void`. It does not produce a result to assign to a variable. If the operation throws a runtime exception, the Timer still records the duration and the exception continues propagating outward. Therefore, the caller can still handle errors according to existing business logic.

### Measuring a Multi-Step Code Block

You can use a block lambda when an operation consists of multiple statements:

```java
timer.record(() -> {
    validate(request);
    updateDatabase(request);
    publishEvent(request);
});
```

In this case, the Timer measures all three steps combined inside the block. If you only want to measure database update time, place the Timer around that call alone. Measurement boundaries should reflect the exact operational question being asked.

## 3. Measuring an Operation Returning a Result with Supplier&lt;T&gt;

When a code block returns a value and does not need to declare checked exceptions, use `Timer.record(Supplier<T>)`. The Timer returns the exact result produced by the `Supplier`.

Example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.stereotype.Component;

@Component
public class ProductQueryService {

    private final Timer queryTimer;
    private final ProductRepository repository;

    public ProductQueryService(
            MeterRegistry registry,
            ProductRepository repository
    ) {
        this.repository = repository;
        this.queryTimer = registry.timer(
            "product.query",
            "operation", "find-by-id"
        );
    }

    public Product findById(long id) {
        return queryTimer.record(() -> {
            return repository.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
        });
    }
}
```

The value returned from `repository.findById(...)` is returned to the caller by the Timer. The caller still receives the `Product` or the exception if the operation fails.

If you want more readable code or want to avoid ambiguity between lambda overloads, you can declare the `Supplier` explicitly:

```java
import java.util.function.Supplier;

Supplier<Product> operation = () -> repository.findById(id)
    .orElseThrow(() -> new ProductNotFoundException(id));

Product product = queryTimer.record(operation);
```

Use `Supplier<T>` when an operation has a result and only throws unchecked exceptions or does not need to declare checked exceptions. If the called API can throw checked exceptions, look at `Callable<T>`.

## 4. Measuring a Callable&lt;T&gt; That Can Throw Checked Exceptions

`Callable<T>` also returns a value, but its `call()` method can throw checked exceptions. Micrometer provides `Timer.recordCallable(Callable<T>)` to measure this kind of task.

Example calling a legacy client that can throw `IOException`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.io.IOException;
import java.util.concurrent.Callable;

public class LegacyCatalogService {

    private final Timer fetchTimer;
    private final LegacyCatalogClient client;

    public LegacyCatalogService(
            MeterRegistry registry,
            LegacyCatalogClient client
    ) {
        this.client = client;
        this.fetchTimer = registry.timer(
            "catalog.legacy.fetch",
            "operation", "fetch"
        );
    }

    public CatalogItem fetch(String code) throws IOException {
        Callable<CatalogItem> operation = () -> client.fetch(code);
        return fetchTimer.recordCallable(operation);
    }
}
```

`recordCallable(...)` returns the `CatalogItem` produced by `call()`. If the client throws `IOException`, the exception is propagated to the caller; the method signature can continue declaring `throws IOException` as before.

You do not need to catch exceptions just so the Timer can record the duration. If error handling is needed, perform it in the business layer or calling layer. Timing should not alter the application's retry, fallback, or exception-handling policies.

## 5. Choosing the Right API for Each Operation Type

| Operation Type | Timer API | Return Value | Exception |
|---|---|---|---|
| Block not returning a result | `record(Runnable)` | None | Runtime exceptions are propagated |
| Function returning a result | `record(Supplier<T>)` | Returns `T` | Runtime exceptions are propagated |
| Function returning a result with checked exceptions | `recordCallable(Callable<T>)` | Returns `T` | Checked exceptions are propagated |

You can remember this by Java functional signatures:

- Use `Runnable` when the operation signature is `void run()`.
- Use `Supplier<T>` when the operation signature is `T get()`.
- Use `Callable<T>` when the operation signature is `T call() throws Exception`.

Do not wrap checked exceptions into runtime exceptions just to use `Supplier<T>`. If the underlying API has checked exceptions, `Callable<T>` expresses its contract accurately and keeps error handling explicit for callers.

## 6. Measuring a Multi-Step Code Block That Returns a Result

Timer measures the entire block it wraps. You can leverage this to measure an entire workflow consisting of multiple synchronous calls:

```java
Order order = checkoutTimer.record(() -> {
    Cart cart = cartService.load(cartId);
    Payment payment = paymentService.charge(cart);
    return orderService.create(cart, payment);
});
```

Timer measures the combined time of loading the cart, charging payment, and creating the order. The `Order` result is returned to the caller.

If you need to analyze individual stages separately, create separate Timers at each boundary:

```java
Cart cart = cartLoadTimer.record(() -> cartService.load(cartId));

Payment payment = paymentTimer.record(
    () -> paymentService.charge(cart)
);

Order order = orderCreateTimer.record(
    () -> orderService.create(cart, payment)
);
```

Do not create too many Timers just to break down every line of code. Select stages that have operational significance, such as database calls, external service calls, or major business processing steps.

## 7. Measuring Results and Classifying Success/Failure

Timer records duration and count, but does not inherently know whether a business outcome is a success or a failure. If you need to distinguish the two outcomes, you can use a tag with a bounded set of values.

For synchronous operations, `Timer.Sample` lets you start measuring first and then pick the target Timer once the operation has an outcome:

```java
Timer.Sample sample = Timer.start(registry);

try {
    Order order = orderService.create(command);

    sample.stop(registry.timer(
        "order.create",
        "outcome", "success"
    ));

    return order;
} catch (RuntimeException exception) {
    sample.stop(registry.timer(
        "order.create",
        "outcome", "failure"
    ));

    throw exception;
}
```

This approach is useful when the `outcome` tag is only known after the operation completes. The set of tag values should be bounded, such as `success` and `failure`; do not put exception messages, order IDs, or request IDs into tags.

If you only need total time and execution count, a single Timer with `record(...)` is simpler. Use `Timer.Sample` when the Timer or tags must be decided at completion time, or when measurement boundaries do not fit cleanly inside a single lambda.

## 8. Asynchronous Measurement: Return Time Differs from Completion Time

The `record(Runnable)`, `record(Supplier<T>)`, and `recordCallable(Callable<T>)` APIs measure the synchronous execution time of the passed-in block. If a `Supplier` only creates and returns a `CompletableFuture`, the Timer stops when the future is created, without waiting for the asynchronous work to finish.

Example that does not measure the full asynchronous processing time:

```java
CompletableFuture<Response> future = timer.record(
    () -> {
        return client.sendAsync(request);
    }
);
```

The snippet above mainly measures the time to invoke `sendAsync(...)` and get the future back. To measure until the future completes, use `Timer.Sample` and stop the sample inside the completion callback:

```java
Timer.Sample sample = Timer.start(registry);

CompletableFuture<Response> future = client.sendAsync(request);

return future.whenComplete((response, error) -> {
    String outcome = error == null ? "success" : "failure";

    sample.stop(registry.timer(
        "client.request",
        "outcome", outcome
    ));
});
```

In real applications, you also need to handle the case where `sendAsync(...)` throws a synchronous exception before returning a future; in that case, the sample must also be stopped and the error propagated. Ensure the completion callback stops the sample only once. If there are timeouts, cancellations, or retries, clearly define whether the Timer measures a single attempt, the logical request, or the time until the final result.

## 9. Testing `record` Behavior and Return Values

You can use `SimpleMeterRegistry` to check whether a Timer records counts and returns the right results. You do not need to rely on exact execution times in unit tests, because very short durations can vary by test machine.

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class TimerRecordTest {

    @Test
    void recordsRunnable() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("job.execute");
        AtomicBoolean executed = new AtomicBoolean(false);

        timer.record(() -> executed.set(true));

        assertThat(executed).isTrue();
        assertThat(timer.count()).isEqualTo(1);
    }

    @Test
    void returnsSupplierResult() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("product.lookup");

        String result = timer.record(() -> {
            return "found";
        });

        assertThat(result).isEqualTo("found");
        assertThat(timer.count()).isEqualTo(1);
    }

    @Test
    void returnsCallableResultAndRecordsCheckedFailure() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("legacy.fetch");

        Callable<String> success = () -> "item";
        String result = timer.recordCallable(success);

        assertThat(result).isEqualTo("item");

        assertThatThrownBy(() ->
            timer.recordCallable(() -> {
                throw new IOException("remote unavailable");
            })
        ).isInstanceOf(IOException.class);

        assertThat(timer.count()).isEqualTo(2);
    }
}
```

These tests verify:

- `Runnable` actually executes and the Timer increments `count`.
- `Supplier` returns the exact value produced by the operation.
- `Callable` returns the exact result on success.
- Checked exceptions are still propagated to the caller and failed executions are still counted by the Timer.

Do not assert an exact duration threshold in regular unit tests. If you need to verify percentiles, histograms, or how a registry exports durations, write an appropriate integration test using the real registry.

## 10. Common Mistakes

- **Using `Runnable` for operations that need to return a result:** choose `Supplier` or `Callable` to preserve the return value.
- **Using `Supplier` for APIs with checked exceptions:** choose `Callable` and `recordCallable(...)` so you do not have to alter the exception contract.
- **Catching and swallowing exceptions inside the lambda:** the Timer may still record time, but the caller no longer receives the error as designed.
- **Measuring the wrong boundary:** wrapping future creation causes asynchronous duration to be undermeasured.
- **Creating a Timer on every call:** register the Timer once and reuse it as a field or bean to avoid repeated lookup/registration work.
- **Putting dynamic data into tags:** `outcome` should be a bounded set; do not use IDs or exception messages.
- **Nesting measurements but misinterpreting them:** an outer Timer includes the time of inner Timers; do not sum nested durations as if they were independent intervals.
- **Including wait time outside the operation:** set measurement boundaries to cover only the target part—for instance, exclude user wait time if the goal is backend processing latency.

## 11. Checklist for Choosing a Measurement Method

- [ ] Does the code block return a result?
- [ ] If it does not return a result, `record(Runnable)` can be used.
- [ ] If it returns a result and has no checked exceptions, use `record(Supplier<T>)`.
- [ ] If it returns a result and has checked exceptions, use `recordCallable(Callable<T>)`.
- [ ] Clearly identify the code included within the measurement boundary.
- [ ] Preserve the return value and exception-handling policy.
- [ ] Clarify whether the Timer measures a single attempt or the entire retry flow.
- [ ] For futures or async tasks, stop the Timer when the work actually finishes.
- [ ] Use tags with bounded value sets if outcomes need classification.
- [ ] Test count, return values, and exceptions using `SimpleMeterRegistry`.

Timer's direct measurement APIs help instrument Java code without writing manual timing logic. Use `Runnable` for operations without results, `Supplier` for normal results, and `Callable` for results that may involve checked exceptions. Keep measurement boundaries accurate and pay attention to the difference between synchronous calls and asynchronous completion so duration metrics reflect the actual time you want to observe.

## References

- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — how Timer records durations and execution counts.
- [Micrometer Timer API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Timer.html) — the `record(Runnable)`, `record(Supplier)`, and `recordCallable(Callable)` overloads.
- [Micrometer Timer.Sample API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Timer.Sample.html) — starting and ending measurements at different points in a processing flow.
