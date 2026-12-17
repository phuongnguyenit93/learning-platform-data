# Configuring File-Based remote_sampling and Per-Service, Per-Operation Policies

## Objectives and Context

In systems with many services, setting samplers separately in each application forces sampling changes through multiple configs and deployments. When traffic increases or a specific service requires investigation, operations teams often want to adjust sampling rates centrally without editing code across all services.

Jaeger v2 supports **remote sampling**: the application SDK periodically fetches sampling policies from the Jaeger backend. Jaeger can generate policies from a JSON file managed alongside deployment configurations. This file describes sampling ratios or rate limits by `service.name`, and can also define specific rules for individual operations of a service.

This topic belongs to the **Sampling** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The goal is to understand how to enable the `remote_sampling` extension in Jaeger v2, write strategy files, define default and per-service/operation policies, connect compatible SDKs, and verify policies actually take effect.

## How Does Remote Sampling Work?

Remote sampling is a form of **head-based sampling**. The sampling decision is made when the trace starts, usually in the application SDK. The SDK queries the remote sampling service to obtain the policy matching its service name, then applies that policy to new traces.

```mermaid
flowchart LR
    FILE[Sampling strategies JSON] --> EXT[Jaeger v2 remote_sampling extension]
    EXT --> API[HTTP /sampling or gRPC API]
    SDK[OpenTelemetry SDK with JaegerRemoteSampler] -->|Poll periodically| API
    SDK --> DEC[Sampler decides at start of trace]
    DEC -->|Selected span| OTLP[OTLP exporter]
    OTLP --> J[Jaeger v2 OTLP receiver]
    J --> PIPE[Trace pipeline and storage]
```

Separated roles:

- **The JSON file** defines the policies Jaeger will return.
- **The `remote_sampling` extension** reads policies and serves the Remote Sampling API over HTTP/gRPC.
- **The SDK sampler** periodically calls the API and applies the policy to new traces.
- **The OTLP exporter** sends recorded spans to the Jaeger receiver. This is the trace transport path, separate from the remote sampling endpoint.

Merely enabling the extension on Jaeger does not cause applications to use those policies automatically. Applications must use an SDK or sampler extension compatible with Jaeger's remote sampling protocol. If an SDK continues using a local `AlwaysOn`, `AlwaysOff`, or `TraceIdRatioBased`, the file's policies will not govern that SDK's sampling decisions.

Remote sampling is not tail sampling. It does not wait for the entire trace to finish to check whether the trace failed or was slow. If you need to keep traces by error status or duration after collecting spans, look at the tail sampling processor in the Collector pipeline.

## JSON Strategy File Structure

The configuration file has two main parts:

- `service_strategies`: a list of specific policies per service.
- `default_strategy`: the fallback policy for services without a dedicated entry; this section can also declare shared operation strategies.

An entry in `service_strategies` contains `service`, `type`, `param`, and optionally `operation_strategies`. `service` must match the exact service name sent by the SDK, typically the resource attribute `service.name`.

Example:

