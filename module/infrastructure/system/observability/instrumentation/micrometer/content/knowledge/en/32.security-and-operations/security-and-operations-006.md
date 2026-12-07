# Monitoring Publish Failures and Exportability Under Application Load

Metrics are only useful when data reaches the receiving system reliably and on time. An application can record counters, timers, and gauges completely normally in memory while still losing observability if publishing fails due to authentication errors, timeouts, ingest limits, network congestion, or overload. Operating Micrometer therefore requires monitoring both business metrics and the metrics export path itself.

The export path is a separate pipeline: meters are updated inside the application, the registry aggregates and transforms the data, transport sends batches, the backend receives and stores data, and finally dashboards or alerts query it. Each stage has distinct failure modes and diagnostic signals. Do not assume every registry provides the same built-in set of internal meters for publish successes/failures; combine registry logs, backend metrics, endpoint checks, and independent exporter telemetry when needed.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, this topic helps detect early when metrics are delayed, dropped, or failing to reach the backend under high load, while ensuring failures in the monitoring system do not disrupt business processing.

## 1. View the Export Path as a Pipeline

```mermaid
flowchart LR
    A[Business instrumentation] --> B[MeterRegistry]
    B --> C[Filter and naming]
    C --> D[Step aggregation / batch]
    D --> E[HTTP / agent / scrape endpoint]
    E --> F[Metrics backend]
    F --> G[Dashboard and alert]
    D -. diagnostics .-> H[Independent export monitor]
    E -. transport errors .-> H
```

Key stages:

1. **Record:** code updates meters in `MeterRegistry`.
2. **Filter and normalize:** the registry applies `MeterFilter`, common tags, naming conventions, and meter limits.
3. **Aggregate:** step-based registries aggregate data over intervals; other registries expose data for backend pulls.
4. **Transport:** data is sent over HTTP, an agent, or another receiving mechanism.
5. **Ingest:** the backend authenticates, validates payloads, enforces limits, and stores data.
6. **Query:** dashboards and alerts read ingested data.

A meter appearing in `/actuator/metrics` only proves the meter is managed by the application. It does not prove Datadog, InfluxDB, or another backend received the batch. Verify all the way to the destination.

## 2. Distinguish Meter Recording Errors, Publish Errors, and Ingest Errors

Three failure categories can produce the same symptom—missing dashboard data—but require different handling:

| Category | Examples | Signals to check |
| --- | --- | --- |
| Record/registration | Meter filtered out, invalid name or tag, registration conflict | Application logs, meter count, tag schema, registry configuration |
| Publish/transport | DNS, TLS, connect timeout, read timeout, HTTP 5xx | Exporter logs, request status, publish latency, retries |
| Backend ingest | Wrong API key, rejected payload, quota, rate limit, wrong bucket/database | Backend responses, audit/ingest logs, backend usage and quotas |

If a meter is not created, check instrumentation and filters. If the meter exists in the registry but is missing from the backend, check publish and ingest. If the backend receives data but the dashboard does not show it, check exported names, tags, time range, retention, and queries.

## 3. Push and Pull Have Different Monitoring Approaches

With push registries such as Datadog or InfluxDB, the application actively sends batches on a schedule. Monitor publish status, transport errors, send duration, retry counts, and last success timestamp.

With Prometheus pull, the application mainly exposes a scrape endpoint. Prometheus actively fetches data; the `up` metric on Prometheus indicates whether scraping the target succeeded. When scraping fails, inspect `scrape_duration_seconds`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, and target logs. The application cannot know on its own that a scrape failed without a signal from Prometheus or a proxy layer.

| Question | Push registry | Prometheus pull |
| --- | --- | --- |
| Who initiates data transfer? | Application/registry | Prometheus scraper |
| Primary error signals | Publish logs, transport status, backend ingest response | `up`, scrape duration, scrape errors, and target logs |
| How to detect stale data | Last successful publish timestamp and ingest lag | Last scrape timestamp and `up` |
| Common causes | Credentials, quota, network, oversized batch | Unreachable endpoint, timeout, sample limit, scrape config |

Do not apply a push registry's `publish failure` alert to Prometheus pull. For pull, monitor scrapes from the Prometheus side and endpoint availability from the application side.

