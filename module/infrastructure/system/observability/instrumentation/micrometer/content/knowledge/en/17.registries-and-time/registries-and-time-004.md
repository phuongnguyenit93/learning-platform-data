# StepMeterRegistry and Statistical Window Rollover

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, `MeterRegistry` manages meters and connects them to monitoring systems. Each registry type has its own way of collecting and exporting measurements. `StepMeterRegistry` is the foundation for periodic registries (*step-based registries*): cumulative statistics such as counters, recording counts, and total time are grouped into time windows and then exported at the configured cadence.

This differs from cumulative registries like Prometheus, where counters typically continue increasing from process startup and the backend uses `rate()` or `increase()` to calculate rates over a query range. With a step registry, exported values typically represent the activity occurring in the step that just completed. Understanding the exact window rollover timing helps prevent misreading metrics, writing wrong queries, and misdiagnosing delayed publishes.

## 1. What is StepMeterRegistry?

`StepMeterRegistry` is Micrometer's base class for registries that export measurements periodically. A concrete registry inherits this mechanism and implements how data is sent to its corresponding backend. The interval between step transitions is called the *step duration*.

For example, if the step is 30 seconds, the registry divides time into consecutive windows:

- 10:00:00–10:00:30
- 10:00:30–10:01:00
- 10:01:00–10:01:30

Step-based meters accumulate events in the current window. When the window rolls over, the measurements of the completed window are used for the next export, while the accumulator starts receiving events for the new window.

`StepMeterRegistry` is a base class, not the name of a backend that applications usually instantiate directly. In practice, applications use a concrete registry such as Datadog or another backend whose implementation is built on the step registry. The specific registry determines the format, protocol, retries, and how each meter is mapped.

## 2. Visualizing window rollover

Suppose an application records the `orders.accepted` counter with a 30-second step:

```mermaid
flowchart LR
    A[10:00:00 step starts] --> B[Accept 12 orders]
    B --> C[10:00:30 step rollover]
    C --> D[Export previous step value: 12]
    C --> E[New step counter starts]
    E --> F[Accept 7 orders]
    F --> G[10:01:00 step rollover]
    G --> H[Export previous step value: 7]
```

In this example, the backend receives windowed values of 12 and 7. The value 7 is not the total number of orders since the application started; it is the number of orders recorded in that corresponding step. Across both windows there are 19 orders in total, yet the step registry does not necessarily export a cumulative counter of 19.

The exact time data is observed depends on the clock, publishing schedule, and registry implementation. When inspecting metrics right at a step boundary, account for scheduling latency and network transmission time to the backend.

## 3. How are accumulators rotated?

Conceptually, a step-based meter needs to maintain the data currently being updated and the data of the just-completed window. On rollover, these two roles rotate:

1. Requests and workers continue recording into the current step's accumulator.
2. At the step boundary, the registry freezes the accumulated data.
3. The frozen data is read for publishing.
4. A fresh accumulator continues receiving events for the next step.

This rotation lets application threads continue updating meters while the registry prepares to export measurements. Exact synchronization details and read timing belong to Micrometer and the specific registry implementation; applications should only record via meter APIs such as `increment()` or `record(...)`.

Example instrumentation without manually managing steps:

```java
@Component
public class OrderMetrics {
    private final Counter accepted;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = registry.counter("orders.accepted");
        this.processing = registry.timer("orders.processing");
    }

    public void orderAccepted() {
        accepted.increment();
    }

    public void process(Runnable operation) {
        processing.record(operation);
    }
}
```

Business code continues recording via the Micrometer API. The registry handles storing measurements by window and deciding when to export. Do not manually reset counters in code to simulate steps; doing so introduces race conditions and breaks meter semantics.

## 4. Configuring step duration

Step duration determines the length of the statistical window and usually also the registry's data export cadence. A short step allows metrics to reflect changes sooner, but increases publishing frequency and communication overhead. A long step reduces send frequency but groups data over longer periods.

Example step configuration for the Datadog registry in Spring Boot 3.x:

```yaml
management:
  datadog:
    metrics:
      export:
        step: 30s
```

