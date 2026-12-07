# Measuring CompletableFuture Across Completion, Error, and Cancellation Paths

An asynchronous task can end in several ways: completing successfully, completing with an exception, or being cancelled. When using Micrometer to measure duration, all three paths must stop the same `Timer.Sample`; if you only record on the success path, failures and cancellations vanish from your statistics.

With `CompletableFuture`, you can attach a `whenComplete` callback to observe the final state. This callback is invoked exactly once when the future completes, regardless of whether the result is a value or an exception. From there, the application classifies the outcome into a small set of tags such as `success`, `error`, `cancelled`, and `timeout`, and records the duration on the corresponding Timer.

This lesson focuses on manual instrumentation at asynchronous boundaries. This approach fits when you need control over tags, cancellation handling, or measuring a specific pipeline without depending on AOP.

## 1. The three terminal paths of CompletableFuture

A CompletableFuture transitions to a terminal state only once. Common completion paths:

| Path | How it completes | What the callback receives |
|---|---|---|
| Success | `complete(value)`, supplier returns a value | `value != null` or possibly null; `error == null` |
| Error | `completeExceptionally(error)`, supplier throws an exception | `error != null` |
| Cancellation | `cancel(...)` | `error` is typically `CancellationException` |

Some APIs like `orTimeout(...)` complete the future exceptionally with `TimeoutException`. Since this error is caused by a timeout, it should usually have its own outcome to distinguish it from business or dependency errors.

The key point is that not every path produces a result value. When a future completes exceptionally or is cancelled, the callback is still invoked, with the error parameter holding the termination cause.

## 2. Choosing the right measurement start boundary

The Timer should start at the point matching the operational question you need to answer.

| Goal | Start point | End point |
|---|---|---|
| End-to-end time from receiving the request | Before submitting the task | Future completes |
| Executor wait time plus processing time | Before submitting | Future completes |
| Execution time inside the worker | Inside the supplier or worker | Worker completes |
| Duration of a multi-stage pipeline | Before the first stage | Final future completes |

The examples below measure from when the application invokes the asynchronous dependency until the future ends. The measured interval may include queue wait, I/O, and stages chained onto the future.

If you need to measure queue time and processing time separately, create two meters with clear boundaries. Do not interpret end-to-end duration as worker CPU time.

## 3. Using Timer.Sample for an asynchronous operation

`Timer.Sample` lets you start measuring before knowing the target Timer. When the future completes, the application selects the Timer based on the outcome and stops the sample:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

final class OrderMetrics {
    private final MeterRegistry registry;

    OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    Timer.Sample start() {
        return Timer.start(registry);
    }

    void stop(Timer.Sample sample, String outcome) {
        sample.stop(registry.timer(
                "orders.submit.duration",
                "outcome", outcome
        ));
    }
}
~~~

The registry manages meters by name and tags. When calling `registry.timer(...)` again with the same name and outcome, the application retrieves the already-registered meter instead of creating a new time series for every request.

The `outcome` tag has a finite set of values. Do not put order ID, request ID, customer ID, or exception message into tags.

## 4. Attaching the callback for all three paths

Example of a service calling an asynchronous gateway:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeoutException;

final class OrderService {
    private final OrderGateway gateway;
    private final MeterRegistry registry;

    OrderService(OrderGateway gateway, MeterRegistry registry) {
        this.gateway = gateway;
        this.registry = registry;
    }

    CompletableFuture<Receipt> submit(Order order) {
        Timer.Sample sample = Timer.start(registry);
        CompletableFuture<Receipt> operation;

        try {
            operation = gateway.submitAsync(order);
        } catch (RuntimeException | Error error) {
            record(sample, "error");
            throw error;
        }

        if (operation == null) {
            record(sample, "contract_error");
            throw new IllegalStateException(
                    "OrderGateway returned a null CompletableFuture"
            );
        }

        operation.whenComplete((receipt, failure) ->
                record(sample, classify(failure)));

        return operation;
    }

