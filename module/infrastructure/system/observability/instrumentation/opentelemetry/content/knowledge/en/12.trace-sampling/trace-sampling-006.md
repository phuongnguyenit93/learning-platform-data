# Sampled Flag and isRecording State Are Not the Same Concept

## Learning Objectives

After this lesson, learners can:

- Distinguish the sampled flag in `SpanContext` from the recording state of a `Span`.
- Explain the three sampling decisions: DROP, RECORD_ONLY, and RECORD_AND_SAMPLE.
- Recognize the impact of sampling on recording attributes, events, status, and propagating trace context to downstream services.
- Understand why the sampled flag is not proof that data was exported or successfully stored in the backend.
- Use `Span.isRecording()` and `SpanContext.isSampled()` appropriately in Java.
- Evaluate head sampling and tail sampling configurations in a Java/Spring Boot architecture with the OpenTelemetry Collector.
- Diagnose cases where a trace has the sampled flag set but is missing spans, or spans are recorded but not stored by the backend.

## 1. Two Commonly Confused Concepts

In OpenTelemetry, the sampled flag and `isRecording()` both relate to sampling, yet describe two different things.

- **Sampled flag** is a bit in `TraceFlags` within `SpanContext`. It indicates the sampled state attached to the span's context and propagated across service boundaries, such as in W3C `traceparent`.
- **isRecording()** is a method on the current `Span`. It indicates whether the span is recording data such as attributes, events, and status.

One property lives in `SpanContext` and is used for identification and propagation. The other property reflects the recording capability of the active `Span` object in the current process.

Therefore, the two values are not interchangeable:

| Question | API/Property to Inspect |
|---|---|
| Does this context have the sampled flag set? | `SpanContext.isSampled()` |
| Is the current span recording attributes/events/status? | `Span.isRecording()` |
| Was the span successfully sent by the exporter? | Inspect processor, exporter, Collector, and backend |
| Is the trace still complete after sampling and pipeline processing? | Inspect the full trace across services and backend |

The sampled flag does not confirm that the span reached the backend. `isRecording()` likewise does not confirm that the exporter will send the data or that the backend will store it. Each value describes only a different stage of the pipeline.

## 2. Where Does the Sampled Flag Live?

`SpanContext` holds identification and propagation data for a span, including:

- Trace ID.
- Span ID.
- TraceFlags, including the sampled flag.
- TraceState, if present.
- Whether the context is valid and whether it originated remotely.

In Java, you can check the sampled flag via `SpanContext`:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span currentSpan = Span.current();
SpanContext spanContext = currentSpan.getSpanContext();

boolean valid = spanContext.isValid();
boolean sampled = spanContext.isSampled();
~~~

The sampled flag is used during trace context propagation. With W3C Trace Context, the sampled bit sits in `trace-flags` of the `traceparent` header. For instance, the flags field is typically represented as `01` when sampled and `00` when not sampled.

A receiving service can read the context injected by the sending service and use the sampled flag as input to its sampler. This helps cooperating services keep consistent sampling decisions on the same trace, especially when using a parent-based sampler.

The sampled flag does not carry information about how many attributes a span has, whether an exception event exists, or whether an exporter succeeded in sending data. Nor is it an identifier for a specific sampling policy.

## 3. What Does isRecording() Reflect?

`Span.isRecording()` indicates whether the current span records data. When it returns `true`, operations such as `setAttribute`, `addEvent`, `recordException`, and `setStatus` can be stored on the span per SDK behavior.

When it returns `false`, the span does not record new data via those operations. API calls to write data remain safe to invoke, but typically become no-ops.

Example:

~~~java
Span span = tracer.spanBuilder("inventory.lookup").startSpan();

try (Scope scope = span.makeCurrent()) {
    if (span.isRecording()) {
        span.setAttribute("inventory.source", "primary");
    }

    return inventoryClient.lookup(sku);
} finally {
    span.end();
}
~~~

In the example, checking `isRecording()` can help avoid computing expensive attribute values when the span is not recording. However, do not use this check to decide whether to execute business logic.

