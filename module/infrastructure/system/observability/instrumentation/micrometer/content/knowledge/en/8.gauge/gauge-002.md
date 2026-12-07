# Fluctuations Between Two Samples and Unretained Information

A Gauge in Micrometer is used to observe **the current value of a state that can increase or decrease**. Examples include the number of items waiting in a queue, the number of open connections, the number of running tasks, or the amount of memory currently in use.

A Gauge is read at the moment the registry or backend samples. It does not record every individual change to the object and does not store a history of every value it passed through. Therefore, if a value rises and falls completely between two samples, the monitoring system may not see that fluctuation.

Understanding this limitation helps choose the right meter: a Gauge is suited for observing current state; Counter, Timer, and DistributionSummary are better suited when you need to record events, durations, or the distribution of values that occurred.

## 1. A Gauge Reflects the Value at Sampling Time

A Gauge is typically attached to an object or a state-reading function. When the backend collects metrics, the registry invokes that function to read the value at that moment.

For example, a queue whose depth changes over time:

```text
Time            Queue depth
t0              2
t0 + 1s         8
t0 + 2s         15
t0 + 3s         4
t0 + 4s         2
```

If the backend only samples at `t0` and `t0 + 4s`, the data received may only be:

```text
t0              2
t0 + 4s         2
```

The values 8, 15, and 4 occurred in the application, but were not captured by any sample. A Gauge has no internal buffer to replay those intermediate values.

```mermaid
flowchart LR
    A["State changes continuously<br/>2 → 8 → 15 → 4 → 2"]
    B["Sample 1<br/>reads 2"]
    C["Sample 2<br/>reads 2"]
    D["Metrics backend<br/>stores only received samples"]
    A --> B
    A --> C
    B --> D
    C --> D
```

The Gauge is not wrong when only two values of 2 appear. It answered its exact question: at sampling time, what is the queue depth? The question "what peak depth did the queue reach between two samples?" is a different requirement and needs a different recording mechanism.

## 2. Scrape or Publish Interval Determines Observation Timing

Gauge observation frequency depends on the collection mechanism of the registry and backend:

- With pull-based systems like Prometheus, the backend actively scrapes the metrics endpoint on a configured interval.
- With push registries, the registry typically sends metrics on the schedule configured for the registry.
- In tests or when reading directly from the registry, test code can call `gauge.value()` at a time of its choosing.

The application can change state thousands of times between two scrapes. Those changes do not automatically produce thousands of metric samples. The backend only receives the value the Gauge returns at collection times.

For example, a Prometheus scrape configuration may set a 15-second interval:

```yaml
scrape_configs:
  - job_name: order-service
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - order-service:8080
```

If a queue spikes to 500 items and returns to 20 during the 15 seconds between two scrapes, Prometheus may only record 20 on both occasions. Reducing the scrape interval can increase the chance of catching short fluctuations, but it does not guarantee every change is observed and increases collection count, storage, and system load.

Therefore, do not treat increasing scrape frequency as a substitute for event instrumentation. First determine the question to answer: current state, peak level, number of threshold breaches, or full event history.

## 3. Example Gauge Tracking Queue Depth

You can register a Gauge to track an object holding current state. The example below uses `AtomicInteger` to represent the number of pending tasks:

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

@Component
public class WorkerQueueMetrics {

    private final AtomicInteger pendingJobs = new AtomicInteger();

