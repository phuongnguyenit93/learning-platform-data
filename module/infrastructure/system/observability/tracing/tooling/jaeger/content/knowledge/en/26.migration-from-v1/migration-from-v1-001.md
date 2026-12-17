# Inventorying Jaeger Clients, Export Protocols, and Active Configurations

## Objective and Context

Before migrating a system from Jaeger v1 to Jaeger v2, you must know exactly which applications are emitting traces, which libraries they use, which protocols they send data over, and where their configuration comes from. If you only inspect the Jaeger server configuration, the migration team can miss an old client still sending UDP to an agent, a service using HTTP Thrift, an application setting its own propagation format, or an environment variable injected from Helm/Secret.

A successful migration must preserve the ability to create spans, propagate trace context across services, deliver data to the backend, apply expected sampling, and query traces after the cutover. Therefore, the inventory serves as the technical and operational baseline to determine scope, risk level, migration order, and verification methods.

This lesson belongs to the **Migration from v1** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The focus is on inventorying Jaeger clients/SDKs, reporters/exporters, protocols and endpoints, propagation headers, sampling, resource attributes, configuration sources, network paths, and ownership. The output must be specific enough to plan the migration to OpenTelemetry/OTLP in Jaeger v2 without guessing from library names or ports.

## Scope to Inventory

The inventory should cover applications, intermediate agents/collectors, backends, and supporting components:

| Scope | Questions to Answer | Evidence to Record |
|---|---|---|
| Application/service | Which service creates spans? What are the environment and owner? | Repository, deployment, namespace, owner team. |
| Client library | Jaeger client or OpenTelemetry SDK? Which version? | Dependency manifest, lockfile, build metadata, runtime image. |
| Instrumentation | Auto-instrumentation, framework agent, or manual instrumentation? | Tracer/provider initialization code, agent flags, framework config. |
| Export path | Sending directly to an agent, collector, or gateway? | Reporter/exporter config, DNS, endpoint, and network policy. |
| Protocol | UDP Thrift, HTTP Thrift, gRPC, Zipkin, or OTLP? | Client config, port mapping, receiver config, packet/network evidence if needed. |
| Propagation | Using `uber-trace-id`, W3C Trace Context, B3, or a custom format? | Propagator config, request headers, and integration tests. |
| Sampling | Constant, probabilistic, rate limiting, or remote sampling? | Sampler type, rate, remote sampling endpoint, and fallback. |
| Resource/tags | Which service name, environment, version, and attributes are attached? | Resource builder, tags, deployment metadata. |
| Security | Which TLS, authentication, proxy, and Secret are used? | Secret reference, certificate, gateway policy, RBAC. |
| Reliability | How do retry, queue, flush on shutdown, and timeout behave? | Reporter/exporter settings, SDK lifecycle, logs/metrics. |

Do not inventory only services that have a Jaeger client dependency. An application can emit traces via the OpenTelemetry SDK, a Java agent, or a sidecar Collector without containing a Jaeger client package directly. Conversely, an old dependency may remain in the image but no longer be initialized. You must cross-check dependencies against code and runtime behavior.

## Building a Per-Service Client Catalog

Each service or workload should have its own inventory row. Do not group multiple applications just because they share a language or cluster; each application may use different endpoints, sampling, and propagation.

Inventory table template:

| Field | Value to Record |
|---|---|
| Service/workload | Service or job name matching runtime. |
| Owner | Team, repository owner, and migration contact. |
| Environment | Dev, test, staging, production. |
| Runtime | Java, Go, Node.js, Python, .NET, PHP, or other runtime. |
| Library/agent | Package name, Java agent, or OpenTelemetry SDK. |
| Version | Exact version from lockfile/image/build. |
| Initialization | Where and how many times the tracer/provider is initialized. |
| Instrumentation | Auto-instrumentation, framework integration, or manual spans. |
| Exporter/reporter | Jaeger reporter, OTLP exporter, Zipkin exporter, or Collector. |
| Protocol/endpoint | UDP/HTTP/gRPC, host, port, path, and TLS. |
| Propagation | W3C, Jaeger, B3, or list of formats in priority order. |
| Sampling | Sampler type, rate, remote policy endpoint, and fallback. |
| Service identity | `service.name`, version, environment, namespace. |
| Config source | Code, environment variable, ConfigMap, Secret, Helm values, file. |
| Reliability | Queue, retry, timeout, flush/shutdown behavior. |
| Evidence date | Verification date and verifier. |
| Migration status | Not evaluated, verified, needs change, tested. |