## 4. Signals to Observe on the Export Path

If the registry or transport does not expose the necessary meters out of the box, add a dedicated monitor or extract counts from logs/the backend. The names below are a suggested schema for exporter operational telemetry, not a guarantee that every Micrometer registry creates them automatically.

| Signal | Meaning | Alert when |
| --- | --- | --- |
| `telemetry.export.publish.success` | Number of batches sent successfully | Not increasing over multiple expected intervals |
| `telemetry.export.publish.failures` | Number of failed batch sends | Increasing continuously or failure rate exceeds threshold |
| `telemetry.export.publish.duration` | Duration of a publish attempt | p95/p99 approaches timeout or exceeds step |
| `telemetry.export.batch.size` | Number of meters/samples in a batch | Grows abnormally or exceeds backend limits |
| `telemetry.export.payload.bytes` | Payload size | Approaches request limit or grows rapidly |
| `telemetry.export.queue.depth` | Number of batches waiting to be sent | Grows continuously and does not drain after backend recovery |
| `telemetry.export.dropped` | Number of dropped batches/samples | Non-zero above acceptable tolerance |
| `telemetry.export.last.success.timestamp` | Timestamp of last successful publish | Data age exceeds freshness threshold |
| `telemetry.export.retry` | Number of publish retries | Retries increase continuously or cause backlog |

Select a minimal set of signals suited to the actual registry. If an adapter does not expose queue depth or batch size, do not infer them from meter counts; obtain them from transport, logs, or a custom exporter with access to batches.

## 5. Monitor Publish Errors Using Independent Telemetry

An important concern is not recording export errors solely into the very registry that is failing. If the Datadog registry cannot send data, an `export.failures` counter inside that same registry may never reach the backend either. That creates an unreliable self-monitoring loop.

For exporters controlled by the application, you can use a separate diagnostic registry, structured logs, or an independent health state. The example below illustrates a monitor for an application-owned publisher:

```java
import java.time.Clock;
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class ExportAttemptMonitor {
    private final MeterRegistry diagnosticRegistry;
    private final Clock wallClock;
    private final Counter successes;
    private final Counter failures;
    private final AtomicLong lastSuccessEpochSeconds = new AtomicLong();

    public ExportAttemptMonitor(MeterRegistry diagnosticRegistry, Clock wallClock) {
        this.diagnosticRegistry = diagnosticRegistry;
        this.wallClock = wallClock;
        this.successes = diagnosticRegistry.counter("telemetry.export.publish.success");
        this.failures = diagnosticRegistry.counter("telemetry.export.publish.failures");
        diagnosticRegistry.gauge(
                "telemetry.export.last.success.timestamp",
                lastSuccessEpochSeconds,
                AtomicLong::doubleValue);
    }

    public void publish(Runnable sendBatch) {
        Timer.Sample sample = Timer.start(diagnosticRegistry);
        String outcome = "success";
        try {
            sendBatch.run();
            successes.increment();
            lastSuccessEpochSeconds.set(wallClock.instant().getEpochSecond());
        } catch (RuntimeException ex) {
            outcome = classify(ex);
            failures.increment();
            throw ex;
        } finally {
            sample.stop(diagnosticRegistry.timer(
                    "telemetry.export.publish.duration", "outcome", outcome));
        }
    }

    private String classify(RuntimeException error) {
        // Map exceptions/HTTP responses into a bounded vocabulary.
        return "transport_error";
    }
}
```

This example applies only when the application actually owns the `sendBatch` invocation. For push registries auto-configured by Spring Boot/Micrometer and managed by an internal scheduler, do not call `publish()` manually or wrap the registry in a fake `Runnable`. Use logging and adapter/HTTP client observability, or an integration point supported by the adapter.

`diagnosticRegistry` must be read through an independent channel such as JMX, logs/health endpoints, or a separate scrape endpoint. If you place it into the same failing composite registry, you depend on the very export path you are trying to monitor. When using `SimpleMeterRegistry`, metrics live only in memory and are lost when the process stops; choose a readout mechanism suited to the operating environment.

