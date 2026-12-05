# Scrape interval vs. application measurement timing

A Spring Boot application scraped by Prometheus every 15 seconds can still accurately record a request that took only 12 milliseconds. Conversely, scraping every second does not guarantee you will see every brief spike of a gauge. Both statements hold true because **measurement recording timing** and **data collection timing** belong to two separate layers.

Spring Boot Actuator provides the endpoint to export metrics; Micrometer records and aggregates measurements in-process; Prometheus periodically pulls exported snapshots. Understanding the boundary between these layers helps choose the right metric types, design dashboards, and diagnose missing data without distorting what application latency means.

## 1. Timing milestones in a metrics pipeline

A typical pipeline looks like:

```text
Task starts ---- Task ends
       |               |
       +--- measure ---+
                       |
                       v
            update Timer in JVM
                       |
           wait for next scrape
                       |
                       v
            /actuator/prometheus
                       |
                       v
          Prometheus stores sample
                       |
                       v
        queries / dashboards / alerts
```

At least five kinds of timing must be kept distinct:

| Timing | Meaning |
|---|---|
| Task duration | Span from start to finish of the measured operation. |
| Meter update time | Moment when the timer, counter, or source state updates. |
| Scrape interval | Period between Prometheus's scheduled collections of a target. |
| Scrape duration | Time taken by one HTTP scrape and response processing to complete. |
| Query window | Historical data span evaluated by `rate`, `increase`, percentiles, or aggregations. |

There are also dashboard refresh intervals and rule evaluation intervals. They affect when an operator sees results or receives alerts, not the duration of requests measured by the application.

## 2. Scrape interval is not Timer resolution

### 2.1. Timers measure inside the application

A `Timer` updates when instrumentation code records a duration. For example, an operation starting at 10:00:03.000 and finishing at 10:00:03.400 has a duration of 400 ms. Micrometer can record 400 ms as soon as the operation finishes, even if Prometheus only scrapes at 10:00:00 and 10:00:15.

When scraping at 10:00:15, the backend sees aggregated state already containing that operation. Nothing rounds its duration up to 15 seconds merely because the scrape interval is 15 seconds.

```text
10:00:00          10:00:03       10:00:03.400         10:00:15
   |                  |                |                  |
 scrape             start             end               scrape
                      |<---400 ms----->|
                                       |
                                timer updated
```

Two different resolutions exist:

- Duration precision is determined by in-app clocks and instrumentation.
- Temporal granularity of when the backend sees updated state is determined by collection schedules and pipeline timing.

Prometheus can tell that total duration increased by 400 ms between two scrapes, yet from that snapshot alone it does not know the request finished specifically at 10:00:03.400.

### 2.2. There is no separate sample for every request

Metrics hold aggregated data. A timer can increment count, total duration, and matching buckets for thousands of requests between two scrapes without exporting an individual record per request.

This keeps data volume manageable, while imposing limits:

- You know observation counts and aggregate distributions for the request set.
- You cannot reconstruct the exact order of individual requests from count and sum alone.
- You cannot locate a slow request ID unless that ID is captured in another system.
- You do not know which exact second each event happened between two snapshots.

When investigating a specific request, use appropriate traces or logs. Do not try to solve this by turning request IDs into metric labels.

## 3. Counter, Timer, and Gauge react differently to scraping

### 3.1. Cumulative Counter: events survive between scrapes

Suppose a counter is at 100. Seven events occur and finish before the next scrape. As long as the counter and process remain alive, the next scrape can read 107. Events do not need to coincide with the exact scrape timestamp to be counted.

```text
Scrape A: 100
     +1 +1 +1 +1 +1 +1 +1
Scrape B: 107
```

However, if the application crashes after incrementing the counter and before being scraped, uncollected updates are lost. In-memory metrics are not a durably persisted transaction log.

### 3.2. Timer: retains aggregated components

In the standard cumulative Prometheus model, timers export cumulative count and total duration, plus histograms if configured. Requests completing between two scrapes are reflected in the deltas of these components.

Local max and client-side percentiles may have their own expiration windows. Therefore, do not assume every component of a timer persists indefinitely until scraped. A max peak can expire or the process can exit before collection.

### 3.3. Gauge: can miss spikes between scrapes

Gauges typically represent current state such as queue depth or active job count. For a gauge reading a state source, the registry may invoke the supplier function at scrape time rather than recording history of every state change.

Example:

```text
10:00:00  scrape queue_size = 0
10:00:04  queue_size spikes to 100
10:00:07  queue_size drops back to 0
10:00:15  scrape queue_size = 0
```

Prometheus sees two samples of 0 and misses the spike of 100 completely. Faster scraping can raise visibility, yet still cannot guarantee catching fluctuations shorter than the sampling period.