Example of a populated row:

| Service | Runtime/client | Export | Propagation | Sampling | Owner |
|---|---|---|---|---|---|
| `checkout-api` | Java 17, OpenTelemetry Java agent 2.x | OTLP/gRPC to `otel-gateway:4317` | W3C Trace Context + Baggage | Parent-based, ratio 0.10 | Team Commerce |

This is only an example of how to record entries. Do not use sample values as assumptions for a real environment. If a field has not been verified yet, record `unknown` along with the person who needs to confirm it and the target completion date.

## Finding Clients and Instrumentation in Source Code

### Finding Dependencies

For each repository, inspect the runtime's manifest and lockfile. Examples of common package names:

| Ecosystem | Legacy Jaeger Client Indicators | OpenTelemetry Indicators |
|---|---|---|
| Go | `github.com/jaegertracing/jaeger-client-go` | `go.opentelemetry.io/otel`, OTLP exporter packages. |
| Java | `io.jaegertracing:jaeger-client` | `io.opentelemetry:opentelemetry-sdk`, OTLP exporter, or Java agent. |
| Node.js | `jaeger-client` | `@opentelemetry/sdk-node`, `@opentelemetry/exporter-trace-otlp-*`. |
| Python | `jaeger-client` | `opentelemetry-sdk`, `opentelemetry-exporter-otlp`. |
| .NET | Jaeger-specific client/integration packages | OpenTelemetry .NET SDK and OTLP exporter packages. |

Package names are only clues. Verify the version, initialization status, and actual exporter. A repository may contain both old and new packages due to an incomplete migration or transitive dependencies.

Example quick search in a repository:

```bash
rg -n -i \
  'jaeger-client|jaegertracing|JaegerTracer|JaegerTracerBuilder|RemoteReporter|UdpSender|CollectorEndpoint|opentelemetry-sdk|OTLP|traceparent|uber-trace-id|b3' \
  .
```

After finding matches, classify the results:

- Dependency only exists in the manifest but is never imported.
- Tracer/provider is created in bootstrap code.
- Framework/agent initializes instrumentation automatically via runtime flags.
- Config is read from environment variables or files.
- Exporter is configured in a shared library/platform package.
- Test fixtures or outdated documentation no longer run in production.

Do not conclude a service is using Jaeger simply because the string `jaeger` appears in the repository. Inspect call sites, dependency graphs, and runtime startup logs to confirm.

### Inspecting Runtime Images and Deployments

Some instrumentation is enabled outside the source code:

- Java agent attached via `JAVA_TOOL_OPTIONS` or command line.
- Sidecar/daemonset Collector receiving OTLP from the application.
- Environment variables injected via Deployment, Helm chart, or platform operator.
- Service mesh or gateway adding propagation headers.
- Init container generating config files or certificates.

Therefore, cross-check the repository against rendered manifests and running Pods. Do not print Secret values into the inventory; only record the Secret name, key reference, version, and namespace.

## Inventorying Export Protocols and Endpoints

### Common Jaeger v1 Export Paths

In the Jaeger v1 ecosystem, clients can send spans via an agent or directly to a collector. Common historical endpoints include:

| Common Component/Port | Protocol | Role | What to Verify |
|---|---|---|---|
| Agent `6831/UDP` | Jaeger Thrift compact over UDP | Client sends spans to local/remote agent. | Is the agent actually listening on this port and is the client using this exact transport? |
| Agent `6832/UDP` | Jaeger Thrift binary over UDP | Another UDP transport supported by some clients/agents. | Are any workloads configured for the binary protocol? |
| Agent `5778/HTTP` | HTTP sampling endpoint | Client can fetch remote sampling strategies. | Are any clients calling this endpoint and what is the fallback policy? |
| Collector `14250/TCP` | Jaeger gRPC/protobuf | Client or component sends data to collector over gRPC. | How are TLS, gRPC service, and client version compatibility configured? |
| Collector `14268/TCP` | Jaeger Thrift over HTTP | Client sends batches via HTTP endpoint, typically `/api/traces`. | What are the actual path, auth, proxy, and content type? |
| Collector `9411/TCP` | Zipkin-compatible HTTP | Receives Zipkin data if receiver is enabled. | Are payload/headers Zipkin v1 or v2 and who is sending? |
| Query/UI `16686/TCP` | HTTP | Users search and view traces. | Do not confuse the query port with the ingest port. |

