# Managing distribution expiry, buffers, and decayed max behavior

A request taking 8 seconds finished, yet several minutes later the `max` metric still shows 8 seconds. At another time, `max` drops back to 0 even though the application never restarted. Both behaviors can be completely consistent with Micrometer's time-windowed distribution mechanics.

When operating Spring Boot Actuator, you need to understand how long data is retained inside the application, when the registry exports data, and how the monitoring system interprets it. Looking only at the name `max`, it is easy to confuse a local window's maximum with the slowest request since startup, or to confuse distribution retention time with Prometheus data retention.

This lesson focuses on `Timer`, `DistributionSummary`, and Micrometer's distribution expiry and buffer configuration. The registry sections explain common models; a backend name does not replace verifying the actual registry, version, configuration, and exported output.

## 1. Concepts to keep separate

| Concept | Where it applies | Question it answers |
|---|---|---|
| `distributionStatisticExpiry` | Distribution inside the application | After how long does a distribution segment rotate or expire? |
| `distributionStatisticBufferLength` | Distribution inside the application | How many segments exist in the ring buffer holding distribution data? |
| Registry step | Step-based registries | On what interval does the registry organize, aggregate, or export data? |
| Scrape interval | Pull-based collection systems | How often does the backend fetch a snapshot from the application? |
| Publish interval | Push-based registries or exporters | How often is data sent out? |
| Query range | Monitoring queries | Over what historical span does the query read data? |
| Retention | Monitoring storage | How long is collected data kept on the backend? |

These intervals can interact, but they are not identical. Setting expiry to one minute does not make Prometheus delete data after one minute. Changing a query from `[5m]` to `[30m]` also does not make the application retain local histograms longer.

## 2. Components of a distribution measurement

A typical timer can provide several components:

- **Count:** number of recorded observations.
- **Total time:** sum of durations across recorded observations.
- **Max:** a maximum value whose time semantics depend on the meter and registry implementation.
- **Local percentiles:** quantiles estimated by the application if enabled.
- **Histogram buckets:** observation counts per boundary if supported by the registry and requested by configuration.

`DistributionSummary` follows a similar model for non-time quantities, such as payload size or batch item count. It has count, total recorded amount, max, and optional distribution components.

Not all components share the same expiration. For instance, with Prometheus's cumulative histogram model, buckets can continue incrementing across the meter's lifetime while the max gauge expires according to a local window. Therefore, the following situation is not necessarily a bug:

```text
count remains > 0
sum remains > 0
max dropped to 0 after a period with no new observations
```

Count and sum may describe cumulative history, while max describes the recent retention window.

## 3. Time-windowed distribution ring buffer

### 3.1. Meaning of expiry and buffer length

Micrometer uses time-windowed structures for measurements such as time-window max and local percentiles. Rather than keeping an unbounded dataset, the distribution structure is split into segments that rotate over time.

Two key parameters are:

```text
E = distributionStatisticExpiry
B = distributionStatisticBufferLength
```

The span for old information to expire completely is often described as:

```text
H = E × B
```

Example:

```text
expiry = 1 minute
bufferLength = 3

H = 3 minutes
```

This is a conceptual model of the distribution buffer's lifecycle. It does not mean the application stores every individual request verbatim in a list for exactly three minutes, nor does it guarantee every measurement stays retained for precisely 180 seconds from when it occurred. Rotation happens along time boundaries and internal structure algorithms; exact observation timing also depends on when writes and reads occur.

### 3.2. Why are multiple buffer segments needed?

A large spike might occur right before the collection system experiences a delay. If the value were wiped immediately at the very next window shift, the monitoring system might never see it. Keeping information across multiple buffer segments reduces the risk of losing sight of an event due to scrape timing, publish schedules, or brief stalls.

You can picture it simply:

```text
Time --------------------------------------------------------------->
             segment 1       segment 2       segment 3
             [  data   ]     [  data   ]     [  data   ]

After each expiry cycle:
- part of the buffer rotates;
- data past the retention horizon no longer contributes to results;
- new data continues to be recorded.
```

This diagram illustrates the windowing concept, not a fixed memory layout for every registry type. Implementations of max, percentiles, and histograms do not necessarily store data in the same structure.

### 3.3. Defaults are not constants across all registries

In common Micrometer implementations, default expiry is tied to the registry's step and buffer length is often 3. When switching registries or changing the step, do not assume distribution retention stays identical. Some registries or histogram modes also manage distribution components in their own way.

In operational documentation, explicitly record configured values rather than just writing "uses default." When relying on defaults, verify against the exact Spring Boot, Micrometer, and registry versions used by the application.

## 4. How time-window max differs from lifetime max

### 4.1. Time-window max

For standard timers and distribution summaries using time-window max, the maximum reflects information still valid inside the time buffer. A large observation can persist across multiple reads and does not vanish immediately once the request finishes.

Example:

```text
Illustrative config: expiry = 1 minute, bufferLength = 3

10:00:10  Record an 8-second request
10:00:20  Read max: may observe 8 seconds
10:01:00  No slower requests: max may still read 8 seconds
...       Older segments continue rotating
After old data expires:
           If no new observations arrive, max may return to 0
```

Do not treat this example as a requirement that max must change on an exact second boundary. The essential meaning is that max decays, spans a retention window, and can return to 0 without a restart.

If new requests keep arriving and all are fast, once the 8-second value expires, max will reflect the newer observations remaining in the window. If there are no new observations at all, 0 can represent an empty window rather than meaning a request just completed in 0 seconds.

### 4.2. Lifetime max

Lifetime max is the highest value since a starting point, such as since JVM startup. This value does not decay during normal operation. It only resets when the stateful object is recreated or explicitly reset.

Do not assign this meaning to `Timer.max(...)`. If you genuinely need "the slowest request since deployment," define a separate requirement, evaluate instance lifecycles, and design how that event is tracked. A process-lifetime max is lost on restart and does not automatically become a service-wide max across deployments.

### 4.3. Max on different meters does not necessarily mean the same thing

- A standard `Timer` measures completed work recorded into the timer.
- `LongTaskTimer` tracks in-progress tasks; duration of an active task has a different meaning from completed request latency.
- `FunctionTimer` relies on functions supplying count and total time and does not provide the full max and distribution model of a regular `Timer`.
- A custom application gauge whose name contains `max` can have whatever semantics application code defines.

Therefore, before diagnosing "max got reset," verify the actual meter type, not just the series name.

## 5. Semantics across registry models

### 5.1. Pull-based cumulative registries: Prometheus example

With classic histograms and timers common in Prometheus integrations:

- `_count` and `_sum` have cumulative counter semantics over the measurement series lifecycle and can reset when the meter or process is recreated.
- `_bucket` series are cumulative counters per bucket boundary.
- The `_max` series, when exported by the registry, is typically a gauge reflecting the application's time-window max.
- `rate()` or `increase()` on counters creates a backend query-window view.

This leads to an important distinction:

```text
expiry of the local distribution
is NOT the same as
resetting cumulative buckets exported to Prometheus
```

You may see buckets still reflecting a slow historical request in cumulative counts while `_max` has already dropped or returned to 0. To ask "how many slow requests occurred in the last five minutes," query the bucket increase over five minutes. You do not need cumulative counts to expire inside the application to answer that question.

Illustrative export excerpt, with labels omitted:

```text
http_server_requests_seconds_count{...} 1200
http_server_requests_seconds_sum{...} 84.5
http_server_requests_seconds_max{...} 0.0
```

`...` indicates omitted labels. This triplet can be completely valid if 1,200 requests occurred historically while the max window currently holds no active observations. Series names and exported components must always be verified from actual scrape output.

