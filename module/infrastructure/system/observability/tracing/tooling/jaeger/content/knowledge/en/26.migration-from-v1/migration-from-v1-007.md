# Verifying Remote Sampling, Context Propagation, and Trace Continuity

## Objective and Context

When migrating from Jaeger v1 to Jaeger v2, traces may still reach the backend yet fragment into multiple small traces, miss spans in one service, or be collected at a different rate than before. These issues typically stem from two independent mechanisms: **sampling** decides which spans are recorded and exported; **context propagation** carries the Trace ID, Span ID, and sampling flags across service boundaries. Exporters and protocols are merely the transport layer and do not replace either mechanism.

Classic Jaeger v1 clients often use head sampling and can fetch sampling policies from the Jaeger remote sampling API. Jaeger v2 is built on the OpenTelemetry Collector, supports OTLP, and still includes the `remote_sampling` extension speaking the Jaeger remote sampling protocol. Therefore, do not assume remote sampling disappears on server upgrade; verify which clients can speak that protocol, which endpoints serve policies, and how new SDKs propagate sampling decisions in context.

Meanwhile, OpenTelemetry uses W3C Trace Context as the default propagator in many SDKs. Legacy systems may still send `uber-trace-id` or B3. If service A injects W3C while service B only extracts the Jaeger format, B may start a new root trace. If services share the same Trace ID but fail to record parent or intermediate spans, the trace will exhibit gaps even though parts belong to the same trace.

This lesson belongs to the **Migration from v1** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The objective is to verify remote sampling policies, select compatible samplers, maintain propagation during transition, validate parent-child relationships, and detect data gaps before moving all workloads to OTLP.

## Distinguishing Sampling, Propagation, and Export

Three mechanisms are frequently confused:

| Mechanism | Question It Answers | Key Data/Output | Typical Failure |
|---|---|---|---|
| Sampling | Should this trace be recorded/exported? | Sampled/not-sampled decision, possibly with recording decision | One service keeps the trace, another drops spans; trace misses data. |
| Context propagation | Which trace and parent does a new span belong to? | Trace ID, parent Span ID, flags, tracestate | Trace splits into multiple roots or produces orphan spans. |
| Export | Where and over what protocol are recorded spans sent? | OTLP, Jaeger Thrift, Zipkin, or other transports | Spans hit timeouts, queue drops, or exporter rejections. |

A request may carry the exact right Trace ID yet show no spans in the backend because the SDK did not sample it or the exporter failed. Conversely, two services may both export spans successfully, yet if context was not propagated, the backend displays two separate traces. Therefore, inspect each mechanism in order: context, sampling decision, export result, and storage/query.

## Remote Sampling in Jaeger v1

### How It Works

Classic Jaeger v1 clients can use a remote sampler. Instead of hard-coding rates in every application, clients periodically fetch sampling strategies from the Jaeger backend. Policies can be defined per service and operation, letting operations teams tune sampling without rebuilding or redeploying every application.

Common strategy types:

- **Probabilistic:** selects traces by probability, e.g., `0.1` corresponds to roughly 10% of traces.
- **Rate limiting:** caps sampled traces per second using a leaky bucket mechanism.
- **Per-operation strategy:** sets per-operation probabilities; per-operation strategies in the Jaeger protocol support probabilistic, not rate limiting.

In Jaeger v1, the collector can read a strategy file via `--sampling.strategies-file`, reloaded per configuration. Agent/client sampling endpoints are typically accessed over HTTP port `5778` at path `/sampling`. The SDK uses its remote sampler config to query the policy for its service.

### Example Jaeger v1 Strategy File

```json
{
  "service_strategies": [
    {
      "service": "checkout-api",
      "type": "probabilistic",
      "param": 0.1,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.5
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    },
    {
      "service": "payment-worker",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.01
  }
}
```

In this example:

- `checkout-api` defaults to sampling 10% of traces.
- `POST /checkout` is raised to 50% to investigate a critical path.
- `GET /health` is suppressed with probability 0.
- `payment-worker` is capped at roughly 5 traces/second.
- Services without a dedicated policy use the default 1%.

These numbers illustrate how to read a strategy file, not a recommended production policy. Verify actual service/operation names because the sampler matches against names sent by the client.

### Checking v1 Client Remote Samplers

Look for settings such as:

```text
JAEGER_SAMPLER_TYPE=remote
JAEGER_SAMPLER_MANAGER_HOST_PORT=jaeger-agent.observability.svc:5778
JAEGER_SAMPLER_REFRESH_INTERVAL=60
```

