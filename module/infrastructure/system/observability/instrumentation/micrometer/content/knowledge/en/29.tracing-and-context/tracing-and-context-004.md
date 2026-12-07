# Trace Sampling and Measurement Control Are Separate Configurations

In an application using Micrometer Observation, the same operation can produce multiple signal types: metrics for tracking aggregate trends and traces for investigating a specific execution. Both signals can originate from the same Observation, yet trace sampling and metric recording are two separate mechanisms.

**Trace sampling** decides whether a trace or span is recorded and sent to the tracing backend. **Metric recording** decides whether a meter receives measurements; **metric export** decides how measurements are exposed or sent to the backend. Therefore, lowering the trace sampling rate usually reduces the volume of stored spans, but it does not mean Micrometer Counters or Timers only record a corresponding fraction.

A further distinction must be made from not creating an Observation at all. If an `ObservationPredicate` rejects an operation from the start, handlers attached to that Observation may not receive the lifecycle, so neither metrics nor tracing based on that Observation will be generated. This is an instrumentation-layer decision, distinct from a sampler that controls only traces.

## 1. Three Control Layers Have Different Purposes

When a request enters an application, three independent questions apply:

1. **Is an Observation created?** Predicates and instrumentation decide which operations are described.
2. **Is a trace recorded?** The tracing sampler decides whether spans/traces are recorded and exported.
3. **Are metrics recorded and exported?** Meter handlers, MeterFilters, distribution settings, and the registry decide which meters are updated and published.

| Mechanism | Scope of impact | Example |
|---|---|---|
| `ObservationPredicate` | Decides whether an Observation is active or becomes a no-op | Skip an operation type that does not need instrumentation |
| Trace sampler | Decides whether traces/spans are recorded | Keep only 10% of traces |
| `MeterFilter` | Adjusts or denies meters | Deny a metric or normalize tags |
| Histogram/percentile config | Adjusts meter statistics | Enable buckets for an HTTP Timer |
| Registry/export config | Adjusts how metrics are published | Prometheus scrape or step-based registry push |

These mechanisms can work together, but they do not replace one another. If the goal is to reduce stored trace volume, adjust tracing sampling. If the goal is to reduce cardinality or time-series count, review meter names, tags, and histograms. If the goal is to skip instrumentation entirely for an operation, consider a predicate and understand that Observation-based metrics can also be affected.

## 2. One Observation Can Produce Both Metrics and Tracing

In Spring Boot, Micrometer Observation is typically the shared point for instrumentation. Different handlers can receive the same lifecycle:

- A meter handler can create or update Timers and corresponding observation meters; business Counters can also be recorded independently in the same execution flow.
- A tracing handler creates spans, attaches attributes, and sends spans to the tracing exporter if the sampler allows it.
- Custom handlers can record additional relevant data.

```mermaid
flowchart TD
    A["HTTP request / business operation"]
    B["Observation"]
    C["ObservationRegistry"]
    D["Meter observation handler"]
    E["Tracing observation handler"]
    F["Timer / Counter"]
    G["Trace sampler"]
    H["Span recording and exporter"]
    I["Metrics registry"]
    J["Metrics backend"]
    K["Tracing backend"]

    A --> B --> C
    C --> D --> F --> I --> J
    C --> E --> G
    G -->|Sampled| H --> K
    G -->|Not sampled| L["Do not export trace"]
```

In the diagram, the tracing sampler sits on the tracing branch. The meter handler can still record a Timer for the same Observation. When the sampler drops a trace, metrics are still updated as long as the Observation is created and the meter handler runs.

This is why latency or error-rate dashboards should not depend on whether traces are sampled. Metrics provide the aggregate picture; trace sampling only limits the volume of detailed trace data stored.

## 3. What Is Trace Sampling?

Sampling is the decision to select a subset of traces for full recording. If an application receives 100,000 requests per minute and records every span, tracing data volume can become huge, especially when each request generates multiple spans across multiple services.

A sampler might choose:

- **100%:** attempts to record all eligible traces.
- **10%:** records roughly one-tenth of traces per the sampler policy.
- **0%:** selects no new root traces under that sampler; with a parent-based sampler, a sampled decision from an external parent can still be inherited.

The actual ratio can differ from the configured rate due to traffic, parent-based decisions, additional rules, exporter errors, or collector-level trace dropping. Sampling does not mean arbitrarily splitting a single trace into independent spans; the decision generally needs to be consistent across the entire trace to preserve parent-child relationships.

Sampling helps control storage, network, and trace-processing costs. In return, the tracing backend no longer sees every execution. Therefore, do not use sampled trace counts to replace a Counter for total requests or total transactions.

## 4. Head-Based Sampling Decides Early

Head-based sampling makes its decision near the time a trace begins, typically based on the trace ID, a configured ratio, or an inherited decision from a parent span.

Advantages:

- Decides early without buffering all spans in memory while waiting for the outcome.
- Instrumentation and export overhead is bounded right inside the application or SDK.
- Decisions can stay consistent across services when propagation and a parent-based sampler are configured properly.

Limitations:

- When a request begins, the sampler usually does not yet know the final outcome.
- Difficult to prioritize slow or errored requests accurately if relying only on an outcome that appears later.
- A trace dropped early will not have complete spans sent to the collector for a tail sampler to evaluate.

For example, a request is selected right when it starts. Whether that request ends in success or failure, the initial head-sampling decision remains unchanged. To prioritize keeping errored or slow traces based on final outcomes, consider tail-based sampling at the collector.

## 5. Tail-Based Sampling Decides After Seeing the Trace

Tail-based sampling is usually implemented at the collector or a trace-processing layer capable of receiving, buffering, and evaluating a trace's spans before deciding whether to export.

The collector can apply policies such as:

- Keep traces containing spans that report an error.
- Keep traces with latency exceeding a threshold.
- Keep a random percentage of the remaining traces.
- Keep traces with specific attributes or operation types.

The advantage is that decisions can be based on the known outcome and duration once the trace completes. The limitation is that the collector must receive sufficient data, buffer state temporarily, have enough resources, and configure appropriate timeouts.

If the application already drops most traces via a head sampler before sending, a tail sampler cannot recover those dropped traces. For tail sampling to work properly, the SDK/app typically has to send candidate traces to the collector with an appropriate sampling policy, then let the collector decide which traces are ultimately stored. This can increase network traffic and memory usage at the collector layer.

## 6. Sampling Rate Is Not Metric Recording Rate

Suppose a service processes 10,000 requests in one minute and the tracing sampler keeps 10%:

- The metrics Timer can record all 10,000 executions.
- The request Counter can increment all 10,000 times.
- The tracing backend may receive only about 1,000 traces, assuming no other rules or limits apply.
- Histogram metrics still reflect the distribution of all executions recorded by the meter handler.

Example table:

| Signal | Count or scope |
|---|---|
| Actual HTTP requests | 10,000 |
| Timer count | 10,000 if every request is instrumented and recorded |
| Request counter | 10,000 if updated once per request |
| Trace sampling probability | 0.1 |
| Selected traces | Approximately 1,000 in the simple case |
| Histogram bucket count | Based on Timer recordings, not automatically reduced to 10% |

This is a conceptual model. Actual numbers depend on the sampler, parent decisions, observation predicates, handlers, processing errors, and exporters.

If a dashboard shows only 1,000 requests when a load test sent 10,000, check whether the dashboard is reading a metric or counting spans. The dashboard may be using tracing data instead of metrics.

## 7. A Rejected Observation Differs from an Unsampled Trace

The following two scenarios produce different results:

**Scenario A — Observation is created, trace is not sampled**

- The Observation lifecycle still runs.
- The meter handler can still record Timers/Counters.
- The tracing sampler does not record or export spans.
- Metrics still have data if the meter handler and registry are working.

**Scenario B — ObservationPredicate rejects the Observation**

