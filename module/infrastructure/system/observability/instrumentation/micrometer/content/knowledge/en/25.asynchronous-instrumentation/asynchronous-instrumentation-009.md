# Testing Slow Completions, Async Errors, and Cancelled Tasks

## Objectives

In asynchronous processing, a method call typically returns before the actual work completes. A method may return a CompletableFuture or CompletionStage immediately after submitting a task to an executor, invoking an HTTP client, or publishing a message. If you stop a Timer right when the method returns, the metric only measures task submission time, not the time waiting for the result.

To measure asynchronous latency accurately, instrumentation must hold the start state until the stage completes. At the same time, it must distinguish success, error, timeout, and cancellation outcomes. These cases may have the same duration yet carry very different operational meanings.

After this lesson, you will be able to:

- Identify the start and end boundaries of an asynchronous operation.
- Use Timer.Sample to record duration when a CompletionStage completes.
- Classify success, error, timeout, and cancelled with low-cardinality tags.
- Understand the difference between a cancellation signal and background work actually stopping.
- Test slow completions using MockClock without Thread.sleep().
- Avoid double-recording metrics when multiple callbacks or instrumentation layers exist.

## Why does measuring async operations require keeping state until completion?

Consider a remote service call:

~~~java
CompletableFuture<Response> future = client.fetchAsync();
return future;
~~~

The call to fetchAsync() may take only a few milliseconds to build the request and return the future. The response might arrive hundreds of milliseconds or several seconds later. If you wrap that call with Timer.record(), the Timer only measures request initialization time.

Distinguish these time intervals:

| Measurement interval | Starts | Ends | Question answered |
|---|---|---|---|
| Submission latency | Before submitting/calling client | When the future is returned | How long does it take to submit the task? |
| Queue wait | When the task is submitted | When the worker starts running | How long did the task wait in the queue? |
| Execution time | When the worker starts processing | When processing ends | How long did worker processing take? |
| End-to-end async latency | Before initiating the operation | When the stage completes | How long did the caller wait to receive the final result? |

No single measurement interval answers every question. For example, the latency of an asynchronous HTTP call usually needs to include network wait time; callback execution time on a worker is a separate metric.

## Using Timer.Sample and stopping in the completion callback

Timer.Sample stores the start time using MeterRegistry's monotonic clock. You can create a sample before invoking the asynchronous operation and stop it in the callback when the CompletionStage completes.

Simple example:

~~~java
Timer.Sample sample = Timer.start(registry);

CompletionStage<Response> stage = client.fetchAsync();
stage.whenComplete((response, error) -> {
    Timer timer = registry.timer("client.request.duration",
            "client", "catalog");
    sample.stop(timer);
});

return stage;
~~~

The Timer is updated only when the stage completes. While the stage is pending, the Timer's count does not increase. The measured duration is the interval from right before calling the client until the stage signals completion.

Do not use `Timer.record(() -> client.fetchAsync())` for this purpose. The lambda returns as soon as it produces the CompletionStage, leaving the asynchronous wait time outside the measurement.

### Registering the Timer after knowing the outcome

Timer.Sample allows choosing the Timer when stopping the sample. That lets you add an outcome tag based on the final result:

- success: the stage completed normally.
- error: the stage completed exceptionally due to a processing error.
- timeout: the stage completed with TimeoutException.
- cancelled: the stage completed due to CancellationException.

Keep outcome values in a finite set. Do not use exception messages, request IDs, or input data as tags.

## Building an instrumentation wrapper for CompletionStage

The following example measures from the moment the stage-providing function is invoked until the source stage completes. It handles both synchronous exceptions when calling the function and asynchronous errors when the stage completes:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.Objects;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeoutException;
import java.util.function.Supplier;

public final class AsyncOperationMetrics {
    private final MeterRegistry registry;

    public AsyncOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> CompletionStage<T> observe(
            String operation,
            Supplier<? extends CompletionStage<T>> invocation) {
        Timer.Sample sample = Timer.start(registry);

        final CompletionStage<T> source;
        try {
            source = Objects.requireNonNull(
                    invocation.get(),
                    "invocation must return a CompletionStage"
            );
        } catch (RuntimeException | Error exception) {
            stop(sample, operation, classify(exception));
            throw exception;
        }

        source.whenComplete((result, failure) ->
                stop(sample, operation, classify(failure)));

        // Return the source stage without creating an extra dependent stage.
        return source;
    }

    private void stop(Timer.Sample sample, String operation, String outcome) {
        Timer timer = registry.timer(
                "async.operation.duration",
                "operation", operation,
                "outcome", outcome
        );
        sample.stop(timer);
    }