Never skip permission checks, validation, business auditing, or error handling just because a span is not recording. Sampling controls telemetry only; it must not alter functional or security behavior of the application.

### 3.1. isRecording() Is Not Trace Existence State

A `Span` can be non-recording while still carrying a valid `SpanContext` for forwarding. This allows trace context to continue across services even if the span in the current process records no data.

Conversely, a span can be recording in-process while the sampled flag is not set. This is the sampler's `RECORD_ONLY` case.

Do not infer that:

- `isRecording() == false` means the trace ID is invalid.
- `isRecording() == true` means the sampled flag is always true.
- `sampled == true` means the current span is recording.
- `sampled == true` means the backend definitely has the span.

Read each value according to its exact role.

## 4. The Three SDK Sampling Decisions

The OpenTelemetry SDK defines three types of sampling decisions:

| Decision | `isRecording()` in SDK | Sampled flag | Meaning |
|---|---:|---:|---|
| DROP | false | false | Do not record span |
| RECORD_ONLY | true | false | Record span but do not set sampled flag |
| RECORD_AND_SAMPLE | true | true | Record span and set sampled flag |

This table describes standard SDK sampler outcomes at span creation. It shows that `RECORD_ONLY` is direct proof that recording and sampled are not the same concept.

### 4.1. DROP

With DROP, the SDK creates a non-recording span with the sampled flag unset. The span may still carry a `SpanContext` to retain the trace ID and span ID needed for propagation, depending on API/SDK implementation.

Calls to write attributes, events, or status are not saved on the span. `SpanProcessor` does not receive non-recording spans under SDK rules.

DROP commonly occurs when the sampler decides not to collect the trace, such as when a sampling ratio does not select that trace ID or a parent-based sampler receives an unsampled parent under its configured branch.

### 4.2. RECORD_ONLY

With RECORD_ONLY, the SDK records the span but does not set the sampled flag. The span can collect attributes, events, and status in-process. Recording spans are passed to `SpanProcessor` instances per SDK rules.

The sampled flag stays `false`, so propagated context reflects an unsampled state. Downstream services using a default parent-based sampler typically do not select a recording span on the unsampled parent branch unless configured otherwise.

This decision is useful in certain pipelines that need to capture data locally or pass spans through processors for further handling. Whether a span gets exported depends on the processors and pipeline configuration; do not infer it from the sampled flag or `isRecording()` in isolation.

### 4.3. RECORD_AND_SAMPLE

With RECORD_AND_SAMPLE, the SDK records the span and sets the sampled flag. The span can be forwarded through processors/exporters per SDK configuration, while context propagated downstream carries the sampled flag.

This is the common decision when using head sampling to select a trace at root span creation. A parent-based sampler enables child spans to continue deciding based on the parent's sampled flag.

Having the sampled flag set does not mean data has been saved. Exporters may fail, the Collector may reject or filter data, the backend may run out of capacity, or a retention policy may drop data later.

## 5. Do Not Infer Mechanically from Two Booleans

The three standard sampler decisions yield the three combinations in the table above. Nevertheless, the sampled flag and `isRecording()` remain two independent API observations:

- The sampled flag is metadata in `SpanContext`.
- `isRecording()` reflects the recording capability of the `Span` instance at the time of inspection.

A non-recording span can still carry a valid `SpanContext`. In some situations, the sampled flag is inherited from a remote parent or retained in context while the local span is a no-op. An ended span also stops recording new data, even though its `SpanContext` still retains trace flags.

Therefore, when diagnosing, identify:

1. Was the span created by the SDK or a no-op API?
2. Is the span active or already ended?
3. Did the context come from a local parent or remote parent?
4. Which decision did the sampler choose?
5. Is there a processor/exporter actually handling the span?

Do not use a simple boolean combination table to conclude the state of an entire trace without knowing span lifecycle and context origin.

## 6. Sampled Flag and Propagation to Other Services

When an application sends an HTTP request, gRPC call, or message, the propagator can write `SpanContext` into the carrier. With W3C Trace Context, `traceparent` carries trace ID, parent span ID, and trace flags.