- The Observation becomes a no-op per the predicate.
- Handlers do not receive the lifecycle as with a real Observation.
- Both metrics and tracing based on that Observation may not be produced.
- Other independent instrumentation not relying on the rejected Observation can still record metrics.

Therefore, do not use `ObservationPredicate` to reduce trace volume if full metrics for the operation are still required. Adjust the tracing sampler on the tracing branch instead.

## 8. Configuring Sampling in Spring Boot

For Spring Boot versions supporting Micrometer Tracing, the trace sampling rate is typically configured via:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

A value of `0.1` specifies a 10% head-sampling rate for the default configured sampler in the corresponding stack. `1.0` is typically used to sample everything in development or test environments; `0.0` selects no new root traces, though a parent-based sampler can still inherit a sampled decision from a parent.

This setting controls tracing. It does not scale down Micrometer Timer/Counter recording to 10%. Metrics are still recorded by meter handlers when Observations and meter instrumentation execute.

Property names and how the sampler is wired depend on the Spring Boot version, Micrometer Tracing bridge, and tracing SDK. Verify runtime dependencies and version-accurate documentation before deploying.

## 9. Tracing and Metrics Dependencies Are Two Separate Branches

A Spring Boot application can use Actuator, a metrics registry, and a tracing bridge. A Maven example illustrating common dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

In the example:

- Actuator and the Prometheus registry serve metrics export.
- The Micrometer Tracing bridge connects Observation to the tracing API/SDK.
- The OTLP exporter sends traces to a compatible collector/backend.

Dependency sets and endpoint configuration vary by Spring Boot BOM and Micrometer Tracing version. Do not mix Micrometer core, bridge, and registry versions outside dependency management without a clear compatibility reason.

## 10. Checking the Two Configuration Branches Separately

An application configuration can contain both metrics and tracing settings simultaneously:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus

  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true

  tracing:
    sampling:
      probability: 0.1