Scraping only reads a snapshot. It does not automatically reset max and is not a "read-and-clear" operation.

### 5.2. Step-aggregated push-based registries

Some registries organize data by step intervals and then push results to the backend. Counts, totals, rates, or other components may represent completed intervals rather than process-lifetime cumulative counters.

However, do not infer that every component of a meter resets identically on every step. Time-window max may use a multi-segment buffer; a single large value can appear across consecutive publishes. The backend may also further aggregate incoming points on its own intervals.

To interpret properly, know:

1. How long is the registry step?
2. Do exported values represent the current interval, the just-completed interval, or a separate retention window?
3. Does max use Micrometer's time buffer or get converted into a backend distribution structure?
4. Does the backend treat incoming data as samples, deltas, rates, or cumulative counts?
5. Which aggregation does the chart apply over received points?

Do not mechanically apply a PromQL counter formula to data pushed per step by a push registry. Follow the semantics agreed upon by the registry and backend.

### 5.3. Registries or exporters supporting different temporalities

In systems with cumulative or delta temporality, a histogram can describe accumulation from a start point or just the change within a reporting interval. Some export paths may also carry interval min/max information depending on format and configuration.

Hence, "the backend receives a histogram" is not enough to conclude max has the same semantics as Prometheus's `_max` gauge. Check the data type on the export path and how the backend aggregates it. If a pipeline passes through a collector, temporality conversion or re-aggregation intervals can alter how numbers should be interpreted.

Do not apply classic histogram rules by default to native histograms, exponential histograms, or backend-specific distributions. Those formats have their own bucket layouts and processing rules.

### 5.4. Local development registries

A simple registry in local development lets you inspect count, sum, and max directly on meters. It does not fully simulate production backend behavior, especially scraping, step intervals, temporality, and data gap handling.

If test runs with a local registry show different max values from production dashboards, compare registry mechanics and observation timing before concluding instrumentation code is wrong. A single snapshot from Actuator also does not prove the full history of a series in the backend.

## 6. Configuring via Spring Boot properties

The following example configures the distribution of the default HTTP meter:

```yaml
management:
  metrics:
    distribution:
      expiry:
        http.server.requests: 1m
      buffer-length:
        http.server.requests: 3
      percentiles:
        http.server.requests: 0.95,0.99
```

In this example:

- `expiry` sets the rotation interval for distribution information.
- `buffer-length` sets the number of segments in the buffer.
- `percentiles` requests local quantiles, if supported by the registry.

Distribution properties do not create meters by themselves or guarantee the backend exports the exact data type you expect. Matching instrumentation and an appropriate registry are required. If the application customized the HTTP meter name, use the actual meter name instead of the default.

For exporting histograms to a backend, use its own configuration:

```yaml
management:
  metrics:
    distribution:
      expiry:
        http.server.requests: 1m
      buffer-length:
        http.server.requests: 3
      percentiles-histogram:
        http.server.requests: true
      minimum-expected-value:
        http.server.requests: 1ms
      maximum-expected-value:
        http.server.requests: 10s
      slo:
        http.server.requests: 100ms,300ms,1s,5s
```

This configuration illustrates parameters that may be needed when exporting distributions. With a cumulative registry like Prometheus, do not interpret expiry as a TTL that deletes bucket counts. Different distribution structures may use subsets of these settings differently.

`maximum-expected-value` bounds the expected bucket range for distribution management; it is not a request timeout and does not cap max at 10 seconds. Likewise, expiry does not stop an operation after one minute. Timeouts must be configured on the component executing the work or network call.

## 7. Direct configuration for business timers