    private void record(Timer.Sample sample, String outcome) {
        Timer timer = registry.timer(
                "orders.submit.duration",
                "outcome", outcome
        );
        sample.stop(timer);
    }

    private static String classify(Throwable failure) {
        if (failure == null) {
            return "success";
        }

        Throwable cause = unwrap(failure);
        if (cause instanceof CancellationException) {
            return "cancelled";
        }
        if (cause instanceof TimeoutException) {
            return "timeout";
        }
        return "error";
    }

    private static Throwable unwrap(Throwable failure) {
        Throwable current = failure;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
~~~

The `whenComplete` callback observes the outcome without altering the success value or actively recovering from the source future's exception. In the example, the service returns the original source future after attaching the callback. Thus, if the caller cancels the returned future, the callback attached to that future receives the cancellation state.

The synchronous exception handling deals with the case where `gateway.submitAsync()` throws before returning a future. If you omit that branch, the sample has started with no callback to stop it.

Never return `null` from an asynchronous API. The example records a dedicated contract outcome and throws an error so the caller recognizes the programming or integration bug.

## 5. Why use whenComplete?

CompletionStage callbacks have different semantics:

| API | On success | On error or cancellation | Purpose |
|---|---|---|---|
| `thenApply` | Invoked | Skips error path | Transform a successful value |
| `exceptionally` | Skipped | Invoked to recover or transform the error | Handle the error path |
| `handle` | Invoked | Invoked | Observe and transform both result and error |
| `whenComplete` | Invoked | Invoked | Observe the final result without actively transforming it |

Measuring duration is an observational side effect. `whenComplete` fits because it runs in both terminal states and preserves the source future's result/error as long as the callback does not throw an exception.

You should not use `thenApply` alone to stop a Timer. When a task fails or is cancelled, `thenApply` does not run and the sample is never recorded.

## 6. Distinguishing errors, cancellation, and timeout

Not every `Throwable` is a business error. Classify by root cause:

- `CancellationException`: the future was cancelled.
- `TimeoutException`: the operation ended due to timeout.
- Other exceptions: the operation ended due to an error.

Some stages wrap the cause in `CompletionException` or `ExecutionException`. The `unwrap` helper strips these wrappers before classifying.

Do not classify by message strings like `"timeout after 2s"` or `"user cancelled"`; messages can change, be localized, or contain dynamic data. Rely on exception types and controlled states.

If the application has multiple business error categories, map them to a small set:

| Cause | Suggested outcome |
|---|---|
| Cancelled by caller | `cancelled` |
| Timed out waiting | `timeout` |
| Dependency rejected or unavailable | `dependency_error` |
| Business processing error | `processing_error` |
| Unclassified error | `error` |

Only add classification dimensions if they support real dashboards or alerts. Each new value multiplies the number of time series by the number of tag combinations.

## 7. Cancellation must happen on the observed future

CompletableFuture can spawn multiple dependent stages:

~~~java
CompletableFuture<Result> source = gateway.callAsync();
CompletableFuture<Result> transformed =
        source.thenApply(this::mapResult);
~~~

If the Timer measures the entire pipeline, attach the callback to `transformed`, as that is the final stage the caller awaits. If the Timer only measures the gateway, attach the callback to `source`.

Cancelling a dependent future does not automatically cancel the upstream future. For example:

~~~java
CompletableFuture<Result> source = gateway.callAsync();
CompletableFuture<Result> dependent =
        source.whenComplete(this::observe);

dependent.cancel(true);
~~~

Cancelling `dependent` does not guarantee `source` is cancelled. A callback attached to `source` only runs when `source` reaches a terminal state. Therefore, determine which future represents the operation to be measured and which future the caller actually has authority to cancel.

In the section 4 example, the callback is attached to `operation` and the service returns `operation` itself. When the caller cancels that object, the cancellation state is observed directly.

If an API intentionally returns a dependent stage, define the cancellation contract clearly: does cancelling the outer stage stop the source work, or only cancel waiting for the result? If cancellation must propagate upstream, the application must implement that policy explicitly.

## 8. cancel(true) does not guarantee the worker has stopped

When calling:

~~~java
future.cancel(true);
~~~

CompletableFuture transitions to the cancelled state and completion callbacks are invoked. The `mayInterruptIfRunning` parameter is not used to control execution inside the CompletableFuture implementation; you should not expect the thread running the supplier to be interrupted. The supplier may keep running if the executor or library does not support a separate cancellation mechanism.

The Timer in this article measures the time until the future is marked cancelled. It does not prove that background work has stopped consuming CPU, connections, or other resources.

If you need to measure the actual worker lifecycle, place instrumentation in the worker or use a LongTaskTimer started when the worker actually runs and stopped in the worker's `finally` block. The two measurements answer different questions:

- Future latency: how long the caller waited before receiving a terminal state.
- Worker duration: how long the background work actually ran.

## 9. Timeout and completeOnTimeout

With `orTimeout`, the future completes exceptionally with TimeoutException:

~~~java
CompletableFuture<Receipt> future = gateway.submitAsync(order)
        .orTimeout(2, TimeUnit.SECONDS);
~~~

If the callback is attached to the future after `orTimeout`, the outcome can be classified as `timeout`.

With `completeOnTimeout`, the future completes normally with a fallback value:

~~~java
CompletableFuture<Receipt> future = gateway.submitAsync(order)
        .completeOnTimeout(fallbackReceipt, 2, TimeUnit.SECONDS);
~~~

The `whenComplete` callback sees only a successful result and cannot automatically tell whether it is a real result or a timeout fallback. If you need a dedicated timeout tag, record the timeout via an explicit signal or use `orTimeout` to represent timeout as an exceptional completion.

When adding a timeout, identify clearly which future is measured. If the Timer is attached to the original future while the caller awaits the timeout-wrapped future, the two termination points may differ.

## 10. Multi-stage pipeline: measure one stage or the whole pipeline?

Suppose an operation has three steps:

~~~java
CompletableFuture<Receipt> pipeline =
        gateway.submitAsync(order)
                .thenCompose(this::loadDetailsAsync)
                .thenApply(this::buildReceipt);
~~~

There are two instrumentation choices:

1. Attach the Timer to the future returned by `gateway.submitAsync` to measure gateway time alone.
2. Attach the Timer to `pipeline` to measure everything from submission until the receipt is built.

Example:

~~~java
Timer.Sample sample = Timer.start(registry);

CompletableFuture<Receipt> pipeline = gateway.submitAsync(order)
        .thenCompose(this::loadDetailsAsync)
        .thenApply(this::buildReceipt);

pipeline.whenComplete((receipt, failure) -> {
    sample.stop(registry.timer(
            "orders.pipeline.duration",
            "outcome", classify(failure)
    ));
});

return pipeline;
~~~

Measuring the final pipeline captures sequential stages and wait times between them. If each stage also has its own Timer, measurements can overlap; do not sum nested durations to infer end-to-end time because wait times would be double-counted.

## 11. One sample must stop only once

Each business invocation needs its own `Timer.Sample`. Do not share a sample across multiple requests, store a sample in a singleton field, or call `stop()` in multiple different callbacks.

Common anti-pattern:

~~~java
future.thenAccept(value -> sample.stop(successTimer));
future.exceptionally(error -> {
    sample.stop(errorTimer);
    return null;
});
future.whenComplete((value, error) -> sample.stop(finalTimer));
~~~

Here multiple callbacks attempt to record the same sample. This can produce multiple recordings or hard-to-interpret data. Choose a single terminal callback:

~~~java
future.whenComplete((value, error) ->
        sample.stop(timerFor(classify(error))));
~~~

CompletableFuture has one terminal state, so a callback attached to the right future runs once. If you also need to increment a counter for cancellation or error, do it in the same callback and ensure each completion increments only one outcome counter.

## 12. Do not alter business outcomes inside measurement callbacks

`whenComplete` returns a new CompletionStage. The callback is attached to the source future; if the callback throws an exception, the dependent stage may complete exceptionally due to the callback error. Therefore, instrumentation code should stay simple and avoid throwing exceptions.

In the section 4 example, the service retains the source future and returns it directly. The dependent stage created by `whenComplete` is only used to perform the observational side effect. If metric-recording callbacks can fail due to configuration or custom code, handle instrumentation errors separately according to application policy so they do not mask business results.

Do not use `handle` to convert all errors into success results just to stop the Timer. Doing so changes the future's contract and can prevent the caller from receiving the original exception.

## 13. Context and the completing thread

The `whenComplete` callback may run on the thread that completes the future. That thread may differ from the thread that created the sample:

- Future already completed when the callback is registered: the callback may run immediately on the registering thread.
- Future completes later on an executor: the callback usually runs on the completing thread.
- Stage completed by an I/O client: the callback may run on the client's I/O management thread.

`Timer.Sample` is passed directly via closure, so there is no need to rely on ThreadLocal to stop the Timer. However, MDC, security context, or tracing context is a separate concern. If the callback needs those contexts, use an appropriate context propagation mechanism rather than assuming they automatically travel across every executor.

Do not perform heavy blocking work inside a completion callback if the callback runs on an event-loop or I/O thread. Record metrics quickly and offload heavy processing to an appropriate executor.

## 14. Tracking pending futures with LongTaskTimer

Timer only records duration when a future completes. A hung future may never appear in Timer counts or percentiles.

If you need to observe the number of active tasks, you can combine LongTaskTimer:

~~~java
LongTaskTimer activeTimer = registry.more()
        .longTaskTimer("orders.submit.active");

LongTaskTimer.Sample active = activeTimer.start();
Timer.Sample completed = Timer.start(registry);

operation.whenComplete((value, error) -> {
    active.stop();
    completed.stop(registry.timer(
            "orders.submit.duration",
            "outcome", classify(error)
    ));
});
~~~

Here:

- LongTaskTimer reflects futures that are still pending and the elapsed time since submission.
- Timer reflects the duration of terminated invocations by outcome.

If a future never completes, LongTaskTimer continues showing it as active until the stage transitions to a terminal state such as success, error, cancellation, or timeout. If cancellation only changes the future state while the worker keeps running, this sample stops with the future; to measure the real worker lifecycle, start and stop a separate LongTaskTimer inside the worker.

## 15. Testing the success path

Use `SimpleMeterRegistry` and a test-controlled future. Do not use `Thread.sleep()` to wait:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeoutException;

import static org.assertj.core.api.Assertions.assertThat;

class AsyncMeasurementTest {
    @Test
    void recordsSuccessOnlyWhenFutureCompletes() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        CompletableFuture<String> future = new CompletableFuture<>();
        Timer.Sample sample = Timer.start(registry);
        Timer successTimer = registry.timer(
                "operation.duration",
                "outcome", "success"
        );

        future.whenComplete((value, error) ->
                sample.stop(registry.timer(
                        "operation.duration",
                        "outcome", classify(error)
                )));

        assertThat(successTimer.count()).isZero();

        future.complete("done");

        assertThat(future.join()).isEqualTo("done");
        assertThat(successTimer.count()).isEqualTo(1);
    }

    private static String classify(Throwable error) {
        if (error == null) {
            return "success";
        }
        Throwable cause = unwrap(error);
        if (cause instanceof CancellationException) {
            return "cancelled";
        }
        if (cause instanceof TimeoutException) {
            return "timeout";
        }
        return "error";
    }

    private static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }
}
~~~

