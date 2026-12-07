# Exemplars and conditions for correlating measurements with traces

Metrics show how a system is performing in aggregate: request rate, error rate, p95 latency, or message counts. When a chart reveals an unusual spike, operators often need to find a specific request to understand the cause. **Exemplars** bridge these two levels of observability by attaching trace-reference metadata to a metric sample.

With Micrometer and Prometheus, an exemplar typically carries the trace_id and span_id of an operation recorded by tracing. Operators can select an exemplar on a metrics chart and open the corresponding trace in a tracing system such as Tempo, Jaeger, or Zipkin. Exemplars do not replace metrics or traces; they let you pivot from an aggregate signal to a concrete example.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, this correlation only works when the application has a trace context at the time the metric is recorded, the registry can obtain span information, data is exported in OpenMetrics, and Prometheus is configured to store exemplars. This lesson explains those conditions, how to configure Spring Boot, how to inspect exported data, and common reasons why metric–trace links fail to appear.

## 1. What is an exemplar?

An exemplar is metadata attached to a time series sample. It can contain its own label set, sample value, and timestamp; the common case stores trace ID and span ID to reference an external trace.

Example of an OpenMetrics line with an exemplar:

~~~text
# TYPE payment_requests_total counter
payment_requests_total 128.0 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 1.0 1713310767.908
~~~

The part before the # is the normal metric sample. The part after the # is the exemplar attached to that sample. Trace ID and span ID allow visualization tools to look up the corresponding trace in the tracing backend.

An exemplar is a reference to other data, not the full span or trace itself. The trace still has to be recorded and stored by the tracing system. If an exemplar carries a trace ID whose trace was not exported, expired past retention, or cannot be accessed due to permissions, opening the trace will find no data.

## 2. Exemplars are not metric tags

Distinguish between time series labels and exemplar labels:

| Characteristic | Metric tag/label | Exemplar metadata |
|---|---|---|
| Purpose | Categorize and query time series | Reference a specific sample to a trace or external data |
| Examples | service, method, status | trace_id, span_id |
| Creates new series? | Each label combination creates a separate time series | Does not create new dimensions/time series |
| Volume | Must be tightly bounded to control cardinality | Stored for selected samples only |
| Usage | PromQL filtering, grouping, and aggregation | Pivoting from a metric to a specific trace |

Do not put trace_id or span_id into tags of Counter, Timer, or DistributionSummary meters. Each request usually has its own ID; turning that ID into a label makes time series counts grow with every request and creates very high cardinality.

Exemplars solve this correlation need via metadata attached to metric samples. They keep metric labels stable while still letting you pick selected samples with trace context for deep investigation.

## 3. Correlation flow from metric to trace

A typical flow with Spring Boot, Micrometer Tracing, and Prometheus:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Micrometer Tracing creates span"]
    B --> C["Application code records Counter / Timer"]
    C --> D["PrometheusMeterRegistry"]
    B --> E["Tracing exporter"]
    E --> F["Tempo / Jaeger / Zipkin"]
    D --> G["/actuator/prometheus"]
    G -->|"OpenMetrics scrape"| H["Prometheus"]
    H --> I["Metrics dashboard"]
    I -->|"Select exemplar"| F
~~~

Key steps:

1. A request enters the application and tracing instrumentation creates a trace/span context.
2. While the span is active, application code records a Counter or Timer.
3. The Prometheus registry retrieves the current trace context to attach an exemplar to supported metric samples.
4. The metrics endpoint exports data in OpenMetrics format.
5. Prometheus scrapes the endpoint and stores exemplars if exemplar storage is enabled.
6. Grafana or an equivalent tool displays exemplar markers and uses the trace ID to open the trace in the tracing backend.

Metrics and traces travel along two separate export pipelines. Prometheus stores metrics and exemplars; the tracing backend stores traces. Both must share the same trace ID to link together.

## 4. Application-side conditions

For Micrometer/Prometheus to produce exemplars with trace context, the following conditions must be met.

### Compatible tracing implementation and bridge

The application needs Micrometer Tracing together with a tracer implementation such as OpenTelemetry or Brave. Spring Boot Actuator provides auto-configuration for Micrometer Tracing. When Micrometer Tracing is configured, Spring Boot can automatically supply a SpanContext to the Prometheus registry.

When using the new Prometheus registry (micrometer-registry-prometheus), the context provider component is io.prometheus.metrics.tracer.common.SpanContext. With the legacy registry based on Prometheus simpleclient (micrometer-registry-prometheus-simpleclient), the corresponding API is SpanContextSupplier.

Do not mix configuration examples between the new and legacy registries. Inspect actual dependencies to see which client type the application uses. With Spring Boot and auto-configured Micrometer Tracing, you usually do not need to write SpanContext or SpanContextSupplier manually.

### Active span at the time the metric is recorded

Exemplars require a trace/span context when the meter records a sample. For example, a Timer recorded during an HTTP request with an active span can attach an exemplar. If a metric is updated by a background job without trace context, the registry has no trace ID to attach.

