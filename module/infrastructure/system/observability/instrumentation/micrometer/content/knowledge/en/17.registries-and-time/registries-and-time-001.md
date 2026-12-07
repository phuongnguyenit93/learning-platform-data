# Distinguishing Active Sampling Registries from Periodic Push Registries

Micrometer provides a unified instrumentation API, but how data leaves the application depends on the registry type and backend. With the **pull** model, the monitoring system actively calls an application endpoint to fetch measurements on a scrape interval. With the **push** model, the application or registry actively sends measurements to the backend on an export schedule, typically configured with a step interval.

The two models differ in connection direction, collection timing, failure handling, and the semantics of metrics over time. Understanding these differences helps you choose the right registry, set appropriate intervals, and avoid computing incorrect rates from interval-aggregated data.

## Two data collection flows

In both models, business code still records measurements via `Counter`, `Timer`, `Gauge`, or `DistributionSummary`. The difference lies in how the registry delivers data to the monitoring system.

```mermaid
flowchart TD
    subgraph Pull[Pull - monitoring system scrapes]
        A[Java application] --> B[Micrometer MeterRegistry]
        B --> C[Scrape endpoint]
        D[Prometheus or scraper] -->|Periodic HTTP GET| C
        D --> E[Time-series database]
    end
    subgraph Push[Push - application sends periodically]
        F[Java application] --> G[Micrometer Step/Push Registry]
        G --> H[Periodic publisher]
        H -->|Send metrics| I[Receiving backend]
        I --> J[Time-series database]
    end
```

### Pull: backend actively scrapes

The application exposes an endpoint containing metrics. Prometheus or a compatible scraper periodically sends HTTP requests to that endpoint, reads all measurements provided by the registry, and stores them as time series.

In this model:

- The application does not need to know the exact moment the scraper will call the endpoint.
- The backend controls the target list, scrape interval, and timeout.
- The registry provides the current values of meters when the endpoint is read.
- If a scrape fails, the backend typically records a failed scrape status or misses the sample at that point in time; the next scrape can retrieve new data.

Prometheus is a common example of the pull model. With Spring Boot Actuator and the Prometheus registry, the commonly used endpoint is `/actuator/prometheus`.

### Push: application actively sends metrics

With a push registry, the application holds connection configuration to the backend and a publisher sends metrics on a schedule. Many Micrometer push registries use a step mechanism: measurements are aggregated over an interval, then exported when that interval ends or according to the publisher schedule.

In this model:

- The application actively opens outbound connections to the data-receiving system.
- The export interval is usually determined by the registry configuration.
- The backend does not need to scrape each application instance directly.
- When sending fails, retry, buffering, sample dropping, or data recovery depends on the specific registry and backend.

Registries that send data to monitoring services such as Datadog or an OTLP receiver can operate in a push model. Check the documentation of the corresponding registry to see whether data is sent by step, by batch, or by another mechanism.

Not every `MeterRegistry` belongs to one of these two models. `SimpleMeterRegistry` only keeps measurements in process memory, neither exposing a scrape endpoint nor automatically sending data to a backend. It is useful for unit tests or standalone examples. `CompositeMeterRegistry` also does not decide pull or push by itself; it forwards meters to child registries, and each child registry retains its own export mechanism.

## Distinguishing recording time from collection time

Instrumentation records events when business operations occur. Scraping or pushing only determines when measurements are transferred to the monitoring system.

For example, a request completes at second 7:

| Time | Event |
|---:|---|
| 0s | An observation interval starts |
| 7s | Request completes; `Timer` records count and duration |
| 15s | Pull scraper samples the endpoint |
| 30s | Push publisher finishes the 0–30s step and sends that step's data |
| 45s | Next scrape if the pull interval is 30 seconds starting from second 15 |

In the example, the event is recorded at second 7, but the data reaches the backend only when a matching collection occurs. With pull, sampling time depends on the scraper schedule. With step-based push, the publisher usually sends aggregated measurements when the step ends. The time the backend receives and stores data can be even later due to network and ingestion processing.

Do not use the time the backend receives data to infer the exact moment a business event occurred. Metrics are aggregated data according to the semantics of the meter and registry; when investigating a specific event, logs or traces with timestamps and correlation IDs are more appropriate.

## Counters in pull and push models

With a pull registry like Prometheus, counters are typically exported as cumulative values that increase over the process lifetime. The backend stores points over time and can calculate the rate or increase over a window:

```promql
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

The query above illustrates calculating requests per second from the Timer count series over a 5-minute window. The actual metric name depends on the meter name, unit, and normalization rules of the Prometheus registry.

With a step-based push registry, some implementations export data already aggregated per step. A counter may be represented as the increment within the step or a normalized rate, depending on the registry and backend. Never assume all push registries export the same data format.

Before writing queries or dashboards, determine what the backend is receiving:

- Cumulative counter value since process startup.
- Counter delta within a step.
- Rate already calculated by the registry per unit of time.

If the data is already a delta or rate, applying `rate()` as you would for a cumulative counter can produce incorrect results. Exact semantics must be obtained from the exporter documentation and verified against actual metrics.

## Timers and duration distributions

`Timer` records execution count and total time, along with histograms or percentiles if configured. With a Prometheus-formatted pull registry, count and sum are typically cumulative series. Prometheus can use `rate()` to compute throughput and average duration over a window.

```promql
sum by (service) (
  rate(http_server_requests_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_server_requests_seconds_count[5m])
)
```

With a step-based push registry, data may be aggregated and sent by interval. Some backends receive count, sum, or percentiles per step; the calculation of mean or percentiles must match the type of value exported. Do not average per-instance averages if you need a service-wide average; use total time and total count when the backend provides those two quantities.

Client-side percentiles are computed independently in each process. You cannot average per-instance p95 values to produce a cluster-wide p95. If you need aggregatable percentiles, export compatible histogram buckets and let the backend aggregate them according to the format supported by the registry.

## Gauges and the limits of periodic sampling

A gauge reflects state at read time, such as queue length, open connections, or memory in use. Both periodic pull and push can miss a brief fluctuation that happens between two collections.

For example, a queue spikes from 0 to 100 and drops back to 0 within 3 seconds, while the scraper samples every 15 seconds. If no scrape falls within the period when the queue is high, the backend may only see 0. With step-based push, if the registry only exports the gauge value at the moment the publisher reads it, the brief spike may also not appear.

If you need to know every time an event occurs, use an appropriate counter or timer instead of relying on a gauge. If you need to observe the number of tasks still running between scrapes, you can use `LongTaskTimer` and choose an appropriate sampling interval; however, a task that starts and finishes between two scrapes may still not be observed in the active state.

## Configuring pull with Spring Boot and Prometheus

A Spring Boot application typically needs Actuator and the Prometheus registry:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Example `application.properties` to expose the Prometheus endpoint:

```properties
management.endpoints.web.exposure.include=health,prometheus
```

After the application starts, the scraper accesses the endpoint:

```text
GET /actuator/prometheus
```

On the Prometheus side, configure the targets and scrape interval, for example:

```yaml
scrape_configs:
  - job_name: checkout-service
    scrape_interval: 15s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
```

`scrape_interval` belongs to the Prometheus configuration, not the `MeterRegistry` configuration. `metrics_path` must match the application's actual management base path and endpoint. In production environments, protect the endpoint using an internal network, authentication, or appropriate access policies; do not expose metrics publicly just for scrape convenience.

## Configuring a step-based push registry

With a push registry, dependencies and configuration depend on the backend. Spring Boot usually auto-configures the registry when the corresponding implementation is on the classpath and export configuration is enabled. Properties such as endpoint, API key, step, and timeout have names specific to each backend and Spring Boot/Micrometer version.

Illustrative configuration example for a push registry with a 30-second step:

```yaml
management:
  metrics:
    export:
      example-backend:
        enabled: true
        step: 30s
        # endpoint and authentication credentials use registry-specific properties