The test verifies that count has not increased while the future is pending and increases after successful completion. Specific durations depend on the clock; if exact duration checks are needed, use Micrometer's MockClock to control time.

## 16. Testing the error path

Complete the future with an exception:

~~~java
@Test
void recordsErrorWhenFutureCompletesExceptionally() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    CompletableFuture<String> future = new CompletableFuture<>();
    Timer.Sample sample = Timer.start(registry);
    Timer errorTimer = registry.timer(
            "operation.duration",
            "outcome", "error"
    );

    future.whenComplete((value, error) ->
            sample.stop(registry.timer(
                    "operation.duration",
                    "outcome", classify(error)
            )));

    future.completeExceptionally(
            new IllegalStateException("dependency unavailable")
    );

    assertThat(errorTimer.count()).isEqualTo(1);
}
~~~

This is an additional test method in the same test class from the previous section. The `classify` helper and imports declared there are reused.

The future remains in an exceptional state; the callback only records metrics. Tests should also verify that callers invoking `join()` still receive `CompletionException` with the appropriate root cause.

## 17. Testing the cancellation path

Cancel the future directly:

~~~java
@Test
void recordsCancellationWhenFutureIsCancelled() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    CompletableFuture<String> future = new CompletableFuture<>();
    Timer.Sample sample = Timer.start(registry);
    Timer cancelledTimer = registry.timer(
            "operation.duration",
            "outcome", "cancelled"
    );

    future.whenComplete((value, error) ->
            sample.stop(registry.timer(
                    "operation.duration",
                    "outcome", classify(error)
            )));

    assertThat(future.cancel(true)).isTrue();
    assertThat(future.isCancelled()).isTrue();

    assertThat(cancelledTimer.count()).isEqualTo(1);
}
~~~

