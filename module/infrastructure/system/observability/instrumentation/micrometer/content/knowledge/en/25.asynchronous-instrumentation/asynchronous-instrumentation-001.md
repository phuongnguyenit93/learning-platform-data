# Distinguishing Scheduling Time, Queue Wait, and Processing Time

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, asynchronous tasks typically pass through an executor, queue, or scheduler before business code actually executes. If you only measure duration inside the handler method, metrics do not show how long a task had to wait before a worker picked it up. Conversely, if you only measure from submission to completion, you cannot tell whether latency came from the queue or from the work itself.

To diagnose an async system, you need to separate at least four time intervals: the duration of calling the submit/schedule API, the wait time from putting the task into the executor until the worker starts, the processing time on the worker, and the total time from submission to completion. For scheduled tasks, you also need to distinguish the scheduled target time from the time the scheduler actually starts.

## 1. Which milestones does an async task pass through?

A task submitted to a thread pool does not necessarily run immediately. The executor may have to place the task into a queue until a worker is free. When the worker starts, business code executes; afterward, the result or exception is delivered back to the `Future`/`CompletableFuture`.

```mermaid
sequenceDiagram
    participant Caller
    participant Executor as Executor / Queue
    participant Worker
    participant Service as Business code
    Caller->>Executor: submit(task)
    Note over Caller,Executor: Submission/scheduling time
    Executor-->>Caller: Future
    Note over Executor,Worker: Queue wait
    Executor->>Worker: Dispatch task to worker
    Worker->>Service: Start processing
    Note over Worker,Service: Processing time
    Service-->>Worker: Result / exception
    Worker-->>Caller: Complete Future
```

Milestones to record:

- `submittedAt`: the time when the caller starts submitting the task.
- `startedAt`: the time when the worker starts running the task.
- `completedAt`: the time when processing finishes, including when an exception is thrown.

From these three timestamps, you can calculate queue wait, processing time, and end-to-end duration. Submission time is a separate measurement around the `execute()`, `submit()`, or `schedule()` call.

## 2. Defining each time interval

| Measurement interval | Starts | Ends | Question answered |
| --- | --- | --- | --- |
| Submission/scheduling duration | Caller starts invoking the submit/schedule API | API returns or throws an error | How long does it take to hand the task to the executor/scheduler? |
| Queue wait | Task is placed into the queue | Worker starts running | How long did the task wait for a worker? |
| Processing duration | Worker starts running | Processing logic ends | How long did the work itself take? |
| End-to-end duration | Caller submits the task | Task completes | How long did the caller wait from submission until a result is available? |

For a standard executor queue, end-to-end duration is approximately queue wait plus processing duration and a very small amount of overhead around submission/dispatch. If there are retries, callbacks, or multiple stages, you must define measurement boundaries clearly to avoid undercounting or double-counting.

These concepts have different meanings. High queue wait typically suggests a shortage of workers, an overly long queue, or low task priority. High processing duration suggests slow code, database, I/O, or dependencies. High submission duration can indicate that the executor is contended right during the submit operation, a queue policy running on the caller thread, or high task-creation overhead.

## 3. Measuring submission time is not the same as measuring processing time

Example:

```java
long started = System.nanoTime();
CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(() -> service.process(command), executor);
long submitted = System.nanoTime();

submissionTimer.record(submitted - started, TimeUnit.NANOSECONDS);
```

This timer measures the time `supplyAsync(...)` takes to submit the task to the executor and return the `CompletableFuture`. It is usually very short because the caller does not wait for the task to complete.

Do not measure like this and call it processing duration:

```java
submissionTimer.record(() ->
    CompletableFuture.supplyAsync(() -> service.process(command), executor));
```

`Timer.record(Supplier)` finishes when the supplier returns the `CompletableFuture`, without waiting for the computation inside to complete. To measure processing duration, the timer must be stopped inside the task after business code has actually finished running.

## 4. Measuring queue wait, processing, and end-to-end with Timer

A direct approach is to capture a monotonic timestamp before submission, then measure queue wait when the worker starts and processing duration inside the worker:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

