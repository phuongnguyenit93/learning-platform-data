# Testing Timer.Sample and Duration on Success or Exception Paths

`Timer.Sample` allows starting timing before knowing which target meter will be used. When the operation finishes, the code selects the appropriate `Timer` and calls `sample.stop(timer)`. This is useful when a timer's tags depend on the operation's outcome, such as `outcome=success` or `outcome=failure`.

A good test must verify that both branches record exactly one observation, duration is computed from start to stop, and exceptions still propagate back to the caller. Do not use `Thread.sleep()` to create intervals in unit tests: tests become slow and dependent on the OS scheduler. Use `MockClock` with `SimpleMeterRegistry` to control time deterministically.

## How Does Timer.Sample Work?

`Timer.Sample` stores the start timestamp from the `MeterRegistry`'s clock. When `stop(timer)` is called, Micrometer reads the current time from the clock, computes the elapsed duration, and records one observation into the passed Timer.

~~~mermaid
sequenceDiagram
    participant Test
    participant Sample as Timer.Sample
    participant Clock as MockClock
    participant Timer
    Test->>Sample: start(registry)
    Sample->>Clock: read monotonic time
    Test->>Clock: advance 125 ms
    Test->>Sample: stop(timer)
    Sample->>Clock: read monotonic time
    Sample->>Timer: record elapsed duration
    Timer-->>Test: count=1, totalTime=125 ms
~~~

An important point is that `Timer.Sample` does not choose the meter name or tags itself. The code decides the Timer when stopping the sample. Thus, you can use the operation's result to choose tags without creating multiple samples upfront:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";

try {
    return paymentGateway.authorize(command);
} catch (RuntimeException | Error exception) {
    outcome = "failure";
    throw exception;
} finally {
    sample.stop(registry.timer(
            "payment.processing",
            "outcome", outcome));
}
~~~

In the example, `finally` ensures the sample is stopped on both the normal return branch and the unchecked exception branch. The exception is still rethrown; instrumentation only records duration and does not turn an error into a success result.

## Why Should You Use MockClock?

Measuring real time in tests often produces unstable assertions:

~~~java
long started = System.nanoTime();
Thread.sleep(100);
long elapsed = System.nanoTime() - started;
~~~

Actual time may exceed 100 ms due to machine load, thread scheduling, or clock resolution. If the assertion requires an exact number, the test will fail randomly. If you use an overly wide range, the test struggles to catch duration calculation bugs.

`MockClock` allows tests to actively advance the clock:

~~~java
MockClock clock = new MockClock();
clock.add(Duration.ofMillis(125));
~~~

When the registry uses this clock, `Timer.Sample` measures the exact interval controlled by the test. The test can assert exact `totalTime` without real waiting.

## Creating a Registry with MockClock

`SimpleMeterRegistry` is suitable for unit tests because it keeps meters in memory and needs no export backend. Pass the same `MockClock` into the registry so that samples and timers share the same time source:

~~~java
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.time.Duration;

MockClock clock = new MockClock();
SimpleMeterRegistry registry =
        new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
~~~

Do not create `Timer.Sample` with a clock different from the clock of the registry recording the Timer. Initializing with `Timer.start(registry)` ensures the sample uses the registry's own clock.

## Testing the Success Path

Example of a small service timing payment processing. `Supplier<T>` keeps the example concise because the tested operation only throws unchecked exceptions:

~~~java
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class PaymentMetrics {
    private final MeterRegistry registry;

    public PaymentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(Supplier<T> operation) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return operation.get();
        } catch (RuntimeException | Error exception) {
            outcome = "failure";
            throw exception;
        } finally {
            sample.stop(registry.timer(
                    "payment.processing",
                    "outcome", outcome));
        }
    }
}
~~~

Unit test advancing the clock by 125 ms during the operation:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class PaymentMetricsTest {
    @Test
    void recordsDurationWhenOperationSucceeds() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        PaymentMetrics metrics = new PaymentMetrics(registry);

        String result = metrics.measure(() -> {
            clock.add(Duration.ofMillis(125));
            return "approved";
        });

        Timer timer = registry.get("payment.processing")
                .tag("outcome", "success")
                .timer();

        assertThat(result).isEqualTo("approved");
        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(125.0);

        registry.close();
    }
}
~~~

The test verifies three things:

1. The operation returns its normal result.
2. The Timer has exactly one observation.
3. Total duration equals the exact 125 ms that the test added to `MockClock`.

There is no need to check `max` in this basic test. The goal is to confirm `Timer.Sample` records the right count and elapsed duration.

## Testing the Exception Path

The error path needs to verify that duration is still recorded and the exception is not swallowed. Use `assertThatThrownBy` to check that the exception exits the service:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class PaymentMetricsFailureTest {
    @Test
    void recordsDurationAndRethrowsWhenOperationFails() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        PaymentMetrics metrics = new PaymentMetrics(registry);

        assertThatThrownBy(() -> metrics.measure(() -> {
            clock.add(Duration.ofMillis(80));
            throw new IllegalStateException("gateway unavailable");
        }))
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("gateway unavailable");

        Timer timer = registry.get("payment.processing")
                .tag("outcome", "failure")
                .timer();

        assertThat(timer.count()).isEqualTo(1);
        assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(80.0);

        registry.close();
    }
}
~~~

This test catches a common bug: calling `sample.stop(...)` only before the `return` statement in the success branch. If the operation throws an exception, the timer is never recorded. Placing the stop call in `finally` handles both exit paths.

## Verifying Both Branches Use the Right Tags

After running both tests, we can see the registry has two separate series:

| Series | Count | Total time |
|---|---:|---:|
| `payment.processing{outcome="success"}` | 1 | 125 ms |
| `payment.processing{outcome="failure"}` | 1 | 80 ms |

The `outcome` tag has only two values, keeping cardinality bounded. Do not use exception messages or transaction IDs as tags. If finer error classification is needed, map them to a finite set such as `timeout`, `dependency`, `validation`, or `unexpected`.

If both branches were recorded into the same Timer without an outcome tag, you could still check total count and duration, but dashboards could not distinguish successful latency from failed latency. Choose tags based on actual operational questions, avoiding tags added merely to store every exception detail.

## Testing Checked Exceptions

The `PaymentMetrics.measure(Supplier<T>)` example only accepts operations that throw unchecked exceptions. If the measured API declares checked exceptions, you can create a custom functional interface:

~~~java
@FunctionalInterface
public interface ThrowingSupplier<T> {
    T get() throws Exception;
}
~~~

The service can catch `Exception` and `Error`, record the outcome, and rethrow the exact object:

~~~java
public <T> T measureChecked(ThrowingSupplier<T> operation) throws Exception {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "success";

    try {
        return operation.get();
    } catch (Exception | Error exception) {
        outcome = "failure";
        throw exception;
    } finally {
        sample.stop(registry.timer(
                "payment.processing",
                "outcome", outcome));
    }
}
~~~

Do not wrap every checked exception into a `RuntimeException` just to fit `Supplier`; wrapping can alter the API contract and obscure the exception type callers handle.

## Verifying the Sample Is Stopped Only Once

A `Timer.Sample` should be used as state for a single measurement. The API does not automatically mark a sample as stopped to block subsequent calls; each call to `stop(...)` can record another observation with elapsed time calculated from the same start timestamp. Therefore, calling it twice typically creates duplicate data:

~~~java
Timer.Sample sample = Timer.start(registry);
sample.stop(successTimer);
sample.stop(failureTimer); // Records an additional observation reusing the same elapsed time.
~~~

If you genuinely need to record the same duration into multiple meters, do so intentionally and test each meter's count. For normal flows, pick one target Timer and stop it exactly once in `finally`.

Do not reuse a sample as a field on a singleton service. Multiple requests can run concurrently; each operation must create its own local sample. Keep the sample in a local variable or per-operation state.

## Testing Timer.Sample Directly Without a Service

When you want to test Micrometer behavior in isolation, you can write a short test without a service layer:

~~~java
MockClock clock = new MockClock();
SimpleMeterRegistry registry =
        new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);

Timer.Sample sample = Timer.start(registry);
clock.add(Duration.ofMillis(40));

Timer timer = registry.timer("worker.duration", "outcome", "success");
long stoppedNanos = sample.stop(timer);

assertThat(timer.count()).isEqualTo(1);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(40.0);
assertThat(stoppedNanos).isEqualTo(TimeUnit.MILLISECONDS.toNanos(40));

registry.close();
~~~

The value returned from `sample.stop(timer)` is the elapsed time in nanoseconds. This test is useful for confirming the API and clock; tests through the service in previous sections further verify that application code selects the right outcome and preserves exceptions.

## Recommended Assertions

When writing tests for Timer.Sample, check:

- `count()` increments exactly once per completed operation.
- `totalTime(unit)` matches the exact controlled duration.
- The success branch uses the `outcome=success` tag.
- The exception branch uses `outcome=failure` or the chosen finite error group.
- The exception still reaches the caller with the expected type and message.
- No spurious series appear due to stopping the sample in multiple branches.

Do not only check that the meter exists. A meter can be registered without any observations if the sample was never stopped. Conversely, do not check only count while ignoring totalTime; a bug could stop the timer at the wrong point while count still increments.

## Common Testing Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `count()` is 0 | Sample was not stopped or test queried the wrong tags | Check `finally` and tags on the Timer |
| Duration is 0 | MockClock was not passed to registry or clock was not advanced | Use the same MockClock and call `clock.add(...)` before stop |
| Duration varies across runs | Using `Thread.sleep()` or system clock | Use MockClock |
| Error path has no metric | Stop only placed on the normal return path | Stop in `finally` |
| Exception does not reach caller | Caught without rethrowing or unexpected fallback returned | Rethrow the exception after updating outcome |
| Count increments twice | Stopped the same sample in both catch and finally | Choose a single stop point, typically finally |
| Test cannot find meter | Meter name or tags do not match | Query with the exact name and full tags |
| Tests depend on run order | Using a static or shared registry across tests | Create a new registry per test and close after use |
| Tags create too many series | Using exception message or ID as tag | Use finite outcome values |

## Completion Checklist

- [ ] Test registry uses `MockClock`.
- [ ] `Timer.Sample` is created from that exact registry.
- [ ] Success test advances the clock before the operation completes.
- [ ] Exception test advances the clock and then throws the exception.
- [ ] Both branches stop the sample exactly once.
- [ ] Timer count equals one in each expected series.
- [ ] Total time matches the exact advanced duration.
- [ ] Exception still propagates back to the caller.
- [ ] Outcome tag has a finite set of values.
- [ ] Registry is created fresh and closed after each test.
- [ ] `Thread.sleep()` is not used for synchronization or timing.

## Summary

Testing `Timer.Sample` requires verifying both when it stops and which target Timer is used. Create the sample from the registry, use `MockClock` to control elapsed time, and verify `count` and `totalTime` on both success and exception paths. Placing `sample.stop(...)` in `finally`, choosing low-cardinality outcome tags, and rethrowing exceptions ensure measurements reflect true duration without altering the operation's behavior.
