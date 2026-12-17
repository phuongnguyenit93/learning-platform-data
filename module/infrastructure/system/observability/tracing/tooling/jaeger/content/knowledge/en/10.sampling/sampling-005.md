# Remote Sampling and SDKs Supporting the Jaeger Protocol

Remote sampling allows sampling policies to be managed centrally in Jaeger and distributed to SDKs that generate traces. Instead of modifying sampling rates in each individual application, operators can define policies per service or operation in the backend; SDKs periodically fetch the configuration and decide which traces to record right when a trace starts.

Jaeger v2 exposes the Remote Sampling API over HTTP and gRPC through the `remote_sampling` extension. This API uses the Jaeger Remote Sampling protocol, defined in `sampling.proto`. It is a protocol for fetching sampling configuration, separate from the trace ingestion protocol. Applications can fetch policies via remote sampling ports 5778 or 5779 while sending spans to the OTLP receiver on ports 4317 or 4318.

Not every OpenTelemetry SDK includes the Jaeger Remote Sampler. OpenTelemetry Java has a dedicated extension `JaegerRemoteSampler`; other SDKs must be checked for version and actual support. Native Jaeger clients/SDKs have been retired; for new applications, prefer the OpenTelemetry API/SDK and only retain legacy Jaeger protocols when planned compatibility is required.

This lesson covers remote sampling architecture, configuring strategies per service and operation, Jaeger v2 HTTP/gRPC endpoints, Java SDK configuration, distinguishing the sampling API from trace ingestion, integrating via Collector, and diagnosing issues when SDKs fail to fetch policies.

## Learning Objectives

After this lesson, you will be able to:

- Explain remote sampling and distinguish it from local head sampling and tail sampling.
- Describe the flow of an SDK querying the Jaeger Remote Sampling API.
- Configure the Jaeger v2 `remote_sampling` extension with a strategy file.
- Define probabilistic and rate-limiting strategies per service.
- Define operation strategies and understand the limitation of rate limiting per operation.
- Distinguish the HTTP Remote Sampling API on port 5778 from the gRPC API on port 5779.
- Configure OpenTelemetry Java `JaegerRemoteSampler` via environment variables or system properties.
- Identify which SDKs support the Jaeger protocol and avoid assuming all SDKs are compatible.
- Integrate the OpenTelemetry Collector as a proxy or policy distribution point.
- Diagnose policy-fetching failures, mismatched service names, unexpected sampling rates, and missing traces.

## 1. What Problem Does Remote Sampling Solve?

Head-based sampling makes decisions right when a trace starts. If each service configures its own sampling rate independently, management across a multi-microservice system becomes difficult. Policy changes may require updating configurations, redeploying, or restarting many applications.

Remote sampling decouples policies from the application deployment lifecycle:

1. Operators define policies in Jaeger.
2. Jaeger serves policies via the Remote Sampling API.
3. SDKs periodically fetch policies and cache the active policy in memory.
4. When a new trace begins, the sampler applies the strategy by service or operation.
5. If the trace is selected, the SDK records spans and the exporter sends data to Jaeger via OTLP or a compatible receiver.

```mermaid
sequenceDiagram
    participant O as Operator
    participant J as Jaeger v2
    participant S as Java SDK
    participant A as Application
    participant Q as OTLP Receiver
    participant DB as Trace Storage
    O->>J: Update sampling strategies
    S->>J: Poll policy periodically (gRPC/HTTP)
    J-->>S: Service / operation strategies
    A->>S: Start new request
    S->>S: Decide sampled / not sampled
    S->>A: Record span if selected
    A->>Q: Export OTLP spans
    Q->>DB: Write trace
```

Remote sampling is a form of head-based sampling. The SDK decides before the entire trace finishes, so it can reduce span recording overhead and backend data volume. This differs from tail sampling, where a collector must receive and buffer spans before deciding to keep or drop the entire trace.

### Benefits

- **Centralized management:** change sampling rates without editing each application.
- **Per-service policies:** critical services can be sampled more heavily than less critical ones.
- **Per-operation policies:** checkout endpoints can be sampled at 100%, while health checks can be set to 0%.
- **Traffic-driven adjustment:** adaptive sampling can compute probabilities to target a desired traces-per-second rate.
- **Suitable for multi-service systems:** compatible SDKs fetch policies from a single backend or Collector.

### Limitations