```

In the example:

- `management.metrics.distribution.percentiles-histogram` enables histograms for the HTTP Timer if the meter name matches.
- `management.tracing.sampling.probability` controls trace sampling.
- The Prometheus endpoint exposes metrics per registry configuration.

Nothing in this example tells Prometheus to receive only 10% of request metrics. To reduce the number of time series, design tags and histograms carefully; to reduce traces, adjust sampling.

## 11. MeterFilter Is Not a Trace Sampler

`MeterFilter` affects meters in `MeterRegistry`. It can:

- Deny a meter by name.
- Cap the number of meters.
- Rename meters or tags.
- Normalize tag values.
- Configure distribution statistics as needed.

MeterFilter does not decide which spans are sampled. Conversely, a tracing sampler does not deny Timers or Counters in the registry.

For example, if a filter denies `http.server.requests`, the HTTP metric can disappear while HTTP traces can still be recorded. If you lower trace sampling probability, traces decrease while the HTTP Timer can still be updated.

Choose the tool according to the signal you want to control. Do not use one mechanism to solve a problem belonging to the other branch.

## 12. Metric Histograms and Percentiles Do Not Shrink with Trace Sampling

A Timer's histogram is built from Timer recordings. If every request passes through the meter handler, the histogram reflects all those requests, regardless of whether the corresponding trace is sampled.

Example p95 query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

This query uses Prometheus buckets. It does not read spans and does not depend on tracing sampling probability.

If metric p95 changes after tuning trace sampling, look for another cause such as traffic changes, meter filters, ObservationPredicates, histogram config, exporters, or dashboards. Do not assume reducing trace sampling directly reduces the sample count in histograms.

## 13. Exemplars Link Metrics to Traces

Some metrics backends support exemplars: a reference from a metric sample or bucket to a related trace ID. Exemplars help operators click from a metrics panel directly to an example trace for investigation.

Exemplars do not mean metrics are only recorded when traces are sampled. A Timer can still record all observations; an exemplar simply attaches a valid trace context when a trace/span is recorded and the exporter/registry supports the feature.

When a trace is not sampled, metrics can still increment without an associated trace exemplar for that occurrence. When a trace is sampled, an exemplar can appear if the configuration supports it and trace context is propagated properly.

Not every registry or backend supports exemplars in the same way. Check the Prometheus registry version, exposition format, backend, and tracing bridge.

## 14. Trade-Offs When Choosing a Trace Sampling Rate

| Rate | Benefit | Trade-off |
|---|---|---|
| 100% | Most complete trace data while the exporter operates | High network, storage, and collector cost |
| 10% | Substantially lowers volume while retaining sample traces | May miss rare incidents |
| 1% | Lower cost for very high traffic | Rare traces or small traffic segments rarely appear |
| 0% | Selects no new root traces under the sampler | Parent-based samplers may still inherit sampled parents; metrics can still operate |

There is no single right rate for every service. Choose a rate based on traffic, storage cost, investigation requirements, criticality, and security policy. For low-traffic but critical endpoints, too low a rate may leave almost no traces in an observation window.

With probabilistic head sampling, small request groups may have no traces over a period even though the system is operating normally. Aggregate metrics preserve visibility across all traffic and enable anomaly detection.

## 15. Why Trace Count Should Not Be Used to Compute Request Rate

Trace count only counts traces that were recorded/exported. When sampling probability is 0.1, trace count may be only roughly one-tenth of actual requests (in the simple model). Using it as the request rate will cause dashboards to underestimate traffic.

Request rate should come from a Counter or Timer count recorded by metrics instrumentation. Traces are meant for investigating representative executions, not as an exact counter of all requests.

Similarly:

- Use Timers/Histograms for aggregate p95 latency.
- Use Counters for error counts or transaction counts.
- Use traces to inspect step-by-step details of selected executions.
- Use logs/audits/ledgers for events requiring exact per-record persistence.

## 16. Sampling Can Affect Investigating Rare Errors

Random head sampling can skip a failed request. If the error rate is very low, the chance of having no error trace in a time window is significant.

There are several options:

- Temporarily raise head sampling during controlled investigations.
- Use tail sampling to prioritize traces with errors or high latency.
- Use metrics to detect error rates and trigger alerts.
- Use logs with correlation IDs to supplement investigation when traces exist.
- Choose different rates by service or traffic group if the tracing stack supports that policy.

Do not rely on sampling to count errors. Error Counters or HTTP status metrics should record all eligible failures. Trace sampling only decides whether the detail of each failure is stored.

## 17. Testing Metrics and Tracing Independently

You should have two separate test suites:

**Metrics tests:**

- Create an Observation or invoke instrumentation.
- Assert that the Timer/Counter is updated.
- Assert that meter name, tags, and histograms are accurate.
- Changing trace sampler configuration does not change the metric record count in the same test scenario.

**Tracing tests:**

- Configure the sampler at different rates or use a deterministic sampler.
- Assert that spans are recorded when the sampler selects them.
- Assert that traces are not exported when the sampler rejects them.
- Verify parent/child context and exporter behavior.
- Verify exemplars if supported by the backend.

Do not rely on a single end-to-end test to infer that metrics and tracing share the same sampling behavior.

## 18. Example Testing the Meter Handler Independently of the Trace Exporter

You can test the Observation metrics handler without a tracing backend:

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.DefaultMeterObservationHandler;

public class ObservationMetricsTest {

    public static void main(String[] args) {
        SimpleMeterRegistry meters = new SimpleMeterRegistry();
        ObservationRegistry observations = ObservationRegistry.create();

        observations.observationConfig().observationHandler(
            DefaultMeterObservationHandler.builder(meters).build()
        );

        Observation.createNotStarted("demo.operation", observations)
            .observe(() -> doWork());

        Timer timer = meters.get("demo.operation").timer();

        System.out.println("count=" + timer.count());

        meters.close();
    }

    private static void doWork() {
        // Simulate one operation.
    }
}
```

This example attaches only a meter handler. It demonstrates that the Observation lifecycle updates a Timer without configuring a tracing exporter. In Spring Boot, handlers are usually auto-configured; do not manually add a second handler if the framework already creates one, as that can cause duplicate recordings.