Variable names and support can vary across Jaeger client languages and versions. Verify against the documentation for your exact SDK and runtime environment. Do not conclude remote sampling is active merely because `JAEGER_SAMPLER_TYPE=remote` exists in a Deployment; verify the client queries the endpoint successfully and receives policies for the right service name.

You can test the endpoint from the workload network:

```bash
curl -fsS \
  'http://jaeger-agent.observability.svc:5778/sampling?service=checkout-api'
```

The response is a JSON mapping defined by the Jaeger Sampling API. If the endpoint is unreachable, check DNS, Service/EndpointSlice, ports, network policies, and agent/collector logs. If the client has a fallback sampler when remote policy lookup fails, document that fallback because actual collection rates may diverge from central policy.

## Remote Sampling in Jaeger v2

### Protocol Remains Supported

Jaeger v2 includes the `remote_sampling` extension supporting the Jaeger Remote Sampling protocol. Documented default APIs include:

| Default Port | Protocol | Endpoint |
|---:|---|---|
| `5778` | HTTP | `/sampling` |
| `5779` | gRPC | `jaeger.api_v2.SamplingManager` |

These are dedicated APIs for clients fetching policies, not OTLP ingest endpoints. OTLP/gRPC typically defaults to `4317` and OTLP/HTTP to `4318`. Enabling remote sampling does not automatically enable the OTLP receiver, and vice versa.

### File-Based Policy in Jaeger v2

Example extension configuration:

```yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json

service:
  extensions: [remote_sampling]
```

Keep the strategy file versioned alongside the Jaeger release/config revision. The extension reloads automatically when the file content changes per documented behavior. Example JSON strategy similar to Jaeger v1:

```json
{
  "service_strategies": [
    {
      "service": "checkout-api",
      "type": "probabilistic",
      "param": 0.1,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.5
        }
      ]
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.01
  }
}
```

If no policy file is provided, the Jaeger v2 remote sampling extension uses a default probabilistic sampling probability of `0.001` (0.1%) per current version documentation. Do not let this default become an unintended production policy; declare `default_strategy` explicitly and inspect returned policies per service.

In Kubernetes deployments, mount the strategy file and expose sampling ports internally to authorized clients. Do not expose ports `5778/5779` to the Internet. Example Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-sampling
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: sampling-http
      port: 5778
      targetPort: 5778
    - name: sampling-grpc
      port: 5779
      targetPort: 5779