These are common historical ports, not a mandatory endpoint list for every Jaeger v1 deployment. Ports may be changed, disabled, or placed behind a Service/Ingress. Do not infer the protocol solely from the port number; verify listeners, receiver config, client config, and actual traffic.

### Common Export Paths in Jaeger v2

Jaeger v2 is built on the OpenTelemetry Collector and typically ingests new data via OTLP:

| Common Endpoint | Protocol | Client/Exporter Type |
|---|---|---|
| `4317/TCP` | OTLP over gRPC | OTLP gRPC exporter. |
| `4318/TCP` | OTLP over HTTP/protobuf | OTLP HTTP exporter, typically using path `/v1/traces`. |

These ports only work if the corresponding receiver is declared and enabled in the Jaeger v2 config. Do not assume Jaeger v2 automatically accepts every legacy Jaeger v1 protocol. If legacy transports must be kept during the transition period, verify which receivers/components are supported in the specific Jaeger v2 release and configure them explicitly; otherwise, place a compatible OpenTelemetry Collector/gateway as a translation layer.

### Mapping the Current Export Flow

Each service must be mapped to a specific data path:

```mermaid
flowchart LR
    APP[Application + Jaeger client] -->|Jaeger Thrift UDP| AGENT[Jaeger v1 Agent]
    AGENT -->|Thrift/gRPC| COLLECTOR[Jaeger v1 Collector]
    APP2[Application + OTel SDK] -->|OTLP gRPC/HTTP| GATEWAY[OTel Collector Gateway]
    GATEWAY -->|Jaeger protocol or storage path| OLD[Jaeger v1 backend]
    GATEWAY -->|OTLP| V2[Jaeger v2]
    V2 --> STORE[(Trace storage)]
```

This diagram illustrates models that can coexist in a system. The inventory needs to map the actual topology of each environment, including DNS names, Kubernetes Services, ports, protocols, TLS termination, and network boundaries.

## Inventorying Propagation Headers and Trace Context

Exporter protocol and propagation format are two independent concerns. A client can send spans to Jaeger using Thrift while still propagating context via Jaeger headers; another application sends OTLP while receiving W3C context from upstream.

Common formats:

| Format | Header | Characteristics |
|---|---|---|
| Jaeger propagation | `uber-trace-id` | Carries trace ID, span ID, parent sampling flags, and some context info in Jaeger format. |
| W3C Trace Context | `traceparent`, `tracestate` | Vendor-neutral standard for propagating trace context across services. |
| W3C Baggage | `baggage` | Propagates additional key/value context; data and size must be controlled. |
| B3 | `b3` or `x-b3-*` | Common format in Zipkin/service mesh ecosystems. |

For each service, record:

- Enabled propagators.
- Extraction priority order if a request carries multiple formats.
- Format injected into outbound requests.
- Allowed baggage keys and size limits.
- Whether boundaries like gateways, message brokers, and async workers propagate context.
- Whether custom headers or middleware modify trace IDs.

Do not just write “uses W3C”. You must verify both inbound extraction and outbound injection. A service may accept `traceparent` but only inject `uber-trace-id` when calling downstream, causing traces to split into two trees as the system gradually transitions to OTel.

### Risks of Mixing Propagation Formats

- If upstream and downstream services do not share a common format, downstream may start a new root trace.
- If multiple formats are present with inconsistent IDs/parents, the extractor may pick the wrong context based on priority order.
- Baggage can contain sensitive information or push headers past proxy limits.
- Sampling flags from upstream can affect head sampler decisions downstream.
- Message queues must inject context into message headers and extract on the consumer side; do not rely on HTTP middleware.

Before migrating, choose a target propagation standard (usually W3C Trace Context and Baggage when needed), plan dual compatibility, and define when to stop injecting the old format. Do not disable the old format before all related services and boundaries are verified.

## Inventorying Sampling and Remote Configuration

Sampling directly affects the number of traces sent, storage cost, and investigation capability. The inventory must document the actual sampler in each service, not just the desired sampling rate in architecture docs.

