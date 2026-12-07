# Reading Published Data and Verifying Behavior When a Task Finishes or Fails

Micrometer LongTaskTimer tracks tasks that may run long enough to require observation while they are still active. Unlike a regular Timer, LongTaskTimer publishes the number of running tasks, the total elapsed time of running tasks, and the duration of the longest-running task. When a task ends, application code must stop the sample so LongTaskTimer removes that task from the active set.

LongTaskTimer data describes **the state of currently running tasks at the time of reading**. It does not retain the duration history of completed tasks. To analyze durations after completion, record additionally into a regular Timer. When a task ends via exception, rejection, or cancellation, the sample still must be stopped in cleanup so the active task count is not inaccurately retained.

## 1. What Metrics Does LongTaskTimer Publish?

LongTaskTimer fits work with long or unpredictable execution times, such as generating reports, synchronizing data, batch processing, running migrations, or executing a background workflow. While the work is running, the meter provides three main measurements:

| Measurement | API | Meaning |
|---|---|---|
| Active task count | **activeTasks()** | Number of samples started and not yet stopped |
| Total running duration | **duration(TimeUnit)** | Total elapsed duration of all currently active tasks |
| Longest-running task | **max(TimeUnit)** | Largest duration among currently active tasks |

For example, at one point three reports are being generated. They have been running for 10 seconds, 15 seconds, and 20 seconds respectively. LongTaskTimer can publish:

- **activeTasks()** equal to 3.
- **duration(TimeUnit.SECONDS)** approximately 45 seconds.
- **max(TimeUnit.SECONDS)** approximately 20 seconds.

Duration values continue increasing while tasks keep running. If the 20-second task completes and its sample is stopped, the active task count drops to 2; total active time and the max value are recalculated over the remaining two tasks. These values are not the historical total across every task ever run.

## 2. Registering LongTaskTimer and Starting a Sample

LongTaskTimer is registered in `MeterRegistry` like other meters. Each time a task starts, call **start()** to receive a `Sample` representing that run.

~~~java
LongTaskTimer reportTimer = LongTaskTimer.builder("reports.generation")
    .description("Track currently running report generation tasks")
    .register(meterRegistry);

LongTaskTimer.Sample sample = reportTimer.start();
~~~

Calling `start` makes an active task appear in LongTaskTimer. If multiple reports run concurrently, each run needs its own `Sample`. **activeTasks()** counts unstopped Samples, not the number of task types or registered meters.

A complete usage pattern:

~~~java
public void generateReport(ReportRequest request) {
    LongTaskTimer.Sample sample = reportTimer.start();

    try {
        reportGenerator.generate(request);
    } finally {
        sample.stop();
    }
}
~~~

The `finally` block guarantees the sample is stopped when the method completes normally or when an exception propagates out. If **stop()** is omitted, LongTaskTimer keeps treating that sample as active and its duration continues growing, even though the actual work has ended.

Every `start` call must have a corresponding stop point. Do not share one `Sample` across multiple independent executions and do not call `stop` multiple times for the same run.

## 3. Reading Measurements While a Task Is Still Running

The application can read measurements directly from LongTaskTimer. These are aggregate values of all samples active at the moment of the call:

~~~java
long active = reportTimer.activeTasks();

double totalActiveSeconds =
    reportTimer.duration(TimeUnit.SECONDS);

double longestActiveSeconds =
    reportTimer.max(TimeUnit.SECONDS);
~~~

The three returned values have different interpretations:

- **active** shows how many tasks are not yet finished according to instrumentation.
- **totalActiveSeconds** sums the elapsed time of all currently running tasks.
- **longestActiveSeconds** shows how long the longest-running active task has been running.

Do not read `duration` as the total time spent across the whole day or the total duration of completed reports. When no active samples remain, the active task count and active duration measurements return to 0.

If there are multiple types of work, use separate meter names or tags with a bounded value set to distinguish them. For instance, **reports.generation** can track report generation tasks, while **imports.execution** tracks data import tasks. Do not attach individual report IDs or run IDs as tags because those IDs have high cardinality.

## 4. Published Data While Running and After Stopping

LongTaskTimer typically exports active measurements via the registry or exporter. Backends may translate names and units according to their own conventions, so specific metric names can differ across systems. With a Prometheus registry, measurements are usually exported as separate series for active task count, total active duration, and maximum active duration.

You can observe the data across the lifecycle:

| Point in Time | activeTasks | duration | max |
|---|---:|---:|---:|
| No tasks yet | 0 | 0 | 0 |
| First task runs for 8 seconds | 1 | ~8 seconds | ~8 seconds |
| Second task runs for 5 more seconds | 2 | ~13 seconds | ~8 seconds |
| First task stops | 1 | ~5 seconds | ~5 seconds |
| Second task stops | 0 | 0 | 0 |

This is an illustrative example at read points. Actual values may differ slightly due to scrape timing and export latency.

