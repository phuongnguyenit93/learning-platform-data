# Timer not recording due to missing stop or ending in the wrong branch

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `Timer` records the completion count and total duration of an operation. When using `Timer.record(...)`, Micrometer manages measuring and recording around the code block. When using `Timer.Sample`, the application manages two points itself: starting the sample and stopping the sample by binding it to a specific `Timer`.

A common mistake is creating a `Timer.Sample` but only calling `sample.stop(timer)` in the success branch. If the method returns early, throws an exception, is cancelled, or takes another branch, the sample is not stopped and the Timer receives no measurement. Another mistake is stopping the sample before the work actually finishes, making the recorded duration shorter than reality. Place the stop point at a single exit boundary and ensure every branch passes through that boundary.

## 1. Timer only records a sample when the operation is recorded or the sample is stopped

`Timer` stores the count and total duration of completed recordings. With direct usage:

```java
Timer timer = registry.timer("orders.process");

timer.record(() -> orderService.process(command));
```

Micrometer measures the lambda's execution time and records a sample when the lambda finishes, even if it throws an exception. When using `Timer.Sample`:

```java
Timer.Sample sample = Timer.start(registry);

orderService.process(command);

sample.stop(registry.timer("orders.process"));
```

`Timer.start(registry)` only captures the start timestamp. A sample is recorded into the Timer only when `sample.stop(timer)` is called. If the sample is forgotten, the Timer does not increment count and does not add duration for that execution.

## 2. Recognizing the missing stop bug

The example below is buggy: the sample is stopped only when processing succeeds.

```java
public Order create(CreateOrderCommand command) {
    Timer.Sample sample = Timer.start(registry);

    Order order = repository.save(Order.from(command));

    sample.stop(registry.timer("orders.create"));
    return order;
}
```

If `repository.save(...)` throws an exception, the `sample.stop(...)` line is never executed. The call ran, yet the Timer did not record that invocation. When errors happen frequently, the Timer's count is lower than the actual number of method calls, and dashboards can show unusually low traffic.

Common error variants:

- Having multiple early `return` statements before `stop()`.
- A `catch` block logging and rethrowing an exception before stopping the sample.
- A validation branch returning a rejection result while forgetting to stop.
- Adding `finally` only to one branch, or returning before entering the `try` block.
- Creating the sample in the caller while an async task never invokes the completion callback.

## 3. Placing stop in finally to cover every branch

If you use `Timer.Sample`, stop the sample in `finally`:

```java
public Order create(CreateOrderCommand command) {
    Timer.Sample sample = Timer.start(registry);
    try {
        return repository.save(Order.from(command));
    }
    finally {
        sample.stop(registry.timer("orders.create"));
    }
}
```

`finally` executes whether the `try` block finishes normally, returns, or throws an exception. Thus, the Timer receives a sample for both success and failure. Exceptions still propagate to the caller; timing measurement does not alter business behavior.

Do not call `sample.stop()` inside `try` and then call it again in `finally`. Each sample must be stopped exactly once. If you need to choose tags based on the outcome, store the status in a local variable and call `stop()` at a single point in `finally`.

## 4. Recording success and failure outcomes with controlled tags

When you need to split duration by outcome, determine the tag during processing while still stopping the sample in one place:

```java
public Order create(CreateOrderCommand command) {
    Timer.Sample sample = Timer.start(registry);
    String result = "failure";

    try {
        Order order = repository.save(Order.from(command));
        result = "success";
        return order;
    }
    finally {
        sample.stop(registry.timer(
            "orders.create",
            "result", result));
    }
}
```

The default `failure` value ensures exceptions thrown before updating the outcome are still classified. If business logic has multiple outcomes such as `rejected`, `not_found`, or `retryable_error`, normalize them to a finite set. Do not put exception messages, request IDs, or entity IDs into tags because they inflate cardinality.

If multiple exception types need to be distinguished, you can set `result` in `catch` based on a normalized error category and rethrow the exception, keeping `finally` as the sole place stopping the sample.

