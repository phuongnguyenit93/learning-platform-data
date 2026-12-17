# Parent-Child Sampling and Preserving Decisions Across Services

## Objectives

In a microservice system, a single request often traverses multiple applications before completing. If each service makes sampling decisions independently, a trace may end up with only a few fragments: the first service keeps its span while the downstream service drops its spans, or the downstream service keeps a span while the root span is never sent. Jaeger then displays an incomplete trace even though the services processed the request normally.

OpenTelemetry solves this consistency issue with the **ParentBased sampler**. The sampler at the root span makes the initial decision; child spans inherit the decision from the parent context. The decision is propagated across service boundaries via trace context, typically W3C `traceparent`. As a result, SDKs can coordinate to keep or drop an entire trace under the same head sampling decision.

In the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module, it is important to understand the boundary of responsibilities: the application and OpenTelemetry SDK make the head sampling decision; context propagation carries that decision across services; Jaeger v2 receives spans sent over OTLP, runs them through its pipeline, stores them, and enables querying. Jaeger cannot recover spans already dropped by the SDK before export.

After this lesson, you will be able to:

- Explain why independent sampling in each service can fragment traces.
- Configure a ParentBased sampler combined with a TraceIdRatioBased root sampler.
- Understand how the sampled flag in W3C `traceparent` affects downstream service decisions.
- Distinguish remote parent from local parent and sampled/unsampled branches.
- Verify sampling decisions across multiple services using Trace ID and Span ID.
- Recognize the limitations of head sampling and when tail sampling at the Collector is needed.
- Diagnose traces missing spans due to propagation, sampler configuration, or exporter issues.

## The Problem When Each Service Samples Independently

Suppose a request travels through `frontend`, `checkout`, and `inventory`. Each service uses a 10% probabilistic sampler but decides independently. The request may be kept at frontend, dropped at checkout, and kept again at inventory if context breaks or the SDK does not inherit the parent decision. Jaeger then receives disconnected spans instead of a continuous trace.

```mermaid
flowchart LR
    A[frontend<br/>keeps span] --> B[checkout<br/>drops span]
    B --> C[inventory<br/>keeps independent span]
    A -. broken trace segment .-> C
```

The problem is not the 10% sampling rate itself. The problem is that the services do not share a single decision for the same trace. Independent sampling increases the probability that a trace retains only partial segments. For traces spanning many services, the chance of missing one or more segments grows even larger.

A trace typically has one root span and many child spans. If the root is sampled, downstream services should continue recording child spans. If the root is not sampled, child spans normally should not be exported either. This decision must be propagated with the context rather than each service rolling its own random selection.

## Head Sampling and the ParentBased Sampler

Head sampling happens when a span starts, before the final outcome of the request is known. The sampler receives information available at that moment, such as trace ID, span name, span kind, initial attributes, and parent context. It returns a decision on whether to record the span.

The OpenTelemetry SDK provides basic decision types:

| Decision | Record Span in SDK | Marked Sampled for Export |
|---|---|---|
| `DROP` | No | No |
| `RECORD_ONLY` | Yes | No |
| `RECORD_AND_SAMPLE` | Yes | Yes |

In standard applications, `RECORD_AND_SAMPLE` is the decision that allows a span to be sent to the exporter. `DROP` saves resources at the source, but the span never reaches Jaeger. `RECORD_ONLY` can be useful for certain instrumentation or internal processing, but it should not be assumed that such spans will be exported as sampled spans.

### TraceIdRatioBased Sampler

`TraceIdRatioBased` selects root traces at a ratio based on the Trace ID. For example, a ratio of `0.10` means the sampler selects roughly 10% of root traces over the long term. Basing the decision on the trace identifier gives a trace consistent results rather than each span rolling randomly.

This sampler works well as a root sampler when controlling data ratios. It does not by itself handle inheriting decisions from a parent; it must be combined with ParentBased so child spans follow the same decision.

### ParentBased Sampler

The ParentBased sampler checks the parent context first. If the span has a valid parent, the sampler chooses the branch corresponding to the parent's sampled state. If there is no valid parent, the sampler invokes the configured root sampler.

The ParentBased branches are typically described as follows:

| Parent Type | Parent Sampled | Default ParentBased Behavior |
|---|---|---|
| No parent (root span) | Not applicable | Invoke root sampler, e.g., TraceIdRatioBased |
| Remote parent | Yes | `AlwaysOn` — keep child span |
| Remote parent | No | `AlwaysOff` — drop child span |
| Local parent | Yes | `AlwaysOn` — keep child span |
| Local parent | No | `AlwaysOff` — drop child span |

A remote parent is context extracted from another service or process, such as from an HTTP header. A local parent is a parent span currently active within the same process. The default branches preserve the decision made at the root as the trace crosses multiple services.

