# Aggregating Data in the Application vs. Computing at Query Time

In a Java system using Micrometer, observability data is typically processed at two points in time. The application records events and updates meters as operations occur; the monitoring system retrieves those measurements, combines multiple time series, and performs calculations at query time. These two layers complement each other: the application layer retains essential statistics at low cost, while the query layer produces operational views by service, version, deployment region, or time range.

Understanding the boundary between these two layers helps you choose the right meter type, avoid miscalculations across multiple instances, and control the volume of exported time series.

## Two Places Where Aggregation Happens

Micrometer is a backend-neutral instrumentation layer. Application code records measurements through meters such as `Counter`, `Timer`, `DistributionSummary`, and `Gauge`. `MeterRegistry` manages those meters and provides data to the corresponding registry or exporter. The monitoring backend ingests the data, stores it as time series, and enables operators to run queries.

```mermaid
flowchart LR
    subgraph App[Inside the Java Application]
        A[Application activity] --> B[Micrometer instrumentation]
        B --> C[MeterRegistry accumulates statistics]
    end
    subgraph Backend[Monitoring System]
        D[Registry or exporter] --> E[Backend stores time series]
        E --> F[Queries, dashboards, and alerts]
    end
    C --> D
```

You can distinguish the two layers with two questions: **What does the application need to remember about events that occurred?** and **How do operators need to combine those measurements to answer a question?**

- **In-application aggregation** takes place inside the Java process. Every time an event occurs, the meter updates statistical state such as count, total time, maximum value, or the number of observations falling into each bucket. When the registry collects data, the application exports these statistics rather than sending every individual event.
- **Query-time computation** takes place in the monitoring backend. Queries can compute the rate of increase of a counter over a time window, sum measurements across multiple instances, compute error ratios, take weighted averages, or estimate percentiles from histograms.

For example, a service running across six instances can record request counts and processing times independently inside each process. A backend query sums request counts across all six instances to produce service-wide traffic, or computes p95 from the histogram buckets of all instances.

## What Does the Application Aggregate?

Each meter type has its own semantics and accumulation behavior. Choose a meter based on the quantity to observe, because the backend can only compute accurately within the limits of the data the application has exported.

| Meter | Recorded Data | Common Questions |
|---|---|---|
| `Counter` | Total number of times an event occurs; value only increases during the meter's lifecycle | How many orders were created? |
| `Timer` | Observation count, total duration, and configured distribution statistics | How many requests arrived, what is total processing time, and how is latency distributed? |
| `DistributionSummary` | Count and sum of recorded values, plus distribution statistics if enabled | How large are the payloads? |
| `Gauge` | Value at read time, typically reflecting current state | How many items are currently in the queue? |
| `LongTaskTimer` | Number of active tasks and elapsed time of unfinished tasks | How many long-running tasks are currently active? |

`Counter` fits cumulative events such as completed requests or created orders. When you need a rate over time, the application exports the counter and the backend calculates the rate of increase. Do not manually build a gauge containing a rate by subtracting two counter reads inside the application: that approach depends on the update interval, complicates reset handling, and loses the ability to pick time windows at query time.

`Timer` is the right choice for measuring the execution time of an operation. A timer accumulates observation count and total duration; depending on configuration and registry, it also exports histograms or percentiles. `DistributionSummary` is used for distributions of non-time quantities, such as payload size or bytes processed. `Gauge` has different semantics: it reads a current value rather than accumulating past values.

### Example of recording events and duration