## 5. Using Timer.record when the Timer does not need to be chosen at the end

If the name and tags are known before execution, `Timer.record(...)` is usually safer and more concise than `Timer.Sample`:

```java
Timer createTimer = registry.timer("orders.create");

public Order create(CreateOrderCommand command) {
    return createTimer.record(
        () -> repository.save(Order.from(command)));
}
```

`record(Supplier<T>)` measures the supplier's time and records duration when the supplier finishes, even if it throws an exception. The `record(Runnable)` and `recordCallable(Callable<T>)` overloads fit the corresponding task types as well; `recordCallable` handles callables that throw checked exceptions.

Register the Timer once and keep the reference in a bean field. Do not create a new builder on every request. Use `Timer.Sample` when you need to start in one place and pick the Timer/tags elsewhere, or when start/end boundaries cannot be wrapped in a single lambda.

## 6. Do not stop the Timer too early

A Timer must surround the exact work you intend to measure. Wrong example when measuring an async task:

```java
public CompletableFuture<Order> createAsync(CreateOrderCommand command) {
    Timer.Sample sample = Timer.start(registry);
    try {
        return CompletableFuture.supplyAsync(
            () -> repository.save(Order.from(command)), executor);
    }
    finally {
        sample.stop(registry.timer("orders.create"));
    }
}
```

`finally` runs immediately when `supplyAsync(...)` returns the Future, without waiting for the work to finish. The Timer in this example only measures submission time, not processing time. To measure processing duration, place the sample inside the worker:

```java
public CompletableFuture<Order> createAsync(CreateOrderCommand command) {
    return CompletableFuture.supplyAsync(() -> {
        Timer.Sample sample = Timer.start(registry);
        try {
            return repository.save(Order.from(command));
        }
        finally {
            sample.stop(registry.timer("orders.create.processing"));
        }
    }, executor);
}
```

If the goal is measuring end-to-end from when the caller submits the task until the Future completes, attach a completion callback and stop the sample in the callback. Clearly define whether you are measuring submit, queue wait, processing, or end-to-end; do not use a single generic metric name for different boundaries.

## 7. Handling CompletableFuture and cancellation

Measuring end-to-end for a Future can use `whenComplete`:

```java
public CompletableFuture<Order> createAsync(CreateOrderCommand command) {
    Timer.Sample sample = Timer.start(registry);
    CompletableFuture<Order> future;

    try {
        future = CompletableFuture.supplyAsync(
            () -> repository.save(Order.from(command)), executor);
    }
    catch (RuntimeException exception) {
        sample.stop(registry.timer("orders.create.end.to.end", "result", "rejected"));
        throw exception;
    }

    return future.whenComplete((order, error) -> {
        String result = error == null ? "success" : "failure";
        sample.stop(registry.timer(
            "orders.create.end.to.end", "result", result));
    });
}
```

The callback runs when the Future completes normally, exceptionally, or is cancelled, so the end-to-end sample is stopped in the callback. In practice, normalize a separate `cancelled` result if you need to distinguish it. If the executor rejects the task synchronously upon submission, the `catch` branch stops the sample with `result=rejected`.

Note: cancelling a Future does not guarantee the worker code has stopped immediately. The callback may run once the Future is marked cancelled while the underlying task is still executing or ignoring interrupts. An end-to-end Timer on the Future measures the Future's lifecycle; to measure actual worker execution time, place a separate Timer inside the worker and stop it in the worker's `finally`.

## 8. Checking every return and exception branch

When reviewing a method using `Timer.Sample`, map out all exit paths:

| Execution path | Goes through `finally`? | Does Timer record? |
| --- | --- | --- |
| Normal return from `try` | Yes | Yes |
| Early return inside `try` | Yes | Yes |
| Throwing unchecked exception in `try` | Yes | Yes |
| Throwing checked exception in `try` | Yes | Yes |
| Exception caught and fallback returned | Yes | Yes; tag reflects fallback outcome if coded properly |
| Exception occurs before sample is created | No sample | No measurement; this falls outside the measurement boundary |
| Async task submitted but not yet completed | Completion callback has not run yet | End-to-end sample remains active, not yet recorded |