If you need total tasks entering a queue, use an appropriate counter. If you need wait-time distribution, measure with a timer. If you need peak queue depth over an interval, build an explicitly defined peak-tracking mechanism; an instantaneous state gauge does not provide that by itself.

### 3.4. Values updated by background jobs introduce another cycle

A gauge might read a variable updated by a background task every 60 seconds. Scraping that variable every 5 seconds just reads the exact same value repeatedly between updates.

```text
Source measurement refresh cycle: 60 seconds
Scrape interval:                  5 seconds
```

The backend stores more samples, yet does not gain 12 independent measurements per minute. When a value appears "frozen," check the source update schedule rather than only tuning the scrape interval.

## 4. Example calculation between two snapshots

Consider the same timer and label set on one instance:

| Checkpoint | Count | Total duration |
|---|---:|---:|
| Scrape at 10:00:00 | 100 | 20.0 seconds |
| Scrape at 10:00:15 | 102 | 20.5 seconds |

Assuming no resets and two requests completed in that interval:

- Request A: 400 ms.
- Request B: 100 ms.

We have:

```text
Increase in count:          102 - 100 = 2
Increase in total duration: 20.5 - 20.0 = 0.5 seconds
Average of the 2 calls:     0.5 / 2 = 0.25 seconds = 250 ms
```

Taking the simple difference over that exact 15-second span:

```text
Average throughput: 2 / 15 ≈ 0.133 requests/second
```

Nothing turned those 400 ms and 100 ms durations into 15-second durations. The 15-second span is merely the observation window between two snapshots.

PromQL `rate()` also handles counter resets, boundary samples, and window extrapolation. Hence, actual query results need not match simple two-point division in every case. This example separates the quantities rather than replacing Prometheus's query algorithm.

## 5. Operations spanning multiple scrapes

Suppose an operation starts at second 12 and finishes at second 32. Prometheus scrapes at seconds 0, 15, 30, and 45.

```text
Seconds:  0       12   15          30  32            45
          |        |    |           |   |             |
        scrape   start scrape     scrape end         scrape
                   |<--- 20 seconds --->|
```

With a timer recording duration upon completion:

- At seconds 15 and 30, the operation is still running and has not contributed a completion to that timer.
- At second 32, the application records a single 20-second observation.
- At second 45, Prometheus sees the corresponding increase in count and total duration.

The task is not measured as 45 seconds. Nor is it split into slices of 3 seconds, 15 seconds, and 2 seconds fed incrementally into the completion timer's count.

This has a practical consequence during congestion: dashboards showing latency of **completed** requests can lag while the slowest requests are still hung in flight. To see work currently in progress, use complementary indicators like active requests, queue depth, or an appropriate `LongTaskTimer`. Those metrics answer a different question than a completion timer.

A request starting inside a query window and finishing after it is recorded only at completion time. When comparing metrics with traces, check whether you are grouping by start time or end time.

## 6. Placing measurement boundaries properly in application code

The following example creates a business timer and measures the exact execution scope of a synchronous operation:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class PaymentMeasurement {

    private final MeterRegistry registry;
    private final Timer completed;

    public PaymentMeasurement(MeterRegistry registry) {
        this.registry = registry;
        this.completed = Timer.builder("payments.processing")
                .description("Duration of completed payment processing")
                .tag("operation", "authorize")
                .register(registry);
    }

    public void execute(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            operation.run();
        } finally {
            sample.stop(completed);
        }
    }
}
```

Here, measurement starts before `operation.run()` and stops in `finally`. Scraping never dictates when start or stop runs. This scope also records duration when the operation throws an exception, since `finally` runs during normal Java unwinding.

To separate success from failure, design an outcome tag or meter with a finite value set while ensuring each operation is recorded the intended number of times. Stopping a sample or adding extra instrumentation layers must not accidentally double-count.

### Asynchronous operations need different completion boundaries

If `operation.run()` merely schedules background work and returns immediately, the example timer only measures task creation or submission time. It does not track the background work to completion.

With `CompletableFuture`, reactive pipelines, or callbacks, attach the stop point to completion, error, or cancellation per the contract being observed. A method returning a `Future` in microseconds does not mean the underlying work finished in microseconds.

Changing the scrape interval cannot fix a misplaced timer stop point. That is an instrumentation boundary issue inside the application.

## 7. Scrape configuration, timeouts, and Actuator endpoints

A minimal application configuration to export Prometheus metrics might include:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

This example assumes the application has Actuator and a compatible Prometheus registry. Exposing the endpoint does not configure network policies or grant Spring Security permissions; set access controls matching your environment.

Illustrative Prometheus configuration:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-a.internal:8080
          - orders-b.internal:8080
```