- The SDK must support the Jaeger Remote Sampling protocol or have the corresponding extension.
- Policies only update when the SDK polls; changes do not necessarily take effect instantaneously.
- The SDK needs connectivity to the sampling endpoint and must know the exact service name.
- Decisions occur at the start of the trace; remote sampling cannot prioritize error traces based on outcomes that only appear when the request ends.
- Low sampling rates may prevent a specific request from being recorded even when the backend is operating normally.

## 2. How Remote Sampling Differs from Trace Ingestion

The Remote Sampling API and trace ingestion serve two independent flows:

| Flow | Jaeger v2 Default Endpoint | Purpose |
|---|---|---|
| Remote sampling HTTP | TCP 5778, `/sampling` | SDK fetches sampling strategy by service |
| Remote sampling gRPC | TCP 5779, `jaeger.api_v2.SamplingManager` | SDK fetches sampling strategy via Protobuf |
| OTLP/gRPC ingestion | TCP 4317 | SDK sends recorded spans |
| OTLP/HTTP ingestion | TCP 4318, `/v1/traces` | SDK sends spans over HTTP |
| Jaeger UI / Query HTTP | TCP 16686 | Users search and view traces |
| Query gRPC | TCP 16685 | Clients query traces via API |

A Java application may need two connections to Jaeger:

- A connection to `jaeger:5779` to fetch remote sampling policies.
- A connection to `jaeger:4317` to export spans via OTLP/gRPC.

If the sampling endpoint works while the OTLP receiver fails, the SDK can still fetch policies and mark traces sampled, but spans are not stored. Conversely, the OTLP receiver can accept traces from applications using local samplers even when the remote sampling endpoint is disabled.

Do not configure `JaegerRemoteSampler` to point to port 4317 or 4318. Those two ports ingest traces; they do not serve SamplingManager.

## 3. Jaeger v2 Remote Sampling API

Jaeger v2 provides two protocols for the Remote Sampling API:

| Protocol | Port | API | Format |
|---|---:|---|---|
| HTTP | 5778 | `GET /sampling?service=<service-name>` | JSON via Protobuf-to-JSON mapping |
| gRPC | 5779 | `jaeger.api_v2.SamplingManager` | Jaeger Protobuf |

The API is defined in `sampling.proto`. This is a Jaeger-specific protocol, not OTLP. Jaeger v2 marks the Remote Sampling Configuration API as stable.

### HTTP API

Example querying the policy for service `checkout`:

```bash
curl "http://localhost:5778/sampling?service=checkout"
```

The response is JSON mapped from Protobuf JSON. A probabilistic response may look like:

```json
{
  "strategyType": "PROBABILISTIC",
  "probabilisticSampling": {
    "samplingRate": 0.2
  }
}
```

The actual response depends on the configured service and operation strategies. Jaeger-compatible SDKs use this response to update their sampler.

### gRPC API

The Java OpenTelemetry JaegerRemoteSampler uses the Jaeger Remote Sampling protocol over gRPC. In Jaeger v2, gRPC SamplingManager listens on port 5779 by default.

Protobuf service name:

```text
jaeger.api_v2.SamplingManager
```

When configuring the Java SDK, the endpoint must point to the gRPC sampling server, e.g., `http://localhost:5779` in a local non-TLS environment. In Kubernetes, the endpoint is typically an internal Service DNS name, such as `http://jaeger.observability.svc.cluster.local:5779`.

### Differences from Jaeger v1

Common Remote Sampling ports in Jaeger v1 were 14268 for HTTP `/api/sampling` and 14250 for gRPC. Jaeger v2 defaults to 5778 for `/sampling` and 5779 for SamplingManager.

Do not copy v1 endpoints into v2 configurations without checking. Port 14268 in Jaeger v1 also served trace ingestion via `/api/traces`, so clearly distinguish APIs and versions.

## 4. Enabling the remote_sampling Extension in Jaeger v2

Jaeger v2 uses YAML following the OpenTelemetry Collector model. The remote sampling endpoint is provided by the `remote_sampling` extension. The extension must be declared and activated under `service.extensions`.

Example file-based sampling configuration:

```yaml
service:
  extensions:
    - jaeger_storage
    - jaeger_query
    - remote_sampling
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      memory_store:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: memory_store
    http:
      endpoint: 0.0.0.0:16686

  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: memory_store
```

In the example:

- `remote_sampling` enables the Remote Sampling API.
- `file.path` points to the JSON file containing per-service strategies.
- `service.extensions` must list `remote_sampling`.
- OTLP receivers still use 4317/4318 to ingest spans.
- Memory storage is only for local development; production requires a persistent backend.

Jaeger v2 can configure HTTP/gRPC sampling endpoints via the extension. If no other endpoints are specified, the default ports are 5778 and 5779. During deployment, verify the binary includes the `remote_sampling` component and check startup logs to confirm the endpoints bound successfully.

### Behavior When No Strategy File Is Provided

If no remote sampling strategy is configured, Jaeger returns a default probabilistic policy with probability 0.001, equivalent to 0.1%, for all services. Do not confuse this with the default sampler of every OpenTelemetry SDK. Once an SDK is configured to use JaegerRemoteSampler, it fetches policies from the backend and applies its sampler-configured fallback if it cannot fetch a policy.

In test environments, explicitly configure `default_strategy` to prevent a very low rate from misleading learners into thinking the exporter is broken.

## 5. Defining File-Based Strategies

The strategy file describes the default sampling policy, per-service policies, and per-operation overrides. Jaeger automatically reloads the file when contents change, allowing policy updates without modifying individual applications.

Example `sampling-strategies.json`:

```json
{
  "service_strategies": [
    {
      "service": "checkout",
      "type": "probabilistic",
      "param": 0.25,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 1.0
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    },
    {
      "service": "payment",
      "type": "ratelimiting",
      "param": 5
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05,
    "operation_strategies": [
      {
        "operation": "GET /health",
        "type": "probabilistic",
        "param": 0.0
      },
      {
        "operation": "GET /metrics",
        "type": "probabilistic",
        "param": 0.0
      }
    ]
  }
}
```

Explanation:

- `service_strategies` holds dedicated policies per service.
- `service` must match the service name the SDK sends when requesting sampling policies.
- `type` specifies the sampler: `probabilistic` or `ratelimiting`.
- `param` for probabilistic is a probability between 0 and 1.
- `param` for ratelimiting is the maximum trace rate per second.
- `operation_strategies` allows overrides by operation/span name.
- `default_strategy` applies to services without a dedicated entry and can hold shared operation strategies.

In the example:

- Service `checkout` is sampled at 25% overall.
- Operation `POST /checkout` on checkout is sampled at 100%.
- Operation `GET /health` on checkout has sampling disabled.
- Service `payment` is capped at roughly 5 traces per second.
- Other services are sampled at 5%, except health and metrics endpoints which have probability 0.

### Limitations of Operation Strategies

Jaeger remote sampling supports both probabilistic and ratelimiting strategy types at the service level. However, `ratelimiting` is not supported inside `operation_strategies`; per-operation strategies only use probabilistic.

The operation name must match the span name used by the SDK. If Java instrumentation names a span `POST /checkout` while the policy specifies `checkout.submit`, the override may not apply. Verify the actual span name in Jaeger before configuring operation strategies.

### Updating Policies

File update workflow:

1. Save the new JSON version to the file referenced by the extension.
2. Validate JSON syntax and verify service/operation names are accurate.
3. Replace the file atomically if the deployment system allows, avoiding Jaeger reading a partially written file.
4. Monitor extension logs to confirm the file reloaded.
5. Verify an SDK has polled the updated policy.
6. Send test requests and observe the trace ratio over a sufficiently long window.

Probabilistic rates are statistical expectations, not exact guarantees for every small batch. For example, a 10% probability does not mean exactly one out of every 10 requests is kept; a sufficiently large request volume is needed to observe the trend.

## 6. Probabilistic and Rate-Limiting Samplers

### Probabilistic Sampler

A probabilistic sampler decides randomly based on the configured probability:

- `param: 1.0`: selects nearly all traces.
- `param: 0.5`: selects about half on average.
- `param: 0.1`: selects about one-tenth on average.
- `param: 0.0`: selects no new traces for that operation.

This sampler fits when you want to control data ratios by service or operation. Note that the probability applies to new traces at the starting point, not as an independent span-filtering ratio at each service.

### Rate-Limiting Sampler

A rate-limiting sampler uses a leaky bucket mechanism to cap the sampling rate. For instance, `param: 5` means the service is sampled at approximately 5 traces per second according to the limiter.

This sampler is useful for high-traffic or bursty services where a fixed percentage could produce excessive trace volume swings. However, a rate limit is not an absolute quota per minute or hour; understand the bucket mechanism and test behavior during traffic spikes.

