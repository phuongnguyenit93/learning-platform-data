# Missing, Malformed, or Untrusted Context

## Learning Objectives

After this lesson, learners can:

- Distinguish missing context, malformed context, valid-but-unsampled context, and context from an untrusted source.
- Use the OpenTelemetry Java API to inspect `SpanContext` after extraction.
- Safely create a root span when there is no valid remote parent or when policy rejects the remote parent.
- Decide when to continue a remote parent and when to start a new trace, optionally with a span link.
- Control W3C Baggage, trace flags, and headers at trust boundaries.
- Diagnose propagation issues across the Java agent, Spring Boot, proxies, HTTP, and messaging.
- Test missing, malformed, tampered, and untrusted cases without leaking data.

## Background

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Context propagation stitches spans as requests cross HTTP, RPC, or messaging. However, headers can be stripped by proxies, malformed, formatted incompatibly, or sent by clients outside the system's trust domain.

When a service receives a request, it should not assume every `traceparent`, `tracestate`, or `baggage` header is valid and trustworthy. Nor should it treat the absence of a trace in the backend as proof that context was lost: a trace can be valid yet unsampled, the exporter may have failed, or the Collector might not be receiving data. Classify the root cause accurately before choosing how to handle it.

## 1. Four scenarios to distinguish

| Scenario | Signals | Meaning and response |
|---|---|---|
| Missing context | No propagation header or extraction finds no valid span context. | Start a new trace with a root span; do not guess a parent. |
| Malformed/invalid context | Header is present but violates the format or contains an invalid trace/span ID. | Parse using a standard propagator; ignore the invalid context and start a new trace per policy. |
| Valid but unsampled context | `SpanContext` is valid, yet the sampled flag is off or the sampler does not record the span. | Context can still link the trace; do not equate with missing/invalid. Check sampling and export. |
| Untrusted context | Context may be syntactically valid yet arrives from a client, tenant, or system outside the trust boundary. | Apply ingress policy: continue parent, start new root, or keep correlation via link if permitted. Filter baggage. |

A syntactically valid header does not prove the sender is trustworthy. Conversely, an unsampled context is not an invalid context. These are two separate axes of evaluation: **validity** and **trustworthiness**; sampling is another property of the trace.

## 2. Missing context and malformed context

### 2.1. Missing context

A request may lack `traceparent` because:

- The request is the natural start of a trace, such as a user calling an API directly.
- Upstream does not have tracing enabled or uses a different propagation format.
- A proxy, API gateway, or service mesh stripped the header.
- The HTTP client, RPC interceptor, or message producer failed to inject context.
- The carrier getter reads the wrong header type or wrong data type.

When there is no valid remote parent, the server normally creates a new root span. This is expected behavior for requests originating outside the system. Do not fabricate trace IDs by string concatenation; let the SDK generate valid IDs.

### 2.2. Malformed context

In W3C Trace Context, `traceparent` has a structure comprising version, trace ID, parent span ID, and trace flags. IDs must have the right length and characters and must not be all zeros. Truncated headers, invalid characters, wrong field counts, or invalid IDs will not produce a valid remote `SpanContext`.

Do not write custom parsers or try to repair headers by padding characters, altering IDs, or guessing versions. Use OpenTelemetry's W3C propagator to validate and extract. The propagator handles format validation per specification rules; application code should only check extraction results and apply a fallback.

For `tracestate`, the propagator also handles validation per W3C rules. Invalid entries may be dropped; do not manually fix `tracestate` strings or use them to carry business data.

If `traceparent` is valid while `tracestate` is invalid, implementations may drop `tracestate` while keeping a valid remote span context. Therefore, do not treat every `tracestate` error as making the entire trace context invalid.

### 2.3. Fallback without failing the request

Telemetry is observability infrastructure. If trace context is missing or malformed, business requests should generally still process normally. Do not return HTTP 400 merely because `traceparent` is invalid, unless a dedicated protocol or system contract explicitly requires it.

The fallback should:

