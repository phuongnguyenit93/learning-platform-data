# Publish Interval, Scrape Interval, and Distribution Window Are Separate Parameters

When delivering metrics from Micrometer to a monitoring system, multiple time intervals coexist. Three parameters that are frequently confused are the **publish/step interval**, the **scrape interval**, and the **distribution statistics window**.

They control three different things:

- The publish interval determines how often a push registry aggregates and sends data to the backend.
- The scrape interval determines how often a pull backend reads the application's metrics endpoint.
- The distribution window determines how long time-windowed distribution statistics inside Micrometer retain recent data.

Changing one parameter does not automatically change the other two. If you misconfigure them or interpret them as a single time span, dashboards may display stale data, percentiles may shift unexpectedly, or alerts may trigger later than anticipated.

## 1. Three intervals, three responsibilities

| Parameter | Controlling component | Question it answers | Example |
|---|---|---|---|
| **Publish/step interval** | Micrometer push registry | How often does the registry send accumulated data? | Every 30 seconds |
| **Scrape interval** | Pull metrics backend like Prometheus | How often does the backend read the application's endpoint? | Every 15 seconds |
| **Distribution window** | Meter distribution statistics in Micrometer | Over what period do windowed stats like max/percentiles retain recent observations? | Expiry 2 minutes, buffer length 3, approx. 6-minute window |

A system can use a push registry without any scrape interval. A system using Prometheus scraping has a scrape interval without a push publish interval on the Prometheus registry. The distribution window is a meter statistic configuration and can exist in both integration styles.

The flows can be illustrated as follows:

```mermaid
flowchart TD
    A["Application records meters"]
    B["Push registry<br/>aggregates data by step"]
    C["Backend receives data<br/>after each publish"]
    D["Pull registry / endpoint"]
    E["Prometheus scrapes on schedule"]
    F["Backend stores time series"]
    G["Distribution statistics window<br/>expiry × bufferLength"]
    H["Client-side max/percentiles"]

    A --> B --> C
    A --> D --> E --> F
    A --> G --> H
```

The distribution window affects statistics computed inside the application. It is neither the schedule for sending data nor the schedule on which the backend reads the endpoint.

## 2. Publish interval (or step interval)

With a push registry, the application sends metrics to the backend on a schedule. In Micrometer, many such registries inherit the `StepMeterRegistry` model. A step defines the period over which data is accumulated before the registry publishes.

For example, configuring a 30-second step:

- From 10:00:00 to 10:00:30: the registry accumulates data for the first step.
- Around 10:00:30: the registry publishes that step's data.
- From 10:00:30 to 10:01:00: the registry accumulates data for the next step.
- Around 10:01:00: the registry publishes the next step.

For step counter or step timer meters, exported values typically reflect the data of the step that just finished. This fits backends that ingest periodic data and fixed-window measurements.

### Example step configuration

For registries whose config extends `StepRegistryConfig`, the step is provided via the `step()` method. Example illustrating a custom registry configuration:

```java
import io.micrometer.core.instrument.step.StepRegistryConfig;

import java.time.Duration;

public interface MetricsPushConfig extends StepRegistryConfig {

    @Override
    default String prefix() {
        return "example";
    }

    @Override
    default Duration step() {
        return Duration.ofSeconds(30);
    }

    @Override
    default String get(String key) {
        return null;
    }
}
```

In a real application, a concrete registry usually has its own config interface and can load the step from its corresponding property. Use the property published by the registry and Spring Boot version in use; property prefixes are not identical across all backends.

A step that is too long delays data arrival at the backend and obscures short changes behind the publishing cadence. A step that is too short increases send frequency, network overhead, and backend processing pressure. Choose the step based on data latency requirements and the monitoring system's ingestion capacity.

## 3. Scrape interval of a pull system

In the pull model, the application exposes a metrics endpoint and the backend actively reads it. Prometheus is a common example. The scrape interval is configured in Prometheus, not decided by `MeterRegistry`.

Example of Prometheus scraping every 15 seconds:

```yaml
scrape_configs:
  - job_name: order-service
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - order-service:8080
```

If the scrape interval is 15 seconds, Prometheus attempts to collect one sample every 15 seconds. If a scrape exceeds the timeout or the endpoint is unreachable, that collection attempt can fail.

The scrape interval affects:

- Latency from when state changes until the backend receives a new sample.
- Ability to observe brief fluctuations.
- Number of samples stored and load generated by scraping.
- Temporal resolution of queries and alerts.

Scraping every 5 seconds does not mean Micrometer publishes every 5 seconds. With the Prometheus pull registry, Prometheus simply reads the current values exposed by the endpoint at scrape time.

### Scrape interval is not data retention

Prometheus stores scraped samples according to the server's retention policy. Scrape interval determines the density of new samples, while retention determines how long the backend keeps history. Both concepts are also independent of Micrometer's distribution window.

## 4. Distribution window in Micrometer

Timer and DistributionSummary can export distribution statistics such as max and percentiles. Some statistics are computed over a time window rather than keeping the maximum or percentile since application startup.