The `classify` helper in section 15 already classifies `CancellationException`. This test verifies direct cancellation of the future. If the application uses multiple dependent stages, test cancellation on the exact stage the Timer is observing.

## 18. Testing timeout

For timeouts, there is no need to wait two real seconds:

~~~java
@Test
void recordsTimeoutAsItsOwnOutcome() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    CompletableFuture<String> future = new CompletableFuture<>();
    Timer.Sample sample = Timer.start(registry);
    Timer timeoutTimer = registry.timer(
            "operation.duration",
            "outcome", "timeout"
    );

    future.whenComplete((value, error) ->
            sample.stop(registry.timer(
                    "operation.duration",
                    "outcome", classify(error)
            )));

    future.completeExceptionally(new TimeoutException("deadline exceeded"));

    assertThat(timeoutTimer.count()).isEqualTo(1);
}
~~~

This is an additional test method in the same test class; the `classify` helper is reused.

This is a unit test for the timeout classification branch. Integration tests for `orTimeout` need to verify the timeout scheduler and actual future are applied properly.

## 19. Testing synchronous errors before a future exists

A method that creates a future can throw an exception before returning:

~~~java
CompletableFuture<Result> start() {
    Timer.Sample sample = Timer.start(registry);
    try {
        CompletableFuture<Result> future = gateway.startAsync();
        future.whenComplete((result, error) ->
                sample.stop(registry.timer(
                        "operation.duration",
                        "outcome", classify(error)
                )));
        return future;
    } catch (RuntimeException | Error error) {
        sample.stop(registry.timer(
                "operation.duration",
                "outcome", "error"
        ));
        throw error;
    }
}
~~~

