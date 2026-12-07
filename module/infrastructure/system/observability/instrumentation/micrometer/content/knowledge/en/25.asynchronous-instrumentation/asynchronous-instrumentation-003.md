# Timer.Sample Across Multiple Callbacks and Well-Defined Endpoints

In an asynchronous flow, an operation may start on a request thread, pass through multiple callbacks on different executors, and only then complete. If you create and stop a Timer.Sample inside the same synchronous method, the measurement only covers the time that method took to register the work, not the full operation. To measure from the start until the final outcome is determined, create the sample before launching the flow and carry it through to the final terminal callback.

Timer.Sample is an object that can be captured in a closure or operation state. It does not require the completion callback to run on the same thread that created the sample. What matters is choosing the right start point, stopping the sample only once, and clearly defining the meaning of the endpoint under success, exception, timeout, or cancellation.

## Choose timing boundaries before writing code

An asynchronous flow often involves several different intervals:

1. Time from receiving the request to submitting work to the executor.
2. Time the work sits in the queue waiting for a worker.
3. Time the worker actually spends processing.
4. Time waiting on asynchronous callbacks or dependencies.
5. Time from the start until the operation reaches a terminal state.

A single Timer.Sample only answers the question corresponding to the two start/stop points the code selects. For example, if you start before submitting to the executor and stop after the last callback, the metric includes queue wait, processing, and dependency wait time. If you start inside the task when the worker begins running, the metric only measures processing from worker start to terminal completion.

| Measurement goal | Start point | Stop point |
|---|---|---|
| Entire asynchronous workflow | Right before launching the workflow | Final terminal callback |
| Executor wait and processing latency | Before submitting the task | When the task completes |
| Worker execution time | Start of task body on the worker | End of task body |
| A dependency call | Right before calling the dependency | When the dependency future completes |
| Time until the caller receives a result | Before returning the future to the caller | When the final stage completes or is cancelled/timed out per contract |

Do not name a metric processing.duration if the sample actually includes queue wait and time waiting on multiple dependencies. The name and description should accurately describe the measured boundary.

## Timer.Sample can cross threads

Timer.Sample stores the start timestamp to compute elapsed time when stop(Timer) is called. You can create a sample on one thread and close it in a callback executed on another thread. You do not need ThreadLocal to pass the sample between callbacks.

This differs from thread-bound state such as manual timing approaches using local variables or ThreadLocal. In an async flow, callbacks may run on an event loop, common pool, or dedicated executor; holding the sample directly in a closure keeps the link between the operation and the measurement explicit.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant E as Executor
    participant D as Dependency
    participant C as Final callback
    R->>R: Timer.Sample.start()
    R->>E: submit workflow
    E->>D: call async dependency
    D-->>C: completion callback
    C->>C: determine outcome
    C->>C: sample.stop(timer)
~~~

Each operation must have its own sample. Do not share a single Timer.Sample across multiple concurrent requests or workflows. If multiple callback branches can complete an operation, you need a mechanism to ensure only one branch stops the sample.

## Place stop at the final terminal callback

With CompletionStage, you can chain multiple steps with thenApply, thenCompose, or thenCombine, and then attach a whenComplete on the final stage. whenComplete is invoked when that stage completes normally or exceptionally, making it the right place to stop the timer for the entire workflow.

For example, a payment flow consisting of asynchronous authorization, loading a receipt, and building a result:

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.atomic.AtomicBoolean;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class PaymentWorkflow {
    private final MeterRegistry registry;
    private final PaymentGateway gateway;
    private final ReceiptService receipts;

    public PaymentWorkflow(
            MeterRegistry registry,
            PaymentGateway gateway,
            ReceiptService receipts) {
        this.registry = registry;
        this.gateway = gateway;
        this.receipts = receipts;
    }

    public CompletionStage<PaymentResult> execute(PaymentCommand command) {
        Timer.Sample sample = Timer.start(registry);
        AtomicBoolean stopped = new AtomicBoolean();

        try {
            CompletionStage<PaymentResult> terminalStage =
                    gateway.authorizeAsync(command)
                            .thenCompose(receipts::loadAsync)
                            .thenApply(this::toResult);

            return terminalStage.whenComplete((result, error) ->
                    stopOnce(sample, stopped, error));
        } catch (RuntimeException | Error error) {
            // Handle synchronous failure when starting the workflow,
            // before terminalStage is returned.
            stopOnce(sample, stopped, error);
            throw error;
        }
    }

    private void stopOnce(
            Timer.Sample sample,
            AtomicBoolean stopped,
            Throwable error) {
        if (!stopped.compareAndSet(false, true)) {
            return;
        }

        String outcome = classify(error);
        Timer timer = registry.timer(
                "payment.workflow.duration",
                "outcome", outcome);
        sample.stop(timer);
    }

    private String classify(Throwable error) {
        if (error == null) {
            return "success";
        }
        return "failure";
    }

    private PaymentResult toResult(Receipt receipt) {
        return new PaymentResult(receipt);
    }
}
~~~

