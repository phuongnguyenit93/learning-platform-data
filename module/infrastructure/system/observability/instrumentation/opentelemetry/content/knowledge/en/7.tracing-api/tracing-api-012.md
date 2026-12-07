# isRecording, Non-Recording Spans, and Continued Context Propagation

In a Java/Spring Boot application, not every span is recorded and exported to the backend. Sampling may decide to drop a trace to reduce cost, yet the application still needs to preserve trace context when calling the next service. Confusing "whether the span records data" with "whether the context is valid" can cause instrumentation code to accidentally break cross-service traces.

OpenTelemetry provides `Span.isRecording()` to check whether the current span is recording attributes, events, and status. `SpanContext.isValid()` indicates whether the context has a valid trace ID and span ID; `SpanContext.isSampled()` indicates whether the sampled flag is set. These are three distinct questions. A span can be non-recording while still carrying a valid SpanContext, allowing propagators to continue passing the trace ID and sampling decision to downstream services.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, distinguishing these three states helps optimize instrumentation work while preserving relationships across traces, metrics, and logs in Java/Spring Boot applications.

## 1. What does `isRecording()` check?

`Span.isRecording()` returns `true` when the span is recording information such as attributes, events, and status. When it returns `false`, operations writing data onto the span do not produce observable data.

A non-recording span can occur in the following situations:

- The sampler returned `DROP`, so the SDK created a non-recording span.
- The application is using a no-op implementation or tracing has not been configured with an SDK to record data.
- The span has already ended, so it is no longer in a recording state.

Do not treat `isRecording() == false` as an application error. With sampling, this can be an intentional decision to reduce CPU, memory, bandwidth, and storage costs.

Example:

```java
Span span = tracer.spanBuilder("order.enrich").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("app.order.source", source);
        span.addEvent("order.enrichment.started");
    }

    enrichOrder(order);
} finally {
    span.end();
}
```

The business logic `enrichOrder(order)` always runs. Only the additional telemetry work is gated by `isRecording()`. This is the right pattern: sampling can reduce observability data, but it must never alter order-processing behavior.

## 2. Distinguishing recording, sampled, and valid

`isRecording()`, `isSampled()`, and `isValid()` describe three separate properties:

| Check | Question | Meaning when `false` |
|---|---|---|
| `span.isRecording()` | Is the span recording attributes/events/status? | No new span data is being recorded at the time of the check |
| `span.getSpanContext().isSampled()` | Is the context's sampled flag enabled? | Context does not mark the trace as sampled for downstream W3C decisions |
| `span.getSpanContext().isValid()` | Does the context have a valid trace ID and span ID? | No valid trace/span identifier to propagate |

Common combinations:

| Recording | Sampled | Valid | Interpretation |
|---|---|---|---|
| `true` | `true` | `true` | Span is recording and marked as sampled |
| `false` | `false` | `true` | Span is not recording, yet context is valid and can continue propagating |
| `true` | `false` | `true` | Possible with `RECORD_ONLY` decision: recorded in-process without setting the sampled flag |
| `false` | `false` | `false` | No-op/invalid context; no valid trace context to propagate |

Therefore, do not substitute `isSampled()` or `isValid()` for `isRecording()`. When avoiding expensive attribute computations, check `isRecording()`. When checking whether trace context can be propagated, check `isValid()`. When inspecting the sampling decision, check the sampled flag.

## 3. Sampling can produce non-recording spans

The sampler is consulted when a new span begins. It receives information such as parent context, trace ID, span name, SpanKind, and initial attributes, and returns a decision. Common SDK decisions are:

- **DROP:** do not record the span. SpanContext may still be valid and carry a trace ID/span ID, with the sampled flag off.
- **RECORD_ONLY:** record the span in-process without setting the sampled flag. Do not assume this span will be stored in every backend or remain sampled downstream.
- **RECORD_AND_SAMPLE:** record the span and set the sampled flag to indicate the trace is selected.

With head sampling, the decision is typically made when the root span begins. Subsequent services receive the trace context and may use a parent-based sampler to honor the sampled flag from upstream.

```mermaid
flowchart TD
    A[Start span] --> B[Sampler decision]
    B -->|DROP| C[Non-recording span]
    B -->|RECORD_ONLY| D[Recording, sampled=false]
    B -->|RECORD_AND_SAMPLE| E[Recording, sampled=true]
    C --> F[Valid SpanContext may still propagate]
    D --> G[Context propagates with sampled flag off]
    E --> H[Context propagates with sampled flag on]
```

