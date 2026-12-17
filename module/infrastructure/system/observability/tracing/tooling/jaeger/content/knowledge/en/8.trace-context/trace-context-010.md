# Reconciling Sampling Flags Across Services in the Same Request Flow

A request in a distributed system may traverse an API gateway, multiple services, and external dependencies. Each service creates its own spans, yet spans form a complete trace only when trace context is propagated and services agree on how sampling is handled. If the first service chooses to sample while the next service arbitrarily drops sampling, Jaeger may show only part of the journey. Conversely, if every service decides independently, a trace may contain fragmented spans or generate inconsistent telemetry volume.

OpenTelemetry uses W3C Trace Context to propagate trace ID, parent span ID, and trace flags across services. The `sampled` flag in `traceparent` indicates whether the tracing context is marked as sampled. Jaeger v2 ingests traces via OTLP and displays spans delivered to storage by the pipeline. Therefore, understanding the sampling flag, parent-based samplers, and sampling decision points is foundational to keeping traces consistent across services and diagnosing missing spans.

## 1. What Does Sampling Decide?

Sampling is the process of selecting which traces or spans are recorded and exported. A system can generate thousands or millions of requests; retaining every span can significantly increase bandwidth, CPU, memory, and storage capacity. Sampling controls cost, though inconsistent configuration can lose context needed during investigations.

In OpenTelemetry, a sampler is invoked when a span is created and returns a sampling result. Key outcomes include:

- **DROP:** do not record the span for export; the span is not sent via the exporter.
- **RECORD_ONLY:** record the span in-process without marking it sampled for export as a selected span.
- **RECORD_AND_SAMPLE:** record the span and mark it sampled; the span is eligible to pass through span processors/exporters per SDK configuration.

For distributed systems, sampling is not solely a local decision of one service. The decision made at the start of a trace must propagate to subsequent services so they know whether to continue recording and exporting spans.

## 2. The sampled Flag in W3C Trace Context

W3C Trace Context normally propagates context via the `traceparent` header. Common structure:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The header contains four parts:

| Part | Example | Meaning |
|---|---|---|
| Version | `00` | Trace Context format version |
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` | Trace identifier across services |
| Parent ID | `00f067aa0ba902b7` | Span ID of the parent context passed from the previous hop |
| Trace flags | `01` | Flags byte; lowest bit indicates sampled state |

The lowest bit of trace flags is the sampled flag:

- `01`: sampled bit is enabled.
- `00`: sampled bit is not enabled.

The example above has flags `01`, meaning the context is marked sampled. If flags are `00`, the context is not marked sampled. Remaining bits are reserved by the specification; do not assign custom meanings or alter them arbitrarily.

The sampled flag is propagation metadata so components align on how to treat a trace. It is not proof that spans were durably written to Jaeger storage. Spans can still encounter export failures, be dropped by processors, rejected by storage, or expire past retention. Similarly, a trace failing to appear in Jaeger does not automatically prove the sampled bit was `00`; inspect the entire pipeline.

## 3. How Is the Flag Propagated?

Suppose a request starts at `frontend`, calls `order-service`, and then calls `payment-service`. When `frontend` creates the root span, the sampler decides whether to sample the trace. Instrumentation injects context into outbound requests, typically via `traceparent`.

At each hop:

1. The receiving service extracts `traceparent` and related context fields.
2. The SDK creates a new server span in the same trace, using the remote span ID as parent.
3. The service's sampler applies its policy based on parent context or local settings.
4. When calling the next service, client instrumentation injects a new `traceparent`: the trace ID stays the same, parent ID is replaced by the current span ID, and trace flags reflect the sampling context.

Example when a trace is selected for sampling:

```text
frontend creates root span
  trace_id = T
  span_id  = A
  sampled  = true
       |
       | traceparent: ...-T-A-01
       v
order-service creates server span B (parent=A)
  trace_id = T
  span_id  = B
  sampled  = true
       |
       | traceparent: ...-T-B-01
       v
payment-service creates server span C (parent=B)
  trace_id = T
  span_id  = C
  sampled  = true
