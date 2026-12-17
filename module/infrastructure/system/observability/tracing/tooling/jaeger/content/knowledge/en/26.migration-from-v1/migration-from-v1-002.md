# Migrating Tracing Code from Jaeger Client or OpenTracing to OpenTelemetry

## Objective

Legacy applications may be using Jaeger clients or the OpenTracing API to create spans, set tags, propagate baggage, and send data to a Jaeger Agent/Collector. When migrating the backend to Jaeger v2, instrumentation should move to OpenTelemetry (OTel) using OTLP as the primary ingest protocol. OTel provides shared APIs, SDKs, semantic conventions, and instrumentation; Jaeger v2 receives traces, stores them, and serves queries.

Migration is not just swapping an exporter. You must preserve parent-child relationships, Trace IDs, Span IDs, cross-service propagation, sampling policies, and attribute semantics. If you change the SDK but forget propagation, a request can fragment into multiple traces. If you alter sampling without planning, error traces may vanish or traffic may exceed capacity.

This lesson focuses on:

- Inventorying active Jaeger clients, OpenTracing APIs, and instrumentation.
- Mapping spans, tags, logs, baggage, references, and context to OTel.
- Configuring the OTel SDK with `service.name`, samplers, and an OTLP exporter.
- Connecting applications to Jaeger v2 directly or through an OpenTelemetry Collector.
- Maintaining propagation compatibility during the transition period.
- Migrating sampling strategies and testing trace completeness.
- Rolling out service by service, monitoring errors, and having a rollback plan.

## Post-Migration Architecture

Jaeger v2 is built on the OpenTelemetry Collector. Applications are instrumented with the OTel SDK and export OTLP to Jaeger v2 or an OTel Collector gateway. Jaeger processes and writes traces to storage; Jaeger Query/UI serves search and analysis.

```mermaid
flowchart LR
    A[OTel SDK Application] -->|OTLP gRPC/HTTP| B[Jaeger v2 Collector]
    C[Migrating Application] -->|OTel API via temporary bridge| B
    D[Unmigrated Legacy Application] -->|Compatible protocol if enabled| E[Gateway/Adapter]
    E -->|OTLP| B
    B --> F[(Trace Storage)]
    F --> G[Jaeger Query / UI]
```

In large environments, place an OTel Collector gateway between applications and Jaeger:

```mermaid
flowchart LR
    A[OTel SDK / Agent] -->|OTLP| B[OTel Collector Gateway]
    B -->|OTLP| C[Jaeger v2]
    C --> D[(Storage)]
    D --> E[Query API / UI]
```

A gateway can centralize TLS, auth, batching, retries, filtering, routing, and tail sampling. With direct export, each application must manage endpoints, TLS, retries, and queues itself. Choose a consistent transport path per environment; avoid letting each service configure exporters differently.

## Pre-Code-Change Inventory

Before editing source code, list what each service currently uses:

| Item | Questions to Answer |
|---|---|
| Jaeger client | Which language, client version, agent/collector endpoint, and reporter are in use? |
| OpenTracing | Are `Tracer`, `Span`, `ScopeManager`, `inject`, or `extract` called directly? |
| Instrumentation | Which libraries instrument HTTP server/client, database, messaging, and RPC? |
| Propagation | Using `uber-trace-id`, B3, W3C `traceparent`, or a custom format? |
| Sampling | Constant, probabilistic, rate limiting, or remote sampling? |
| Span data | Which tags, logs, baggage, operation names, and important references are recorded? |
| Lifecycle | Where is the tracer initialized and shut down? Does it flush on process exit? |
| Export | Sending UDP to Jaeger Agent, Thrift to Collector, or another gateway? |
| Runtime | Container, Kubernetes, VM, or serverless? Are there proxies/sidecars? |

Save several sample traces before migration: successful requests, failed requests, slow requests, multi-service requests, and an async flow. Record Trace IDs, span trees, operation names, service names, tags, baggage, and sampling outcomes to compare after migration.