@Component
public class AsyncTaskMetrics {
    private final Timer submission;
    private final Timer queueWait;
    private final Timer processing;
    private final Timer endToEnd;

    public AsyncTaskMetrics(MeterRegistry registry) {
        this.submission = Timer.builder("jobs.submit.duration")
            .description("Time spent submitting a job to the executor")
            .register(registry);
        this.queueWait = Timer.builder("jobs.queue.wait")
            .description("Time a job waits before a worker starts it")
            .register(registry);
        this.processing = Timer.builder("jobs.processing.duration")
            .description("Time spent executing a job on a worker")
            .register(registry);
        this.endToEnd = Timer.builder("jobs.end.to.end")
            .description("Time from job submission until completion")
            .register(registry);
    }

    public <T> CompletableFuture<T> submit(
            Supplier<T> operation,
            Executor executor) {
        long submittedAt = System.nanoTime();
        try {
            CompletableFuture<T> future = CompletableFuture.supplyAsync(() -> {
                long startedAt = System.nanoTime();
                queueWait.record(startedAt - submittedAt, TimeUnit.NANOSECONDS);
                try {
                    return processing.record(operation);
                } finally {
                    endToEnd.record(
                        System.nanoTime() - submittedAt,
                        TimeUnit.NANOSECONDS);
                }
            }, executor);

            submission.record(
                System.nanoTime() - submittedAt,
                TimeUnit.NANOSECONDS);
            return future;
        } catch (RejectedExecutionException exception) {
            submission.record(
                System.nanoTime() - submittedAt,
                TimeUnit.NANOSECONDS);
            throw exception;
        }
    }
}
```

The example assumes `executor` is an asynchronous thread pool. `submittedAt` is captured before calling `supplyAsync`; the worker uses that same timestamp to compute queue wait and end-to-end duration. `processing.record(operation)` measures only the execution of the supplier on the worker. The `finally` block ensures end-to-end duration is recorded even when the operation throws an exception.

In a production system, register the timers once in a long-lived bean as shown in the example. If you want to distinguish job types, add a tag with a small set of values such as `job_type=report|invoice`; do not add `jobId`, user ID, or request ID as tags.

## 5. Why use System.nanoTime() to measure durations?

Duration measurement requires a monotonic clock, used only for comparing time intervals. `System.nanoTime()` is suitable for taking the difference between two timestamps within the same process. Do not use `System.currentTimeMillis()` to measure queue wait or processing duration because the wall-clock can be adjusted by time synchronization or administrative operations.

Values from `System.nanoTime()` are not calendar timestamps and have no meaning when compared across two different JVMs. Only take differences between timestamps captured in the same runtime environment. Then pass the difference along with `TimeUnit.NANOSECONDS` to `Timer.record(...)`.

Micrometer `Timer` stores durations and converts them to the unit appropriate for the registry upon export. Do not manually divide or multiply by a scaling factor when the builder/exporter already handles units. If using `Timer.Sample`, the sample can be started on the caller and stopped in the worker to measure end-to-end duration, while queue wait and processing still require separate timestamps.

## 6. How can submission duration and queue wait differ?

`Executor.execute()` or `submit()` usually only enqueues the task and returns. However, submission duration is not always just enqueue cost:

- The executor may create a new worker, so submission includes thread creation cost.
- The queue may be full and the rejection policy throws `RejectedExecutionException`.
- `CallerRunsPolicy` may execute the task directly on the caller thread, stretching submission duration while queue wait is close to 0.
- A custom executor may execute synchronously or perform blocking operations inside `execute()`.

Therefore, observe submission duration alongside queue wait, active worker count, queue size, and rejection count. A fast submission does not prove the task is processed quickly; queue wait can still be very high.

## 7. Scheduled tasks require the expected run time

With `ScheduledExecutorService`, a task can be scheduled to run after a delay. You need to distinguish intentional wait time from scheduler lag:

- **Scheduled delay:** the duration the application intentionally requests to wait before the task is allowed to run.
- **Scheduler lag:** the time from the expected deadline until the task actually starts.
- **Processing duration:** the time the task runs after starting.
- **End-to-end duration:** from when the schedule is registered until the task completes; includes scheduled delay, scheduler lag, and processing.

Example of measuring scheduler lag:

```java
long scheduledAt = System.nanoTime();
long dueAt = scheduledAt + delay.toNanos();