    private static String classify(Throwable failure) {
        if (failure == null) {
            return "success";
        }

        Throwable cause = failure;
        while ((cause instanceof CompletionException
                || cause instanceof ExecutionException)
                && cause.getCause() != null) {
            cause = cause.getCause();
        }

        if (cause instanceof CancellationException) {
            return "cancelled";
        }
        if (cause instanceof TimeoutException) {
            return "timeout";
        }
        return "error";
    }
}
~~~

Usage:

~~~java
CompletionStage<Profile> profile = metrics.observe(
        "profile.load",
        () -> profileClient.loadAsync(profileId)
);
~~~

Using a Supplier allows instrumentation to start the sample before calling the client. If you pass an already-created future, the time before calling observe() will be excluded.

The `whenComplete` callback is attached to the source stage. `whenComplete` returns a dependent stage; the example returns `source` rather than that dependent stage so the caller continues interacting with the exact stage provided by the client. The callback should perform only brief instrumentation work and should not throw exceptions.

A CompletionStage completes only once, so the completion callback records only one observation. Synchronous errors when `invocation.get()` throws take a separate branch and also stop the sample only once. CompletionStage does not define `cancel()`; cancellability depends on the source stage's API. If the source is a CompletableFuture, the caller can cancel that future directly. Do not assume calling `toCompletableFuture()` on every implementation will cancel the underlying computation.

### Keeping tags low-cardinality

The `operation` tag should be a fixed operation name such as profile.load, payment.authorize, or inventory.reserve. The `outcome` tag should take only success, error, timeout, or cancelled.

Do not add the following tags:

- profileId, orderId, or requestId.
- Full URLs or query strings.
- Exception messages.
- Response contents or payloads.

If you need to know the exception type for investigation, log the exception class or put it in traces. If exception classes are well controlled and truly needed for metric analysis, normalize them into a finite group of error categories rather than exporting arbitrary exception names.

## Distinguishing async errors, timeouts, and cancellation

### Async errors

When a stage completes exceptionally, `whenComplete` receives a `Throwable` in the `failure` parameter. With CompletableFuture, the error may be wrapped in CompletionException; when using `get()`, it may also be wrapped in ExecutionException. Unwrap these wrappers to classify the root cause.

Example:

~~~java
CompletableFuture<Response> source = new CompletableFuture<>();

source.completeExceptionally(
        new IllegalStateException("remote service rejected request")
);
~~~

Instrumentation records `outcome=error`. Metrics should not store the exception message as a tag.

### Timeout

`CompletableFuture.orTimeout(...)` completes the future exceptionally with TimeoutException if no result arrives before the deadline:

~~~java
CompletableFuture<Response> source = client.fetchAsync()
        .toCompletableFuture()
        .orTimeout(2, TimeUnit.SECONDS);
~~~

If the observed stage is `source` after applying `orTimeout()`, the callback receives TimeoutException and records `outcome=timeout`.

`completeOnTimeout(value, timeout, unit)` has different semantics: the future completes normally with the fallback value. Instrumentation sees only a successful completion at the CompletionStage level. If a fallback represents a timeout in business terms, record a separate outcome explicitly at the business layer or use a result type that represents a fallback.

### Cancellation

With CompletableFuture, `cancel(...)` completes the future with CancellationException:

~~~java
CompletableFuture<Response> source = client.fetchAsync().toCompletableFuture();

boolean cancelled = source.cancel(true);
~~~

When the source future is cancelled, the `whenComplete` callback receives the cancellation exception and can record `outcome=cancelled`.

However, a cancellation signal does not always mean background work has stopped. CompletableFuture does not directly control the computation producing the result; the `mayInterruptIfRunning` parameter does not guarantee the running thread is interrupted. An HTTP client or other library may have its own request cancellation API.

Therefore, clarify what the metric is measuring:

- If measuring time until the future API reports cancellation, stop the sample when the future completes due to cancel.
- If measuring time until the task genuinely stops, obtain a completion signal from the executor, client, or resource owner after cancellation has taken effect.
- If cancellation only cancels a dependent stage, the source stage may keep running. Attach instrumentation to the exact stage representing the boundary you want to measure.

Do not conclude that the worker has stopped solely from `outcome=cancelled` on a CompletableFuture.

## Avoiding wrong boundaries and double counting

### Starting before or after submission?

If you need end-to-end latency from receiving a request until the result completes, start the sample before calling the client or submitting the task.

If you only need worker processing time, start the sample inside the Runnable/Callable when the worker actually runs. These two metrics answer different questions:

~~~java
import java.util.concurrent.RejectedExecutionException;