Do not start by deleting all old instrumentation. Identify which APIs are called directly by the application, which are generated automatically by framework agents, and which belong to third-party libraries.

## Mapping OpenTracing and Jaeger Client to OpenTelemetry

OpenTracing centers on tracer/span and scope. OTel separates API, SDK, context propagation, and exporters; mapping must preserve semantics rather than mechanically renaming symbols.

| Jaeger Client / OpenTracing | OpenTelemetry | Migration Notes |
|---|---|---|
| `Tracer` | `TracerProvider` and `Tracer` | Provider configures SDK, resource, sampler, and processors |
| `Span` | `Span` | Spans are created via OTel API and ended with `end()` |
| `span.finish()` | `span.end()` | Ends the span; does not mean the exporter has flushed the process |
| `span.setTag(key, value)` | Span attribute | Use semantic conventions for HTTP, DB, RPC, and messaging |
| `span.log(fields)` | Span event | Convert meaningful log milestones into timestamped events with attributes |
| `setBaggageItem` / `getBaggageItem` | OTel Baggage | Choose allowed propagation keys; do not put secrets into baggage |
| `childOf` | Parent span context | Maintain parent-child relationships within the same trace |
| `followsFrom` | Span link where appropriate | Links do not create parent-child relationships; verify workflow semantics |
| `Tracer.inject` / `Tracer.extract` | TextMapPropagator | W3C Trace Context is typically the default format |
| Active span / Scope | OTel Context and `Scope` | Must attach/detach context properly across async boundaries |
| `operationName` | Span name | Choose stable names; avoid embedding dynamic IDs in span names |
| Error tag | Span status `ERROR` and exception event | Do not only set an `error=true` attribute |
| Jaeger process tags | Resource attributes | Set `service.name`, version, namespace, and deployment metadata on Resource |

### Tags and Semantic Conventions

OpenTracing often allowed arbitrary tags such as `http.method`, `http.status_code`, `db.type`, `peer.service`, or custom application keys. OTel defines semantic conventions specifying attribute names and types for common protocols/domains. Do not keep every legacy tag as-is when a standard key exists.

For example, instead of inventing multiple variants of HTTP status, use the semantic convention matching your running instrumentation version. Some conventions have evolved across versions, so keep SDK/instrumentation aligned with dashboards and alerts on the same convention version.

Resource attributes describe the service/process and are attached to all spans from that resource. Important keys typically include:

| Attribute | Purpose |
|---|---|
| `service.name` | Stable service name used to group services in Jaeger |
| `service.namespace` | Logical namespace or service group |
| `service.version` | Application version |
| `service.instance.id` | Instance identifier when distinguishing replicas |
| `deployment.environment.name` | Environment such as `production`, `staging` |
| `k8s.namespace.name` | Kubernetes namespace |
| `k8s.pod.name` | Pod generating telemetry |

Do not set `service.name` to a random hostname or Pod UID if you want Jaeger to group replicas as one service. Use a stable logical name and place the instance ID in its dedicated attribute.

### Logs and Events

OpenTracing `span.log()` typically records a timestamped point with fields. In OTel, translate these into span events with descriptive names and attributes. Do not turn every log line into an event if log volume is high; keep only events valuable for investigation, such as retries, cache misses, or critical business state transitions.

For exceptions, use appropriate exception recording to capture an exception event and set span status to `ERROR`. Do not merely copy the exception message into a tag; stack traces can contain sensitive data or inflate trace size.

### References and Links

OpenTracing has `childOf` and `followsFrom`. Parent-child represents the tree structure of a trace; OTel span links express relationships to other contexts without making those contexts parents. In fan-in, batch processing, or messaging workflows, links often represent multiple input contexts better than arbitrarily picking one parent. Do not convert every `followsFrom` into parent-child.

## Replacing Jaeger Client with the OTel SDK

