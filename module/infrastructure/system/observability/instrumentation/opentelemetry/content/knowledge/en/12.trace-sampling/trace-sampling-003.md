# AlwaysOn, AlwaysOff, and TraceIdRatioBased

## Learning Objectives

After this lesson, learners can:

- Explain what sampling is and why the SDK needs to decide whether to record a span.
- Distinguish `AlwaysOn`, `AlwaysOff`, and `TraceIdRatioBased` in OpenTelemetry Java.
- Choose a sampler based on environment goals, traffic, cost, and investigation needs.
- Use `ParentBased` to keep sampling decisions consistent across service boundaries.
- Configure samplers using the Java SDK or environment variables in the Java agent/SDK autoconfigure.
- Test sampling, distinguish dropped spans from propagation/export errors, and recognize the limits of head sampling.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. When an application handles many requests and creates many spans per request, recording every trace can increase CPU, bandwidth, storage, and query costs. Sampling helps the SDK select which traces are recorded and exported.

OpenTelemetry Java provides basic samplers such as `AlwaysOn`, `AlwaysOff`, and `TraceIdRatioBased`. They decide at the moment a span is created. In multi-service applications, samplers must also coordinate with remote parents so services do not make conflicting decisions for the same trace. Therefore, it is necessary to understand each sampler individually and how to wrap them with `ParentBased`.

## 1. Sampling in Tracing

Sampling is the mechanism that decides which spans/traces are recorded for processing and export. In the SDK, the sampler is invoked when creating a span. The result affects whether the span is recorded and the sampled flag in `SpanContext`.

Main objectives:

- Reduce the volume of telemetry that needs to be processed and stored.
- Retain enough data to detect latency, errors, and anomalous behavior.
- Maintain trace relationships across services.
- Balance investigatability with operational cost.

The samplers in this lesson are **head samplers**: the decision is made when the span starts, before knowing the final outcome of the request. They cannot rely on exceptions or overall trace latency if that information only emerges after the span has started.

### 1.1. Sampling Applies to Traces

The OpenTelemetry SDK sampler controls trace recording. It does not automatically reduce metrics or logs. Metrics have their own data controls and cardinality management; logs have their own severity levels, filters, and pipelines. If you want to reduce overall observability cost, design policies for each signal.

### 1.2. Sampling Decisions and SpanContext

A span can have a valid context even if the SDK does not record that span. When a trace is not sampled, `SpanContext` can still carry a trace ID, span ID, and an unset sampled flag so context continues propagating downstream.

Therefore:

- `SpanContext.isValid()` answers whether the context has valid trace/span IDs.
- `SpanContext.getTraceFlags().isSampled()` indicates whether the sampled flag is enabled.
- `Span.isRecording()` indicates whether the current span is recording data.

Do not use `isValid()` alone to conclude a span was exported. Also do not conclude propagation is broken simply because a span is missing from the backend.

## 2. The Three Basic Samplers

| Sampler | Decision | Typical Use Case | Main Risk |
|---|---|---|---|
| `AlwaysOn` | Records and samples every span | Development, testing, or small low-traffic systems | Cost and volume grow rapidly under heavy load. |
| `AlwaysOff` | Records no spans | Temporarily disabling tracing, tests without traces, or restricted environments | Loss of trace investigatability if accidentally enabled in production. |
| `TraceIdRatioBased(r)` | Samples a fraction of traces based on trace ID | Production needing ratio-based volume limits | May miss rare error requests; requires monitoring rates and data budgets. |

These samplers can be created with the OpenTelemetry Java SDK:

```java
Sampler.alwaysOn();
Sampler.alwaysOff();
Sampler.traceIdRatioBased(0.10);
```

The argument to `traceIdRatioBased` is between `0.0` and `1.0`. A value of `0.0` selects no traces by ratio; `1.0` selects all traces by ratio. A value of `0.10` targets approximately 10% of traces over a large set, not exactly one selected request out of every 10 arbitrary requests.

## 3. AlwaysOn

`AlwaysOn` always returns a decision to record and sample the span. This is the simple choice when you need visibility into entire traces.

### 3.1. How It Works

When the SDK creates a span, `AlwaysOn` selects that span to be recorded and marked sampled. If all services use compatible configurations, traces can be collected completely from initial steps down to dependencies.

### 3.2. Configuration in the Java SDK

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.alwaysOn())
    // Add span processor and exporter for the environment.
    .build();