Timer.Sample submittedAt = Timer.start(registry);

try {
    executor.execute(() -> {
        Timer.Sample executionStartedAt = Timer.start(registry);
        try {
            processBatch();
        } finally {
            executionStartedAt.stop(registry.timer("batch.execution"));
            submittedAt.stop(registry.timer("batch.end.to.end"));
        }
    });
} catch (RejectedExecutionException rejected) {
    submittedAt.stop(registry.timer(
            "batch.end.to.end", "outcome", "rejected"));
    throw rejected;
}
~~~

This example only illustrates boundaries. In real systems, if you need to measure queue wait separately, stop the submission sample when the worker starts and create another sample for execution. Ensure every success, error, and cancellation branch reaches the right stop point.

### Do not stop the sample in both finally and the callback

A common bug is stopping `Timer.Sample` when the method returns the future, and then stopping it again inside the callback. As a result, a single operation can increment the count twice and record two different durations.

For asynchronous operations, the sample must stop at a single termination point. Synchronous errors before stage creation need a dedicated stop branch; once a stage is created, the stage's callback is responsible for stopping the sample.

### Choosing whenComplete vs. whenCompleteAsync

`whenComplete` typically runs the callback on the thread completing the stage. If the callback only records a Timer, this is a simple choice for recording close to the actual completion time.

`whenCompleteAsync` dispatches the callback to an executor. In that case, the sample is only stopped after the callback is scheduled and executed. The duration may include extra callback queue wait in the executor. If you want to measure callback dispatch time, make that a separate metric; if you only want source operation completion time, avoid accidentally adding callback queue delay.

### Do not hold Observation.Scope across threads

Observation can produce both metrics and tracing through ObservationRegistry. You can start an Observation when the operation begins, call `error(exception)` when the stage fails, and stop it when the stage completes. `DefaultMeterObservationHandler` creates a Timer when the Observation stops and a LongTaskTimer for active observations.

An Observation Scope is bound to the current thread. Do not open a Scope on one thread and leave it open until a callback on another thread. If you need to propagate trace context across asynchronous boundaries, use an appropriate context propagation mechanism and open/close scopes per thread according to their lifecycle.

## Tracking long-running tasks

Timer only records an observation when an operation completes. If you need visibility into tasks still running, use LongTaskTimer:

~~~java
LongTaskTimer longTaskTimer = LongTaskTimer.builder("async.operation.active")
        .tag("operation", "report.generate")
        .register(registry);

LongTaskTimer.Sample activeSample = longTaskTimer.start();
CompletionStage<Report> stage = reportService.generateAsync();

stage.whenComplete((report, failure) -> activeSample.stop());
~~~

LongTaskTimer tracks the elapsed time and count of active tasks before they finish. You can use LongTaskTimer alongside Timer: LongTaskTimer to spot hung or overly long tasks, and Timer to analyze latency after completion.

If `generateAsync()` throws a synchronous exception before returning a stage, you must stop `activeSample` in the catch block and rethrow the exception. Otherwise, LongTaskTimer will continue reporting an active operation even though no stage was created.

If you only use Timer, dashboards have no samples for incomplete tasks. A task hung indefinitely may never increment the count even while consuming resources.

## Using @Timed on methods returning CompletableFuture

Micrometer includes `TimedAspect` to apply `@Timed` to Spring AOP-proxied methods. TimedAspect supports methods returning CompletionStage/CompletableFuture and stops timing when the stage completes, including exceptional completions.

Configuration example:

~~~java
import io.micrometer.core.aop.TimedAspect;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimedConfiguration {
    @Bean
    TimedAspect timedAspect(MeterRegistry registry) {
        return new TimedAspect(registry);
    }
}
~~~

Business method:

~~~java
import io.micrometer.core.annotation.Timed;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class ReportService {

    @Async
    @Timed(value = "report.generate")
    public CompletableFuture<Report> generateAsync() {
        return CompletableFuture.supplyAsync(this::generateReport);
    }

    private Report generateReport() {
        // Generate report.
        return new Report();
    }
}
~~~

TimedAspect requires Spring AOP and the method must be invoked through the proxy. Self-invocation within the same bean can bypass the proxy. Spring Boot does not automatically process `@Timed` on arbitrary methods without the appropriate integration/aspect. Check your application's AOP configuration before relying on the annotation.

`@Timed` is convenient when you only need duration and count. If you need separate tags for success, error, timeout, and cancelled, manual instrumentation with Timer.Sample or Observation expresses the policy more clearly. Avoid measuring the same operation with both TimedAspect and manual Timer callbacks unless you intend to double the count.

## Testing slow completions without sleep