    public WorkerQueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.queue.depth",
                pendingJobs,
                AtomicInteger::get
            )
            .description("Number of jobs waiting to be processed")
            .register(registry);
    }

    public void jobEnqueued() {
        pendingJobs.incrementAndGet();
    }

    public void jobDequeued() {
        pendingJobs.updateAndGet(current -> Math.max(0, current - 1));
    }

    public int currentDepth() {
        return pendingJobs.get();
    }
}
```

The Gauge reads `pendingJobs.get()` when sampled. The enqueue and dequeue methods update state in the application; they do not ask the Gauge to record every value.

In this example, the `pendingJobs` object is held in a bean field so it remains alive throughout the component's lifecycle. This is an important point: a Gauge typically holds a weak reference to the tracked object. If the application only passes a temporary object to the Gauge and retains no other strong reference, the object may be reclaimed by the garbage collector and the Gauge may return `NaN`.

For a real queue, measure the queue structure itself or a state counter updated at the exact moment enqueue/dequeue succeeds. Incrementing the counter before enqueue succeeds or decrementing it when dequeue fails will cause the Gauge to reflect an inaccurate state.

## 4. Short Fluctuations Can Disappear Completely

Consider a worker processing a queue. The backend scrapes every 10 seconds:

| Time | Event | Depth |
|---|---|---:|
| 00:00:00 | Backend scrape | 5 |
| 00:00:02 | Many jobs arrive | 40 |
| 00:00:04 | Worker processes quickly | 8 |
| 00:00:06 | Queue temporarily empty | 0 |
| 00:00:08 | New jobs arrive | 12 |
| 00:00:10 | Backend scrape | 5 |

The backend only stores two samples:

| Time | Observed value |
|---|---:|
| 00:00:00 | 5 |
| 00:00:10 | 5 |

From these two samples, the dashboard cannot conclude that the queue stayed steady at 5. Nor can it recover the peak of 40 or the moment the queue dropped to 0. Those values do not exist in the stored sample series.

If the goal is to alert whenever the queue ever exceeds 30 even briefly, relying solely on a Gauge scraped every 10 seconds can miss the situation. You need to additionally record threshold-breach events or maintain a high-water mark so the backend has an opportunity to observe it.

## 5. How Gauge Differs from Counter, Timer, and DistributionSummary

Different meters answer different questions:

| Meter | Records | Stores every application fluctuation? | Appropriate question |
|---|---|---|---|
| **Gauge** | Current value at sampling time | No | How many jobs are waiting right now? |
| **Counter** | Cumulative event count | Records each counter increment | How many jobs have completed? |
| **Timer** | Operation count and duration | Records each recording | How long do processing runs take? |
| **DistributionSummary** | Recorded numeric samples | Records each recording | How are recorded payload sizes distributed? |

Examples:

- Want to know how many jobs are currently waiting: Gauge `worker.queue.depth`.
- Want to know total completed jobs: Counter `worker.jobs.completed`.
- Want to know processing time per job: Timer `worker.job.processing`.
- Want to know payload size distribution: DistributionSummary `worker.payload.size`.

If you only use a Gauge to observe completed job counts on a continuously increasing counter variable, changes between two scrapes will not be preserved as individual events. A Counter is designed for cumulative event counts and the backend can compute its rate of increase over time.

Similarly, if you want to know the processing time of individual tasks or latency percentiles, record them with a Timer. A Gauge measuring the elapsed time of a currently running task at sampling time cannot replace the duration history of completed tasks.

## 6. When You Need to Retain Fluctuation Information

First determine the type of information that needs to be stored:

### Counting Occurrences

Use a Counter to record each event when it happens:

```java
Counter queueSaturationEvents = Counter.builder(
        "worker.queue.saturation.events"
    )
    .description("Number of times the queue reached its saturation threshold")
    .register(registry);

void onQueueSaturated() {
    queueSaturationEvents.increment();
}
```

Each time the queue reaches the saturation condition, the application increments the counter. The backend can compute the event count in a time window or the event rate. If you need to count threshold crossings accurately, clearly define what constitutes a single crossing; avoid incrementing the counter continuously on every check while the state remains above the threshold.

### Recording the Distribution of Observed Values

Use a `DistributionSummary` when the application actively records individual numeric samples:

```java
DistributionSummary observedQueueDepth = DistributionSummary.builder(
        "worker.queue.depth.observed"
    )
    .description("Queue depth values recorded by the application")
    .register(registry);

void recordQueueDepth(int depth) {
    observedQueueDepth.record(depth);
}
```

Here, each call to `recordQueueDepth(...)` records a sample into `DistributionSummary`. This differs from a Gauge: `DistributionSummary` retains statistical information about the recorded values, whereas a Gauge only reads the current state when sampled.

Only record samples at meaningful points, such as after processing a batch or upon a state transition event. Recording a sample on every tight loop iteration can increase instrumentation overhead and skew the distribution meaning.

### Tracking Duration

Use a `Timer` when you need to record the duration of each operation:

```java
Timer processingTimer = Timer.builder("worker.job.processing")
    .description("Time spent processing a job")
    .register(registry);

