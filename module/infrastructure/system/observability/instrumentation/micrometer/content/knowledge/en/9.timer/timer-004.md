# Wrapping Tasks for Timed Execution at a Later Time

In many Java applications, a task is created at one point in time but only executes later: an executor places the task in a queue, a scheduler waits until the trigger time, or a callback is invoked when an asynchronous event occurs. If you only measure the time when creating or registering the task, the measurement does not reflect actual execution time.

Micrometer `Timer` provides `wrap(Runnable)` to create a `Runnable` already wrapped with timing instrumentation. Wrapping does not execute the task immediately. The Timer starts measuring when the wrapper is invoked and stops when the task finishes, even if the task throws an exception. Thus, you can create the wrapper in advance, hand it off to an executor or scheduler, and let it record the duration at execution time.

## Creating a Timer and Wrapping a Runnable

Register a timer first, then use `wrap(...)` to create a timed task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class JobSubmitter {
    private final ExecutorService executor = Executors.newFixedThreadPool(4);
    private final Timer executionTimer;
    private final JobWorker worker;

    public JobSubmitter(MeterRegistry registry, JobWorker worker) {
        this.worker = worker;
        this.executionTimer = Timer.builder("jobs.execution")
                .description("Job execution time")
                .tag("job_type", "reconciliation")
                .register(registry);
    }

    public void submit(Job job) {
        Runnable measuredTask = executionTimer.wrap(() -> worker.process(job));
        executor.submit(measuredTask);
    }

    public void shutdown() throws InterruptedException {
        executor.shutdown();
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    }
}
```

`submit(...)` only creates the wrapper and submits it to the executor. The Timer begins measuring when a worker actually calls `run()`, not when `submit(...)` is called. Time spent waiting in the queue is not included in `jobs.execution`.

A wrapper can be retained and run multiple times. Each invocation of `run()` is an execution and produces a new observation in the timer. If the same `Runnable` is scheduled to run periodically, each completed run increments `count()` by one.

## Wrapping a Task Executed by a Scheduler After a Delay

With `ScheduledExecutorService`, you can create the wrapper beforehand and then schedule it to run:

```java
ScheduledExecutorService scheduler = Executors.newScheduledThreadPool(2);
Timer cleanupTimer = registry.timer("maintenance.cleanup.duration");

Runnable cleanup = cleanupTimer.wrap(() -> cleanupExpiredSessions());

// Run after 30 seconds; timer measures only the actual cleanup execution.
scheduler.schedule(cleanup, 30, TimeUnit.SECONDS);
```

The 30-second delay before the scheduler calls `run()` is not counted in `cleanupTimer`. The Timer measures only from the start of `cleanupExpiredSessions()` until that method finishes. This is usually what you want to measure when evaluating the execution cost of a job.

If you use `scheduleAtFixedRate(...)` or `scheduleWithFixedDelay(...)`, you can pass the same wrapper to the schedule. Each execution is measured individually. Note that an unhandled exception in the task can cause the scheduler to stop subsequent periodic runs per `ScheduledExecutorService` rules; the wrapper records the duration of the failed run, but does not handle errors on behalf of the application.

## Distinguishing Queue Wait Time and Execution Time

An asynchronous task can spend time in two different phases:

- **Queue wait:** from when the application submits the task to the executor until a worker starts running it.
- **Execution duration:** from when the worker starts processing until the task finishes.

`Timer.wrap(Runnable)` measures execution duration. If you also need to observe queue latency, create a `Timer.Sample` upon submission and stop the sample right as the worker begins:

```java
Timer queueWaitTimer = registry.timer("jobs.queue.wait");
Timer executionTimer = registry.timer("jobs.execution");

public void submit(Job job) {
    Timer.Sample queuedAt = Timer.start(registry);

    executor.execute(() -> {
        queuedAt.stop(queueWaitTimer);
        executionTimer.record(() -> worker.process(job));
    });
}
```

Here, `jobs.queue.wait` measures the interval from before calling `execute(...)` until the worker starts; `jobs.execution` measures the processing part. These two measurements answer two different operational questions. If the executor rejects the task or never runs it, the queue wait sample will not be stopped; you should separately measure rejected or cancelled tasks to explain those cases.

Do not fold queue wait into execution duration if your dashboard's goal is to diagnose slowness. When execution duration increases, the worker or processing logic may be slow. When queue wait increases while execution duration remains stable, the executor may lack workers, the queue may be too long, or incoming traffic may exceed processing capacity.

## Using Wrappers with CompletableFuture

For tasks executed asynchronously using `CompletableFuture.runAsync(...)`, a wrapper can be passed directly as a `Runnable`:

```java
Runnable measuredTask = executionTimer.wrap(() -> worker.process(job));