The gauge timestamp initialized to `0` means the process has not yet recorded any successful publish. Alerts must handle this sentinel separately rather than interpreting it as a valid success timestamp.

## 6. Classify Errors to Choose the Right Action

Not all export errors should be retried the same way:

| Error | Examples | Operational action |
| --- | --- | --- |
| Authentication/authorization | HTTP 401/403, expired or under-privileged API key/token | Fix secret/permissions; do not repeatedly retry with bad credentials |
| Invalid request | HTTP 400, schema mismatch, invalid meter name/tag | Fix configuration or data; retrying the same batch usually does not help |
| Rate limit | HTTP 429 or ingest quota | Honor `Retry-After` if present, reduce rate/batch size, use backoff |
| Backend transient | HTTP 5xx, backend unavailable | Bounded retries with backoff; monitor backlog |
| Network | DNS, TLS handshake, connect/read timeout | Check DNS, certificates, routes, firewall, and timeouts |
| Local saturation | High CPU, long GC, full queue, exhausted thread pool | Reduce exporter load, bound queues, lower cardinality, or scale resources |
| Shutdown | Process stopping with unsent batches remaining | Allow bounded shutdown time and verify adapter close behavior |

Do not retry indefinitely on permanent configuration errors. A wrong API key can generate thousands of failing requests, increasing network load and log noise with zero chance of self-recovery.

## 7. Retries, Backoff, and Avoiding Application Congestion

When the backend is temporarily unavailable, retries can help data arrive once the system recovers. However, retrying too aggressively adds pressure right when the backend is overloaded.

A safe policy typically includes:

- Bounded retry count or total retry duration.
- Exponential backoff so wait intervals grow progressively.
- Jitter so multiple instances do not retry simultaneously.
- Honoring backend retry guidance such as `Retry-After` if supported by the adapter.
- Distinguishing transient errors from invalid configuration or invalid payloads.
- Bounding queued batches and defining an explicit queue-full policy.

Illustrative backoff schedule: 1 second, 2 seconds, 4 seconds, 8 seconds plus jitter, with a maximum cap. Actual numbers must reflect backend SLAs and the step interval. Do not add application-layer retries if the registry/HTTP client already retries; stacked retry layers can multiply requests and prolong recovery.

For metrics, data is generally telemetry rather than business transactions. Dropping some data when queues fill up can be acceptable to protect the main request path, provided drops are measured and alerted. If zero data loss is required, use a durable pipeline such as an agent/collector with persistent queuing rather than buffering unbounded batches in the application heap.

## 8. Bound Batches and Cardinality Under Rising Load

Meter counts and time-series counts directly impact payload size, serialization time, CPU, heap, and ingest cost. One meter with many tag combinations can generate huge numbers of series even when code declares only a single builder.

Controls to enforce:

1. Use `MeterFilter` to cap meter counts or drop unnecessary meters.
2. Never use user IDs, order IDs, request IDs, full URLs, or exception messages as tags.
3. Keep vocabularies for `outcome`, `method`, `region`, and `operation` bounded.
4. Check meter and series counts after enabling new instrumentation.
5. Tune `step` and batch size to backend limits, not just desired freshness.
6. Monitor payload bytes and serialize/publish duration as series counts grow.

If a registry holds hundreds of thousands of series, increasing batch size can reduce request count while making payloads larger, increasing temporary heap usage and timeout risk. Decreasing batch size reduces individual request size at the cost of higher network overhead and more publish calls. Load-test with near-production tag distributions to choose the right configuration.

## 9. Decouple Export Failures from Business Health

An unavailable metrics backend does not necessarily mean the business application cannot serve users. If an exporter runs synchronously on request threads, export timeouts can increase latency or fail requests. If the exporter runs asynchronously, the application can continue serving while monitoring data is delayed or dropped.

Operational design should:

- Avoid performing network publishes on the business request path unless the adapter is explicitly designed for it.
- Use finite connect/read timeouts and bounded queues.
- Track exporter health separately from application liveness.
- Include the exporter in readiness only if business requirements strictly prohibit operating without the metrics backend.
- Prevent telemetry errors from causing application restart loops while the business service is healthy.
- Rate-limit or sample export error logging to prevent log storms.