After inventorying, add the OTel API/SDK and OTLP exporter suited to your language. Configure the SDK in one shared place, usually application bootstrap or an observability module.

Commonly required components:

- OTel API for instrumentation to obtain a tracer.
- OTel SDK to create spans, samplers, and processors.
- OTLP exporter to send traces over gRPC or HTTP.
- Instrumentation libraries for HTTP, database, messaging, and RPC frameworks.
- Propagators for W3C Trace Context and baggage.
- Resource detectors or resource attributes for service identity.

You do not need a separate Jaeger client to send traces to Jaeger v2 once the application exports OTLP. Jaeger v2 accepts OTLP; the SDK exporter sends data per configured endpoint and TLS settings.

### Java Example with OTLP gRPC Exporter

Conceptual example for the Java SDK:

```java
Resource resource = Resource.getDefault().merge(
    Resource.builder()
        .put("service.name", "checkout-api")
        .put("service.version", "2.4.0")
        .put("deployment.environment.name", "staging")
        .build()
);

OtlpGrpcSpanExporter exporter = OtlpGrpcSpanExporter.builder()
    .setEndpoint("http://jaeger-collector.observability:4317")
    .build();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .setSampler(Sampler.parentBased(Sampler.traceIdRatioBased(0.10)))
    .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setPropagators(ContextPropagators.create(
        W3CTraceContextPropagator.getInstance()
    ))
    .build();
```

This is an illustrative configuration example; add dependencies and imports matching your OTel Java version. Port `4317` is the common OTLP gRPC port, though it must match the Jaeger v2 or gateway listener in your deployment. `http://` and plaintext TLS are only suitable for protected lab/private networks; production should use TLS and configure trust certificates.

The `parentBased(traceIdRatioBased(0.10))` sampler illustrates 10% head sampling for root traces while respecting parent decisions. If using tail sampling at a gateway, configure the upstream SDK to send enough traces for evaluation; low head sampling drops traces before the tail sampler ever sees them. Do not combine two sampling policies simultaneously without calculating the effective rate.

On shutdown, call `forceFlush()` if needed to flush before exit, then close `SdkTracerProvider` according to the application lifecycle. If a process is killed immediately, in-memory batches can be lost; graceful shutdown and exporter queues/persistent buffers must match durability requirements.

### Automatic and Manual Instrumentation

Prefer the official OTel instrumentation agent or framework instrumentation library. Only create manual spans for business logic not covered by auto-instrumentation. If the same HTTP client is auto-instrumented and also wrapped in a manual span for the same request, traces may show redundant nested spans or duplicate instrumentation.

For manual spans, always:

1. Obtain a tracer from the bootstrapped OTel API.
2. Create the span with a stable operation name.
3. Set attributes following semantic conventions.
4. Make the span current across the proper synchronous/async scope.
5. Record status/events on errors.
6. End the span in a `finally` block or equivalent construct.

Pseudocode example:

```java
Span span = tracer.spanBuilder("orders.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.type", "standard");
    reserveInventory();
} catch (Exception error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Operation names should not include order IDs or user IDs. High-cardinality values or sensitive data should be carefully evaluated before adding them as attributes.

## Using the OpenTracing Shim During Transition

Some systems have many libraries still requiring an OpenTracing `Tracer`. If your language and version offer a compatible OpenTracing-to-OTel bridge/shim, you can expose an OpenTracing facade backed by the OTel SDK. Legacy instrumentation continues calling familiar APIs while spans are created in the OTel pipeline and exported via OTLP.

Java example with the OpenTracing shim:

```java
io.opentracing.Tracer legacyTracer =
    OpenTracingShim.createTracer(openTelemetry);
