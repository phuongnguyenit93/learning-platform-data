# Measuring Scheduled Tasks, Batch Processing, or Long Data Refreshes

`LongTaskTimer` in Micrometer is used to observe operations that can run for a long time and are still executing when the monitoring system collects metrics. Examples include data synchronization tasks, cache refreshes, batch processing, report generation, or running a maintenance routine.

Unlike `Timer`, which records duration after an operation ends, `LongTaskTimer` provides information about active tasks. While a task has not yet finished, the system can know how many tasks are running, their total elapsed time, and the duration of the longest-running task. This helps detect a stuck batch or an unusually prolonged data refresh without waiting for the task to finish.

## 1. When Is LongTaskTimer Needed?

A regular Timer is well suited for measuring the duration of a request or service call. However, for a task running for several minutes or hours, observing only a Timer means dashboards usually have no duration sample until the task completes. When a task gets stuck, operators may not see time elapsing.

`LongTaskTimer` adds visibility while the work is still running. It is useful when needing to answer:

- How many runs of the task are currently active?
- How long in total have active tasks been running?
- Which task has been running the longest, based on current duration?
- Is a synchronization or batch run exceeding its expected duration?
- Is a scheduled job overlapping because the previous run has not finished yet?

Suitable examples:

| Task | Information to Track |
|---|---|
| System-wide cache refresh | Number of running refreshes and elapsed duration |
| Data sync from external systems | Which sync tasks are dragging on |
| Large batch processing | How many batches are executing, longest batch |
| End-of-day report generation | How long a report run has been executing |
| Periodic maintenance task | Whether the task is overlapping or failing to finish on time |

There is no need to use LongTaskTimer for every function. For short operations that finish quickly, Timer is usually more suitable. Choose LongTaskTimer when ongoing execution time is an operational signal worth observing.

## 2. What Does LongTaskTimer Measure?

LongTaskTimer tracks active samples. Each call to `start()` creates a sample representing one run. When the sample is stopped, that run is no longer counted as active.

Key measurements include:

- `activeTasks()`: number of currently active samples.
- `duration(TimeUnit)`: total elapsed duration of active samples, in the requested unit.
- `max(TimeUnit)`: largest duration among active samples.

For example, if two batches have been running for 30 seconds and 50 seconds:

| Metric | Value |
|---|---:|
| Active tasks | 2 |
| Total active duration | 80 seconds |
| Max active duration | 50 seconds |

These are point-in-time measurements at sampling. When the 50-second batch finishes, its sample is stopped; the active task count decreases and max duration can become the duration of the remaining batch. LongTaskTimer does not retain a duration history of finished tasks like a regular Timer does.

Total active duration can exceed the wall-clock time of an interval when multiple tasks run in parallel. For example, three tasks running concurrently for 20 seconds produce a total active duration of about 60 seconds, while real elapsed time is only 20 seconds.

## 3. Registering a LongTaskTimer

Register the meter using the builder and retain the instance for reuse:

~~~java
@Component
final class DataRefreshMetrics {
    private final LongTaskTimer refreshTimer;

    DataRefreshMetrics(MeterRegistry registry) {
        this.refreshTimer = LongTaskTimer.builder("data.refresh")
                .description("Time spent in active data refresh tasks")
                .register(registry);
    }

    LongTaskTimer.Sample startRefresh() {
        return refreshTimer.start();
    }
}
~~~

The name `data.refresh` describes a stable operation type. Do not put run timestamps, request IDs, or batch IDs into the meter name. If you need to distinguish a few refresh types, use tags with a small value set, such as `source=inventory` or `source=pricing`.

The registry manages meters by identity. Therefore, register the LongTaskTimer once during component initialization and reuse it across runs. Do not create a new registry or a new meter for each batch.

## 4. Starting and Stopping Samples Properly

When the task begins, call `start()`; when the task ends, call `stop()`. Ensure the sample is stopped even if the task throws an exception:

~~~java
LongTaskTimer.Sample sample = refreshTimer.start();
try {
    refreshData();
} finally {
    sample.stop();
}
~~~

The `finally` block is the key point. If you only stop the sample on the success path, an exception can leave the task reported as running forever even though work has ended. Then active task count and duration will be inaccurate.

You can encapsulate the sample lifecycle in a metrics component so callers use it consistently:

~~~java
@Component
final class DataRefreshMetrics {
    private final LongTaskTimer refreshTimer;

    DataRefreshMetrics(MeterRegistry registry) {
        this.refreshTimer = LongTaskTimer.builder("data.refresh")
                .description("Time spent in active data refresh tasks")
                .register(registry);
    }

    void recordRefresh(Runnable operation) {
        LongTaskTimer.Sample sample = refreshTimer.start();
        try {
            operation.run();
        } finally {
            sample.stop();
        }
    }
}
~~~

The service invokes `recordRefresh(...)` for the exact piece of work to measure:

~~~java
@Service
final class CatalogRefreshService {
    private final DataRefreshMetrics metrics;
    private final CatalogRepository repository;

    CatalogRefreshService(
            DataRefreshMetrics metrics,
            CatalogRepository repository) {
        this.metrics = metrics;
        this.repository = repository;
    }

    void refreshCatalog() {
        metrics.recordRefresh(() -> repository.refreshFromSource());
    }
}
~~~

The snippet uses `Runnable` to clarify the lifecycle. If the operation needs to return a result, you can create the sample in the service method and return the result from the `try` block, while still calling `stop()` in `finally`.

## 5. Measuring Scheduled Tasks and Detecting Overlap

A scheduled task can start a new run before the previous run completes, depending on the scheduler and configuration. LongTaskTimer helps detect this situation through the number of active samples.

Example:

~~~java
@Component
final class InventoryRefreshJob {
    private final LongTaskTimer timer;
    private final InventorySynchronizer synchronizer;

    InventoryRefreshJob(
            MeterRegistry registry,
            InventorySynchronizer synchronizer) {
        this.timer = LongTaskTimer.builder("inventory.refresh")
                .description("Active inventory refresh executions")
                .register(registry);
        this.synchronizer = synchronizer;
    }

    @Scheduled(fixedDelayString = "PT5M")
    void refresh() {
        LongTaskTimer.Sample sample = timer.start();
        try {
            synchronizer.refresh();
        } finally {
            sample.stop();
        }
    }
}
~~~

If the scheduler allows overlapping runs, `activeTasks()` may be greater than one. This can indicate that the previous run lasted longer than the expected schedule period, or that the scheduler is using multiple threads. If the application only allows one run at a time, the active task count is typically 0 or 1.

LongTaskTimer only reports the number of active runs; it does not prevent overlap by itself. If business rules forbid concurrent runs, configure the scheduler, a distributed lock, or an appropriate coordination mechanism. Metrics help detect and diagnose, not replace synchronization mechanisms.

## 6. Setting Appropriate Measurement Boundaries for Batches

For a large batch, decide whether to measure the entire batch or individual stages. Measuring the whole batch shows whether a run is dragging on. Measuring individual stages helps pinpoint which step is causing slowness.

Example batch consisting of loading data, validating, and persisting output:

~~~java
void executeBatch() {
    LongTaskTimer.Sample batch = batchTimer.start();
    try {
        loadInput();
        validateInput();
        persistOutput();
    } finally {
        batch.stop();
    }
}
~~~

If you need to know specifically whether the data-loading stage is hung, you can add another LongTaskTimer with a stable name like `batch.load`. Do not create a timer per record in the batch; doing so increases the meter count and adds unnecessary overhead.

When a batch consists of multiple workers running in parallel, decide whether a sample represents the whole batch or each individual worker. If measuring both the batch and the workers, give them different names so readers do not confuse total worker duration with actual batch duration.

## 7. Handling Asynchronous Tasks and Executors