```

The Trace ID remains unchanged across services; the parent span ID changes to the calling span. When all services honor the same sampling context, selected spans have the chance to form a continuous trace in Jaeger.

## 4. Parent-Based Samplers Preserve the Trace Decision

A parent-based sampler uses the sampling decision from the parent span context when that context exists. For a root span with no parent, the configured root sampler makes the initial decision. This enables downstream services to inherit the trace's decision instead of picking an independent ratio.

A common setup is parent-based with a `traceidratio` root sampler. For instance, the root sampler selects roughly 10% of traces based on trace ID; child spans follow the decision propagated in context.

```bash
export OTEL_TRACES_SAMPLER="parentbased_traceidratio"
export OTEL_TRACES_SAMPLER_ARG="0.10"
```

These sampler names and environment variables are supported by many OpenTelemetry SDKs, though you should verify your specific SDK or Java agent version. Some SDKs configure samplers in code or via different properties. The value `0.10` is an illustrative ratio, not a fixed recommendation for all workloads.

Parent-based sampling prevents services from making conflicting random decisions for the same trace. If the parent context is marked sampled, child spans follow the sampled branch; if the parent is not sampled, child spans inherit the non-sampled branch per the corresponding parent-based configuration.

## 5. What Happens When Services Use Different Samplers?

If one service ignores parent context and applies its own independent sampler, a trace can get truncated. For example:

```text
gateway: sampled=true
  |
  | traceparent ...-01
  v
order-service: sampled=false (independent sampler)
  |
  | traceparent ...-00
  v
payment-service: sampled=false (parent-based)
```

In this situation, the gateway may export its span, while `order-service` and `payment-service` export nothing. Jaeger sees only the start of the trace. Conversely, if a downstream service uses `always_on` while the parent is unsampled, it may export isolated spans disconnected from the rest of the flow.

Signs of inconsistent configuration include:

- Each service sets a different sampling ratio without a parent-based policy.
- Some services use `always_on` while others use `always_off` or independent `traceidratio`.
- A gateway or proxy strips or overwrites `traceparent`.
- A framework creates a fresh context instead of continuing the received context.
- Applications start a new root span at every hop due to missing propagation.

When consistent sampling is required, standardize the root sampler and use parent-based samplers for services participating in the trace. Do not compare percentage settings alone; verify trace flags are actually transmitted and preserved across every communication boundary.

## 6. Head Sampling and Impact on Downstream Services

Head sampling decides right when the root span starts, before the full outcome of the request is known. Samplers such as `traceidratio` reduce span volume directly at the SDK. With parent-based sampling, child spans inherit the root's decision.

Advantages of head sampling:

- Reduces bandwidth and resource consumption right at the application.
- Does not require waiting for the full trace to make a decision.
- Propagates the sampled decision via `traceparent` so services stay consistent.

The limitation of head sampling is that it cannot know at the start whether a request will error or run slowly near the end of its journey. A request that looks normal initially may fail in a downstream service, yet the trace was already dropped at the beginning.

If services apply independent ratios, the probability of retaining a complete trace drops sharply. For example, if the gateway samples 10%, service A samples 20% independently, and service B samples 5% independently, each node exports spans under discordant decisions and the resulting trace no longer reflects a complete request.

## 7. Tail Sampling and Cross-Service Span Collection Requirements

Tail sampling defers the decision until the Collector has received enough of the trace's spans. Policies can select traces based on error status, latency, attributes, or service. This is useful when you want to keep error/slow traces even at a low overall sampling rate.

For a tail sampler to decide accurately, spans must reach the Collector. If SDK head sampling already dropped the trace at the first service, the Collector cannot recover discarded spans. Therefore, tail-sampling architectures typically configure SDKs/agents to send complete traces to the Collector, after which the Collector selects which traces to export to storage.

Illustrative pipeline configuration:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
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
  batch:
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [jaeger_storage_exporter]
```

This is an illustrative OpenTelemetry Collector configuration; exporters and storage extensions must be declared according to your deployed Jaeger v2 distribution. Limits such as `num_traces`, wait duration, and expected new trace rate must be sized for actual memory, load, and request completion times.

When running multiple Collector replicas with tail sampling, ensure spans belonging to the same trace reach the same sampler. If a trace's spans scatter across multiple replicas, each sampler sees only a fragment of the trace and can make under-informed decisions. Trace-ID-based routing or consistent load balancing ahead of the tail sampler is usually required.

Note: tail sampling in the Collector and the sampled flag in `traceparent` are related but distinct concepts. SDKs may mark spans sampled to ship them to the Collector; the Collector then decides whether to keep the trace in storage or discard it. If you want the tail sampler to receive complete data, do not let an upstream head sampler drop spans before they reach the Collector.

## 8. Sampling Decision Does Not Equal Successful Storage

Trace flags only carry sampling status in context. After an SDK selects a span, data still traverses multiple stages:

```mermaid
flowchart LR
    A[SDK sampler] --> B[Span processor and exporter]
    B --> C[OTLP receiver]
    C --> D[Collector processors]
    D --> E[Jaeger storage exporter]
    E --> F[(Storage)]
    F --> G[Jaeger Query/UI]
```

A sampled span may still fail to appear if:

- The SDK exporter hits a timeout or connection failure.
- Queues fill up or the process shuts down before flushing.
- The Collector receiver never receives the request.
- Filter processors, tail samplers, or memory limiters drop data.
- The storage exporter fails to write.
- Storage runs out of space, rejects writes, or applies retention.
- Jaeger Query searches the wrong backend or wrong time window.

Hence, seeing `traceparent` with sampled flag `01` only confirms the context is marked sampled. To confirm a trace exists in Jaeger, verify the exporter, receiver, processors, storage, and query layer.

## 9. Checking Sampling Flags Across Each Service

When investigating traces with missing spans, collect context at every boundary:

1. Record `trace_id`, current span ID, and trace flags at the source service.
2. Confirm the outbound request includes `traceparent` with the same trace ID, new parent ID, and expected flags.
3. Verify whether proxies/gateways preserve headers or perform standard propagation.
4. On the receiving service, confirm instrumentation extracts context before creating the server span.
5. Check whether the receiving service's sampler inherits the parent decision or decides independently.
6. Confirm the exporter sends spans and the Collector receives them.
7. Cross-check received spans against Collector sampling/filter outcomes and data in Jaeger.

Do not dump entire headers or baggage into production logs if they can contain sensitive data. During diagnostics, log only essential fields such as trace ID, parent ID, sampled bit, and service name in accordance with security policies.

Example headers before and after a hop:

```text
Inbound:
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

Outbound:
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-7a1c9d2e3f4b5a60-01
```

Trace ID and sampled flag are preserved; parent ID changes to the span ID of the current span. If outbound flags flip from `01` to `00`, locate the sampler or middleware that made that decision. If the trace ID changes, inspect context extraction/injection and unintended root span creation.

## 10. Common Pitfalls

| Symptom | Possible cause | What to check |
|---|---|---|
| Gateway has trace but downstream services lack spans | Downstream uses independent sampler or parent was not extracted | Check `traceparent`, parent-based sampler, and instrumentation |
| Trace contains spans from only a few services | Inconsistent sampling, proxy strips context, or exporter errors | Compare flags across every hop and exporter logs |
| One service shows isolated rootless spans | Service uses `always_on` despite unsampled parent or lost context | Check parent ID, trace ID, and sampler policy |
| All services mark sampled yet Jaeger has no trace | Export failure, Collector, storage, or query issue | Inspect pipeline downstream of the SDK sampler |
| Error traces are not retained | Head sampling dropped the trace before error occurred | Consider tail sampling and ensure Collector receives full spans |
| Tail sampler misses error traces despite ERROR span | Error span did not reach sampler, trace split across replicas, or decision wait too short | Check trace-ID routing, latency, and processor metrics |
| Trace ID changes between services | Context propagation broke or application creates a new trace | Check extract/inject, proxy headers, and SDK providers |
| Downstream always drops traces with `sampled=false` | Parent-based sampler is inheriting upstream decision | Identify root policy and why upstream skipped the trace |

## 11. Best Practices

- Use W3C Trace Context consistently across services and prevent proxies from stripping `traceparent`.
- Choose the root sampler at the trace entry point; use parent-based samplers for downstream services to inherit decisions.
- Do not configure independent sampling ratios per service without understanding the impact on trace completeness.
- Verify that trace ID remains constant and parent span ID updates properly across every hop.
- Treat the sampled bit as propagation state, not confirmation that data was written to Jaeger.
- If using head sampling, balance cost against the ability to capture error or slow traces.
- If using tail sampling, ensure spans reach the Collector before being dropped by head sampling and route traces consistently to the same sampler.
- Monitor spans created, sampled, exported, received, dropped, and stored; set alerts on queues, exporter errors, and dropped spans.
- Maintain `tracestate` per W3C and vendor rules; do not use `tracestate` as a substitute for the sampled bit.
- Never place secrets in trace context or baggage; restrict diagnostic data in logs.
- Test sampling across multiple services using a request with a known trace ID before rolling out new policies.

## 12. Summary

W3C `traceparent` carries trace ID, parent span ID, and trace flags. The lowest bit of flags is the sampled bit: `01` indicates context is marked sampled, while `00` indicates it is not marked sampled. Parent-based samplers let downstream services inherit the parent's decision, keeping spans within the same request consistent.

Head sampling decides early in the SDK; tail sampling waits for the Collector to receive spans before selecting traces by error, latency, or attributes. For tail sampling to work effectively, spans must reach the Collector and be routed to the same sampler. The sampled flag does not prove data was stored; traces can still suffer export, processor, storage, or query issues. When investigating, follow trace ID and the sampled bit hop by hop, then check the entire path from SDK to Jaeger storage.
