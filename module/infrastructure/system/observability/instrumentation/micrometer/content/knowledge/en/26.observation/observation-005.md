# Manually Managing Start and Stop Across All Execution Paths

Micrometer Observation has a clear lifecycle: create an observation, start it, open a scope when the observation needs to become the current context, record an error if one occurs, and end it with `stop()`. When managing the lifecycle manually, the most important rule is that every observation that has called `start()` must call `stop()` exactly once across all execution paths: normal return, early return, throwing an exception, or ending due to a conditional branch.

The safe pattern is to call `start()` before the processing block, place the work inside `try`, record errors in `catch`, and call `stop()` in `finally`. If downstream code needs the current context, open `Observation.Scope` in try-with-resources and close the scope before stopping the observation. `Scope.close()` and `Observation.stop()` are two distinct operations: closing the scope restores the thread's context; stop ends the observation lifecycle and notifies handlers.

## 1. The Observation Lifecycle

An Observation describes an observable activity, such as processing an order, calling a payment service, or handling a message. The registry connects the observation to handlers that produce metrics, tracing, or other forms of telemetry.

A manual lifecycle typically consists of these steps:

1. Create an observation via `Observation.createNotStarted(...)`.
2. Add low-cardinality or high-cardinality key-values if needed.
3. Call `start()` to begin measurement.
4. Open a scope if downstream code needs to access the current observation via `ObservationRegistry`.
5. Execute the work.
6. If an error occurs, call `error(Throwable)` before finishing.
7. Close the scope to restore the previous context.
8. Call `stop()` exactly once to end the observation.

```mermaid
flowchart TD
    A[Create observation] --> B[Start]
    B --> C[Open scope]
    C --> D[Execute work]
    D --> E{Outcome?}
    E -->|Success| F[Close scope]
    E -->|Error| G[Record error]
    G --> F
    F --> H[Stop exactly once]
```

Not every observation needs to open a scope. A scope is needed when you want the observation to become the current context on the thread, for example so nested instrumentation can find the parent observation. Regardless of whether a scope is opened, an observation that has been started must still be stopped.

## 2. Distinguishing start, openScope, close, and stop

These operations address two different aspects:

| Operation | Effect | Ends the observation? |
| --- | --- | --- |
| `start()` | Starts the lifecycle and notifies handlers of the start event | No |
| `openScope()` | Sets the observation as the current context on the calling thread | No |
| `scope.close()` | Restores the thread's previous observation/context | No |
| `error(Throwable)` | Records an error occurring during the observation | No |
| `stop()` | Ends the lifecycle, notifies handlers of stop, and finishes recording | Yes |

An observation can be started without being in a scope. Conversely, closing a scope does not automatically stop an observation. If you only call `scope.close()` and forget `stop()`, handlers may never receive the completion event and measurement data is not finalized properly.

Similarly, calling `stop()` while a scope is still open ends the observation while its context remains installed on the thread. Always close the scope first and then stop.

## 3. Basic Pattern: start and stop with try/finally