```

`example-backend` is a placeholder, not a property name to use literally. Replace it with the actual configuration prefix of the chosen registry and look up the corresponding configuration metadata. Do not write API keys directly into committed configuration files; retrieve them from environment variables or a secret store.

If creating a standalone registry in Java, manage the lifecycle of the publisher and scheduler properly. When the application shuts down, give the registry time to finish sending the final data if the implementation supports shutdown/close; do not assume every registry automatically flushes all unsent measurements.

## Choosing a scrape or step interval

The collection interval affects display latency, chart resolution, data volume, and system overhead.

| Interval | Advantages | Trade-offs |
|---|---|---|
| Short, e.g. 5 seconds | Detects fluctuations faster | Increases scrape or push frequency, network load, and sample volume |
| Medium, e.g. 15–30 seconds | Balances latency and cost for many systems | May miss fluctuations shorter than the interval |
| Long, e.g. 1–5 minutes | Reduces send frequency and sample volume | Dashboards and alerts react slowly; fluctuation details are smoothed out |

When choosing an interval, consider:

1. How quickly operations teams need to detect incidents.
2. The number of instances and metrics/tags each collection must process.
3. Whether the backend needs step-based data or finer-grained samples.
4. Data retention duration and ingestion cost.
5. Query windows and alert evaluation intervals.

The scrape interval and registry step do not necessarily have to be equal. With pull, the backend controls the scrape interval. With push, the registry controls the step or sending schedule. If these two intervals are out of sync, delays or hard-to-correlate data windows can appear; understand how the backend timestamps and aggregates samples.

## What happens when collection fails?

### Pull failure

If the scraper cannot connect to the endpoint, the sample for that scrape is missing and the scrape status may report an error. The application can continue recording meters; the next scrape will fetch current values. With cumulative counters, the backend can usually still compute the increase across the interrupted period if samples exist before and after, though it cannot reconstruct the exact activity inside the gap.

### Push failure

If the publisher fails to send data, the outcome depends on the registry: it may retry, retain batches, drop the step's data, or report an error. Do not assume every push registry has a durable queue. Check logs, exporter health metrics, retry policy, timeouts, and shutdown behavior of the implementation.

With push, pay special attention to backpressure. If the backend is slow or unavailable for an extended period, unbounded retries or buffering can affect application memory and threads. The registry should have limits and sending policies appropriate to the criticality of the metrics.

## Choosing pull or push?

| Criterion | Pull | Push |
|---|---|---|
| Connection direction | Backend connects to the application | Application connects out to the backend |
| Who manages the interval? | Scraper/backend | Application's registry or publisher |
| Target discovery | Backend typically manages service discovery and target health | Application needs to know the destination endpoint and delivery status |
| Networking | Backend must be able to reach the application's endpoint | Application needs outbound access to the backend |
| On collection error | Missed scrape sample; next scrape can fetch new values | Retry/buffer/drop depending on implementation |
| Data semantics | Usually cumulative values scraped | May be step-based or batched data; depends on registry |
| Common scenarios | Prometheus scraping applications in a reachable network | Applications sending to centralized monitoring services or hard-to-scrape environments |

Neither model is universally better. Pull is convenient when the backend can discover and reach instances while controlling target health from the scraper side. Push is useful when applications only have outbound connectivity or the backend provides a periodic metric ingestion API. A system can use multiple registries for different backends, but you must account for cost, cardinality, and the fact that the same event may appear in multiple places.

## Testing the metric pipeline

Unit tests with `SimpleMeterRegistry` can confirm that business code calls `increment()` or `record(...)` at the right time. However, they do not test the scrape endpoint, step schedule, sending protocol, or backend ingestion.

For pull, integration tests should:

1. Start the application with the Prometheus registry.
2. Call business endpoints to generate metrics.
3. Read `/actuator/prometheus` and verify names, tags, units, counts, or buckets.
4. Verify that Prometheus successfully scrapes the target and queries see the corresponding series.

For push, integration tests should:

1. Use a test backend or a mock HTTP receiver following the exporter protocol.
2. Record several events into meters.
3. Wait for or trigger the publish cycle according to the registry's capabilities.
4. Verify that payload, timestamp, units, and tags are sent correctly.
5. Simulate temporary backend downtime to observe retries, timeouts, buffering, or drops.

Do not use short fixed `Thread.sleep(...)` durations to assert that the publisher has run; use controllable step configurations, latches, or request-recording receivers with explicit timeouts. Tests must close registries and executors when finished to prevent background tasks from continuing to run.

## Common mistakes

| Symptom | Common cause | How to handle |
|---|---|---|
| Pull endpoint has metrics but backend does not see them | Wrong target, unexposed endpoint, scrape error, or network block | Check target health, path, port, auth, and scrape logs |
| Push registry does not send immediately after `increment()` | Data is exported on a step or batch schedule | Check step, publisher schedule, and registry semantics |
| Incorrect counter rate | Applying `rate()` to data that is already delta/rate or misunderstanding metric type | Determine exporter temporality before writing queries |
| Gauge misses short spikes | Fluctuations occur between two samples | Shorten the interval if needed or use an appropriate event metric |
| Push data missing during backend outage | Registry lacks durable buffering or retries were exhausted | Check retry policy, queue, logs, and exporter health metrics |
| High dashboard latency | Long scrape/step interval or slow backend ingestion | Measure collection and ingestion times separately; tune interval accordingly |
| Data differs across backends | Different units, steps, filters, timestamps, or aggregation methods | Compare exposition, configuration, and metric semantics of each registry |

## Implementation checklist

- [ ] Identified whether the registry uses pull, push, or another mechanism.
- [ ] Know which component controls the interval: scraper or publisher.
- [ ] Identified whether metrics are exported as cumulative, delta, or rate.
- [ ] Distinguished business recording time from backend collection time.
- [ ] Pull endpoint is protected and accessible to the scraper.
- [ ] Push registry has appropriate endpoint, authentication, timeout, and step.
- [ ] Reviewed retry, buffering, backpressure, and shutdown behavior.
- [ ] Collection interval aligns with alert latency and ingestion cost.
- [ ] Tested the data path at the exporter/backend level, not only meter unit tests.
- [ ] Tags and histograms are controlled to avoid excessive cardinality.

Pull and push differ primarily in which side initiates the data transfer and how the collection interval is managed. Pull lets the backend scrape registry values at sampling time; push lets the application send data on the registry's schedule, usually via steps or batches. Before analyzing rates, averages, or percentiles, determine the exact data format sent by the exporter so your queries match backend semantics.