ScheduledFuture<?> handle = scheduler.schedule(() -> {
    long actualStart = System.nanoTime();
    long lag = Math.max(0L, actualStart - dueAt);
    schedulerLagTimer.record(lag, TimeUnit.NANOSECONDS);

    processingTimer.record(() -> jobService.run());
}, delay.toNanos(), TimeUnit.NANOSECONDS);
```

`scheduledAt` to `dueAt` is the requested delay, not latency. `actualStart - dueAt` measures scheduler lag, i.e., how late the task started past its deadline. If you need to measure total time from scheduling to completion, also record `scheduledAt` and record it in the task's `finally` block.

If a periodic task runs at a fixed rate, a long-running execution can cause the next run to be delayed or overlap depending on the scheduler API and configuration. Tracking scheduler lag and processing duration separately helps identify the cause.

## 8. With Spring @Async, at which boundary should you measure?

`@Async` dispatches the method call to an executor managed by Spring. The caller method typically receives a `Future` or `CompletableFuture` before the work finishes. Therefore, a timer placed around the call from the caller may only measure task submission or Future creation time.

Measure processing inside the async method:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class ReportWorker {
    private final Timer processingTimer;
    private final ReportService reportService;

    public ReportWorker(MeterRegistry registry, ReportService reportService) {
        this.processingTimer = Timer.builder("reports.processing.duration")
            .register(registry);
        this.reportService = reportService;
    }

    @Async("reportExecutor")
    public CompletableFuture<Report> generate(String reportId) {
        Report report = processingTimer.record(
            () -> reportService.generate(reportId));
        return CompletableFuture.completedFuture(report);
    }
}
```

The timer inside the method measures processing after the worker starts running. It does not include the time the task spent in the executor's queue. To measure queue wait, you need to instrument the executor or the submission point to store `submittedAt` and measure when the worker starts.

To enable `@Async` processing, the Spring configuration needs `@EnableAsync` and an executor bean named `reportExecutor`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
public class AsyncConfiguration {
}
```

`@Observed` on an async method must also be interpreted according to when the aspect starts and ends the proxy-intercepted call. For methods returning `CompletableFuture`, do not assume the duration always covers the entire completion time of the future. Verify the semantics of your Spring/Micrometer version and instrument inside the task if you need actual execution time.

## 9. Using TaskDecorator to measure queue wait in ThreadPoolTaskExecutor

Spring's `TaskDecorator` can wrap a `Runnable` before the executor executes it. This is a suitable place to capture the timestamp when a task is prepared for the executor and measure when the worker starts:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.core.task.TaskDecorator;

import java.util.concurrent.TimeUnit;

public class QueueWaitTaskDecorator implements TaskDecorator {
    private final Timer queueWaitTimer;

    public QueueWaitTaskDecorator(MeterRegistry registry) {
        this.queueWaitTimer = Timer.builder("async.executor.queue.wait")
            .register(registry);
    }

    @Override
    public Runnable decorate(Runnable task) {
        long decoratedAt = System.nanoTime();
        return () -> {
            queueWaitTimer.record(
                System.nanoTime() - decoratedAt,
                TimeUnit.NANOSECONDS);
            task.run();
        };
    }
}
```