### Choosing a Strategy Type

| Need | Strategy |
|---|---|
| Keep a steady trace ratio per service | Probabilistic |
| Cap traces per second for high-traffic services | Rate limiting |
| Prioritize critical endpoints | Operation-level probabilistic |
| Drop health check and metrics endpoints | Operation-level probabilistic with 0 |
| Adjust to observed real-time traffic | Adaptive sampling |

Do not use sampling as a substitute for load control or resource limits. If exporters or storage are overloaded, monitor throughput, queues, retries, and backend capacity alongside sampling rates.

## 7. Adaptive Sampling

File-based sampling requires operators to set ratios manually. Adaptive sampling automatically observes traffic and calculates probabilities for each service/endpoint pair to target a desired traces-per-second goal.

For example, the target is collecting around 10 traces/second per endpoint. When a new service appears, Jaeger uses `initial_sampling_probability` initially. After gathering enough data, the adaptive sampling processor calculates new probabilities based on actual traffic.

Adaptive sampling has two parts:

- The `adaptive_sampling` processor observes spans and calculates sampling probabilities.
- The `remote_sampling` extension serves calculated policies to SDKs via the Remote Sampling API.

Adaptive sampling requires a `sampling_store` to store traffic data and computed probabilities. Backends supported by Jaeger v2.23 include memory for all-in-one, Cassandra, Badger, Elasticsearch, and OpenSearch.

Example extension config skeleton:

```yaml
extensions:
  remote_sampling:
    adaptive:
      sampling_store: sampling_backend
      initial_sampling_probability: 0.1
```

This is an illustrative extension snippet; a complete configuration must declare the sampling backend, adaptive sampling processor, and corresponding pipelines per the examples for the running Jaeger version.

Adaptive sampling does not mean every error trace will be kept. It adjusts probabilities based on service/endpoint traffic; if you need to prioritize error traces based on completed outcomes, evaluate tail sampling at the collector. The two strategies solve different goals.

## 8. OpenTelemetry Java JaegerRemoteSampler

OpenTelemetry Java provides the `JaegerRemoteSampler` extension to use the Jaeger Remote Sampling protocol. This is the choice for Java SDKs that need to receive centralized policies from Jaeger v2.

Artifact:

```xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-sdk-extension-jaeger-remote-sampler</artifactId>
</dependency>
```

Manage versions via the OpenTelemetry BOM so the extension and SDK stay on compatible versions.

### Configuration via Environment Variables

Example Java application using gRPC remote sampling:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317

export OTEL_TRACES_SAMPLER=parentbased_jaeger_remote
export OTEL_TRACES_SAMPLER_ARG=endpoint=http://jaeger:5779,pollingIntervalMs=5000,initialSamplingRate=0.1

java -jar checkout.jar
```

Meaning:

- `OTEL_SERVICE_NAME` specifies the service name used when fetching policies.
- `OTEL_TRACES_EXPORTER=otlp` enables the trace exporter.
- `OTEL_EXPORTER_OTLP_ENDPOINT` points to Jaeger's OTLP receiver.
- `OTEL_TRACES_SAMPLER=parentbased_jaeger_remote` chooses a sampler whose root is JaegerRemoteSampler while respecting the parent's sampling decision.
- `endpoint` in sampler arg points to the gRPC Remote Sampling API, not the OTLP receiver.
- `pollingIntervalMs=5000` requests policy updates every 5 seconds.
- `initialSamplingRate=0.1` is the fallback probability used before the sampler successfully fetches a policy.

If using the `jaeger_remote` sampler directly, the root sampling policy comes from JaegerRemoteSampler. In a multi-service system, the `parentbased_jaeger_remote` variant is usually preferable because downstream services continue respecting the sampled decision propagated from the parent.

### Configuration via System Properties

Corresponding system properties:

```bash
java \
  -Dotel.service.name=checkout \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://jaeger:4317 \
  -Dotel.traces.sampler=parentbased_jaeger_remote \
  -Dotel.traces.sampler.arg=endpoint=http://jaeger:5779,pollingIntervalMs=5000,initialSamplingRate=0.1 \
  -jar checkout.jar