```

This snippet configures only the sampler; the application still needs to configure the Resource, span processor, exporter, and provider lifecycle.

### 3.3. When Should It Be Used?

`AlwaysOn` is useful in development or integration tests when you need to observe every step of a flow. It can also fit very low-traffic services with a clear telemetry budget.

In high-traffic production, `AlwaysOn` can substantially increase span volume, Collector queue usage, and backend costs. Evaluate actual load before enabling it system-wide.

## 4. AlwaysOff

`AlwaysOff` always refuses to record spans. This is a way to turn off trace recording in the SDK via the sampler.

### 4.1. How It Works

Spans are created as non-recording spans. The SDK does not collect attributes/events for export as a sampled span. However, context can still exist to propagate trace identity across service boundaries; the sampled flag will remain off.

This point is important: `AlwaysOff` does not mean deleting the entire Context or blocking HTTP requests. It controls trace recording. Business requests still execute normally if the application does not depend on spans recording.

### 4.2. Configuration in the Java SDK

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.alwaysOff())
    .build();
```

### 4.3. When Should It Be Used?

`AlwaysOff` can be used in tests that do not check traces, or to temporarily turn off trace recording as an operational decision. Before using it in production, confirm this is intentional and have configuration alerts in place to avoid losing investigatability.

Do not use `AlwaysOff` as a workaround for a failing exporter. If the Collector or backend has an outage, turning the sampler off only causes further data loss instead of fixing the pipeline.

## 5. TraceIdRatioBased

`TraceIdRatioBased` selects traces based on the trace ID at a configured ratio. The decision is deterministic per trace ID, so the same trace ID produces consistent sampling results when SDKs share the same rule and ratio.

### 5.1. Meaning of the Ratio

Examples:

| Ratio | Approximate Target | Interpretation |
|---:|---:|---|
| `0.01` | 1% of traces | Keep a small sample to observe high volume. |
| `0.05` | 5% of traces | Keep more data when budget permits. |
| `0.10` | 10% of traces | Illustrative rate for moderate-traffic environments. |
| `0.25` | 25% of traces | Keep a quarter of traces based on ID decisions. |
| `1.00` | 100% of traces | Equivalent to selecting all by ratio. |

This is an expected rate over a sufficiently large number of traces. With low traffic or in a short time window, the actual count of traces can deviate noticeably from the target ratio.

### 5.2. Configuration in the Java SDK

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(Sampler.traceIdRatioBased(0.10))
    .build();
```

The ratio should be configured per environment and budget. Do not vary it arbitrarily across services within the same trace, as this can produce fragmented traces or make comparisons difficult.

### 5.3. Determinism by Trace ID

The sampler uses the trace ID rather than flipping a new coin for every span. Therefore, the decision is stable for the same trace ID and does not depend on the span name or attributes added later.

This avoids cases where spans in a trace are independently selected at random. However, when receiving a remote parent, the parent decision still needs to be handled explicitly; `ParentBased` is the standard wrapper used to preserve sampling relationships across boundaries.

## 6. ParentBased and Cross-Service Sampling

In a multi-service system, a service may receive context from upstream. If upstream already decided to sample or drop the trace, downstream should honor that decision so the trace is not broken into fragments.

`ParentBased` is a sampler wrapper that applies decisions according to the parent state:

- If there is no parent, use the configured root sampler, such as `TraceIdRatioBased`.
- If the parent is sampled, continue sampling the child span.
- If the parent is not sampled, typically drop the child span via the corresponding parent-based branch.

As a result, the root sampler decides the ratio for new traces starting at the service; downstream services follow the decision propagated via W3C Trace Context.

### 6.1. Configuring ParentBased with TraceIdRatioBased

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)))
    .build();
```

This example sets a 10% rate for root traces. When an incoming request arrives from an upstream service with a valid parent, `ParentBased` handles the new span according to the parent's sampling status. API names may differ on very old SDK versions; keep OpenTelemetry API/SDK versions aligned in dependency management.

### 6.2. Why Not Just Use TraceIdRatioBased Everywhere?

If each service decides sampling independently without checking the parent, the configuration can fragment traces when services use different ratios or policies. `ParentBased` makes it explicit that the root decision is passed down to child spans, while the root sampler is responsible for selecting new traces.

For an unsampled remote parent, downstream usually continues not to sample. If the system has a trust boundary that does not accept remote sampled flags, handle it at ingress with a dedicated policy; do not use the sampler as an authentication mechanism.

## 7. Configuration via Java Agent and SDK Autoconfigure

The OpenTelemetry Java agent and SDK autoconfigure support configuring samplers via environment variables. Two primary variables:

- `OTEL_TRACES_SAMPLER`: sampler name.
- `OTEL_TRACES_SAMPLER_ARG`: argument for samplers requiring a parameter, such as a ratio.

AlwaysOn example:

```bash
OTEL_TRACES_SAMPLER=always_on
```