For tasks submitted to an executor, the time to start measuring should be when the worker actually begins running, not when submitting the work to the queue.

~~~java
executor.submit(() -> {
    LongTaskTimer.Sample sample = taskTimer.start();
    try {
        processBatch();
    } finally {
        sample.stop();
    }
});
~~~

If you start the sample before `submit()`, time spent waiting in the executor queue is also counted as active task time even though the worker has not begun processing. If you want to observe wait time, measure it separately with a meter for queue wait or monitor queue depth using a Gauge.

For asynchronous tasks returning a `CompletableFuture`, the sample must live until the work actually completes:

~~~java
CompletableFuture<Void> refreshAsync() {
    LongTaskTimer.Sample sample = refreshTimer.start();

    try {
        return synchronizer.refreshAsync()
                .whenComplete((result, error) -> sample.stop());
    } catch (RuntimeException error) {
        sample.stop();
        throw error;
    }
}
~~~

`whenComplete` executes when the future completes successfully or fails, so the sample is stopped in both cases. The `catch` block handles the case where the method creating the future throws a synchronous error before returning.

If the future can be cancelled, verify that cancellation actually leads to the completion callback. With custom executors or asynchronous APIs, ensure all termination paths—success, exception, timeout, and cancellation—stop the sample exactly once.

Do not call `stop()` immediately after creating the future if the task is still running. Doing so causes LongTaskTimer to stop observing prematurely.

## 8. Distinguishing LongTaskTimer and Timer

The two meters have complementary goals:

| Characteristic | Timer | LongTaskTimer |
|---|---|---|
| Recording time | When the operation completes | While the operation is running |
| Execution count | Count of recorded runs | Number of active samples |
| Duration | Duration of completed runs | Current duration of running runs |
| Historical duration distribution | Histograms/percentiles configurable | Not its primary purpose |
| Detecting hung tasks | Usually must wait for task to end for a sample | Can observe increasing duration |
| Example | Duration of an HTTP request | Sync batch currently running for 20 minutes |

If both perspectives are needed, record the same operation with two meters having different names: LongTaskTimer to track active state and Timer to save duration after completion. Only do this when both questions are necessary; avoid creating meters with duplicate meanings.

Example:

~~~java
LongTaskTimer.Sample active = longTaskTimer.start();
Timer.Sample completed = Timer.start(registry);

try {
    refreshData();
} finally {
    active.stop();
    completed.stop(completedTimer);
}
~~~

In this example, LongTaskTimer provides information while the refresh is running. Timer records the complete duration when the `finally` block executes. If the task fails, Timer still records the execution duration; you can classify results using a bounded tag or separate meters if distinguishing success/failure is required.

## 9. Observing Duration and Active Tasks on Dashboards

LongTaskTimer provides active measurements to the registry for export. Exact time-series names and structures depend on the backend and naming convention. When using Prometheus or another system, check the scrape endpoint or actual ingested data to see the exported metric names.

A dashboard for a data refresh task can display:

- Number of running refreshes.
- Total active duration of refreshes.
- Largest active duration.
- Completed Timer to view durations of finished refreshes.
- Separate Counter to count successful or failed refreshes.

Do not interpret total active duration as the real wall-clock time of the entire process when multiple runs execute in parallel. For example, two tasks running together for 5 minutes yield a total active duration of about 10 minutes.

An alert can be based on active duration exceeding an expected threshold. For instance, if a refresh usually finishes in 2 minutes but an active sample has lasted 15 minutes, that is a sign to investigate. Thresholds must be based on SLAs, batch sizes, and valid data variance.

## 10. Cardinality and Tags

LongTaskTimer can be registered with tags having a small set of values:

~~~java
LongTaskTimer refresh = LongTaskTimer.builder("data.refresh")
        .tag("source", "inventory")
        .tag("mode", "full")
        .register(registry);
~~~

Tags such as `source=inventory|pricing` or `mode=full|incremental` are useful when the catalog of values is bounded.