```json
{
  "service_strategies": [
    {
      "service": "checkout-service",
      "type": "probabilistic",
      "param": 0.25,
      "operation_strategies": [
        {
          "operation": "POST /checkout",
          "type": "probabilistic",
          "param": 0.8
        },
        {
          "operation": "GET /health",
          "type": "probabilistic",
          "param": 0.0
        }
      ]
    },
    {
      "service": "payment-service",
      "type": "ratelimiting",
      "param": 2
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

In the example:

- `checkout-service` uses 25% probabilistic sampling for regular operations.
- `POST /checkout` on checkout is raised to 80%.
- `GET /health` on checkout has sampling disabled with probability 0.
- `payment-service` uses rate limiting up to roughly 2 traces/second.
- Unlisted services use the default 5% rate; `/health` and `/metrics` use the default operation policy with probability 0.

The operation name is the span name sent by the SDK in the remote sampling request. Check actual operation names in traces or instrumentation; do not assume it is always a raw URL or HTTP route. For instance, `GET /health` is only right if the application's instrumentation names the span that way.

## Two Strategy Types: probabilistic and ratelimiting

Jaeger remote sampling supports two strategy types at the service level.

| Type | Meaning of `param` | Example | Suitable When |
|---|---|---|---|
| `probabilistic` | Sampling probability between 0 and 1 | `0.1` equals roughly 10% expected traces | You want to maintain a relatively steady ratio relative to traffic. |
| `ratelimiting` | Sampling rate in traces/sec, using a leaky bucket limiter | `5` caps at approximately 5 traces/sec | You want to cap traces/sec during traffic spikes. |

With probability `p`, the number of kept traces over a long interval approximates `N × p`, though actual results are stochastic. For example, given 10,000 traces and `p=0.1`, the expectation is about 1,000 sampled traces; it is not a guarantee that every group of 10 traces will have exactly one kept.

Rate limiting uses a traffic limiter to cap the sampling rate. If a service receives 100,000 requests/second and sets `param: 5`, the sampler targets a maximum of around 5 traces/second instead of keeping 5% of all traffic. When load is below the limit, kept traces may be fewer than 5 traces/second.

**Important note:** `ratelimiting` is not supported in `operation_strategies`. Per-operation rules only support `probabilistic`. If you need a separate rate limit for an endpoint, consider a service-level policy, a custom SDK sampler, or another suitable sampling mechanism; do not declare `type: ratelimiting` inside an operation entry expecting it to take effect.

## Evaluation Order of Service and Operation Policies

Jaeger selects a strategy by service, then applies an operation strategy if a rule matches that operation.

1. The SDK sends the service name when requesting a sampling strategy.
2. If the service has an entry in `service_strategies`, Jaeger uses that service's strategy.
3. If the current operation has a matching entry in `operation_strategies`, the operation strategy is used for that operation.
4. If the service has no dedicated entry, Jaeger uses `default_strategy`.
5. The `operation_strategies` inside `default_strategy` serve as shared rules for unlisted services and also apply to services with dedicated entries, unless that service defines its own operation strategy override for the corresponding operation.

For example, `/health` has probability 0 in `default_strategy`. That applies to new services as well as `checkout-service` and `payment-service`, unless a service defines its own operation strategy for `/health`. If a service has no operation override, the shared rule remains in effect.

| Scenario | Selected Strategy |
|---|---|
| `checkout-service`, operation `POST /checkout` | Operation override 80% |
| `checkout-service`, other operation | Service strategy 25% |
| `checkout-service`, operation `GET /health` | Operation override 0% |
| `payment-service`, any operation | Service rate limit 2 traces/sec, except operations matched by default rules if not overridden |
| `catalog-service` (undeclared) | `default_strategy` 5%, with operation defaults for `/health` and `/metrics` |

Design the default policy deliberately. Too high a default rate can inflate storage costs when a new service appears; too low a default can leave a new service with virtually no traces during investigation. Pick an intentional default rate and audit the list of services sending data.

## Enabling the remote_sampling Extension in Jaeger v2

Jaeger v2 is configured with YAML in the OpenTelemetry Collector format. `remote_sampling` is the extension that provides the HTTP/gRPC Remote Sampling API. To activate the extension, declare it under `extensions` and add the extension name to `service.extensions`.

Minimal Jaeger v2 all-in-one configuration example using a JSON file at `/etc/jaeger/sampling-strategies.json`:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_memory

extensions:
  jaeger_storage:
    backends:
      dev_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: dev_memory
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json
    http:
      endpoint: 0.0.0.0:5778
    grpc:
      endpoint: 0.0.0.0:5779

service:
  extensions: [jaeger_storage, jaeger_query, remote_sampling]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Sections to verify:

- `remote_sampling.file.path` points to the exact JSON file in the Jaeger process's filesystem.
- `remote_sampling.http` enables the HTTP API, typically defaulting to port `5778` and path `/sampling`.
- `remote_sampling.grpc` enables the gRPC Sampling API, typically defaulting to port `5779`.
- `service.extensions` must list `remote_sampling`; merely declaring the extension block is not enough to start it.
- OTLP receiver `4317`/`4318` are trace ingestion ports; `5778`/`5779` are sampling policy ports. The two port groups are not interchangeable.

In production, replace `dev_memory` with a suitable persistent storage backend. The sampling JSON file should be mounted read-only from a ConfigMap, volume, or controlled configuration management mechanism. Do not bake policy files into images if they require frequent updates.

## Placing the JSON File and Updating Policies

The JSON file must be valid in syntax and schema. It can be placed in Jaeger's configuration directory, for example:

```text
/etc/jaeger/
  config.yaml
  sampling-strategies.json