| Field | Example Values | Evidence |
|---|---|---|
| Sampler type | constant, probabilistic/trace ID ratio, rate limiting, parent-based, remote | Code, environment, SDK config. |
| Sampling probability/rate | 0.01, 0.10, 1.0, or rate/s | Sampler argument and effective runtime config. |
| Parent-based behavior | Whether the sampled flag from parent is respected | SDK sampler composition and propagation flags. |
| Remote sampling | Endpoint, polling interval, policy source | Agent/collector endpoint and client logs. |
| Fallback | Behavior when policy cannot be fetched | Default sampler and timeout. |
| Per-service policy | Service/operation overrides | Sampling strategy file/API and owner. |
| Tail sampling | Collector policy, decision wait, buffer limits | Collector pipeline and policy configuration. |

Jaeger v1 clients can use remote sampling through the Jaeger Agent sampling endpoint. OpenTelemetry SDKs have their own sampler mechanisms; do not assume Jaeger v1 remote sampling carries over as-is just by switching the exporter to OTLP. If tail sampling is desired, you must design the Collector gateway, decision wait, memory limits, and policy rules accordingly.

### Recording Effective Sampling

Cross-check three sources:

1. Desired configuration in source/config repositories.
2. Values injected into the process at runtime.
3. Observed behavior via received trace/span counts and sampler logs/metrics.

For example, a service may have `JAEGER_SAMPLER_TYPE=probabilistic` in its Deployment while the tracer initialization code hard-codes a different sampler. Runtime behavior is what must be recorded. Similarly, the OTel SDK may read `OTEL_TRACES_SAMPLER`, but code creating a custom provider can override the environment variable.

## Inventorying Configuration by Source

### Common Environment Variables

Jaeger v1 clients may use `JAEGER_*` variables depending on the language and client version. Common variables to look for:

| Group | Variable/Indicator | Meaning |
|---|---|---|
| Agent address | `JAEGER_AGENT_HOST`, `JAEGER_AGENT_PORT` | Agent address where the client sends data. |
| Collector endpoint | `JAEGER_ENDPOINT` | Collector HTTP endpoint for supported clients/reporters. |
| Authentication | `JAEGER_USER`, `JAEGER_PASSWORD`, or custom config | Credentials for supported endpoints; usage depends on client. |
| Sampler | `JAEGER_SAMPLER_TYPE`, `JAEGER_SAMPLER_PARAM`, remote endpoint settings | Sampling type and parameter. |
| Service identity | `JAEGER_SERVICE_NAME` | Service name attached to spans by the client. |
| Logging | `JAEGER_REPORTER_LOG_SPANS`, `JAEGER_DEBUG`, or equivalent | Log/debug behavior depending on client. |
| OpenTelemetry | `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `OTEL_TRACES_SAMPLER`, `OTEL_PROPAGATORS`, `OTEL_SERVICE_NAME` | Endpoint, sampling, propagation, and resource identity of the OTel SDK/agent. |

The list above is an inventory keyword guide, not a universal contract across all clients. Some variables are not supported by every language or have different semantics. Record the exact client/version and verify its documentation before making changes.

### Runtime Configuration Sources

For each value, record the final source that supplied it to the process:

- Library defaults.
- Code/bootstrap configuration.
- Environment variable.
- Config file or mounted volume.
- Kubernetes ConfigMap.
- Kubernetes Secret or external secret manager.
- Helm values/Kustomize overlay.
- Sidecar/daemonset/gateway configuration.
- Service mesh injection or platform-level setting.

If the same value appears in multiple sources, record the actual precedence. For example, code sets a default sampler but an environment variable overrides it; Helm builds an environment variable from a ConfigMap; a Secret manager updates a Secret but the Pod has not restarted. Do not stop once you find the variable name in a manifest.

### Protecting Secrets in the Inventory

The inventory only needs references, not secret values:

```yaml
service: payment-api
exporter:
  protocol: otlp-grpc
  endpoint: otel-gateway.observability.svc:4317
  tls: true
  auth:
    type: bearer
    secret_ref: payment-api-otel-token
    secret_key: token
