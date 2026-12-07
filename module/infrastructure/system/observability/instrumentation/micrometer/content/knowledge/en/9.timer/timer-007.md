# Ensuring Measurement Completion on Both Success and Exception Paths

## Objectives

When measuring the processing time of a request or a business operation, the measurement must be recorded whether the operation completes normally or throws an exception. If you only stop the Timer at the end of the success branch, failed executions will lack corresponding latency measurements. Dashboards may then show better processing times than reality, especially when the system is experiencing timeouts or dependency failures.

Micrometer provides two common ways to guarantee a Timer completes:

- Use methods wrapping the execution block such as `Timer.record(Runnable)` or `Timer.recordCallable(...)`. Micrometer automatically records the duration after the execution block finishes, even if that block throws an exception.
- Use `Timer.Sample` when you need control over the start point, end point, or determining tags after knowing the outcome. Place `sample.stop(...)` inside a `finally` block so the measurement stops on every normal exit path.

This lesson explains how to choose between those two approaches, how to preserve exceptions for the calling layer to handle, how to measure asynchronous operations, and how to test to prove both success and failure paths generate observations.

## Why Must a Timer Finish on Every Execution Path?

Suppose a payment service measures the time to call a payment provider. During an interval, the system has:

| Outcome | Count | Average Duration |
|---|---:|---:|
| Success | 900 | 180 ms |
| Timeout | 80 | 3,000 ms |
| Other errors | 20 | 250 ms |

If the Timer is only stopped on the success branch, metrics only reflect 900 executions. The 100 failures vanish from the duration distribution. In that case, p95 and mean latency can appear significantly lower than the time the system actually spent.

A Timer is designed to measure the duration of an operation. Each recording creates an observation containing a duration; the Timer simultaneously tracks `count`, `total time`, and configured distribution statistics. If a call takes three seconds and then throws a timeout, those three seconds are still time the system spent and must be recorded.

It is important to clearly define the scope of the measurement:

- Measure the entire business operation if you want to reflect user wait time, including retries.
- Measure each dependency call if you want to track the latency of individual attempts.
- Measure only successful processing if that is a specific operational question, but give the metric a name and description that make that scope explicit.

Do not mix different definitions into the same Timer.

## Using Timer.record(Runnable) for Synchronous Blocks

When you only need to measure a block of code and do not need to select tags based on the outcome, you can use `Timer.record(Runnable)`:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {
    private final Timer paymentTimer;
    private final PaymentGateway paymentGateway;

    public PaymentService(
            MeterRegistry registry,
            PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
        this.paymentTimer = Timer.builder("business.payment.processing")
                .description("Duration of processing a payment")
                .register(registry);
    }

    public void charge(PaymentCommand command) {
        paymentTimer.record((Runnable) () -> paymentGateway.charge(command));
    }
}
~~~

`Timer.record(Runnable)` executes these steps:

1. Captures the start timestamp from the registry's monotonic clock.
2. Runs the `Runnable`.
3. Inside an internal `finally`, captures the end timestamp and records the duration into the Timer.
4. If the `Runnable` throws a `RuntimeException` or `Error`, the exception continues propagating outward after the duration has been recorded.

Therefore, the following code still records an observation when `paymentGateway.charge(...)` throws an exception:

~~~java
paymentTimer.record((Runnable) () -> {
    throw new IllegalStateException("Payment provider failed");
});
~~~

The exception is still thrown to the calling layer. The Timer only adds the measurement; it does not catch exceptions to turn failures into successful results.

This is a concise approach for synchronous blocks that do not need dynamic tags. If you want to measure a function that returns a result, you can use the `Supplier` overload of `record`. If the function has checked exceptions, use `recordCallable`:

~~~java
public PaymentReceipt charge(PaymentCommand command) throws Exception {
    return paymentTimer.recordCallable(
            () -> paymentGateway.charge(command)
    );
}
~~~

`recordCallable(...)` returns the `Callable`'s result and declares `throws Exception`. When the `Callable` throws an exception, the exception propagates outward after the duration is recorded. Keep the `throws` signature aligned with the application's business API, or translate the exception at the error-handling layer per domain conventions.

## Using Timer.Sample with try/finally