Meaning:

| Setting | Controls |
|---|---|
| `scrape_interval: 15s` | Scheduled interval for collecting each target. |
| `scrape_timeout: 5s` | Time limit allowed for a single scrape. |
| `evaluation_interval: 30s` | Global schedule for evaluating rules. |
| `metrics_path` | HTTP path used to fetch metrics. |
| `targets` | Instances to collect from. |

Per Prometheus configuration rules, `scrape_timeout` must not exceed `scrape_interval`. This timeout is also not an order-processing timeout, database query timeout, or upper limit on business timers.

A 20-second business operation can still be recorded accurately by a timer in an application scraped with a 5-second scrape timeout. Only when serving the metrics endpoint or network transport exceeds the limit does the scrape itself fail.

## 8. Do not confuse scrape duration with request latency

Prometheus exports metrics about the scraping process itself, such as:

- `up`: whether the scrape succeeded.
- `scrape_duration_seconds`: duration of the scrape.
- `scrape_samples_scraped`: number of samples read during the scrape.

These are distinct from `http_server_requests_seconds...` exported by the application's HTTP instrumentation.

For example:

```text
scrape_duration_seconds = 0.08
```

indicates fetching metrics took roughly 80 ms. It does not mean every application request has 80 ms latency.

Similarly:

```text
up = 1
```

indicates Prometheus scraped the target successfully on that cycle. It does not prove databases are healthy, readiness is passing, or all business APIs succeed. Actuator health and readiness answer operational availability questions separate from the metrics collection pipeline's status.

If `up = 0`, the application may have stopped, yet it could equally be DNS, networking, certificates, authentication, paths, timeouts, or invalid response formatting. Never turn a scrape error straight into a specific business diagnosis without checking.

## 9. Query windows are the next timing layer

### 9.1. Rate requires multiple samples

Example:

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

The `[5m]` window does not force the application to wait five minutes before recording requests. Prometheus uses samples collected inside that window to estimate the rate of increase.

Computing a rate requires enough samples per series. A window too short relative to the scrape interval, or suffering failed scrapes, can produce empty, noisy, or hard-to-interpret results. You usually need a window spanning multiple scrapes, balanced between responsiveness and stability.

Do not set a tiny window just because requests finish in milliseconds. Request duration and counter sample density are different quantities.

### 9.2. Average from increases

```promql
sum(
  rate(http_server_requests_seconds_sum{job="orders-api"}[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{job="orders-api"}[5m])
)
```

This formula estimates average latency of requests recorded by the timer within the observation window. Results are in seconds for this timer family.

Apply consistent filters on both sides. If the numerator includes only successful requests while the denominator includes errors, the result is no longer the average of one consistent observation set.

### 9.3. Aggregate after processing each series

Across multiple instances, compute `rate()` on each counter before summing. One instance might reset while another keeps running. Summing snapshots beforehand can hide or distort per-series reset detection.

Scraping each instance with a stable identity is equally important. If a target is a load balancer routing each scrape to a different replica, the backend thinks it is reading one series while actually mixing counter states from multiple processes. That is a target identity problem, not requests running too fast to measure.

## 10. Where does dashboard latency come from?

A completed request does not always appear on a chart immediately. Several components contribute:

```text
Wait until next scrape
+ scrape duration and ingestion processing
+ storage or forwarding delay
+ rule evaluation interval, if applicable
+ dashboard refresh cycle
```

These terms do not always sum via a fixed formula because schedules overlap, include jitter, or encounter delays. Yet this model identifies where to check.

If a request is recorded right after a scrape, it waits almost a full interval to appear in the next sample. A rule evaluated every 30 seconds adds delay before rule output changes. If an alert requires holding via `for`, alert confirmation takes even longer.

Therefore, a 20-second delay on a dashboard does not prove the timer added 20 seconds to request latency. One is observability propagation delay; the other is the measured quantity.

## 11. What faster scraping buys and what it costs

### Potential benefits

- More data points to track changes over time.
- Better odds of catching brief gauge fluctuations.
- Shorter wait until the next snapshot.
- More samples for shorter query windows, provided the pipeline stays stable.

### Costs and limits

- More requests hitting the management endpoint.
- Higher CPU/bandwidth cost reading, formatting, and sending metrics from the app.
- Higher sample ingestion, storage, and query load on the backend.
- Can weigh down the metrics endpoint when series or bucket counts are large.
- Cannot recover data lost before a scrape and cannot fix broken instrumentation.
- Does not create gauge history at moments between samples.

Simple estimate, assuming 10,000 samples per scrape:

```text
Scrape every 15s: roughly 4 × 10,000 = 40,000 samples/minute/target
Scrape every 5s:  roughly 12 × 10,000 = 120,000 samples/minute/target
```