If a custom `HealthIndicator` is needed, its status should reflect the last successful publish timestamp or recent transport state. Do not report UP merely because the registry bean exists; bean existence does not mean the backend is receiving data. Likewise, do not mark DOWN after a single transient error if the registry retries and the backend experiences brief blips; use a duration threshold or consecutive failure count.

## 10. Monitoring Prometheus Scrapes and Stale Data

For Prometheus, inspect targets using these queries:

```promql
up{job="order-service"}
```

A value of `0` indicates the last scrape failed; a missing series may indicate the target has not been discovered or the job config is wrong.

```promql
scrape_duration_seconds{job="order-service"}
```

Track scrape duration to detect slow endpoints or growing sample counts making scrapes heavy.

```promql
scrape_samples_scraped{job="order-service"}
```

Track scraped sample counts to spot sudden cardinality spikes. Compare against `scrape_samples_post_metric_relabeling` to see how many samples remain after metric relabeling.

If `up=1` yet a business metric is not updating, the endpoint is working but the instrumentation may not be invoked, the meter may be filtered, or the series is no longer emitted. If metrics vanish after scrape errors, check `sample_limit`, scrape timeout, and Prometheus logs.

## 11. Alerting for Push Registries

For push registries, alerts can be built from an independent monitor or adapter-provided exporter metrics. PromQL examples assuming diagnostic metrics are exposed via an independent channel:

**Publish failure ratio:**

```promql
sum(rate(telemetry_export_publish_failures_total[5m]))
/
clamp_min(
  sum(rate(telemetry_export_publish_success_total[5m]))
  + sum(rate(telemetry_export_publish_failures_total[5m])),
  1
)
```

**Time since last successful publish:**

```promql
time() - telemetry_export_last_success_timestamp_seconds
```

