# Trace Sampling and Log Volume Limits

OpenTelemetry adds work to applications and infrastructure: instrumenting frameworks, creating spans, recording metrics, forwarding log records, serializing OTLP, transmitting over the network, processing in the Collector, and storing in the backend. As request or log traffic rises, CPU, memory, network, ingest, and query costs increase as well. Trace sampling and log volume control help retain diagnostically valuable data within resource budgets.

In Java/Spring Boot applications, you must distinguish **trace sampling** from **log filtering or sampling**. Trace sampling decides which traces are recorded and exported. Log filtering/sampling decides which log records are kept or forwarded. Both policies can coordinate via `trace_id`/`span_id`, yet you should not apply the same ratio across all data types. Metrics serving SLIs/SLOs typically must remain stable; trace sampling is not a reason to drop critical metric measurements.

## Where Do Costs Come From?

Telemetry costs can appear across multiple layers:

- **Inside the JVM:** instrumentation, creating spans/attributes, writing logs, timing, and context synchronization.
- **SDK:** sampling, batching, queuing, serializing, and exporting.
- **Network:** OTLP request count, payload bytes, TLS, and retries.
- **Collector:** receivers, processors, tail sampling, queues, memory, and CPU.
- **Backend:** ingest, indexing, storage, retention, and querying.
- **Operations:** dashboards, alerts, investigations, and cardinality management.

A sampling policy may lower backend costs without necessarily reducing all upstream costs. Head sampling at the SDK reduces traces exported from the application. Tail sampling at the Collector can keep error/slow traces more effectively, yet the Collector must still receive and buffer spans before deciding; thus Collector network and memory still bear load close to the full volume of sent spans.

## Estimating Trace Volume

Retained trace data can be roughly estimated with:

\[
V_{day} = R \times S \times B \times 86{,}400 \times P
\]

Where:

- (R): requests per second.
- (S): average spans per request.
- (B): average serialized size per span.
- (P): fraction of traces retained (from 0 to 1).

For example, a service with 1,000 requests/second, averaging 8 spans/request, 1.5 KB/span, and head sampling keeping 5% of traces:

\[
1{,}000 \times 8 \times 1.5\text{ KB} \times 86{,}400 \times 0.05
\approx 51.8\text{ GB/day}
\]

This is a raw payload estimate, excluding compression, protocol overhead, metadata, replication, indexing, and retention. Actual span sizes vary with attributes, events, links, and stack traces. Measure in staging/production to replace assumed figures with actual data.

Similarly, log volume can be estimated via:

\[
V_{logs/day} = L \times B_l \times 86{,}400 \times P_l
\]

Where (L) is log records/second, (B_l) is average bytes per record, and (P_l) is the fraction of records retained. Log bursts from repeated exceptions or debug logging can push volume far above averages; track p95/p99 and burst rates, not just daily averages.

## Head Sampling at the Java Agent or SDK

Head sampling decides whether to keep a trace when the root span is created. The decision is encoded into the sampling flag of the trace context and inherited by downstream services when using a parent-based sampler. The advantage is reducing exported spans directly at the application, thereby lowering network, Collector ingest, and backend storage.

The drawback is that the decision happens before the full request outcome is known. If a trace is dropped upfront, downstream services typically also skip recording spans under parent-based decisions; errors or latency occurring later may lack a trace for investigation.

### Java Agent Configuration

Example keeping roughly 10% of traces using a parent-based trace ID ratio sampler:

```bash
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
```

`0.10` corresponds to a target ratio of around 10% for root traces decided within the process. Child spans follow the parent's sampling decision. When multiple services participate in a trace, use parent-based propagation so each service does not pick an independent ratio and produce fragmented traces.

### Configuring with the OpenTelemetry Java SDK

If the application initializes the SDK directly, configure the sampler on `SdkTracerProvider`:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)))
        .build();