1. Ignore the invalid remote context.
2. Create a new root span via the SDK.
3. Record a low-cardinality diagnostic metric if needed.
4. Avoid logging full raw incoming headers.
5. Continue processing the request per business logic.

## 3. Do not confuse valid-but-unsampled context with missing context

Trace flags hold the sampled bit. With a valid but unsampled remote parent, downstream can still extract the trace ID and span ID. A parent-based sampler typically follows the parent's sampling decision, so new spans may not be recorded or exported.

This differs from extraction finding no valid `SpanContext`:

- **Valid + sampled:** valid context exists and sampled flag is set; spans may be recorded if the sampler/SDK permits.
- **Valid + not sampled:** valid context exists yet the sampling decision does not record spans; trace context can still be injected onward.
- **Invalid/missing:** no valid remote span context exists to act as parent; the service starts a new trace per policy.

A trace missing from the backend could be caused by sampling, exporters, network, Collector, or retention. Inspect context and exporter state separately before concluding propagation failed.

## 4. Checking extraction results in OpenTelemetry Java

`TextMapPropagator.extract(...)` returns a `Context`. You can retrieve `SpanContext` from that context using `Span.fromContext(...)` and check its validity.

```java
Context extracted = propagator.extract(
    Context.root(), incomingHeaders, headerGetter);

SpanContext remoteSpanContext = Span.fromContext(extracted).getSpanContext();

boolean hasValidRemoteParent =
    remoteSpanContext.isValid() && remoteSpanContext.isRemote();

boolean remoteParentSampled = hasValidRemoteParent
    && remoteSpanContext.getTraceFlags().isSampled();
```

This example assumes `propagator`, `incomingHeaders`, and `headerGetter` are already configured. `Context.root()` provides an extraction base isolated from the thread's current context, preventing accidental reuse of leftover context from a prior request. `isValid()` checks whether `SpanContext` has a valid trace ID and span ID; `isRemote()` indicates the context is marked remote; the sampled flag is strictly sampling info, not a validity check.

`SpanContext.isValid()` indicates whether a valid span context exists; it does not tell you why extraction failed to produce a context. If you need to distinguish a missing header from a present-but-unrecognized header, check for propagation field presence via the getter before extraction. When a header is present yet the result is invalid, classify cautiously as `present_but_not_extracted` or `invalid_or_unsupported`: the cause could be a malformed header, wrong propagation format, or a carrier adapter failing to read properly. Do not write a custom parser just to guess failure details.

Avoid logging trace IDs or entire headers on every request. For diagnostics, prefer a metric counter or structured logs with outcome categories like `missing`, `invalid`, `accepted`, and `rejected_by_policy`.

### 4.1. Creating a server span when remote parent is valid and trusted

If the ingress is inside the trust domain and the remote parent is valid, continue the trace from the extracted context:

```java
SpanContext remote = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER);

if (trustedIngress && remote.isValid() && remote.isRemote()) {
    builder.setParent(extracted);
} else {
    builder.setNoParent();
}

Span serverSpan = builder.startSpan();
try (Scope scope = serverSpan.makeCurrent()) {
    return orderService.submit(request);
} finally {
    serverSpan.end();
}
```

This example is for application-managed server instrumentation. In Spring MVC or HTTP servers instrumented by the Java agent, the agent/framework usually extracts context and creates the server span automatically; do not create an additional manual span for the same request. The `trustedIngress` policy must come from gateway or deployment configuration, not from a self-declared client header.

### 4.2. Creating a root span when there is no accepted parent

When context is missing, malformed, or untrusted, call `setNoParent()` to guarantee the span starts a new trace rather than accidentally inheriting stale current context left on the thread:

```java
Span serverSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent()
    .startSpan();
```

Calling `setNoParent()` explicitly is especially helpful at application-instrumented server boundaries. If omitted, the builder can fall back to the current context by default, which is wrong when ingress deliberately rejects the remote parent.

## 5. Valid but untrusted context