`Timer.Sample` fits when you want direct control over start and end points. The sample stores the start timestamp using the registry's clock; when `stop(timer)` is called, Micrometer computes the duration and records it into the passed-in Timer.

Basic pattern:

~~~java
Timer.Sample sample = Timer.start(registry);
try {
    paymentGateway.charge(command);
} finally {
    sample.stop(paymentTimer);
}
~~~

The `finally` block executes when:

- The `try` block completes normally.
- The `try` block throws a checked exception.
- The `try` block throws a `RuntimeException`.
- The `try` block throws an `Error`.
- The `try` block exits via `return` or `break`.

As a result, `sample.stop(...)` is called on every exit path of the `try` block. Any exception continues propagating outward after `finally` completes.

### Complete Service Example

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {
    private final MeterRegistry registry;
    private final PaymentGateway paymentGateway;

    public PaymentService(
            MeterRegistry registry,
            PaymentGateway paymentGateway) {
        this.registry = registry;
        this.paymentGateway = paymentGateway;
    }

    public PaymentReceipt charge(PaymentCommand command) throws Exception {
        Timer.Sample sample = Timer.start(registry);

        try {
            return paymentGateway.charge(command);
        } finally {
            sample.stop(registry.timer("business.payment.processing"));
        }
    }
}
~~~

Here, returning inside the `try` block does not bypass `finally`. Before the method returns `PaymentReceipt`, `sample.stop(...)` is still called. If `paymentGateway.charge(...)` throws an exception, `finally` still records the duration before the exception propagates to the caller.

Do not place `sample.stop(...)` after the `try` block if an execution path can throw an exception before reaching that statement. That is a common mistake causing failed runs not to be measured.

## Attaching Outcome Tags While Still Guaranteeing Stop

One advantage of `Timer.Sample` is that the target Timer can be chosen at completion time. This is useful when tags depend on an outcome only known after the operation finishes, such as `success`, `timeout`, or `error`.

~~~java
public PaymentReceipt charge(PaymentCommand command) throws Exception {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "success";

    try {
        return paymentGateway.charge(command);
    } catch (PaymentTimeoutException ex) {
        outcome = "timeout";
        throw ex;
    } catch (Exception | Error ex) {
        outcome = "error";
        throw ex;
    } finally {
        sample.stop(registry.timer(
                "business.payment.processing",
                "outcome", outcome
        ));
    }
}
~~~

This pattern has three characteristics:

1. Success keeps `outcome` as `success`.
2. Timeouts are classified as `timeout`; other exceptions or `Error`s are classified as `error`.
3. `finally` always stops the sample and picks the Timer based on the final `outcome`.

The `catch` branches only update the tag and rethrow the exception. They do not swallow errors, return fake results, or alter the error-handling behavior of the calling layer.

Tags must have a bounded set of values. Do not put exception messages, stack traces, request IDs, or host names into tags. If you need details for investigation, log the exception or add it to a trace. Tag design should adhere to the same cardinality rules of the Micrometer module.

### Avoiding Calling Stop Twice

Once you use `finally` to stop the sample, do not also call `sample.stop(...)` inside `catch`:

~~~java
// Incorrect: a single failure can be recorded twice.
Timer.Sample sample = Timer.start(registry);
try {
    paymentGateway.charge(command);
} catch (RuntimeException ex) {
    sample.stop(errorTimer);
    throw ex;
} finally {
    sample.stop(successTimer);
}
~~~

The incorrect snippet above can record two observations for a single failed call: once into `errorTimer` and once into `successTimer`. Choose exactly one `stop` point. If tags depend on the result, update an `outcome` variable inside `catch` and perform the single `stop` call in `finally`.

## Measuring Asynchronous Operations

Another common mistake is measuring a method that only kicks off asynchronous work:

~~~java
timer.record((Runnable) () -> paymentGateway.chargeAsync(command));
~~~

If `chargeAsync(...)` immediately returns a `CompletionStage` or `CompletableFuture`, the Timer above only measures the time to create and return the stage. It does not measure the time spent waiting for the payment provider to finish.

For asynchronous operations, stop the sample when the stage completes:

~~~java
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.CompletionStage;