With asynchronous processing, context must be propagated across executors, threads, or message boundaries via the tracing implementation's context propagation mechanism. If work runs on another thread without carrying the span context, exemplars may not appear even though the initial request was traced.

### Trace must be sampled and exported

Spring Boot by default only includes sampled traces in exemplars. If a request is not selected by the sampler, the metric is still recorded normally, just without a corresponding exemplar.

Sampling probability configuration is a cost and tracing coverage decision. In development environments, you can increase sampling for easier testing. In production, select a sampling probability or policy based on load, storage budget, and investigation requirements. Do not enable 100% sampling by default for high-traffic systems without assessing cost.

Spring Boot has the management.tracing.exemplars.include property to control which traces are included in exemplars. With Prometheus, the all mode is not supported; follow the constraints of the exporter and tracing integration in use.

### Metric type must support exemplars

Prometheus/OpenMetrics supports exemplars on certain metric types such as Counter and Histogram. Therefore, exemplars are typically useful with Counters and distribution observations of Timers or DistributionSummaries when histograms are exported.

Do not assume every Gauge or every series type supports exemplars. Verify the metric type, registry, and actual endpoint exposition. For Timers, if you want histogram buckets for latency analysis and exemplars attached to distribution observations, configure histograms appropriately.

## 5. Spring Boot configuration

A Spring Boot application typically needs the following dependency groups:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    // Add the appropriate Micrometer Tracing bridge:
    // OpenTelemetry or Brave.
    // Add the corresponding exporter to send traces to the tracing backend.
}
~~~

Exact dependency names and tracing starters depend on the Spring Boot version and chosen tracer. Use Spring Boot dependency management/BOM to keep versions compatible. Spring Boot currently supports options such as OpenTelemetry with OTLP and Brave with Zipkin.

Example application.yml for the Prometheus endpoint and sampling:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus

  tracing:
    sampling:
      probability: 0.1
~~~

probability is an example sampling setting; pick a value matching operational requirements. When testing locally, you can raise the probability to generate sample traces more easily. In production, sampling must be balanced against load and trace retention policies.

For traces to be openable from exemplars, the application must also configure an exporter sending spans to the tracing backend. How endpoints and credentials are configured depends on the tracer/exporter and Spring Boot version. Merely creating a trace ID in the application is not enough if the trace is not sent to and stored in the backend.

## 6. Prometheus requires OpenMetrics and exemplar storage

Exemplars are only exported in OpenMetrics format; they do not appear in standard Prometheus text format. Therefore, when inspecting the endpoint, request OpenMetrics:

~~~bash
curl --silent \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://localhost:8080/actuator/prometheus
~~~

The /actuator/prometheus endpoint must be exposed and reachable from the test machine. If the application uses a dedicated management port or custom base path, adjust the URL to match your configuration.

Prometheus must also enable exemplar storage. In Prometheus versions supporting this feature, you can enable the feature flag:

~~~bash
prometheus --enable-feature=exemplar-storage
~~~

Exemplar storage has a bounded capacity implemented as a ring buffer; it is not a trace store and does not replace tracing backend retention. Prometheus's max_exemplars parameter controls the exemplar buffer capacity. When the buffer fills, older exemplars can be evicted from storage.

Scrape configuration still points to the regular metrics endpoint:

~~~yaml
scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-service:8080
~~~

Prometheus needs to negotiate or be configured to accept OpenMetrics. When the endpoint only returns Prometheus text format, exemplars will not appear even if the application has trace context.

## 7. Example recording a Timer inside a span

Suppose an HTTP request already has a span created by Micrometer Tracing. The service records processing duration with a Timer:

~~~java
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class CheckoutMetrics {
    private final Timer checkoutTimer;

    public CheckoutMetrics(MeterRegistry registry) {
        this.checkoutTimer = Timer.builder("checkout.process")
                .description("Time spent processing checkout")
                .publishPercentileHistogram()
                .register(registry);
    }

    public <T> T record(Supplier<T> operation) {
        return checkoutTimer.record(operation);
    }
}
~~~

The code above does not pass trace ID into tags and does not manually construct exemplars. When a span managed by the tracing implementation is active while the Timer records, the Prometheus registry can retrieve the configured SpanContext and attach an exemplar to supported samples.

If operation is handed off to another thread or executor, ensure the tracing context is propagated. If context is lost, the Timer still records latency, but the exemplar lacks a trace ID.

For Counters, usage is similar: increment the Counter while a span is active. Exemplars can be attached to Counter samples if the registry and metric type support it.

## 8. Reading exemplars in OpenMetrics exposition

An exemplar in OpenMetrics looks illustratively like:

~~~text
# TYPE checkout_process_seconds histogram
checkout_process_seconds_bucket{le="0.5"} 42 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.37 1713310767.908
checkout_process_seconds_bucket{le="1.0"} 48
checkout_process_seconds_count 50
checkout_process_seconds_sum 18.4
~~~

