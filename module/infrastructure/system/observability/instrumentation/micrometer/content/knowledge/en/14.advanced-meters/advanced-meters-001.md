# TimeGauge for Time Values Sampled at Observation Time

Micrometer provides `TimeGauge` to measure a value with a time unit at the time the registry samples it. For example, an application can expose how long the JVM has been running, the age of an active task, or the elapsed time since the last synchronization.

TimeGauge works like a Gauge: it reads a current value from a provided object or function when metrics are observed. The difference is that the input value has an explicit time unit. Micrometer converts that value to the base time unit of the registry/backend when exporting metrics.

TimeGauge is appropriate when the question to answer is **what the current time value is**. If you need to record the duration of multiple executions, use Timer; if you need to track individual active tasks, consider LongTaskTimer.

## 1. TimeGauge measures time values at sampling time

TimeGauge does not measure the duration of a code block the way Timer does. Instead, it reads a time value that already exists in the application or computes that value at observation time.

For example, the JVM has been running for 25 minutes. A TimeGauge tracking uptime will export a value corresponding to 25 minutes at the current scrape. One minute later, the next scrape will read the new value, around 26 minutes.

```mermaid
flowchart TD
    A["Application holds time state"]
    B["TimeGauge reads value function"]
    C["Convert TimeUnit to base unit"]
    D["Registry exports metrics"]
    E["Backend stores sample at scrape/publish time"]
    A --> B --> C --> D --> E
```

At each sampling, TimeGauge invokes the value-reading function. It does not retain every intermediate value between two scrapes. Therefore, it remains a measurement of current state, subject to the collection interval.

## 2. Differences between TimeGauge, Gauge, Timer, and LongTaskTimer

These meters may all relate to time, yet they answer different questions:

| Meter | Recorded data | Appropriate question |
|---|---|---|
| **Gauge** | Current value of a numeric state | How many elements are currently in the queue? |
| **TimeGauge** | Current time value, with unit conversion | How long has the JVM been running? What is the current age of the task? |
| **Timer** | Execution count and durations of recorded runs | How long did request processing runs take? What is p95? |
| **LongTaskTimer** | Number of active tasks and durations of open samples | How many tasks are currently running? How long has the longest running task been active? |

For example:

- `worker.queue.depth` should be a Gauge because it counts the current number of elements.
- `process.uptime` fits TimeGauge because it is the elapsed running time at observation time.
- `http.server.requests` fits Timer because each completed request produces a duration recording.
- `report.generation.active` fits LongTaskTimer because you need to track multiple active runs and their durations.

Do not use TimeGauge to replace Timer when you need the duration distribution of completed requests. TimeGauge only exports a single current value per meter and does not provide count, histogram, or percentiles for individual executions.

## 3. TimeUnit and unit conversion

When creating a TimeGauge, you must specify the unit of the value returned by the reading function. The builder API has the form:

```java
TimeGauge.builder(
    "metric.name",
    object,
    TimeUnit.MILLISECONDS,
    valueFunction
)
```

The `TimeUnit` parameter describes the unit of the value returned by `valueFunction`. Micrometer converts the value to the base time unit used by the registry when exporting data.

For example, if the function returns `1500` and `TimeUnit.MILLISECONDS` is declared, the corresponding value is 1.5 seconds. If `TimeUnit.SECONDS` is mistakenly declared, Micrometer will interpret that as 1500 seconds and the metric will be off by a huge factor.

| Value from function | Declared TimeUnit | Actual duration | Converted value |
|---:|---|---:|---:|
| 1500 | MILLISECONDS | 1.5 seconds | 1.5 seconds |
| 1.5 | SECONDS | 1.5 seconds | 1.5 seconds |
| 1500000000 | NANOSECONDS | 1.5 seconds | 1.5 seconds |

The unit must match the actual data. Do not just look at variable names like `duration` or `elapsed`; verify whether the source API returns nanoseconds, milliseconds, or seconds.

With Prometheus, time values are typically normalized to seconds and series names typically have a unit suffix such as `_seconds`. The final name depends on the registry's naming convention. Confirm the export endpoint before writing dashboard queries or alerts.

## 4. Example: tracking JVM uptime

`RuntimeMXBean.getUptime()` returns how long the JVM has been running in milliseconds. This is a current time value, suitable for exporting with TimeGauge.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.TimeGauge;

import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.concurrent.TimeUnit;

import org.springframework.stereotype.Component;

@Component
public class ProcessTimeMetrics {

    private final RuntimeMXBean runtimeBean;
    private final TimeGauge processUptime;

