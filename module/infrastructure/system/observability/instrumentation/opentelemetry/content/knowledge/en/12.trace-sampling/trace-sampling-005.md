# Distinguishing DROP, RECORD_ONLY, and RECORD_AND_SAMPLE

In a Java/Spring Boot system, a single request can create many spans as it passes through controllers, services, databases, and other services. If every span of every request is stored, telemetry volume can grow rapidly with traffic. **Sampling** decides which spans are recorded and which are marked for export, helping balance investigatability, storage costs, and processing load.

OpenTelemetry defines three primary sampling decisions: `DROP`, `RECORD_ONLY`, and `RECORD_AND_SAMPLE`. These three decisions are not simply three ratio levels. They express two separate questions: whether the span records data in-process, and whether the trace context is marked as sampled so downstream components treat it as a selected trace.

This lesson explains the meaning of each decision, how to read span state, relationships with parent-based sampling and W3C Trace Context, and how to configure and test sampling in Java/Spring Boot applications.

## 1. What Does Sampling Decide?

The sampler is invoked when a new span is created. It receives information available at start time, such as:

- The parent span's Context, if any.
- The Trace ID and span name.
- The Span kind, e.g., server, client, producer, consumer, or internal.
- Attributes provided at span creation.
- Links provided at span creation.

The sampler returns a `SamplingResult`. The SDK uses this result to decide whether the span is recording and whether the sampled flag in `SpanContext` is enabled.

Sampling typically takes place at the start of a trace or per span according to the sampler's policy. A decision at the start of a trace can affect downstream services via the trace context propagated with the request.

### 1.1. Two Concepts to Separate

**Recording** indicates whether the span records data in-process. When recording, the application and instrumentation can add attributes, events, exceptions, and status to the span.

**Sampled** is a state represented in `SpanContext` via trace flags. The sampled flag is propagated with the trace context so downstream services know the sampling decision made upstream.

These two states are related but not identical:

- A span can be recording without being sampled.
- A span can be non-recording while still carrying a valid SpanContext to preserve trace identity.
- The sampled flag indicates a sampling decision; it does not prove the exporter succeeded or the backend stored the data.

## 2. The Three Sampling Decisions

| Decision | Span recording? | Sampled flag? | Typical Behavior |
|---|---:|---:|---|
| `DROP` | No | Off | Does not record span data; not exported by standard pipelines |
| `RECORD_ONLY` | Yes | Off | Records data in-process but is not marked sampled |
| `RECORD_AND_SAMPLE` | Yes | On | Records data and is eligible for export by standard span processors/exporters |

### 2.1. DROP: Do Not Record the Span

`DROP` instructs the SDK to create a non-recording span. The span may still have a valid SpanContext with a Trace ID and Span ID, but the SDK does not collect attributes, events, or exceptions for that span.

Characteristics:

- `Span.isRecording()` returns `false`.
- `SpanContext.isSampled()` returns `false`.
- Calls to record attributes or events do not produce stored span data.
- Standard processors/exporters do not receive this span as one selected for export.

DROP is typically used when discarding most requests by ratio, or when the parent span was not selected and a parent-based policy requires child spans to inherit that decision.

A DROPped span can still retain trace context so subsequent calls know the trace ID and parent span ID. Thus, DROP does not necessarily mean the application loses all trace identity; it means the current span is not recorded.

### 2.2. RECORD_ONLY: Record Without Marking Sampled

`RECORD_ONLY` instructs the SDK to create a recording span, but the sampled flag is not turned on.

Characteristics:

- `Span.isRecording()` returns `true`.
- `SpanContext.isSampled()` returns `false`.
- Attributes, events, and exceptions can be recorded during the span's lifecycle.
- Standard span processors/exporters usually only export spans with the sampled flag enabled, so RECORD_ONLY does not mean the span will appear in the backend.

RECORD_ONLY can be useful when data needs to be recorded in-process or processed by a custom processor according to its own policy. However, do not choose this decision expecting data to be automatically exported via a standard OTLP exporter.

Because the sampled flag remains off, downstream services using a default parent-based sampler usually see the parent as not sampled and may DROP child spans. If you want downstream services to also be recording-only, configure the corresponding parent-not-sampled branch on those services.

### 2.3. RECORD_AND_SAMPLE: Record and Mark Sampled

`RECORD_AND_SAMPLE` instructs the SDK to record the span and turn on the sampled flag in `SpanContext`.

Characteristics:

- `Span.isRecording()` returns `true`.
- `SpanContext.isSampled()` returns `true`.
- Attributes, events, exceptions, and status are recorded.
- The span is eligible to be forwarded by standard span processors/exporters to the Collector or backend.

This is the standard decision for traces selected in head-based sampling. When trace context is propagated to the next service, the sampled flag helps that service's parent-based sampler continue keeping the trace under the same decision.