When a task stops, the sample is no longer part of the active set. Therefore, dashboards cannot use LongTaskTimer to inspect past durations of finished tasks. If duration history is needed, record the result into a separate Timer.

## 5. Stopping the Sample on Success, Exception, or Rejection

The sample must be stopped regardless of which path the task takes to finish. The simplest way is placing **sample.stop()** inside `finally`:

~~~java
public void runImport(ImportRequest request) {
    LongTaskTimer.Sample sample = importLongTaskTimer.start();

    try {
        importService.execute(request);
    } finally {
        sample.stop();
    }
}
~~~

If you want to classify outcomes, hold the result state in a variable with a bounded value set and record a Counter or Timer after stopping the sample:

~~~java
public void runImport(ImportRequest request) {
    LongTaskTimer.Sample sample = importLongTaskTimer.start();
    String result = "failure";

    try {
        importService.execute(request);
        result = "success";
    } catch (ImportRejectedException exception) {
        result = "rejected";
        throw exception;
    } finally {
        long elapsedNanos = sample.stop();

        meterRegistry.timer("imports.execution.duration", "result", result)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
~~~

In the example, LongTaskTimer tracks the import while it runs. On completion, **sample.stop()** returns the elapsed duration in nanoseconds. That duration is recorded into a regular Timer with an outcome tag for post-completion analysis.

The illustrative code must be placed in a component where **importLongTaskTimer** and **MeterRegistry** are injected. The Timer is retrieved from the registry once the outcome is known. In practice, you can use `Timer.Sample` or a dedicated helper method if you need to select the target Timer after knowing the result. Either way, you must still ensure the LongTaskTimer sample is stopped exactly once.

If an exception must be handled or rethrown, record the outcome before rethrowing the exception. Do not let an exception branch skip cleanup. For tasks rejected before actually starting, do not call `start`; if a sample has already been created, stop the sample when deciding not to execute further.

## 6. Handling Cancellation and Interruption

Background tasks can be cancelled by users, timeouts, application shutdown, or thread interruption. When task code exits through `finally`, the sample is stopped and no longer counted in **activeTasks()**.

~~~java
public void executeWithCancellation() {
    LongTaskTimer.Sample sample = backgroundTaskTimer.start();

    try {
        worker.run();
    } catch (CancellationException exception) {
        throw exception;
    } finally {
        sample.stop();
    }
}
~~~

If the task uses interruption to request stopping, do not swallow the interrupt signal. When catching `InterruptedException`, usually restore the interrupt status after performing cleanup:

~~~java
public void executeInterruptibly() {
    LongTaskTimer.Sample sample = backgroundTaskTimer.start();

    try {
        worker.runInterruptibly();
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Task interrupted", exception);
    } finally {
        sample.stop();
    }
}
~~~

The example above converts `InterruptedException` into an application exception after restoring the interrupt flag. Depending on the API contract, you can declare `throws InterruptedException` directly rather than wrapping the exception. The core point is that every controlled exit path passes through `finally`.

No cleanup mechanism in Java guarantees execution if the process is forcefully killed, the host loses power, or the JVM crashes. In those scenarios, the process and registry terminate; the backend may retain previously scraped samples until they expire or are marked stale according to backend rules. LongTaskTimer is not a durable store for task state.

## 7. Combining LongTaskTimer with Timer for Both Status and History

LongTaskTimer and Timer solve two different questions:

| Need | LongTaskTimer | Timer |
|---|---|---|
| Knowing how many tasks are currently running | Yes, via activeTasks | Not directly |
| Tracking total duration of running tasks | Yes, via duration | No |
| Finding the longest-running task | Yes, via max | No |
| Recording duration after a task finishes | Does not store completion history | Yes |
| Analyzing histograms/percentiles of finished tasks | Not the purpose of this meter | Yes, depending on configuration |
| Measuring short, frequent code blocks | Possible, but not the best choice | Suitable |

If a dashboard needs to know how long a batch has been running and, once finished, analyze the duration distribution, use both meters. LongTaskTimer provides signals while the batch is active; Timer records the duration when the batch completes.

~~~java
public void runBatch(Batch batch) {
    LongTaskTimer.Sample activeSample = batchLongTaskTimer.start();
    Timer.Sample completedSample = Timer.start(meterRegistry);
    String result = "failure";

    try {
        batchProcessor.process(batch);
        result = "success";
    } catch (BatchRejectedException exception) {
        result = "rejected";
        throw exception;
    } finally {
        activeSample.stop();

        completedSample.stop(
            meterRegistry.timer("batch.execution.duration", "result", result)
        );
    }
}
~~~

The example uses LongTaskTimer to publish running status and `Timer.Sample` to record completion duration by outcome. `Timer.Sample` does not replace LongTaskTimer; the two samples have distinct purposes and lifecycles. For the meter **batch.execution.duration**, keep the tag key set stable and bound the values of the **result** key.

If only post-completion duration of work is needed, Timer is usually enough. There is no need to register a LongTaskTimer for every short method or every request if there is no need to observe active tasks.

## 8. Reading Data in Spring Boot and Monitoring Backends

In a Spring Boot application with Actuator, meters registered in `MeterRegistry` can be inspected via the metrics endpoint when the endpoint is enabled and access is permitted. The overview endpoint lists meter names; the detail endpoint takes a meter name to return its measurements and corresponding tags. Displayed metric names and response structures depend on the Spring Boot version, registry, and configuration.

When verifying LongTaskTimer, confirm:

1. The meter is registered with the expected name.
2. When a task begins, `activeTasks` increases.
3. While the task runs, `duration` grows over time and `max` reflects the longest active task.
4. When the task finishes or throws an exception, `activeTasks` decreases after the sample stops.
5. When no tasks remain, active-set measurements return to 0.
6. If a companion Timer exists, the Timer's count and total time increase after the task finishes.

With periodic scrape systems, not every change appears immediately on dashboards. If a task starts and finishes between two scrapes, the backend may fail to observe that task's active state. This is a time-sampling limitation of the monitoring system, not necessarily an instrumentation bug. For short tasks, Timer is better suited to capture completion duration.

Do not expose administrative metrics endpoints publicly without access controls. Endpoints can reveal component names, internal operational structure, and operational details; restrict exposure and access permissions according to deployment configuration.

## 9. Testing the LongTaskTimer Lifecycle

Tests should verify start time, active state, and stop time. With `SimpleMeterRegistry`, you can check **activeTasks()** directly:

~~~java
@Test
void activeTaskIsRemovedAfterSampleStops() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        LongTaskTimer timer = LongTaskTimer.builder("batch.execution")
            .register(registry);

        LongTaskTimer.Sample sample = timer.start();

        assertEquals(1, timer.activeTasks());

        sample.stop();

        assertEquals(0, timer.activeTasks());
        assertEquals(0.0, timer.duration(TimeUnit.SECONDS), 0.0001);
        assertEquals(0.0, timer.max(TimeUnit.SECONDS), 0.0001);
    }
}
~~~