    public ProcessTimeMetrics(MeterRegistry registry) {
        this.runtimeBean = ManagementFactory.getRuntimeMXBean();

        this.processUptime = TimeGauge.builder(
                "process.uptime",
                runtimeBean,
                TimeUnit.MILLISECONDS,
                RuntimeMXBean::getUptime
            )
            .description("Time since the JVM process started")
            .register(registry);
    }
}
```

At each sampling, Micrometer calls `RuntimeMXBean.getUptime()` and converts milliseconds to the registry's base unit. A dashboard can display the current uptime of each instance.

For example, if one instance has just restarted, its uptime will be smaller than the remaining instances. This helps identify restarts or rollouts when observed alongside other metrics such as process start time, request rate, and startup errors.

In the example, `runtimeBean` is held in a field of the component. This is important because Gauge and TimeGauge typically hold a weak reference to the tracked object; without a strong reference, the object may be reclaimed by the garbage collector and the meter may return `NaN`.

## 5. Example: age of an active task

TimeGauge can also read the current age of a task. This value needs to be computed at scrape time, rather than storing a fixed duration when the task starts.

The following example tracks a single active batch task:

```java
public class ActiveJobState {

    private volatile long startedAtNanos;
    private volatile boolean active;

    public void start() {
        startedAtNanos = System.nanoTime();
        active = true;
    }

    public void finish() {
        active = false;
    }

    public double ageNanos() {
        if (!active) {
            return 0.0;
        }

        return System.nanoTime() - startedAtNanos;
    }
}
```

Register the TimeGauge with nanoseconds as the unit:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.TimeGauge;

import java.util.concurrent.TimeUnit;

public class BatchJobMetrics {

    private final ActiveJobState jobState;
    private final TimeGauge activeJobAge;

    public BatchJobMetrics(
            MeterRegistry registry,
            ActiveJobState jobState
    ) {
        this.jobState = jobState;

        this.activeJobAge = TimeGauge.builder(
                "batch.job.active.age",
                jobState,
                TimeUnit.NANOSECONDS,
                ActiveJobState::ageNanos
            )
            .description("Current age of the active batch job")
            .register(registry);
    }
}
```

While the task is running, `ageNanos()` calculates the elapsed time from the start time until sampling time. When the task completes, `finish()` transitions the state to inactive and TimeGauge returns 0.

This example represents only one active task at a time. If the system runs multiple tasks concurrently and needs the task count, total duration, or longest task, use LongTaskTimer. Do not create a tag containing a job ID for each run because it increases cardinality.

### Why use System.nanoTime()?

`System.nanoTime()` is suitable for measuring elapsed time intervals because it uses a monotonic clock, unaffected by system clock adjustments or NTP synchronization like a wall-clock.

Do not subtract a timestamp from `System.currentTimeMillis()` and treat the result as a duration if the goal is resilience against system clock changes. `currentTimeMillis()` is suited for calendar timestamps, whereas `nanoTime()` is suited for elapsed time.

## 6. When to use TimeGauge for time since an event?

Another example is the age of the most recent successful synchronization. The application stores the monotonic timestamp when a sync succeeds, then computes the elapsed time whenever the TimeGauge is sampled.

```java
import java.util.concurrent.atomic.AtomicLong;

public class SyncState {

    private final AtomicLong lastSuccessNanos = new AtomicLong();
    private volatile boolean hasSucceeded;

    public void markSuccess() {
        lastSuccessNanos.set(System.nanoTime());
        hasSucceeded = true;
    }

    public double ageSinceLastSuccessNanos() {
        if (!hasSucceeded) {
            return 0.0;
        }

        return System.nanoTime() - lastSuccessNanos.get();
    }

    public boolean hasSucceeded() {
        return hasSucceeded;
    }
}
```

Register the meter:

```java
TimeGauge.builder(
        "catalog.sync.last.success.age",
        syncState,
        TimeUnit.NANOSECONDS,
        SyncState::ageSinceLastSuccessNanos
    )
    .description("Elapsed time since the last successful catalog sync")
    .register(registry);
```

The value increases over time until a new successful sync updates the start reference. If a sync has never succeeded, the example returns 0 only to illustrate the calculation; in a real system you should distinguish the never-succeeded state with a separate Gauge or status such as `catalog.sync.has.succeeded`. Do not interpret 0 as having just synced successfully if it has never run.

The TimeGauge in the example measures the age of the latest event, not the duration of a sync run. If you need the execution time of each sync, record a Timer around the operation.

## 7. Sampled values, not history

TimeGauge reads the value each time the registry or backend collects metrics. If the value changes multiple times between two scrapes, the backend only stores the values at collection times.

For example, a continuously increasing task age:

| Scrape time | Task age |
|---|---:|
| 10:00:00 | 10 seconds |
| 10:00:15 | 25 seconds |
| 10:00:30 | 40 seconds |
| 10:00:45 | 55 seconds |

The backend stores the four samples above. It does not store every millisecond that `ageNanos()` returned between scrapes.