```

Check exact artifact/package names and compatibility for your library versions. A shim is a migration bridge, not the final destination:

- It reduces initial source code changes.
- It does not automatically replace old instrumentation with native OTel instrumentation.
- Some OpenTracing APIs or semantics lack a one-to-one mapping.
- Baggage, references, logs, and error conventions still require testing.
- You should not maintain a shim indefinitely when libraries already have OTel instrumentation.

List libraries still relying on the shim and create a plan to retire each one. Once all instrumentation uses the OTel API, remove the OpenTracing API and shim dependencies.

If a language has no supported shim, the safer option is migrating instrumentation library by library or placing an OTel Collector/gateway adapter at the protocol boundary. Do not assume a Java shim pattern applies identically to Go, Python, .NET, or Node.js.

## Propagation: Maintaining Traces Across Services

Propagation governs how Trace ID, Span ID, flags, and baggage travel across HTTP/gRPC/message headers. In OTel, W3C Trace Context is usually the default choice:

- `traceparent`: Trace ID, Parent Span ID, version, and trace flags.
- `tracestate`: vendor-specific tracing state.
- `baggage`: context metadata propagated under baggage rules.

Legacy Jaeger clients may use `uber-trace-id`; some systems use B3 or custom formats. If one service switches to W3C while an adjacent service only understands Jaeger propagation, traces split at that boundary.

### Dual-Compatibility Phase

During multi-service rollouts, you can configure a composite propagator to temporarily read/write required formats if supported by your OTel SDK and runtime. A common strategy:

1. Prioritize W3C Trace Context for new services.
2. Temporarily enable Jaeger or B3 propagators at boundaries with legacy services.
3. Define extraction precedence when requests carry multiple propagation headers.
4. Avoid writing unnecessary multiple formats on every hop.
5. Monitor the share of requests still carrying legacy headers.
6. Remove Jaeger/B3 propagators once all producers/consumers have migrated.

Do not let two formats carrying different Trace IDs coexist in one request and pick arbitrarily. Define explicit precedence and test cases where both `traceparent` and `uber-trace-id` are present. If a library lacks a Jaeger propagator, use a boundary adapter or finish migrating both sides before disabling the old format.

### Async and Messaging

For Kafka, RabbitMQ, or other message brokers, inject trace context into message headers on publish and extract on consume. In batch or fan-in consumers, one message can relate to multiple upstream traces; span links generally express this better than assigning a single parent.

With thread pools, coroutines, reactive streams, or callbacks, ensure OTel Context propagates across async boundaries. If context is dropped, downstream spans become new root traces even when HTTP/message headers were correct.

### Baggage

Baggage can carry tenant, request class, or business correlation data, but every value can propagate across many services. Use only necessary keys, limit size, and never transmit access tokens, session IDs, emails, or sensitive data. Baggage is not automatically saved as span attributes; if needed for querying in Jaeger, copy only approved keys into controlled attributes.

## Migrating Sampling Policies

Legacy Jaeger clients may use constant, probabilistic, rate-limiting, or remote sampling. The OTel SDK has its own sampler API; old policies do not carry over automatically just by swapping exporters.

| Legacy Sampling | Mapping Direction | What to Verify |
|---|---|---|
| Constant sample all | OTel AlwaysOn | Increased ingest/storage if sampling was previously lower |
| Constant drop all | OTel AlwaysOff | Only for intentional suppression |
| Probabilistic | Trace ID ratio-based sampler | Ratio and parent-based behavior |
| Parent-based | ParentBased sampler | Respecting the sampled flag from upstream |
| Rate limiting | Equivalent sampler/collector policy | Rate semantics and per-process/tenant limits |
| Remote sampling | OTel-compatible remote strategy provider or centralized config | Endpoint, refresh interval, fallback, and cache behavior |
| Error/latency tail policy | Tail sampling processor in Collector gateway | Requires complete trace spans and trace-aware routing |

Do not assume the Jaeger remote sampling endpoint is directly supported by every OTel SDK. Check the SDK extensions or remote sampler implementation for your language. If unavailable, switch to a supported SDK sampler or tail sampling in the Collector.

### Head Sampling and Tail Sampling

Head sampling decides at the SDK when a span starts. It reduces sent data volume but cannot inspect the final outcome of a request. Tail sampling waits for spans to arrive at the Collector, then selects traces based on errors, latency, attributes, or probability; in return, it requires buffering traces in memory and routing all spans with the same Trace ID to the same sampler instance.

To retain all error traces with tail sampling, the SDK must send enough data for the Collector to evaluate. Setting 10% head sampling in front of a tail sampler cannot rescue error traces already dropped by the SDK. Calculate capacity, `decision_wait`, active trace counts, and memory budgets before enabling tail sampling.

## Configuring the OTLP Exporter and Collector

### Direct Export to Jaeger v2

If Jaeger v2 exposes an OTLP receiver, applications can export directly to the configured gRPC or HTTP endpoint. Common ports are gRPC `4317` and HTTP `4318`, but check the actual Jaeger v2 config and Kubernetes Service. Do not treat default ports as assumptions when endpoints have been customized.

### Exporting via an OTel Collector Gateway

A Collector gateway can receive OTLP, apply memory limiting/batching, and export to Jaeger:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 1s
    send_batch_size: 512

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true # Lab/protected private network only; production needs proper TLS

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger]
```