public CompletionStage<PaymentReceipt> chargeAsync(
        PaymentCommand command) throws Exception {
    Timer.Sample sample = Timer.start(registry);

    try {
        return paymentGateway.chargeAsync(command)
                .whenComplete((receipt, error) -> {
                    String outcome = error == null ? "success" : "error";
                    sample.stop(registry.timer(
                            "business.payment.processing",
                            "outcome", outcome
                    ));
                });
    } catch (Exception | Error ex) {
        // The stage-initiating call failed synchronously before returning.
        sample.stop(registry.timer(
                "business.payment.processing",
                "outcome", "error"
        ));
        throw ex;
    }
}
~~~

`whenComplete(...)` runs when the stage completes normally or completes with an error. If the stage is cancelled and represents cancellation as an exceptional completion, the callback also receives a non-null `error`. The case where calling `chargeAsync(...)` throws a synchronous exception before returning a stage is handled in `catch`, where the sample is also stopped.

This snippet records one observation for the total wait for the result. It does not measure individual internal retries if `paymentGateway` retries on its own. If you need latency per attempt, instrument where each attempt is executed.

If the stage never completes, the callback never runs and the sample is never stopped. Define timeouts, cancellations, and completion policies for asynchronous work. For long-running tasks that can take minutes or hours, consider `LongTaskTimer` to observe active tasks instead of holding a regular Timer across a long lifecycle.

## Mistakes That Prevent Measurements from Completing

### Stopping Only in the Success Branch

~~~java
Timer.Sample sample = Timer.start(registry);
try {
    service.execute();
    sample.stop(timer);
} catch (RuntimeException ex) {
    throw ex;
}
~~~

When `service.execute()` throws an exception, `sample.stop(timer)` is never called. Move the `stop` call into `finally` to cover both paths.

### Swallowing Exceptions to Record Metrics

~~~java
try {
    service.execute();
} catch (Exception ex) {
    log.error("Operation failed", ex);
    // Does not rethrow the exception and does not return a clear error result.
} finally {
    sample.stop(timer);
}
~~~

`finally` finishes the measurement, but `catch` altered business behavior by swallowing the error. Do not catch exceptions just so the Timer can stop. Let exceptions continue to the layer responsible for handling them, or translate them according to the application's contract.

### Stopping the Sample Before Work Actually Completes

With asynchronous APIs, stopping the sample right after receiving a `CompletionStage` only measures initiation time. Register a completion callback and stop the sample in that callback.

### Using Wall-Clock Time

Do not measure durations by subtracting two `Instant.now()` or `LocalDateTime.now()` values. The system clock can be synchronized or adjusted, making the time difference inaccurate. `Timer.Sample` uses the registry's monotonic clock, which is suited for measuring elapsed time.

If measuring manually in Java, use `System.nanoTime()` to take time differences. Do not use `System.currentTimeMillis()` to measure latency.

### Unintentionally Recording Two Timers for One Operation

If you both call `timer.record(...)` and manually create a `Timer.Sample` for the same code block, the same operation can be recorded twice. Choose one mechanism as the primary recording point. Separate Timers can be used across layers if they measure distinct scopes and have clear, descriptive names.

## Testing Success and Exception Paths

Tests must prove two things:

- When the operation succeeds, the Timer's `count` increases by one.
- When the operation throws an exception, `count` still increases by one and the exception still propagates outward.

`SimpleMeterRegistry` is well-suited for unit tests because it requires no backend connection:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class TimerCompletionTest {
    @Test
    void recordsDurationWhenRunnableSucceeds() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            Timer timer = registry.timer("test.operation");

            timer.record(() -> {
                // Operation completes normally.
            });

            assertThat(timer.count()).isEqualTo(1);
        } finally {
            registry.close();
        }
    }

    @Test
    void recordsDurationAndRethrowsWhenRunnableFails() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            Timer timer = registry.timer("test.operation");

            assertThatThrownBy(() -> timer.record((Runnable) () -> {
                throw new IllegalStateException("simulated failure");
            })).isInstanceOf(IllegalStateException.class)
                    .hasMessage("simulated failure");

            assertThat(timer.count()).isEqualTo(1);
        } finally {
            registry.close();
        }
    }
}
~~~