This is suitable for viewing trends or alerting when a current time state exceeds a threshold. If the state exceeds the threshold and disappears between two scrapes, an alert may miss it; when every threshold breach must be recorded, the application should emit an event or increment a Counter when the condition occurs.

## 8. Exporting TimeGauge and querying the backend

TimeGauge is registered with a MeterRegistry and exported through the corresponding registry. With Spring Boot Actuator and the Prometheus registry, you can inspect the series at the endpoint:

```text
/actuator/prometheus
```

For example, if the registry exports uptime under `process_uptime_seconds`, you can query:

```promql
process_uptime_seconds
```

For the active task age, assuming the series is `batch_job_active_age_seconds`, you can alert when the age exceeds 10 minutes:

```promql
batch_job_active_age_seconds > 600
```

The series names in the examples are for illustration only. Check the exact exported name, unit, and tags at your application's endpoint before using queries.

If the application runs multiple instances, each instance usually has its own series distinguished by identifying labels such as `instance`, `service`, or `environment`. You can use `max` to find the highest age across a group:

```promql
max by (service, environment) (
  batch_job_active_age_seconds
)
```

Keep only labels with a bounded set of values and analytical meaning. Do not put individual job IDs, filenames, or user IDs into tags. If you need to trace a specific run, use logs or traces.

## 9. Testing TimeGauge

You can use `SimpleMeterRegistry` to verify that the meter reads values from the tracked object. The example below uses a time value in milliseconds; SimpleMeterRegistry uses milliseconds as its base time unit.

```java
import io.micrometer.core.instrument.TimeGauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class TimeGaugeTest {

    @Test
    void readsCurrentTimeValue() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicLong elapsedMillis = new AtomicLong(1500);

        TimeGauge gauge = TimeGauge.builder(
                "task.elapsed",
                elapsedMillis,
                TimeUnit.MILLISECONDS,
                AtomicLong::get
            )
            .register(registry);

        assertThat(gauge.value()).isEqualTo(1500.0);

        elapsedMillis.set(2500);

        assertThat(gauge.value()).isEqualTo(2500.0);
    }
}
```

The test verifies that TimeGauge reads the updated value from the object each time `value()` is called. With a registry that has a different base time unit, the read value will be converted according to the registry's base unit. When checking the export endpoint, verify both the series name and the unit suffix.

Do not test real wall-clock time against an absolute value that varies with test execution scheduling. Use a controllable time source or an object holding a fixed value as in the example above.

## 10. Common mistakes

- **Declaring the wrong TimeUnit:** returning milliseconds while declaring seconds makes measurements wrong by a factor of 1000.
- **Using TimeGauge to measure every execution:** TimeGauge only takes one current value; Timer is what stores the count and duration distribution of recorded runs.
- **Using TimeGauge for multiple concurrent tasks:** a single value cannot describe individual samples separately; LongTaskTimer is better suited for aggregating active tasks.
- **Passing an epoch timestamp as if it were a duration:** TimeGauge treats the value as a time quantity to convert, and does not automatically interpret calendar timestamps.
- **Using a wall-clock for elapsed time:** system clock changes can make task age jump or become negative; use a monotonic clock such as `System.nanoTime()`.
- **Not holding a reference to the tracked object:** a weak reference may allow the object to be garbage-collected and the meter to return `NaN`.
- **Assuming TimeGauge retains intermediate changes:** the backend only receives the value at scrape/publish time.
- **Putting unique identifiers into tags:** increases cardinality; use logs or traces for per-run identifiers.

## 11. Checklist for using TimeGauge

- [ ] The quantity to measure is a current time value.
- [ ] The right object or value-providing function has been selected.
- [ ] The unit of the returned value matches the declared `TimeUnit`.
- [ ] A strong reference to the object is kept throughout the meter's lifecycle.
- [ ] A monotonic clock is used when calculating elapsed time.
- [ ] The no-data state is distinguished from a time value of 0.
- [ ] Timer is used if count and duration distribution of executions are needed.
- [ ] LongTaskTimer is used if multiple active tasks need to be tracked.
- [ ] Base unit, series name, and tags are verified after export.
- [ ] Cardinality is controlled and task IDs are not put into tags.

TimeGauge is the right choice when an application has a time value that needs to be observed as current state. Declaring the correct TimeUnit allows Micrometer to convert to the backend's unit, while keeping the target object alive ensures the value can always be read. Choose TimeGauge for uptime or current age of a state; choose Timer for completed duration history and LongTaskTimer for active long-running tasks.

## References

- [Micrometer TimeGauge API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/TimeGauge.html) — builder, TimeUnit, and converted values.
- [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — how Gauge samples current values and weak reference notes.
- [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — recording execution counts and duration distributions.
- [Micrometer Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html) — observing active tasks.