When an application-created timer needs an explicit policy, you can use the builder:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public final class PaymentMetrics {

    private final Timer processing;

    public PaymentMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("payments.processing")
                .description("Duration of completed payment processing")
                .tag("operation", "authorize")
                .distributionStatisticExpiry(Duration.ofMinutes(1))
                .distributionStatisticBufferLength(3)
                .register(registry);
    }

    public void record(Runnable operation) {
        processing.record(operation);
    }
}
```

This example focuses on expiry and buffer settings. If local percentiles or histograms are needed, add the corresponding configuration according to your goal and registry support. Standard max does not require enabling p95 or histograms to exist.

Register a meter once per intended tag combination. Avoid generating dynamic meter names or tags per payment. Once a meter with a given name and tag set is registered, calling the builder again with different settings is not a reliable mechanism to dynamically alter that meter's distribution. Configure before creation and apply changes through a managed deployment lifecycle.

To apply a shared policy across multiple auto-created meters, use a `MeterFilter`:

```java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.distribution.DistributionStatisticConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;

@Configuration(proxyBeanMethods = false)
class DistributionWindowConfiguration {

    @Bean
    MeterFilter httpDistributionWindow() {
        return new MeterFilter() {
            @Override
            public DistributionStatisticConfig configure(
                    Meter.Id id,
                    DistributionStatisticConfig config) {
                if (id.getName().equals("http.server.requests")) {
                    return DistributionStatisticConfig.builder()
                            .expiry(Duration.ofMinutes(1))
                            .bufferLength(3)
                            .build()
                            .merge(config);
                }
                return config;
            }
        };
    }
}
```

Choose one clear policy owner for the same property on the same meter. If external configuration, filters, and builders all touch the same property, understand precedence/order so intended settings are not overwritten. Filters must be registered before the relevant meters are created.

## 8. Choosing expiry and buffers for operational goals

### 8.1. Start from the question to answer

A requirement like "must see a slow request even after a delayed scrape" differs from "want the max window to respond quickly when the system recovers." Increasing retention helps the first goal but makes the max gauge decay slower after an incident.

Trade-off examples:

| Scenario | Consideration | Trade-off |
|---|---|---|
| Regular 15-second scrapes, need to catch brief spikes | Retain data long enough across multiple scrapes | Old max may appear across multiple snapshots. |
| Very low-traffic service | Retain longer if observing rare events | Numbers may look stale; must check traffic alongside. |
| Need to know if the system recovered quickly | Shorter window or query-window histograms | May miss events if collection slows down. |
| Many routes and tags | Limit unnecessary distribution structures | May need to pick fewer key metrics. |
| Backend already aggregates over its own interval | Align interval semantics and temporality | Cannot tune just one parameter in the application. |

There is no single optimal setting for every system. Document why max is retained and avoid treating max as a guaranteed event audit log.

### 8.2. Relationship to scrape or publish interval

If effective retention is too short relative to the gap between collections, a large value can appear and expire before the backend ever sees it. Scrape delays, network drops, or process stops raise this risk further.

Conversely, extending retention does not guarantee every event is captured. The application can still crash before a scrape, lose in-memory state, or be replaced by a new instance. For per-event forensic investigation, combine logs or traces with appropriate retention policies.

Do not change the scrape interval just to "make max reset." Scraping and distribution rotation are separate mechanisms.

### 8.3. Memory and CPU cost

Longer buffers can increase in-application distribution state, especially with client-side percentiles enabled across many tagged meters. Exact cost depends on histogram structure, precision, bucket count, and registry optimizations; do not apply one fixed byte formula across every meter type.

One way to estimate risk scope is:

```text
Number of meter/tag combinations
× effective buffer segments
× distribution structure size per segment
```

This is a way to reason about cost trends, not an exact memory formula. For some cumulative histograms, buffer usage differs from client-side percentiles.

Longer expiry also does not reduce Prometheus time-series count. Series count is driven mainly by label combinations, buckets, and exported components. Managing JVM buffer memory and managing backend cardinality are related but distinct tasks.

## 9. Reading max correctly on dashboards

### 9.1. Max across instances

Assuming the registry exports `http_server_requests_seconds_max` with appropriate labels, the illustrative query below takes the largest max gauge across instances per route:

```promql
max by (uri, method) (
  http_server_requests_seconds_max{job="payments-api"}
)
```

This query selects the highest current max sample among the selected instances. It does not synchronize local windows, recover expired data, or guarantee representation of the exact same request timeframe across all replicas.

Chart titles should state the meaning clearly, such as "Max still retained on instances." If the goal is "slowest request in 15 minutes," check whether the data actually supports claiming that statement.

### 9.2. `max_over_time` does not reconstruct request timestamps

Example:

```promql
max_over_time(
  http_server_requests_seconds_max{job="payments-api"}[15m]
)
```

The result is the largest sample value of the max series observed by Prometheus over 15 minutes. However, a sample at 10:05 may still retain the peak of a request that occurred before 10:05. Thus, the query can keep showing that value even after the actual request fell outside the last 15 minutes.

There are two window layers:

```text
Application max retention window
              |
              v
      Scraped samples
              |
              v