Do not put task IDs, batch IDs, request IDs, user IDs, or timestamps into tags. A LongTaskTimer with a new tag set per run can create a very large number of time series. If you need to trace a specific task, use logs or tracing with an appropriate correlation ID; metrics should aggregate by stable groups.

## 11. Testing LongTaskTimer

You can use `SimpleMeterRegistry` to test active task counts and sample stopping:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
LongTaskTimer timer = LongTaskTimer.builder("batch.execute")
        .register(registry);

LongTaskTimer.Sample sample = timer.start();

assertThat(timer.activeTasks()).isEqualTo(1);

sample.stop();

assertThat(timer.activeTasks()).isZero();
~~~

The test ensures a sample is created on start and is no longer active after `stop`.

You should also test the error path:

~~~java
LongTaskTimer.Sample sample = timer.start();
try {
    throw new IllegalStateException("batch failed");
} finally {
    sample.stop();
}
~~~

In an actual test, catch the exception outside this block and verify that `activeTasks()` returns to 0. That confirms `finally` always stops the sample when the operation fails.

Cases to cover:

1. Starting a task increments the active task count by one.
2. Multiple concurrent tasks make the count reflect the number of running samples.
3. When a task completes, the count decreases accordingly.
4. Exceptions do not leave a sample in the active state.
5. Completed or cancelled futures stop the sample according to the asynchronous API's lifecycle.
6. Tags do not contain dynamic IDs.

Do not test exact duration by comparing against a fixed number of milliseconds in unit tests, as test execution scheduling can vary. If duration must be checked, use wide time ranges and verify units/values in a stable manner.

## 12. Common Mistakes

**Using Timer for very long tasks and waiting for completion to view duration.** If you need to see running tasks, use LongTaskTimer.

**Not stopping the sample in `finally`.** An exception can leave a finished task still reported as active. Always ensure the sample is stopped on every termination path.

**Starting the sample on submit instead of when the worker runs.** Time waiting in the executor queue is mistakenly counted as execution time. Start the sample inside the task body.

**Stopping the sample immediately after creating the future.** The task is still running while metrics stop tracking it. Stop in the completion callback or equivalent mechanism.

**Assuming LongTaskTimer prevents overlapping task runs.** It only observes active run counts. You need a scheduler, lock, or coordination mechanism to control concurrency.

**Interpreting total duration as wall-clock time.** Multiple samples running in parallel make total duration greater than real elapsed time. Use max duration if you want to see the longest active run.

**Using LongTaskTimer to store completion duration history.** Once a sample stops, it is no longer an active task. Use Timer if you need duration statistics of completed runs.

**Putting per-task IDs into tags.** This causes high cardinality. Use tags with a small set of values and logs/traces for specific identifiers.

## 13. Implementation Checklist

- [ ] Tasks are long enough to warrant observation while still running.
- [ ] The meter is registered once and reused.
- [ ] Each run creates exactly one sample.
- [ ] The sample is stopped in `finally` or an equivalent completion callback.
- [ ] For async tasks, the sample lives until work actually terminates.
- [ ] Time waiting in executor queues is measured separately if needed.
- [ ] Active task count is understood as the number of running samples, not historical run count.
- [ ] Timer is used alongside if post-completion duration history is required.
- [ ] Tags have low cardinality and contain no task IDs.
- [ ] Dashboards distinguish total active duration from maximum duration.

## 14. Conclusion

LongTaskTimer helps observe long-running tasks while they are still executing. Each execution starts a sample and must stop the sample when the work finishes, including on exceptions, timeouts, or cancellation. Active task count, total active duration, and max duration measurements help identify prolonged, overlapping, or apparently stuck tasks.

For scheduled tasks, batch processing, and data refreshes, place sample boundaries around the work actually being executed. Start the sample inside the worker for asynchronous tasks, keep tags low-cardinality, and combine with Timer if completion duration distributions are needed. This implementation provides operational signals while waiting for tasks to finish.