An external client can send a well-formed `traceparent` with a client-chosen trace ID. This grants no access permissions, yet if the system accepts every remote parent, clients can pollute traces, forge unwanted trace relationships, or affect sampling when a parent-based sampler is used.

Trust policies should classify ingresses, for example:

| Source | Typical policy |
|---|---|
| Authenticated internal service in the same trust domain | Can continue valid remote parent and permitted baggage. |
| Organization-managed API gateway | Can continue gateway-controlled parent; filter client metadata before forwarding. |
| Direct public client | Consider starting a new root span; do not trust client baggage or sampled flag. |
| External tenant or partner | Apply policy per trust agreement; allow-list baggage and restrict sampling. |
| Internal message broker | Accept context per producer/consumer trust model and validate message headers. |

No single policy fits every system. What matters is making the decision at a controllable trust boundary rather than relying on request-asserted values.

### 5.1. Starting a new trace and keeping correlation via Span Link

If you do not want to use the remote context as a parent yet still need to record the association, create a root span and add a link to the remote `SpanContext` if the context is valid and policy allows:

```java
SpanContext remote = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent();

if (remote.isValid() && allowRemoteCorrelation) {
    builder.addLink(remote);
}

Span serverSpan = builder.startSpan();
```

A link expresses a relationship to another span without inheriting it as a parent. This is a viable option when the remote context is syntactically valid yet not permitted to dictate the internal trace tree. Keep links only if the organization permits storing correlation with IDs from that source; across certain trust boundaries, drop remote context entirely.

## 6. Controlling W3C Baggage from untrusted sources

Baggage is injected across service boundaries and can be read downstream. Hence, baggage from untrusted clients or tenants must never be forwarded verbatim.

### 6.1. Allow-listing keys

Allow only keys with clear purpose, bounded values, and no sensitive content, for example:

- `workflow`: workflow version code from a controlled set of values.
- `tenant-tier`: service tier classification if permitted for internal propagation.
- `region-hint`: routing hint carrying no security authority.

Do not let arbitrary keys become system-wide metadata. Never put tokens, cookies, user emails, phone numbers, payment details, or access permissions into baggage.

### 6.2. Forwarding only validated values

At ingress, read extracted baggage, validate keys and values against policy, and build a new baggage containing only permitted items. Never rely on baggage to determine user identity or permissions; those decisions must come from authentication/authorization mechanisms.

Example illustrating filtering a single known value:

```java
Baggage incomingBaggage = Baggage.fromContext(extracted);
String workflow = incomingBaggage.getEntryValue("workflow");

Baggage.Builder safeBuilder = Baggage.builder();
if ("checkout-v2".equals(workflow) || "checkout-v3".equals(workflow)) {
    safeBuilder.put("workflow", workflow);
}

Context safeContext = safeBuilder.build().storeInContext(Context.root());
```

This example illustrates allow-listing a single key. Real systems must handle multiple keys, enforce size limits, and normalize values. If ingress decides to start a new root trace, attach the filtered baggage to the new root span's context as follows:

```java
Span rootSpan = tracer.spanBuilder("POST /orders")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent()
    .startSpan();

try (Scope scope = rootSpan.storeInContext(safeContext).makeCurrent()) {
    orderService.submit(request);
} finally {
    rootSpan.end();
}
```

Thus, allow-listed baggage can still accompany internal work while the root span does not inherit the rejected remote parent. If policy requires stripping all ingress baggage, use a clean base context instead of building `safeContext` from incoming values.

### 6.3. Size limits and logging

Baggage enlarges headers. Limit key count, value length, and total size. Never log raw `baggage` or `tracestate` headers, as they may hold internal data or disallowed values.

## 7. Trust boundaries and sampling

Parent-based samplers typically inspect the remote parent's sampled state. If a public client can set the sampled flag and the system trusts that flag, recorded span volume can surge unexpectedly.

At untrusted ingresses, start a new root span so the internal sampler decides sampling instead of inheriting the remote parent's decision. If correlation is required, use a link when policy permits. For authenticated internal services, continuing the parent context generally keeps cross-service traces consistent.