If the sampled flag is set, `traceparent` typically carries flags `01`. If unset, flags typically carry `00`.

~~~text
order-service
  |
  | SpanContext:
  | trace ID = T
  | sampled = true
  | isRecording = true
  |
  | inject W3C Trace Context
  v
HTTP traceparent: ...-01
  |
  v
inventory-service
  |
  | extract remote SpanContext
  | parent-based sampler evaluates parent
  v
inventory span
~~~

The receiving side cannot read `isRecording()` of a `Span` object residing in the sending JVM. Only fields encoded by the propagator and transmitted through the carrier cross the network. Thus, `isRecording()` is not a flag transmitted in `traceparent`.

If the sending span has RECORD_ONLY, the sampled flag remains false. Through standard propagation, the receiving service sees only an unsampled remote context and has no knowledge that the sending process recorded the span. That is why the sampled flag should not be used to deduce the exact recording state of the preceding process.

## 7. Parent-Based Sampler and Child Span Decisions

A parent-based sampler is commonly used to preserve sampling decision consistency within the same trace. When a new span has a parent, the sampler checks the parent's sampled state and applies the corresponding configured branch:

- Local parent sampled.
- Local parent not sampled.
- Remote parent sampled.
- Remote parent not sampled.
- No parent.

With common default settings, a sampled parent yields RECORD_AND_SAMPLE for the child span; an unsampled parent yields DROP. The root branch applies the root sampler, such as always-on or trace ID ratio.

Applications can customize each branch. Hence, do not assume every parent-based sampler uses the exact same policy for all cases.

SDK configuration example:

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(
        Sampler.parentBased(
            Sampler.traceIdRatioBased(0.10)
        )
    )
    .build();
~~~

In the example, root spans are selected at a 10% ratio; child spans follow the parent's decision per the default `parentBased` configuration. This is an illustrative example, not a ratio suitable for every environment.

If a service receives an unsampled remote parent, yet the organization wants it to record for separate processing, the `remote-parent-not-sampled` branch can be configured to RECORD_ONLY. Then the span in the receiving service can record while the sampled flag remains false. Understand how this affects processors, export, and downstream services.

## 8. isRecording() Does Not Gate Business Execution

A design mistake is using `isRecording()` as a gate to execute critical logic:

~~~java
if (span.isRecording()) {
    validatePayment(payment);
    authorizePayment(payment);
}
~~~

This is incorrect usage. When the sampler returns DROP, the application could skip validation and authorization, altering business behavior.

Separate business logic from telemetry recording:

~~~java
validatePayment(payment);
authorizePayment(payment);

if (span.isRecording()) {
    span.setAttribute("payment.flow", "authorized");
}
~~~

You can use `isRecording()` to avoid computing telemetry-only metadata that carries significant cost:

~~~java
if (span.isRecording()) {
    String diagnosticSummary = buildDiagnosticSummary(result);
    span.setAttribute("operation.summary", diagnosticSummary);
}
~~~

Even in this case, `diagnosticSummary` must not contain tokens, payment data, or personal information not authorized for collection. Sampling does not replace data protection policies.

## 9. Recording Attributes, Events, and Exceptions

Telemetry recording operations should be called according to their semantics. The Span API is safe when a span is not recording; however, applications may check `isRecording()` before computing costly values.

Example:

~~~java
Span span = tracer.spanBuilder("inventory.reserve").startSpan();

