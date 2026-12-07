# Computing Rate in the Application or in the Query System

Micrometer usually records a Counter as a cumulative count. Event rate is derived from the counter's increase over a period of time. There are two places where this calculation can be performed: directly in the application or in a metrics query system such as Prometheus.

Computing in the application produces a rate value already aggregated over a window chosen by the application. Computing in the query system keeps the cumulative counter as the raw data and lets operators select the window, instance grouping, or breakdown dimensions at query time. For distributed systems, the second approach is usually more flexible and easier to aggregate. Computing in the application fits cases where the application itself needs a local rate or must export a pre-defined rate metric.

## 1. Counter is the raw data for computing rate

A Counter represents a cumulative number of events. It increases when events occur and does not decrease over the lifetime of the process.

~~~java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Total number of orders created")
    .register(registry);

public void orderCreated() {
    ordersCreated.increment();
}
~~~

If over 10 seconds the counter increases from 100 to 150, the average rate during that period is:

\[
rate = \frac{150 - 100}{10} = 5 \text{ events/second}
\]

A Counter only provides the total number of occurrences. It does not itself represent events per second. The query system needs at least two counter samples over time to calculate a rate.

Do not increment a counter by a rate value. For example, if 5 orders occur each second, still call increment() five times as the five events occur. Do not write 5 into a counter on a schedule, because then the counter no longer represents total events.

## 2. Computing rate in the query system

With a backend that supports time-series queries, the application only needs to export the cumulative counter. The backend computes the increase over the selected time window.

Prometheus example:

~~~promql
rate(orders_created_total[5m])
~~~

The expression above calculates the per-second average rate over a 5-minute window. The actual series name depends on the registry and Prometheus name conversion rules; inspect the scrape endpoint to confirm the exported metric name.

You can group the rate by a tag dimension:

~~~promql
sum by (channel) (
  rate(orders_created_total[5m])
)
~~~

The result is the total order creation rate by channel across all selected series, such as web, mobile, and partner.

### Why compute rate before sum?

Each instance has its own counter. When an instance restarts, that instance's counter can reset to 0. Prometheus detects counter resets when calculating rate on each individual series.

Therefore, compute rate for each series first, then aggregate:

~~~promql
sum by (service) (
  rate(orders_created_total[5m])
)
~~~

This approach allows rate() to handle each counter's reset independently before summing the results.

Do not sum counters across multiple instances before calculating rate, because aggregation can mask one instance's reset and create an artificial drop in the combined series.

### rate, irate, and increase

| Function | Meaning | When to use |
|---|---|---|
| rate(counter[5m]) | Per-second average rate over the window | Stable dashboards and alerts |
| irate(counter[5m]) | Instantaneous rate based on the last two samples | Observing short-term changes, accepting noise |
| increase(counter[1h]) | Total increase over a one-hour window | Counting events over a time period |

Example:

~~~promql
increase(orders_created_total[1h])
~~~

This expression estimates the number of orders created in the last hour. The result may be a decimal because Prometheus extrapolates across the time between samples; if an exact business count is needed, read authoritative transactional data.

A 5-minute window smooths out short-term fluctuations. A 30-second window reacts faster but is more volatile and sensitive to the scrape interval. Choose a window suited to the dashboard or alert goal while ensuring the window contains enough samples.

## 3. Counter reset on application restart

A counter in a process typically restarts from 0 after the process restarts. This is normal behavior, not a Micrometer bug.

Example samples from an instance:

~~~text
Time            Counter
10:00:00        100
10:00:15        120
10:00:30        140
10:00:45          3   <- process restarted
10:01:00         18
~~~

Simply subtracting 18 - 140 yields -122, which makes no sense as an event rate. A rate function designed for counters detects the reset and estimates the appropriate increase across the restart.

This is a key reason to keep cumulative counters in the application and let a reset-aware backend handle it. If the application computes the rate itself and exports a Gauge, the backend cannot reconstruct events that occurred before the process restarted.

An application-computed rate also usually resets to 0 or restarts when the process starts. If a dashboard aggregates multiple instances, local rates can be summed, but you must keep in mind that each instance computes over its own window and timing.

## 4. Computing rate directly in the application

There are cases where the application needs a precomputed local rate, for example:

- Displaying processing rate in an internal endpoint.
- Monitoring local throughput of a worker pool.
- Exporting a rate Gauge for direct reading by a monitoring system.
- Computing statistics over a fixed business window that the backend does not conveniently provide.

In such cases, the application must track the event count within the window, measure actual elapsed time, and update a rate value. The Gauge should only read the computed rate; do not let a Gauge callback mutate state or compute deltas with side effects when the backend scrapes.

The example below computes the average rate between two periodic samplings:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.LongAdder;

