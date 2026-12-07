# Starting, Holding a Sample, and Stopping a Task with the Proper Lifecycle

## LongTaskTimer Tracks Work That Is Still Running

Micrometer provides **LongTaskTimer** to observe the duration of tasks that are still executing. This meter type is suited for batch jobs, data synchronization tasks, report processing, import/export processes, background tasks, or a request that may take a considerable amount of time.

The key feature of LongTaskTimer is that it makes the state of a running task observable before the task finishes. When a sample is started, LongTaskTimer counts that task in the active task count and tracks elapsed time. When the sample is stopped, the task no longer contributes to the active measurements.

This differs from a regular **Timer**. A Timer records a measurement when the operation finishes, enabling analysis of count, total time, and duration distribution of completed operations. LongTaskTimer focuses on tasks that are still running: the number of active tasks, their total elapsed time, and the maximum duration within the active group according to how the registry exports the data.

If you need both to see how long ongoing work has been running and to analyze latency after completion, you can use both LongTaskTimer and Timer for the same workflow. The two meters answer two different operational questions.

## Lifecycle of a Sample

### Starting the Task

First, register a LongTaskTimer on the MeterRegistry:

~~~java
LongTaskTimer batchTimer = LongTaskTimer.builder("batch.reconciliation.running")
    .description("Duration of currently running reconciliation tasks")
    .tag("job_type", "reconciliation")
    .register(registry);
~~~

When a run begins, call **start()** to create a sample:

~~~java
LongTaskTimer.Sample sample = batchTimer.start();
~~~

A sample represents a specific execution. It records the start timestamp and makes the task appear in LongTaskTimer's active measurements.

### Holding the Sample Throughout Processing

The sample must be held for the lifecycle of the exact task that started it. It can be kept in a local variable if the task is synchronous, or in the run's context object if the task crosses multiple methods or asynchronous callbacks.

Do not share one sample across multiple runs. If two batch jobs run concurrently, each run must have its own sample so LongTaskTimer tracks them independently.

### Stopping When the Task Actually Finishes

When the work completes, call **stop()** on the sample:

~~~java
LongTaskTimer.Sample sample = batchTimer.start();

try {
    reconciliationJob.execute();
} finally {
    sample.stop();
}
~~~

Placing `stop` in `finally` ensures the sample ends even when the work throws an exception. When `stop` is called, the sample finishes and is no longer counted in the active task count.

A sample that is not stopped will continue to be considered running for as long as the registry observes it. If `stop` is forgotten on an error path, the active tasks metric can be higher than reality and active duration keeps growing. Therefore, `stop` is a mandatory part of the lifecycle, similar to releasing resources after use.

## Tracking Multiple Concurrent Tasks

LongTaskTimer supports multiple active samples at the same time. Each call to `start` creates a separate execution without needing to wait for the previous sample to stop.

For example, a service may run multiple import tasks concurrently:

~~~java
LongTaskTimer importTimer = LongTaskTimer.builder("data.import.running")
    .description("Duration of currently running import tasks")
    .register(registry);

LongTaskTimer.Sample first = importTimer.start();
LongTaskTimer.Sample second = importTimer.start();

// Two tasks are running concurrently.
first.stop();

// The second task is still running.
second.stop();
~~~

During the interval when both samples are active, the running task count is 2. After the first sample stops, the active task count drops to 1. When the second sample stops, the active task count returns to 0.

Active duration measurements are calculated from samples that have not yet stopped. Total active duration can exceed the process's elapsed wall-clock time when multiple tasks run concurrently. For example, two tasks running together for 10 seconds have a total active duration of approximately 20 seconds. This is total work time, not the wall-clock time of the entire system.

Do not interpret total active duration as the duration of a single task. If you need to see the longest-running active task, use the `max` measurement provided by LongTaskTimer or the corresponding representation from the registry.

## Reading Active Measurements

LongTaskTimer provides metrics to observe the state of unstopped samples:

- **activeTasks:** the number of currently active samples.
- **duration:** the total elapsed time of currently active samples.
- **max:** the largest duration among currently active samples.

You can read these values from the LongTaskTimer object in Java code:

~~~java
long active = batchTimer.activeTasks();
double activeSeconds = batchTimer.duration(TimeUnit.SECONDS);
double longestActiveSeconds = batchTimer.max(TimeUnit.SECONDS);
~~~