If the work does not need the observation as the current context, a simple pattern can be used:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderProcessor {
    private final ObservationRegistry observationRegistry;

    public OrderProcessor(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public OrderResult process(Order order) {
        Observation observation = Observation.createNotStarted(
                "shop.order.process", observationRegistry);
        observation.lowCardinalityKeyValue("operation", "process");
        observation.start();

        try {
            return doProcess(order);
        } catch (RuntimeException | Error error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }

    private OrderResult doProcess(Order order) {
        // Perform order processing.
        return new OrderResult();
    }
}
```

`finally` executes whether `doProcess()` returns normally, throws an exception, or hits a `return` statement inside a branch within `try`. As a result, the observation is never left behind when control flow exits the method early.

`catch` calls `observation.error(error)` and rethrows the exception to preserve business error behavior. `finally` still runs after the exception is rethrown and invokes `stop()`.

If the method can throw checked exceptions, declare an appropriate `throws` clause and catch both `Exception` and `Error`:

```java
public OrderResult process(Order order) throws Exception {
    Observation observation = Observation.createNotStarted(
            "shop.order.process", observationRegistry).start();
    try {
        return doProcessChecked(order);
    } catch (Exception | Error error) {
        observation.error(error);
        throw error;
    } finally {
        observation.stop();
    }
}
```

Do not catch an exception just to ignore it. If business logic actively handles an error and returns a fallback, you should still record the error on the observation before returning the fallback if that error is part of the outcome that needs to be observed.

## 4. Safely Opening and Closing a Scope

When downstream code needs to obtain the current observation, use `openScope()` inside try-with-resources. The scope is closed automatically when exiting the block, even upon return or exception.

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public OrderResult process(Order order) {
    Observation observation = Observation.createNotStarted(
            "shop.order.process", observationRegistry).start();

    try {
        try (Observation.Scope scope = observation.openScope()) {
            return doProcess(order);
        }
    } catch (RuntimeException | Error error) {
        observation.error(error);
        throw error;
    } finally {
        observation.stop();
    }
}
```

Execution order on success:

1. The observation starts.
2. The scope is opened and the observation becomes the thread's current observation.
3. `doProcess()` runs.
4. Try-with-resources closes the scope and restores the previous context.
5. `finally` calls `stop()`.

When an exception occurs, Java still closes the scope before entering `catch`; then the code records the error, rethrows the exception, and finally calls `stop()`. This block nesting guarantees the scope is not left open and the observation is not left unstopped.

## 5. Handling Early Returns and Multiple Conditional Branches

A common mistake is calling stop at the end of a method instead of inside `finally`:

```java
// Unsafe: early return or exception can skip stop().
Observation observation = Observation.createNotStarted(
        "shop.order.validate", observationRegistry).start();

if (order == null) {
    return ValidationResult.invalid();
}

ValidationResult result = validate(order);
observation.stop();
return result;
```

The `order == null` branch returns before calling stop. If `validate()` throws an exception, stop does not run either.

Consolidate all branches into `try/finally`:

```java
Observation observation = Observation.createNotStarted(
        "shop.order.validate", observationRegistry).start();
try {
    if (order == null) {
        return ValidationResult.invalid();
    }

    return validate(order);
} catch (RuntimeException | Error error) {
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
```

There is no need to call `stop()` on individual return branches. A single termination point in `finally` is easy to inspect and reduces the risk of missing a stop call or calling it twice.

## 6. Recording Exceptions at the Right Time

`Observation.error(error)` records an error in the observation's context. It does not replace `stop()`. Call `error` before `stop` so handlers can process the error when finishing the observation.

```java
Observation observation = Observation.createNotStarted(
        "shop.payment.authorize", observationRegistry).start();

try (Observation.Scope scope = observation.openScope()) {
    return paymentGateway.authorize(command);
} catch (PaymentException error) {
    observation.error(error);
    throw error;
} finally {
    observation.stop();
}
```

In the example, `PaymentException` is recorded and still thrown to the caller. If there are multiple exception types, you can record `RuntimeException | Error` or `Exception | Error` depending on the method signature.

If code catches an error and converts it into a normal business result, decide clearly whether the observation should reflect the technical error that occurred or only the final outcome. For instance, retrying once and succeeding can be represented as an overall successful observation with a child observation for the failed attempt, depending on analysis goals.

## 7. Using Helpers to Reduce Lifecycle Repetition

If multiple methods need the same lifecycle pattern, you can use the utility API `Observation.observe(...)` when it fits the type of work. This API automatically manages part of the lifecycle, helping avoid forgetting stop.

When manual management is strictly required, encapsulate the `start/catch/finally` pattern into a shared helper instead of copying multiple versions with varying orderings. Example synchronous helper:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.function.Supplier;

public final class ObservationRunner {
    private final ObservationRegistry registry;

    public ObservationRunner(ObservationRegistry registry) {
        this.registry = registry;
    }

    public <T> T observe(String name, Supplier<T> action) {
        Observation observation = Observation.createNotStarted(name, registry).start();
        try (Observation.Scope scope = observation.openScope()) {
            return action.get();
        } catch (RuntimeException | Error error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }
}
```

This helper only suits actions that do not declare checked exceptions. If checked exceptions need to be supported, define a separate functional interface with `throws Exception` and declare the helper signature accordingly. Do not silently wrap every checked exception into a runtime exception, because doing so alters the caller's contract.

Do not use a helper to conceal an observation being started on one thread and stopped on another. Synchronous and asynchronous boundaries should be designed separately.

## 8. Nested Observations and Scope Closing Order

A business operation may create a parent observation and multiple child observations. For example, order processing calls inventory and payment. While the parent observation's scope is open, child observations can inherit the parent context according to the registry/handler propagation mechanism.

```java
Observation parent = Observation.createNotStarted(
        "shop.order.process", observationRegistry).start();
try (Observation.Scope parentScope = parent.openScope()) {
    Observation child = Observation.createNotStarted(
            "shop.inventory.check", observationRegistry).start();
    try (Observation.Scope childScope = child.openScope()) {
        inventoryClient.check(order);
    } catch (RuntimeException | Error error) {
        child.error(error);
        throw error;
    } finally {
        child.stop();
    }
} catch (RuntimeException | Error error) {
    parent.error(error);
    throw error;
} finally {
    parent.stop();
}
```

The child observation finishes before the parent observation. The child scope closes before the parent scope thanks to the nested try-with-resources structure. This order allows the context stack to be restored properly.

In real code, avoid repeating the manual pattern too often; helpers or convenience observation APIs can help reduce complexity. Whichever approach is used, each started observation still needs one corresponding stop.

## 9. Managing Lifecycle When Handing Off to Asynchronous Tasks

An Observation's scope is bound to the current execution context, typically a thread-local context. Opening a scope on the submitting thread does not automatically make the observation the current observation on the worker thread. When a task runs asynchronously, context must be propagated via the executor/instrumentation mechanism in use or a scope must be opened on the executing thread.

If you only want to measure task execution time, you can create the observation inside the task and stop it within that same task:

```java
executor.execute(() -> {
    Observation taskObservation = Observation.createNotStarted(
            "shop.order.background", observationRegistry).start();
    try (Observation.Scope scope = taskObservation.openScope()) {
        processOrder(order);
    } catch (RuntimeException | Error error) {
        taskObservation.error(error);
        throw error;
    } finally {
        taskObservation.stop();
    }
});
```

With this approach, the observation starts when the worker actually runs the task, so it measures processing time on the worker. Queue wait time is not included in that observation. If you need to measure queue wait or the total time from submission to completion, design a lifecycle covering that entire span and ensure rejected, cancelled, or discarded task branches also stop the observation.

### 9.1. Do Not Start Before Submission and Only Stop Inside the Task

If you create and start an observation before `executor.execute(...)` yet only call stop in `finally` inside the task, a rejected task may never run; in that case the observation is never stopped. Similarly, an executor with a policy that silently discards tasks can prevent the completion callback from being invoked.

If you need to measure both queue wait and execution in a single observation started at submission time, you need a single lifecycle mechanism handling all outcomes:

- The task executes normally.
- Submission is rejected and throws an exception.
- The task is cancelled before starting.
- The task is discarded by a rejection policy.
- The task finishes with an exception.

Ensure only one branch is allowed to call `stop()`; an atomic completion state can be used when multiple callbacks might race. If only an execution observation is needed, creating the observation inside the task is usually simpler and safer.

## 10. Cancellation, Timeouts, and Callback Completion

For `Future`, `CompletableFuture`, or callback APIs, the completion point may not lie within the original stack frame. Do not close the observation immediately after registering a callback if the goal is to measure the entire asynchronous operation.

Example with `CompletableFuture`:

```java
CompletableFuture<Result> future = CompletableFuture.supplyAsync(() -> {
    Observation observation = Observation.createNotStarted(
            "shop.report.generate", observationRegistry).start();
    try (Observation.Scope scope = observation.openScope()) {
        return generateReport();
    } catch (RuntimeException | Error error) {
        observation.error(error);
        throw error;
    } finally {
        observation.stop();
    }
}, executor);
```

The observation starts inside the supplier and stops when the supplier finishes. If the future is cancelled before the supplier runs, this observation was never created, so no lifecycle is left dangling. If you need to measure time from creating the future until completion or cancellation, create a separate observation for the outer operation and attach a single completion handler to record success/error/cancel and then stop.

When using callbacks, handle both success and failure. With timeouts, determine whether the timeout terminates the operation or only stops the caller from waiting; these two events can be different. Avoid calling `stop()` concurrently in a timeout callback and a completion callback without a mechanism guaranteeing stop happens only once.

## 11. Principles for Guaranteeing Stop Exactly Once

A started observation needs a clear lifecycle owner. That owner is responsible for ending the observation in all circumstances.

Practical principles:

- Call `start()` exactly once per observation instance.
- Place work after start inside a `try` block with a `finally`.
- Record `error()` before `stop()` when an observable error occurs.
- Use try-with-resources to close scopes.
- Close the scope before stopping the observation.
- Do not call stop in both `catch` and `finally`.
- Do not allow a secondary callback or cancel branch to stop an observation that has already ended.
- Do not share one observation instance across multiple independent tasks.
- If multiple callbacks can complete concurrently, use an atomic state to pick a single termination branch.
- Do not start an observation before an operation that can be rejected without a corresponding rejection-handling path.

You can think of the invariant to preserve as:

\[
\text{number of stop calls} = 1
\]

for every observation instance that has been started and managed through its lifecycle to completion. An observation must not be stopped before the measured work completes, and must not be left open after all execution paths have ended.

## 12. Testing start, error, and stop with ObservationHandler

You can register a test handler to count lifecycle events. This test does not require a real metrics or tracing backend:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ManualObservationLifecycleTest {
    @Test
    void stopsObservationWhenActionFails() {
        AtomicInteger starts = new AtomicInteger();
        AtomicInteger errors = new AtomicInteger();
        AtomicInteger stops = new AtomicInteger();

        ObservationRegistry registry = ObservationRegistry.create();
        registry.observationConfig().observationHandler(
                new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStart(Observation.Context context) {
                        starts.incrementAndGet();
                    }

                    @Override
                    public void onError(Observation.Context context) {
                        errors.incrementAndGet();
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        stops.incrementAndGet();
                    }
                });

        assertThatThrownBy(() -> runWithObservation(registry, true))
                .isInstanceOf(IllegalStateException.class);

        assertThat(starts).hasValue(1);
        assertThat(errors).hasValue(1);
        assertThat(stops).hasValue(1);
    }

    private void runWithObservation(
            ObservationRegistry registry, boolean fail) {
        Observation observation = Observation.createNotStarted(
                "test.operation", registry).start();
        try (Observation.Scope scope = observation.openScope()) {
            if (fail) {
                throw new IllegalStateException("test failure");
            }
        } catch (RuntimeException | Error error) {
            observation.error(error);
            throw error;
        } finally {
            observation.stop();
        }
    }
}
```

The test handler verifies `onStart`, `onError`, and `onStop` are invoked the exact expected number of times on the error path. You can add tests for the success path, early returns, and nested scopes. On the success path, `errors` must equal 0 and `stops` still equals 1.

In real projects, use a Micrometer version compatible with Spring Boot. If a test needs to verify meters generated from an observation, register an appropriate observation-to-metrics handler and use `SimpleMeterRegistry`; the handler test above only verifies the lifecycle of the Observation API.

## 13. Common Mistakes

- **Calling `stop()` at the end of a method:** early returns or exceptions bypass the stop statement.
- **Closing only the scope:** the scope is restored, but the observation has not ended.
- **Stopping before closing the scope:** the observation ends while still set as the thread's current observation.
- **Calling stop in both catch and finally:** the same observation is stopped twice.
- **Not calling `error()` before stop:** handlers may not receive error information.
- **Catching an error and ignoring it:** the observation may look successful even though the operation failed.
- **Starting before submit and only stopping inside the task:** rejection or discard prevents the task from running and leaves the observation open.
- **Keeping scope across a thread boundary:** scopes are bound to the current thread and do not automatically propagate to workers.
- **Stopping immediately after registering a callback:** measures registration time instead of asynchronous completion time.
- **Multiple callbacks stopping together:** timeout, cancellation, and completion can race to end the same observation.
- **Sharing an observation instance across multiple tasks:** lifecycles and contexts of independent operations become mixed.

## 14. Manual Lifecycle Management Checklist

- [ ] Create the observation with the appropriate registry.
- [ ] Add low-cardinality key-values before starting if needed.
- [ ] Call `start()` once.
- [ ] Place work after start inside `try/finally`.
- [ ] Open a scope only when current observation is needed.
- [ ] Use try-with-resources to close the scope.
- [ ] Ensure the scope closes before `stop()`.
- [ ] Call `error(Throwable)` before stop when an error occurs.
- [ ] Do not let early returns bypass `finally`.
- [ ] Do not call stop in multiple competing branches.
- [ ] For async, clearly define whether the observation measures submit time, queue wait, or execution.
- [ ] Handle rejection, cancellation, timeout, and discard if the observation starts before the task runs.
- [ ] Test start/error/stop for both success and failure paths.

Manually managing an Observation is safe when each instance has a single lifecycle owner and all execution paths reach the same `stop()` point. Use `finally` to finish the observation, try-with-resources to close the scope, and `error()` to record failures before stopping. For asynchronous tasks, set the observation boundary to match the exact interval to be measured and thoroughly handle rejection, cancellation, and completion so an observation is never left open or stopped twice.
