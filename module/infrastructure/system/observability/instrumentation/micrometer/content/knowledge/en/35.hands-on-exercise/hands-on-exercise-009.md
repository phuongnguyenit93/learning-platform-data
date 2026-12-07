# Measure Asynchronous Operations with Verified Error, Cancellation, and Retry Paths

In this hands-on exercise, you will instrument an asynchronous job implemented with `CompletableFuture`. The job can complete successfully, fail due to a transient error, fail permanently, or be cancelled by the caller. For transient errors, the runner is allowed a bounded number of retries.

The goal is to accurately measure the duration of a single attempt and the whole job, while proving through tests that errors, cancellation, and retries are handled properly. The exercise uses `Timer.Sample` and `MeterRegistry` to measure duration, `Counter` to count attempts/retries/outcomes, `MockClock` to control time, and a simulated retry scheduler so tests do not depend on `sleep`.

## Expected Outcomes

After completing this exercise, you will be able to:

- Measure a `CompletableFuture` from when work starts until the future completes.
- Distinguish the duration of a single attempt from the duration of the whole job.
- Record `success`, `failure`, and `cancelled` using a bounded `outcome` tag set.
- Retry only errors classified as transient and bound the retry count.
- Never retry when an operation is cancelled.
- Propagate cancellation from the result future to the currently running attempt future.
- Verify count, totalTime, retry count, and exceptions using deterministic tests.
- Explain the limitations of `CompletableFuture.cancel(true)` on running work.

## Problem Context

A report generation service calls an asynchronous dependency. The dependency may return a result after some time, throw an error, or be cancelled. Some network errors can be retried; invalid data errors should not be retried.

The runner accepts an operation returning a `CompletableFuture` and coordinates up to N retries after the initial attempt. For example, `maxRetries` equal to 2 means at most 3 attempts:

~~~text
Attempt 1
  ├─ success  → complete job
  ├─ non-retryable failure → complete with error
  ├─ cancelled → cancel job, do not retry
  └─ transient error → wait for retry
                    Attempt 2
                      ├─ success → complete job
                      ├─ final failure → complete with error
                      └─ transient error → may run Attempt 3
~~~

The job has two timing levels:

| Timer | Starts | Ends | Meaning |
|---|---|---|---|
| job.attempt.duration | When an attempt starts | When the attempt succeeds, fails, or is cancelled | Latency of each dependency call |
| job.duration | When the caller starts the job | When the job reaches a final state or is cancelled | End-to-end duration, including retry wait intervals |

The Counters:

| Meter | When incremented | Tags |
|---|---|---|
| job.attempts | Before each operation invocation | No tags needed |
| job.retries | When a retry is successfully scheduled | No tags needed |
| job.completed | When the job reaches a final state | `outcome=success`, `failure`, or `cancelled` |

Do not add attempt number, request ID, exception message, or trace ID as metric tags. Attempt count is already reflected by the Counter; `outcome` has only three bounded values.

## Why Not Measure with Timer.record Around the Async Call?

The code below does not measure actual processing time:

~~~java
timer.record(() -> client.fetchAsync());
~~~

`fetchAsync` usually returns a `CompletableFuture` immediately after submitting work. `Timer.record` stops when the method returns the future, so the measurement mostly captures initialization or submission time, not the time waiting for the dependency to finish.

For asynchronous work, create a `Timer.Sample` before starting and stop the sample inside the completion callback:

~~~java
Timer.Sample sample = Timer.start(registry);
CompletableFuture<Result> source = client.fetchAsync();

source.whenComplete((value, error) -> {
    String outcome = error == null ? "success" : "failure";
    sample.stop(registry.timer(
            "job.attempt.duration",
            "outcome", outcome));
});
~~~

That is the proper endpoint for attempt duration. This exercise expands the example to handle cancellation, synchronous errors when creating the future, and retries.

## Design the Retry Coordination API

Create an abstraction for retry scheduling. The real application uses `ScheduledExecutorService`; tests use a manual scheduler to decide precisely when retries run.

~~~java
import java.time.Duration;

public interface RetryScheduler {
    Cancellable schedule(Runnable task, Duration delay);
}

@FunctionalInterface
public interface Cancellable {
    void cancel();
}
~~~