The first line has a bucket sample le="0.5" and an exemplar attached to an observation with trace context. Exemplar data can include:

- trace_id: trace identifier.
- span_id: related span identifier.
- Observed value and timestamp of the exemplar.

This is an illustrative format to recognize where exemplars appear; actual metric names and series structures depend on the registry, histogram configuration, and name normalization rules.

If you call the endpoint using Prometheus text format, the exemplar portion may be omitted. Use OpenMetrics content negotiation to verify.

## 9. Opening a trace from a dashboard

Once Prometheus has stored exemplars and Grafana is configured with a matching tracing data source, operators can click an exemplar marker on a metric panel to open the corresponding trace.

For the link to work, you need:

1. The panel queries the right metric containing exemplars.
2. Grafana reads exemplars from the Prometheus data source.
3. The trace data source is configured, such as Tempo, Jaeger, or Zipkin.
4. The linking rule uses the exact trace ID field provided by the exemplar.
5. The tracing backend still retains that trace and the user has read permission.

If exemplars appear but clicking does not open the trace, the issue may lie in the trace data source, trace ID mapping, tenant, or retention. Prometheus only stores the exemplar reference; it does not store the full span.

Some platforms can configure trace-to-logs or trace-to-metrics for bidirectional navigation. Those links are configured in the visualization tool and data sources, and are not automatically created simply by adding the Prometheus registry.

## 10. Exemplars do not replace proper metric and trace design

Metrics and traces play complementary roles:

- Metrics show trends, rates, totals, and quantiles at service scale.
- Traces show a single request's path across services, per-span durations, and call relationships.
- Exemplars connect a notable metric sample to a concrete trace for investigation.

Do not turn every request into a separate metric just to have trace links. Keep metric names and labels stable, with trace IDs attached inside exemplars. Nor should you treat exemplars as a guarantee that every sample has a trace: sampling and storage bounds mean exemplars are typically sparser than metric samples.

Exemplars are most useful when metrics are already well designed: Timers with histograms for latency, Counters for event counts, low-cardinality tags, and dashboards with queries that identify anomalous times or groups.

## 11. Common reasons exemplars do not appear

| Symptom | Causes to check |
|---|---|
| Metric exists but has no exemplar | No SpanContext bean/provider, no active span, or trace was not sampled |
| Trace is created but exemplar does not appear | Metric type or registry does not support it; context lost across async boundary |
| Endpoint has metrics but no exemplars | Endpoint returned Prometheus text instead of OpenMetrics |
| OpenMetrics has exemplars but Prometheus does not store them | Exemplar storage not enabled or scrape protocol does not accept OpenMetrics |
| Prometheus stores exemplars but Grafana does not display them | Data source or panel version/configuration does not yet support exemplars |
| Clicking exemplar fails to find trace | Trace not exported, expired retention, wrong trace ID mapping, or missing access permissions |
| Only some requests have exemplars | Sampling selects only a fraction of traces; this is usually expected behavior |

Order of verification:

1. Confirm the tracing implementation is active and spans are created.
2. Confirm Micrometer Tracing or the SpanContext provider is wired to the Prometheus registry.
3. Record metrics while a span is active.
4. Check the sampling policy and trace sampled status.
5. Call the endpoint with the OpenMetrics Accept header and search for exemplars.
6. Confirm Prometheus has exemplar storage enabled and scrapes the right format.
7. Query or view exemplars in Prometheus/Grafana.
8. Use the trace ID to look up the trace directly in the tracing backend.

## 12. Metric–trace correlation implementation checklist

Before bringing exemplars to production, verify:

- The application has a compatible Prometheus registry.
- Micrometer Tracing is configured with a suitable tracer implementation and exporter.
- The Prometheus registry has a SpanContext; Spring Boot can auto-configure it when Micrometer Tracing is present.
- Metrics are recorded while the span context is active.
- Context is propagated across required threads or asynchronous tasks.
- The sampling policy produces enough traces for investigation while staying within budget.
- The endpoint exports OpenMetrics.
- Prometheus enables exemplar storage.
- Grafana or an equivalent tool connects to both the metrics backend and the tracing backend.
- Trace ID mapping, retention, and access permissions allow opening traces.
- trace_id and span_id are not mistakenly added as metric tags.

Exemplars let you pivot from an aggregate signal on metrics to a concrete trace to find root causes. For the link to work, the application must have span context at the moment a metric is recorded, the Prometheus registry must obtain that context, the endpoint must export OpenMetrics, Prometheus must store exemplars, and the tracing backend must still retain the corresponding trace. When all conditions are met, metrics and traces form a seamless investigation workflow without increasing time series cardinality.

## References

- [Micrometer - Prometheus registry and Exemplars](https://docs.micrometer.io/micrometer/reference/implementations/prometheus)
- [Spring Boot - Metrics and Prometheus Exemplars](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot - Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
- [Prometheus - Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus - Configuration and exemplar storage](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