```

Configure the SDK directly only when the application owns the SDK. If the Java Agent or Spring Boot starter already manages the provider, use the configuration supported by that component; do not create a second provider just to change the sampler.

## Parent-Based Sampling and Cross-Service Consistency

A parent-based sampler keeps sampling decisions consistent along the trace context:

- If the parent span was sampled, child spans continue to be sampled.
- If the parent span was not sampled, child spans usually do not enable recording on their own.
- If there is no parent, the root sampler decides per the configured policy.

This is critical in multi-service systems. If every service runs an independent sampler, a trace may retain only disconnected fragments. When propagation breaks at an HTTP client, messaging boundary, or async handoff, the receiving service may treat the request as a new root and make a different decision.

Test trace context propagation across HTTP, queues/message brokers, executors, and reactive pipelines. Sampling is only consistent when context propagates intact and services honor the parent decision.

## Head Sampling vs. Tail Sampling

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | When the root span starts. | After the Collector receives sufficient data within a wait window. |
| Available information | Context and attributes present at request start. | Can inspect status, latency, attributes, and final spans of the trace. |
| Prioritizing error/slow traces | Limited if errors appear after the decision. | Can retain error/slow traces by policy. |
| Application/network cost | Reduces exported spans early. | Applications send more spans to the Collector. |
| Collector cost | Lower, proportional to reduced volume. | Higher because state must be buffered while waiting to decide. |
| Topology requirement | Consistent parent-based propagation. | Requires trace affinity so all spans of a trace reach the same Collector instance. |

Head sampling fits when aggressive volume reduction is required and missing some rare error traces is acceptable. Tail sampling fits when prioritizing traces by final outcome, in exchange for extra resources and a more complex topology.

## Tail Sampling at the Collector

Tail sampling is typically configured in Collector Contrib via the `tail_sampling` processor. The example below retains traces with errors, traces with latency of one second or more, and a small fraction of remaining traces:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3000
    spike_limit_mib: 600
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/traces]
```

Policies in the example combine such that a trace is kept if it matches any policy. Thus, error or slow traces are kept; remaining traces have about a 5% chance of being kept under the probabilistic policy. Check the documentation for your Collector Contrib version since component names, policies, and options may change.

`decision_wait` is how long the Collector waits for spans of a trace before deciding. If set too short, late-arriving spans may be excluded from the decision; if too long, state stays buffered longer and consumes more memory. `num_traces` and `expected_new_traces_per_sec` help size memory/state for throughput. Measure under realistic load and monitor dropped spans, late spans, and memory pressure.

### Tail Sampling Requires Trace Affinity

Spans sharing the same Trace ID must arrive at the same instance holding that trace's state. If a load balancer distributes spans randomly across multiple gateway replicas, each replica may see only a partial trace and make decisions with incomplete data.

When deploying multiple Collector gateways with tail sampling, use Trace-ID-based routing/load balancing or a topology designed to preserve trace affinity. A standard round-robin Kubernetes Service does not automatically route all spans of a trace to the same replica.

### Tail Sampling Cannot Recover Data Dropped by Head Sampling

If the Java Agent already dropped a trace via head sampling, the Collector never receives those spans for tail sampling to evaluate. When you want tail sampling to decide based on errors/latency, upstream must forward full traces to the Collector tier making the decision, typically using an appropriate sampler such as `always_on` in the SDK/agent while controlling volume at the Collector.

Example agent configuration sending spans to a tail-sampling Collector:

```bash
export OTEL_TRACES_SAMPLER=always_on
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Setting `always_on` increases the spans exported by applications. Use it only when the Collector has sufficient capacity, tail sampling is properly sized, and trace affinity is configured. If tail sampling is not needed, head sampling is usually simpler and more resource-efficient.

## Limiting Log Volume by Severity

Logs can surge due to debug logging, repeated exceptions, retry loops, or request bursts. Before sampling, classify which logs must be kept:

- DEBUG/TRACE: usually useful during development or time-boxed investigations; can be disabled or heavily sampled in production.
- INFO: keep important operational events, filter repetitive or low-value logs.
- WARN: generally keep because they indicate degradation or fallback behavior.
- ERROR/FATAL: prioritize keeping for incident response; if volume spikes, apply intentional rate control and dedicated alerting.
- SECURITY/AUDIT: do not sample arbitrarily if auditing, compliance, or security investigation requirements apply.

Do not apply one uniform sampling ratio across all severities. For example, you can drop DEBUG in production while keeping WARN/ERROR. For audit logs, use a pipeline with dedicated durability, integrity, and retention if requirements exceed ordinary operational logs.

## Filtering DEBUG Logs at the Collector

Example `filter` processor dropping TRACE/DEBUG logs when `severity_number` is standardized by the producer:

```yaml
processors:
  filter/drop_debug:
    error_mode: ignore
    logs:
      log_record:
        - 'severity_number > 0 and severity_number < SEVERITY_NUMBER_INFO'