These values change as samples start, time elapses, and samples stop. The registry exports them according to backend conventions. Specific metric names, units, data types, and query syntax may differ across Prometheus, OTLP, or other monitoring platforms; check the output of the registry in use.

Because `duration` and `max` only reflect still-active tasks, when a task stops its contribution is removed from the current measurements. LongTaskTimer is not a historical store of durations for all completed tasks.

## How LongTaskTimer and Timer Differ

| Operational Question | LongTaskTimer | Timer |
|---|---|---|
| How many tasks are currently running? | Yes, via active tasks | Not directly |
| How long has the current task been running? | Yes, while the sample is active | Recorded only after completion |
| Which task is running the longest? | Can observe the max of active tasks | Does not directly represent running state |
| Total completions over a time window | Not its primary purpose | Yes, via count |
| Latency distribution of completed tasks | Not its primary purpose | Yes, when configured with appropriate statistics |
| Observing a task spanning multiple scrapes | Yes | Only has results after stop/record |

For example, for a batch import taking 15 minutes, LongTaskTimer lets the dashboard show that the task is running and how long it has been running throughout those 15 minutes. A regular Timer only records the duration when the batch import completes.

If only Timer is used, while the batch import is running the backend has no completed observation to indicate it is taking abnormally long. If only LongTaskTimer is used, after the batch import stops the active-state metrics no longer retain the distribution of completed imports. The two meter types can complement each other.

## Using LongTaskTimer Together with Timer

When both running state and post-completion statistics are needed, register two separate meters:

~~~java
LongTaskTimer runningTimer = LongTaskTimer.builder("batch.reconciliation.running")
    .tag("job_type", "reconciliation")
    .register(registry);

Timer completedTimer = Timer.builder("batch.reconciliation.duration")
    .description("Completion duration of each reconciliation run")
    .tag("job_type", "reconciliation")
    .publishPercentileHistogram()
    .register(registry);
~~~

On each execution, start both measurements and stop them according to their lifecycle:

~~~java
LongTaskTimer.Sample runningSample = runningTimer.start();
Timer.Sample completedSample = Timer.start(registry);

try {
    reconciliationJob.execute();
} finally {
    runningSample.stop();
    completedSample.stop(completedTimer);
}
~~~

LongTaskTimer reflects the task while it is running. Timer records an observation when the task ends, including when it ends with an exception in this example. If you want to distinguish success and failure, you can choose a Timer with an `outcome` tag at stop time, provided the tag comes from a bounded and consistent set of values.

Do not use the same meter name for two different meter types. Choose names that clearly express intent, such as the suffix **.running** for active task state and **.duration** for completion duration. Specific naming conventions should match the backend's naming convention.

## Handling Exceptions, Timeouts, and Cancellation

### Always Stop the Sample in finally

A task can finish normally or throw an exception. If `stop` is called only after the success statement, the sample will be leaked when an error occurs.

Basic pattern:

~~~java
LongTaskTimer.Sample sample = longTaskTimer.start();

try {
    executeLongRunningTask();
} finally {
    sample.stop();
}
~~~

If you need to record the reason for termination, you can update a status variable before leaving the `try/catch/finally` block and use a separate Counter or Timer to classify completion counts. LongTaskTimer stays focused on active state; do not turn it into a meter that stores every outcome type.

### Stop When the Work Actually Halts

With timeouts, distinguish between when the timeout is requested and when the task actually stops consuming resources. If you only send a cancel signal while the worker keeps running, stopping the sample immediately can cause metrics to report the task has finished while the work is still running.

Tie `stop` to the actual lifecycle of the worker or process. If the system has cleanup steps, connection closing, or waiting for the worker to exit, define clearly which steps are included in the measurement window.

When multiple termination paths compete, such as a completion callback and a timeout, ensure only one path calls `stop`. You can use an atomic completion state or the framework's completion primitive to coordinate. Do not call `stop` twice for the same sample.

### Do Not Let Samples Live Indefinitely

If a task hangs without a timeout, cancellation, or failure detection mechanism, LongTaskTimer will keep reporting it as active. This can be a useful signal for detecting stuck tasks, or it can be an instrumentation bug if the application finished the work and forgot to call `stop`.