Place `RetryScheduler` and `Cancellable` in two separate Java files since both are public top-level types. The following examples assume they are in the same package as the runner.

Adapter using a real scheduler:

~~~java
import java.time.Duration;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class ExecutorRetryScheduler implements RetryScheduler {
    private final ScheduledExecutorService executor;

    public ExecutorRetryScheduler(ScheduledExecutorService executor) {
        this.executor = executor;
    }

    @Override
    public Cancellable schedule(Runnable task, Duration delay) {
        ScheduledFuture<?> scheduled = executor.schedule(
                task, delay.toNanos(), TimeUnit.NANOSECONDS);
        return () -> scheduled.cancel(false);
    }
}
~~~

The runner accepts the operation, maximum retries, retry delay, and error-classification predicate. `maxRetries` excludes the initial attempt.

~~~java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.IntFunction;
import java.util.function.Predicate;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class AsyncJobRunner<T> {
    private final MeterRegistry registry;
    private final RetryScheduler retryScheduler;
    private final int maxRetries;
    private final Duration retryDelay;
    private final Predicate<Throwable> retryable;
    private final Counter attempts;
    private final Counter retries;

    private static final class RetryTicket implements Cancellable {
        private final AtomicReference<Cancellable> delegate = new AtomicReference<>();
        private final AtomicBoolean started = new AtomicBoolean();
        private final AtomicBoolean cancelled = new AtomicBoolean();

        void setDelegate(Cancellable scheduled) {
            delegate.set(scheduled);
            if (cancelled.get() && !started.get()) {
                scheduled.cancel();
            }
        }

        boolean tryStart() {
            if (cancelled.get()) {
                return false;
            }
            started.set(true);
            return !cancelled.get();
        }

        @Override
        public void cancel() {
            if (!started.get()) {
                cancelled.set(true);
                Cancellable scheduled = delegate.get();
                if (scheduled != null) {
                    scheduled.cancel();
                }
            }
        }
    }

    public AsyncJobRunner(
            MeterRegistry registry,
            RetryScheduler retryScheduler,
            int maxRetries,
            Duration retryDelay,
            Predicate<Throwable> retryable) {
        if (maxRetries < 0) {
            throw new IllegalArgumentException("maxRetries must be >= 0");
        }
        if (retryDelay.isNegative() || retryDelay.isZero()) {
            throw new IllegalArgumentException("retryDelay must be positive");
        }
        this.registry = Objects.requireNonNull(registry);
        this.retryScheduler = Objects.requireNonNull(retryScheduler);
        this.maxRetries = maxRetries;
        this.retryDelay = retryDelay;
        this.retryable = Objects.requireNonNull(retryable);
        this.attempts = registry.counter("job.attempts");
        this.retries = registry.counter("job.retries");
    }

    public CompletableFuture<T> execute(
            IntFunction<CompletableFuture<T>> operation) {
        Objects.requireNonNull(operation);
        Timer.Sample totalSample = Timer.start(registry);
        CompletableFuture<T> result = new CompletableFuture<>();
        AtomicReference<CompletableFuture<T>> activeAttempt =
                new AtomicReference<>();
        AtomicReference<Cancellable> pendingRetry = new AtomicReference<>();

        result.whenComplete((value, error) -> {
            if (result.isCancelled()) {
                CompletableFuture<T> active = activeAttempt.getAndSet(null);
                if (active != null) {
                    active.cancel(true);
                }
                Cancellable scheduled = pendingRetry.getAndSet(null);
                if (scheduled != null) {
                    scheduled.cancel();
                }
            }

            String outcome = result.isCancelled()
                    ? "cancelled"
                    : error == null ? "success" : "failure";

            totalSample.stop(registry.timer(
                    "job.duration", "outcome", outcome));
            registry.counter("job.completed", "outcome", outcome).increment();
        });

        runAttempt(operation, 1, result, activeAttempt, pendingRetry);
        return result;
    }

    private void runAttempt(
            IntFunction<CompletableFuture<T>> operation,
            int attemptNumber,
            CompletableFuture<T> result,
            AtomicReference<CompletableFuture<T>> activeAttempt,
            AtomicReference<Cancellable> pendingRetry) {
        if (result.isDone()) {
            return;
        }

        attempts.increment();
        Timer.Sample attemptSample = Timer.start(registry);

        CompletableFuture<T> source;
        try {
            source = Objects.requireNonNull(
                    operation.apply(attemptNumber),
                    "operation returned null");
        } catch (RuntimeException | Error error) {
            if (error instanceof CancellationException) {
                attemptSample.stop(registry.timer(
                        "job.attempt.duration", "outcome", "cancelled"));
                result.cancel(false);
            } else {
                attemptSample.stop(registry.timer(
                        "job.attempt.duration", "outcome", "failure"));
                handleFailure(
                        operation, attemptNumber, error,
                        result, activeAttempt, pendingRetry);
            }
            return;
        }

        CompletableFuture<T> measured = measureAttempt(source, attemptSample);
        activeAttempt.set(measured);
        if (result.isCancelled()) {
            measured.cancel(true);
        }

        measured.whenComplete((value, error) -> {
            activeAttempt.compareAndSet(measured, null);
            if (result.isDone()) {
                return;
            }
            if (error == null) {
                result.complete(value);
                return;
            }

            Throwable cause = unwrap(error);
            if (cause instanceof CancellationException) {
                result.cancel(false);
            } else {
                handleFailure(
                        operation, attemptNumber, cause,
                        result, activeAttempt, pendingRetry);
            }
        });
    }

    private CompletableFuture<T> measureAttempt(
            CompletableFuture<T> source,
            Timer.Sample sample) {
        CompletableFuture<T> measured = new CompletableFuture<>() {
            @Override
            public boolean cancel(boolean mayInterruptIfRunning) {
                boolean cancelled = super.cancel(mayInterruptIfRunning);
                if (cancelled) {
                    source.cancel(mayInterruptIfRunning);
                }
                return cancelled;
            }
        };

        measured.whenComplete((value, error) -> {
            String outcome = measured.isCancelled()
                    ? "cancelled"
                    : error == null ? "success" : "failure";
            sample.stop(registry.timer(
                    "job.attempt.duration", "outcome", outcome));
        });

        source.whenComplete((value, error) -> {
            if (error == null) {
                measured.complete(value);
            } else {
                measured.completeExceptionally(unwrap(error));
            }
        });
        return measured;
    }

    private void handleFailure(
            IntFunction<CompletableFuture<T>> operation,
            int attemptNumber,
            Throwable error,
            CompletableFuture<T> result,
            AtomicReference<CompletableFuture<T>> activeAttempt,
            AtomicReference<Cancellable> pendingRetry) {
        if (result.isDone()) {
            return;
        }

        boolean canRetry = attemptNumber <= maxRetries && retryable.test(error);
        if (!canRetry) {
            result.completeExceptionally(error);
            return;
        }

        RetryTicket ticket = new RetryTicket();
        pendingRetry.set(ticket);
        if (result.isDone()) {
            pendingRetry.compareAndSet(ticket, null);
            ticket.cancel();
            return;
        }
        try {
            Cancellable scheduled = retryScheduler.schedule(() -> {
                if (!pendingRetry.compareAndSet(ticket, null)) {
                    return;
                }
                if (!ticket.tryStart()) {
                    return;
                }
                runAttempt(
                        operation, attemptNumber + 1, result,
                        activeAttempt, pendingRetry);
            }, retryDelay);
            ticket.setDelegate(Objects.requireNonNull(scheduled));
            retries.increment();

            if (result.isCancelled()
                    && pendingRetry.compareAndSet(ticket, null)) {
                ticket.cancel();
            }
        } catch (RuntimeException schedulingError) {
            pendingRetry.compareAndSet(ticket, null);
            ticket.cancel();
            result.completeExceptionally(schedulingError);
        }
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

Key points in the runner:

- The overall `Timer.Sample` is created once when the caller invokes `execute`; it stops when `result` reaches a final state.
- Each attempt has its own `Timer.Sample`; the sample stops when the attempt's future completes.
- Synchronous errors when `operation.apply` throws an exception are also recorded into the attempt timer.
- Retries run only when an attempt fails, the retry count has not exceeded `maxRetries`, and the predicate returns `true`.
- Cancellation does not enter the retry branch.
- The returned future tracks the active attempt and cancels that future when the caller cancels `result`.
- A pending retry is also cancelled when `result` is cancelled.
- The `outcome` tag has only `success`, `failure`, and `cancelled`.

In a real application, `operation.apply` should initiate work and return a future quickly. Do not perform blocking I/O inside this call on the request-handling thread.

## Important Limitation of Cancellation

`CompletableFuture.cancel(true)` marks the future as cancelled and forwards the cancel request to the source future in the example. However, `CompletableFuture` does not guarantee interrupting running work in all cases. For instance, a future created with `supplyAsync` does not necessarily stop the computation merely because the caller called `cancel(true)`.

To truly stop the work, the dependency's adapter must support cancellation: aborting HTTP requests, closing streams, cancelling database queries, or checking a cancellation token inside loops. The runner can guarantee the logical job state is cancelled, skip retries, and record the `cancelled` metric; the ability to stop underlying resources depends on the dependency's API.

Do not retry `CancellationException`. If a client uses its own exception to represent cancellation, map it to cancellation before passing it to the retry classifier.

## Manual Scheduler for Deterministic Tests

Tests should not wait for real time to pass for retries to run. A simulated scheduler stores tasks in a queue and runs them only when the test calls `runNext`:

~~~java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.Deque;

public final class ManualRetryScheduler implements RetryScheduler {
    private final Deque<Runnable> tasks = new ArrayDeque<>();

    @Override
    public Cancellable schedule(Runnable task, Duration delay) {
        tasks.addLast(task);
        return () -> tasks.remove(task);
    }

    public int pendingTasks() {
        return tasks.size();
    }

    public void runNext() {
        tasks.removeFirst().run();
    }
}
~~~

This scheduler ignores the delay duration while preserving the decision of whether a retry was scheduled. The test advances `MockClock` itself to simulate attempt duration and wait time. When running the real application, replace this scheduler with `ExecutorRetryScheduler`.

## Prepare Registry and Helpers in Tests

`SimpleMeterRegistry` stores meters in memory; `MockClock` lets tests set elapsed time precisely:

~~~java
import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

MockClock clock = new MockClock();
SimpleMeterRegistry registry =
        new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
ManualRetryScheduler scheduler = new ManualRetryScheduler();
~~~

Create a runner that only retries transient errors:

~~~java
AsyncJobRunner<String> runner = new AsyncJobRunner<>(
        registry,
        scheduler,
        1,
        Duration.ofSeconds(1),
        error -> error instanceof TransientGatewayException);
~~~

With `maxRetries` equal to 1, the maximum total number of attempts is 2. Define the exceptions used in tests:

~~~java
public class TransientGatewayException extends RuntimeException {
    public TransientGatewayException(String message) {
        super(message);
    }
}

public class PermanentJobException extends RuntimeException {
    public PermanentJobException(String message) {
        super(message);
    }
}
~~~

Put each exception class in its own file if declared `public`. The test classes below are also separate test files sharing the same package as the helpers in this exercise.

In each test, create a fresh registry and close it after assertions finish. Do not share a static registry across multiple tests because meter counts and `totalTime` will accumulate across runs.

## Test 1: Successful Attempt

The future is held by the test to control completion timing:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsyncJobRunnerSuccessTest {
    @Test
    void recordsAttemptAndWholeJobDuration() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        ManualRetryScheduler scheduler = new ManualRetryScheduler();
        AsyncJobRunner<String> runner = new AsyncJobRunner<>(
                registry, scheduler, 1, Duration.ofSeconds(1),
                error -> error instanceof TransientGatewayException);

        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> result = runner.execute(attempt -> source);

        clock.add(Duration.ofMillis(120));
        source.complete("report-ready");

        assertThat(result.join()).isEqualTo("report-ready");
        assertThat(registry.get("job.attempts").counter().count()).isEqualTo(1.0);
        assertThat(registry.get("job.retries").counter().count()).isEqualTo(0.0);

        Timer attemptTimer = registry.get("job.attempt.duration")
                .tag("outcome", "success").timer();
        Timer jobTimer = registry.get("job.duration")
                .tag("outcome", "success").timer();

        assertThat(attemptTimer.count()).isEqualTo(1);
        assertThat(attemptTimer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(120.0);
        assertThat(jobTimer.count()).isEqualTo(1);
        assertThat(jobTimer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(120.0);
        assertThat(registry.get("job.completed")
                .tag("outcome", "success").counter().count()).isEqualTo(1.0);

        registry.close();
    }
}
~~~

The test proves that the Timer does not stop when `execute` returns the future. It only records after `source` completes. Both `attemptTimer` and `jobTimer` equal 120 ms because the job has only one attempt and no retry wait time.

## Test 2: Transient Failure Then Successful Retry

The first attempt fails after 40 ms. The test advances another 20 ms to simulate wait time, runs the retry manually, and completes the second attempt after 70 ms:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsyncJobRunnerRetryTest {
    @Test
    void retriesTransientFailureAndMeasuresBothAttempts() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        ManualRetryScheduler scheduler = new ManualRetryScheduler();
        AsyncJobRunner<String> runner = new AsyncJobRunner<>(
                registry, scheduler, 1, Duration.ofSeconds(1),
                error -> error instanceof TransientGatewayException);

        CompletableFuture<String> first = new CompletableFuture<>();
        CompletableFuture<String> second = new CompletableFuture<>();
        AtomicInteger calls = new AtomicInteger();

        CompletableFuture<String> result = runner.execute(attempt ->
                calls.getAndIncrement() == 0 ? first : second);

        clock.add(Duration.ofMillis(40));
        first.completeExceptionally(
                new TransientGatewayException("temporary gateway error"));

        assertThat(result.isDone()).isFalse();
        assertThat(scheduler.pendingTasks()).isEqualTo(1);
        assertThat(registry.get("job.retries").counter().count()).isEqualTo(1.0);

        clock.add(Duration.ofMillis(20));
        scheduler.runNext();
        assertThat(calls.get()).isEqualTo(2);

        clock.add(Duration.ofMillis(70));
        second.complete("done-after-retry");

        assertThat(result.join()).isEqualTo("done-after-retry");
        assertThat(registry.get("job.attempts").counter().count()).isEqualTo(2.0);

        Timer failedAttempt = registry.get("job.attempt.duration")
                .tag("outcome", "failure").timer();
        Timer successfulAttempt = registry.get("job.attempt.duration")
                .tag("outcome", "success").timer();
        Timer totalJob = registry.get("job.duration")
                .tag("outcome", "success").timer();

        assertThat(failedAttempt.count()).isEqualTo(1);
        assertThat(failedAttempt.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(40.0);
        assertThat(successfulAttempt.count()).isEqualTo(1);
        assertThat(successfulAttempt.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(70.0);
        assertThat(totalJob.count()).isEqualTo(1);
        assertThat(totalJob.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(130.0);

        registry.close();
    }
}
~~~

Total job duration is 130 ms: 40 ms for the first attempt, 20 ms waiting for retry, and 70 ms for the second attempt. The total duration across attempts is only 110 ms. The two measurements answer two different operational questions.

## Test 3: Permanent Failures Are Not Retried

Validation or invalid-data errors should not consume additional requests:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsyncJobRunnerPermanentFailureTest {
    @Test
    void doesNotRetryPermanentFailure() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        ManualRetryScheduler scheduler = new ManualRetryScheduler();
        AsyncJobRunner<String> runner = new AsyncJobRunner<>(
                registry, scheduler, 3, Duration.ofSeconds(1),
                error -> error instanceof TransientGatewayException);

        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> result = runner.execute(attempt -> source);

        clock.add(Duration.ofMillis(15));
        source.completeExceptionally(new PermanentJobException("invalid input"));

        assertThatThrownBy(result::join)
                .isInstanceOf(CompletionException.class)
                .hasCauseInstanceOf(PermanentJobException.class);
        assertThat(registry.get("job.attempts").counter().count()).isEqualTo(1.0);
        assertThat(registry.get("job.retries").counter().count()).isEqualTo(0.0);
        assertThat(scheduler.pendingTasks()).isZero();
        assertThat(registry.get("job.attempt.duration")
                .tag("outcome", "failure").timer().count()).isEqualTo(1);
        assertThat(registry.get("job.duration")
                .tag("outcome", "failure").timer().count()).isEqualTo(1);

        registry.close();
    }
}
~~~

The test verifies that the retry classifier decides which errors can be retried. Do not use arbitrary exception classes or messages as metric tags; the classifier uses them strictly inside application logic.

## Test 4: Caller Cancels While an Attempt Is Running

When the caller cancels the job, the runner must cancel the active future, record outcome `cancelled`, and schedule no retry:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsyncJobRunnerCancellationTest {
    @Test
    void cancellationPropagatesAndIsNotRetried() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        ManualRetryScheduler scheduler = new ManualRetryScheduler();
        AsyncJobRunner<String> runner = new AsyncJobRunner<>(
                registry, scheduler, 3, Duration.ofSeconds(1),
                error -> error instanceof TransientGatewayException);

        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> result = runner.execute(attempt -> source);

        clock.add(Duration.ofMillis(25));
        assertThat(result.cancel(true)).isTrue();

        assertThat(result.isCancelled()).isTrue();
        assertThat(source.isCancelled()).isTrue();
        assertThat(registry.get("job.attempts").counter().count()).isEqualTo(1.0);
        assertThat(registry.get("job.retries").counter().count()).isEqualTo(0.0);
        assertThat(scheduler.pendingTasks()).isZero();

        Timer attemptTimer = registry.get("job.attempt.duration")
                .tag("outcome", "cancelled").timer();
        Timer jobTimer = registry.get("job.duration")
                .tag("outcome", "cancelled").timer();
        assertThat(attemptTimer.count()).isEqualTo(1);
        assertThat(attemptTimer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(25.0);
        assertThat(jobTimer.count()).isEqualTo(1);
        assertThat(jobTimer.totalTime(TimeUnit.MILLISECONDS)).isEqualTo(25.0);
        assertThat(registry.get("job.completed")
                .tag("outcome", "cancelled").counter().count()).isEqualTo(1.0);

        registry.close();
    }
}
~~~

This test verifies that cancellation propagates from the result future to the source future in the example. With a real HTTP client or database client, also test the client adapter to ensure the underlying request or query is aborted.

## Test 5: Cancelling While Waiting for Retry

Cancellation must also remove a retry that was scheduled but has not yet run:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.MockClock;
import io.micrometer.core.instrument.simple.SimpleConfig;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class AsyncJobRunnerCancelPendingRetryTest {
    @Test
    void cancelsScheduledRetryWhenCallerCancelsJob() {
        MockClock clock = new MockClock();
        SimpleMeterRegistry registry =
                new SimpleMeterRegistry(SimpleConfig.DEFAULT, clock);
        ManualRetryScheduler scheduler = new ManualRetryScheduler();
        AsyncJobRunner<String> runner = new AsyncJobRunner<>(
                registry, scheduler, 2, Duration.ofSeconds(1),
                error -> error instanceof TransientGatewayException);

        CompletableFuture<String> first = new CompletableFuture<>();
        AtomicInteger calls = new AtomicInteger();
        CompletableFuture<String> result = runner.execute(attempt -> {
            calls.incrementAndGet();
            return first;
        });

        clock.add(Duration.ofMillis(10));
        first.completeExceptionally(new TransientGatewayException("try later"));

        assertThat(scheduler.pendingTasks()).isEqualTo(1);
        assertThat(result.cancel(false)).isTrue();
        assertThat(scheduler.pendingTasks()).isZero();

        // Do not call scheduler.runNext(): the next attempt must not run.
        assertThat(calls.get()).isEqualTo(1);
        assertThat(registry.get("job.attempts").counter().count()).isEqualTo(1.0);
        assertThat(registry.get("job.retries").counter().count()).isEqualTo(1.0);
        assertThat(registry.get("job.completed")
                .tag("outcome", "cancelled").counter().count()).isEqualTo(1.0);

        registry.close();
    }
}
~~~

This test uses a fresh registry and runner. It proves the runner cancels the pending retry task and does not create a new attempt after the job has been cancelled.

## Verify Clock and Meter Identity

`MockClock` must be passed into the very same `SimpleMeterRegistry` used to create `Timer.Sample`. If samples use the system clock while the test advances a different `MockClock`, durations will not match expected values.

Each test should assert at least:

| Assertion | What is protected |
|---|---|
| `job.attempts.count` | Each operation invocation is counted once |
| `job.retries.count` | Only scheduled retries are counted |
| attempt timer count | Each finished attempt produces one observation |
| attempt timer totalTime | Measures the exact duration of attempts |
| job timer totalTime | Includes retry wait time |
| `job.completed` outcome | Records only one final state per job |
| `result.isCancelled` or exception cause | Return behavior remains accurate for the caller |

Timers are selected by name and tags. When a test looks up a meter, specify the exact `outcome` tag. A meter existing with count equal to 0 does not prove the measurement completed.

## Additional Scenarios to Try Yourself

After the main tests pass, extend the exercise with these scenarios:

1. The first attempt throws a `RuntimeException` synchronously before returning a `CompletableFuture`. The attempt timer must still record `failure`.
2. The operation returns `null`. The runner must complete the job with a configuration error rather than leaving the future hanging.
3. Two consecutive transient errors with `maxRetries` equal to 1. There are only two attempts; the second error is the final error.
4. The dependency cancels the source future itself. The result job must also become `cancelled` with no retry.
5. The retry scheduler rejects the task. The job must finish with a scheduling error instead of hanging indefinitely.
6. The caller cancels after the job has already completed. `cancel` must return `false` and create no extra meter observations.
7. Two jobs run concurrently. `Timer.Sample` and retry state must be independent between the two jobs.

These cases help uncover race conditions around active futures, retry tasks, and final completion state. Do not store `Timer.Sample` or an active future in a shared field of a singleton service.

## Extension: Adding Observation or Tracing

This exercise uses `Timer.Sample` to measure asynchronous duration. If you need to create a span for the job, you can add an `Observation` around the logical job, but do not keep `Observation.Scope` open across waiting periods or thread switches. A Scope is bound to the current thread's execution context; opening on one thread and closing on another can corrupt context restoration.

One implementation approach is to store the `Observation` in the logical job's state, open and close short scopes inside each callback where the current Observation is needed, and use Micrometer Context Propagation when context must cross executors or reactive schedulers. Call `observation.error(exception)` for the final error and `observation.stop()` exactly once when the job ends. Retry attempts can have their own child Observations if you need to analyze each dependency call.

Do not create a span for every retry simply because a retry Counter exists. Choose boundaries based on diagnostic questions: one span for the whole job provides an end-to-end view; child spans per attempt show dependency calls and retry wait gaps.

## Completion Criteria

- [ ] Overall timer stops only when the job reaches a final result or is cancelled.
- [ ] Attempt timer stops when each attempt future completes.
- [ ] Synchronous errors when starting an operation are still measured.
- [ ] Transient errors are retried within limits.
- [ ] Permanent errors are not retried.
- [ ] Cancellation does not trigger retries.
- [ ] Cancelling a running job propagates cancellation to the attempt future.
- [ ] Cancelling a job waiting for retry removes the retry task.
- [ ] Final exceptions propagate back to the caller.
- [ ] The `outcome` tag has only `success`, `failure`, and `cancelled`.
- [ ] Tests use `MockClock` and a simulated scheduler, without `Thread.sleep()`.
- [ ] Tests prove job duration includes retry wait time.
- [ ] Per-job state is independent when multiple operations run concurrently.

## Expected Results

For a scenario where one attempt fails after 40 ms, waits 20 ms for retry, and succeeds after 70 ms, the measurements must be:

| Meter | Tag | Count | Total |
|---|---|---:|---:|
| job.attempt.duration | outcome=failure | 1 | 40 ms |
| job.attempt.duration | outcome=success | 1 | 70 ms |
| job.duration | outcome=success | 1 | 130 ms |
| job.attempts | None | 1 series | 2 |
| job.retries | None | 1 series | 1 |
| job.completed | outcome=success | 1 | 1 |

These results demonstrate the difference between dependency attempt duration and the duration the caller waits for the entire job. For cancellation, the outcome must be `cancelled` and retries must not increment. For permanent errors, the final outcome is `failure` and no retry is scheduled.

## References

- [Micrometer Timers and Timer.Sample](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/)
- [Java CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html)

This exercise is complete when metrics accurately reflect both individual attempts and the whole job, and tests prove success, failure, cancellation, and retry behavior. Use `Timer.Sample` to stop measurement in completion callbacks, keep outcome cardinality low, bound retries by error type, and test cancellation on both active attempts and pending retries. When integrating a real dependency, also verify cancellation of underlying I/O because a cancelled `CompletableFuture` state alone does not guarantee the computation has stopped.
