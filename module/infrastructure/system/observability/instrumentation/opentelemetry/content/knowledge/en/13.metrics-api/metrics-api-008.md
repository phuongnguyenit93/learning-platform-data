# Distinguishing Recording Changes from Observing Cumulative Totals in Callbacks

When recording an event-counting metric, OpenTelemetry Java lets an application update the value right when an event occurs or read an existing total via a callback when the SDK collects metrics. These two approaches look similar because both can produce a Counter, yet the value passed to the API carries a different meaning:

- With a **synchronous Counter**, the application records the change incurred since the previous call, such as `add(1)` when a job finishes or `add(batchSize)` when a batch completes.
- With an **ObservableCounter**, the callback records the current cumulative total maintained by the data source, such as the total number of jobs completed since the counter started.

Distinguishing these two recording models is essential for the SDK and backend to calculate deltas, cumulative values, rates, and total event counts accurately. Passing a cumulative total into a synchronous Counter on every collection causes values to be summed repeatedly. Passing a change (delta) into an ObservableCounter causes the SDK to treat each delta as a new total and misinterpret the time series.

## 1. Two Ways to Express the Same Quantity

Suppose a worker runtime has completed 100 jobs in total at the first observation, 120 jobs at the second, and 145 jobs at the third.

This information can be fed into OpenTelemetry in two ways:

1. **Recording changes:** as jobs finish, the application calls Counter with the newly completed count. Calls might be `add(100)`, `add(20)`, and `add(25)` if simulating three intervals.
2. **Observing cumulative totals:** the callback reads the current value from the source and records `100`, `120`, and `145` respectively.

```mermaid
flowchart TD
    A[Job completion event] --> B{Does the app receive each delta?}
    B -->|Yes| C[Counter.add(delta)]
    B -->|No, source already holds current total| D[ObservableCounter callback]
    C --> E[SDK aggregation]
    D --> E
    E --> F[MetricReader / Exporter]
    F --> G[Collector / Backend]
```

Both paths can describe the same business quantity, but they cannot follow the same recording rule. Choose the path based on the data source: if the application controls individual events, record changes; if a library or runtime already keeps a cumulative counter, read the total in a callback.

## 2. Synchronous Counter Receives Deltas (Changes)

`Counter` is a synchronous instrument with monotonically increasing semantics. Each `add()` call supplies the number of new events that occurred since the previous recording. The SDK sums those calls into the series total.

```java
LongCounter completedJobs = meter.counterBuilder("app.jobs.completed")
    .ofLongs()
    .setDescription("Number of jobs completed")
    .setUnit("{job}")
    .build();

// Called right when a job completes.
completedJobs.add(1);
```

If a batch completes 25 jobs, you can record once with a delta of 25:

```java
completedJobs.add(batch.completedCount());
```

The passed value is the number of jobs just completed in that batch, not the total number of jobs completed since application startup. If the runtime's current cumulative total is 145, do not call `completedJobs.add(145)` on every polling cycle.

### When to Use a Synchronous Counter?

A synchronous Counter fits when code knows the event or change at the exact moment it occurs:

- An order is created successfully.
- A message finishes processing.
- A retry is executed.
- A batch of N records completes.
- An API call is counted toward total requests.

The advantage is that the application does not have to maintain an extra counter solely for a callback to read. The instrument is updated right where business logic happens, while the SDK handles aggregation and export.

## 3. ObservableCounter Callbacks Record Cumulative Totals

`ObservableCounter` is an asynchronous instrument. The SDK invokes the callback when collecting metrics; the callback reads the current total from the source and records the observation via `record()`.

```java
ObservableLongCounter runtimeCompletedJobs = meter
    .counterBuilder("runtime.jobs.completed")
    .ofLongs()
    .setDescription("Cumulative jobs completed by the worker runtime")
    .setUnit("{job}")
    .buildWithCallback(measurement -> {
        long total = workerRuntime.completedJobCount();
        measurement.record(total);
    });
```