**p95 publish duration:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(telemetry_export_publish_duration_seconds_bucket[5m])
  )
)
```

Metric names and suffixes depend on the registry's naming convention. Verify actual exposition before deploying rules. The Java example stores the timestamp in epoch seconds so it can be compared directly against Prometheus `time()`.

Alerts should rely on freshness age and consecutive failures rather than a single counter increment. For instance, alert when no successful publish has occurred for several consecutive steps or when data age exceeds the allowed threshold. If the independent monitor also goes silent, fall back to alerts from logs, process health, or the operating platform.

## 12. Shutdown and Unsent Batches

When an application stops, a push registry may have an active scheduler and unpublished batches. The Spring container normally closes beans according to lifecycle order, but you should not assume every adapter guarantees flushing all data in every shutdown scenario.

Check the documentation for your adapter and version to confirm whether `close()` stops the scheduler, whether a final publish occurs, and what timeout bounds that publish. Application graceful shutdown must allow enough time for cleanup tasks, while remaining bounded so the process cannot hang indefinitely.

Shutdown checklist:

- Stop accepting new work before closing the registry.
- Let in-flight requests and jobs finish within the graceful shutdown limit.
- Let Spring manage closing the registry according to bean lifecycle; avoid creating multiple unclosed registries manually.
- If the adapter supports a final publish, confirm it finishes before process exit.
- Log if the final batch fails or times out.
- Verify final data at the backend in integration tests.

Do not call `publish()` manually on a registry that already has a scheduler unless the adapter exposes that API for application use. Concurrent calls can produce duplicate batches or race on internal state.

## 13. Protect Credentials and Telemetry Data

The export path commonly carries API keys, tokens, or service identities. Protect both credentials and payload contents:

- Fetch API keys/tokens from a secret manager or environment, never committing them to YAML.
- Use credentials with only the required metrics ingest/write permissions.
- Use TLS and verify certificates when sending over the network.
- Do not log `Authorization` headers, tokens, query strings containing secrets, or payloads with sensitive data.
- Do not put emails, user IDs, session IDs, personal IPs, or free-form data into metric tags.
- Restrict export endpoints via network policies/firewalls and configure the correct site/region.
- Rotate secrets and test credential update procedures.

Metric tags can be retained long-term, indexed, and shared across teams. Cardinality is therefore not the only concern; tag data must also comply with privacy policies and observability access controls.

## 14. Testing Export Errors and High Load

Unit tests should verify that the monitor records successes/failures, while integration tests should verify transport and the backend. Do not use one test type to replace all others.

| Scenario | What to verify |
| --- | --- |
| Backend returns 401/403 | Error is recognized; no infinite retries; credentials do not appear in logs |
| Backend returns 400 | Rejected batch is recorded; payload errors are traceable |
| Backend returns 429 | Backoff/`Retry-After` is honored; queue does not grow unboundedly |
| Backend returns 5xx | Bounded retries; exporter recovers after backend returns |
| DNS/TLS/connect timeout | Request finishes within timeout; business request threads do not hang |
| Extended backend outage | Queue stays within designed limit; drops are counted/alerted; heap does not grow unboundedly |
| Rapid cardinality growth | Meter count, payload, CPU, and heap are observed; filters behave as expected |
| Shutdown with pending batches | Graceful shutdown completes in bounded time; final publish follows adapter behavior |
| Backend recovery | Backlog drains, publishes succeed again, no unexpected duplicate data |

During load tests, gradually increase request rates and tag combinations. Monitor simultaneously:

- p95/p99 latency and error rates of business APIs.
- CPU, heap, GC pauses, and thread count.
- Meter/series counts and payload sizes.
- Publish duration, failures, retries, and queue depth if available.
- Backend ingest lag or freshness.

A key test is cutting off the backend while the application remains under load. The system should continue processing business work within designed limits, the exporter must clearly surface errors, queues must stay bounded, and once the backend recovers, data must either resume sending or be dropped according to policy.

## 15. Common Operational Issues

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Meter exists in Actuator but missing in backend | Publish/ingest failure | Check exporter logs, credentials, endpoint, and backend ingest |
| Publish succeeds but dashboard lacks metric | Wrong name, tag, time range, or query | Check raw series, naming convention, tag filters, and retention |
| Publish duration steadily increases | Slow backend, oversized payload, or network congestion | Check payload bytes, response time, GC, and network |
| Failures increase alongside 429 | Quota or ingest rate exceeded | Reduce rate, tune batch size, backoff, and inspect quota |
| Continuous 401/403 failures | Wrong/expired secret or missing permission | Fix credentials; do not retry indefinitely |
| Heap grows when backend is down | Unbounded queue or batches retained too long | Bound queue, drop policy, and backpressure |
| API latency rises with export errors | Export running on request path or resource contention | Decouple exporter from request threads, set finite timeouts |
| Data lost on restart | Unflushed batches or memory-only queue | Check close lifecycle; use a durable collector if needed |
| Export health alert silent when backend down | Monitor resides in the same failing registry | Use an independent diagnostic channel |
| Log volume spikes | Every retry/error logged at high severity | Rate-limit logs and emit aggregate metrics |

## 16. Operational Procedure

When deploying or investigating export errors, follow this sequence:

1. Identify push vs. pull model and the component responsible for transferring data.
2. Confirm meters are created in the registry before investigating the backend.
3. Inspect logs, endpoints, credentials, TLS, quotas, and ingest responses.
4. Track publish success/failure, duration, batch size, payload, and freshness via an independent channel.
5. Enforce retries, backoff, queue limits, and drop policies to protect the application.
6. Check cardinality and serialization/ingest cost under rising load.
7. Separate exporter health from business liveness/readiness as required operationally.
8. Verify graceful shutdown and final batch behavior for the specific adapter.
9. Run tests for backend unavailability, rate limits, timeouts, recovery, and load.
10. Configure alerts on consecutive errors, freshness, and backlog rather than single isolated events.

Monitoring export requires end-to-end visibility from meters inside the application to ingested data. For push registries, observe publish and transport; for Prometheus pull, observe scraping from the scraper side. Use independent diagnostic telemetry to detect failures in the export path itself, bound queues and retries to protect the application, and test backend outages and shutdowns to know which data can be recovered or lost.

## References

- [Micrometer: Meter Registry and Push Registries](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Micrometer Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Prometheus: Jobs and instances / up metric](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus: Instrumentation and metric naming](https://prometheus.io/docs/practices/naming/)