You can inject `MeterRegistry` into a service to record order counts and processing duration:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {
    private final MeterRegistry registry;
    private final PaymentGateway paymentGateway;

    public CheckoutService(
            MeterRegistry registry,
            PaymentGateway paymentGateway) {
        this.registry = registry;
        this.paymentGateway = paymentGateway;
    }

    public Receipt checkout(Order order) {
        Timer.Sample sample = Timer.start(registry);
        String result = "success";

        try {
            Receipt receipt = paymentGateway.charge(order);
            registry.counter("orders.created", "channel", order.channel())
                    .increment();
            return receipt;
        } catch (RuntimeException exception) {
            result = "failure";
            throw exception;
        } finally {
            sample.stop(registry.timer("checkout.duration", "result", result));
        }
    }
}
```

In this example, the counter increments only when payment succeeds. The timer records both success and failure cases, with a `result` label taking two finite values. `Timer.Sample` allows selecting the meter and tags once the operation finishes, so the actual outcome of the operation can be attached to the measurement.

Tag values must have a controlled set of values. `channel` should come from a finite set of channels such as `web`, `mobile`, or `partner`; do not attach `orderId`, email, customer ID, or URLs containing identifiers to meters. If every request generates a new tag combination, the number of time series grows rapidly and puts pressure on memory, network, backend storage, and queries.

### Histograms and percentiles

To query percentiles across multiple instances, the backend needs combinable distribution data. With `Timer`, you can enable percentile histograms and service-level objectives (SLOs) aligned with operational questions:

```java
import java.time.Duration;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class RequestMetrics {
    private final Timer requestTimer;

    public RequestMetrics(MeterRegistry registry) {
        this.requestTimer = Timer.builder("http.server.request")
                .description("HTTP request processing duration")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .register(registry);
    }

    public void record(Runnable handler) {
        requestTimer.record(handler);
    }
}
```

Histogram buckets represent the number of observations falling within value intervals. The backend can sum the counts of matching buckets from multiple instances and then estimate percentiles. Bucket boundaries must be consistent across instances for the aggregated result to be meaningful.

`publishPercentiles(...)` can export percentiles computed locally inside each process. These independent percentiles cannot be summed or averaged to produce an accurate service-wide percentile. For example, a p95 of 100 ms on instance A and a p95 of 500 ms on instance B do not mean the system-wide p95 is 300 ms. When you need aggregated percentiles, use histograms with appropriate buckets and let the backend compute them from merged data.

Histogram export capabilities and measurement representations depend on the registry and backend. Check the actual metric format produced by the exporter before writing queries.

## How the Backend Computes at Query Time

The backend receives time series from multiple processes and usually associates them with dimensions such as `service`, `instance`, `region`, `method`, or `status`. A query decides which series to group, which time range to select, and which calculation to apply. With Prometheus, PromQL is a concrete example; other backends may use different query languages, yet the aggregation principles remain similar.

### Computing rate from a counter

A per-process counter increases over time and may reset to its initial value when the process restarts. With PromQL, compute `rate` on each series first before summing series across the desired dimensions:

```promql
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

This query estimates requests per second over a five-minute window, then sums instances belonging to the same service. The metric name illustrates Micrometer's Prometheus convention for a `Timer`; the actual name also depends on the meter name, base unit, and registry used.

Computing the rate before summing allows Prometheus to handle counter resets on individual instances. If you sum raw counters from multiple instances first and then compute the rate, a single reset can corrupt the aggregated result.

### Computing average processing duration

For a timer exported as total duration and observation count, the average duration over a query window is the increase in total duration divided by the increase in observation count:

```promql
sum by (service) (
  rate(http_server_requests_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

This is a request-weighted average. Do not take a simple average of per-instance averages, because an instance handling 10 requests and an instance handling 10,000 requests do not contribute equally to the observations.

### Estimating p95 from a histogram

When a timer exports histogram buckets, you can compute p95 across instances of the same service:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

`le` is the label indicating the upper bound of a bucket in a Prometheus histogram. The query computes the rate of increase per bucket, sums corresponding buckets per service, and then estimates the percentile. The result is an estimate based on bucket boundaries, not an exact calculation over all original request samples.

### Computing error ratio

If the request timer or counter has a normalized status label, you can divide error traffic by total traffic:

```promql
sum by (service) (
  rate(http_server_requests_seconds_count{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

Label names and status classification must match actual data. When traffic is zero, the query may return no samples or an undefined result; dashboards and alerts should handle this case according to their intended purpose.

## Choosing Where to Place Computations

| Requirement | Handle in Application | Handle at Query Time |
|---|---|---|
| Counting occurring events | Increment `Counter` when the event occurs | Compute rate, service-wide total, or ratio over a time window |
| Measuring operation duration | Record with `Timer` | Compute average, p95/p99, or compare across versions |
| Measuring size or value distributions | Record with `DistributionSummary` | Aggregate distributions and compare by group |
| Instantaneous state | Expose `Gauge` for current value | Compare, group, or apply alert thresholds |
| Fixed statistical rules tied to each event | Accumulate using a meter with matching semantics | Reuse measurements to build multiple views and time windows |

A helpful rule of thumb is to let the application record **events and basic statistics**, while the backend performs **time-window-dependent or aggregation-scope-dependent calculations**. For example, the application records each request into a timer; the backend can compute p95 over five minutes, one hour, or by region without modifying application code.

Computations should stay inside the application only when they are a stable part of the measurement itself and can be expressed with an appropriate meter. If the application pre-aggregates multiple events into a single value and exports only that value, the backend loses the ability to change windows, group differently, or inspect detailed distributions.

## Common Aggregation Pitfalls

### Averaging averages

Per-instance averages cannot be summed or averaged unweighted to represent the whole system. Aggregate `sum` and `count`, then divide total sum by total observation count. For percentiles, use mergeable histograms rather than aggregating individual percentiles.

### Summing counters before handling resets

Counters can reset when a process restarts. In PromQL queries, apply `rate` or `increase` on each individual series before `sum` so resets are handled per instance.

### Creating too many tags

Each combination of meter name and tags forms a separate time series. Unbounded tags such as `userId`, `orderId`, tokens, IP addresses, or full URLs can create massive cardinality. Normalize paths into route templates, classify outcomes into finite groups, and keep only dimensions genuinely needed for dashboards or alerts.

### Comparing incompatible histograms

If instances export histograms with different bucket configurations, merging them can produce hard-to-interpret or incompatible distributions. Histogram and SLO configurations should be consistent across all instances of a service. Also verify whether the backend supports the histogram type exported by the registry.

### Confusing instantaneous and cumulative values

A gauge reflects state when read; a counter reflects cumulative events; a timer records executions. Using a gauge for occurred event counts can drop data between scrapes. Using a counter to represent current queue length also fails to reflect state accurately as items are added and removed.

### Choosing an inappropriate query window

Short time ranges react quickly but fluctuate easily under low traffic; long time ranges are smoother but introduce lag when a new incident begins. Choose windows based on chart or alert goals, while accounting for scrape interval and actual traffic volume.

## Checking Instrumentation Design

Before adding a metric to a dashboard or alert, check the following points:

1. Each meter reflects the right quantity: events use a counter, durations use a timer, value distributions use a distribution summary, and current state uses a gauge.
2. Meter names and tags follow consistent conventions across instances, versions, and environments.
3. Tag values belong to finite sets and do not contain per-request or per-user identifiers or sensitive data.
4. If service-wide percentiles are needed, histograms are enabled and buckets are compatible across all instances.
5. Queries handle counter resets, aggregate along the right dimensions, and use appropriate time windows.
6. Averages are computed from total time and observation count; percentiles are computed from aggregatable histograms.
7. Actual metrics have been inspected at the endpoint or in the backend, because exported names and units can vary by registry.

You can test instrumentation with `SimpleMeterRegistry` to confirm that counters increment properly, timers record expected counts and durations, or gauges read expected values. Afterward, test the exporter and backend queries separately to verify that metric names, tags, units, and buckets match dashboard assumptions.

## Conclusion

Micrometer provides a consistent way to record measurements in Java applications; the registry translates those measurements to monitoring systems. The application is responsible for choosing meters and accumulating base data with accurate semantics. The backend is responsible for combining time series across instances, dimensions, and time windows to produce rates, ratios, averages, or percentiles. Keeping this boundary clear allows measurements to be reused across many operational questions without complicating instrumentation or creating runaway cardinality.