Timer.start(registry) is called before starting authorization, so the duration covers the entire callback chain. The sample is captured in the closure of whenComplete; the callback may run on a different thread from the thread calling execute(...).

AtomicBoolean protects the stop point if the code later adds a competing termination path, such as a separate timeout handler or cancellation handler. On a single terminal CompletionStage, the completion callback is already invoked only once; the guard makes the workflow invariant explicit when multiple terminal sources coordinate. compareAndSet ensures only one branch wins and records one observation.

The registry.timer(...) call uses an outcome tag with a finite set of values. Do not include exception messages, request IDs, payment IDs, or command contents in tags. You can extend classify(...) to distinguish success, failure, timeout, and cancelled, provided the values remain controlled.

## Handling asynchronous exceptional completion

When a stage in the chain throws an exception or returns a failed stage, the final stage completes exceptionally. whenComplete((result, error) -> ...) is still invoked with a non-null error; thus the sample is still stopped.

Simplified example:

~~~java
CompletionStage<PaymentResult> terminalStage =
        gateway.authorizeAsync(command)
                .thenCompose(receipts::loadAsync)
                .thenApply(this::toResult);

return terminalStage.whenComplete((result, error) -> {
    Timer timer = registry.timer(
            "payment.workflow.duration",
            "outcome", error == null ? "success" : "failure");
    sample.stop(timer);
});
~~~

whenComplete preserves the previous stage's result or exception if the callback does not throw a new exception. This is usually the right choice when you only want to record metrics without altering the workflow outcome. handle(...) or exceptionally(...) can turn an error into a fallback result; if you use them, you must decide whether the sample ends before or after recovery depending on the business definition of success.

If gateway.authorizeAsync(...) throws an exception synchronously before returning a stage, no whenComplete is registered. Therefore, if the API can fail synchronously at launch time, catch the synchronous error and stop the sample as in the execute(...) example above.

## Distinguishing timeout, cancellation, and actual work completion

A timeout or cancellation can complete a CompletionStage, but it does not always mean the background work has stopped:

- **Timeout:** the future is completed exceptionally after a deadline. The underlying task may still be running if the library cannot cancel it.
- **Cancellation:** the future signals CancellationException. Some APIs propagate the cancellation signal to the task, while others only change the future's state.
- **Completion:** the operation returns its final result or final exception according to contract.

If the metric measures the latency experienced by the caller, stopping when the future times out or is cancelled makes sense because that is when the caller receives a terminal state. If the metric measures how long the worker actually runs, you must stop inside the worker when the task truly finishes, even if the caller timed out earlier.

Do not use the same timer to mix these two meanings. You can have two separate meters:

| Metric | Scope |
|---|---|
| payment.workflow.duration | Time from receiving the workflow until the future returns a terminal state to the caller |
| payment.worker.execution.duration | Time the worker actually executes the task |

If you add a timeout with orTimeout(...), attach whenComplete after applying the timeout to measure time until the terminal signal. Verify whether the future API and dependency library cancel the underlying work; do not infer this solely from the future timing out.

## Classifying errors without creating high cardinality

When you need to distinguish outcomes, use a small, stable set of values. You can unwrap CompletionException or ExecutionException to identify the root cause:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeoutException;

