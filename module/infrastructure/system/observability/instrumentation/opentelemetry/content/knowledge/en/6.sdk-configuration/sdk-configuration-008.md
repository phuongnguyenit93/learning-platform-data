# Configuring Propagators, Samplers, and Sampling Arguments

In multi-service Java/Spring Boot systems, a request typically traverses HTTP clients, servers, databases, and message brokers. For a trace to capture the full journey, each service must pass trace context to the next service. At the same time, the system must decide which traces to record to balance diagnostic visibility against storage and processing costs.

OpenTelemetry handles these two concerns with separate mechanisms: a **propagator** carries context across process boundaries; a **sampler** decides which spans are recorded. Propagators link spans belonging to the same request into a single trace. Samplers control how many traces are retained. Configuring both properly prevents broken traces, inconsistent sampling decisions across services, and accidental propagation of sensitive data.

## 1. Distinguishing Propagation and Sampling

Propagation and sampling are often configured side by side, yet they solve two distinct problems:

| Mechanism | Question | Core Components | Outcome |
|---|---|---|---|
| Context propagation | Which trace and parent span does the current request belong to? | `Context`, `TextMapPropagator`, carriers like HTTP headers | Receiving service restores trace context to continue the trace |
| Sampling | Should this span/trace be recorded and exported? | `Sampler` in SDK or sampling processor in Collector | Decides to keep, drop, or record the span per policy |

A propagator does not decide whether a span is sampled. It serializes the current context, which may contain a sampled flag inside the trace context. The sampler reads the parent context when starting a new span to make an appropriate decision. Likewise, a sampler does not transmit trace IDs over HTTP; that is handled by propagators and instrumentation.

```mermaid
flowchart LR
    A[Service A: server span] --> B[Current Context]
    B --> C[Propagator inject]
    C --> D[HTTP headers]
    D --> E[Propagator extract]
    E --> F[Service B: parent context]
    F --> G[Sampler decides new span]
    G --> H[Child span recorded or dropped]
```

## 2. Where Is Context Propagated?

`Context` is the container carrying metadata alongside execution flow. In tracing, context can hold the active span, as well as baggage and other context values. When a request crosses a process boundary, values to propagate are encoded into a **carrier** — such as HTTP headers, gRPC metadata, or message headers.

The flow consists of two operations:

1. **Inject**: the sending service reads the current context and the propagator writes the values into the carrier.
2. **Extract**: the receiving service reads the carrier and restores the context so subsequent spans link to the prior trace.

For HTTP, the Java agent or supported framework instrumentation typically injects context into outgoing requests and extracts context from incoming requests automatically. Manual code is needed only when using custom transports, custom carriers, or uninstrumented frameworks.

## 3. W3C Trace Context and Baggage

### W3C Trace Context

W3C Trace Context is the standard format for passing tracing metadata across services. Two common headers are:

- `traceparent`: carries format version, trace ID, parent span ID, and trace flags. Trace flags include the sampled flag indicating the propagated sampling state.
- `tracestate`: carries vendor-specific supplemental state, allowing participating tracing systems to maintain compatible state.

Illustrative `traceparent` header:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example, trace ID identifies the entire trace, parent span ID identifies the span in the sending service, and flag `01` indicates the sampled flag is enabled. The receiving service adopts that trace ID and starts a new span whose parent is the propagated span. Never manually fabricate trace IDs or assemble header strings by hand; let the propagator validate formats and perform inject/extract.

### Baggage

Baggage is a set of key-value pairs that can be propagated alongside context across multiple services. It is useful for cross-service metadata such as customer tier or workflow variant when genuinely needed across components.

Baggage differs from span attributes: baggage is designed for cross-service propagation, while span attributes describe a specific span. Propagating baggage does not automatically turn every baggage entry into a span attribute or metric attribute. To record a value on a span, instrumentation code must explicitly read it and set the corresponding attribute.

Never put tokens, passwords, payment data, emails, or personal information into baggage. Its values can traverse multiple services and trust boundaries. Use an allowlist of permitted keys, enforce size limits, validate values, and strip unnecessary metadata before sending externally.

## 4. Configuring Propagators in Java/Spring Boot

With the OpenTelemetry Java agent or SDK autoconfigure, propagators can be set via environment variable:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

This selects W3C Trace Context and W3C Baggage. Verify the exact configuration names and supported values against your Java agent/SDK version. When frameworks are auto-instrumented, the agent generally applies the configured propagators to HTTP and other supported transports.

When building the SDK manually, configure a composite propagator in Java:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.baggage.propagation.W3CBaggagePropagator;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.propagation.ContextPropagators;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.sdk.OpenTelemetrySdk;

TextMapPropagator textMapPropagator = TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance());

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setPropagators(ContextPropagators.create(textMapPropagator))
        .build();