In older Spring Boot versions, configuration prefixes may differ. Verify configuration metadata for the exact Spring Boot and registry versions in your project; not all registries are based on `StepMeterRegistry` or use the same configuration properties.

When choosing a step, consider:

- **Observation latency:** shorter steps deliver new measurements to the backend sooner.
- **Export traffic:** shorter steps generate more publishes.
- **Backend cost:** more sends and more series can increase ingestion load.
- **Dashboard resolution:** the step should align with query intervals and how the backend stores data.
- **Workload characteristics:** short traffic bursts can be smoothed out when the step is too long.

Do not choose a step solely based on wanting dashboards to update faster. Balance collection frequency, publishing frequency, and backend ingestion capacity.

## 5. How do step-based and cumulative registries differ?

Both registry types can use the same `Counter` or `Timer` APIs, yet the meaning of exported values differs.

| Aspect | Step-based registry | Cumulative registry |
| --- | --- | --- |
| Exported counter | Increment in the completed step | Total increment since meter/process started |
| Timer count and total time | Statistics for the step per implementation | Cumulative statistics since meter started |
| Window rollover | Registry rotates accumulators per step | Backend selects windows by querying cumulative series |
| Export cadence | Usually follows registry publishing schedule | Usually scraped on backend schedule like Prometheus |
| Rate calculation | Backend may receive step delta or rate | Usually uses `rate()` or `increase()` on cumulative counters |

You cannot look at a counter number while ignoring the registry type and conclude it is a lifetime total. Identify the active registry and the semantics of metrics exported by that registry.

With cumulative counters, Prometheus commonly uses:

```promql
rate(orders_accepted_total[5m])
```

With a step registry, data may already be per-window increments or interpreted as a rate by the backend. Do not mechanically apply `rate()` to a metric that is already a per-step delta; use a query type matching the data format the backend receives.

## 6. Timer and DistributionSummary across step boundaries

Distribution meters are also affected by step windows. For a `Timer`, completions within the step contribute to the step's count and total time. For a `DistributionSummary`, recorded values within the step contribute to the step's count and total amount.

For example, a timer receives 4 executions during the current step with a total duration of 2 seconds. After the step completes, a step-based registry may export count 4 and total time 2 seconds for that window. In the next step, the fresh accumulator begins recording subsequent executions.

Measurements such as max, percentiles, and histograms also depend on distribution statistic configurations and the registry implementation. Do not assume all measurements reset at the exact same moment or share the same internal window simply because the registry has one step duration. In particular, time-window max statistics can have their own expiry and buffer.

If a dashboard needs mean duration within a step, it can divide total time by count for the same window, provided the backend exports both values with step semantics. Do not divide this step's total time by the process's cumulative count or vice versa.

## 7. Gauge is not a step-based counter

A `Gauge` reflects the current state at the moment the registry samples it, such as queue depth or open connection count. It is not an event accumulator that rotates like a step-based counter.

```java
AtomicInteger queueDepth = new AtomicInteger();

Gauge.builder("orders.queue.depth", queueDepth, AtomicInteger::get)
    .register(registry);
```

When the registry publishes, the gauge reads the current value from `queueDepth`. If the queue rises from 3 to 8 and drops to 5 within the same step, the gauge normally reflects the snapshot at read time, not the sum of changes 3, 8, and 5.

This creates an important distinction:

- A step-based counter shows the number of events in the window.
- A gauge shows the state at collection time.
- A step-based Timer/DistributionSummary records the distribution of observations belonging to the window per implementation.

Do not use a gauge to count events occurring within a step. If you need counts of enqueues and dequeues, create separate counters for each event; if you need current queue depth, use a gauge.

## 8. Clocks and step boundaries

A step registry needs a time source to determine the current window and when to roll over. Micrometer abstracts this source via `Clock`; step-based implementations use that clock to compute window transition times.

In operations, distinguish between:

- **Step duration:** length of the statistical window.
- **Publish schedule:** schedule on which the data-sending task runs.
- **Backend ingestion time:** time the backend receives and stores data.
- **Dashboard query window:** time range queried by the dashboard.