CompletableFuture<Void> result = CompletableFuture.runAsync(
        measuredTask,
        executor);
```

The Timer measures the body of `worker.process(job)` on the executor. It does not measure the time taken to create the `CompletableFuture` or the wait time before the executor runs the task.

In particular, if the wrapped body only initiates an asynchronous call and returns immediately, the timer stops when the initiation call returns, without waiting for underlying I/O or an inner future to complete. For example, wrapping a call to a method returning `CompletableFuture<Response>` with `Timer.wrap(Runnable)` only measures the time to create the future.

If you want to measure from the moment an asynchronous request is sent until the future completes, use `Timer.Sample` and stop it in the completion callback:

```java
Timer.Sample sample = Timer.start(registry);

return remoteClient.sendAsync(request)
        .whenComplete((response, error) -> {
            String outcome = error == null ? "success" : "failure";
            sample.stop(registry.timer(
                    "remote.request.duration",
                    "outcome", outcome));
        });
```

`whenComplete(...)` is invoked when the future finishes, so the sample covers the wait for the response as well. The `outcome` tag has two bounded values. If you need to measure request submission time and response wait time separately, create two measurements with corresponding start and end points.

## Measuring Success and Failure Outcomes

`Timer.wrap(Runnable)` measures the duration each time the wrapper runs and lets exceptions continue propagating to the caller. It does not automatically attach an outcome tag because the timer was already selected when creating the wrapper. If you need to distinguish `success` and `failure`, use `Timer.Sample` to select the timer after the outcome is known:

```java
Runnable measuredTask = () -> {
    Timer.Sample sample = Timer.start(registry);
    String outcome = "success";

    try {
        worker.process(job);
    } catch (RuntimeException exception) {
        outcome = "failure";
        throw exception;
    } finally {
        sample.stop(registry.timer(
                "jobs.execution",
                "outcome", outcome));
    }
};

executor.execute(measuredTask);
```

The `finally` block ensures the timer is stopped for both success and exception branches. The exception is still rethrown so the executor, future, or existing error-handling mechanism is notified. Do not swallow exceptions just to record a timer measurement.

When outcome classification is not needed, `Timer.wrap(...)` is more concise. When tags depend on the result, completion timing, or state determined after the task runs, `Timer.Sample` is more appropriate.

## Each Execution Is an Observation

Suppose a wrapper is created once and executed three times:

```java
Timer timer = registry.timer("batch.run.duration", "batch", "daily");
Runnable measuredBatch = timer.wrap(() -> runBatch());

measuredBatch.run();
measuredBatch.run();
measuredBatch.run();

System.out.println("Executions = " + timer.count()); // 3
```

`count()` equals 3 because the wrapper ran three times. `totalTime(...)` is the sum of the durations of all three runs. `Timer` does not keep only the most recent run's duration. If a run is retried by a scheduler, the retry is also an execution and is recorded separately.

If business requirements dictate counting success only once even though a job may retry, use separate metrics for attempt count and completed results. A task's Timer usually measures every execution, including failed ones; a business success counter only increments once a new result is confirmed. Preventing duplicate processing requires business idempotency mechanisms, not `Timer`.

## Testing Wrappers Without a Backend

`SimpleMeterRegistry` lets you verify that a wrapper records the right count and duration without connecting to a monitoring system:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class TimerWrapTest {
    @Test
    void recordsEachExecutionWhenRunnableIsInvoked() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        Timer timer = registry.timer("test.task.duration");
        AtomicInteger calls = new AtomicInteger();

        Runnable measured = timer.wrap(calls::incrementAndGet);

        assertThat(timer.count()).isZero();

        measured.run();
        measured.run();

        assertThat(calls.get()).isEqualTo(2);
        assertThat(timer.count()).isEqualTo(2);
        assertThat(timer.totalTime(TimeUnit.NANOSECONDS)).isGreaterThanOrEqualTo(0);

        registry.close();
    }
}
```