AlwaysOff example:

```bash
OTEL_TRACES_SAMPLER=always_off
```

TraceIdRatioBased 10% example:

```bash
OTEL_TRACES_SAMPLER=traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

ParentBased with TraceIdRatioBased root example:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Supported sampler values depend on the agent/SDK autoconfigure version. Check the documentation for your deployed version and verify that environment variables are actually being read. A manually configured SDK builder does not automatically apply all `OTEL_*` variables if the application does not use autoconfigure.

### 7.1. Java Agent Execution Example

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

This example uses an internal Collector and gRPC for illustration. Production requires appropriate endpoints, TLS, authentication, and network policies. Sampler configuration does not replace exporter configuration.

## 8. Choosing a Sampler by Environment

| Environment | Candidate Choice | Reason |
|---|---|---|
| Local development | `AlwaysOn` | Easy to observe the entire flow while debugging. |
| Unit tests not checking telemetry | `AlwaysOff` or dedicated test SDK | Avoids generating unnecessary data. |
| Integration tests verifying traces | `AlwaysOn` or deterministic sampler | Stable and easy-to-verify test results. |
| Staging | `AlwaysOn` under low load or suitable ratio | Fuller visibility before production. |
| High-traffic production | `ParentBased(TraceIdRatioBased(r))` | Controls volume and keeps decisions consistent across services. |
| Operational pause on trace recording | `AlwaysOff` | Intentionally disables trace recording, accompanied by alerts. |

There is no single right ratio for all systems. Base it on request rate, average spans per trace, span size, retention, Collector capacity, and backend cost.

## 9. Estimating Volume and Cost

An initial estimation method:

```text
sampled traces / second
    ≈ incoming requests / second × sampling ratio

spans / second
    ≈ sampled traces / second × average spans per trace
