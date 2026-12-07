# Preserving Linked Context When a Span Is Not Exported

In a distributed system, not every span is recorded and sent to the backend. A sampler may decide to drop a trace to reduce cost, or a span may be created and then lost during export. Even when a span does not appear in observability data, downstream services may still need to know the trace context of the preceding operation to preserve causality and propagate context onward.

The key point is that **`SpanContext` and recorded span data are two different things**. A non-recording span can still carry a valid `trace_id`, `span_id`, and trace flags. Propagators can continue passing that context through HTTP or message headers. When a new trace must be started for decoupled work, the application can also create a new span and link it to the source `SpanContext` via a span link, even if the source span is not exported.

## Distinguishing Context, Recording, and Export

When a span is created, three aspects must be separated:

1. **SpanContext:** the span's identity comprising Trace ID, Span ID, trace flags, and trace state. A valid context enables linking operations and propagating identity across service boundaries.
2. **Recording:** whether the span collects attributes, events, status, and lifecycle changes. The sampler decides this when the span starts.
3. **Export:** whether recorded span data is delivered to the Collector/backend and stored. Export can fail after a span was already recorded and selected for sampling.

Therefore, "the span does not appear in the backend" can have multiple causes. The sampler may have dropped the span from the start; the SDK may have recorded without sampling for export; the exporter may have failed; queues may have filled; the Collector or backend may have discarded the data. These cases are not equivalent and must be diagnosed separately.

| State | Can SpanContext be valid? | Is it recording? | Sent to backend? |
| --- | --- | --- | --- |
| Sampler decides DROP | Yes | No | No |
| Sampler decides RECORD_ONLY | Yes | Yes | Not per SDK sampling decision |
| Sampler decides RECORD_AND_SAMPLE | Yes | Yes | Yes, if export pipeline succeeds |
| Sampled but exporter/Collector fails | Yes | Yes | May not reach backend |

A span dropped by sampling can still provide context to child spans or downstream calls. Conversely, if a span was sampled yet the exporter failed, the sampled flag may remain `1` when context is propagated; downstream services may continue recording via a parent-based sampler even though the parent span is absent from the backend. This is why sampling decisions must be distinguished from data transport errors.

## Trace Flags in W3C Trace Context

When propagating traces over HTTP, W3C Trace Context uses the `traceparent` header. The header contains version, Trace ID, Parent ID, and trace flags. The sampled bit in trace flags expresses the propagated sampling decision:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
```

In the example, the trailing flags field is `00`, meaning the sampled flag is not enabled. If flags are `01`, the sampled flag is enabled. Downstream services can use this information to decide whether to record/export subsequent spans, depending on their configured sampler.

The sampled flag does not mean the backend definitely has the span stored. It represents the sampling decision in the trace context. A sampled span can still be lost due to network, queue, or exporter errors. Similarly, a sampled flag of `0` does not mean the trace context is invalid; Trace ID and Span ID can still be propagated to maintain correlation.

Do not manually edit trace flags or hand-craft `traceparent` strings. Use OpenTelemetry propagators to inject/extract per specification to avoid malformed headers or losing trace state.

## Sampler Decides Which Spans Are Recorded and Sampled

The OpenTelemetry SDK provides samplers to decide how a span is handled as soon as it starts. Common decisions in the Java SDK are:

- **DROP:** do not record the span and do not sample for export. The SDK can still create a non-recording span carrying `SpanContext` so context propagation keeps working.
- **RECORD_ONLY:** record the span to collect data in-process, but do not mark the span as sampled for export under this decision.
- **RECORD_AND_SAMPLE:** record the span and mark it sampled so the SDK sends the data into the export pipeline.

The sampler is called at span start; head sampling decisions cannot rely on errors or durations that appear only at the end of the span. When the sampler chooses DROP, calls to `setAttribute`, `addEvent`, or `recordException` on the non-recording span do not create exported span data, yet code can still use the span's context for propagation.

## ParentBased Sampling Preserves the Root Trace's Decision

In multi-service systems, a `ParentBased` sampler is commonly used so downstream spans follow the parent's sampling decision. If the parent is sampled, child spans continue to be sampled; if the parent is not sampled, child spans are usually dropped as well. This prevents services from deciding independently and producing traces with only a few disconnected spans.

Java SDK configuration example using a 10% ratio for root traces and `ParentBased` for spans with a parent:

```java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(
                Sampler.parentBased(
                        Sampler.traceIdRatioBased(0.10)))
        .build();