15-minute max_over_time window
```

Stacking these two layers does not yield an exact 15-minute request window. Likewise, a request Prometheus never scraped cannot be recovered by stretching the query range.

### 9.3. Do not use `rate` on a max gauge

`rate()` fits counters with cumulative semantics, not a max gauge that rises and falls due to window expiry. Running `rate(max[5m])` will not tell you "the rate of slowest requests."

For average duration in the cumulative Prometheus model, divide the increase in total time by the increase in observation count:

```promql
sum(rate(http_server_requests_seconds_sum{job="payments-api"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="payments-api"}[5m]))
```

If the goal is aggregated percentiles across replicas, use an aggregable histogram. Max, average, and percentiles answer different questions; do not casually swap one for another.

## 10. Low-traffic services and the meaning of zero

An admin endpoint called only a few times per hour may see max drop to 0 between calls. That can be normal expiration behavior. If a dashboard shows "latency = 0 ms," viewers easily misread it as the endpoint being called constantly and responding instantaneously.

Place at least one recent-traffic metric next to max. In the cumulative counter model, you can check:

```promql
increase(http_server_requests_seconds_count{job="payments-api"}[5m])
```

When there are no observations in the window, display "no requests" or an appropriate data state rather than interpreting max = 0 as a performance result. When aggregating by route, keep matching filters and required labels across both charts.

Distinguish between:

- **Max equals 0:** may be a distribution window with no remaining observations.
- **No series:** meter may not be created yet, tag combination has not occurred, scrape failed, instance disappeared, or data was filtered out.
- **Count not increasing:** no new observations in the window or pipeline stopped updating.
- **Scrape failure:** backend missed fresh snapshots, different from the application receiving zero requests.

Do not configure rules that replace every missing value with 0 before understanding the cause. That can make a collection outage look like full system recovery.

## 11. Troubleshooting workflow for dropping, sticky, or mismatched max

### Case A: Max drops without a restart

1. Confirm it is a `Timer` or `DistributionSummary` using time-window max.
2. Check effective expiry and buffer length.
3. Verify whether old observations aged out of the retention horizon.
4. Check recent traffic to separate an empty window from faster requests.

A dropping max can be normal behavior, not proof that data was recorded wrong.

### Case B: High max lingers too long

1. Check the retention horizon `expiry × bufferLength` per configuration and registry implementation.
2. Check whether new slow requests keep re-recording the same peak level.
3. Check whether queries use `max_over_time` or the backend retains peaks over an additional interval.
4. Check whether dashboards show stale data due to interrupted scraping.
5. Cross-check actual request timestamps via traces or logs if needed.

### Case C: Actuator and dashboard display different values

1. Identify which meter and tag combination Actuator is querying.
2. Identify how many instances, URIs, statuses, or environments the dashboard aggregates.
3. Check last scrape timestamp and publish latency.
4. Check units: APIs may return different units than the dashboard formats.
5. Check aggregation functions and query windows.

Two numbers observed at different times or across different scopes do not need to match.

### Case D: Configuration change has no visible effect

1. Confirm the meter name in configuration is the Micrometer name, not the Prometheus-normalized name.
2. Check whether the meter was registered before the configuration policy was applied.
3. Check whether builder, filter, and external config overlap on the same property.
4. Verify whether the registry uses that property for the observed component.
5. Confirm new instances picked up the config and dashboards are not mixing data from old replicas.

## 12. A controlled observation experiment

You can observe the max lifecycle in a development environment as follows:

1. Create a business timer with a fixed name and tag; configure a 10-second expiry and buffer length of 3 to shorten observation time.
2. Record one slow task, then record several faster tasks.
3. Observe max periodically via the meter or exported registry output. Do not read just once at the end.
4. Stop recording tasks and keep observing past the configured retention horizon.
5. Note when max still retains the slow value, when it steps down, and when it returns to 0 if the window empties.
6. Compare the same event against the Prometheus snapshot: count, sum, and cumulative buckets do not necessarily drop with max.
7. Place a historical query like `max_over_time` next to the current max value to see how the backend can still hold an older sample.

The goal of the experiment is to observe timing semantics. Do not infer a second-accurate reset guarantee from one run, because buffer boundaries, read timing, and runtime behavior all affect when changes become visible.

When inspecting via Actuator, allow access only to required endpoints from managed sources. You do not need to expose configuration or sensitive admin endpoints publicly just to view a timer.

## 13. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| Expiry is how long Prometheus keeps data | Expiry belongs to the in-app distribution; retention belongs to the backend. |
| One scrape clears max | Scrapes usually read a snapshot; max rotates on its own schedule. |
| Max = 0 proves requests are ultra-fast | The window may hold no observations; check traffic volume. |
| Every meter containing "max" is a time-window max | Identify the actual meter type and implementation. |
| Switching registries only changes wire protocol | Registries can also change step, temporality, and aggregation semantics. |
| Keeping max longer guarantees no missed events | In-memory data can still be lost before collection. |
| Maximum expected value is a request latency cap | It is a distribution parameter; timeouts are a separate policy. |
| Historical max on a dashboard came strictly from inside the query range | Samples can carry peaks from earlier requests. |
| Increasing buffer length reduces series count | Buffers affect local state; cardinality is driven mainly by meters, labels, and buckets. |

## 14. Check your understanding

**A timer has count 500 yet max is 0. Is the timer definitely broken?**

No. With cumulative registries, count retains the history of 500 measurements while time-window max data has expired. Check recent traffic, expiry, and buffer settings.

**Does changing the scrape interval from 30 seconds to 10 seconds shrink a three-minute max retention window to one minute?**

Not automatically. Scrape interval belongs to the collector. Max lifetime is governed by distribution configuration and implementation in the application, unless another configuration explicitly links them.

**If expiry is doubled, do Prometheus cumulative histogram buckets automatically forget a request after the new duration?**

No. Cumulative buckets are not an expiring list of requests. To observe a recent span, query the counter increase over that span.

**Should you use time-window max to verify an SLO of 99% of requests under 300 ms?**

Max helps spot outliers but does not tell you the proportion of requests meeting a threshold. You need a bucket at 300 ms and total request count over the same observation set, or an equivalent SLO measurement mechanism.

**When switching registries, what should be documented in operational runbooks?**

Meter type, unit, step, expiry, buffer length, exported components, temporality if applicable, collection schedule, and query formulas. These details help operators understand which timeframe a rising or falling max represents.

A trustworthy dashboard must describe the time chain from when a request is recorded to when an operator views the number. With Spring Boot Actuator and Micrometer, understanding expiry, buffers, and registries is essential for interpreting max accurately rather than treating it as a peak with fixed meaning in every context.