private String classify(Throwable error) {
    if (error == null) {
        return "success";
    }

    Throwable cause = error;
    while ((cause instanceof CompletionException
            || cause instanceof ExecutionException)
            && cause.getCause() != null) {
        cause = cause.getCause();
    }

    if (cause instanceof TimeoutException) {
        return "timeout";
    }
    if (cause instanceof CancellationException) {
        return "cancelled";
    }
    return "failure";
}
~~~

The outcome tag here has only four values. Do not use the full exception class name as a tag if the system has many custom exceptions or exceptions that can vary by input. If you need detailed root-cause analysis, use logs or traces; metrics can keep a finite group of errors such as timeout, cancelled, validation, and dependency.

## Multiple callbacks or parallel branches

When a workflow has multiple sequential callbacks, attach whenComplete only after the last stage. Do not stop on every thenApply or thenCompose, as doing so could stop the same sample multiple times or measure only part of the workflow.

For two parallel branches, use a combining stage such as CompletableFuture.allOf(...), then stop the sample on the combined stage:

~~~java
import java.util.concurrent.CompletableFuture;

import io.micrometer.core.instrument.Timer;

Timer.Sample sample = Timer.start(registry);

CompletableFuture<Customer> customerFuture =
        customerClient.loadAsync(customerId);
CompletableFuture<Balance> balanceFuture =
        accountClient.loadBalanceAsync(customerId);

CompletableFuture<AccountView> terminal =
        CompletableFuture.allOf(customerFuture, balanceFuture)
                .thenApply(ignored -> new AccountView(
                        customerFuture.join(),
                        balanceFuture.join()));

return terminal.whenComplete((view, error) -> {
    Timer timer = registry.timer(
            "account.view.workflow.duration",
            "outcome", error == null ? "success" : "failure");
    sample.stop(timer);
});
~~~

allOf represents the point where both branches have completed. If one branch fails, the combined stage completes exceptionally; whenComplete still stops the sample. Here join() is called after allOf finishes, so the child futures are already terminal; in other code flows, avoid calling join() on threads that could be blocked unnecessarily.

If you only need to measure a specific branch, attach a dedicated sample to that branch. Do not use one shared sample and stop it on the first callback while the other branch is still running.

## Setting boundaries when retries are present

If a workflow retries a dependency multiple times, a sample started before the whole workflow measures the total time including retries and backoff. This is usually the latency the caller experiences. If you want to know how long each dependency call takes, create a separate Timer for each attempt.

~~~java
private CompletionStage<Authorization> authorizeAttempt(
        PaymentCommand command) {
    Timer.Sample attempt = Timer.start(registry);
    try {
        return gateway.authorizeAsync(command)
                .whenComplete((value, error) -> {
                    Timer timer = registry.timer(
                            "payment.gateway.attempt.duration",
                            "outcome", error == null ? "success" : "failure");
                    attempt.stop(timer);
                });
    } catch (RuntimeException | Error error) {
        attempt.stop(registry.timer(
                "payment.gateway.attempt.duration",
                "outcome", "failure"));
        throw error;
    }
}
~~~

The workflow timer and attempt timer answer two different questions. Do not add up attempt durations with workflow duration because the workflow already includes the attempts and the wait time between them.

## Callbacks must be lightweight and free of side effects

The callback that stops the timer should execute quickly. Avoid calling a database, writing files, sending network requests, or waiting on another future inside the callback just to complete instrumentation. If the callback blocks, it can slow down the executor or event loop completing the operation.

Stopping the timer should be the last or nearly last action in the terminal callback. If business post-processing is needed, decide the measurement boundary:

- If you want to measure until the dependency returns a result, stop before the post-processing step.
- If you want to measure the entire workflow including post-processing, stop after the post-processing stage completes.
- If you want both, create two metrics with clear names and boundaries.

Do not let the callback re-record business state or alter results solely for metrics. Instrumentation should observe the execution flow, not become a new business-processing branch.

## Tasks that never complete

Timer.Sample is only recorded into a Timer when stop(...) is called. If a future hangs and never completes, the sample produces no observation; no running timer is automatically exported just because a sample was created.

To guarantee an endpoint, the workflow needs an explicit timeout or cancellation policy. If you want to track how many tasks are still running and their current duration before completion, consider LongTaskTimer for the active state. You can combine:

- Timer to record durations after the operation reaches a terminal state.
- LongTaskTimer to observe the number of currently running tasks and their current active duration.

The two meters serve different goals. Stop LongTaskTimer.Sample when the task actually finishes; if the caller times out while the worker keeps running, choose the stop point based on worker state rather than the caller's future.

## Testing samples across multiple callbacks

Tests should prove that the sample is not recorded when intermediate callbacks complete, and that there is only one observation once the terminal stage finishes:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsyncTimerTest {
    @Test
    void stopsOnlyAfterTheTerminalStageCompletes() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        CompletableFuture<Integer> source = new CompletableFuture<>();

        Timer.Sample sample = Timer.start(registry);
        CompletionStage<Integer> terminal = source
                .thenApply(value -> value + 1)
                .thenApply(value -> value * 2)
                .whenComplete((value, error) -> {
                    Timer timer = registry.timer(
                            "workflow.duration",
                            "outcome", error == null ? "success" : "failure");
                    sample.stop(timer);
                });

        Timer timer = registry.get("workflow.duration")
                .tag("outcome", "success")
                .timer();
        assertThat(timer.count()).isZero();

        source.complete(3);

        assertThat(terminal.toCompletableFuture().join()).isEqualTo(8);
        assertThat(timer.count()).isEqualTo(1);

        registry.close();
    }
}
~~~

The test uses an incomplete future to control callback timing. Before source.complete(...), the Timer has no observations. After the callback chain completes, the Timer has exactly one observation. To test exceptions, call completeExceptionally(...) and verify the outcome=failure series has a count of one.

When testing timeout or cancellation, verify the metric is recorded according to the chosen definition: caller terminal or worker terminal. Do not rely on short Thread.sleep(...) calls to guess whether callbacks ran; use explicit future completion or latches with clear timeouts.

## Common pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| Timer only measures task submission time | Sample is stopped right after the executor accepts the task | Hold the sample until the terminal callback |
| Duration is much larger than worker run time | Sample started before queue wait or includes backoff/dependencies | Rename or split metrics by boundary |
| One operation increments count multiple times | Stopped in multiple callbacks or multiple terminal handlers | Keep a single stop point; use a guard if multiple terminal paths exist |
| Exceptions are not measured | Stopped only in a success callback like thenApply | Attach whenComplete to the final stage |
| Synchronous launch failures are not measured | API throws an exception before returning a CompletionStage | Catch errors around workflow creation and stop the sample |
| Timeout recorded but worker still running | Future timeout does not cancel the underlying task | Measure caller latency and worker execution separately |
| Metric has no observations | Future never reaches a terminal state so sample is never stopped | Set timeout/cancel policies or monitor active tasks with LongTaskTimer |
| High tag cardinality | Using exception messages, request IDs, or task IDs as tags | Use a finite outcome set and move details to logs/traces |
| Callback slows down the event loop | Performing I/O or heavy work inside whenComplete | Keep instrumentation callbacks short and non-blocking |

## Implementation checklist

- [ ] Decided whether the metric measures the full workflow, queue wait, worker execution, or a dependency attempt.
- [ ] Timer.Sample is created right before the chosen start point.
- [ ] Sample is held in the operation's closure/state, not shared across operations.
- [ ] Stopped only at the final terminal stage of the measured boundary.
- [ ] Both success and exceptional completion go through the stop point.
- [ ] Synchronous errors before stage creation are also handled.
- [ ] Timeout and cancellation have clear semantics for caller vs. worker.
- [ ] Multiple terminal paths use a guard to stop only once.
- [ ] The outcome tag has a finite set of values.
- [ ] Callbacks perform no I/O or blocking work.
- [ ] Tests confirm no recording occurs before terminal completion and only one observation is recorded afterward.
- [ ] Potentially hanging tasks are managed with timeouts or an appropriate active metric.

Timer.Sample can be carried across multiple callbacks and stopped on a different thread than the one where it started. Metric accuracy depends on choosing the right boundary and stopping the sample exactly once when the operation reaches its defined terminal state. For success, exception, timeout, and cancellation, decide clearly whether you are measuring caller experience or actual worker runtime; if both questions matter, use two separate metrics instead of mixing them into a single duration.