```

In the example, root spans are selected by ratio based on Trace ID. Spans with a parent inherit the sampling decision from the corresponding parent branch. Default options of `ParentBased` can be customized further if distinct behavior is needed for sampled/unsampled remote parents or local parents. Verify your SDK version and actual configuration before altering these branches.

If the root span is DROPped, the W3C propagator can still inject context with the sampled flag off. Downstream services extract the context and create non-recording spans; when calling further services, the context continues to propagate. Consequently, a trace may have no data in the backend while context relationships remain intact at runtime.

## Propagating Context When the Current Span Is Not Recording

Application code should not check `span.isRecording()` and then skip injecting context. Recording only indicates whether the span collects data; it does not determine whether `SpanContext` can be propagated.

With OpenTelemetry-instrumented HTTP clients, the propagator typically injects the current context automatically. For custom carriers, invoke the propagator on `Context.current()`:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;

import java.util.Map;

public final class TraceHeaderInjector {
    private static final TextMapSetter<Map<String, String>> SETTER =
            (carrier, key, value) -> carrier.put(key, value);

    public static void inject(OpenTelemetry openTelemetry,
                              Map<String, String> headers) {
        openTelemetry.getPropagators()
                .getTextMapPropagator()
                .inject(Context.current(), headers, SETTER);
    }
}
```

This snippet does not require the current span to be recording. The propagator reads `SpanContext` from context and writes `traceparent` along with configured propagation fields. If the current context holds a valid non-recording span, the trace identity is still transmitted.

On the receiving side, extract context from the carrier before creating the next span:

```java
Context extracted = openTelemetry.getPropagators()
        .getTextMapPropagator()
        .extract(Context.root(), headers, getter);

Span downstream = tracer.spanBuilder("inventory.reserve")
        .setParent(extracted)
        .setSpanKind(SpanKind.CONSUMER)
        .startSpan();
```

If the remote parent has the sampled flag off and the SDK uses the default `ParentBased` sampler, the downstream span may be non-recording. Even so, its context can be made current and injected into subsequent calls. Do not generate a new Trace ID merely because a span is not recording; doing so breaks the causal chain of the original trace.

## When Should You Create a New Trace Instead of Continuing an Unsampled Trace?

Some background work needs independent observation even if the original request was not sampled—for example, a message sitting in a queue for a long time, a batch combining multiple messages, or a job with its own lifecycle. In such cases, the consumer can create a new root span under its own sampler and add a span link to the source context.

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;

Context extracted = propagator.extract(Context.root(), headers, getter);
SpanContext source = Span.fromContext(extracted).getSpanContext();

var builder = tracer.spanBuilder("orders.process-detached")
        .setSpanKind(SpanKind.CONSUMER)
        .setNoParent();

if (source.isValid()) {
    builder.addLink(source);
}

Span consumer = builder.startSpan();
```

`SpanContext.isValid()` checks whether the source identity is valid; it does not require the source span to be recording or exported. `addLink()` preserves the reference relationship to the source `SpanContext`. Because the builder uses `setNoParent()`, the consumer span gets a new Trace ID and the new trace's sampling decision is not bound by the old parent's sampled flag.

This is an intentional choice. The new trace can be sampled and exported even when the source trace was not sampled. However, the backend can only navigate to the source trace if the source trace actually exists in the backend; the link stores the source identity, yet cannot restore dropped span data. Operators may see a link pointing to a context without a corresponding trace.

## Span Links Can Reference Unexported Contexts

A span link stores a `SpanContext` as a relationship to another span. The API does not require the referenced span to have an exported record. This is useful when:

- A consumer starts a new trace while wanting to keep a link to the producer.
- A batch aggregates multiple messages belonging to different traces.
- A job is scheduled from an earlier event yet executes independently.
- Sampling dropped the source trace, yet the system wants to retain causal metadata in the new trace.

Example of a batch linking to multiple sources:

```java
var builder = tracer.spanBuilder("orders.batch.process")
        .setNoParent()
        .setSpanKind(SpanKind.CONSUMER);