These timestamps are related but do not necessarily coincide. A data point may represent the step that just ended yet appear on a dashboard after a delay caused by the scheduler, network, or ingestion.

If multiple instances start at different times, how steps align depends on the clock and registry implementation. Never assume all instances share identical window boundaries. When aggregating, understand how the backend handles timestamps and step values.

## 9. Delayed or failed publishes

Step registries typically send data periodically, so publish failures can affect metric continuity. Behavior on send failure depends on the specific registry: some implementations retry, some log errors, and policies for retaining or discarding frozen data also vary.

Do not assume every failed step is automatically replayed or that the backend receives data exactly once. When choosing a registry, check:

- How the implementation handles connection errors and backend response codes.
- Whether retries exist, and whether retries can send duplicates.
- Whether pending step data is held in memory or discarded after a publish attempt.
- Whether dedicated metrics/logs exist to observe publish failures and publish duration.
- Whether shutdown flushes final data or merely stops the scheduler.

When the backend loses connectivity, the application can continue handling requests and recording meters in memory. However, what happens to the data of affected steps depends on the registry. Metrics are observability data and should not be used as a durable transactional source.

## 10. Testing window rollover with a controllable clock

Testing step boundaries with `Thread.sleep()` is often flaky because it depends on CPU scheduling and real time. A better approach is to use a mock clock or a clock that can advance time in a test registry to control the exact rollover moment.

A test scenario should verify:

1. Create a registry with a short step in the test and a mock clock.
2. Record some events in the first step.
3. Read values before the boundary to confirm how the registry exposes live data.
4. Advance the clock past the step boundary and trigger the publish/read mechanism using the test implementation's API.
5. Verify that the completed step's values are exported accurately.
6. Record events in the next step and confirm they are counted into the new window.

Because `StepMeterRegistry` is a base class and `publish()` belongs to the concrete registry, integration tests should use the actual registry the application deploys or a minimal test subclass. `SimpleMeterRegistry` does not simulate step rollover semantics, so it cannot be used to prove window rotation.

Example illustrating mock clock setup (constructor APIs and time-control methods depend on the Micrometer version):

```java
MockClock clock = new MockClock();
Duration step = Duration.ofSeconds(30);

// Create a step-based registry using the mock clock and chosen step.
// Record meters, advance the clock past the boundary, then verify publish.
```

Keep tests focused on semantics: events before the boundary belong to the old step, events after the boundary belong to the new step, and publishing does not require the application to manually reset meters.

## 11. Common errors

| Symptom | Causes to check |
| --- | --- |
| Counter drops to a small number after each publish | It may be the delta of a new step, not a cumulative counter losing data |
| Dashboard uses `rate()` but yields wrong results | The metric is already a per-step delta/rate; query according to backend semantics |
| Current step has no data yet | Step boundary has not been crossed or the registry has not published that window yet |
| Data appears delayed | Scheduler, network, or backend ingestion is slow |
| A step is missing | Publish failed, registry does not retry, or step data was dropped per implementation |
| Timer count does not match current requests | Timer records completions within the step; in-flight requests are not counted until recording finishes |
| Gauge changes between publishes | Gauge reflects a state snapshot, not a per-step accumulation |
| Step test fails intermittently | Relies on `Thread.sleep()` and wall clock instead of a controllable clock |

When investigating, first identify the backend and registry type, then check step duration, publish schedule, timestamps, and how the backend interprets deltas. Only after understanding data semantics should you adjust PromQL or dashboards.

## 12. Practical guidelines

`StepMeterRegistry` splits recording and exporting cumulative statistics into consecutive time windows. Counter, count, and total time are exported per step rather than necessarily as totals since process startup. Gauges still represent state at sampling time. Concrete registries determine how data is published, retried, and mapped to backends.

Choose step duration based on observation latency, publish cost, and ingestion capacity. Distinguish step duration from the publishing schedule and dashboard query windows. Do not apply queries meant for cumulative counters to step-delta metrics unless the backend defines them that way. When testing, use a controllable clock and a real step-based registry to verify that data transitions cleanly from one window to the next.