Pay special attention to `return` statements inside `catch` blocks and asynchronous callbacks. `finally` only covers the control flow of the current method; it does not automatically cover work continuing after the method returns a Future.

## 9. Do not let multiple branches stop the same sample

An opposite mistake is calling `stop()` in multiple places:

```java
Timer.Sample sample = Timer.start(registry);
try {
    return service.execute();
}
catch (RuntimeException exception) {
    sample.stop(errorTimer);
    throw exception;
}
finally {
    sample.stop(successTimer); // Wrong: sample was already stopped in catch.
}
```

That code can record twice or produce unexpected results depending on the implementation; do not rely on whether `stop()` is guarded against duplicates. Choose the target Timer before stopping and have only one place calling `sample.stop(...)`.

```java
Timer.Sample sample = Timer.start(registry);
String result = "success";
try {
    return service.execute();
}
catch (RuntimeException exception) {
    result = "failure";
    throw exception;
}
finally {
    sample.stop(registry.timer("service.execute", "result", result));
}
```

## 10. Ensuring the sample is owned by the right task

Do not store a `Timer.Sample` in a singleton service field and reuse it across multiple requests. Each request needs its own sample because start and end times differ. Keep the sample in a local variable or bind it to the specific callback/task.

```java
// Correct: each invocation creates its own sample.
public void execute(Job job) {
    Timer.Sample sample = Timer.start(registry);
    try {
        job.run();
    }
    finally {
        sample.stop(jobTimer);
    }
}
```

Do not use `ThreadLocal<Timer.Sample>` as a default solution. Thread pools reuse threads; if state is not cleared in every branch, a previous request's sample can get mixed up with a later request. Passing the sample via closure or task parameter keeps ownership much clearer.

## 11. Timer not incrementing due to filtered meter or wrong identity

If `sample.stop(timer)` ran yet the dashboard still shows no metrics, inspect the registry and meter identity:

- A `MeterFilter` may deny the meter by name or tag.
- The actual metric name may have been changed by a filter or exporter normalization rules.
- Tags at stop time may differ from the tags the dashboard filters on.
- Code may be writing to a different `MeterRegistry` than the one scraped by the exporter.
- The backend may not have scraped the new sample yet, or the dashboard may use the wrong selector.

Inspect directly inside the application:

```java
Timer timer = registry.find("orders.create")
    .tag("result", "success")
    .timer();

if (timer != null) {
    log.info("count={}, totalTimeMs={}",
        timer.count(), timer.totalTime(TimeUnit.MILLISECONDS));
}
```

`find(...)` helps determine whether the meter exists with that tag set in the registry. If `timer` is `null`, re-check name, tags, and filters. If the meter exists with a count of 0, check the sample stop or record path.

## 12. Testing that Timer records both success and exceptions