```

Do not write tokens, passwords, private keys, or private certificate contents into migration sheets. Endpoints can reveal internal details; restrict inventory read permissions according to organizational policy.

## Checking Network Paths and Topology

To understand where a client is sending data, trace through:

1. Hostname configured in the process.
2. DNS resolution inside the namespace/container.
3. Kubernetes Service or load balancer receiving connections.
4. Target Pod/agent/collector actually listening.
5. Exposed protocol and port.
6. NetworkPolicy, firewall, service mesh, and TLS termination.
7. Final receiver/component receiving the payload.

Example commands to inspect manifests and endpoints in a cluster:

```bash
kubectl get svc,endpointslice -n observability -o wide
kubectl get pods -n observability -o wide
kubectl describe svc jaeger-agent -n observability
```

These commands help identify Service selectors, endpoints, and Pods. For application workloads, inspect the namespace and network policy of the workload itself; a Service having endpoints does not prove every client can connect.

If traffic verification is required, use approved network telemetry or packet capture in a test environment. Do not capture production payloads containing sensitive attributes just to identify a protocol if you can verify from config/listeners/logs. If capture is necessary, limit the duration, interface, filter, and artifact access permissions.

### Distinguishing Ports from Protocols

A TCP port can be shared across multiple routes by a reverse proxy; a UDP port can be mapped through a different Service port. Therefore, record all of the following:

- Client-side endpoint/port.
- Service/Ingress endpoint/port.
- Target container port.
- Actual protocol (UDP, HTTP/1.1, HTTP/2 gRPC).
- Path or gRPC service name if applicable.
- TLS/plaintext and authentication.

Do not conclude `4317` is definitely OTLP/gRPC or `14268` is definitely Jaeger Thrift if configuration has overridden them. Verify which receiver is bound and which protocol the client is actually sending.

## Inventorying Client Reliability Capabilities

During migration, you need to know where data is held when the backend is slow or disconnected.

| Component | Question |
|---|---|
| Client buffer | Is there an in-memory queue? Bounded by spans, batches, or bytes? |
| Reporter/exporter | Are there retries? For how long? Is there backoff? |
| UDP transport | Does the client receive acknowledgements from the agent? How are lost datagrams detected? |
| HTTP/gRPC | How are timeouts, status codes, and retryable errors handled? |
| Shutdown | Does the application flush/shutdown the tracer provider before exiting? |
| Sidecar/gateway | Is there a persistent storage queue or only an in-memory buffer? |
| Kafka buffer | What are topic retention, replication, consumer group, and offset commit policies? |
| Backpressure | When the queue is full, does the client block, drop, return an error, or retry? |

UDP paths typically lack end-to-end acknowledgements per span. A client successfully sending a datagram does not prove the agent or collector wrote the trace to storage. With HTTP/gRPC, a status response indicates the receiver accepted the request, which still does not necessarily guarantee data was durably flushed to storage. Understand the semantics of each layer.

Check the shutdown lifecycle in code. If a process exits immediately after handling a request, the SDK may not have flushed remaining batches. For short-lived jobs, cron jobs, or serverless workloads, this risk is higher than for long-running services.

## Consolidated Inventory Template

You can maintain a CSV/YAML/Sheet using a consistent schema. Example YAML for one service:

```yaml
service: checkout-api
owner: team-commerce
environment: production
runtime:
  language: java
  version: "17"
instrumentation:
  library: jaeger-client
  version: "<verified-version>"
  initialization: application-bootstrap
export:
  reporter: jaeger-agent
  protocol: jaeger-thrift-compact-udp
  client_endpoint: jaeger-agent.observability.svc:6831
  tls: false
  authentication: none
propagation:
  extract: [uber-trace-id, traceparent]
  inject: [uber-trace-id]
sampling:
  type: probabilistic
  parameter: 0.1
  remote: false
configuration:
  source: kubernetes-environment
  config_map: checkout-tracing-config
  secret_refs: []
reliability:
  client_queue: in-memory
  retry: unknown
  shutdown_flush: verified
evidence:
  repository_revision: <git-sha>
  deployment_revision: <git-sha>
  verified_at: <timestamp>
  verified_by: <owner>
migration:
  target: otel-sdk-otlp
  risk: medium
  status: inventory-verified