This is a sample configuration for OpenTelemetry Collector; verify that exporter/receiver components exist in your distribution and match the version schema. `tls.insecure: true` only illustrates a lab/protected private network, not production configuration. Production requires TLS, authentication, retries, and queues matching durability requirements. Jaeger v2 must have its OTLP receiver enabled with an endpoint matching the exporter configuration.

## Data Mapping and Trace Quality Control

After migration, do not compare trace counts alone. Verify the following aspects:

| Criterion | Before Migration | Must Confirm After Migration |
|---|---|---|
| Service identity | Jaeger process/service tags | `service.name` and resource attributes |
| Trace continuity | `uber-trace-id`/B3/custom headers | Planned W3C or composite propagator |
| Parent-child | OpenTracing references | OTel parent context and span links |
| Error | `error=true`, log fields | Span status ERROR and exception event |
| HTTP/DB/RPC tags | Custom/legacy keys | Consistent semantic conventions |
| Baggage | Jaeger/OpenTracing baggage | OTel Baggage and allowlist |
| Sampling | Jaeger client sampler | OTel SDK sampler or tail sampling policy |
| Export | Jaeger Agent/Thrift reporter | OTLP exporter and queue/retry |
| Lifecycle | Reporter flush/close | Batch processor flush and SDK shutdown |

Select a pilot service with representative traffic. Compare trace trees, span counts, service names, operations, error status, durations, parent-child links, and baggage. Total trace counts may shift due to sampling, so compare against equivalent sampling policies.

## Phased Rollout

### Phase 1: Standardize the Backend

1. Enable the OTLP receiver on Jaeger v2 or the OTel Collector gateway.
2. Confirm endpoints, TLS, authentication, and storage writes.
3. Send a canary trace from an OTel SDK.
4. Retrieve the trace in Jaeger Query/UI by Trace ID.

### Phase 2: Migrate a Pilot Service

1. Pick a service with few dependencies or strong test coverage.
2. Add the OTel SDK/exporter and resource attributes.
3. Migrate one instrumentation path first, such as HTTP server/client.
4. Maintain propagation compatibility with unmigrated services.
5. Verify sampling, baggage, and error semantics.
6. Measure CPU, memory, export failures, and trace completeness.

### Phase 3: Migrate by Dependency Group

Migrate services along request branches or domains. Prioritize boundaries that can be tested end-to-end. If a migrated service calls a legacy service, ensure both sides understand the active propagation format. Avoid changing propagation, sampling, and exporters simultaneously unless necessary; split changes to isolate issues easily.

### Phase 4: Decommission Legacy Clients