processingTimer.record(() -> processJob(job));
```

A Timer records each execution and its corresponding duration. Histograms or percentiles can be configured as appropriate to analyze latency distribution.

### Retaining the Highest Level

If the question is "what is the highest level the queue reached during this period?", the application can maintain a separate high-water mark:

```java
private final AtomicInteger queueHighWaterMark = new AtomicInteger();

void updateQueueDepth(int currentDepth) {
    queueHighWaterMark.accumulateAndGet(
        currentDepth,
        Math::max
    );
}
```

Then register a Gauge for `queueHighWaterMark`. However, to retain peaks per time window, the application must clearly define when a window starts and ends, and how the peak value is reset or rolled over. If it resets immediately after a scrape but the backend misses a scrape, the peak can still be lost. You can use an application-managed window or record observed values into a `DistributionSummary` depending on the analytical question.

## 7. Configuring and Interpreting Time Series

A Gauge outputs value samples over time. The backend stores the samples it received, so analytical capability depends on the scrape/publish interval and backend retention.

Common analytical approaches:

- Viewing the current value to know the state right now.
- Viewing trends over time to recognize whether the state is rising or falling.
- Finding the maximum value among stored samples to detect the highest level the backend actually observed.
- Comparing against a threshold to alert when a collected sample exceeds the threshold.

Example PromQL with an exported Gauge metric:

```promql
worker_queue_depth
```

Find the maximum over 5 minutes among collected samples:

```promql
max_over_time(worker_queue_depth[5m])
```

This expression only computes the max over samples Prometheus has stored. If the value 40 appeared and disappeared between two scrapes, `max_over_time` cannot reconstruct that value 40.

This is an important distinction between **the max of observed samples** and **the true max of state in the application**. To get the true max, the application itself must retain or record the peak before it disappears.

## 8. Common Mistakes When Using Gauge

- **Expecting a Gauge to record every change:** A Gauge is only read when sampled; intermediate changes can be lost.
- **Using a Gauge to count events:** A Counter is more appropriate when each event needs to be recorded.
- **Using a Gauge to measure completed durations:** A Timer is more appropriate for individual executions.
- **Not holding a strong reference to the tracked object:** The object may be reclaimed by the garbage collector, causing the Gauge to no longer have a valid value.
- **Reading a state that does not represent the intended data:** Choose the right state source and ensure updates happen at the right time.
- **Increasing scrape frequency without considering cost:** More frequent collection increases load and data volume while still not guaranteeing every fluctuation is captured.
- **Confusing `max_over_time` with the absolute peak:** Queries only see the samples the backend has received.

## 9. Measurement Selection Checklist

- [ ] Is the question to answer current state or event history?
- [ ] If it is current state, does the Gauge reflect the right data source?
- [ ] If counting events is needed, is a Counter used?
- [ ] If duration is needed, is a Timer used?
- [ ] If the distribution of observed values is needed, is a DistributionSummary used?
- [ ] Is the registry's scrape or publish interval understood?
- [ ] Is it accepted that changes between two samples may not be observed?
- [ ] Is a strong reference still held to the object tracked by the Gauge?
- [ ] If peak levels are needed, does the application maintain a high-water mark or record appropriate samples?
- [ ] Are alerts and queries tested against the data actually collected?

A Gauge is a tool for measuring current state, not a change log. When a value changes multiple times between two samples, intermediate values may not appear in the metrics backend. Combine Gauge with Counter, Timer, DistributionSummary, or high-water mark state depending on the information that needs to be preserved. Choosing the right meter from the start helps dashboards truthfully reflect what the application measures and prevents wrong conclusions from sparse samples.

## References

- [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — how a Gauge observes state and notes on weak references.
- [Micrometer Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html) — recording cumulative event counts.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — recording execution counts and durations.
- [Micrometer Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html) — recording distributions of numeric values.