`DROP` does not mean erasing the trace ID from context. If the SDK generated a valid SpanContext for a non-recording span, that context can still serve as parent for subsequent spans and be injected into outgoing requests.

## 4. A non-recording span can still have a valid SpanContext

In OpenTelemetry Java, `Span.current()` returns the span bound to `Context.current()`. That span may be a recording span or a non-recording span. Read `SpanContext` to inspect trace identifiers:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span currentSpan = Span.current();
SpanContext spanContext = currentSpan.getSpanContext();

if (spanContext.isValid()) {
    String traceId = spanContext.getTraceId();
    String spanId = spanContext.getSpanId();
    boolean sampled = spanContext.isSampled();
    // Context has valid identifiers; sampled indicates the sampling decision.
}
```

If `isRecording()` is `false` while `isValid()` is `true`, do not replace the context with `Context.root()` or start a new trace merely because the span is not recording data. Doing so breaks continuity with the original trace.

A safe checking pattern:

```java
Span span = Span.current();
SpanContext context = span.getSpanContext();

if (span.isRecording()) {
    span.setAttribute("app.processing.stage", "inventory-check");
}

if (context.isValid()) {
    // Can continue using Context.current() for propagation.
}
```

You do not need to create a new recording span just to preserve context. A valid parent context can be passed to a child span builder even when the parent is non-recording.

## 5. Why does context still propagate when a span is not recording?

Propagation and recording are two separate responsibilities:

- **Recording** determines whether the span stores attributes, events, status, and other span data in the SDK.
- **Propagation** transfers trace context across process boundaries, typically via HTTP headers or message headers.

The W3C Trace Context propagator reads `SpanContext` from `Context.current()`. It does not require the span to be recording in order to read the trace ID, span ID, and trace flags. When the context is valid, the propagator can inject the `traceparent` header even if `Span.isRecording()` returns `false`.

The `traceparent` format includes a flags field. The sampled bit is typically represented as:

- `01`: trace is marked as sampled.
- `00`: trace is not marked as sampled.

Illustrative example:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00
```

In this example, the trace ID and parent span ID are still present; flags `00` indicate the trace is not marked sampled. Downstream services still know which trace the request belongs to and can apply their parent-based sampling policy accordingly.

## 6. Injecting context into HTTP requests regardless of `isRecording()`

In real applications, the Java Agent or HTTP client instrumentation typically injects context automatically. To illustrate the operation using the API, a propagator can write the current context into a carrier:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;

import java.util.HashMap;
import java.util.Map;

Map<String, String> headers = new HashMap<>();
TextMapSetter<Map<String, String>> setter =
        (carrier, key, value) -> carrier.put(key, value);

Context currentContext = Context.current();
SpanContext spanContext = Span.fromContext(currentContext).getSpanContext();

if (spanContext.isValid()) {
    W3CTraceContextPropagator.getInstance()
            .inject(currentContext, headers, setter);
}

// Send headers with the HTTP request to the downstream service.
```

The condition here is `spanContext.isValid()`, not `span.isRecording()`. A non-recording yet valid context is still injected. In production code, normally configure `ContextPropagators` on `OpenTelemetry` and let HTTP instrumentation use the configured propagator instead of manually injecting everywhere.

## 7. Downstream creating a child span from a non-recording parent

When a downstream service receives the request, the propagator extracts `traceparent` into a Context. If the parent span had the sampled flag off, a downstream parent-based sampler normally continues the decision not to sample that service's root span. Even though the child span is non-recording, the new context retains the same trace ID and gets its own span ID.

Example extracting from HTTP headers:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.api.trace.propagation.W3CTraceContextPropagator;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.Scope;
import java.util.Map;

Map<String, String> headers = receiveRequestHeaders();

TextMapGetter<Map<String, String>> getter =
        new TextMapGetter<Map<String, String>>() {
    @Override
    public Iterable<String> keys(Map<String, String> carrier) {
        return carrier.keySet();
    }

    @Override
    public String get(Map<String, String> carrier, String key) {
        return carrier.get(key);
    }
};

Context extracted = W3CTraceContextPropagator.getInstance()
        .extract(Context.root(), headers, getter);

Span child = tracer.spanBuilder("inventory.reserve")
        .setParent(extracted)
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

try (Scope scope = child.makeCurrent()) {
    reserveInventory();
} finally {
    child.end();
}
```