Tail sampling in the Collector can keep traces based on errors or latency after receiving data. However, it does not eliminate the need to control remote parents at ingress and requires the Collector to receive all spans of the same trace.

Sampling is not a security control. Never use trace flags to grant permissions, restrict access, or determine request trustworthiness.

## 8. Causes of missing or altered context

| Location | Potential issue | How to check |
|---|---|---|
| Client | HTTP client not instrumented or fails to inject. | Check Java agent, client library, and outgoing headers in a test environment. |
| Proxy/gateway | Header stripped, filtered, or not forwarded. | Check header allow-list policies and requests on both sides of the proxy. |
| Server | Instrumentation disabled or different propagator used. | Check server instrumentation, SDK/agent, and `OTEL_PROPAGATORS`. |
| Carrier adapter | Getter reads wrong key, wrong type, or misses case-insensitive headers. | Test getter against the framework's actual carrier. |
| RPC | Metadata interceptor not registered or fails to propagate context. | Check client/server interceptors and metadata. |
| Messaging | Producer omits header or consumer confuses byte/string type. | Check message headers and broker adapter. |
| Async boundary | Context lost across thread switch inside the same JVM. | Check executor wrapping or framework instrumentation. |
| SDK/exporter | Span not recorded or not exported. | Check sampler, span processor, exporter logs, and Collector. |

HTTP header names are case-insensitive per HTTP rules. A getter for a custom carrier must follow transport semantics; do not assume every `Map` handles this automatically.

## 9. Distinguishing propagation failures from export failures

Symptoms can look similar while root causes differ:

| Observation | Possible propagation failure? | Possible export failure? |
|---|---|---|
| Downstream creates a new trace ID despite upstream having a trace | Yes, if header is lost/invalid or not extracted. | Not necessarily. |
| Span has matching trace ID and parent in app yet missing in backend | Not necessarily. | Yes, if exporter/Collector/backend failed or sampling dropped it. |
| `SpanContext.isValid()` is false after extract | Yes, context is missing or invalid. | Not related to export yet. |
| Span context is valid but sampled flag is false | Context is still present; sampling may omit recording spans. | Data may not be exported due to sampling decision. |
| Collector receives span yet backend cannot query it | No. | Likely a pipeline/exporter/backend/retention issue. |

In tests, inspect `SpanContext` right after extraction and spans created before the exporter. This isolates carrier/propagator issues from SDK/export pipeline issues.

## 10. Recording diagnostics without adding new risks

To monitor propagation quality, record counters or structured logs using a finite set of outcomes:

| Outcome | Meaning |
|---|---|
| `accepted` | Remote context is valid and accepted by policy. |
| `missing` | No remote span context present. |
| `present_but_not_extracted` | Propagation header present yet no valid span context after extraction; could be malformed, unsupported format, or carrier adapter. |
| `untrusted` | Context is valid yet rejected by trust policy. |
| `unsampled` | Context is valid yet sampled flag is off. |

These outcomes can serve as metric dimensions if the value set is fixed. Never attach raw trace IDs, raw baggage, raw headers, or user IDs as metric labels. Avoid logging raw header contents to investigate; log only the error category, protocol, ingress class, and handling outcome.

Do not count `unsampled` as `invalid`. The two cases carry different meanings and require different operational actions.

## 11. Testing missing, malformed, and untrusted context

Propagation testing should cover both happy paths and faulty inputs.

### 11.1. Missing header case

- Send a request without `traceparent`.
- Verify extraction returns no valid `SpanContext`.
- Verify the server creates a new root span.
- Verify the business request still succeeds.

### 11.2. Malformed header case

Test truncated headers, all-zero trace IDs, wrong-length span IDs, or invalid characters. Use a standard propagator; verify there is no valid remote parent and the server starts a new trace per policy. Do not validate with a custom parser in production.

### 11.3. Valid but unsampled remote context case

Inject a valid context with the sampled flag off. Verify `SpanContext.isValid()` remains true, `getTraceFlags().isSampled()` is false, and the system classifies it as `unsampled`, not `invalid`.