```

When running in a container, mount the file to the exact path referenced by the YAML. Docker example:

```bash
docker run --rm --name jaeger \
  -v ./config.yaml:/etc/jaeger/config.yaml:ro \
  -v ./sampling-strategies.json:/etc/jaeger/sampling-strategies.json:ro \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  -p 5778:5778 \
  -p 5779:5779 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
```

Jaeger automatically reloads the strategy file when contents change via the extension's reload mechanism. Thus, policies can be updated without restarting the backend when the file is replaced properly and Jaeger reads the new version. Client SDKs still have their own polling interval; they will pick up the new policy on their next poll, not necessarily the exact moment the file is written.

When updating the file in production:

1. Write the new JSON content to a temporary file.
2. Validate JSON syntax and review service/operation strategies.
3. Replace the file atomically so Jaeger never reads a partially written file.
4. Confirm the container has read permissions and Jaeger loaded the new policy.
5. Call the sampling API for a test service to verify the returned strategy.
6. Wait at least one SDK polling interval, then verify sampling behavior with new traces.

If mounting a ConfigMap in Kubernetes, note how projected volume updates work and how the application observes file changes. Some `subPath` mount patterns do not reflect ConfigMap updates inside a running container; choose an appropriate mount approach and verify the file inside the Pod.

## Testing the Remote Sampling API

Jaeger v2 provides two default API forms:

| Port | Protocol | Endpoint | Purpose |
|---:|---|---|---|
| `5778` | HTTP | `/sampling?service=<service-name>` | Fetch sampling strategy as JSON/protobuf mapping. |
| `5779` | gRPC | `jaeger.api_v2.SamplingManager` | Fetch strategy using the Jaeger Remote Sampling Protocol. |

Example calling the HTTP endpoint:

```bash
curl "http://localhost:5778/sampling?service=checkout-service"
```

The response may contain `strategyType`, `probabilisticSampling`, or `rateLimitingSampling` along with corresponding operation strategies. This is the Remote Sampling API response, not an OTLP ingest response.

If a service name contains special characters, URL-encode the query parameter. Service names should be short, stable, and free of per-request data. Test the response using the exact `service.name` emitted by the SDK, not just an arbitrary service name.

## Integrating the OpenTelemetry Java SDK

Remote sampling requires an application-side sampler capable of calling the Jaeger Remote Sampling API. For the OpenTelemetry Java SDK, the `opentelemetry-sdk-extension-jaeger-remote-sampler` extension provides `JaegerRemoteSampler`. This extension is configured inside the SDK; it does not appear automatically just because the application uses the OTLP exporter.

Declare the dependency matching the OpenTelemetry SDK version used by the application, ideally managed via the OpenTelemetry BOM:

```xml
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-sdk-extension-jaeger-remote-sampler</artifactId>
</dependency>
```

Example instantiating the sampler:

```java
import io.opentelemetry.sdk.extension.trace.jaeger.sampler.JaegerRemoteSampler;
import io.opentelemetry.sdk.trace.samplers.Sampler;
import java.time.Duration;

Sampler remoteSampler = JaegerRemoteSampler.builder()
    .setServiceName("checkout-service")
    .setEndpoint("http://jaeger:5778")
    .setPollingInterval(Duration.ofSeconds(60))
    .setInitialSampler(Sampler.traceIdRatioBased(0.10))
    .build();
```

Meaning:

- `setServiceName` must match `service` in JSON.
- `setEndpoint` points to Jaeger's Remote Sampling API, not OTLP receiver `4317`/`4318`.
- `setPollingInterval` defines how often the SDK polls for new policies.
- `setInitialSampler` is the sampler used before the SDK receives its first policy. Choose a safe value matching traffic and cost; do not default to `AlwaysOn` in high-traffic production.

Attach this sampler to the application's `SdkTracerProvider` alongside the OTLP exporter:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setSampler(remoteSampler)
    .addSpanProcessor(BatchSpanProcessor.builder(otlpSpanExporter).build())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .buildAndRegisterGlobal();
```

`otlpSpanExporter` in the example is an OTLP exporter configured separately to send spans to the Jaeger receiver, such as `http://jaeger:4318/v1/traces` or gRPC `jaeger:4317`. The remote sampler and the exporter use two different endpoints.

In Spring Boot or applications with an auto-configured SDK, do not create a second `SdkTracerProvider` just to enable the remote sampler. Integrate the sampler into the existing provider used by the framework or choose a single SDK configuration mechanism. Multiple providers can cause spans from different instrumentations to follow different samplers and exporters.

## Which SDKs Support Remote Sampling?