```

The Service only works if the Jaeger v2 instance has enabled the `remote_sampling` extension and listeners bind the proper interfaces. Verify container ports, Service `targetPort`, NetworkPolicies, and DNS from application namespaces.

### Adaptive Sampling

Jaeger v2 also supports adaptive sampling via the `remote_sampling` extension. The extension observes ingested spans, estimates traffic per service/endpoint, and tunes probabilities toward `target_samples_per_second`. New services/operations can use `initial_sampling_probability` until enough observations accumulate to compute a policy.

Adaptive sampling requires a `sampling_store` to persist traffic observations and computed probabilities. Supported backends in current docs include memory for all-in-one and stores such as Cassandra, Badger, Elasticsearch, and OpenSearch. Choose a store matching your topology and durability needs; memory state is lost on process restart.

Do not enable adaptive sampling without defining targets, initial probabilities, sampling storage, state retention, and failure behavior when storage is unavailable. Monitor actual sampling rates per service/operation to spot oscillating policies or missed targets.

## Remote Sampling and the OpenTelemetry SDK

The Jaeger remote sampling protocol and the standard OpenTelemetry sampler API are two distinct contracts. Even though Jaeger v2 serves the Jaeger Remote Sampling API, not every OpenTelemetry SDK calls that endpoint automatically. An SDK can only use it if a remote sampler or bridge compatible with the Jaeger protocol is supported in that language/runtime.

With standard OpenTelemetry SDKs, head samplers are typically configured inside the SDK or via environment variables. Example using a parent-based trace ID ratio sampler:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Meaning:

- Root traces are sampled with 10% probability.
- Child spans honor the parent's sampled decision under default parent-based rules.
- Context propagates using W3C Trace Context and Baggage.
- Spans export over OTLP/gRPC to Jaeger v2.

This is local/head sampling config; it does not fetch policies from the `remote_sampling` extension automatically. If centralized management is required, there are three options:

1. Use the Jaeger Remote Sampling protocol with a compatible SDK/bridge.
2. Centrally manage OTel SDK sampler configs through platform config, environment, or agent distributions.
3. Use tail sampling in the OpenTelemetry Collector/Jaeger pipeline when decisions must inspect the full trace after spans arrive.

Do not mix options without defining where the final decision is made. For instance, 10% head sampling at the SDK followed by tail sampling in the Collector cannot recover the 90% of traces already dropped by the SDK.

## Distinguishing Head Sampling and Tail Sampling

| Characteristic | Head Sampling | Tail Sampling |
|---|---|---|
| Decision timing | When trace/span starts | After Collector receives enough of the trace or `decision_wait` expires |
| Typical execution point | SDK or remote sampler | Collector processor |
| Application overhead | Records/exports only selected traces | May have to record/export all candidate traces to Collector |
| Keep error/slow traces by final outcome | Limited if outcome is unknown upfront | Can enforce policies on status, latency, attributes |
| Backend cost | Less data from the start | Consumes memory/CPU/network before dropping traces |
| Topology requirements | Parent-based decisions keep traces consistent | All spans of one trace must reach the same tail sampler instance or shared routing/state |

Jaeger v2 supports tail sampling through the OpenTelemetry Collector tail sampling processor. With multiple Collector replicas, you must route spans by Trace ID or design topology so all spans of a trace hit the same decision state. If spans of one trace scatter across independent instances, the tail sampler may decide with incomplete data.

Jaeger remote sampling is a mechanism for distributing head sampling policies; it is not tail sampling. Never use the two terms interchangeably in runbooks or migration designs.

## Propagating Context with W3C Trace Context

### Structure of `traceparent`

W3C Trace Context propagates context via the `traceparent` HTTP header with the format:

```text
<version>-<trace-id>-<parent-id>-<trace-flags>
```

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Components:

- `version`: format version, e.g., `00`.
- `trace-id`: 16 bytes (32 hex chars), shared across the whole trace.
- `parent-id`: 8 bytes (16 hex chars), the Span ID of the direct caller operation.
- `trace-flags`: bit flags; the least significant bit represents the sampled flag. `01` typically means sampled, `00` means not sampled.
- `tracestate`: optional vendor-specific metadata; does not replace Trace ID or parent ID.

All-zero Trace IDs and Span IDs are invalid. Propagators must validate headers before accepting them. Never patch malformed headers in custom middleware by trimming strings or padding arbitrary characters.

### Structure of Jaeger `uber-trace-id`

Legacy Jaeger propagation uses the header:

```http
uber-trace-id: 4bf92f3577b34da6a3ce929d0e0e4736:00f067aa0ba902b7:0000000000000000:1
```

Fields in order:

```text
trace-id:span-id:parent-span-id:flags
```

The Jaeger format historically supported both 64-bit and 128-bit trace IDs. W3C Trace Context requires 128-bit trace IDs. When converting formats, use a verified propagator/bridge to map IDs; do not zero-pad or rewrite IDs in custom middleware without understanding legacy client semantics.

Jaeger flags and W3C trace-flags must not be blindly copied byte-for-byte. Map sampled/debug semantics according to the propagator implementation. Jaeger's debug flag has no direct single-bit equivalent in W3C Trace Context.

### B3 Propagation

Some service meshes or Zipkin libraries use B3:

```http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
```

B3 also has a single-header form `b3`. During migration, inventory both single-header and multi-header formats; do not search for `X-B3-*` alone.

### Using Dual Propagation During Transition

A typical transition strategy:

1. Migrated services extract both W3C and active legacy formats.
2. Migrated services inject W3C as the standard format.
3. Inject Jaeger/B3 alongside only while unmigrated downstreams still cannot extract W3C.
4. Define explicit priority order when requests contain multiple headers.
5. Verify all formats carry matching Trace IDs and equivalent parent contexts.
6. Monitor the ratio of legacy-only requests; stop dual-injecting once all downstreams have migrated.

Do not configure multiple propagators in an “extract whichever comes first” fashion without defining precedence. If `traceparent` and `uber-trace-id` coexist with different Trace IDs, applications may select different contexts per hop and split the trace. Emit redacted diagnostic logs when conflicts are detected; never log full baggage.

OTel SDKs do not all bundle Jaeger or B3 propagators identically. Check specific packages/integrations before setting `OTEL_PROPAGATORS`; W3C `tracecontext,baggage` is the common baseline, whereas legacy propagators must be added via compatible implementations.

## Propagation Across HTTP and Message Brokers

### HTTP/RPC

On the caller side:

1. Retrieve the current span context.
2. Inject trace context into request headers or RPC metadata.
3. Send the request.

On the server side:

1. Extract context from the incoming carrier.
2. Start a server span with the extracted remote parent.
3. Attach service/resource attributes and end the span cleanly per lifecycle.

If a server starts a new root span despite an incoming `traceparent`, inspect middleware ordering, propagator registration, and context scope. Some frameworks require instrumentation initialization before routers/clients to intercept properly.

### Kafka and Asynchronous Processing

HTTP header propagation does not automatically carry context into Kafka messages. Producers must inject context into message headers; consumers must extract context from headers before processing.

For batch consumers reading multiple messages from different traces, a batch processing span can use span links to connect to multiple producer contexts instead of forcing all messages under one arbitrary parent. Choose parent vs. link according to operation semantics and OpenTelemetry messaging conventions.

When retrying or dead-lettering messages, preserve or link context under an explicit policy. Do not generate a fresh trace without links/references if origin tracing is needed during investigations.

### Baggage Is Not a Trace Parent

The W3C Baggage header carries supplemental key/value context. It does not determine Trace ID, Span ID, or parent-child hierarchy. Never use `baggage` instead of `traceparent`; nor should you put passwords, access tokens, emails, or sensitive payloads in baggage, since headers traverse many services and proxies.

## Verifying Trace Continuity

### Invariants to Check

A continuous distributed trace typically satisfies:

- All spans in the same request chain share the same Trace ID.
- Every span has a unique Span ID within the trace.
- For parent-child relationships, the child's `ParentSpanId` equals the parent's `SpanId`.
- Sampling flags and recording decisions align with the chosen policy.
- `service.name` accurately identifies the span-emitting service.
- No spans are lost to exporter queues, timeouts, processor filters, or storage rejections.

Context propagation only carries `SpanContext` (IDs, flags, tracestate); it does not carry entire spans, timestamps, attributes, events, or statuses. Thus, downstream services may show the right Trace ID while an intermediate span is still missing if that intermediate process failed to record/export its span.

### Sample Trace for Verification

Send a test request traversing at least three services:

```text
client
  └── frontend (server span A)
        └── checkout (server span B)
              └── payment (server span C)