The sampled flag does not guarantee the data will definitely reach the backend. Exporters can time out, the Collector can reject data, or the backend can fail. Sampling decides data selection; the export pipeline is responsible for delivering selected data.

## 3. Comparing States in Java

You can inspect recording and sampled independently:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

public void inspectCurrentSpan() {
    Span span = Span.current();
    SpanContext spanContext = span.getSpanContext();

    boolean valid = spanContext.isValid();
    boolean recording = span.isRecording();
    boolean sampled = spanContext.isSampled();

    System.out.println("valid=" + valid);
    System.out.println("recording=" + recording);
    System.out.println("sampled=" + sampled);
}
~~~

Typical output matrix:

| Decision | `isValid()` | `isRecording()` | `isSampled()` |
|---|---:|---:|---:|
| `DROP` | Can be `true` | `false` | `false` |
| `RECORD_ONLY` | `true` | `true` | `false` |
| `RECORD_AND_SAMPLE` | `true` | `true` | `true` |

`isValid()` checks the identity of the SpanContext; it does not indicate whether the span is recording or sampled. Do not substitute one check for the other two.

For example, if `isRecording()` is `false` while `isValid()` is `true`, the span may have been DROPped or created from a non-recording context. If recording is `true` while sampled is `false`, the sampler may have returned RECORD_ONLY. If both are true, the span is recorded and marked sampled.

## 4. When Is a Sampling Decision Made?

The sampling decision is made when the span starts. The sampler can use attributes already known at that moment, but cannot rely on information that appears only after the span completes.

A sampler cannot directly know in advance:

- Whether the span will eventually have an exception.
- The HTTP response status after the request finishes processing.
- Total span duration.
- Events added during processing.
- Business outcomes only available after calling dependencies.

Therefore, a rule like "only sample failing requests" cannot be decided completely by a standard head sampler if errors only emerge at the end of the request. You can use tail sampling in the Collector to select traces based on received data, or pre-select using attributes available at start time such as route, operation type, or a controlled tenant tier.

### 4.1. Which Attributes Can Influence the Sampler?

Attributes passed to `spanBuilder` before `startSpan()` can be used by the sampler. Attributes added after the span has started cannot retroactively change the sampling decision.

Example:

~~~java
Span span = tracer.spanBuilder("payment.authorize")
    .setAttribute("payment.method", "card")
    .startSpan();
~~~

The sampler can see `payment.method` if the attribute is passed before the span starts. If the application calls `span.setAttribute()` after `startSpan()`, that value arrives too late to affect the head sampling decision.

Do not add high-cardinality IDs or sensitive data solely for sampling. Choose stable attributes with bounded value sets and clear intent.

## 5. Parent-Based Sampling and the Parent Span's Decision

In a multi-service system, a request typically crosses multiple processes. If each service decides sampling independently, a trace can break into disconnected pieces: the first service DROPs while a later service returns RECORD_AND_SAMPLE, or the first service keeps the trace while a later service discards spans.

The `ParentBased` sampler helps child spans honor the parent's sampled decision. It distinguishes local/remote parents and sampled/not-sampled parents; these branches can be configured with separate samplers.

With a common parent-based configuration:

| Parent State | Selected Branch | Commonly Configured Behavior |
|---|---|---|
| No parent | Root sampler | Apply ratio or policy for new traces |
| Parent sampled | Parent-sampled | RECORD_AND_SAMPLE to keep the trace |
| Parent not sampled | Parent-not-sampled | DROP to discard child spans per upstream decision |
| Remote parent sampled | Remote-parent-sampled | Keep the sampled decision from the calling service |
| Remote parent not sampled | Remote-parent-not-sampled | Honor the unsampled state from the calling service |

Local and remote branches can be configured separately. The table above describes common behavior; exact sampler behavior depends on the application's configuration.

### 5.1. ParentBased Example with a 10% Ratio for Root Traces

The Java SDK can configure the sampler as follows:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.10)
);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(sampler)
        .build();
~~~

Here, the root sampler selects roughly 10% of new traces based on Trace ID. Spans with a parent follow the parent's sampled decision via the default branches of the ParentBased sampler.

The 10% ratio is only an example. Choose a ratio based on traffic, cost, investigation needs, and Collector/backend capacity. When running multiple services, consistent parent-based configuration helps services maintain the same sampling decision.

### 5.2. What Happens When the Parent Is RECORD_ONLY?

RECORD_ONLY is recording, but the sampled flag is off. For a parent-based sampler, the parent-not-sampled branch is chosen because the sampled flag is not enabled.

If the parent-not-sampled branch defaults to DROP, child spans will be DROPped. If that branch is configured as RECORD_ONLY, child spans can record while the sampled flag stays off. Choosing RECORD_ONLY on a parent does not automatically require all downstream services to record or export data.