Not all OpenTelemetry SDKs have a built-in Jaeger remote sampler. Check the library and version for each language. Jaeger has retired its proprietary client SDKs and recommends OpenTelemetry SDKs; remote samplers may be provided via each SDK's extensions.

For Java, OpenTelemetry offers the `opentelemetry-sdk-extension-jaeger-remote-sampler` artifact. For other languages, verify support and specific configuration options; do not assume the `OTEL_TRACES_SAMPLER` variable activates Jaeger remote sampling in every SDK or every Java agent.

If an application lacks a compatible sampler, you can use local SDK sampling or deploy Collector tail sampling as required. Merely enabling the remote sampling server without clients polling it means the file's policies will have no impact on the application.

## Distinguishing Remote Sampling, Head Sampling, and Tail Sampling

| Mechanism | Where / When Decision Occurs | Typical Policy | Key Limitation |
|---|---|---|---|
| Local head sampling | SDK when trace starts | `AlwaysOn`, `AlwaysOff`, trace ID ratio | Configuration distributed across individual applications. |
| Jaeger remote sampling | SDK when trace starts, using policy fetched from Jaeger | Probabilistic or rate limiting per service; probabilistic per operation | Requires compatible client SDK and connectivity to Remote Sampling API. |
| Tail sampling | Collector after receiving enough spans of the trace | Keep error traces, slow traces, attribute-matched traces | Requires buffers, memory, trace ID routing, and decision latency. |

Remote sampling centralizes **head sampler configuration**. It lets you adjust ratios per service/operation without redeploying applications, but it cannot know whether a request will fail at the end of a trace if the decision was already made at the start. Tail sampling fits better when policies depend on the final outcome of the trace.

## Operating Per-Service and Per-Operation Policies

### Choosing Stable Service Names

The service name is the key Jaeger uses to look up policies. If a deployment emits `service.name=checkout` while the JSON declares `checkout-service`, the SDK will miss the expected entry and fall back to `default_strategy`.

Align the service name across:

- `OTEL_SERVICE_NAME` or SDK resource configuration.
- `service.name` displayed in Jaeger UI.
- The `service` field in `service_strategies`.
- Dashboards, alerts, and runbooks.

Do not embed pod names, request IDs, or version numbers in the service name. Values that change per instance inflate service counts unnecessarily and make policy management difficult.

### Choosing Stable Operation Names

Operation strategies match by operation/span name. If instrumentation changes from `GET /orders/{id}` to `HTTP GET`, the old policy may stop matching. Check actual span names in traces and inspect the route templates generated by instrumentation.

Operation names should be stable and avoid dynamic IDs. For HTTP, prefer route templates over full URLs containing path parameters. When changing instrumentation or upgrading framework versions, re-verify the operation list before updating policies.

### Example Policies by Environment

One organizational approach is using separate policy files per environment:

```text
sampling/
  dev.json
  staging.json
  production.json
```

Development can sample 100% for easier debugging. Staging can use 50% or 100% depending on traffic. Production should choose ratios or rate limits per service, with a default low enough to control cost and important operations overridden deliberately.

Do not copy a production policy verbatim to an environment with different traffic without recalculating. A 10% ratio on a service with 10 requests/second versus the same ratio on a service with 100,000 requests/second produces vastly different backend loads.

## Diagnosing When Remote Sampling Takes No Effect

| Symptom | Possible Cause | How to Check |
|---|---|---|
| All services use default 0.1% rate | File not configured or extension not enabled | Check `remote_sampling.file.path`, `service.extensions`, and startup logs. |
| Service does not receive dedicated policy | `service.name` does not match JSON | Compare resource `service.name` against the `service` field. |
| Operation override not applied | Operation name mismatches span name or policy placed at wrong level | Check actual operation in Jaeger and `operation_strategies`. |
| SDK cannot connect to sampling server | Wrong endpoint, DNS, port, protocol, or network policy | Check HTTP/gRPC endpoint and reachability from application namespace. |
| File changed but sampling unchanged | Jaeger has not reloaded or SDK has not polled yet | Check file contents in container, extension logs, and SDK polling interval. |
| Application still samples 100% | SDK not using remote sampler or initial sampler still active | Check `SdkTracerProvider` config and remote sampler dependency. |
| Applied in some languages, not others | SDK support varies | Verify remote sampling implementation for each language. |
| Rate limit not applied per endpoint | `ratelimiting` unsupported in operation strategies | Use `probabilistic` for operations or design another policy. |
| Actual ratio does not equal exact `param` | Probabilistic is a probability, not an exact quota | Measure over a sufficiently large request set and time window. |