```

This snippet demonstrates propagator configuration only; the application still needs a tracer provider, meter provider, log pipeline, and appropriate exporters before production use. If the SDK is managed by the Java agent or a Spring Boot starter, use that integration's configuration rather than registering a competing global SDK.

## 5. Injecting and Extracting Context with a Custom Carrier

The following example uses `Map<String, String>` to illustrate a carrier. In a real application, the setter/getter must operate on HTTP headers or the transport's metadata; the map simply makes both inject and extract directions clear.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.HashMap;
import java.util.Map;

public final class HeaderPropagation {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    private static final TextMapGetter<Map<String, String>> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(Map<String, String> carrier) {
                    return carrier.keySet();
                }

                @Override
                public String get(Map<String, String> carrier, String key) {
                    return carrier.get(key);
                }
            };

    public static Map<String, String> outgoingHeaders(OpenTelemetry otel) {
        TextMapPropagator propagator = otel.getPropagators()
                .getTextMapPropagator();
        Map<String, String> headers = new HashMap<>();
        propagator.inject(Context.current(), headers, SETTER);
        return headers;
    }

    public static void handleIncoming(
            OpenTelemetry otel,
            Map<String, String> incomingHeaders) {
        TextMapPropagator propagator = otel.getPropagators()
                .getTextMapPropagator();
        Context extracted = propagator.extract(
                Context.current(), incomingHeaders, GETTER);

        try (Scope scope = extracted.makeCurrent()) {
            // Handle request; new spans will inherit the extracted context.
        }
    }
}
```

When extracting, the propagator returns a new context based on the passed-in root context. Make that context current within the request-handling scope so spans created inside inherit the parent. Always close `Scope` to restore the previous context, especially when using thread pools.

For HTTP headers, header names are case-insensitive per protocol; real carriers must respect this behavior. Do not use the example map above as a production HTTP implementation if its storage fails to handle transport header rules properly.

## 6. Samplers Decide Which Spans Are Recorded

A sampler is an SDK component invoked when a new span begins. It examines information available at span creation — such as parent context, span name, span kind, and initial attributes — and returns a sampling decision.

Common options include:

| Sampler | Behavior | Use Case |
|---|---|---|
| `always_on` | Sample every new trace/span evaluated by the sampler | Local or low-traffic environments needing full visibility |
| `always_off` | Do not sample new spans | Intentionally disabling tracing in a specific environment |
| `traceidratio` | Select a fraction of traces based on trace ID | Reduce trace volume at a deterministic ratio |
| `parentbased_always_on` | Follow parent decision; root traces are sampled | Keep cross-service consistency while sampling all root traces |
| `parentbased_always_off` | Follow parent; root traces are not sampled | Default tracing-off policy |
| `parentbased_traceidratio` | Follow parent; apply ratio to root traces | Common choice for distributed sampling at a controlled ratio |

### Parent-Based Sampling

In multi-service architectures, a parent-based sampler is typically the safest way to preserve consistency. If the parent span is sampled, child spans are sampled; if the parent span is not sampled, child spans inherit that decision. Only for root traces without a parent does the root sampler make a fresh decision.

For example, `parentbased_traceidratio` applies a trace ID ratio sampler to root traces, and downstream services inherit the sampled state from parent context. This prevents spans within the same trace from making independent ratio decisions and fragmenting traces.

### Trace ID Ratio Sampling

`traceidratio` selects traces based on trace ID rather than rolling an independent random choice per span. Because the trace ID stays constant across a trace, components configured with the same ratio achieve more consistent decisions. The ratio is a target probability, not an exact guarantee that every time window retains that exact percentage.

A ratio of `0.10` targets sampling roughly 10% of root traces. `0.0` samples no root traces; `1.0` samples all root traces. Factor in traffic, span size, backend cost, and investigation needs when choosing the ratio.

## 7. Configuring Samplers and Sampling Arguments

With the Java agent or SDK autoconfigure, samplers can be configured via environment variables:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

`OTEL_TRACES_SAMPLER` selects the sampler type. `OTEL_TRACES_SAMPLER_ARG` passes the argument to the chosen sampler; for `traceidratio` or `parentbased_traceidratio`, this is a ratio between `0.0` and `1.0`. The argument does not mean the same thing for every sampler, so consult configuration docs for your Java agent/SDK version.

Common configurations:

| Goal | `OTEL_TRACES_SAMPLER` | `OTEL_TRACES_SAMPLER_ARG` |
|---|---|---|
| Keep all root traces | `parentbased_always_on` | Not needed |
| Drop all root traces | `parentbased_always_off` | Not needed |
| Sample ~10% of root traces and follow parent | `parentbased_traceidratio` | `0.10` |
| Sample ~25% of root traces and follow parent | `parentbased_traceidratio` | `0.25` |

When configuring the SDK in Java, set the sampler directly on `SdkTracerProvider`:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(Sampler.parentBased(
                Sampler.traceIdRatioBased(0.10)))
        .build();