```

Values in the template only illustrate the structure; replace them with actual verified findings. An `unknown` field is better than a guessed value. When an environment has multiple endpoints, record each environment separately or use a sub-table instead of cramming multiple values into one string.

## Classifying Migration Risk

After inventorying, rank services by complexity and impact if traces are disrupted.

| Risk Level | Indicators | Handling Approach |
|---|---|---|
| Low | Clear client/version, OTLP already present, W3C propagation, centralized endpoint config | Run compatibility tests and switch endpoints in small batches. |
| Medium | Legacy Jaeger client, UDP agent, remote sampling, or mixed propagation | Migrate instrumentation/exporter, verify dual propagation and sampling parity. |
| High | Custom reporter, unclear protocol, unowned client, custom headers, async messaging missing context | Conduct deep investigation, build a test harness, and assign ownership before migration. |
| Very High | Multiple tracers/providers in use, reliance on legacy transport without compatible receiver, critical data without retry/buffer | Design an adapter/gateway or phased migration with durable buffering and clear rollback. |

Signals to prioritize:

- Unknown service owner or archived repository.
- Unknown running client version.
- Endpoints hard-coded in multiple places.
- Client sending UDP only without metrics to detect datagram loss.
- Different propagation formats between inbound and outbound.
- Remote sampling dependent on Jaeger v1 Agent.
- High-traffic or critical-path service lacking end-to-end tests.
- Multiple client versions coexisting within one service fleet.

Do not assign risk based solely on library age. An older client whose endpoint/protocol is already supported by a gateway may be easier to migrate than a newer client with a custom propagator or non-standard lifecycle.

## Preparing the Mapping to OpenTelemetry/OTLP

The inventory is the first step, not an immediate command to change everything at once. For each service, record the intended mapping:

| Current State | Target to Verify |
|---|---|
| Jaeger client SDK | OpenTelemetry SDK or auto-instrumentation suited to the runtime. |
| Jaeger reporter via UDP agent | OTLP exporter to Collector/Jaeger v2 or gateway. |
| Jaeger Thrift HTTP/gRPC | OTLP gRPC or OTLP HTTP/protobuf depending on network/platform. |
| `uber-trace-id` propagation | W3C Trace Context, with a compatibility phase when needed. |
| Jaeger remote sampling | OTel SDK sampler or tail-sampling policy at Collector, per requirements. |
| Jaeger tags | Span attributes per semantic conventions and resource attributes. |
| `JAEGER_SERVICE_NAME` | `service.name` resource attribute. |
| Client-specific environment | `OTEL_*` environment variables or standardized SDK config. |
| Agent topology | Collector/gateway or Jaeger v2 OTLP receiver topology. |

Mappings are not always 1:1. Jaeger clients may expose tag, baggage, and remote sampler APIs with distinct semantics. OpenTelemetry has different models for Resource, Attributes, Events, Links, Context Propagation, and samplers. Before replacing packages, identify which instrumentation APIs must be rewritten and which can be replaced by a framework agent.

### Verifying Target Endpoints

Jaeger v2 can receive OTLP/gRPC and OTLP/HTTP when the corresponding receivers are configured. In the inventory, record the planned public/internal endpoint, protocol, port, TLS, auth, and network path. Do not just swap `JAEGER_AGENT_HOST` to `OTEL_EXPORTER_OTLP_ENDPOINT` without verifying:

- Does the client exporter use the right protocol?
- For OTLP/HTTP, does it use the proper `/v1/traces` path or a base endpoint that appends the path?
- For gRPC, are TLS, authority, and certificates configured correctly?
- Does the gateway require authentication or tenant headers?
- Are retries/timeouts appropriate for the SDK and proxy?
- Does the Jaeger v2 pipeline have an active OTLP receiver and working storage exporter?

## Evidence Collection Plan

To make the inventory reviewable and auditable, each item needs traceable evidence:

1. Dependency manifest/lockfile and runtime version.
2. Tracer/provider initialization code snippets or Java agent flags.
3. Rendered Deployment/Helm/Kustomize config with secret values stripped.
4. Environment variable names and value sources.
5. Relevant Service/EndpointSlice/Ingress and network policies.
6. Current Jaeger agent/collector receiver config.
7. Metrics/logs proving traffic reaches the right receiver.
8. A redacted sample trace to verify propagation and resource attributes.
9. Owner confirmation of sampler, endpoint, and change timing.

Evidence should store repository revision, deployment revision, capture timestamp, and verifier. There is no need to store full payloads if a trace ID and summary suffice as proof; if a sample trace must be saved, apply data protection policies equivalent to production traces.

## Runbook for Inventorying a Service

1. Identify service name, owner, repository, runtime, and environment.
2. Inspect dependency manifests and lockfiles for Jaeger/OTel libraries.
3. Locate bootstrap code, auto-instrumentation flags, and framework integrations.
4. Determine which exporter/reporter is actually initialized.
5. Record protocol, endpoint, host, port, path, TLS, and authentication.
6. Inspect the Jaeger v1 agent/collector receiver receiving data.
7. Identify inbound/outbound propagation formats and baggage policy.
8. Record sampler, rate, remote sampling endpoint, and fallback.
9. Determine final config sources, Secret references, and precedence.
10. Check retry, queue, timeout, and flush-on-shutdown behavior.
11. Emit or select a sample trace, confirming service/resource attributes and parent-child continuity.
12. Record evidence, risk rating, owner, and target OTLP mapping.
13. Review the inventory with the service owner before scheduling into a migration wave.

## Completion Criteria for the Inventory

A service should only be marked `inventory-verified` when:

- An accountable owner is assigned.
- Client/SDK/agent and version are verified from runtime or reliable artifacts.
- Actual reporter/exporter and protocol are confirmed.
- Endpoint, port, path, and TLS/auth are clearly documented.
- Propagation formats are verified for both inbound and outbound.
- Sampling policy and remote configuration are recorded.
- Config sources and Secret references are traceable.
- Retry/queue/shutdown behavior is understood or explicitly marked unknown.
- Evidence and verification date exist.
- Risk assessment and target mapping are complete.

If any field is unknown, keep the status as `needs-investigation`; do not mark it complete just because a dependency or environment variable was found.

## Pre-Migration Consolidated Checklist

- [ ] Listed all services, workers, cron jobs, and workloads emitting traces.
- [ ] Identified running Jaeger clients, OpenTelemetry SDKs/agents, and versions.
- [ ] Checked both direct dependencies and runtime-injected instrumentation.
- [ ] Recorded reporter/exporter and protocol for each service.
- [ ] Verified actual endpoints, ports, paths, DNS, Services, and receivers.
- [ ] Distinguished Jaeger v1 Agent, Collector, Query, and OTLP endpoints.
- [ ] Documented propagation formats, extraction/injection order, and baggage.
- [ ] Documented sampler, probability/rate, remote sampling, and fallback.
- [ ] Identified service identity/resource attributes and tag conventions.
- [ ] Recorded config sources, precedence, ConfigMaps, and Secret references.
- [ ] Understood queue, retry, timeout, backpressure, and shutdown flush behavior.
- [ ] Saved evidence with revision/time/owner, containing no secret values.
- [ ] Ranked migration risk and confirmed service owners.
- [ ] Created mapping to OpenTelemetry SDK/OTLP and Jaeger v2 endpoints.
- [ ] Captured sample traces to verify continuity before/after migration.

## Key Takeaways

Before migrating Jaeger v1 to Jaeger v2, inventory per service and workload. Accurately record client/SDK/agent, version, initialization method, reporter/exporter, protocol, endpoint, propagation, sampling, resource attributes, config sources, Secret references, and reliability behavior. Historical ports like 6831/UDP, 14250/gRPC, or 14268/HTTP are clues, not proof of protocol; verify actual receivers, clients, and network paths.

Jaeger v2 typically ingests OTLP over gRPC `4317` or HTTP `4318` when receivers are enabled, but do not assume every legacy transport is preserved. Propagation and sampling are separate concerns from exporter protocol: check both inbound/outbound context, remote sampling, and fallbacks. Only mark an inventory complete when it has an owner, evidence, and a clear target mapping; unknown values must be retained as risks to address before the migration wave.

## References

- [Jaeger v1 – Client Libraries](https://www.jaegertracing.io/docs/1.57/client-libraries/): Jaeger clients, reporters, and how to configure Jaeger clients.
- [Jaeger v1 – APIs and Ports](https://www.jaegertracing.io/docs/1.57/apis/): Agent, collector, query endpoints, and related protocols.
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): Ingesting traces via OTLP and configuring Jaeger v2.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): Receivers, exporters, extensions, and service pipelines.
- [OpenTelemetry – Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): Configuring SDKs using `OTEL_*` environment variables.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): TraceId, SpanId, samplers, span attributes, and context.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` specification.
- [W3C Baggage](https://www.w3.org/TR/baggage/): Propagating baggage across distributed components.
- [OpenTelemetry Protocol – OTLP](https://opentelemetry.io/docs/specs/otlp/): OTLP gRPC/HTTP and payload formats.