### 11.4. Valid but untrusted remote context case

Send a syntactically valid context from an ingress marked untrusted. Verify policy starts a new root span or drops the remote context. If using links, verify a link is added only when policy allows.

### 11.5. Disallowed baggage case

Send baggage with both permitted and forbidden keys. Verify only allow-listed keys are retained; overly long or malformed values are dropped per policy; no secrets appear in logs or downstream headers.

### 11.6. Proxy and messaging cases

Test that proxies forward all permitted headers and test the case where a proxy strips `traceparent`. For messaging, verify producers and consumers preserve header encoding and do not confuse byte arrays with Strings.

## 12. Ingress handling workflow in Java/Spring Boot

1. **Identify ingress trust class.** Distinguish internal services, managed gateways, partners, and public clients.
2. **Extract with standard propagator.** Use W3C propagator or agreed format; do not parse headers manually.
3. **Inspect extraction result.** Use `Span.fromContext(extracted).getSpanContext()` and `isValid()`; inspect the sampled flag separately.
4. **Apply trust policy.** Continue remote parents only from accepted sources; if rejected, explicitly start a root span.
5. **Filter baggage.** Allow-list keys/values, cap sizes, and strip sensitive data.
6. **Create span.** Continue parent or start root per decision; add links only when permitted.
7. **Record minimal diagnostics.** Use low-cardinality outcomes; avoid logging full headers.
8. **Test end-to-end.** Verify trace ID, parent, sampled behavior, proxies, and Collector.

In applications using the Java agent, much of extraction and server span creation happens automatically. When special trust policies are needed, implement them at a gateway or middleware aligned with your architecture; avoid creating manual server spans duplicating the agent's span.

## 13. Common misconceptions

- **Not seeing a trace in the backend means there is no context.** The context may be valid yet unsampled, or the exporter/Collector may have failed.
- **An unsampled context is an invalid context.** `isValid()` and the sampled flag answer two different questions.
- **A syntactically valid header is trustworthy.** Validation checks syntax only, not sender identity.
- **Trace ID is a credential.** Trace IDs must never be used for authentication or authorization.
- **Baggage can be forwarded as-is.** Baggage must be allow-listed, size-bounded, and filtered at trust boundaries.
- **When rejecting a remote parent, current context can be ignored.** Explicitly use `setNoParent()` to avoid inheriting stale thread context.
- **Span links and parents have the same semantics.** Parent creates a tree relationship; link only records a reference to another span.
- **Telemetry errors should fail the request.** Missing or invalid context should normally trigger an observability fallback without interrupting business logic.

## 14. Self-assessment checklist

- [ ] I distinguish missing, invalid, unsampled, and untrusted contexts.
- [ ] I use standard propagators instead of manually parsing or fixing `traceparent`.
- [ ] I check `SpanContext.isValid()` and `isRemote()` after extraction.
- [ ] I evaluate the sampled flag separately from validity.
- [ ] I create a root span when there is no accepted parent and call `setNoParent()` explicitly.
- [ ] I have a trust policy for internal services, gateways, partners, and public clients.
- [ ] I use span links only when correlation is permitted by policy.
- [ ] I allow-list baggage and exclude sensitive data.
- [ ] I distinguish propagation failures from sampling/export failures.
- [ ] I test missing, malformed, unsampled, untrusted, proxy, and messaging cases.

## Conclusion

Context propagation must handle both the validity and trustworthiness of incoming data. Missing or malformed context is typically ignored to start a new root span; valid but unsampled context still carries trace identity and must not be classified as invalid. Valid context from untrusted sources must follow trust policy: continue parent, start a new trace, or keep an association via links when permitted. In Java/Spring Boot, use standard propagators, inspect `SpanContext`, filter baggage, specify `setNoParent()` when deliberately rejecting a remote parent, and test propagation separately from sampling and export. Clear classification keeps requests observable without letting external metadata dictate internal traces or leak data.
