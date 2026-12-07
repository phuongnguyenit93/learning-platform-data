# The Role of Sampler in the SDK and Span Creation Decisions

A Sampler is the OpenTelemetry SDK component that decides whether a span is recorded and marked as sampled. The decision is made when the span starts, i.e., when code calls `SpanBuilder.startSpan()`. With head sampling, the SDK must decide early because data may be generated across multiple services and sent to the Collector throughout processing.

In Java/Spring Boot applications, a Sampler is typically configured on `SdkTracerProvider` or via environment variables when using the Java agent/autoconfigure. A common configuration is **ParentBased + TraceIdRatioBased**: new traces are selected by ratio, while child spans inherit the decision from their parent. This keeps spans within the same trace consistent when context is propagated properly.

## 1. Where Does Sampler Sit in the Trace Pipeline?

The Sampler belongs to the trace SDK and participates in span creation. It is not an exporter, processor, or Collector. The Sampler decides whether span data is recorded; downstream components process recorded spans according to that decision.

```mermaid
flowchart LR
    A[Application / Instrumentation] --> B[SpanBuilder.startSpan]
    B --> C[Sampler]
    C -->|Decision| D[Span]
    D --> E[SpanProcessor]
    E --> F[SpanExporter]
    F --> G[OpenTelemetry Collector]
```

Responsibilities of each component:

| Component | Responsibility |
| --- | --- |
| SpanBuilder | Declares name, kind, parent, initial attributes, and creates the span |
| Sampler | Decides DROP, RECORD_ONLY, or RECORD_AND_SAMPLE |
| Span | Carries SpanContext, timing, attributes, events, and status |
| SpanProcessor | Receives spans by lifecycle and forwards them when the span ends |
| SpanExporter | Sends spans to the Collector or backend |
| Collector | Ingests, processes, optionally tail-samples, and routes data |

The Sampler does not control metric or log pipelines. Configuring trace sampling does not automatically disable metrics or logs.

## 2. When the SDK Invokes the Sampler

The Sampler is invoked when a new span is created via `startSpan()`. The SDK passes the information known at that moment, typically including:

- Parent Context: the parent span or passed-in Context.
- Trace ID of the new span.
- Span name.
- SpanKind such as INTERNAL, SERVER, CLIENT, PRODUCER, or CONSUMER.
- Attributes set on the SpanBuilder before calling `startSpan()`.
- Span Links declared on the builder.

Example:

```java
Span span = tracer.spanBuilder("payment.authorize")
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("payment.provider", "bank-a")
    .startSpan();
```

The `payment.provider` attribute was declared before `startSpan()`, so a custom Sampler can receive it as input. If `span.setAttribute(...)` is called after the span has already started, that attribute cannot go back in time to alter the head sampling decision.

This determines what kinds of policies can be implemented in a Sampler. A Sampler can rely on information available when the span starts; it cannot know in advance the final duration, an exception that happens later, or the final status of the operation.

## 3. Three SamplingDecisions

The OpenTelemetry SDK defines three types of decisions:

| Decision | Recording | Sampled flag | Meaning |
| --- | --- | --- | --- |
| DROP | No | No | Do not record span data |
| RECORD_ONLY | Yes | No | Record span in-process but do not mark sampled |
| RECORD_AND_SAMPLE | Yes | Yes | Record span and mark sampled to be retained in the trace |

### 3.1 DROP

With DROP, the span does not record data. A SpanContext may still exist to hold the trace ID/span ID and preserve Context relationships, but the span does not record attributes, events, or duration like a normal recording span.

This is the most resource-efficient option for unselected traces. It is suited for traces dropped by a head sampling policy.

### 3.2 RECORD_ONLY

With RECORD_ONLY, the span is in a recording state, but the sampled flag is not set. This can be useful for certain custom processors or local processing that need to observe the span without marking it as sampled for downstream forwarding.

Do not assume RECORD_ONLY will appear in an OTLP backend like RECORD_AND_SAMPLE. Standard exporters and processors typically rely on the sampled flag when deciding whether to export. If using RECORD_ONLY, verify the behavior of the specific processor/exporter and the intent of the policy.

### 3.3 RECORD_AND_SAMPLE

With RECORD_AND_SAMPLE, the span is recorded and the SpanContext has the sampled flag set. This is the typical decision when a trace is selected for export to the backend.

When parent-based sampling is used, the parent's sampled flag helps downstream services make the corresponding decision. Therefore, accurate propagation of W3C Trace Context is essential so traces are not split into parts with conflicting sampling decisions.

## 4. ParentBased Sampler

The ParentBased Sampler prioritizes the parent's decision. If the span has a parent, the sampler inspects the parent's sampled state to decide for the child span. If there is no parent, it uses the configured root sampler.

General decision flow:

```mermaid
flowchart TD
    A[New span] --> B{Has parent?}
    B -->|No| C[Apply root sampler]
    B -->|Yes| D{Parent sampled?}
    D -->|Yes| E[RECORD_AND_SAMPLE]
    D -->|No| F[DROP]
    C --> G[Create span with decision]
    E --> G
    F --> G
```