This matters when designing cross-service policies: verify both the root span decision and the parent-not-sampled branches in child services. Looking at `Span.isRecording()` in a single service alone is not enough to know whether the whole trace will be exported.

## 6. W3C Trace Context and the Sampled Flag

When one service calls another over HTTP, the propagator typically carries trace context using the `traceparent` header. The header contains Trace ID, Parent ID, and trace flags. The sampled bit in trace flags indicates the propagated sampling decision.

Sampled header example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Unsampled header example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
~~~

In the examples, flags byte `01` indicates the sampled flag is enabled; `00` indicates the sampled flag is disabled. The Trace ID remains the same across both headers, while the Parent ID changes according to the span making the next call.

### 6.1. Sampled Flag Is Not Proof of Successful Export

When `traceparent` carries an enabled sampled flag, the receiving service can continue sampling under its parent-based policy. However, data can still be lost afterward due to:

- Span processor or exporter errors.
- Full batch queues.
- Unreachable Collector.
- Collector filter or sampling processors dropping the trace.
- Backend rejecting or failing to store the data.

Therefore, inspect trace context, SDK export, Collector pipeline, and backend ingestion when investigating missing traces.

### 6.2. When the Parent Is Not Sampled but the Child Is Sampled

If a child service uses an independent sampler instead of parent-based, it may choose RECORD_AND_SAMPLE even though the parent is not sampled. The trace may then contain only spans in the child service while the parent span is absent from the backend.

This can be an intentional policy in certain systems, but it usually makes traces hard to understand and results in incomplete traces. If you want consistent cross-service sampling, use a parent-based sampler or an explicitly designed equivalent policy.

## 7. Custom Samplers and the Three Decisions

When a policy other than a fixed ratio is required, you can implement a custom `Sampler`. The sampler receives span information at start time and returns one of the three decisions.

The example below keeps traces for payment operations while only recording other operations locally:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Link;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.context.Context;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import io.opentelemetry.sdk.trace.samplers.SamplingDecision;
import io.opentelemetry.sdk.trace.samplers.SamplingResult;

import java.util.List;

public final class PaymentSampler implements Sampler {
    @Override
    public SamplingResult shouldSample(
        Context parentContext,
        String traceId,
        String name,
        SpanKind spanKind,
        Attributes attributes,
        List<Link> parentLinks
    ) {
        if (name.startsWith("payment.")) {
            return SamplingResult.create(
                SamplingDecision.RECORD_AND_SAMPLE
            );
        }

        return SamplingResult.create(
            SamplingDecision.RECORD_ONLY
        );
    }

    @Override
    public String getDescription() {
        return "PaymentSampler";
    }
}
~~~

This example illustrates the three decisions at the sampler level. Production policies must inspect `parentContext` and avoid breaking trace consistency. If a child span receives a sampled parent, do not arbitrarily return DROP or RECORD_ONLY, as this can break the trace. Usually you should wrap custom rules inside a ParentBased sampler or handle parent branches explicitly.

### 7.1. When to Use RECORD_ONLY?

Use RECORD_ONLY only when there is a clear purpose for unsampled recording data—for example, a custom processor that needs to observe in-process data or an internal policy that retains span state without setting the sampled flag.

If the goal is to send traces to the Collector via a standard OTLP exporter, RECORD_AND_SAMPLE is typically the appropriate choice. RECORD_ONLY is not a substitute for ratio sampling and should not be interpreted as "store data in the backend without marking it sampled."

### 7.2. When to Use DROP?

Use DROP when recording the span is unnecessary, such as:

- Root traces not selected by the head sampling ratio.
- Unsampled parents where policy requires child spans to inherit the decision.
- An operation type that does not require detailed tracing per an established policy.

If you need aggregate traffic or error counts for DROPped requests, use metrics. Trace sampling should not replace request counters, error rates, or latency distribution metrics.

## 8. Head Sampling vs. Tail Sampling

**Head sampling** decides when a span starts, typically in the application. It saves resources early because DROPped spans do not need to be recorded and sent. However, the head sampler does not yet know the final outcome of the request.

**Tail sampling** decides after the Collector receives the spans of a trace. The Collector can select traces based on more complete information, such as error traces, high-duration traces, or traces belonging to critical service groups.

| Criteria | Head sampling | Tail sampling |
|---|---|---|
| Timing | When span starts | After Collector receives spans |
| Usable information | Parent, Trace ID, name, kind, and start-time attributes | Received span data, including status and duration |
| Typical location | SDK or Java agent | OpenTelemetry Collector |
| Advantage | Reduces data volume right at the source | Can keep error or slow traces based on final outcome |
| Limitation | Cannot foresee final errors or latency | Requires memory, trace routing, and processing capacity at Collector |