In this example, `workerRuntime.completedJobCount()` must return the runtime's current cumulative total. The callback does not compute a difference from the previous read and does not record only jobs newly finished since the last collection. The SDK takes the cumulative observations and applies the aggregation/temporality suited to the export pipeline.

When an external source already has a cumulative counter, `ObservableCounter` brings that value into OpenTelemetry without having to translate each library event into an `add()` call. This is ideal for MBeans, runtimes, library clients, or systems that only expose a snapshot of total events.

### Callbacks Only Observe—They Do Not Update the Source Counter

A callback should read the value from the data source and record an observation. Do not increment the source counter inside the callback, because the callback runs on the collection cadence rather than on business events.

```java
// Correct: reads current total.
measurement.record(workerRuntime.completedJobCount());

// Incorrect: increments source every time the SDK collects metrics.
measurement.record(workerRuntime.incrementAndGetCompletedJobs());
```

If the callback increments the counter itself, merely having the SDK collect metrics alters the business quantity. Collection frequency would then change the measured result, and the data would no longer reflect actual completed jobs.

## 4. Same Event Sequence, Two Equivalent Ways to Record

Suppose total completed jobs increase as follows:

| Observation | Cumulative Total at Source | Change Since Previous |
|---|---:|---:|
| T1 | 100 | 100 since series start |
| T2 | 120 | 20 |
| T3 | 145 | 25 |

With a synchronous Counter, the application records changes `100`, `20`, `25` at the corresponding moments. With an ObservableCounter, the callback records totals `100`, `120`, `145` on successive collections.

Depending on the metric reader/exporter, data can be exported with cumulative temporality or delta temporality. Conceptually:

| Export | Cumulative Value | Delta Value |
|---|---:|---:|
| T1 | 100 | 100 |
| T2 | 120 | 20 |
| T3 | 145 | 25 |

With cumulative data, data points represent the total from the start of the series up to the current time. With delta data, data points represent the change over an interval. The synchronous API and asynchronous callback each retain their own input meaning; choosing temporality at the SDK/exporter layer does not change the fact that Counter accepts deltas while ObservableCounter accepts cumulative totals.

## 5. Do Not Re-Add a Cumulative Total Using Counter

A common bug is reading the current total from a source and adding it to a Counter on every poll:

```java
// Incorrect: total is cumulative since runtime start.
long total = workerRuntime.completedJobCount();
completedJobs.add(total);
```

If successive reads return `100`, `120`, `145`, the synchronous Counter sums them to `365`, while the real total is `145`. Counter interprets each value as newly incurred increments, so prior totals are summed repeatedly.

If you are forced to use a synchronous Counter against a source that only provides a cumulative total, the application must manage the previous snapshot itself and record only valid differences:

```java
AtomicLong previousTotal = new AtomicLong(0);

void observeRuntimeTotal() {
    long currentTotal = workerRuntime.completedJobCount();
    long previous = previousTotal.getAndSet(currentTotal);

    if (currentTotal >= previous) {
        completedJobs.add(currentTotal - previous);
    } else {
        // Source reset or changed abnormally; handle per reset policy.
        handleCounterReset(previous, currentTotal);
    }
}
```

This is a manual conversion approach that requires handling concurrency, initial reads, resets, and missed intervals between polls. If the source already exposes a cumulative total API and the goal is to observe it, `ObservableCounter` is usually simpler and less risky.

## 6. Do Not Record Deltas into ObservableCounter

The symmetric mistake is computing a delta in a callback and recording that delta as if it were the total:

```java
// Incorrect: callback only records the change since last collection.
long delta = currentTotal - previousTotal;
measurement.record(delta);
```

`ObservableCounter` has monotonic cumulative semantics. The callback must record the current total for each attribute series. If a callback records `100`, `20`, `25` in sequence, the SDK may interpret it as a counter dropping from 100 to 20 and then rising to 25, rather than three consecutive deltas.