If the parent context has the sampled flag off and the downstream sampler is parent-based, the child is typically non-recording. Still, `child.getSpanContext()` can remain valid and continue being injected to the next service. This is how a trace ID traverses multiple services even when part or all of the spans are not recorded.

## 8. Using `isRecording()` to avoid expensive telemetry work

Some attributes require computation or serialization before attaching to a span. If the span is not recording, performing that work can waste CPU and memory.

```java
Span span = tracer.spanBuilder("report.generate").startSpan();
try (Scope scope = span.makeCurrent()) {
    Report report = reportService.generate();

    if (span.isRecording()) {
        span.setAttribute("app.report.row_count", report.rowCount());
        span.setAttribute("app.report.summary", summarizeForTelemetry(report));
    }

    return report;
} finally {
    span.end();
}
```

Only place the extra telemetry computation inside the recording check. Never put business operations, authorization checks, database writes, or message publishing inside that condition.

In addition, `isRecording()` is not a protection mechanism for sensitive data. Even when a span is currently non-recording, code should apply data-filtering and classification rules before calling `setAttribute()` to avoid leaks when sampling or configuration changes.

## 9. Do not use recording to drive business logic

The following anti-patterns cause incorrect system behavior:

| Anti-pattern | Why it is wrong | Correct approach |
|---|---|---|
| Calling payment service only when `span.isRecording()` | Sampling alters business behavior | Always execute payment; only telemetry depends on recording |
| Not injecting headers if span is non-recording | Trace breaks even though context is still valid | Inject based on valid Context/SpanContext |
| Creating a new root span when parent is non-recording | Changes trace ID and splits the journey | Use current context or extracted context as parent |
| Treating `isSampled() == false` as invalid context | Confuses sampling decision with identifier validity | Check `isValid()` separately |
| Serializing full payload before checking recording | Wastes resources when span is dropped | Compute expensive telemetry only when `isRecording()` is true |
| Skipping metrics/logs because span is non-recording | Other signals have independent policies | Manage trace sampling independently of metrics and logs |

Sampling traces does not mean every corresponding metric or log is dropped as well. Metrics normally continue aggregating full traffic per reader/exporter configuration; logs have their own export paths and policies. Never use the count of sampled traces as the denominator for overall request rates or error rates.

## 10. Verifying propagation when spans are dropped

To verify context still propagates, create a test scenario with a sampler that does not record traces or a parent with the sampled flag off:

1. Send a request to service A and verify the sampler can produce a non-recording span.
2. Inside service A, check `Span.current().isRecording()` and `Span.current().getSpanContext().isValid()` separately.
3. Send a request to service B using HTTP client instrumentation or the configured propagator.
4. Inspect the `traceparent` header for a valid trace ID and the expected sampled flag.
5. In service B, extract context and create a child span; verify the trace ID matches service A's trace ID.
6. Repeat through service C to confirm trace context is not lost at an intermediate hop.

Expected result when a parent is dropped under parent-based sampling: `isRecording()` may be false in A and B; `isValid()` remains true; the trace ID stays identical across services; the sampled flag remains off. The backend may not display those spans because they were not sampled for export.

If the trace ID changes between services, check context injection/extraction, whether a gateway strips or overwrites headers, and whether client/server instrumentation uses the same propagator. If the trace ID stays the same yet the backend lacks spans, check the sampled flag and sampler policy before concluding propagation is broken.

## 11. Implementation checklist

- Use `isRecording()` solely to avoid unnecessary telemetry recording or computation.
- Use `SpanContext.isValid()` to determine whether context can be propagated.
- Use `SpanContext.isSampled()` to read the sampled flag, not as a substitute for `isRecording()`.
- Never let sampling alter business logic or request processing flow.
- Never start a new root span just because the parent is non-recording.
- Use W3C Trace Context or an agreed propagator across services.
- Confirm `traceparent` is still injected when context is valid and the span is non-recording.
- Keep metrics and logs on their own policies; do not infer their sampling from spans.
- Filter sensitive data before recording attributes/events.
- Verify trace ID and sampled flag across multiple hops in an end-to-end test.

`isRecording()` tells whether a span is storing observability data. `isValid()` tells whether trace/span identifiers are valid to keep propagating. `isSampled()` tells whether the trace is marked selected for recording. Keeping these three meanings separate allows a non-recording span to sustain trace context across HTTP and messaging, letting Java/Spring Boot services stay on the same observability journey without forcing every span to be exported to the backend.