There should be clear lifecycle rules: who creates the sample, who owns the sample, which path is allowed to stop it, and what happens if the component or worker is destroyed. For tasks that may outlive the initiating request, do not bind the sample to the short lifecycle of the request if the task continues after the request ends.

## Tracking Asynchronous Tasks

### Keeping the Sample in the Task Context

When work runs asynchronously, the submit method usually returns before the worker finishes. If you stop immediately after submission, the sample only measures the time to enqueue the task, not the full execution duration.

Example with `CompletableFuture`:

~~~java
LongTaskTimer.Sample sample = longTaskTimer.start();

CompletableFuture<Result> future = service.executeAsync(command);

future.whenComplete((result, error) -> {
    sample.stop();
});
~~~

The completion callback is the right place to stop if the future represents the entire work to be measured. If the future only represents the submission step or an intermediate stage, choose different start and end points that fit the operational question.

The sample does not need to be stored in a `ThreadLocal`. It can be passed or held in the task's context and stopped from a callback running on another thread. This avoids depending on whether the task continues running on the same thread.

If callbacks can be triggered by multiple competing completion mechanisms, you still need to ensure the sample is stopped only once. With a standard `CompletableFuture`, `whenComplete` runs when the future completes; however, if the application combines custom timeouts, cancellation, and callbacks, check the actual lifecycle.

### Measuring Queue Wait and Execution Time Separately

A background task typically goes through several stages:

1. Submitted to the executor.
2. Waiting in the queue.
3. Worker starts execution.
4. Business processing.
5. Cleanup and completion.

If LongTaskTimer starts at submission time and stops at completion, it measures the total time from submission to completion, including wait time. That can be right if the goal is end-to-end job time.

If the goal is to detect slow worker processing, start the sample when the worker actually begins running. If you need to track queue wait, measure the waiting stage with a separate Timer. Measurement boundaries must be documented so dashboards do not misinterpret wait time as processing time.

## Integrating LongTaskTimer in Spring Boot

In Spring Boot, inject `MeterRegistry` via the constructor and register LongTaskTimer once in the component managing the task:

~~~java
@Component
public class ReconciliationMetrics {

    private final LongTaskTimer running;

    public ReconciliationMetrics(MeterRegistry registry) {
        this.running = LongTaskTimer.builder("batch.reconciliation.running")
            .description("Duration of currently running reconciliation tasks")
            .tag("job_type", "reconciliation")
            .register(registry);
    }

    public LongTaskTimer.Sample start() {
        return running.start();
    }
}
~~~

The service executing the task holds the sample and ends it according to its lifecycle:

~~~java
LongTaskTimer.Sample sample = metrics.start();

try {
    reconciliationJob.execute();
} finally {
    sample.stop();
}
~~~

This separates meter declaration from business processing logic. The registry is managed by Spring, while the sample belongs to each individual run.

If there are multiple job types, use a tag like `job_type` with a bounded set of values. Do not create tags by job ID, file name, or customer ID. Per-run unique values make cardinality grow with the number of tasks and can create significant cost for the backend.

## Scrape Frequency and Observability

LongTaskTimer is designed to observe still-running tasks across multiple sampling intervals. However, it still depends on the registry's scrape or push cycle.

A task that starts and ends completely between two scrapes may not appear in active task samples. For tasks lasting several minutes, multiple scrapes will observe the state and elapsed time. For tasks lasting only a few milliseconds, LongTaskTimer usually does not offer significant benefit; a regular Timer is better suited to record duration after completion.

If you need to detect tasks exceeding a time threshold, you can build alerts based on `duration` or `max` of active tasks. Verify the metric names and units exported by the registry, and avoid confusing the total `duration` of multiple tasks with the duration of a single task.

Too coarse a scrape frequency can delay alert detection. Too fine a frequency increases collection overhead. Choose an interval matching typical run times, maximum allowed durations, and stuck-task detection goals.

## Cardinality and Task Grouping

LongTaskTimer typically represents a group of tasks sharing the same meaning. Tags help distinguish groups, for example:

- `job_type`: `reconciliation`, `report`, `import`.
- `component`: `billing`, `inventory`, `analytics`.
- `region`: a deployment region with a bounded set of values.

Do not put task IDs, request IDs, full file paths, or user-identifying information in tags. If every run creates a separate tag set, the number of time series grows with the number of tasks and puts pressure on the backend.