service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, filter/drop_debug, batch]
      exporters: [otlp/logs]
```

This condition drops known severities below INFO and keeps INFO and above. A `severity_number` of 0 typically means unspecified; the `> 0` check retains those records instead of accidentally deleting them. If producers use severity text or a different mapping, normalize before filtering. The `filter` processor and OTTL must exist in your running Collector distribution/version; validate the configuration and test with actual logs before rollout.

Filtering at the Collector reduces backend ingest, though data has already traversed the application, SDK, and network to the Collector. To cut pre-Collector costs as well, adjust log levels, appenders, or sampling policies in the application. Align policies across both layers so producers do not emit excessive unnecessary data.

## Sampling Repetitive Logs and Rate Limiting

Beyond severity filtering, log volume can be reduced by:

- **Probabilistic sampling:** keep a fraction of logs in a group with stable characteristics, suitable for repetitive, non-audit logs.
- **Rate limiting:** cap records per time window so a single repeating error cannot flood the pipeline.
- **Application-side deduplication/coalescing:** merge identical messages into one summary log with an occurrence count.
- **Verbosity reduction:** enable DEBUG only during investigations with explicit time bounds and service scope.
- **Keep first/last occurrence:** for certain repeating errors, retain the first and latest occurrences while emitting a metric counting total occurrences.

Direct log sampling/rate-limiting capabilities in the Collector depend on components and versions. When using a probabilistic log sampler, select a stable key so the same event type is not inconsistently kept/dropped; check which components support the log signal in your distribution. Do not write custom filters matching free-form message text if doing so risks hiding a new error.

During ERROR/WARN spikes, repeated stack traces can be sampled while still maintaining a metric counter of total errors and enough sample logs to investigate. Do not infer total error counts from remaining log counts after sampling.

## Linking Logs with Traces

Log records can include `trace_id` and `span_id` so operators can open the corresponding trace. This reduces the need to store full context details in every log record. However:

- Keep trace context in structured logs when an active span exists.
- Never use `trace_id` or `span_id` as metric dimensions due to extreme cardinality.
- Logs outside a request context still need appropriate service, environment, and event fields.
- Independent log sampling can keep a log while dropping its trace, or vice versa; define correlation goals upfront.
- Do not drop ERROR logs merely because a trace was sampled out; logs may be the sole diagnostic source.

If you need to guarantee that when a trace is kept its related logs are also kept, configure trace-ID-aligned policies and test them in practice. Do not assume trace head sampling automatically controls log sampling unless the pipeline explicitly links the two decisions.

## Do Not Sample SLI/SLO Metrics Arbitrarily

Metrics are already aggregated data. Randomly dropping a portion of metric measurements can distort or invalidate counters, histograms, or gauges. To reduce metric costs, prefer:

- Reducing cardinality by stripping dynamic ID attributes.
- Selecting the subset of metrics genuinely serving SLIs/SLOs and operations.
- Tuning collection intervals to match required resolution.
- Using appropriate aggregations/views prior to export.
- Separating debug metrics from critical alerting metrics.

When using delta temporality or periodic readers, understand the impact of missed exports and process restarts. Do not apply trace sampling ratios to metrics.

## Controlling Cardinality and Payload Size

Sampling lowers the number of retained records, yet does not fix cardinality in the remaining records. For traces/logs, avoid writing unnecessary identifiers like user ID, session ID, order ID, cache key, raw URL, or exception messages into broadly indexed dimensions. For metrics, high cardinality drives up ingest and query costs even when metric name counts are low.

Shrink payloads by:

- Choosing attributes with clear diagnostic value.
- Not capturing request/response bodies by default.
- Redacting sensitive data prior to export.
- Capping stack traces or repeated events per policy.
- Normalizing route templates instead of dynamic URLs.
- Controlling span event and link counts.

## Estimating Budgets by Signal

A budget table can start as follows and then be populated with real measurements:

| Signal | Inputs to measure | Ways to reduce volume | What to protect |
| --- | --- | --- | --- |
| Traces | Requests/s, spans/trace, bytes/span | Head/tail sampling, trim attributes/events, remove unneeded spans. | Error/slow traces and cross-service context. |
| Logs | Records/s, bytes/record, severity distribution | Severity filters, sampling repetitive logs, rate limits, lower verbosity. | WARN/ERROR and security/audit per policy. |
| Metrics | Data points/s, series counts, cardinality | Trim dimensions, curate metrics, adjust intervals/aggregations. | SLIs/SLOs, saturation, and critical alerts. |

Do not optimize solely for backend billing. Cutting volume too aggressively can leave operations without sufficient data to diagnose root causes. Evaluate cost alongside detection time, investigation time, and the rate of incidents with adequate telemetry.

## Process for Building a Sampling Policy

1. Identify the operational questions each trace/log/metric must answer.
2. Measure request rate, spans/request, log records/second, payload sizes, and cardinality.
3. Identify priority traces: errors, high latency, critical services, or key business flows.
4. Choose head sampling for early volume reduction; choose tail sampling when decisions depend on final trace outcomes.
5. Design parent-based propagation and trace affinity across participating services and Collectors.
6. Classify logs by severity; filter DEBUG/TRACE and sample repetitive logs with controls.
7. Protect security/audit logs per dedicated requirements; never apply unapproved sampling.
8. Keep SLI/SLO metrics stable; cut cardinality before considering reducing measurements.
9. Test errors, high latency, log bursts, queue saturation, and backend outages.
10. Compare volume, cost, dropped telemetry, and investigative capability before/after policy changes.

## Testing Sampling and Log Limits

In staging, exercise these scenarios:

- Normal requests to measure retained trace ratio.
- Error requests and requests exceeding latency thresholds to verify tail policies.
- Multi-service chains to verify parent-based sampling and propagation.
- Async/message processing to verify trace context does not break.
- Burst DEBUG logs to confirm filters/rate limits work.
- Burst ERROR logs to confirm policies do not erase all error evidence.
- Security/audit events to confirm they are not improperly sampled.
- Collector restarts or tail sampler overload to observe memory, late spans, and dropped data.

Monitor recorded traces, spans received/exported/dropped, log records by severity, queue size, Collector memory, backend ingest, and storage costs. Check trace completeness as well, not just the sample percentage.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Head sampling too low | Rare error traces may never be recorded. | Raise ratio deliberately or use tail sampling for errors/slow traces. |
| Each service picks an independent sampler | Single trace gets fragmented across services. | Use parent-based sampler and test propagation. |
| Using head sampling and expecting tail sampler to recover dropped traces | Collector never receives dropped spans. | Send full spans to tail sampler or adjust head sampling. |
| Tail sampling without trace affinity | Spans of the same trace hit different gateways, incomplete decisions. | Route by Trace ID. |
| `decision_wait` too short | Late spans are excluded from evaluation. | Measure network/processing delay and tune wait window. |
| Filtering all logs below ERROR | Loses WARN/INFO useful for investigating degradation. | Classify severities by need and test. |
| Sampling audit/security logs | Loses required compliance evidence. | Use a separate durable audit pipeline. |
| Sampling SLO metrics like traces | Distorts measurements and alerts. | Keep key metrics, trim cardinality/intervals carefully. |
| Filtering logs only at the Collector | Application still pays to generate and send logs to the Collector. | Adjust verbosity in the application to cut end-to-end cost. |

## Implementation Checklist

- Measure volume and payloads of traces, logs, and metrics before selecting ratios.
- Use parent-based samplers to preserve trace decisions across services.
- Choose head or tail sampling based on investigative needs and Collector budget.
- When tail sampling, ensure full spans reach the Collector with trace affinity.
- Retain error/slow traces under tested policies.
- Filter TRACE/DEBUG or sample repetitive logs by severity and purpose.
- Keep enough WARN/ERROR for investigations; protect security/audit per dedicated requirements.
- Do not sample SLI/SLO metrics arbitrarily; prioritize cardinality reduction.
- Limit attributes, events, bodies, and sensitive data.
- Monitor sampled, received, exported, refused, and dropped counts per signal.
- Test bursts, errors, high latency, async propagation, and backend outages.

Trace sampling and log volume limits control costs while retaining essential operational data. Head sampling cuts volume directly in the Java Agent/SDK; tail sampling can prioritize error/slow traces at the expense of Collector state and Trace-ID routing. Logs should be controlled by severity, filtering DEBUG/TRACE and curbing repetitive logs, with dedicated policies for security/audit logs. Keep SLI/SLO metrics stable, measure real volumes, and test trace completeness to balance cost against diagnostic capability.