A ParentBased configuration can use TraceIdRatioBased at 10% probability as its root sampler. The root span decides whether to keep or drop; child spans inherit the sampled state from the parent. If you want to alter behavior for a specific parent branch, the SDK allows configuring custom delegate samplers, though this requires a clear operational reason and testing across the entire service chain.

## How the Sampling Decision Travels Over W3C Trace Context

W3C Trace Context carries trace information over HTTP via the `traceparent` header. The header has the format:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
│  │                                │                └─ trace-flags
│  │                                └────────────────── parent-id
│  └─────────────────────────────────────────────────── trace-id
└────────────────────────────────────────────────────── version
```

The lowest bit in `trace-flags` is the sampled flag. In the example, the value `01` indicates the sampled bit is set. When a downstream service extracts the context, the ParentBased sampler can use this state to decide whether to record the child span.

When `checkout` receives a request from `frontend`, it extracts `traceparent` and creates a server span. When `checkout` calls `inventory`, HTTP client instrumentation creates a client span and injects the new context into the outbound request. The Trace ID remains unchanged; the parent ID in the new header represents the newly created client span. `inventory` extracts the header and creates a child server span.

```mermaid
sequenceDiagram
    participant F as frontend
    participant C as checkout
    participant I as inventory
    F->>C: HTTP + traceparent sampled=1
    Note over C: ParentBased sees remote parent sampled
    C->>I: HTTP + traceparent of client span sampled=1
    Note over I: ParentBased continues keeping child span
    I-->>C: Response
    C-->>F: Response
```

The sampled flag is propagation metadata, not proof that Jaeger has stored the trace. Spans can still be lost due to exporter errors, network issues, Collector processors, storage, or retention. In addition, a system across a different trust boundary may apply its own policy instead of blindly trusting the sampled flag from an external client.

`tracestate` can carry vendor-specific metadata alongside trace context. Baggage carries application key-value pairs. Neither replaces the sampled flag, and neither is an authorization mechanism.

## Configuring the ParentBased Sampler with the OpenTelemetry SDK

### Configuration via Environment Variables

The OpenTelemetry SDK supports configuring the sampler with standard environment variables. Example selecting ParentBased with a TraceIdRatioBased root sampler:

```bash
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10
```

Meaning:

- `OTEL_TRACES_SAMPLER` selects the ParentBased sampler with a Trace ID ratio root sampler.
- `OTEL_TRACES_SAMPLER_ARG` sets the probability for the root sampler, here 10%.

These variables must be supported by the SDK or auto-configuration in use. Exact sampler names and syntax may vary across SDKs or agents; check documentation for your specific language and deployment version. Set the same root policy across services so behavior remains consistent when context is missing or an operation starts a new trace.

### Direct Configuration in the Java SDK

If building the OpenTelemetry SDK manually, you can configure the sampler directly:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

Sampler rootSampler = Sampler.traceIdRatioBased(0.10);
Sampler sampler = Sampler.parentBased(rootSampler);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
        .setSampler(sampler)
        .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setTracerProvider(tracerProvider)
        .build();
```

This is a plain SDK configuration example. In Spring Boot or environments using the Java agent, use the corresponding auto-configuration mechanism rather than instantiating a second `SdkTracerProvider`. Multiple providers within the same application can cause different instrumentations to use different providers, splitting traces.

### Configuration in Spring Boot

Spring Boot with Micrometer Tracing provides a sampling property such as `management.tracing.sampling.probability`. This property configures the sampling ratio, while exact parent-based behavior depends on the tracer bridge and managed version. When precise control over the root sampler and parent branches is required, verify the effective SDK sampler through your dependencies/versions and supported OpenTelemetry configuration.

Example ratio configuration in a local environment:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

A ratio of `1.0` is useful during learning and verification because it keeps every root trace. In production, a lower ratio can be used alongside a ParentBased sampler so child spans inherit the decision. Do not infer that merely setting sampling probability proves every service is using ParentBased; verify propagation and the sampler implementation.

## Consistent Configuration Across Multiple Services

To preserve decisions across services, components must align on the following points:

1. **Propagation format:** services must understand the same format, typically W3C Trace Context.
2. **Server extraction:** the receiving service must extract context before creating its server span.
3. **Client injection:** the calling service must inject the outbound span's context into downstream requests.
4. **ParentBased sampler:** spans with a valid parent must inherit the parent's sampled state.
5. **Root sampler:** services need a consistent root policy for new traces or missing context.
6. **Exporter:** sampled spans must be sent over OTLP to Jaeger v2 or a Collector gateway.

Example environment configuration for multiple Java services:

```bash
OTEL_SERVICE_NAME=checkout-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

Each service sets its own `OTEL_SERVICE_NAME` while sharing the propagation format and sampler policy. The endpoint must be resolvable from where the service runs. If using OTLP/HTTP, choose the corresponding HTTP protocol and endpoint, typically port `4318` with path `/v1/traces` when using a signal-specific endpoint.

If one service uses ParentBased while another always samples every span, the latter may record spans even when the parent was dropped. This creates incomplete traces or trace fragments. If all services use ParentBased but one fails to inject/extract context, that service may start a new root trace and make an independent decision. Both sampler configuration and propagation matter.

## Example Analysis of a Decision

Suppose `frontend` receives the initial request and creates the root span. The TraceIdRatioBased root sampler decides whether to select this trace.

| Root Decision at frontend | `checkout` Receives Remote Parent | ParentBased at checkout | `inventory` Receives Context from checkout |
|---|---|---|---|
| Sampled | Sampled | Keeps child span | Sampled, continues keeping span |
| Not sampled | Not sampled | Drops child span | Not sampled, continues dropping span |

When context is propagated properly, downstream services do not re-roll the ratio for that trace. This keeps the trace consistent. The root decision can be keep or drop; ParentBased does not increase the rate of an already dropped trace.

If `checkout` does not receive `traceparent`, it treats the request as a new root and applies its own root sampler. It may decide differently from frontend. In Jaeger, the trace may show up as two Trace IDs or only contain partial spans.

## ParentBased Does Not Solve Every Sampling Problem

### Head Sampling Does Not Know the Final Outcome

ParentBased is a mechanism to keep head sampling decisions consistent, but the root sampler runs before knowing whether the request will succeed, fail, or how long it will take. If you need to keep every error trace or slow trace, a head sampler cannot rely on outcomes that have not happened yet.

### Tail Sampling at the Collector

Tail sampling moves the decision to the Collector after spans have been received. The Collector can keep traces based on error status, latency, attributes, or other policies. For tail sampling to have enough data, the SDK must send the required spans to the Collector; if head sampling drops the trace at the source, the Collector cannot recover spans that were never sent.

A common pattern for tail sampling is letting SDKs record and send all traces to a Collector gateway, which then decides which traces are exported to storage. When deploying multiple replicas, spans with the same Trace ID must be routed to the same stateful tail sampler instance. This typically requires a Trace ID-based load balancing layer in front of the tail sampler.

### Span Links Are Not Parents

The ParentBased sampler relies on parent context. A span link merely references one or more other span contexts and does not establish a parent-child relationship. A consumer creating a new root span and linking to multiple message producers does not automatically inherit each producer's sampling decision solely because of links.

If link-based sampling is needed, choose a sampler or pipeline capable of inspecting link information and design it explicitly. Do not assume ParentBased will keep a trace simply because a link points to a sampled span.

### Trust Boundaries

A request from the Internet could send a forged `traceparent` or set the sampled flag itself. A gateway should not trust external context by default. Depending on policy, you can start a new internal trace and use a span link to reference the external context, or enforce a trust boundary rule before allowing context into the internal network. ParentBased simply inherits the context it receives; it does not authenticate the origin of that context.

## How Does Jaeger v2 Receive Sampled Data?

Java applications or other services send SDK-selected spans over OTLP. The Jaeger v2 receiver ingests the data and passes it through the traces pipeline. Processors can continue filtering, enriching, batching, or performing tail sampling if configured. The storage exporter writes remaining spans to the backend. Jaeger Query/UI only displays data that has been stored and remains within retention.

```mermaid
flowchart LR
    A[Root SDK sampler] --> B[ParentBased decision]
    B --> C[W3C traceparent]
    C --> D[Downstream SDK ParentBased]
    D --> E[OTLP exporter]
    E --> F[Jaeger v2 OTLP receiver]
    F --> G[Collector processors]
    G --> H[Storage exporter]
    H --> I[(Trace storage)]
    I --> J[Jaeger Query/UI]