Let the SDK perform temporality conversion from cumulative observations based on reader/exporter configuration. Do not compute deltas manually in the callback unless the instrument is designed with different semantics and the corresponding API is chosen.

## 7. Choose ObservableUpDownCounter When the Total Can Rise and Fall

Not every snapshot is a monotonically increasing cumulative counter. For example, active requests, open connections, or pending tasks can go up and down. If a source provides the current total via a callback and the quantity can decrease, `ObservableUpDownCounter` usually fits better than `ObservableCounter`.

```java
ObservableLongUpDownCounter activeConnections = meter
    .upDownCounterBuilder("db.client.connections.active")
    .ofLongs()
    .setDescription("Current number of active database connections")
    .setUnit("{connection}")
    .buildWithCallback(measurement ->
        measurement.record(connectionPool.getActiveConnections()));
```

The callback records the current connection count. The value can be 12 on the first read, 15 on the next, and 9 on the one after. That is valid for a non-monotonic sum. Do not use `ObservableCounter` for quantities that can decrease like this.

## 8. Choose ObservableGauge When Only an Observed Value Is Needed

Some snapshots do not carry sum semantics that can be added across instances. Examples include heap utilization ratio, temperature, or standalone state values. For these quantities, `ObservableGauge` is more appropriate.

```java
ObservableDoubleGauge heapUtilization = meter
    .gaugeBuilder("jvm.memory.heap.utilization")
    .ofDoubles()
    .setUnit("1")
    .buildWithCallback(measurement -> {
        MemoryUsage usage = memoryMxBean.getHeapMemoryUsage();
        if (usage.getMax() > 0) {
            measurement.record((double) usage.getUsed() / usage.getMax());
        }
    });
```

Gauge records the observed value at collection time. It has no cumulative addition rule like Counter. If the backend aggregates data across multiple JVMs, choose a meaningful aggregation for that quantity; do not sum heap ratios across instances and call the result service-wide heap utilization.

## 9. Each Attribute Set Is a Separate Cumulative Series

`ObservableCounter` can record multiple observations with different attribute sets. Each attribute set identifies a separate metric series and must maintain a consistent cumulative total for that series.

```java
AttributeKey<String> queueKey = AttributeKey.stringKey("queue.name");

ObservableLongCounter completedByQueue = meter
    .counterBuilder("worker.jobs.completed")
    .ofLongs()
    .buildWithCallback(measurement -> {
        measurement.record(queueA.completedTotal(),
            Attributes.of(queueKey, "priority"));
        measurement.record(queueB.completedTotal(),
            Attributes.of(queueKey, "standard"));
    });
```

In each callback run, the value for `priority` must be that queue's cumulative total; the value for `standard` must be the other queue's cumulative total. Do not change what an attribute set refers to between collections, such as recording queue A's total on one collection and queue B's total under the same `queue.name` on the next.

Attributes must have a bounded set of values. Do not use job ID, request ID, or user ID as metric attributes because each value can create a new time series. If a queue is removed or a source ceases to exist, understand how the SDK/backend handles series that are no longer observed and avoid recreating the same identity with a fresh counter without a clear reset rule.

## 10. Resets, Restarts, and Monotonicity

`ObservableCounter` requires the observed total to increase monotonically over a series's lifetime. A data source can reset when a runtime restarts, an MBean is recreated, or a counter is zeroed. If the callback returns a value lower than the previous one, the series has either changed lifecycle or the source no longer obeys monotonic semantics.

Cases to distinguish:

- **Process restart:** usually creates a new service instance lifecycle. Resource attributes like `service.instance.id` and a new start time help the backend distinguish the new series from the old one.
- **Counter source reset within the same process:** determine whether the source API exposes reset/start time and how the SDK/exporter/backend interprets resets.
- **Source temporarily unreadable:** do not return `0` as if the total had reset when it is actually a read error. Log the error and follow an appropriate observation policy.
- **Changing attributes:** a new attribute set creates a separate series; do not alter attributes to disguise a reset of the same logical series.