1. Verify no Jaeger client tracers are still initialized.
2. Verify no `uber-trace-id` or legacy protocols remain outside agreed boundaries.
3. Remove Jaeger Agent/legacy reporters when no consumers remain.
4. Remove the OpenTracing shim once native instrumentation has replaced it.
5. Remove legacy dependencies and unused sampler/reporter configurations.
6. Update runbooks, dashboards, and semantic convention queries.

## Rollback and Transition Compatibility

Retain per-service rollback capability; do not roll back the entire tracing backend because one pilot service fails. Key principles:

- Do not remove Jaeger client dependencies before the OTel path is verified.
- Keep old endpoints during the pilot phase if architecture permits, but do not duplicate-export the same span to two backends unless impact has been accounted for.
- Clearly define propagator precedence when both legacy and W3C headers appear together.
- Record SDK, exporter, instrumentation versions, and sampling config in releases.
- If the OTel exporter fails, use appropriate retries/queues; do not silently start a new root trace to mask a propagation failure.
- You can revert to the previous application release if OTel instrumentation causes errors while keeping already-written traces in Jaeger storage.

If dual-writing temporarily, avoid creating two distinct spans for the same operation or doubling ingest. Dual-write should only be a time-boxed comparison step with metrics distinguishing data sources.

## Troubleshooting Migration Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Trace splits at service boundary | Legacy and W3C propagation incompatible | Check `traceparent`, `uber-trace-id`, propagator precedence |
| New Trace ID appears in every service | Context not extracted or async context lost | Check HTTP/message instrumentation and context propagation |
| Jaeger receives no spans | Wrong OTLP endpoint, protocol, TLS, or auth | Check exporter logs, receiver endpoint, and network path |
| Export timeout or growing queue | Slow Jaeger/Collector/storage or insufficient retries | Check exporter queue, receiver errors, and storage latency |
| Service appears under wrong name | Missing or wrong `service.name` | Check Resource attributes and SDK bootstrap |
| Trace missing spans after migration | Head sampling, changed policy, or sampler capacity | Compare sampling config and processor decision metrics |
| Error traces not kept | SDK head-dropped them or error status not set | Check upstream sampler, span status, and error events |
| Incorrect parent/child spans | Wrong `childOf`/`followsFrom` mapping or broken context scope | Check parent context and links |
| Duplicate spans | Auto-instrumentation and manual span wrap same operation or dual-write | Check instrumentation coverage and exporter paths |
| Baggage does not reach downstream | Propagator not enabled or key filtered out | Check baggage propagator and allowlist |
| Attributes cannot be queried | Semantic convention key/type changed | Inspect span details and update queries/dashboards |
| Application loses spans on shutdown | Batch processor not flushed/closed | Check shutdown hook and forceFlush |
| Sudden spike in trace volume | Head sampler changed to AlwaysOn or policy altered | Compare sampling ratio, trace rate, and tail sampler |
| Shim does not create spans | Incompatible API mapping/bridge version | Check artifacts, supported APIs, and SDK registration |

Isolation workflow:

1. Confirm exporter endpoint and Jaeger OTLP receiver.
2. Check exporter errors, retries, queues, and TLS/auth.
3. Send a canary Trace ID across at least two services.
4. Compare propagation headers at each boundary.
5. Check parent spans, links, and async context.
6. Check `service.name`, attributes, status, and events.
7. Compare sampling decisions before/after migration.
8. Check flush/shutdown and duplicate instrumentation paths.

## Guided Exercises

### Exercise 1: Replace Jaeger Exporter with OTLP

1. Create an OTel SDK tracer provider for a test service.
2. Set `service.name`, version, and environment resource attributes.
3. Configure an OTLP gRPC exporter pointing to Jaeger v2 or a Collector gateway.
4. Create a root span and a child span.
5. Find the trace in Jaeger UI by Trace ID.

### Exercise 2: Migrate OpenTracing Instrumentation with a Shim