try (Scope scope = span.makeCurrent()) {
    Reservation result = inventoryClient.reserve(sku);

    if (span.isRecording()) {
        span.setAttribute("inventory.result", "reserved");
    }

    return result;
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

In this snippet, `recordException` and `setStatus` can be called without checking `isRecording()` because the API handles non-recording spans safely. If you want to avoid the cost of preparing exception details or large messages, you can check `isRecording()` before doing that preparation. Keep exception-throwing and business handling unchanged.

Do not record an attribute containing arbitrary exception text if that text might contain secrets. For errors that can be classified stably, use an appropriate `error.type` instead of dynamic messages.

## 10. Sampled Does Not Mean Exported

There are many stages after the sampling decision:

~~~text
Sampler
  |
  v
Span recording / non-recording
  |
  v
SpanProcessor
  |
  v
Exporter
  |
  v
OpenTelemetry Collector
  |
  v
Backend / storage
~~~

The sampled flag is part of the sampling decision and propagation. It does not report the status of subsequent steps.

A sampled span may fail to appear in the backend because:

- `SpanProcessor` is unconfigured or disabled.
- The batch queue is full or spans were dropped during shutdown.
- The exporter hit network errors, timeouts, or authentication failures.
- The Collector receiver did not receive the data.
- A Collector processor filtered or dropped the span.
- The Collector's exporter failed to deliver to the backend.
- The backend rejected the data or applied retention/filtering.

A RECORD_ONLY span can be processed by a `SpanProcessor` because it is a recording span. Depending on the processor and pipeline, data may be forwarded or handled internally. Therefore, a `false` sampled flag alone does not prove no span data was recorded or exported.

When confirming data delivery, check exporter metrics, error logs, Collector status, and backend queries. Do not use the sampled flag as a substitute for delivery confirmation.

## 11. Head Sampling vs. Tail Sampling

### 11.1. Head Sampling

Head sampling makes its decision when the root span is created, before knowing the final outcome of the request. It can reduce data volume directly in the application.

Pros:

- Reduces telemetry creation and export cost for DROPped traces.
- Easy to deploy with SDK samplers.
- Parent-based sampling keeps decisions consistent across services.

Limitations:

- Decision is made before knowing whether the request will error or be slow.
- A trace DROPped at the start may lack data to investigate incidents arising later.
- Fixed sampling ratios can miss rare events.

### 11.2. Tail Sampling

Tail sampling decides whether to keep or drop a trace after the Collector receives enough data to evaluate it—such as having an error span, long duration, or belonging to an important service group.

General flow:

~~~text
Java services
  | record and send spans
  v
OpenTelemetry Collector
  | group spans by trace
  | evaluate conditions
  +--> keep error / slow / critical traces
  |
  +--> drop non-matching traces
  v
Backend
~~~

Tail sampling requires the Collector to receive enough spans of the trace within a wait window and requires configuring appropriate memory, `decision_wait`, `expected_new_traces_per_sec`, and limits. In multi-Collector environments, spans of the same trace must be routed to the same tail-sampling instance or use an architecture supporting distributed decisions.

If an SDK head sampler DROPs a trace before export, the Collector cannot recover spans that were never sent. Thus, tail sampling deployments usually require configuring the SDK/agent to send sufficient data to the Collector before decisions are made there.

### 11.3. RECORD_ONLY in the Context of Tail Sampling

RECORD_ONLY allows a span to be recorded in-process while the sampled flag remains unset. This can be useful in designs that need to process recording spans before a downstream decision, but you must verify that SDK processors and exporters actually forward those spans to the Collector.

Do not assume simply setting RECORD_ONLY guarantees the Collector will receive every span. Verify the pipeline end-to-end, as the sampler, processor, exporter, and Collector configuration all affect the outcome.

## 12. Example Checking Both Values in Java

Both values can be read on the same span:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;

Span span = Span.current();
SpanContext spanContext = span.getSpanContext();

boolean recording = span.isRecording();
boolean sampled = spanContext.isSampled();

logger.debug(
    "otel span recording={}, sampled={}, valid={}",
    recording,
    sampled,
    spanContext.isValid()
);
~~~

This example is only suitable for illustrating state inspection. In production, do not log every inspection or log trace IDs alongside sensitive data. When diagnostics are needed, prefer metrics or controlled diagnostic logs and avoid excessive logging.

A helper can be used when optimizing telemetry preparation:

~~~java
private void addDiagnosticAttributes(Span span, Result result) {
    if (!span.isRecording()) {
        return;
    }

    span.setAttribute("operation.result", result.category());
    span.setAttribute("operation.retry_count", result.retryCount());
}
~~~

This helper only skips writing attributes when the span is not recording. It must not contain or control business logic.

## 13. Testing Sampling Decisions

Samplers should be tested at the SDK level with representative cases:

| Scenario | Expected `isRecording()` | Expected `sampled` |
|---|---:|---:|
| DROP sampler | false | false |
| RECORD_ONLY sampler | true | false |
| RECORD_AND_SAMPLE sampler | true | true |
| Parent-based with sampled remote parent (default branch) | true | true |
| Parent-based with unsampled remote parent (default DROP branch) | false | false |

Parent-based results depend on each branch's configuration. If an organization changes the `remote-parent-not-sampled` branch to RECORD_ONLY, results will differ from the default row in the table.

In tests:

1. Create an `SdkTracerProvider` with a deterministic sampler.
2. Create a tracer and span.
3. Read `isRecording()` before ending the span.
4. Read `SpanContext.isSampled()`.
5. Record attributes/events and verify processor behavior per configuration.
6. End the span and inspect the test exporter or processor receiving data.
7. Create a child span with the corresponding parent context to test propagation and parent-based decisions.

Do not check only the two booleans. Verify that the span is received by the processor, the exporter receives data, and the sampled flag is properly injected into carriers.

## 14. Diagnosing Common Scenarios

| Symptom | Possible Cause | Diagnostic Direction |
|---|---|---|
| `sampled=false` but span has attributes in processor | Sampler returned RECORD_ONLY | Check sampler decision and processor |
| `sampled=true` but `isRecording=false` | No-op span, inherited context, or span already ended | Check implementation and span lifecycle |
| `sampled=true` but span missing in backend | Exporter/Collector/backend failed or data filtered | Check each export step |
| Downstream service does not record spans | Remote parent unsampled and parent-based sampler chose DROP | Check `traceparent` and parent-based branch config |
| Some child spans have unexpected `sampled` | Custom sampler or context not propagated properly | Check parent context and sampler |
| Tail sampler misses error traces | SDK DROPped before sending or Collector missing some spans | Check head sampler, routing, and decision wait |
| Span computes costly attributes despite not recording | Application computes value before calling API | Compute expensive metadata only when span is recording |
| Business logic varies with sampling rate | `isRecording` misused as a business conditional gate | Separate telemetry from business processing |

## 15. Application Guidelines in Java/Spring Boot

In Java/Spring Boot applications, use `SpanContext.isSampled()` when reading the sampled flag propagated with trace context. Use `Span.isRecording()` when checking whether the current span records attributes, events, and status. Never use one value as a substitute for the other.

When configuring a parent-based sampler, understand the branches for sampled parent, unsampled parent, and root span. If using RECORD_ONLY, inspect `SpanProcessor` and exporter behavior to confirm recording data is processed as intended. If using tail sampling at the Collector, ensure the SDK does not DROP data before the Collector has a chance to evaluate it.

Decouple all telemetry decisions from business logic. `isRecording()` can help reduce the cost of preparing diagnostic attributes, but must never be used to skip validation, authorization, auditing, or error handling. Finally, the sampled flag only indicates sampling state in context; to confirm a span was stored, check the exporter, Collector, and backend.

## References

- [OpenTelemetry Trace API — Span](https://opentelemetry.io/docs/specs/otel/trace/api/#span)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling)
- [OpenTelemetry Java API — Span](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/Span.html)
- [OpenTelemetry Java API — SpanContext](https://javadoc.io/doc/io.opentelemetry/opentelemetry-api/latest/io/opentelemetry/api/trace/SpanContext.html)
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)

## Conclusion

The sampled flag belongs to `SpanContext` and propagates across services; `isRecording()` reflects the data-recording capability of the current `Span` in-process. The three sampler decisions—DROP, RECORD_ONLY, and RECORD_AND_SAMPLE—demonstrate how these two concepts can differ. Recording does not guarantee successful export, and sampled does not prove the backend stored the data. With Java/Spring Boot, use each value for its intended purpose, verify parent-based sampling and the processor/exporter pipeline, and keep sampling completely independent of business logic.