The second test verifies both recording and exception propagation. Checking only `count` without verifying the exception could miss a bug where instrumentation code swallows exceptions.

### Testing Timer.Sample with finally

~~~java
@Test
void sampleIsStoppedWhenOperationThrows() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();
    try {
        Timer timer = registry.timer("test.sample");
        Timer.Sample sample = Timer.start(registry);

        assertThatThrownBy(() -> {
            try {
                throw new IllegalArgumentException("invalid payment");
            } finally {
                sample.stop(timer);
            }
        }).isInstanceOf(IllegalArgumentException.class)
                .hasMessage("invalid payment");

        assertThat(timer.count()).isEqualTo(1);
    } finally {
        registry.close();
    }
}
~~~

This test proves `finally` stops the sample and the original exception still propagates outward. For code with an `outcome` tag, test both the `success` Timer and the `error` Timer to confirm each path increments only the intended meter.

### Testing Asynchronous Paths

For `CompletionStage`, create a `CompletableFuture` in the test and verify:

1. Before the future completes, the Timer's `count` remains 0.
2. When `complete(...)` succeeds, the Timer corresponding to `outcome=success` increments by one.
3. When `completeExceptionally(...)` or `cancel(...)` occurs, the Timer for `outcome=error` increments by one.
4. When the future-initiating method throws a synchronous exception, the Timer is still recorded once.

These tests help detect stopping the Timer too early or failing to stop when a callback errors.

## Choosing the Right Measurement Approach

| Scenario | Recommended Approach | Reason |
|---|---|---|
| Measuring a synchronous `Runnable` | `timer.record(runnable)` | Micrometer automatically records duration after the block finishes |
| Measuring a `Callable` with result and checked exceptions | `timer.recordCallable(callable)` | Returns result and propagates exceptions |
| Selecting tags based on response or outcome | `Timer.Sample` + `try`/`finally` | Picks the target Timer once the operation finishes |
| Multiple return/throw paths | `Timer.Sample` + `finally` | One shared `stop` point for all exit paths |
| `CompletionStage` or `CompletableFuture` | `Timer.Sample` + `whenComplete` | Measures until asynchronous work finishes |
| Very long-running tasks | `LongTaskTimer` | Observes elapsed time of tasks still in progress |

## Checklist for Adding a Timer to an Application

1. Define precisely where the operation starts and ends.
2. Decide whether failed, timed-out, and retried requests should also be measured.
3. Use `Timer.record` or `recordCallable` for simple synchronous blocks.
4. Use `Timer.Sample` when tags or the Timer must be chosen at completion time.
5. With `Timer.Sample`, place `sample.stop(...)` inside `finally` and call it only once.
6. If an `outcome` tag is needed, update its value in `catch` and rethrow the exception.
7. Do not swallow exceptions just to record metrics.
8. For asynchronous operations, stop the sample in the completion callback instead of after initiating the stage.
9. Use a monotonic clock to measure elapsed time.
10. Test success, checked exceptions, runtime exceptions, `Error`, and asynchronous completion.
11. Verify `count` increments by exactly one per operation within the measurement scope.
12. Verify exported metrics and dashboards distinguish outcomes as intended.

## Conclusion

For a Timer to reflect latency accurately, the measurement must complete whether the operation succeeds or fails. For simple synchronous blocks, `Timer.record(Runnable)` and `recordCallable(...)` are clean choices because Micrometer records duration automatically after the execution block completes. When tag control or multiple return/throw paths are needed, use `Timer.Sample` and call `stop` once in `finally`. For asynchronous tasks, stop the sample when the `CompletionStage` finishes. Finally, test both `count` and exception propagation to ensure instrumentation neither skews metrics nor changes business behavior.

## References

- [Micrometer - Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): `record(Runnable)`, `recordCallable`, `wrap`, and `Timer.Sample`.
- [Micrometer - Timer API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Timer.html): API signatures and contracts for duration-recording methods.
- [Micrometer - Observation Components](https://docs.micrometer.io/micrometer/reference/observation/components.html): observation lifecycle and using `Timer.Sample` with `try`/`finally`.
- [Micrometer - Long Task Timer](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html): tracking tasks that are still running.