Tests should verify:

- The synchronous exception is still thrown to the caller.
- The `error` outcome Timer increments exactly once.
- No callback is registered if the gateway has not returned a future.

Do not test only exceptional completion; a synchronous error occurring before the future exists is a separate execution path.

## 20. Checking metrics in Prometheus

A Timer with an `outcome` tag can be exported as count and sum time series. Exact names depend on naming conventions and exporters:

~~~promql
sum by (outcome) (
  rate(orders_submit_duration_seconds_count[5m])
)
~~~

Error rate:

~~~promql
sum(rate(orders_submit_duration_seconds_count{outcome="error"}[5m]))
/
sum(rate(orders_submit_duration_seconds_count[5m]))
~~~

Cancellation rate:

~~~promql
sum(rate(orders_submit_duration_seconds_count{outcome="cancelled"}[5m]))
/
sum(rate(orders_submit_duration_seconds_count[5m]))
~~~

Expressions must handle zero denominators in dashboards or alerts. Inspect the scrape output to confirm actual metric names and labels.

Do not put exception messages into Prometheus labels. If you need to locate a specific error, use trace IDs in traces or structured logs and correlate them with operation-level metrics.

## 21. Common pitfalls

**Recording Timer only on the success branch.** Use `whenComplete` to handle success, error, and cancellation alike.