Do not forcibly clamp decreasing values to the old value or arbitrarily add offsets without understanding the source reset. Handling must preserve correctness of start time, temporality, and series identity. If a source cannot guarantee monotonically increasing counts, choose an instrument with more fitting semantics.

## 11. Callbacks Must Be Lightweight, Safe to Read, and Side-Effect-Free

The SDK invokes callbacks during collection. Callbacks should read snapshots from fast, stable sources:

- Use state-reading APIs with predictable response times.
- If the source is updated concurrently, use thread-safe mechanisms like atomics or consistent snapshots.
- Do not call APIs that increment counters, create jobs, or alter business state.
- Do not call databases or slow network services just to fetch a total if a separately updated snapshot can be used.
- Keep names and attributes consistent across collections.
- Do not create instruments or register new callbacks inside a callback.

Example with `AtomicLong`:

```java
AtomicLong completedTotal = new AtomicLong();

// Where the job actually completes:
void onJobCompleted() {
    completedTotal.incrementAndGet();
}

// Callback only reads the cumulative total:
ObservableLongCounter completed = meter.counterBuilder("jobs.completed")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(completedTotal.get()));
```

If the application directly controls completion events, a synchronous Counter incremented right inside `onJobCompleted()` is usually simpler. The `ObservableCounter` example above fits when illustrating an existing cumulative source or an adapter that must read snapshots. Do not maintain an `AtomicLong` merely to replace a synchronous Counter when there is no other integration requirement.

## 12. Comparing Recording vs. Exporting

| Aspect | Synchronous Counter | ObservableCounter |
|---|---|---|
| When recorded | When the event occurs | When the SDK invokes the callback for collection |
| Value accepted by API | Newly incurred change (delta) | Current cumulative total |
| Who manages source total | SDK aggregation sums `add()` calls | External data source maintains total; callback reads it |
| Callback | Not required | Required |
| How delta/cumulative is handled on export | Reader/exporter applies temporality to aggregation | SDK converts from cumulative observations according to selected temporality |
| Fits best | Code controlling individual events | Runtimes/libraries exposing only the current total |
| Typical mistake | Re-adding snapshot totals on each poll | Recording deltas instead of cumulative totals in the callback |

Instrument APIs and export temporality are two separate layers. Synchronous Counter takes per-call changes; ObservableCounter takes cumulative totals per callback. The SDK then exports cumulative or delta according to reader/exporter configuration and capabilities. Do not invert these input semantics just because a backend expects a particular temporality.

## 13. Selection Example in a Spring Boot Application

Suppose an application uses a worker library providing `completedJobCount()`, which is the total jobs completed since worker runtime startup. The application receives no per-job callbacks, yet can read the current total. `ObservableCounter` fits:

```java
@Component
public class WorkerRuntimeMetrics {
    private final ObservableLongCounter completedJobs;

    public WorkerRuntimeMetrics(
            OpenTelemetry openTelemetry,
            WorkerRuntime workerRuntime) {
        Meter meter = openTelemetry.getMeter("com.example.worker");

        this.completedJobs = meter.counterBuilder("worker.jobs.completed")
            .ofLongs()
            .setDescription("Cumulative jobs completed by worker runtime")
            .setUnit("{job}")
            .buildWithCallback(measurement ->
                measurement.record(workerRuntime.completedJobCount()));
    }
}
```

If the application controls every job completion, use a synchronous Counter:

```java
@Component
public class JobMetrics {
    private final LongCounter completedJobs;

    public JobMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.worker");
        this.completedJobs = meter.counterBuilder("worker.jobs.completed")
            .ofLongs()
            .setUnit("{job}")
            .build();
    }

    public void onCompleted() {
        completedJobs.add(1);
    }
}
```

The two examples are alternative integration approaches for the same metric meaning. Do not enable both emitting the same name, same Resource, and same attributes into one pipeline if they reflect the same set of jobs; data will be duplicated or hard to distinguish by source.

## 14. Verifying Metric Accuracy