for (Message message : messages) {
    Context sourceContext = extract(message.headers());
    SpanContext source = Span.fromContext(sourceContext).getSpanContext();
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span batchSpan = builder.startSpan();
```

Each link retains the Trace ID, Span ID, and trace flags of the source context. A source with the sampled flag off can still be referenced; linking does not make the source sampled nor force the batch span to be dropped. The sampling decision for the batch span is made by the new trace's sampler.

With large batches, the number of links can also grow high. Cap the number of attached source contexts, avoid storing unnecessary data, and check SDK/backend span link limits. Do not put message payloads or personal data into link attributes.

## Head Sampling and Tail Sampling Have Different Consequences

**Head sampling** decides at the start of a trace, usually in the SDK when the root span starts. If the root is dropped, context can still propagate, but downstream spans under a `ParentBased` sampler usually are not recorded/exported either. This saves cost early, yet cannot retain a trace just because a rare error happens at the end of the flow if the drop decision was already made upfront.

**Tail sampling** decides after the Collector has received the trace's spans. Applications send spans first, and the Collector selects whether to keep or drop the trace based on errors, latency, or attributes. Tail sampling can retain error traces even when the final outcome was unknown initially, but the Collector must receive and buffer data temporarily before deciding. If the source trace was dropped in the SDK via head sampling, the Collector cannot recover spans that were never sent.

| Characteristic | Head sampling | Tail sampling |
| --- | --- | --- |
| Where decision occurs | SDK/agent when span starts | Collector after receiving spans |
| Dropped spans | Typically never sent to Collector | Sent first and then optionally dropped at Collector |
| Keeping late-flow error traces | Hard if root was already dropped | Can select by error/latency state |
| Application-side cost | Reduces volume to process/export early | Application still creates and sends spans to Collector |
| Operational requirements | Consistent sampler config across services | Routing same trace to same tail-sampling processor and sufficient memory |

Do not confuse a span dropped by a head sampler with a span sent to the Collector and later dropped by a tail sampler. In the first case, no span data reaches the Collector; in the second, the Collector received the spans but decided not to export that trace to the backend.

## Avoiding Context Loss During Asynchronous Processing

In Java/Spring Boot, context can be lost when switching to an executor, `CompletableFuture`, scheduler, or message consumer. Even if the current span is not recording, propagating context remains necessary; do not capture context only when `span.isRecording()` returns true.

Example capturing context when submitting a task:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    callDownstreamService();
}));
```

`Context.wrap` restores the captured context when the task runs. If the context contains a non-recording span, downstream code can still read `SpanContext` and propagators can continue transmitting it. With Spring `@Async`, you can rely on propagation supported by the Java agent or a `TaskDecorator` to capture/restore context; verify to avoid applying two redundant layers of propagation.

With `CompletableFuture`, capture context before registering callbacks and restore it inside callbacks running on another thread. With messaging, inject context into headers before publishing and extract on the consumer side. Do not rely on the sending thread's `ThreadLocal` expecting worker threads to see context automatically.

## Distinguishing Sampling Drops from Export Failures

When a trace fails to appear in the backend, check layer by layer:

1. **Sampler:** was the span DROPped or RECORD_ONLY? Check sampler configuration and the sampled flag in context.
2. **Propagation:** was the `traceparent` header injected/extracted? Was the Trace ID preserved across services?
3. **SDK processor:** was the queue full, batch flushed, and span ended?
4. **Exporter:** are endpoint, protocol, timeout, TLS, and authentication correct?
5. **Collector:** did the receiver accept spans; did a processor or tail sampler drop the trace?
6. **Backend:** was the data stored, indexed, and queried by the exact Trace ID?

If the sampled flag is `0` and the `ParentBased` sampler is dropping downstream, that may be expected behavior under head sampling policy. If the sampled flag is `1` yet the Collector receives no spans, check the exporter/network. If the Collector receives spans yet the backend lacks them, inspect the Collector pipeline, tail sampling, and backend exporter.

## Verifying Context Still Propagates When a Span Is Not Recording

In a test environment, you can configure a DROP sampler for a trace and inspect headers on downstream calls. The test should verify both identity and recording state:

1. Create a root span with a sampler that decides DROP.
2. Verify the span is not recording while `SpanContext.isValid()` remains true.
3. Inject `Context.current()` into an HTTP or message carrier using the propagator.
4. Confirm the `traceparent` header still contains a valid Trace ID and Span ID, with the sampled flag off.
5. Extract the header at the receiving service and verify `SpanContext` is restored.
6. With a `ParentBased` sampler, verify the downstream span is also non-recording per the parent decision.
7. Try creating a new trace with `setNoParent()` and linking to the source context; verify the new trace has its own sampling decision while the link references the source.

When testing span links, do not require the source trace to appear in the backend. The goal is to confirm the link retains the correct source `SpanContext`. If the backend cannot find the source trace, that can be the expected outcome when the source was dropped by sampling.

## Design Principles

- Do not equate `isRecording()` with `SpanContext` validity.
- Always use propagators to inject/extract context, even when the current span is not recording.
- Use a `ParentBased` sampler when head sampling decisions must remain consistent across services.
- Use parent-child relationships for direct continuation with a single clear parent source.
- Use a new trace with span links for detached work or batches with multiple sources.
- Accept that a link may point to a context without exported spans; links do not restore dropped data.
- Distinguish head sampling drops from exporter errors and Collector tail sampling.
- Capture/restore context across executors, callbacks, and messaging; do not depend on `ThreadLocal` propagating across threads automatically.
- Monitor sampled flags, queues, exporter failures, and trace drop counts at the Collector.

A span that is neither recorded nor exported does not necessarily lose the context of the processing flow. OpenTelemetry can continue propagating a valid `SpanContext` via propagators, and new spans can reference source contexts with links. With Java/Spring Boot, keep sampling, recording, and export decisions distinct; choose parent-child or new trace + links based on work lifecycle; then verify trace flags and context on both producer and consumer sides. This approach preserves causality even when part of the spans do not appear in the backend.