### Layer-by-Layer Verification Steps

1. **Check the file:** confirm valid JSON, correct path, and read permissions.
2. **Check the extension:** confirm `remote_sampling` is declared and enabled in `service.extensions`.
3. **Check the API:** call `http://<jaeger-host>:5778/sampling?service=<service-name>` or inspect the corresponding gRPC endpoint.
4. **Check the service name:** confirm the value in the request matches the SDK's resource `service.name`.
5. **Check the SDK:** confirm the application uses `JaegerRemoteSampler` or equivalent implementation with the right endpoint and polling interval.
6. **Check the operation:** compare operation names in traces against `operation_strategies` entries.
7. **Check the exporter:** confirm spans kept by the SDK are still exported over OTLP to the Jaeger receiver.
8. **Check the outcome:** generate enough sample requests, observe stored trace counts, and compare against the policy.

Do not conclude remote sampling works simply because port `5778` is open. Check the API response and confirm the SDK actually polls, then evaluate new traces. Nor can a handful of requests prove exact probabilistic ratios, as decisions are stochastic.

## Safety and Change Management

Sampling policies can alter kept data volume, storage costs, and incident investigation capability. Permission to edit the strategy file is therefore a critical operational privilege.

- Manage the file in source control or a configuration system with an audit trail.
- Review large ratio changes, especially raising `param` from small values to `1.0`.
- Restrict file write access and management endpoints where environment policies require.
- Do not place secrets into service names, operation names, or strategy files.
- Use a controlled default strategy so new services do not accidentally send excessive traces.
- Record who changed what, when, why, before/after values, and a rollback plan.
- During incident investigation, sampling can be temporarily increased for a service/operation and restored once sufficient evidence is gathered.

The Remote Sampling API provides policies to SDKs; it does not replace authentication, authorization, or network policies. Allow only required workloads to access the sampling endpoint and secure transport according to your system's security model.

## Deployment Checklist

- [ ] Identified whether the SDK/language supports Jaeger Remote Sampling.
- [ ] `service.name` in the SDK matches the `service` field in JSON exactly.
- [ ] Configured `default_strategy` with an appropriate ratio for new services.
- [ ] Defined service strategies for services with distinct traffic or requirements.
- [ ] Operation names match actual span names and contain no dynamic IDs.
- [ ] `ratelimiting` is used only at the service level, not in operation strategies.
- [ ] Jaeger v2 declares and enables the `remote_sampling` extension.
- [ ] The JSON file is mounted at the right path and readable by Jaeger.
- [ ] HTTP/gRPC Remote Sampling API is exposed only to required networks.
- [ ] SDK uses the remote sampler with the right endpoint and polling interval.
- [ ] Initial sampler has a safe value prior to the first poll.
- [ ] Called the API to verify the returned policy for each sample service.
- [ ] Confirmed new traces are exported over OTLP and appear in Jaeger.
- [ ] Review, audit, and rollback procedures exist for sampling policy changes.

## Key Takeaways

The Jaeger v2 `remote_sampling` extension serves the Remote Sampling API from a JSON strategy file. `service_strategies` defines dedicated policies by `service.name`; `operation_strategies` overrides by operation; `default_strategy` handles undeclared services and can provide shared operation policies. Strategies support `probabilistic` and `ratelimiting` at the service level, whereas operation strategies only support `probabilistic`.

For policies to take effect, the extension must be enabled in Jaeger, the file path must be right, compatible SDKs must poll the correct endpoint, and service/operation names must align. Remote sampling is head-based sampling; it centralizes decisions at the start of a trace, whereas tail sampling is needed to select traces based on outcomes after spans have been collected.

## References

- [Jaeger v2.23 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): remote sampling, file-based strategies, probabilistic/rate-limiting, and operation policies.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): declaring the `remote_sampling` extension and YAML configuration.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): HTTP `/sampling` port 5778 and gRPC SamplingManager port 5779.
- [Jaeger – Migration to OpenTelemetry SDK](https://www.jaegertracing.io/sdk-migration/): remote sampler support status across OpenTelemetry SDKs.
- [OpenTelemetry Java – Manage telemetry with SDK](https://opentelemetry.io/docs/languages/java/sdk/): `JaegerRemoteSampler`, dependencies, and sampler configuration in Java.