This assumes regular schedules and steady sample counts, excluding downstream pipeline overhead. Across many replicas, multiply the increase by target count.

Before raising scrape frequency, verify whether you lack temporal visibility, are missing gauge peaks, or are simply using the wrong formula. Those three problems have different fixes.

## 12. Metrics endpoints should be fast and low-dependency

If a gauge runs a database query or HTTP call whenever read, scraping turns into a heavy operational workload. Increasing scrape frequency then adds load to dependencies and destabilizes observability itself.

Good design typically favors:

- Reading already-available state or lightweight in-process counters.
- Updating expensive values on a bounded background schedule when truly justified.
- Tracking source data age when using caches or periodic updates.
- Keeping cardinality and bucket counts targeted.
- Keeping dependency health checks in proper health designs rather than firing inside arbitrary gauge callbacks.

If using a background task to gather metrics, document source update frequency. A gauge updated once a minute yet scraped every 10 seconds should be interpreted as minute-granularity source data, not six independent new measurements per minute.

## 13. Common misconceptions

| Claim | Assessment and what to check |
|---|---|
| "15s scrape cannot measure a 20 ms request." | Timers measure duration inside the app; inspect timer recording and aggregated output. |
| "Raised scrape to every second so spikes can't be missed." | Gauges can still rise and drop between reads; consider metrics that retain state/peaks. |
| "Request took 30s while scrape timeout is 5s so timer is broken." | Scrape timeout governs endpoint collection, not request duration recorded by timers. |
| "Rate is 0 means no requests are running." | None may have completed yet; check active or queue metrics. |
| "Dashboard lagged so request got scrape wait time added to it." | Propagation delay and measured duration are separate. |
| "Counters keep every event so none can ever be lost." | Crashes or instance replacement before a scrape can lose uncollected increments. |
| "Reading a gauge more often makes source data fresher." | If the source updates periodically, faster scrapes just repeat stale values. |
| "Up = 1 means readiness is healthy." | Up indicates scrape success, not business health. |
| "Pointing target at a load balancer is the same as scraping replicas." | Counters get mixed across processes; use proper target identity. |

## 14. Hands-on exercise: separating the three timing layers

In a development environment, run an observational experiment:

1. Pick an HTTP or business timer with a fixed name and tag.
2. Set scrape interval to 15 seconds and verify the target scrapes cleanly.
3. Record a short operation between two scrapes. Log start time, end time, and actual duration using suitable local output.
4. Observe that count and total duration appear only in the next snapshot, yet the duration is not rounded to 15 seconds.
5. Run an operation taking longer than 15 seconds. Watch the completion timer's count before and after the operation finishes.
6. Create or pick a gauge that flips briefly between two scrapes. Compare local state with backend history to see sampling limits.
7. Change the query window while holding scrape interval constant. Notice how rate smoothness shifts even though task recording boundaries never changed.
8. If testing faster scrapes, change deliberately while monitoring `scrape_duration_seconds`, sample counts, and app load.

You do not need to expose metrics endpoints to the public Internet to run this experiment. Allow only Prometheus or controlled administrative sources to access the endpoints. When generating load, use an appropriate environment and bounded traffic.

## 15. Check your understanding

**A request completes in 50 ms between two scrapes 30 seconds apart. Can Prometheus record it?**

Yes, provided the timer or counter retains the update until scraped and the process remains running. The recorded duration can be 50 ms; the backend simply sees it later on the collection schedule.

**A gauge jumps from 0 to 500 and back to 0 within two seconds. Will scraping every 15 seconds definitely catch 500?**

No. Instantaneous state gauges can miss the entire peak. Clarify what question you need answered and pick faster sampling or a metric retaining events, maxima, or distributions.

**A task runs for one minute, and a standard timer stops upon completion. During the first 45 seconds, is it abnormal that count does not rise?**

Not necessarily. Completion timers do not record in-flight tasks. Use active counts, queue metrics, or `LongTaskTimer` to observe running work.

**Does changing a `rate` window to one hour make each in-app measurement take an hour to appear?**

No. The query window only selects which historical samples the backend evaluates. It does not change instrumentation start/stop points.

**Why is a successful scrape still not enough to guarantee accurate metrics?**

The endpoint may scrape cleanly while timers have wrong boundaries, labels cover the wrong scope, units are mismatched, or gauges expose stale cached values. Verify the measurement contract along the entire data path.

In an observability setup with Spring Boot Actuator and Prometheus, describe operation duration, meter update timing, and collection schedule separately. Separating these three layers helps you choose the right tools for short requests, long tasks, state spikes, and dashboard responsiveness requirements.