```

Expected results:

| Span | Trace ID | Span ID | Parent Span ID | Service |
|---|---|---|---|---|
| A | T | A | root/empty | frontend |
| B | T | B | A | checkout |
| C | T | C | B | payment |

`T`, `A`, `B`, `C` are symbolic placeholders. In real data, Trace IDs must match, Span IDs must be distinct, and parent IDs must chain accurately.

If service B fails to export its span while still propagating context B to C, Jaeger may display A and C under the same Trace ID with C pointing to a parent B absent from storage. That is a trace gap, not a Trace ID discontinuity. Distinguish gaps caused by sampling/export failures from gaps where instrumentation never created the span.

### Verifying via Trace Search/API

1. Send a request carrying a non-sensitive test business correlation ID.
2. Capture the Trace ID from approved response headers or instrumentation debug logs.
3. Query the trace via Jaeger UI or Query API v3.
4. Inspect service list, span IDs, parent IDs, start/end timestamps, and status.
5. Compare spans at each hop against application/collector exporter metrics.
6. Repeat with both sampled and unsampled requests to confirm policy behavior.

Do not rely on internal UI endpoints as integration contracts. For automation, use the documented Jaeger Query API v3.

## Remote Sampling Verification Runbook

1. Identify whether the client uses the Jaeger v1 SDK, standard OTel SDK, or an SDK with a custom remote sampler.
2. Identify the policy source: Jaeger v1 collector file, Jaeger v2 `remote_sampling` extension, adaptive sampling, or OTel SDK config.
3. Verify the extension/server listens on the right HTTP `5778` or gRPC `5779` port.
4. Query the policy for the exact `service.name` and inspect `default_strategy`.
5. Compare the returned policy with the sampler type/parameter used by the runtime client.
6. Check client refresh interval, timeout, retries, and fallback when the endpoint is unreachable.
7. Send test traffic at sufficient volume to estimate actual sampling rates.
8. Compare sampled traces against expected policy over an adequate window; probabilities do not guarantee exact ratios on tiny samples.
9. Verify root and downstream spans honor parent sampled decisions.
10. Document policy changes, effective timestamps, and impacted services.

### Estimating Sampling Rates

If you send `N` independent requests through a probabilistic sampler with probability `p`, the expected number of retained traces is:

\[
E[Sampled] = N \times p
\]

For example, 100,000 requests with `p = 0.1` yields an expectation around 10,000 traces. Actual counts fluctuate around this value; do not raise alarms merely because a short window deviates by a few percent. Use sufficiently large windows and break down by service/operation.

With a rate-limiting sampler, the effective ratio depends on incoming traffic. If the sampler caps at 5 traces/s and traffic is only 2 requests/s, nearly 100% may be kept; if traffic climbs to 100 requests/s, the ratio drops near 5%.

## Propagation and Trace Continuity Verification Runbook

1. Pick a request flow spanning at least three services and a readily identifiable trace ID.
2. Inspect incoming headers at the gateway/first service: `traceparent`, `tracestate`, `uber-trace-id`, `b3`, or `X-B3-*`.
3. Inspect configured propagators at the entry service and downstream services.
4. Compare Trace IDs before/after each boundary; ensure middleware does not unintentionally start new roots.
5. Inspect outbound headers from callers and inbound extracted context on callees.
6. For messaging, verify context resides in message headers and is extracted by consumers.
7. Query the trace and compare `SpanId`/`ParentSpanId` hop by hop.
8. Inspect sampled flags, sampler policies, and exporter results on each service.
9. Inspect collector accepted/refused spans, exporter sent/failed spans, and queue drops.
10. Inspect storage writes and retention if spans exported cleanly but fail to appear in queries.
11. Repeat in staging with legacy-only headers, W3C-only headers, and dual-header requests.
12. Archive trace IDs, service versions, propagator configs, and validation outputs as migration evidence.

## Symptom and Root-Cause Matrix

| Symptom | Possible Cause | Check |
|---|---|---|
| Every service shows a separate trace | Downstream fails to extract propagation format | Inspect headers, propagators, and Trace ID per hop. |
| Same Trace ID but missing middle span | Service failed to record/export span, sampling, or exporter drop | Inspect sampled flag, instrumentation, and exporter metrics. |
| Downstream starts its own root span | Context not active or middleware did not extract | Check framework instrumentation order and context scope. |
| Sampling rate suddenly drops to 0.1% | Jaeger v2 `remote_sampling` lacks a policy file and uses default | Check `default_strategy` and `/sampling` response. |
| One service samples while downstream does not | Parent-based behavior or sampled flag lost/mutated | Inspect `traceparent` flags, propagators, and samplers. |
| Remote sampler times out | Wrong endpoint/port, network policy, disabled extension, or auth/TLS | Check 5778/5779, DNS, Service, and logs. |
| Only legacy services receive remote policy | New OTel SDK does not speak Jaeger remote sampling protocol | Check SDK implementation; configure OTel sampler or compatible bridge. |
| Traces split across Kafka | Producer did not inject or consumer did not extract message headers | Inspect messaging instrumentation/conventions. |
| Trace references non-existent parent ID | Parent span not exported or dropped by sampling/exporter | Check parent service spans and collector/exporter. |
| W3C and Jaeger headers carry different IDs | Dual propagation conflict or middleware creating context twice | Define extraction precedence and keep one valid context. |
| Baggage lost while trace stays continuous | Baggage propagator disabled or proxy strips header | Inspect `baggage` separately; do not confuse with Trace ID. |
| Trace search returns nothing despite exporter success | Querying wrong environment, retention, clock skew, or storage write semantics | Query the right backend/time range and verify storage. |

## Phased Transition Plan

### Phase 1: Baseline the v1 System

- Document per-service/operation sampling strategies and remote endpoints.
- Document propagation formats at ingress, service-to-service, and message brokers.
- Capture sample traces covering all hops and save parent-child trees.
- Measure trace retention rate, spans/trace, and baseline exporter failures.

### Phase 2: Standardize Propagation

- Enable W3C Trace Context extraction on capable services.
- Retain legacy extraction during transition.
- Adopt W3C as the standard injection format for migrated services.
- Test dual headers for zero conflicts and zero split traces.
- Migrate message producers/consumers to inject/extract context in message metadata.

### Phase 3: Migrate Sampling

- If legacy clients use Jaeger remote sampling, verify Jaeger v2 `remote_sampling` extension and API compatibility.
- For standard OTel SDKs, set samplers explicitly via SDK/env or deploy a compatible remote sampler if centralized protocol policies are truly required.
- If using tail sampling, design collector Trace-ID routing, `decision_wait`, memory limits, and failure modes.
- Compare sampling rates and trace completeness between v1 and v2 in staging.

### Phase 4: Migrate Export to OTLP

- Configure OTLP/gRPC `4317` or OTLP/HTTP `4318` on Jaeger v2/Collector.
- Verify TLS, auth, retries, timeouts, and queues.
- Migrate a canary service, checking trace continuity and storage/query.
- Expand across service groups after meeting criteria.

### Phase 5: Retire Legacy Propagation and Endpoints

- Count requests still transmitting `uber-trace-id` or B3.
- Confirm all downstreams extract W3C.
- Stop dual-injecting group by group.
- Close legacy receivers/sampling endpoints only when zero dependent clients remain.
- Archive migration evidence and rollback paths.

Do not shut down the remote sampling endpoint merely because trace ingestion moved to OTLP. Sampling policy and export protocol can migrate on separate timelines; confirm the last client stopped calling the endpoint before retiring it.

## Verification Completion Checklist

- [ ] Determined whether clients use the Jaeger remote sampler or an OTel SDK sampler.
- [ ] Verified Jaeger v1/v2 sampling endpoints, ports, and policy sources.
- [ ] Enabled `remote_sampling` extension if Jaeger Remote Sampling protocol is needed on v2.
- [ ] Declared `default_strategy` explicitly instead of accidentally relying on the 0.1% default.
- [ ] Verified service/operation policies and refresh/fallback behavior.
- [ ] Distinguished Jaeger remote head sampling from OTel tail sampling.
- [ ] Documented inbound/outbound propagation formats at every service boundary.
- [ ] Verified W3C `traceparent` extract/inject; preserved `tracestate` per policy.
- [ ] Retained legacy `uber-trace-id`/B3 only within an owned, time-boxed phase.
- [ ] Eliminated conflicts across multiple propagation headers.
- [ ] Verified Kafka/message producers and consumers pass context in message metadata.
- [ ] Confirmed unified Trace IDs, unique Span IDs, and accurate parent chains.
- [ ] Confirmed sampling flags behave consistently under parent-based policy.
- [ ] Distinguished missing spans caused by sampling, instrumentation, exporters, or storage.
- [ ] Tested sampled/unsampled, legacy-only, and W3C-only requests.
- [ ] Archived sample traces, version/config evidence, and rollback criteria for each migration wave.

## Key Takeaways

Remote sampling, propagation, and export are three distinct mechanisms. Classic Jaeger v1 clients can fetch centralized policies; Jaeger v2.23 still supports the Jaeger Remote Sampling protocol via the `remote_sampling` extension, HTTP `5778/sampling`, and gRPC `5779`. However, standard OTel SDKs do not automatically act as Jaeger remote samplers; verify each language's implementation or configure native OTel samplers. Jaeger v2 also supports tail sampling via Collector processors, which makes decisions after receiving traces—unlike remote head sampling.

To keep traces continuous, services must propagate Trace IDs, parent Span IDs, and sampling flags cleanly. W3C `traceparent` is the common target format; `uber-trace-id` and B3 can remain during dual propagation if SDKs have compatible propagators. Verify both HTTP and message metadata, trace Trace ID/Span ID/ParentSpanId across every hop, and distinguish trace gaps from missing span exports versus split traces from dropped context. Retire legacy sampling/propagation only after runtime evidence proves zero workloads depend on them.

## References

- [Jaeger v1.76 – Sampling](https://www.jaegertracing.io/docs/1.76/architecture/sampling/): Head sampling, Jaeger client remote sampler, strategies file, and adaptive sampling in v1.
- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): Head/tail sampling, `remote_sampling` extension, file-based, and adaptive sampling.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Remote sampling HTTP `5778` and gRPC `5779`, plus ingest/query APIs.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): Jaeger roles and using the OpenTelemetry Collector.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, sampled flag, and `tracestate` specification.
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): Passing context across services and processes.
- [OpenTelemetry – Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): Trace ID, Span ID, parent relationships, links, and trace gaps.
- [OpenTelemetry – SDK Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/): Samplers, parent-based sampling, and recording/sampled flags.
- [OpenTelemetry – Propagators API](https://opentelemetry.io/docs/specs/otel/context/api-propagators/): W3C Trace Context and B3 propagator requirements.