Tail sampling cannot recover spans already DROPped in the SDK because those spans were never sent to the Collector. RECORD_ONLY also does not export through standard exporters automatically, so the Collector cannot tail-sample data it never received.

If you want the Collector to decide on complete traces, ensure the required spans are sent to the Collector before tail sampling. You can use a higher head sampling rate or AlwaysOn at the source within budget, then apply tail sampling policies in the Collector.

## 9. Verifying Sampling Decisions in an Application

When debugging sampling, inspect both recording state and the sampled flag. A short check can show what kind of span the SDK created:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Scope;

Span span = tracer.spanBuilder("checkout.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    Span current = Span.current();

    System.out.println(
        "recording=" + current.isRecording()
    );
    System.out.println(
        "sampled=" + current.getSpanContext().isSampled()
    );

    validateOrder();
} finally {
    span.end();
}
~~~

To test export behavior, use a test exporter such as `InMemorySpanExporter` in a test environment and verify which spans are actually received. Do not infer export outcomes solely from `isRecording()`.

A test matrix should cover:

| Sampling decision | isRecording | isSampled | Expectation with Standard Exporter |
|---|---:|---:|---|
| DROP | false | false | No spans |
| RECORD_ONLY | true | false | Typically not exported |
| RECORD_AND_SAMPLE | true | true | Span forwarded to processor/exporter if pipeline works |

Exact behavior still depends on the configured span processor. If using a custom processor, inspect its logic to know whether RECORD_ONLY is handled specially.

## 10. Common Pitfalls

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `isRecording()` is false despite valid Trace ID | Span was DROPped or non-recording context | Check sampler and parent context |
| Recording is true but span missing in backend | RECORD_ONLY decision or export failure | Check sampled flag, processor, and exporter |
| Child service has no spans | Parent not sampled and ParentBased chose DROP | Check `traceparent` flags and parent-not-sampled branch |
| Trace has only partial services | Services use independent samplers or broken propagation | Check parent-based policy and `traceparent` |
| Error span not retained | Head sampler did not know error at start time | Use tail sampling or head policy using start-time info |
| Collector never sees DROPped trace | SDK discarded span before export | Check source sampling |
| Sampled flag on but trace missing in backend | Exporter, Collector, or backend error | Check queues, retries, receiver, and exporter |
| Unexpected trace volume increase | Root sampling ratio or parent branch changed | Check active sampler and config across services |

When investigating, determine in sequence: the decision at the root span, the propagated sampled flag, decisions at child spans, and export status. This separates intentional sampling drops from data lost due to pipeline errors.

## 11. Sampling Design Principles

- Distinguish recording from the sampled flag; do not use `isRecording()` to conclude a span will be exported.
- Use a ParentBased sampler to keep decisions consistent across services.
- Choose the root sampling ratio according to traffic and telemetry budget.
- Use RECORD_ONLY only when there is a clear internal processing purpose.
- Use metrics to measure total requests, error rate, and latency even when traces are sampled.
- Use tail sampling when selection depends on final outcomes like errors or duration, while sending sufficient spans to the Collector.
- Do not expect the Collector to recover spans already DROPped at the SDK.
- Verify the `traceparent` sampled flag at HTTP boundaries.
- Test all three decisions using a test exporter.
- Monitor exporter failures and the Collector pipeline to distinguish sampling from transport data loss.

## 12. Pre-Production Sampling Checklist

- [ ] Understood the meaning of `DROP`, `RECORD_ONLY`, and `RECORD_AND_SAMPLE`.
- [ ] Checked `Span.isRecording()` and `SpanContext.isSampled()` separately.
- [ ] Root sampler and sampling ratio fit traffic volume.
- [ ] ParentBased sampler configured consistently across services.
- [ ] Parent-sampled and parent-not-sampled branches have clear behavior.
- [ ] Verified W3C `traceparent` and sampled flag across HTTP calls.
- [ ] Identified attributes available at span start if using a custom sampler.
- [ ] Not relying on head sampling for decisions based on errors or duration known only after span ends.
- [ ] Tail sampling provisioned with sufficient data and processing capacity if used.
- [ ] Metrics still cover total traffic and errors including unsampled requests.
- [ ] Confirmed spans actually reach the exporter and backend in tests.
- [ ] Verified behavior when Collector or backend is unavailable.

## Conclusion

DROP does not record the span; RECORD_ONLY records the span in-process without enabling the sampled flag; RECORD_AND_SAMPLE both records the span and marks it sampled so standard pipelines can export the data. `Span.isRecording()` and `SpanContext.isSampled()` therefore answer two different questions. In multi-service Java/Spring Boot systems, a ParentBased sampler and W3C Trace Context help services inherit sampling decisions consistently. When you need to select traces by final outcomes, consider Collector tail sampling and ensure the required spans are sent there.