```

If a Java application configures its SDK manually in code, the sampler extension must be registered when building the SDK. If using the Java agent, verify that the agent distribution bundles/loads a compatible Jaeger Remote Sampler extension; do not assume every agent build pre-packages this module.

### Endpoint and Fallback

`endpoint` must include the scheme, hostname, and port of the gRPC sampling server. In internal plaintext environments `http://` can be used; when Jaeger enables TLS, use the appropriate scheme and trust configuration for that endpoint.

`initialSamplingRate` ranges from 0 to 1. It is used when the sampler cannot fetch policies from the backend before the first successful fetch. Once a policy is received, the sampler applies the remote policy until the next update. Do not set fallback to 0 if the application needs to keep collecting traces while the sampling server is temporarily unavailable.

## 9. Which SDKs Support the Jaeger Protocol?

Distinguish three concepts:

1. **Jaeger Remote Sampling protocol:** the API for fetching policies over HTTP/gRPC.
2. **Jaeger trace ingestion protocol:** legacy formats such as Thrift or Jaeger Protobuf used to send spans.
3. **OTLP:** the OpenTelemetry standard protocol for sending spans to Jaeger v2.

An SDK can support remote sampling while sending traces via OTLP. It does not need to send spans using the legacy Jaeger protocol.

| SDK / Client | Jaeger Remote Sampling | Recommended Trace Transport |
|---|---|---|
| OpenTelemetry Java SDK with JaegerRemoteSampler extension | Yes, via Jaeger Remote Sampling gRPC protocol | OTLP |
| OpenTelemetry Java SDK without sampler extension | No JaegerRemoteSampler until a compatible module is added | OTLP with a supported sampler |
| OpenTelemetry Java Agent | Depends on agent distribution and loaded extensions | OTLP |
| OpenTelemetry SDKs for other languages | Depends on language, version, and extensions; not present by default | OTLP |
| Native Jaeger client SDKs | Available in legacy clients with corresponding remote samplers; clients are retired | Plan migration to OpenTelemetry SDK |

Jaeger's migration documentation lists Jaeger client libraries as retired and recommends OpenTelemetry SDKs for new applications. The documentation also notes that remote sampler support varies across languages; do not assume Python, Node.js, Go, or .NET all share the same capability simply because Java has an extension.

### Java Remote Sampler and the Jaeger Protocol

OpenTelemetry Java JaegerRemoteSampler uses the Jaeger sampling protocol over gRPC. The extension artifact must be on the SDK's classpath. Sampler configuration can be supplied via environment variables or system properties per OpenTelemetry SDK configuration.

This differs from using the Java agent and merely setting `OTEL_TRACES_SAMPLER=jaeger_remote`: if the sampler class is not loaded, configuration will error out or fail to instantiate the expected sampler. Verify dependencies/extensions and read SDK startup logs.

### Native Jaeger Clients

Legacy Jaeger clients once provided remote-controlled samplers and proprietary propagation mechanisms. These clients were retired in 2022. They may still operate in legacy systems but should not be chosen for new services.

For applications currently using OpenTracing, you can migrate incrementally to the OpenTelemetry SDK and an appropriate OpenTracing shim/bridge. After migration, prefer W3C Trace Context for propagation and OTLP for exporting spans. Remote sampling can be retained if the SDK and extension version support the Jaeger protocol.

## 10. OpenTelemetry Collector as a Sampling Proxy

The OpenTelemetry Collector supports the Jaeger Remote Sampling protocol. The Collector can:

- Serve static sampling configurations from a file.
- Forward requests to the Jaeger backend.
- Act as a local sampling endpoint near applications to simplify network configuration.
- Centralize policies at a gateway or proxy depending on architecture.

A sidecar/agent architecture:

```mermaid
flowchart LR
    A["Java application"] --> B["Local OTel Collector"]
    B -->|Remote Sampling API| C["Jaeger v2"]
    A -->|OTLP spans| B
    B -->|OTLP| C
    C --> D["Storage"]
```

When using a sidecar, applications can point both the sampling endpoint and trace export endpoint to the collector on localhost. The collector receives policy requests and serves or proxies them to Jaeger. This prevents applications from needing to know the Jaeger backend address in the cluster.

A centralized gateway can be suitable when managing many services or integrating adaptive sampling. However, consider availability, polling latency, policy caching, and the load capacity of the sampling service.

Not every OpenTelemetry Collector distribution includes the Jaeger Remote Sampling Extension. Check the distribution's component list and actual version before deploying.

## 11. Deploying Remote Sampling on Kubernetes