To test sampling, write dedicated tests for the tracing bridge/SDK and corresponding exporter. You cannot conclude sampling works merely from a Timer appearing.

## 19. Common Configuration Mistakes

| Symptom | Possible cause | How to check |
|---|---|---|
| Traces drop and metrics also disappear | Observation rejected by predicate or meter handler inactive | Check ObservationPredicate and meter registry |
| Traces drop while metrics remain complete | Trace sampler is operating independently | This is usually the intended behavior |
| Dashboard request rate drops with trace sampling | Dashboard is counting spans instead of metrics | Use Counter/Timer count |
| p95 changes when only changing the sampler | Dashboard may be computing percentiles from traces, or another config changed simultaneously | Compute p95 from histogram metrics |
| No error traces despite rising error rate | Head sampling skipped the errored traces | Use tail sampling or controlled rate increase; keep Error Counter |
| No exemplars visible | Trace not sampled, or backend lacks support/config | Check exemplar pipeline |
| Histogram has no buckets | Histogram not enabled or meter filtered out | Check distribution config and export endpoint |
| Tail sampler fails to keep errored traces | Spans were already dropped by head sampler before collector, or trace is incomplete | Check sampling at both SDK and collector |
| Actual trace ratio differs from configured probability | Parent-based sampler, rules, traffic, or exporter limits | Check sampler chain and collector |

## 20. Recommended Operational Workflow

1. Define metrics questions and tracing questions separately.
2. Ensure Observations are created for operations that need monitoring.
3. Ensure the meter handler and metrics registry are configured.
4. Enable Counters/Timers/histograms suited to dashboard needs.
5. Configure the tracing bridge, sampler, and exporter separately.
6. Choose head sampling or tail sampling based on investigation needs and infrastructure.
7. Verify metrics via Actuator or the exporter endpoint.
8. Verify traces in the tracing backend.
9. Confirm trace sampling does not alter metric counts in the same scenario.
10. If using exemplars, verify metric-to-trace links.
11. Monitor collector cost, storage, cardinality, and actual trace rate.
12. Document configuration and versions to prevent confusion during upgrades.

## 21. Checklist for Separating Sampling and Recording

- [ ] Is the Observation created or rejected by ObservationPredicate?
- [ ] Is the meter handler registered in ObservationRegistry?
- [ ] Does the metrics registry receive Timers/Counters?
- [ ] Does MeterFilter deny or rename meters?
- [ ] Are histograms and percentiles enabled for the right meters?
- [ ] Does the registry export metrics to the backend?
- [ ] Are the tracing bridge and exporter configured?
- [ ] Is the trace sampler using head-based sampling or another policy?
- [ ] Is sampling decision inherited from parent spans?
- [ ] Is tail sampling configured at the collector?
- [ ] Does the dashboard request rate come from metric counts or trace counts?
- [ ] Are p95/p99 computed from histogram metrics or from sampled spans?
- [ ] Are exemplars supported and configured in the backend?
- [ ] Are metrics and tracing tested independently?

Trace sampling and metric recording solve two different problems. Sampling limits the number of detailed traces retained to control cost and assist investigation; metrics continue aggregating executions to track rate, errors, and latency. Keep Observation instrumentation and meter handlers active for operations you want to measure, tune the sampler on the tracing branch, and only use a predicate when you genuinely want to drop the entire Observation. Operational dashboards should rely on complete metrics; sampled traces are for drilling down into a specific execution.

## References

- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation lifecycle and handlers creating metrics/tracing.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/) — tracing bridges, samplers, and trace export.
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — integrating Observation, metrics, and tracing.
- [OpenTelemetry Sampling](https://opentelemetry.io/docs/concepts/sampling/) — head sampling, parent-based sampling, and tail sampling.
- [Prometheus Exemplars](https://prometheus.io/docs/prometheus/latest/feature_flags/#exemplars-storage) — linking metric samples to trace exemplars.