**Using thenApply to measure all outcomes.** thenApply only runs on success; exceptional and cancellation paths are skipped.

**Using exceptionally to measure everything.** exceptionally only handles errors and can recover results; it does not observe success.

**Ignoring synchronous exceptions.** If the future-creating call throws before returning, the callback is never registered. Record the sample in catch and rethrow the error.

**Failing to classify CancellationException.** Cancellation is often represented as an exceptional completion. Check the root cause before assigning the error outcome.

**Assuming cancel(true) stops the thread.** Cancellation marks the future; the worker may keep running. Measure the worker separately if you need actual run time.

**Attaching the callback to the wrong stage.** To measure the gateway, observe the gateway future; to measure the whole pipeline, observe the final future.

**Cancelling a dependent stage and expecting upstream cancellation.** Cancellation does not automatically propagate upstream across all CompletionStage relationships.

**Stopping the sample in multiple callbacks.** One sample per operation, one terminal callback to avoid multiple recordings.

**Using high-cardinality tags.** Use only finite outcomes and business groups; keep specific identifiers in logs/traces.

**Using Timer to observe pending tasks.** Timer only records upon completion. Use LongTaskTimer or Gauge for active state.

## 22. Implementation checklist

Before taking asynchronous instrumentation to production, verify:

- [ ] Timer starts at the right submission or worker boundary for the measurement goal.
- [ ] One Timer.Sample is created per operation.
- [ ] One terminal callback is attached to the right CompletableFuture.
- [ ] Success is recorded with outcome `success`.
- [ ] Exceptions are recorded with outcome `error` or a finite error group.
- [ ] Cancellation is recorded with outcome `cancelled`.
- [ ] Timeouts are classified separately if operationally required.
- [ ] Synchronous errors before returning the future also stop the sample.
- [ ] The returned future does not have unintended semantic changes.
- [ ] It is clear which future caller cancellation affects.
- [ ] Pipelines are measured at the right final stage or component stage.
- [ ] Callbacks perform no blocking work and do not corrupt business results.
- [ ] Tags do not contain dynamic IDs or messages.
- [ ] Pending futures are tracked with LongTaskTimer/Gauge if needed.
- [ ] Tests cover success, error, cancellation, timeout, and synchronous throw.

## 23. Conclusion

To measure a CompletableFuture completely, start a Timer.Sample at the business boundary and attach a `whenComplete` callback to the future representing the operation. The callback classifies success, error, timeout, or cancellation and stops the sample exactly once. Synchronous failures before a future is returned should be recorded in a separate catch block.

Observe the exact stage the caller waits on, keep in mind that cancelling a dependent future does not automatically cancel upstream stages, and understand that `cancel(true)` does not guarantee the worker has stopped. Timer describes duration until the future's terminal state; LongTaskTimer or Gauge adds visibility into tasks still pending. With finite-value outcome tags and controllable tests, metrics reflect all three terminal paths without altering the asynchronous contract.

## References

- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – MeterRegistry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Java – CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java – CompletionStage](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletionStage.html)