@Component
public class LocalOrderRate {
    private final Counter totalCreated;
    private final LongAdder eventsSinceSample = new LongAdder();

    private volatile double eventsPerSecond;
    private long lastSampleNanos = System.nanoTime();

    public LocalOrderRate(MeterRegistry registry) {
        this.totalCreated = Counter.builder("orders.created")
            .description("Total number of orders created")
            .register(registry);

        Gauge.builder(
                "orders.created.rate.local",
                this,
                LocalOrderRate::eventsPerSecond
            )
            .description("Local order creation rate")
            .register(registry);
    }

    public void recordCreated() {
        totalCreated.increment();
        eventsSinceSample.increment();
    }

    public double eventsPerSecond() {
        return eventsPerSecond;
    }

    @Scheduled(fixedDelay = 1000)
    public void refreshRate() {
        long now = System.nanoTime();
        long elapsedNanos = now - lastSampleNanos;

        if (elapsedNanos <= 0) {
            return;
        }

        long count = eventsSinceSample.sumThenReset();
        eventsPerSecond =
            count * 1_000_000_000.0 / elapsedNanos;

        lastSampleNanos = now;
    }
}
~~~

To activate @Scheduled, the application must enable scheduling, for example with @EnableScheduling on a Spring configuration class.

In the example:

- Counter orders.created holds the total number of orders created.
- LongAdder eventsSinceSample accumulates the event count since the last sampling.
- refreshRate() reads the event count, divides by actual elapsed time, and stores the new rate.
- Gauge orders.created.rate.local only reads the updated eventsPerSecond field.

Use System.nanoTime() to measure elapsed time. Do not use System.currentTimeMillis() for duration calculations because the system clock can be adjusted by NTP or administrative operations.

### Why divide by actual elapsed time?

A schedule running every second does not guarantee the method is always invoked at exactly 1,000 ms intervals. The thread may be delayed by CPU load, GC, or the scheduler.

The formula should be:

\[
rate = \frac{eventCount \times 10^9}{elapsedNanos}
\]

If the scheduler actually takes 1.2 seconds between two samplings, dividing by 1 second inflates the rate above reality. Using elapsedNanos measured with nanoTime accurately reflects the observed interval.

LongAdder is suitable when multiple threads concurrently increment event counts. sumThenReset() reads the current sum and resets the counter to 0. When updates occur right at reset time, some events may fall into the previous or next window; this is a windowed rate estimate, not an atomic per-event state snapshot.

### Be careful with lifecycle and rate semantics

The Gauge only reads the most recent value calculated by the scheduler. If the scheduler stops, the value can become stale yet still be exported. In a Spring environment, ensure the scheduler and bean have appropriate lifecycles.

A local rate also represents only the current process. With 10 instances, each instance exports its own rate. To get a system-wide rate, local rates can be summed if they share the same definition and unit, but this loses counter reset handling from raw data and may suffer skew from differing sampling windows. Usually, keeping per-instance counters and calculating rate in the backend is more reliable.

## 5. Comparing in-application rate vs. query-system rate

| Criterion | Compute in application | Compute in query system |
|---|---|---|
| Exported data | Computed rate, usually a Gauge | Cumulative Counter |
| Time window | Usually fixed in code or scheduler | Querying user can choose |
| Process restart | Rate state usually resets | Backend handles counter resets |
| Multi-instance aggregation | Must sum local rates | Compute rate per series then sum |
| Changing dashboards | Requires code changes for a different window | Change the query |
| Application overhead | Has window counter and scheduler | Lower, just increments counter |
| Accuracy | Depends on window and sampling method | Depends on scrape interval and backend algorithm |
| Best suited for | Local rates or internal logic needing a ready value | Dashboards, alerts, and system-wide analysis |

For general operational metrics, prefer exporting cumulative counters and computing rates in the backend. Compute in the application only when there is a specific requirement for a local rate or a business window that the backend cannot satisfy.

## 6. Choosing the time window

A rate is meaningless without specifying the calculation window. The same counter can have different rates depending on the observation interval.

Suppose a counter increases by 600 events in 5 minutes:

\[
rate_{5m} = \frac{600}{300} = 2 \text{ events/second}
\]

In the last single minute there were 240 events:

\[
rate_{1m} = \frac{240}{60} = 4 \text{ events/second}
\]

Both results are correct, yet they describe two different time intervals. Dashboards should clearly state the window or name panels accordingly so viewers do not confuse a long-term average rate with the most recent speed.

Principles for choosing a window:

- Longer windows smooth out fluctuations and suit overview dashboards.
- Shorter windows react quickly but are noisy under low traffic.
- The window must be long enough to contain multiple scrape samples.
- Alerts must balance sensitivity against the risk of firing on brief fluctuations.
- Comparing services requires using the same window definition and the same units.