The remote sampling endpoint must be reachable from application pods. In Kubernetes, an internal Service can expose both sampling ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: sampling-http
      port: 5778
      targetPort: 5778
      protocol: TCP
    - name: sampling-grpc
      port: 5779
      targetPort: 5779
      protocol: TCP
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
  type: ClusterIP
```

A Java service in an application namespace can be configured as:

```yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: grpc
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4317
  - name: OTEL_TRACES_SAMPLER
    value: parentbased_jaeger_remote
  - name: OTEL_TRACES_SAMPLER_ARG
    value: endpoint=http://jaeger.observability.svc.cluster.local:5779,pollingIntervalMs=5000,initialSamplingRate=0.1
```

The service name `jaeger`, namespace `observability`, and label selectors are examples. Replace them with your cluster's real Service/namespace names. Ensure:

- Jaeger enables the `remote_sampling` extension.
- The Service has an EndpointSlice pointing to ready pods.
- NetworkPolicies allow Java pods to connect to port 5779 or 5778.
- The OTLP receiver is exposed and reachable on 4317/4318.
- TLS, mTLS, or service mesh is configured consistently if connections need protection.
- The sampling endpoint is exposed only within the necessary network scope; do not expose it uncontrolled to the Internet.

If Jaeger runs multiple replicas, all replicas must serve the same consistent sampling policy. With file-based policies, mount the same file/config version to every replica or implement a synchronized file distribution mechanism. If replicas serve different policies, SDKs may receive differing rates depending on which replica handles the poll.

## 12. Security and Operations for the Sampling Endpoint

The Remote Sampling API is typically read-only for policies, yet it remains an internal endpoint that can disclose service names, operations, and sampling rates. Restrict access by network and application identity.

Recommended measures:

- Allow only necessary applications/collectors to reach ports 5778/5779.
- Use TLS or mTLS when traffic traverses untrusted networks or multiple security zones.
- Do not expose the sampling API publicly without an explicit requirement.
- Manage strategy files in Git with reviews and access controls.
- Do not include sensitive data in operation names or service names.
- Track policy changes and approvers.
- Maintain reasonable default/fallback sampling when the backend is temporarily unreachable.
- Test policy changes before rolling them out to all services.

Sampling policies directly affect incident observability. Too low a rate can lose samples needed for investigation; too high a rate can drive up costs and storage load. Policies should reflect traffic, service criticality, SLOs, and investigation needs.

## 13. Diagnosing Remote Sampling

| Symptom | Possible Cause | How to Check |
|---|---|---|
| SDK fails to fetch policy | Sampling extension not enabled or wrong endpoint | Check `service.extensions`, ports 5778/5779, and Jaeger logs |
| HTTP returns 404 | Wrong path or using v1 endpoint | Use `/sampling?service=...` on Jaeger v2 port 5778 |
| gRPC UNAVAILABLE | DNS, port, TLS, or HTTP/2 failure | Check SamplingManager on 5779 and network path from Java pod |
| Policy always uses fallback | SDK has not fetched policy successfully | Check sampler endpoint, service name, SDK logs, and network permissions |
| Unusually low sampling rate | File lacks service strategy, low default strategy, or unconfigured | Check `service_strategies`, `default_strategy`, and `param` values |
| Operation policy not applied | Operation name does not match span name | Open trace/SDK logs and compare actual operation names |
| Service has policy but no traces | SDK sampler selected trace, but exporter/OTLP failed | Check exporter endpoint 4317/4318 separately |
| Downstream service makes different decisions | Not using parent-based sampler or broken propagation | Use `parentbased_jaeger_remote` and check trace context |
| File updated but SDK policy unchanged | File not reloaded or SDK has not polled yet | Check extension logs and polling interval |
| Java reports sampler does not exist | Missing Jaeger remote sampler extension or incompatible version | Check dependencies and SDK initialization logs |

### Investigation Steps

**Step 1 — Verify the SDK supports the sampler.** For Java, check the `opentelemetry-sdk-extension-jaeger-remote-sampler` artifact and sampler configuration. If using an agent, verify the extension is loaded.

**Step 2 — Verify the service name.** Compare `OTEL_SERVICE_NAME` against the `service` field in JSON. A name mismatch causes the SDK to receive the default policy instead of the expected service policy.

**Step 3 — Check the sampling endpoint.** Test HTTP `GET /sampling?service=checkout` on 5778 or check gRPC SamplingManager on 5779. Run from the application's actual network namespace.

**Step 4 — Inspect the strategy file.** Confirm JSON is valid and service/default strategies are accurate. Compare operation names with actual span names.

**Step 5 — Check polling and fallback.** Inspect `pollingIntervalMs`, `initialSamplingRate`, and sampler logs. If the endpoint was unreachable initially, the SDK may continue using fallback.

**Step 6 — Check parent-based behavior.** Confirm downstream services respect the parent's sampled decision and trace context is propagated across HTTP/gRPC/message brokers.

**Step 7 — Check export separately.** If the SDK decides sampled but Jaeger has no traces, check the OTLP exporter, receiver, processors, storage, and Query. The sampling endpoint does not ingest spans on behalf of the exporter.

## 14. Hands-On Lab: Controlling Sampling for the checkout Service

Goal: set a 100% policy for a test checkout operation, 10% for remaining operations, and disable sampling for health checks.

**Step 1 — Create the strategy file.**

```json
{
  "service_strategies": [
    {
      "service": "checkout",
      "type": "probabilistic",
      "param": 0.1,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 1.0
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05
  }
}
```

**Step 2 — Enable remote_sampling.** Reference the file in the Jaeger v2 extension and add `remote_sampling` to `service.extensions`.

**Step 3 — Test the HTTP API.**

```bash
curl "http://localhost:5778/sampling?service=checkout"
```

Verify the response returns the strategy for service `checkout`.

**Step 4 — Configure the Java SDK.**

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_TRACES_SAMPLER=parentbased_jaeger_remote
export OTEL_TRACES_SAMPLER_ARG=endpoint=http://localhost:5779,pollingIntervalMs=5000,initialSamplingRate=0.1
```

Launch the Java application with the JaegerRemoteSampler extension included.

**Step 5 — Send requests.** Send multiple requests to `POST /checkout`, regular endpoints, and `GET /health`. Use a sufficiently long window to observe trends.

**Step 6 — Compare results.** In the Jaeger UI, filter by service `checkout` and compare trace counts by operation. The checkout operation is selected with 100% probability, regular operations around 10%, and health checks 0% per policy.

**Step 7 — Update the policy.** Change the service sampling rate from 0.1 to 0.2, save the file, and wait for Jaeger reload and SDK polling. Send additional requests to confirm the new policy.

Expected outcome: you can distinguish where policies are defined, where the SDK fetches policies, where the SDK makes sampling decisions, and where the exporter sends traces.

## 15. Deployment Checklist

- [ ] Jaeger v2 enables the `remote_sampling` extension.
- [ ] Sampling HTTP/gRPC endpoints are bound and published on the right ports.
- [ ] SDK supports the Jaeger Remote Sampling protocol.
- [ ] Java SDK includes a compatible JaegerRemoteSampler extension.
- [ ] Service name in the SDK matches the strategy file.
- [ ] Operation strategies match actual span names.
- [ ] Probabilistic `param` is between 0 and 1.
- [ ] Rate-limiting is used only in service strategies, not in operation strategies.
- [ ] An explicit default strategy is configured; not accidentally relying on the 0.1% default.
- [ ] Polling interval and initial sampling rate are appropriate.
- [ ] Parent-based sampler is used when downstream services must respect parent decisions.
- [ ] Sampling API and OTLP trace ingestion are configured separately.
- [ ] Network endpoints and TLS are verified from application pods.
- [ ] Policy files are reviewed, versioned, and distributed consistently across replicas.
- [ ] Policy changes are tested and trace ratios monitored post-rollout.
- [ ] Handling is planned for when the sampling backend is temporarily unreachable.

## Conclusion

Jaeger v2 remote sampling is a centrally managed head-based sampling mechanism. Jaeger serves policies over HTTP 5778 or gRPC 5779; compatible SDKs periodically poll policies and then decide which traces to record. OpenTelemetry Java supports JaegerRemoteSampler via a dedicated extension and can independently send spans to Jaeger over OTLP 4317/4318. Clearly distinguish the two endpoints, verify each SDK's support, set accurate service/operation strategies, and monitor fallbacks when the sampling service is unavailable.

## References

- [Jaeger v2.23 — Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2.23 — APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger — Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/)
- [OpenTelemetry Java — Configure the SDK](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry — Trace SDK Specification](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [OpenTelemetry — SDK Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