```

In this example, `0.10` applies to root traces; spans with a parent obey the parent's sampling state. With manual SDK setup, attach this provider to `OpenTelemetrySdk` and manage provider lifecycle in the application. Avoid configuring conflicting samplers at multiple layers without clearly defining which layer owns the decision.

## 8. Head Sampling vs. Tail Sampling

SDK samplers typically perform **head sampling**: the decision is made when the span starts, before the full outcome of the request is known. This is lightweight and scalable because most traces are dropped early, reducing transport volume.

**Tail sampling** decides after the Collector receives spans of a trace and can inspect more complete results, such as retaining traces with errors or high latency. Tail sampling is useful when prioritizing anomalous requests that random head sampling might drop.

| Criterion | Head Sampling in SDK | Tail Sampling in Collector |
|---|---|---|
| Decision timing | When the span starts | After the Collector receives the trace's spans |
| Decision inputs | Parent context and data present at span start | Final status, errors, latency, and collected attributes |
| Transport cost | Can drop early in the application | Must transport spans to the Collector for evaluation |
| Distribution requirement | Parent-based propagates decisions | Spans of the same trace must reach the same tail-sampling processor |

When using tail sampling, head sampling must not drop spans that the Collector needs to evaluate. Configure SDK samplers to send sufficient data per design, deploy Collectors appropriately, and route by trace ID so spans of the same trace are processed together. Tail sampling requires memory and resources to buffer trace state during the wait window; tuning timeouts, memory limits, and fallback policies is operationally critical.

## 9. Samplers Only See Attributes Present at Span Creation

Head sampling decisions are made when `startSpan()` is called. Attributes added afterward via `span.setAttribute(...)` cannot retroactively change the decision already made.

For instance, if a sampler relies on request type, pass that attribute into `SpanBuilder` before `startSpan()`:

```java
Span span = tracer.spanBuilder("orders.process")
        .setAttribute("order.priority", "high")
        .startSpan();
```

Not every built-in sampler uses such attributes in its decision; you need a sampler with corresponding logic for attribute-based policies. For conditions known only after the request finishes, tail sampling is usually a better fit.

Do not place sensitive data into attributes merely to drive sampling. Sampling decisions are not a security control, and the data may already be recorded or transmitted elsewhere.

## 10. Propagation Across Async Tasks and Message Brokers

Context does not automatically follow every thread or message. When using executors, callbacks, or message brokers, ensure context crosses each boundary properly:

- For async Java tasks, use OpenTelemetry context propagation wrappers or compatible instrumentation for tasks/callbacks.
- For message producers, inject context into message headers before sending.
- For message consumers, extract context from headers before processing and make it current within the consumer scope.
- For batch consumers handling messages from multiple traces, you may need a new span with `links` to the source contexts rather than forcing all messages into a single parent-child tree.

Never store a `Context` in a shared static variable across requests. Doing so can leak one request's context into another request when thread pools are used.

## 11. Diagnosing Propagation and Sampling Issues

| Symptom | Possible Cause | Check |
|---|---|---|
| Each service creates a different trace ID | Headers not injected/extracted or inconsistent propagators | Check `traceparent`, `OTEL_PROPAGATORS`, HTTP instrumentation, and carrier |
| Same trace ID but broken parent-child | Context not made current or lost across async boundary | Check `Scope`, executor wrappers, and extract order before creating spans |
| Spans have differing sampled flags | Non-parent-based sampler or lost parent context | Check sampler, remote parent, and trace flags in `traceparent` |
| No traces seen in backend | `always_off` sampler, ratio 0, unconfigured SDK, or exporter error | Check sampler/arg, SDK provider, exporter, and Collector pipeline |
| Error traces not retained | Head sampling dropped traces before outcome was known | Consider tail sampling and ensure Collector receives spans |
| Baggage missing in receiving service | Baggage propagator not configured or carrier stripped | Check `OTEL_PROPAGATORS`, `baggage` header, and allowlist |
| Baggage present in context but missing on span | Baggage does not automatically become span attributes | Explicitly read needed values and attach to spans if appropriate |

When investigating, check each boundary in order: active context in sending service, headers after inject, headers arriving at receiving service, context after extract, parent of the new span, sampler decision, and finally exporter/Collector. Avoid tuning samplers before confirming propagation works, because both issues can produce similar symptoms.

## Configuration Checklist

- [ ] Use W3C Trace Context for trace ID, parent span ID, and trace flags.
- [ ] Configure baggage only when there is a safe need to propagate metadata.
- [ ] Services agree on propagators and inject/extract behavior.
- [ ] Context is preserved across HTTP, executors, callbacks, and message brokers.
- [ ] Use a parent-based sampler so spans inherit parent decisions.
- [ ] Pick trace ID ratio based on traffic and investigation needs; document the sampler argument's meaning.
- [ ] Do not expect attributes set after `startSpan()` to alter head sampling decisions.
- [ ] If using tail sampling, ensure the Collector receives all spans and routes the same trace to the same processor.
- [ ] Keep secrets and personal data out of baggage and restrict keys with an allowlist.
- [ ] Check propagation, sampling, and export separately when diagnosing missing traces.

Propagators and samplers complement each other to preserve cross-service traces while controlling recorded data volume. Propagators maintain context relationships across transport boundaries; samplers govern which span data is retained per policy. With W3C propagation, parent-based sampling, and an appropriate ratio, Java/Spring Boot applications can produce consistent traces while keeping observability costs under control.