Attach the decorator to `ThreadPoolTaskExecutor`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ExecutorConfiguration {

@Bean
ThreadPoolTaskExecutor reportExecutor(
        QueueWaitTaskDecorator decorator) {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(500);
    executor.setTaskDecorator(decorator);
    executor.setThreadNamePrefix("report-");
    return executor;
}
}
```

The `decoratedAt` timestamp is close to when the task is handed to the executor, though exactness depends on how the executor creates and wraps tasks. With nested wrappers or tasks decorated before actually being enqueued, the metric may include some additional overhead. Check the executor implementation of your Spring version and name this metric queue wait or dispatch wait according to the exact boundary measured.

A decorator can also be used to propagate context or trace context, but timing alone does not automatically guarantee context propagation. Configure context propagation separately if tasks need to carry an Observation or trace from caller to worker.

## 10. Queue size and active workers complement duration

Duration tells you how long a task waited or ran; Gauges for queue size and active worker count show the state of the executor at sampling time. Combining them helps distinguish a backed-up queue from slow processing.

Example if the application manages `ThreadPoolExecutor` directly:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ThreadPoolExecutor;

Gauge.builder("async.executor.queue.size", executor,
        pool -> pool.getQueue().size())
    .register(registry);

Gauge.builder("async.executor.active", executor,
        ThreadPoolExecutor::getActiveCount)
    .register(registry);
```

These gauges must observe the exact executor running the tasks. Keep the executor alive in a managed bean and do not create meters per request. Queue size is a snapshot; it can change immediately after being read and does not replace a queue wait timer.

Combined interpretation:

| Queue size | Queue wait | Processing | Potential area to investigate |
| --- | --- | --- | --- |
| High | High | Normal | Insufficient workers or burst exceeding processing capacity |
| Low | Low | High | Slow task logic or slow dependency |
| High | High | High | Workers are both slow and under-provisioned; queue backlog accumulates |
| Low | High | Normal | Possible scheduler issue, worker availability, or task priority |
| Low | Low | Low | System is processing normally or under low load |

## 11. Tracking running tasks with LongTaskTimer

`Timer` typically records a sample when work completes. If a task runs for several minutes, you might not see a completed duration sample while the task is stuck. `LongTaskTimer` adds visibility into the number of currently active tasks and how long they have been running.

```java
import io.micrometer.core.instrument.LongTaskTimer;

LongTaskTimer activeJobs = LongTaskTimer.builder("jobs.active")
    .description("Number and duration of currently running jobs")
    .register(registry);

LongTaskTimer.Sample sample = activeJobs.start();
try {
    jobService.execute(job);
} finally {
    sample.stop();
}
```

Call `start()` when the worker actually begins processing, not at submission time if the goal is to count running tasks. If started at enqueue time, queue wait is also included in active duration and `activeTasks()` will include tasks that have not yet occupied a worker.

You can use these concurrently:

- Queue wait `Timer`: time before a worker picks up the task.
- `LongTaskTimer`: currently running tasks and their current active duration.
- Processing `Timer`: duration after the task completes.
- End-to-end `Timer`: total time from submission to completion.

## 12. Handling rejection, cancellation, and exceptions

Not every submitted task reaches normal worker start and completion.

- **Rejected:** the executor rejects the task due to shutdown, a full queue, or policy. Record a counter `async.executor.rejected` and do not record queue wait or processing as if the task had run.
- **Cancelled before starting:** a task may be cancelled while still in the queue. There is no `startedAt`, so there is no complete queue wait or processing duration. You can record a cancellation counter and the time from submission to cancellation if needed by the business logic.
- **Cancelled while running:** the task may be interrupted or only marked cancelled depending on the implementation. Ensure the `finally` block in the worker stops the timer/LongTaskTimer.
- **Exception:** the processing timer still needs to record duration; classify the outcome with a bounded tag such as `result=success|failure` when it can be safely determined.

Do not attach task IDs or exception messages as tags. Details of a specific task belong in logs or traces, while metrics should only use low-cardinality outcome groups.

## 13. PromQL for queue wait and processing duration

Assuming the Prometheus registry exports the Timer as `_seconds_sum` and `_seconds_count` series, average queue latency over 5 minutes is:

```promql
sum(rate(async_executor_queue_wait_seconds_sum[5m]))
/
sum(rate(async_executor_queue_wait_seconds_count[5m]))
```

Average processing duration:

```promql
sum(rate(jobs_processing_duration_seconds_sum[5m]))
/
sum(rate(jobs_processing_duration_seconds_count[5m]))
```