1. Keep an instrumentation library that still requires the OpenTracing API.
2. Create an OTel SDK and provide a compatible shim.
3. Send requests through the legacy library.
4. Confirm spans are exported via OTLP and appear in Jaeger.
5. Inspect tags, events, baggage, and parent-child semantics.

### Exercise 3: Propagation Compatibility

1. Run service A using W3C Trace Context and service B still using legacy propagation.
2. Configure a composite propagator/adapter supported by the library.
3. Send a request across A → B.
4. Verify both services share the same Trace ID and proper parent-child relationship.
5. Disable the legacy propagator after both ends have migrated.

### Exercise 4: Compare Sampling

1. Document the old Jaeger client sampler.
2. Configure an OTel sampler with equivalent semantics.
3. Send workloads containing successful, failing, and slow traces.
4. Compare retained trace counts and distribution per policy.
5. If testing tail sampling, send sufficient traces from the SDK and route by Trace ID.

### Exercise 5: Shutdown and Flush

1. Send trace batches continuously in a test service.
2. Perform a graceful shutdown.
3. Call force flush/close per SDK lifecycle.
4. Verify the final traces appear in Jaeger.
5. Compare against an abrupt process kill to understand durability limits.

## Migration Checklist

- [ ] Inventoried Jaeger clients, OpenTracing APIs, instrumentation, and propagation formats.
- [ ] Saved sample traces and sampling behavior before migration.
- [ ] Selected OTel SDK/API/exporter matching language and runtime versions.
- [ ] Configured stable `service.name` and resource attributes.
- [ ] Verified OTLP endpoint, protocol, TLS, and authentication.
- [ ] Mapped tags to appropriate semantic conventions.
- [ ] Mapped logs selectively into span events.
- [ ] Mapped `childOf` and `followsFrom` properly to parents/links.
- [ ] Configured baggage allowlists without unnecessary secrets/PII.
- [ ] Defined clear precedence between W3C and legacy propagation during transition.
- [ ] Propagated async context across thread pool/coroutine/message boundaries.
- [ ] Verified new sampling policy is equivalent or has approved changes.
- [ ] Sized capacity, memory budget, and trace-aware routing if using tail sampling.
- [ ] Configured batch processor flush on shutdown.
- [ ] Eliminated unintended duplicate instrumentation or dual-write.
- [ ] Verified canary traces across multiple services share the same Trace ID and proper parent-child tree.
- [ ] Updated dashboards/alerts to new semantic conventions.
- [ ] Defined rollback plan and exit criteria for the shim phase.
- [ ] Removed Jaeger client/OpenTracing dependencies only after confirming zero usage.

## Key Principles to Remember

Migrating from Jaeger clients or OpenTracing to OTel must preserve trace semantics, not just swap exporters. Map tags to attributes, logs to events, baggage to OTel Baggage, parent-child to context, and `followsFrom` to links where appropriate. Use a stable `service.name`, OTLP exporter to Jaeger v2, W3C Trace Context, and verified sampling policies. Shims can assist during transition but should have a retirement plan. Migrate service by service, verify Trace IDs/parent spans across boundaries, flush on shutdown, and remove old clients only after canary traces and sampling behavior meet requirements.

## References

- [Jaeger Migration Guide](https://www.jaegertracing.io/docs/2.23/migration/) — Guidance on migrating from Jaeger clients to OpenTelemetry.
- [OpenTelemetry Migration](https://opentelemetry.io/docs/migration/) — API, SDK, and instrumentation migration guides.
- [OpenTelemetry Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/) — Tracers, spans, context, events, and links.
- [OpenTelemetry Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/) — Samplers, span processors, resources, and lifecycle.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — W3C Trace Context and baggage propagation.
- [OpenTracing Compatibility Shim for OpenTelemetry Java](https://github.com/open-telemetry/opentelemetry-java/tree/main/opentracing-shim) — Bridging OpenTracing instrumentation in Java.
- [OpenTelemetry OTLP Exporter](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — OTLP exporter behavior, retries, and timeouts.