```

For example, assuming a service receives 500 requests/second, a ratio of 0.05, and an average of 12 spans per trace:

```text
sampled traces / second ≈ 500 × 0.05 = 25
spans / second ≈ 25 × 12 = 300
```

This is a simplified estimate. It does not account for background traces, retries, multiple ingresses, span links, uneven traffic, payload sizes, or span count variations by request type. Use real metrics from the Collector/backend to tune the ratio.

### 9.1. Limitations of Fixed Ratios

`TraceIdRatioBased` does not know whether a trace will fail or be slow before deciding. A rare error can fall into the dropped group. If investigation requirements demand keeping error or high-latency traces, consider Collector tail sampling or another suitable sampling policy. Attributes added only after the span starts cannot control a head sampler that has already decided.

### 9.2. Monitoring Sampling Effectiveness

Monitor:

- Incoming request count and sampled trace rate.
- Spans/second and exported payload size.
- Collector queues, memory, retries, and export failures.
- Storage capacity, retention, and query cost.
- Visibility into rare errors and critical business flows.

If the ratio increases while the Collector queue is already saturated, increasing sampling further can make things worse. Adjust pipeline capacity and data budget together.

## 10. Sampling, Propagation, and Trust Boundaries

Samplers and propagators solve two different problems:

- Propagators carry trace context across HTTP/RPC/messaging.
- Samplers decide whether a span is recorded.

An unsampled trace can still propagate `traceparent` with the sampled flag off. Downstream `ParentBased` can honor that decision. However, remote context from a public client is not automatically trustworthy just because the header is well-formed.

At ingress, an organization must decide whether to accept remote parents and sampled flags. For sources outside the trust domain, you can start a new trace so the internal sampler decides, or apply a policy at the gateway. Do not use trace flags to grant permissions or replace authentication.

## 11. Testing the Three Samplers

Tests should verify sampler decisions and span outcomes rather than merely checking whether the backend has data.

### 11.1. Testing AlwaysOn

- Create a span with `AlwaysOn`.
- Verify the span is recording and sampled.
- Verify the span processor/exporter receives the span after it ends.

### 11.2. Testing AlwaysOff

- Create a span with `AlwaysOff`.
- Verify the span is not recording and the sampled flag is off.
- Verify the request still executes normally.
- Check that context can still be propagated if instrumentation continues injecting trace context.

### 11.3. Testing TraceIdRatioBased

- Use fixed trace IDs in tests so decisions are reproducible.
- Verify ratio `0.0` samples nothing and ratio `1.0` samples all root traces per the sampler.
- For intermediate ratios, test many trace IDs and evaluate the statistical rate; do not expect a small batch to match the exact percentage.
- Verify the same trace ID yields a stable decision.

### 11.4. Testing ParentBased

- Create a root span and verify the root sampler applies the ratio.
- Create a child from a sampled parent and verify the child follows the parent decision.
- Create a child from an unsampled parent and verify the corresponding parent-based branch.
- Propagate context across two test services to verify traces are not fragmented due to mismatched sampler configurations.

### 11.5. Testing Environment Configuration

Run the application with the Java agent using `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`. Verify the agent reads the configuration via sampler behavior and appropriate diagnostic logs. Do not check only whether the variables exist in the process environment.

## 12. Common Pitfalls

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No spans at all | `AlwaysOff`, ratio 0, misconfigured sampler, or exporter error. | Check `isRecording()`, sampled flag, sampler config, and exporter. |
| Trace has spans in only one service | Downstream service uses a sampler that ignores parent or propagation was lost. | Check ParentBased, remote context, and `traceparent`. |
| Trace count lower than expected ratio over a short period | Small sample traffic or uneven trace ID distribution in observation window. | Evaluate over a longer period and larger trace count. |
| Sudden volume spike | Ratio changed, `AlwaysOn` enabled, or multiple SDKs/agents exporting simultaneously. | Check each deployment's configuration and exporter ownership. |
| Unable to retain rare error traces | Head sampling dropped the trace before error was known. | Consider tail sampling or an appropriate priority policy. |
| Metrics/logs remain high despite trace reduction | Trace sampler does not control other signals. | Configure metrics/logs separately. |
| Environment variables have no effect | Manual SDK builder does not use autoconfigure or wrong sampler name. | Check SDK initialization method and supported version. |

## 13. Sampler Rollout Workflow

1. **Measure current traffic.** Collect request rate, spans per trace, and span size.
2. **Define the budget.** Choose an operable telemetry volume and retention period.
3. **Select the root sampler.** Use `AlwaysOn` when full visibility is needed and load is low; use `TraceIdRatioBased` when limiting volume.
4. **Wrap with ParentBased.** In distributed systems, honor the parent's sampling decision within the same trust domain.
5. **Configure in the right place.** Use the Java SDK builder or Java agent/SDK autoconfigure; avoid assuming all environment variables take effect automatically.
6. **Test multiple parent states.** Include local root, remote sampled, and remote not sampled.
7. **Observe the pipeline.** Monitor Collector queues, exporter failures, volume, and backend costs.
8. **Evaluate missed traces.** If keeping error/slow traces is required, consider tail sampling or advanced policies.

## 14. Common Misconceptions

- **AlwaysOn only enables export and has no cost impact.** It causes every span to be recorded and sampled, so volume can grow rapidly.
- **AlwaysOff wipes all trace context.** The span is not recorded, but context can still be valid and propagated.
- **TraceIdRatioBased flips a separate coin for every span.** The decision is based on the trace ID for determinism.
- **A 10% ratio guarantees exactly 10 out of every 100 requests.** It is a statistical target rate over a sufficiently large set.
- **TraceIdRatioBased handles all remote parents by itself.** Use ParentBased to express parent-following policy explicitly.
- **Sampling traces also reduces metrics and logs.** Each signal requires its own policy.
- **A head sampler can keep a trace only after seeing an error.** Head sampling decisions occur when the span starts; tail sampling evaluates traces afterward.
- **Seeing no spans means the exporter is broken.** The sampler may have dropped the span; check the decision before investigating the pipeline.

## 15. Self-Assessment Checklist

- [ ] I can explain what sampling is and when the sampler makes its decision.
- [ ] I can distinguish `AlwaysOn`, `AlwaysOff`, and `TraceIdRatioBased`.
- [ ] I understand a ratio is a target rate based on trace ID, not an exact per-batch quota.
- [ ] I know `AlwaysOff` does not mean removing Context propagation.
- [ ] I use `ParentBased` to preserve sampling decisions across services.
- [ ] I can configure samplers via the Java SDK or `OTEL_TRACES_SAMPLER`.
- [ ] I distinguish trace sampling from metrics/logs policies.
- [ ] I know the limitations of head sampling and when tail sampling is needed.
- [ ] I test local root, remote sampled, and remote not sampled states.
- [ ] I monitor volume, Collector queues, and costs after deployment.

## Conclusion

`AlwaysOn` records every span, `AlwaysOff` records no spans, and `TraceIdRatioBased` selects traces at a deterministic ratio based on trace ID. These samplers provide simple choices for different observability needs and budgets. In distributed Java/Spring Boot systems, define a root sampling policy and use `ParentBased` so downstream services honor the parent's decision within the same trust domain. Remember that samplers control traces, not metrics or logs; head sampling decides early and therefore cannot know in advance which traces will fail or be slow. Configure the sampler in the right place, test both sampled and unsampled parent states, and monitor actual volume at the Collector/backend to balance investigatability with operational cost.