The example requires imports for `java.util.concurrent.atomic.AtomicInteger` and `java.util.concurrent.TimeUnit`. Asserting `timer.count()` before calling the wrapper proves that creating the wrapper does not execute the task by itself. Two calls to `run()` create two observations. Actual duration depends on the environment, so tests should not require a fixed millisecond value.

With an executor or scheduler, tests should wait for `Future.get(...)`, a latch, or a completion signal before reading `count()`. Reading immediately after `submit(...)` may see the task not yet run and the timer still at 0; that is a valid state rather than a bug in the wrapper.

## Choosing the Right Measurement Boundary

| Goal | Appropriate Measurement Approach | Time Scope |
|---|---|---|
| Measure the body of a deferred Runnable | `timer.wrap(runnable)` | From when `run()` starts until it finishes |
| Measure a single synchronous call | `timer.record(runnable)` | During the `record(...)` call |
| Measure queue wait | `Timer.Sample` on submit, stop when worker starts | From submission until execution begins |
| Measure an entire async call | `Timer.Sample`, stop in `whenComplete(...)` | From dispatch until the future completes |
| Tag by execution outcome | `Timer.Sample` and choose timer at `stop(...)` | According to actual duration and outcome |

Do not wrap the wrong layer. A wrapper around code that only calls `executor.execute(...)` measures task submission time, not the body executing on the worker. A wrapper around code that creates a future measures future creation time, not the time until the future completes. Place the wrapper on the actual `Runnable` or callback representing the unit of work you want to observe.

## Notes on Tags and Task Lifecycle

Timer tags must have a bounded set of values, such as `job_type`, `queue`, or `outcome`. Do not attach job IDs, user IDs, request IDs, or arbitrary file names as tags. If a job has millions of identifiers, use IDs in logs or traces to trace individual executions; metrics should only group by job category.

Do not create a new `Timer` for every submission. Register a timer once with a stable name and tags, then reuse it to wrap tasks. `MeterRegistry` manages meters by identifier; creating many dynamic tag combinations increases cardinality.

For long-running tasks, consider `LongTaskTimer` if you need to observe the number of currently active tasks and the elapsed time of tasks that have not yet finished. `Timer.wrap(...)` records an observation when an execution finishes; a dashboard cannot use that timer to determine the exact number of tasks still running at the current moment.

## Common Mistakes

| Symptom | Common Cause | How to Check |
|---|---|---|
| Timer stays at 0 after creating wrapper | Wrapper has not been invoked | Check whether the executor or scheduler has executed `run()` |
| Timer measures too short a duration | Only wrapped task submission or future creation | Wrap the `Runnable` body or stop `Timer.Sample` on async completion |
| Duration includes schedule wait time | Started sample at scheduling time instead of using an execution wrapper | Separate queue wait from execution duration |
| `count()` is larger than the number of business jobs | Retries or recurring schedules create multiple executions | Distinguish attempts, executions, and business outcomes |
| Timer does not record when task fails | Exception handled in another wrapper or measured at the wrong point | Check exception flow and use `finally` if managing `Timer.Sample` manually |
| Metric series explode | Creating tags from job IDs or unbounded values | Normalize tags into bounded groups |

## Completion Checklist

- [ ] Timer is registered once with a stable name and tags.
- [ ] Wrapper is created beforehand and only executes when invoked by the executor or scheduler.
- [ ] Confirmed that each wrapper execution creates a separate observation.
- [ ] Queue wait time is distinguished from execution time.
- [ ] For asynchronous tasks, the timer stops in the completion callback if the goal is to measure total response wait time.
- [ ] Exceptions still have their duration recorded and continue propagating per the application's error policy.
- [ ] Tests wait for task completion before checking `count()`.
- [ ] Tags have low cardinality and do not contain per-job identifiers.

`Timer.wrap(Runnable)` is suitable when you need to prepare a pre-instrumented task and hand it off to an executor or scheduler to execute later. The Timer measures only when the wrapper actually runs; each run creates one observation. When you need to measure queue wait, asynchronous results, or outcome-dependent tags, define explicit start and end points using `Timer.Sample`.