Micrometer uses two key settings:

- `expiry`: duration of one segment in the statistical window.
- `bufferLength`: number of time segments kept in the ring buffer.

The approximate time window is determined by:

$$
\text{time window} = \text{expiry} \times \text{bufferLength}
$$

For example:

$$
2 \text{ minutes} \times 3 = 6 \text{ minutes}
$$

With `expiry=2m` and `bufferLength=3`, windowed statistics such as client-side max and percentiles reflect observations over roughly the last 6 minutes. When old segments expire without new observations, the windowed max can drop or return to 0.

This is not Prometheus retention. Micrometer does not store data in this buffer as a substitute for the backend's time-series store.

## 5. Configuring expiry and bufferLength

Distribution statistics can be configured globally in Spring Boot:

```yaml
management:
  metrics:
    distribution:
      expiry: 2m
      buffer-length: 3
```

This configuration sets the default expiry and buffer length for distribution statistics created through the corresponding configuration mechanism. You can also configure histograms, percentiles, or SLOs per meter:

```yaml
management:
  metrics:
    distribution:
      expiry: 2m
      buffer-length: 3
      percentiles:
        http.server.requests: 0.5, 0.95, 0.99
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 100ms, 300ms, 500ms, 1s
```

The meter name must match a meter the application actually registers. Configuring percentiles or histograms does not create a meter if the application has not instrumented that operation.

Changing expiry from 2 minutes to 30 seconds while keeping buffer length at 3 shrinks the approximate statistical window from 6 minutes to 90 seconds. That makes client-side max/percentiles more sensitive to recent changes, but also causes results to fluctuate more rapidly.

## 6. Client-side percentiles vs. backend histograms

Two types of percentiles must be distinguished:

### Client-side percentiles

When configuring `publishPercentiles(0.5, 0.95, 0.99)`, Micrometer computes percentiles in-process and exports those values. These percentile statistics are affected by distribution window settings such as `expiry` and `bufferLength`.

The advantage is observing percentiles without requiring the backend to compute histograms. The limitation is that per-instance percentiles cannot be summed or averaged to produce accurate system-wide percentiles.

### Backend histograms

When configuring `publishPercentileHistogram()`, the registry exports buckets so the backend can aggregate distributions across multiple instances and then calculate percentiles. With Prometheus classic histograms, buckets are cumulative counters and queries typically use `rate(...[5m])` together with `histogram_quantile(...)`.

Example:

```java
Timer requestTimer = Timer.builder("http.server.requests")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(100),
        Duration.ofMillis(300),
        Duration.ofMillis(500)
    )
    .register(registry);
```

Histogram bucket configurations can be queried by the backend over an independent window, such as 5 minutes. This PromQL query window does not automatically equal `expiry × bufferLength`.

## 7. Backend query window is also a separate parameter

When using Prometheus, the query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

involves three time factors to understand:

1. Prometheus scrape interval determines how often samples are fetched from the endpoint.
2. `[5m]` in PromQL defines the data window `rate` uses to estimate bucket increase rates.
3. Micrometer `expiry` and `bufferLength` control client-side windowed statistics, such as max or client-side percentiles.

The `[5m]` window neither configures the scrape interval nor changes Micrometer's expiry. It is solely the time range examined by the Prometheus query.

If the scrape interval is 15 seconds, a 5-minute window normally contains around 20 scrape samples per series if no scrapes fail. Changing the PromQL window to 1 minute makes the query react faster to recent fluctuations, but has fewer samples and may be less stable at low traffic.

## 8. An example combining the parameters

Suppose the order service has the configuration:

| Parameter | Value |
|---|---:|
| Push registry step | 30 seconds |
| Prometheus scrape interval | 15 seconds |
| Micrometer distribution expiry | 2 minutes |
| Micrometer buffer length | 3 |
| PromQL window for p95 | 5 minutes |

These values illustrate distinct mechanisms; in real deployments, push registry and Prometheus pull are usually two separate export options. The table compares the concepts rather than implying the same registry must use both step push and scrape simultaneously.

If using a push registry:

- The registry accumulates data on a 30-second step.
- The backend receives publishes at the registry's cadence.
- The client-side distribution window is still governed by expiry and buffer length.

If using Prometheus pull:

- Prometheus scrapes the endpoint every 15 seconds.
- There is no 30-second push interval from the Prometheus registry.
- Micrometer can still compute client-side percentiles using the distribution window.
- If using histogram buckets, Prometheus can calculate p95 from rate over the 5-minute query window.

Do not enable both export paths simultaneously just to "synchronize intervals." Choose the registry and backend based on the system's collection model, then configure each time interval according to its own responsibility.

## 9. Impact of mismatched time intervals