ParentBased can distinguish between local and remote parents, sampled and not sampled. These branches can be configured individually in the SDK. The common setup uses a root sampler to decide new traces and inherits the parent's decision for child spans.

Benefits:

- Spans within the same trace share consistent sampling decisions.
- Downstream services do not independently re-sample by ratio when a parent context is received.
- Traces can traverse multiple services while preserving the sampled flag.
- The backend encounters fewer traces with missing spans caused by each service applying different ratios.

If propagation is lost, a downstream service may treat the span as a new root and apply its root sampler independently. As a result, traces can become fragmented or have inconsistent spans.

## 5. TraceIdRatioBased Sampler

The TraceIdRatioBased Sampler selects a fraction of traces based on the Trace ID. For example, a ratio of 0.10 targets selecting about 10% of root traces over the long run.

```java
Sampler sampler = Sampler.traceIdRatioBased(0.10);
```

The sampler uses the Trace ID to make a deterministic decision for the same ID. When combined with ParentBased, the root decision is inherited by child spans.

A ratio does not mean every fixed interval will always select exactly 10% of requests. It is a statistical rate over a sufficiently large set of traces. With low traffic, the number of selected traces in a short period can fluctuate.

Do not apply an independent ratio per span if the goal is trace-level sampling. Use ParentBased with a root ratio sampler so child spans follow the parent trace's decision.

## 6. Configuring ParentBased + TraceIdRatioBased in the Java SDK

SDK configuration example:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)
        )
    )
    .build();
```

In this example:

- New traces without a parent are selected at a 10% ratio.
- Child spans of a sampled parent are recorded and sampled.
- Child spans of an unsampled parent are dropped per the default parent-based branch.
- The decision is applied at the time each span starts.

If using this SDK setup in an application, attach the provider to `OpenTelemetrySdk` and manage its lifecycle centrally. When the Java agent or Spring Boot starter already owns the SDK, configure sampling through the agent/starter mechanism instead of creating an extra standalone provider.

## 7. Configuration via Java Agent or SDK Autoconfigure

When using the Java agent or SDK autoconfigure, the sampler can be configured via environment variables:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Common sampler values:

| Value | Behavior |
| --- | --- |
| `always_on` | Selects all root traces |
| `always_off` | Drops all root traces |
| `traceidratio` | Selects root traces by ratio |
| `parentbased_always_on` | ParentBased with always-on root sampler |
| `parentbased_always_off` | ParentBased with always-off root sampler |
| `parentbased_traceidratio` | ParentBased with ratio-based root sampler |

Supported names and options should be checked against the Java agent/SDK version being deployed. `OTEL_TRACES_SAMPLER_ARG` is the argument for the corresponding sampler; for ratio samplers, the value is typically between 0 and 1.

Environment-based configuration example:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.05
```

This configuration targets a 5% rate for new root traces. Child spans will follow the parent's decision if context is propagated properly. Endpoint, protocol, and TLS must match the Collector receiver in the actual environment.

## 8. Sampling Decision and W3C Trace Context

W3C Trace Context carries trace ID, parent span ID, and trace flags via the `traceparent` header. The sampled flag indicates whether the trace context is marked as sampled.

Example header format:

```http
traceparent: 00-<trace-id>-<parent-span-id>-01
```

The last byte contains the trace flags; the sampled bit is enabled in the example above. If the parent is not sampled, the corresponding flags value will not have that bit set.

When service A calls service B:

1. Service A creates or receives a trace context.
2. The Sampler decides the root span if there is no parent.
3. HTTP instrumentation injects trace context into `traceparent`.
4. Service B extracts the context.
5. B's ParentBased Sampler reads the parent's decision and handles the child span accordingly.

Propagating trace context does not guarantee the backend has data if the trace was DROPped upstream. However, it still preserves trace context relationships so components can honor the sampling decision.

## 9. Initial Attributes and Sampler Limitations

A Sampler can receive attributes set before `startSpan()`. This is useful if the decision needs to be based on the operation type known at span creation.

Example:

```java
Span span = tracer.spanBuilder("order.submit")
    .setAttribute("order.channel", "partner")
    .setAttribute("operation.priority", "high")
    .startSpan();
```

A custom Sampler can inspect the span name, SpanKind, and initial attributes. However, keep policies simple, stable, and avoid passing sensitive data as sampler inputs.

A Sampler cannot rely on:

- HTTP response status that has not yet occurred.
- Exceptions that only occur during later processing.
- Final span duration.
- Attributes added after `startSpan()`.
- The outcome of a child span not yet created.

If you need to retain traces based on final errors, actual latency, or attributes only known after a request finishes, an SDK head sampler lacks sufficient information at decision time.

## 10. Head Sampling vs. Tail Sampling