A small test can verify that callbacks and synchronous Counters are using the right semantics:

1. Initialize the source total to 0.
2. Complete 10 jobs and verify synchronous Counter received a total delta of 10, or callback reads a cumulative total of 10.
3. Complete 4 more jobs; synchronous Counter records an additional 4, ObservableCounter callback records total 14.
4. Collect metrics multiple times without new jobs; Counter receives no extra `add()`, ObservableCounter continues observing total 14.
5. Complete 3 more jobs; the new delta is 3 and the new observed total is 17.
6. Check metric export under both cumulative and delta temporality if the pipeline supports them, confirming results match configuration.
7. Test source resets/restarts in a test environment and confirm start time/instance identity is handled properly.
8. Verify the callback does not mutate the source counter and creates no side effects.

Conceptual expected results table:

| Event | Synchronous Counter Receives | ObservableCounter Callback Reads |
|---|---|---:|
| 10 jobs completed | `add(10)` | `record(10)` |
| No new jobs, next collection | No `add()` call | `record(10)` |
| 4 jobs completed | `add(4)` | `record(14)` |
| No new jobs, next collection | No `add()` call | `record(14)` |
| 3 jobs completed | `add(3)` | `record(17)` |

With cumulative temporality, the total is represented rising from 10 to 14 and then 17. With delta temporality, the intervals have deltas of 10, 4, and 3 respectively; collections with no new events have a delta of 0 or omit data points depending on aggregation/exporter behavior. Verify against your specific SDK and exporter.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `Counter.add(total)` on every poll | Total is summed repeatedly | Use ObservableCounter or calculate deltas properly |
| Callback records `deltaSinceLastRead` into ObservableCounter | Observations can drop and violate monotonic semantics | Record the current cumulative total |
| Callback increments source counter | Collection cadence alters the numbers | Callbacks only read snapshots with no side effects |
| Using ObservableCounter for counts that can decrease | Violates monotonically increasing semantics | Use ObservableUpDownCounter or ObservableGauge |
| Using ObservableGauge for cumulative event totals | Fails to convey monotonic sum semantics | Use ObservableCounter |
| Reading a slow source in callback | Collection stalls or times out | Read a separately updated snapshot/cache |
| Switching an attribute set to a different source | Metric series loses semantic continuity | Keep identity stable or intentionally create a new series |
| Source resets without handling start time | Deltas/rates can be wrong or read as abnormal drops | Define reset semantics and instance identity |
| Same quantity exported via both paths | Duplicate data or erroneous summing | Pick one authoritative source for that metric |

## 16. Workflow for Choosing a Recording Method

Before creating an instrument, answer these questions:

1. Does the application directly observe every event or incremental change?
2. If yes, can `add(delta)` be called right where the event happens?
3. If no, does a source expose a monotonically increasing cumulative total?
4. Can the source reset or decrease within the same lifecycle?
5. Is the value a total summable across instances or purely a current state?
6. Do attributes identify a stable cumulative series?
7. Does the reader/exporter output cumulative or delta temporality?
8. Can the callback read a fast, thread-safe, side-effect-free snapshot?

If the application controls events, choose synchronous Counter and record changes. If an external source exposes only a cumulative total, choose ObservableCounter and record that total in the callback. If a snapshot can rise and fall, consider ObservableUpDownCounter; if it is purely a current non-additive value, use ObservableGauge.

## 17. Design Principles

Synchronous Counter accepts incremental changes incurred when events happen. ObservableCounter callbacks record the current cumulative total maintained by a source. The SDK and metric reader/exporter handle aggregation and temporality afterward; applications should not invert these two meanings just to match how a backend exports data.

Choose Counter when code controls individual events; choose ObservableCounter when observing an existing cumulative counter. Keep callbacks read-only, ensure totals increase monotonically per attribute set, handle resets per source lifecycle, and verify both cumulative and delta outputs. Clearly separating incremental changes from cumulative totals ensures metrics accurately reflect event counts without double-counting across collection cycles.