Average end-to-end duration:

```promql
sum(rate(jobs_end_to_end_seconds_sum[5m]))
/
sum(rate(jobs_end_to_end_seconds_count[5m]))
```

If you need p95 queue wait or processing duration, enable histograms for the Timer and query the buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(async_executor_queue_wait_seconds_bucket[5m])
  )
)
```

Metric names are examples following normalization rules; confirm them at `/actuator/prometheus`. If breaking down by `executor` or `job_type`, keep the same labels in `sum by` and ensure tag values form a finite set. If no tasks completed in the window, the denominator is 0 or there is no data; dashboards should display No data instead of defaulting latency to 0.

## 14. Writing stable tests for async timing

Do not rely on long `Thread.sleep()` calls to assert queue wait or processing duration. Use a `CountDownLatch` to keep the worker busy, enqueue a second task, and then release the worker:

```java
import org.assertj.core.api.Assertions;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch workerStarted = new CountDownLatch(1);
CountDownLatch releaseWorker = new CountDownLatch(1);

executor.submit(() -> {
    workerStarted.countDown();
    releaseWorker.await();
    return null;
});

try {
    workerStarted.await();
    CompletableFuture<Result> queued = metrics.submit(
        () -> service.process(command), executor);

    releaseWorker.countDown();
    Result result = queued.join();

    Assertions.assertThat(result).isNotNull();
    Assertions.assertThat(registry.get("jobs.queue.wait").timer().count()).isEqualTo(1);
    Assertions.assertThat(registry.get("jobs.processing.duration").timer().count()).isEqualTo(1);
    Assertions.assertThat(registry.get("jobs.end.to.end").timer().count()).isEqualTo(1);
} finally {
    releaseWorker.countDown();
    executor.shutdownNow();
}
```

The illustrative test needs to clean up the executor in `finally` or use the test lifecycle to call `shutdownNow()`. In real tests, also test rejection, exceptions, and cancellation. Do not assert a fixed number of milliseconds because scheduling time depends on the OS and machine load; verifying sample counts and timestamp ordering is more stable.

## 15. Common pitfalls

| Symptom | Causes to check |
| --- | --- |
| Async timer is very short even though the job runs long | Timer only wraps the submit call or Future creation |
| High queue wait with normal processing | Backlog, insufficient workers, task priority, or traffic bursts |
| High processing with low queue wait | Slow processing code, database, remote calls, or locks |
| End-to-end does not equal queue wait + processing | Timers have different boundaries, submission/dispatch overhead, or callbacks/retries are not accounted for consistently |
| No queue wait recorded for cancelled tasks | Task was cancelled before the worker started |
| Sudden spike in submission duration | Executor creating threads, blocking queue policy, or CallerRunsPolicy running the task on the caller |
| Increasing scheduler lag | Scheduler thread held for a long time, previous task overran its deadline, or scheduler lacks capacity |
| LongTaskTimer active count stays permanently high | Sample was not stopped in every termination branch |
| High-cardinality metric explosion | Using job ID, request ID, or arbitrary task names as tags |

When investigating, correlate queue size, active workers, rejection count, queue wait, processing duration, and end-to-end duration over the same time window. If you only look at end-to-end duration, it is hard to tell whether the bottleneck is in the executor or in business logic.

## 16. Practical guidelines

Place timestamps at the exact boundaries: caller submission, task entering the executor, worker start, and task completion. Measure submission duration around the submit API; measure queue wait from enqueue to worker start; measure processing inside the worker; measure end-to-end duration from submission to completion. For scheduled tasks, separate the requested delay from scheduler lag after the deadline.

Use a monotonic clock to calculate durations, `Timer` for completed executions, and `LongTaskTimer` for work still in progress. With Spring `@Async`, instrument inside the worker if you need processing time and instrument the executor if you need queue wait. Also track queue size, active workers, rejections, and cancellations; use low-cardinality tags. Finally, test using latches or controllable executors to verify measurement boundaries rather than relying on fixed sleep durations.