Head sampling decides when a span starts. Tail sampling decides after the Collector has received sufficient trace data or after a configured waiting window.

| Criteria | Head sampling | Tail sampling |
| --- | --- | --- |
| Timing | When span starts in SDK | After Collector receives data |
| Usable information | Parent, Trace ID, name, kind, initial attributes | Outcome, errors, latency, and received span data |
| Load reduction before export | Yes | No; data already traveled to Collector |
| Keep error traces by final result | Not directly | Possible |
| Configuration location | SDK/Java agent | Collector processor |

For example, suppose you want 5% of normal traces while keeping all traces with errors or latency above a threshold. Head sampling cannot foresee the final outcome, so you may need to send an appropriate rate to the Collector and then apply tail sampling.

Tail sampling requires the Collector to receive all spans of the same trace. If spans of one trace are scattered across multiple Collector instances without trace-aware routing, tail sampling policies may evaluate on incomplete data.

A common design is head sampling at a rate broad enough to control load, followed by tail sampling to select important traces from the set that reached the Collector. Too low a head rate will drop traces before the tail sampler ever sees them.

## 11. Sampling and Cost

Sampling reduces the number of recorded and exported spans, thereby lowering network, storage, and query costs. However, sampling does not eliminate all instrumentation overhead:

- The agent may still execute library instrumentation hooks.
- The Sampler is still invoked when spans are created.
- API calls and Context operations still carry overhead.
- Metrics and logs do not automatically decrease with trace sampling.
- DROPped spans provide no detail for subsequent investigation.

When choosing a rate, consider:

- Request traffic and average spans per trace.
- Backend cost and retention duration.
- Importance of error traces or critical transactions.
- Ability to investigate rare incidents.
- Security requirements and retention policies.
- Impact on dashboards, SLOs, and percentile analysis.

Do not pick a rate based solely on a low-traffic period. Measure on representative traffic and account for peak load.

## 12. Verifying Sampler Behavior in an Application

You can verify sampler behavior with controlled scenarios:

1. Configure AlwaysOn in a test environment and verify root traces are recorded.
2. Configure AlwaysOff and verify spans are not exported.
3. Configure ParentBased + ratio with a low rate, send many requests, and observe the statistical rate.
4. Create a child span under a sampled parent and verify the child span is also sampled.
5. Create a child span under an unsampled parent and verify the decision is inherited.
6. Inspect the `traceparent` header between two services.
7. Change the rate and verify the configuration is picked up after restart/rollout.
8. Check exporter and Collector logs to distinguish an SDK DROP from a data transmission failure.

Do not judge a ratio from just a handful of requests. With small sample sizes, results can deviate noticeably from the configured ratio.

## 13. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Trace missing spans downstream | Lost propagation or each service sampling independently | Use ParentBased and check `traceparent` |
| Error trace does not appear | Head sampler already DROPped before error was known | Use tail sampling or increase head sampling |
| Actual rate differs from config in a short window | Small trace volume or uneven traffic | Measure over a larger dataset |
| Child span does not follow parent | Parent context not extracted or sampler is not parent-based | Check propagator and sampler |
| Attributes added after start do not affect sampling | Sampler already decided earlier | Set initial attributes on SpanBuilder or use tail sampling |
| Collector sees no traces | Spans DROPped, exporter error, or wrong endpoint | Check SDK decision, exporter, and receiver |
| Only partial trace visible | Some services do not propagate or sampler config is inconsistent | Check trace context across every hop |
| Traces disabled but metrics remain | Sampling applies only to the trace pipeline | Configure metrics exporter separately if needed |

When investigating missing traces, distinguish three situations: the Sampler DROPped the span; the span was sampled but the exporter failed to send it; the Collector received it but the pipeline/backend did not store or display it. These three situations require different remediation.

## 14. Sampler Configuration Checklist

- [ ] Define whether the goal is trace-level or operation-level sampling.
- [ ] Choose a root sampler suited to load and cost.
- [ ] Use ParentBased so child spans inherit the parent's decision.
- [ ] Configure the ratio via SDK or `OTEL_TRACES_SAMPLER_ARG`.
- [ ] Verify `traceparent` and cross-service propagation.
- [ ] Set attributes needed for head sampling before `startSpan()`.
- [ ] Do not rely on final errors or latency in a head sampler.
- [ ] Use tail sampling when decisions require information available after spans end.
- [ ] Route spans of the same trace to the same tail-sampling Collector.
- [ ] Evaluate impacts on traces, metrics, and logs separately.
- [ ] Verify ratios over sufficiently large traffic.
- [ ] Monitor exporter and Collector errors to distinguish sampling from data loss.

The Sampler is an early decision point in the trace SDK. When configured with ParentBased and an appropriate root sampler, Java/Spring Boot applications can control the volume of recorded traces while keeping child spans consistent across services. Understanding the `startSpan()` timing, the three SamplingDecision types, and the limits of available information helps you choose the right head or tail sampling approach for your observability goals.