Use `SimpleMeterRegistry` to test behavior without needing an exporter:

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TimerRecordingTest {
    @Test
    void recordsDurationWhenOperationThrows() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("orders.create");

        assertThrows(IllegalStateException.class, () ->
            timer.record((Runnable) () -> {
                throw new IllegalStateException("database unavailable");
            }));

        assertEquals(1, timer.count());
        registry.close();
    }
}
```

The test verifies `Timer.record(...)` still records one sample when the supplier throws an exception. For code using `Timer.Sample`, write separate tests for success, early return, and exception, then assert the target meter's count after each call.

Do not assert a fixed millisecond duration in ordinary tests because the scheduler and test runner cause timing variance. If exact duration must be tested, use `MockClock` and advance the clock explicitly.

## 13. Testing Timer.Sample with MockClock

`MockClock` clearly verifies that samples are only recorded when `stop()` is called:

```java
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TimerSampleLifecycleTest {
    @Test
    void recordsOnlyAfterSampleIsStopped() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
            new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        Timer timer = registry.timer("orders.create");

        Timer.Sample sample = Timer.start(registry);
        assertEquals(0, timer.count());

        clock.add(Duration.ofSeconds(2));
        assertEquals(0, timer.count());

        sample.stop(timer);

        assertEquals(1, timer.count());
        assertEquals(2.0, timer.totalTime(TimeUnit.SECONDS), 0.001);
        registry.close();
    }
}
```

The test shows count remains 0 before the sample stops, even though the clock advanced 2 seconds. Only after `sample.stop(timer)` does the Timer increment count and total time. This directly verifies the "started but never recorded" root cause.

## 14. Inspecting data after export

With Spring Boot Actuator, the `/actuator/metrics/orders.create` endpoint helps inspect the meter in the registry. If using Prometheus, check `/actuator/prometheus` and find the corresponding series, usually shaped like `_count` and `_sum` after name and unit normalization.

When data is missing:

1. Confirm code calls `record(...)` or `sample.stop(...)` on every branch to be measured.
2. Confirm the count in the registry increments right after the operation.
3. Check the meter name and all tags, including common tags.
4. Check `MeterFilter`, the injected registry, and whether the exporter scrapes the right instance.
5. Check Prometheus target health, scrape interval, and dashboard selectors.

If the count in the registry increments while Prometheus has no series, the bug is in configuration/export/scrape or querying. If the count in the registry does not increment, the bug is in instrumentation, sample lifecycle, meter identity, or filters.

## 15. Common causes and quick fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Count lower than call count | Missing `sample.stop()` on exception/return branch | Move stop into `finally` |
| Count always 0 | Sample started but never stopped | Find every place creating a sample and check completion callbacks |
| Duration too short | Stopped immediately after submitting Future | Measure inside the worker or completion callback per your goal |
| Duration excludes exceptions | Timer only recorded in success branch | Use `Timer.record` or stop in `finally` |
| Count increments twice | Stopped in both catch and finally | Keep only one stop point |
| Meter not found | Wrong name/tags, different registry, or filter denial | Check `registry.find(...)` and filter configuration |
| Future cancelled while sample stays active | Callback does not run at expected boundary or worker keeps running | Decide whether measuring Future lifecycle or worker lifecycle; stop where sample is owned |
| Dashboard lacks series | Exporter has not scraped yet or wrong selector | Check exposition endpoint and target health |

## 16. Diagnostic workflow

When a Timer fails to record, proceed in this order:

1. **Identify API type:** does code use `Timer.record(...)` or `Timer.Sample`? If using Sample, locate the `Timer.start(...)` and `sample.stop(...)` pair.
2. **List exit paths:** success, early return, exception, fallback, rejection, cancellation, and async callbacks.
3. **Verify stop points:** every exit path must go through stop exactly once; use `finally` for synchronous work.
4. **Check measurement boundaries:** for Futures, distinguish submit duration, worker processing, and end-to-end.
5. **Check the registry:** confirm the meter with the right name/tags exists and increments count in-process.
6. **Check export:** confirm the Actuator endpoint, Prometheus scrape, and dashboard selector.

Do not start by tweaking scrape intervals or editing dashboards if the count in the registry has not incremented. Those changes cannot fix a sample that was never recorded.

## 17. Guiding principles

Prefer `Timer.record(...)` whenever you can wrap the entire operation in a single block of code. When `Timer.Sample` is needed, create a separate sample per invocation and stop it at a single exit point. For synchronous processing, `finally` is the appropriate place to guarantee every success/exception/early-return branch is recorded. For asynchronous processing, place the stop point in the worker or completion callback matching the measurement goal.

If outcomes need to be categorized, normalize tags to a finite set and pick the target Timer before stopping. Do not store shared samples in singletons or stop the same sample multiple times. Test both success and exceptions with `SimpleMeterRegistry`, use `MockClock` when deterministic durations are needed, and verify the registry count before investigating the exporter. This separates instrumentation lifecycle bugs from scrape or dashboard issues.