```

If the SDK drops a span during head sampling, Jaeger never receives that span. If the SDK sends the span but a Jaeger filter drops it, storage does not save the span. If storage writes succeed but retention expires, the trace can no longer be queried. Therefore, when noticing traces missing spans, distinguish propagation/sampling issues at the source from filters, exporters, and storage in the backend.

## Hands-On Lab: Preserving Sampling Decisions Across Three Services

### Preparation

- Three sample services or endpoints: `frontend`, `checkout`, and `inventory`.
- OpenTelemetry SDK/Java agent or Micrometer Tracing with W3C propagation.
- Jaeger v2 receiving OTLP gRPC on `4317` or OTLP HTTP on `4318`.
- Jaeger UI to search for traces.

### Steps

1. Configure all three services to use a ParentBased sampler with a TraceIdRatioBased root of `0.10`.
2. Verify HTTP server instrumentation extracts W3C context.
3. Verify HTTP client instrumentation injects context when calling downstream services.
4. Send multiple requests through `frontend`.
5. Find kept traces in Jaeger and verify spans from `checkout` and `inventory` share the same Trace ID.
6. Check Parent Span ID to confirm the caller's client span is the parent of the callee's server span.
7. Send more requests and observe that traces dropped at the root do not produce exported downstream spans.
8. Temporarily disable propagation in one service in the local environment, send a request, and observe trace fragmentation or a new root trace.
9. Re-enable propagation and confirm the services resume sharing the decision.

### Expected Results

- A trace selected at the root contains spans across all instrumented services.
- Child spans follow the parent's sampled decision.
- A trace dropped at the root does not randomly appear in downstream services when ParentBased is properly configured.
- When propagation is broken, the downstream service may create a new root and apply its root sampler independently.

Do not use trace counts from a small sample to conclude the ratio is exactly 10%. TraceIdRatioBased is a long-term probability; send enough requests and compare the ratio over a larger dataset.

## Diagnosing Fragmented Traces

| Symptom | Common Cause | How to Check |
|---|---|---|
| First service has trace but downstream has no spans | Parent sampled flag not propagated or downstream uses a different sampler | Check `traceparent`, ParentBased sampler, and server extraction |
| Downstream has a new Trace ID | Missing or invalid `traceparent` | Check proxy/header forwarding and propagator |
| Downstream has spans even when root is not sampled | Downstream service uses AlwaysOn or starts a new root trace | Check sampler implementation and active context |
| Same Trace ID but missing one service | Span filtered, export failed, or service not instrumented | Check spans at receiver, processors, and exporter |
| Services sample at different rates | Inconsistent root samplers or broken context | Standardize root sampler and propagation config |
| Jaeger has no trace despite sampled flag `01` | Exporter/network/receiver/storage error or expired retention | Check SDK export logs, OTLP receiver, pipeline, and storage |
| External trace inherited unintentionally | Gateway trusts untrusted context | Design trust boundary and root/link creation policy |

Investigation steps:

1. Obtain the request's Trace ID and identify the first service with spans.
2. Inspect `traceparent` at that service's outbound boundary.
3. Compare the header after the proxy with the header reaching the downstream server.
4. Check the sampled flag and Parent Span ID.
5. Check the actual sampler configured on each SDK or Java agent.
6. Check whether the SDK exporter sends spans and the Jaeger receiver receives them.
7. Check processor filters/sampling, storage exporter, and Jaeger queries.

A valid sampled flag only confirms the context carried a sampled state. It does not prove the exporter sent it, the Collector received it, or storage wrote the data.

## Deployment Checklist

- [ ] Root sampler is explicitly selected, e.g., TraceIdRatioBased with a defined ratio.
- [ ] Services use a ParentBased sampler so child spans inherit the parent decision.
- [ ] W3C Trace Context is enabled consistently on HTTP servers and clients.
- [ ] Proxies/gateways preserve or update trace headers appropriately for their instrumentation role.
- [ ] No duplicate tracer providers or auto-instrumentations are creating duplicate spans.
- [ ] Root sampler is consistent across services for cases without a parent.
- [ ] Sampling policy is verified when traces cross multiple languages/SDKs.
- [ ] Baggage is not confused with the sampled flag and does not contain sensitive data.
- [ ] Gateways handle context from untrusted sources per trust boundary policies.
- [ ] If using tail sampling, SDKs send sufficient spans and routing keeps spans with the same Trace ID on the same sampler instance.
- [ ] Jaeger v2 receives OTLP and stores selected spans.
- [ ] Traces have been verified in Jaeger by Trace ID, Span ID, and Parent Span ID.

## Key Takeaways

The root sampler makes the head sampling decision; the ParentBased sampler preserves that decision for child spans. W3C `traceparent` propagates the sampled flag and parent context over HTTP. When the client injects and the server extracts properly, services can keep or drop a trace together. If context breaks, downstream services may create a new root and decide independently. Jaeger v2 only stores spans that actually reach the pipeline and pass processing steps; it cannot recover data already dropped at the SDK.

## References

- [OpenTelemetry Trace SDK Specification — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/#sampling) — sampler decisions, ParentBased, and TraceIdRatioBased.
- [OpenTelemetry SDK Environment Variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) — `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`, sampled flag, and HTTP propagation.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — injecting/extracting context between services.
- [Jaeger v2 Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/) — receiving traces from OpenTelemetry via OTLP.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — configuring receivers, processors, exporters, and storage pipelines.