| Configuration | Potential consequence | How to review |
|---|---|---|
| Push step too long | Backend receives data slowly; traffic spikes are merged into long intervals | Shorten step if lower data latency is needed and backend can handle it |
| Push step too short | Increases publish count and network overhead | Increase step or reduce exported meters if cost is high |
| Scrape interval too long | May miss brief fluctuations between scrapes | Shorten interval for metric groups requiring high resolution |
| Scrape interval too short | Increases endpoint load, Prometheus load, and stored samples | Choose interval based on observability needs and storage budget |
| Distribution window too long | Client-side max/percentiles change slowly, reflecting more historical data | Reduce expiry or buffer length if higher responsiveness is needed |
| Distribution window too short | Statistics swing widely during low traffic | Increase window to capture more observations |
| PromQL range too short | Rates and percentiles become noisy or miss data when scrapes are sparse | Use a window containing enough samples for the traffic and scrape interval |
| PromQL range too long | Recent spikes are smoothed out by long history | Use shorter windows for fast alerts, longer windows for trends |

No single set of values fits every application. High-traffic HTTP requests, batch jobs running for hours, and low-event background workers have vastly different data characteristics.

## 10. Choosing intervals by goal

### Request latency dashboards

- Use Timer to record durations.
- Enable histograms if aggregated p95/p99 across instances is needed.
- Choose a scrape interval appropriate for dashboard resolution.
- Choose a PromQL range with sufficient samples, such as 5 minutes.
- Use SLO buckets at key thresholds such as 300 ms or 1 second.

### Tracking state or client-side max

- Use Gauge/TimeGauge for current state.
- If using client-side max or percentiles, review expiry and buffer length.
- Do not confuse Micrometer's max window with backend retention.
- Choose a scrape interval short enough to observe fluctuating state.

### Push-based registries

- Choose step based on desired latency for backend data arrival.
- Check the default step of the specific registry.
- Consider publish load and how the backend interprets step values.
- Review expiry/buffer length separately if meters have windowed distribution statistics.

## 11. Checking configurations in the application

The three configuration groups can be inspected in different places:

1. **Push step:** check the specific registry configuration or the Spring Boot property supported by that registry.
2. **Scrape interval:** check the Prometheus configuration file or corresponding pull collector configuration.
3. **Distribution window:** check `management.metrics.distribution.expiry`, `management.metrics.distribution.buffer-length`, or the meter's `DistributionStatisticConfig`.

For Prometheus, check the scrape configuration:

```yaml
scrape_configs:
  - job_name: order-service
    scrape_interval: 15s
```

For Spring Boot, check the distribution configuration:

```yaml
management:
  metrics:
    distribution:
      expiry: 2m
      buffer-length: 3
```

After startup, inspect the metrics endpoint to verify that meters and histograms are actually exported. If expected series are missing from the endpoint, check registry dependencies, Actuator configuration, meter names, and filters before tuning intervals.

## 12. Common misconceptions

- **Assuming publish step and scrape interval are the same:** one is managed by a push registry, the other by a pull backend.
- **Assuming expiry controls when metrics are sent:** expiry controls the distribution statistics window inside the application.
- **Assuming PromQL range changes Micrometer configuration:** the range vector only changes which data the query examines.
- **Assuming more frequent scraping makes histograms infinitely accurate:** scraping only samples already-exported series; percentile accuracy also depends on buckets and observed data.
- **Assuming every registry has a step:** only registries or meters with a step model use that parameter accordingly.
- **Assuming histogram buckets and client-side percentiles share the same window:** backend histograms are queried using the backend's range; client-side percentiles use Micrometer's statistical window.
- **Assuming backend retention equals distribution window:** backend retention stores time series much longer depending on storage policy, independently of the in-process window.

## 13. Time configuration checklist

- [ ] Identified whether the registry uses a push or pull model.
- [ ] If push, identified the step/publish interval of the specific registry.
- [ ] If pull, identified the collector's scrape interval and scrape timeout.
- [ ] Identified whether meters export client-side percentiles, histograms, or both.
- [ ] Checked expiry and buffer length for windowed distribution statistics.
- [ ] Distinguished Micrometer's distribution window from PromQL range vectors.
- [ ] Selected a PromQL range suited to the scrape interval and traffic volume.
- [ ] Verified actual series names, buckets, and units after export.
- [ ] Evaluated publish load, scrape load, cardinality, and storage capacity.
- [ ] Documented the rationale for each interval choice to aid operations.

Publish interval, scrape interval, and distribution window all involve time yet govern different parts of the metrics pipeline. Step determines the publishing cadence of a push registry; scrape interval determines the cadence at which the backend reads the endpoint; expiry and buffer length determine Micrometer's distribution statistics window. When computing percentiles in the backend, a query window like PromQL `[5m]` is yet another separate parameter. Keeping these boundaries clear ensures dashboards, percentiles, and alerts accurately reflect the collected data.

## References

- [Micrometer Distribution Statistics](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html) — configuring histograms, percentiles, expiry, and buffer length for distribution statistics.
- [Micrometer StepMeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/step/StepMeterRegistry.html) — model for registries exporting metrics by step.
- [Micrometer StepRegistryConfig API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/step/StepRegistryConfig.html) — configuring registry step intervals.
- [Prometheus Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — configuring `scrape_interval` and `scrape_timeout`.
- [Prometheus Histograms](https://prometheus.io/docs/practices/histograms/) — querying histograms and percentiles with PromQL.