With Prometheus, rate() requires more than one sample in the range vector. If the window is too short relative to the scrape interval, the expression may not have enough samples to compute.

## 7. Rate by instance, route, and outcome

Counters often carry tags such as service, method, route, or outcome. When querying, you can keep or drop dimensions to answer operational questions.

Rate by route:

~~~promql
sum by (uri) (
  rate(http_server_requests_seconds_count[5m])
)
~~~

Error rate by service:

~~~promql
sum by (service) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
~~~

Error ratio over total requests:

~~~promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
~~~

The error ratio expression must handle a zero denominator in dashboards or alerts. Actual metric and tag names depend on Spring Boot, Micrometer, and registry configuration; inspect scraped data before using queries.

Only group by tags with bounded cardinality. Routes should be route templates like /orders/{id}, not URLs containing actual IDs. Do not put request IDs, user IDs, or unbounded data into tags just to create breakdown dimensions.

## 8. Rate is not the same as total count

The following three queries answer three different questions:

~~~promql
rate(orders_created_total[5m])
~~~

Average events per second over the last 5 minutes.

~~~promql
increase(orders_created_total[1h])
~~~

Estimated event increase over the last hour.

~~~promql
orders_created_total
~~~

Current total counter for each series, usually since process startup or since the counting source was initialized.

Do not use current counter values to compare throughput across instances that have been running for different durations. An instance running longer can have a higher counter even if its current rate is lower.

If you need throughput, use rate. If you need quantity over an interval, use increase. If you need the process cumulative total, read the counter.

## 9. Testing rate calculations

When computing rate in the application, test the logic using a controllable clock or separate the calculation logic from the scheduler so it does not depend on real time.

Example of testing a pure rate calculation function:

~~~java
static double calculateRate(long eventCount, long elapsedNanos) {
    if (elapsedNanos <= 0) {
        throw new IllegalArgumentException("elapsedNanos must be positive");
    }
    return eventCount * 1_000_000_000.0 / elapsedNanos;
}
~~~

Cases to test:

- 100 events in 10 seconds returns 10 events/second.
- Zero events in the window returns 0.
- Zero or negative elapsedNanos is handled explicitly.
- When the scheduler is delayed, the calculation still uses actual elapsed time.
- Multiple threads incrementing the counter concurrently do not lose significant events.
- Process restart resets local rate according to policy.

For the query system, test PromQL or backend queries against data containing counter resets. Verify that rate is computed per series before sum, that windows contain enough samples, and that results have the expected units.

## 10. Common mistakes

- **Subtracting counter values without handling resets:** restarts can make the rate negative or wrong.
- **Summing counters across instances before computing rate:** can hide individual series resets.
- **Using a Gauge to store total events:** Counter is appropriate for cumulative counts.
- **Computing rate with currentTimeMillis:** wall clocks can jump; use nanoTime for elapsed time.
- **Assuming the scheduler runs every exact second:** must divide by actual elapsed time.
- **Giving a Gauge callback side effects:** scrapes may invoke the callback multiple times or at unexpected times; a Gauge should only read a snapshot.
- **Using local rate as system-wide rate:** each process only knows its own workload.
- **Choosing too short a window:** lacks samples and produces noisy rates.
- **Confusing rate with increase:** one is per-second speed, the other is total increase in the window.
- **Exporting both local rate and backend rate without distinguishing them:** dashboards may compare two different windows or semantics.

## 11. Selection checklist

- [ ] Determined whether a local rate or system-wide rate is needed.
- [ ] Keep cumulative Counters as the raw data for events.
- [ ] Prefer rate() in the backend for distributed dashboards and alerts.
- [ ] Compute rate in the application only when there is a specific requirement.
- [ ] Use System.nanoTime() to measure elapsed time.
- [ ] Divide by actual elapsed time instead of assuming an exact schedule.
- [ ] Rate Gauge only reads computed snapshots and does not mutate state.
- [ ] Handle restarts and sampling windows explicitly.
- [ ] Compute rate per series before aggregating across instances.
- [ ] Choose windows appropriate for the scrape interval and operational goals.
- [ ] Distinguish rate, increase, and cumulative counter values.
- [ ] Use bounded-cardinality tags when grouping queries.

Micrometer provides consistent counters for recording events. Applications can compute local rates using windows and a monotonic clock, while query systems can flexibly derive rates from cumulative counters. Choose where to compute based on the scope to observe: a single process or the entire system. For distributed dashboards and alerts, keeping counters as the data source and computing rates in the backend generally makes reset handling, instance aggregation, and window changes more convenient.