This test verifies that a running sample is counted as an active task and removed from the active set after `stop`. Do not assert that a completed task's duration is retained in LongTaskTimer; if history needs verification, test a separate Timer.

You should also test the error path:

~~~java
@Test
void activeTaskIsRemovedWhenWorkFails() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        LongTaskTimer timer = LongTaskTimer.builder("batch.execution")
            .register(registry);

        assertThrows(
            IllegalStateException.class,
            () -> runWithLongTaskTimer(timer, () -> {
                throw new IllegalStateException("processing failed");
            })
        );

        assertEquals(0, timer.activeTasks());
    }
}

private void runWithLongTaskTimer(
        LongTaskTimer timer,
        Runnable work) {

    LongTaskTimer.Sample sample = timer.start();
    try {
        work.run();
    } finally {
        sample.stop();
    }
}
~~~

In real tests, add cases for cancellation, interruption, and multiple concurrent samples. When testing duration increasing over time, avoid relying on long sleeps or exact nanosecond comparisons; verify monotonic increase or use a controllable clock if the implementation and configuration allow.

## 10. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Not calling **sample.stop()** | Completed task stays counted as active, duration keeps growing | Stop the sample in `finally` |
| Stopping the sample only on the success path | Exception or cancellation leaks active state | Use a single common cleanup point |
| Calling `stop` multiple times for one sample | Can cause incorrect recording or undesired behavior | Each `start` has exactly one `stop` |
| Reading `duration` as historical total | Dashboards lose data once tasks end | Use Timer for duration history |
| Using LongTaskTimer for all short requests | Creates extra samples and unnecessary overhead | Use Timer for short, frequent operations |
| Using task ID as a tag | Cardinality grows with run count | Use bounded task groups |
| Assuming the backend sees every task | Short tasks can finish between scrapes | Combine with Timer to record completion duration |
| Assuming `finally` runs when the JVM is killed | False assumptions about cleanup | Design the system not to depend on metrics as a durable state store |

## 11. Implementation Checklist

- [ ] Use LongTaskTimer for tasks long enough to need observation while active.
- [ ] Call `start` per run and keep a separate Sample.
- [ ] Read `activeTasks`, `duration(TimeUnit)`, and `max(TimeUnit)` with their active semantics.
- [ ] Call `sample.stop()` in `finally` to handle success, exceptions, cancellation, and interruption.
- [ ] Do not stop a sample multiple times.
- [ ] Use an additional Timer if post-completion duration history is needed.
- [ ] Keep tags to a bounded value set; do not put per-run IDs in tags.
- [ ] Test both success and failure paths and verify active tasks return to 0.
- [ ] Consider the scrape interval when explaining why short tasks do not appear on dashboards.
- [ ] Do not use LongTaskTimer as a store for business state or history.

LongTaskTimer shows which work is still underway and how long it has been running at read time. When a task ends, stop the sample so active metrics update; if completed duration analysis is needed, record additionally into a Timer. Place cleanup in `finally` and test both success and failure so published data reflects the actual task lifecycle.