If you need to know which exact task is stuck, metrics can indicate the group and severity of the anomaly. Identifying details should be looked up via logs or traces using a correlation ID, rather than turning every task into a separate metric series.

In a multi-instance environment, active tasks are usually local state per instance. Aggregating into a system-wide task count makes sense only when each sample corresponds to one real task and is not duplicated by retries or multi-backend exports. When viewing `max` or `duration`, understand the backend aggregations applied across instances and tags.

## Testing the LongTaskTimer Lifecycle

You can use `SimpleMeterRegistry` to check the active task count before and after stopping:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

LongTaskTimer timer = LongTaskTimer.builder("test.long.task")
    .register(registry);

LongTaskTimer.Sample first = timer.start();
LongTaskTimer.Sample second = timer.start();

assertThat(timer.activeTasks()).isEqualTo(2);

first.stop();

assertThat(timer.activeTasks()).isEqualTo(1);

second.stop();

assertThat(timer.activeTasks()).isEqualTo(0);
~~~

This test verifies that each `start` creates a separate active sample and `stop` reduces the number of active tasks.

You can add tests for these scenarios:

1. A task completes normally.
2. A task throws an exception, yet `finally` still calls `stop`.
3. A task times out or is cancelled.
4. An asynchronous task stops inside a callback.
5. Multiple tasks run concurrently and complete in different orders.
6. Competing completion paths do not stop the same sample multiple times.
7. LongTaskTimer and Timer each record their respective roles if the application needs both running state and completion duration.

Do not assert duration against an exact value that depends on machine speed in regular unit tests. If you need to verify elapsed time, use a controllable clock or check reasonable relationships. Test the exporter separately to confirm metric names, units, and how the backend represents active tasks, `duration`, and `max`.

## Common Mistakes

**Using Timer instead of LongTaskTimer when running work needs to be observed.** A regular Timer records when the operation finishes; dashboards do not see the growing duration of an unfinished task.

**Using LongTaskTimer to completely replace Timer.** Once a sample stops, it no longer contributes to active measurements. If you need counts, distributions, and percentiles of completed tasks, use a Timer alongside it.

**Forgetting to stop the sample on exception paths.** The task has ended, yet it is still reported as active. Use `finally` or an equivalent lifecycle completion hook.

**Using one sample for multiple runs.** Each sample represents a single execution. Concurrent tasks require independent samples.

**Stopping immediately when submitting the task to an executor.** The measured duration reflects only the submission step. Stop when the work actually finishes if the goal is to measure runtime.

**Stopping as soon as cancellation is requested.** The worker may still be cleaning up or continuing to run. Tie `stop` to when the work actually halts.

**Creating per-task tags.** Cardinality grows with the number of runs. Use bounded group tags and look up details via logs/traces.

**Treating total duration as wall-clock time.** Multiple concurrent tasks make total work duration greater than actual elapsed time. Choose the measurement that matches the question.

**Failing to check scrape frequency.** Short tasks can start and end between two samples. Use a Timer to store completion durations of those tasks.

## LongTaskTimer Design Checklist

Before putting LongTaskTimer into production, verify:

1. Are the tasks long enough and in need of observation while still running?
2. Does each execution have its own sample?
3. Is the sample created at the exact start boundary that needs measuring?
4. Is the sample held until the work actually finishes?
5. Do all success, exception, timeout, and cancellation paths stop it exactly once?
6. For asynchronous tasks, is the sample held in context until the completion callback?
7. Is a separate Timer needed to record counts and duration distributions after completion?
8. Does the scrape frequency match the runtime and alerting goals?
9. Do tags have low cardinality and represent stable task groups?
10. Do tests cover multiple concurrent samples and all termination paths?

## Conclusion

LongTaskTimer helps observe still-running tasks by starting a sample when work begins and stopping the sample when work actually ends. While a sample is active, the registry can export the active task count, total elapsed time, and maximum duration of the active task group.

Create a separate sample for each execution, keep the sample across the entire synchronous or asynchronous lifecycle, and ensure it stops exactly once on all termination paths. Use an additional Timer when completed tasks need analysis, pick an appropriate scrape interval, and keep tag cardinality under control. When start/stop boundaries accurately reflect the work, LongTaskTimer becomes a useful signal for detecting long-running or stuck tasks.