Asynchronous tests should not rely on `Thread.sleep()` because it makes tests slow, flaky, and prone to race conditions. You can keep a CompletableFuture incomplete, advance time with `MockClock`, and then complete the future on demand.

Example testing successful completion after four seconds:

~~~java
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class AsyncOperationMetricsTest {
    @Test
    void recordsDurationOnlyAfterAsyncStageCompletes() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        try {
            AsyncOperationMetrics metrics = new AsyncOperationMetrics(registry);
            CompletableFuture<String> source = new CompletableFuture<>();

            CompletionStage<String> observed =
                    metrics.observe("profile.load", () -> source);

            clock.add(Duration.ofSeconds(4));

            assertThat(registry.find("async.operation.duration")
                    .tag("operation", "profile.load")
                    .timer()).isNull();

            source.complete("ready");

            Timer timer = registry.get("async.operation.duration")
                    .tag("operation", "profile.load")
                    .tag("outcome", "success")
                    .timer();

            assertThat(timer.count()).isEqualTo(1);
            assertThat(timer.totalTime(TimeUnit.SECONDS)).isEqualTo(4.0);
            assertThat(observed).isSameAs(source);
        } finally {
            registry.close();
        }
    }
}
~~~

This test proves the Timer has not been created before the stage completes. After advancing the clock by four seconds and completing the future, the Timer has exactly one observation with a duration of four seconds. No real-time waiting is needed.

## Testing errors, timeouts, and cancellation

The snippets below are additional test methods in the same `AsyncOperationMetricsTest` class from the previous example. They reuse the common imports declared at the top of the testing section.

### Exceptional stage completion

~~~java
@Test
void recordsAsyncFailure() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        AsyncOperationMetrics metrics = new AsyncOperationMetrics(registry);
        CompletableFuture<String> source = new CompletableFuture<>();

        metrics.observe("profile.load", () -> source);
        source.completeExceptionally(
                new CompletionException(new IllegalStateException("failed"))
        );

        Timer timer = registry.get("async.operation.duration")
                .tag("operation", "profile.load")
                .tag("outcome", "error")
                .timer();

        assertThat(timer.count()).isEqualTo(1);
    } finally {
        registry.close();
    }
}
~~~

CompletionException is unwrapped to classify the underlying cause as a normal error. The test verifies only outcome and count; it does not put the exception message into tags.

### Cancelled stage

~~~java
@Test
void recordsCancellationSeparatelyFromFailure() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        AsyncOperationMetrics metrics = new AsyncOperationMetrics(registry);
        CompletableFuture<String> source = new CompletableFuture<>();

        metrics.observe("profile.load", () -> source);
        assertThat(source.cancel(true)).isTrue();

        Timer timer = registry.get("async.operation.duration")
                .tag("operation", "profile.load")
                .tag("outcome", "cancelled")
                .timer();

        assertThat(timer.count()).isEqualTo(1);
    } finally {
        registry.close();
    }
}
~~~

This test verifies cancellation of the source stage itself. It does not prove an external thread or request stopped executing; that requires testing at the API performing the cancellation.

### Timed-out stage

You can test timeout classification without waiting for a real timer:

~~~java
@Test
void recordsTimeoutSeparatelyFromCancellation() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        AsyncOperationMetrics metrics = new AsyncOperationMetrics(registry);
        CompletableFuture<String> source = new CompletableFuture<>();

        metrics.observe("profile.load", () -> source);
        source.completeExceptionally(new TimeoutException("deadline exceeded"));

        Timer timer = registry.get("async.operation.duration")
                .tag("operation", "profile.load")
                .tag("outcome", "timeout")
                .timer();

        assertThat(timer.count()).isEqualTo(1);
    } finally {
        registry.close();
    }
}
~~~

This test simulates the result of `orTimeout()`. A separate integration test can verify the real timeout configuration of the client or CompletableFuture.

### Synchronous error before stage creation

If `invocation` throws an exception before returning a future, instrumentation must also stop the sample:

~~~java
@Test
void recordsSynchronousFailureBeforeStageCreation() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        AsyncOperationMetrics metrics = new AsyncOperationMetrics(registry);

        assertThatThrownBy(() -> metrics.observe(
                "profile.load",
                () -> {
                    throw new IllegalArgumentException("invalid request");
                }
        )).isInstanceOf(IllegalArgumentException.class);

        Timer timer = registry.get("async.operation.duration")
                .tag("operation", "profile.load")
                .tag("outcome", "error")
                .timer();

        assertThat(timer.count()).isEqualTo(1);
    } finally {
        registry.close();
    }
}
~~~

## Reading metrics and diagnosing issues

Assuming the `async.operation.duration` timer has `operation` and `outcome` tags, illustrative Prometheus queries:

### Completion rate by outcome

~~~promql
sum by (operation, outcome) (
  rate(async_operation_duration_seconds_count[5m])
)
~~~

### Average latency of successful operations

~~~promql
sum by (operation) (
  rate(async_operation_duration_seconds_sum{outcome="success"}[5m])
)
/
sum by (operation) (
  rate(async_operation_duration_seconds_count{outcome="success"}[5m])
)
~~~

### Timeout ratio

~~~promql
sum by (operation) (
  rate(async_operation_duration_seconds_count{outcome="timeout"}[5m])
)
/
sum by (operation) (
  rate(async_operation_duration_seconds_count[5m])
)
~~~

Actual metric names depend on the registry's naming conventions and base units. If percentile latencies are needed, enable appropriate histograms and use `histogram_quantile()` over buckets. Do not average per-instance p95 values to infer service-wide p95.

When investigating a slow operation, combine:

- Timer duration to see the time from start until the stage completes.
- LongTaskTimer to see how many tasks are still active and their current elapsed times.
- Timer count by outcome to see error, timeout, and cancellation rates.
- Executor queue metrics to see if tasks are waiting for workers.
- Traces/logs to find the cause of a specific request.

## Common pitfalls

**Stopping Timer when the method returns the future.** That is only submission latency. Stop the sample in the stage's completion callback.

**Starting the sample after the future has been created.** Initialization or submission time is excluded from the measurement. If you need end-to-end latency, start before invocation.

**Measuring only success.** Failing to record errored or cancelled stages skews latency and throughput. Record an outcome for every completion path.

**Lumping timeout with cancellation.** Timeout is exceeding a deadline; cancellation is a cancel signal. The two states need separate tags if dashboards need to distinguish them.

**Assuming cancel means the task has stopped.** CompletableFuture cancellation only changes the future's state; the execution source may continue if no corresponding cancellation mechanism exists.

**Stopping the sample multiple times.** Do not stop in the submit method's finally block and then stop again in the callback. Each operation has only one termination path.

**Using whenCompleteAsync without accounting for queue delay.** Running the callback late adds executor wait time to duration. Choose a lightweight synchronous callback if you want to stop close to when the stage actually completes.

**Using Thread.sleep() in unit tests.** Tests become dependent on CPU scheduling and wall-clock time. Use controllable futures and MockClock.

**Using only Timer for very long-running tasks.** Timer only records samples after completion. Also use LongTaskTimer to observe active tasks.

**Enabling multiple instrumentation layers for the same operation.** TimedAspect, Observation, and manual Timers can all record duration. Pick one metric owner for the boundary or use distinct names for different intervals.

**Putting exception messages or IDs into tags.** Use a fixed set of outcomes; keep diagnostic details in logs or traces.

## Checklist for testing async instrumentation

1. Clearly determine whether the metric measures submission, queue wait, execution, or end-to-end latency.
2. Start Timer.Sample right before the boundary to be measured.
3. Stop the sample when the source stage completes, not when the method returns the future.
4. Handle synchronous errors before a stage is created.
5. Classify success, error, timeout, and cancelled.
6. Unwrap CompletionException/ExecutionException before classifying.
7. Verify whether the cancellation signal actually stops background work.
8. Ensure each operation records only one duration.
9. Keep callbacks lightweight and avoid accidentally measuring callback executor queue delay.
10. Use LongTaskTimer if visibility into incomplete tasks is needed.
11. Test with controllable CompletableFutures and MockClock, without sleep.
12. Keep operation/outcome tags finite in cardinality.
13. Verify histograms, counts, total time, and queries on the backend.

## Conclusion

Asynchronous measurement must track work until it actually signals completion. Timer.Sample lets you carry the start timestamp across thread boundaries and stop inside the CompletionStage callback. Record success, error, timeout, and cancellation alike; understand that CompletableFuture cancellation does not guarantee the background computation has stopped; and stop the sample only once. MockClock combined with controllable futures makes testing slow completions, errors, and cancellations reliable without waiting for real time.

## References

- [Micrometer - Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer.Sample, recording durations, and @Timed support for methods returning CompletableFuture.
- [Micrometer - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): Observation lifecycle, DefaultMeterObservationHandler, Timer, and LongTaskTimer.
- [Micrometer - MockClock API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MockClock.html): controllable clock for testing durations.
- [Java - CompletionStage](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html): semantics of whenComplete and normal/exceptional completion.
- [Java - CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): cancel, orTimeout, completeOnTimeout, and cancellation semantics.
