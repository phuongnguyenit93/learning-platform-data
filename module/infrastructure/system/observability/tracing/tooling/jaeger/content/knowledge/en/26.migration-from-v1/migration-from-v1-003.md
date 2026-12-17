# Replacing Legacy Jaeger Exporters with OTLP When Required by Libraries

Applications on Jaeger v1 are often instrumented with a Jaeger client or an exporter tied directly to a Jaeger-specific protocol. When that library becomes unmaintained, is dropped from newer SDKs, or is no longer compatible with the current runtime, the right path forward is moving to the OpenTelemetry SDK and an OTLP exporter. Jaeger v2 accepts OTLP as a standard ingest protocol, so applications do not need to depend on a Jaeger-specific exporter to send traces.

Replacing the exporter is part of a migration, not just changing a hostname or port. You must inspect how the application creates spans, resource attributes, context propagation, sampling, batching, TLS, and shutdown. If you swap the exporter without preserving trace context across services, traces can split into independent traces. If you alter the sampler unintentionally, stored span counts and failure investigation capabilities can also shift substantially.

## 1. Why Migrate from Jaeger Exporters to OTLP?

Jaeger-specific exporters typically tie an application to a particular client library, model, or transport. OTLP is OpenTelemetry's vendor-neutral telemetry protocol, supported by many SDKs and Collectors. Using OTLP provides several benefits:

- Applications use a unified OpenTelemetry API/SDK instead of relying on a dedicated Jaeger client.
- The same exporter can send to Jaeger v2, an OpenTelemetry Collector, or an OTLP-compatible gateway.
- You can select OTLP/gRPC or OTLP/HTTP depending on your network environment and SDK.
- Resource attributes and semantic conventions are more consistent across languages.
- You can add processors, routing, sampling, or buffering in the Collector without changing application instrumentation.
- Reduces risk when old Jaeger exporter libraries are deprecated, archived, or lack support for newer runtimes.

Jaeger v2 is built on the OpenTelemetry Collector architecture. It can receive traces through an OTLP receiver enabled and configured in the deployment. Verify the receiver, port, protocol, and TLS of the exact Jaeger v2 binary/configuration running; do not assume all listeners are open merely because a container uses a Jaeger v2 image.

## 2. Old Flow vs. New Flow

A common Jaeger v1 flow looks like this:

```text
Application
  instrumentation / Jaeger client
          |
          | Jaeger Thrift or specific transport
          v
      Agent / Collector v1
          |
          v
       Jaeger storage
```

After migrating to OpenTelemetry and Jaeger v2:

```text
Application
  OpenTelemetry API + SDK
          |
          | OTLP/gRPC :4317
          | or OTLP/HTTP :4318
          v
      Jaeger v2 OTLP receiver
          |
          v
     Collector pipeline
  processors / sampling / batch
          |
          v
       Trace storage
          |
          v
       Jaeger Query/UI
```

Ports `4317` and `4318` are common defaults for OTLP/gRPC and OTLP/HTTP. Actual settings may differ; inspect your environment's listener config and Kubernetes Services. If applications send through an intermediate OpenTelemetry Collector, the SDK endpoint points to the Collector, and the Collector exports OTLP to Jaeger v2 or the designed storage pipeline.

## 3. Identifying Active Legacy Jaeger Libraries

Before modifying code, identify the exact components creating and sending spans. An application may simultaneously contain instrumentation libraries, API abstractions, and standalone exporters.

| Indicator in Project | Role | Migration Direction |
|---|---|---|
| Jaeger client SDK | Creates spans, context, and sends data via Jaeger API | Migrate instrumentation to OpenTelemetry API/SDK or use a supported temporary bridge |
| Jaeger exporter for OpenTracing/OpenTelemetry | Converts spans to Jaeger protocol | Replace exporter with language-appropriate OTLP exporter |
| Jaeger Agent endpoint | Receives data from old applications/SDKs | Point endpoint to OTLP receiver or Collector gateway |
| Jaeger Thrift exporter | Sends Thrift payloads | Use OTLP/gRPC or OTLP/HTTP; do not change the port while keeping the old payload |
| Jaeger-specific remote sampler | Fetches sampling strategy from Jaeger backend | Redesign sampler with OpenTelemetry SDK or Collector policy |

Read dependency trees/lockfiles and runtime configuration to verify which library is actually initialized. Do not just search for the string `jaeger` in package names: some packages only hold models or propagators, while the real exporter may already be OTLP.

For applications using the OpenTracing API, evaluate compatible bridges in the language ecosystem before rewriting instrumentation. A bridge supports step-by-step migration, but do not keep two independent SDKs instrumenting the same request, as that can create duplicate spans or incompatible contexts. The long-term goal is one OpenTelemetry SDK and one clear export pipeline.

## 4. Verifying the Jaeger v2 OTLP Receiver Before Switching Clients

Before rolling out application changes, verify the receiving side:

1. Jaeger v2 is running the intended release and config.
2. The OTLP receiver is declared in the configuration.
3. gRPC or HTTP protocols are enabled accordingly.
4. Listeners bind on an address reachable by applications/Collectors, typically the Pod interface rather than `127.0.0.1` only.
5. Kubernetes Service or network endpoints expose the right ports.
6. TLS/authentication is configured consistently between clients and the receiver.
7. Test traces can be retrieved via Jaeger Query.

Minimal OTLP receiver configuration example in Collector structure:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is a pipeline illustration; exporters, extensions, and storage config must be components supported by the deployed Jaeger v2 distribution. If a receiver is already configured, do not declare duplicates. Check startup logs to confirm ports are actually listening and the traces pipeline initialized successfully.

## 5. Choosing OTLP/gRPC vs. OTLP/HTTP

Both protocols transmit OTLP protobuf but differ in transport:

| Criterion | OTLP/gRPC | OTLP/HTTP |
|---|---|---|
| Common port | `4317` | `4318` |
| Transport | gRPC over HTTP/2 | HTTP POST |
| Trace path | gRPC service/method | `/v1/traces` |
| Best suited for | Service-to-service over HTTP/2-capable networks | Proxies, firewalls, or HTTP-preferred environments |
| Proxy config | Requires proper gRPC/HTTP2 upstreaming | Must preserve path and POST body |
| Selection | Good when SDK and network stably support gRPC | Useful when gRPC is restricted or HTTP routing is easier to operate |

Do not send Thrift payloads to an OTLP port. Changing port `4317` to an old Jaeger port does not turn the payload into OTLP; the exporter and protocol must be replaced in the application.

## 6. Configuring via Environment Variables

Popular OpenTelemetry SDKs support configuring the OTLP exporter via environment variables. Example using OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.8.0,deployment.environment.name=production
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4317
OTEL_PROPAGATORS=tracecontext,baggage
```

With OTLP/HTTP protobuf:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4318
OTEL_PROPAGATORS=tracecontext,baggage
```

When using the general `OTEL_EXPORTER_OTLP_ENDPOINT`, OTLP/HTTP exporters typically append the signal path `/v1/traces` automatically. If using the traces-specific variable `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, the value is the exact endpoint and must include `/v1/traces`, for example:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-otlp.observability.svc.cluster.local:4318/v1/traces
```

Environment variables must be supported by the SDK/auto-instrumentation in use. Some libraries use custom configuration or support only a subset of OTEL environment variables; verify version-specific documentation. Do not set both the general endpoint and the traces-specific endpoint unintentionally, as signal-specific variables can override general settings.

## 7. Java Migration Example

Legacy Java applications may use a Jaeger client or Jaeger exporter. When moving to OpenTelemetry, add the OTLP exporter artifact matching the OpenTelemetry BOM/SDK version used by the project. Example Maven dependencies:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
```

`${otel.version}` is managed centrally in the project; choose a release compatible with your JDK, frameworks, and instrumentation libraries without arbitrarily mixing OTel artifacts across different versions.

If the application uses the OpenTelemetry Java agent, you can configure the exporter without initializing the SDK in code:

```bash
java \
  -javaagent:/opt/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://jaeger-otlp.observability.svc:4317 \
  -jar checkout.jar
```

Do not attach the Java agent alongside a manually initialized SDK if both instrument the same frameworks/requests without clear ownership boundaries. When using an agent, verify supported system properties and environment variables for your agent version.

For OTLP/HTTP, set protocol `http/protobuf` and port `4318`; endpoint semantics must match the exporter. After migration, remove the legacy Jaeger exporter dependency once no classes/references remain, and inspect the dependency tree to ensure two exporters are not running simultaneously.

## 8. Python Migration Example

In Python, replace the Jaeger exporter package with the corresponding OpenTelemetry OTLP exporter package. With auto-instrumentation, install the distro and OTLP exporter according to your version's instructions:

```bash
pip install opentelemetry-distro opentelemetry-exporter-otlp
```

Run the application with OTLP/gRPC:

```bash
OTEL_SERVICE_NAME=checkout \
OTEL_TRACES_EXPORTER=otlp \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc:4317 \
opentelemetry-instrument python app.py
```

If the project initializes `TracerProvider` manually, register `BatchSpanProcessor` with the appropriate `OTLPSpanExporter`. Avoid registering both a Jaeger exporter and an OTLP exporter in production except during a time-boxed dual-export phase with clear comparison goals.

## 9. Node.js Migration Example

In Node.js, select the OTLP exporter matching your transport:

```bash
npm install @opentelemetry/sdk-node \
  @opentelemetry/api \
  @opentelemetry/exporter-trace-otlp-grpc
```

Or use the OTLP/HTTP protobuf package if HTTP transport is preferred. A minimal SDK setup with gRPC:

```javascript
const { NodeSDK } = require('@opentelemetry/sdk-node');
const { OTLPTraceExporter } = require('@opentelemetry/exporter-trace-otlp-grpc');
const { Resource } = require('@opentelemetry/resources');

const traceExporter = new OTLPTraceExporter({
  url: 'http://jaeger-otlp.observability.svc:4317',
});

const sdk = new NodeSDK({
  traceExporter,
  resource: new Resource({
    'service.name': 'checkout',
    'service.version': '2.8.0',
    'deployment.environment.name': 'production',
  }),
});

sdk.start();

process.on('SIGTERM', async () => {
  await sdk.shutdown();
  process.exit(0);
});
```

`Resource` construction APIs can differ across OpenTelemetry JS versions; check your pinned package documentation. Ensure the SDK initializes before importing modules needing auto-instrumentation, and call `shutdown()` during lifecycle exit to flush remaining spans.

## 10. Go Migration Example

In Go, replace the Jaeger exporter with an OTLP trace exporter. For gRPC, the commonly used package is `go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracegrpc`; for HTTP, `otlptrace/otlptracehttp`. Keep `go.opentelemetry.io/otel` modules and exporters aligned on compatible versions.

Example environment variable configuration where supported by SDK/runtime:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-otlp.observability.svc:4317
```

When initializing the SDK manually, create the OTLP exporter, attach `sdktrace.NewBatchSpanProcessor(exporter)` to `TracerProvider`, set the `service.name` resource, and call `TracerProvider.Shutdown(ctx)` when the application exits. Shut down the SDK before the process exits so the exporter has a chance to flush pending spans.

## 11. Preserving Service Identity and Resource Attributes

A successful exporter migration must keep service identity consistent. In OpenTelemetry, `service.name` is the primary resource attribute Jaeger uses to group traces by service. Standardize these attributes as well:

| Attribute | Example | Purpose |
|---|---|---|
| `service.name` | `checkout` | Service name displayed in Jaeger |
| `service.namespace` | `commerce` | Groups services by business domain |
| `service.version` | `2.8.0` | Distinguishes deployed versions |
| `deployment.environment.name` | `production` | Distinguishes environments |
| `service.instance.id` | Pod UID or instance ID | Identifies individual instances during investigation |

Do not use Pod names as `service.name`; each rollout will generate a new service name and fragment the service map. Keep `service.name` stable and put Pod/instance identifiers in `service.instance.id` or appropriate resource attributes.

Verify operation names, span kinds, statuses, events, and attributes after migration. Jaeger can display spans even if semantic attributes change, but dashboards, query filters, or alerts relying on legacy tags may stop matching. Map legacy Jaeger tags to OpenTelemetry semantic conventions and update related queries.

## 12. Preserving Trace Context Across Services

The exporter alone does not guarantee traces stitch together across services. Context propagation is responsible for carrying Trace IDs, Span IDs, and sampling flags across process boundaries.

OpenTelemetry typically uses W3C Trace Context (`traceparent`, `tracestate`) and W3C Baggage. Legacy Jaeger systems may use `uber-trace-id`; B3 or custom formats can also exist at gateways/service meshes.

During a mixed estate phase:

1. List existing propagation headers at ingress, message brokers, and service-to-service clients.
2. Identify which propagators the old and new SDKs support.
3. Configure a composite/dual propagator if supported by SDK and runtime, or translate at the gateway according to plan.
4. Avoid having a service inject W3C while downstream only reads `uber-trace-id`.
5. Test traces flowing from old services to new services and vice versa.
6. Remove legacy propagators only after no workloads need compatibility.

Common environment setting for W3C:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

If Jaeger propagation is required during transition, only configure the `jaeger` propagator when the SDK/auto-instrumentation includes the corresponding extension and supports that value. Do not assume every runtime ships with the Jaeger propagator just because OpenTelemetry API is installed. Test actual headers across every hop.

## 13. Sampling Is Not Automatically Preserved

Legacy Jaeger clients may use constant, probabilistic, rate-limiting, or remote sampling strategies. When moving to the OpenTelemetry SDK, sampling config must be mapped explicitly. The OTLP exporter only ships spans recorded by the SDK; it does not carry over legacy remote sampler mechanics automatically.

Example head sampling via environment variables on supported SDKs:

```bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
```

This example retains roughly 10% of new traces by ratio and honors parent sampling decisions via the parent-based sampler. Exact behavior must be verified in your SDK/runtime. If the system previously used remote sampling, decide whether to replace it with an SDK sampler, Collector tail sampling, or another control plane.

Distinguish between:

- **Head sampling:** decides early at the SDK; saves network/storage but cannot make decisions based on final request errors before outcomes are known.
- **Tail sampling:** decides after receiving spans at the Collector; can retain error/slow traces but must group spans by trace and provision sufficient memory/traffic capacity.
- **Parent-based sampling:** attempts to keep decisions consistent across services using the sampling flag in propagated context.

During migration, do not change the sampler and exporter simultaneously without a baseline. If trace volume drops after rollout, distinguish sampling decisions from OTLP errors, filter processors, or storage write failures.

## 14. Batching, Retries, and Shutdown

SDKs should use a batch span processor instead of synchronously exporting individual spans on the request path. Batching lowers network overhead but buffers data temporarily in memory, so configure queue size, batch size, schedule delay, and export timeouts according to your SDK.

Check these points:

- Is the batch queue large enough for bursts without exceeding memory limits?
- Does export timeout align with network and receiver latency?
- Are retries supported by the SDK/exporter with appropriate bounds?
- When the process receives SIGTERM, does the SDK flush/shutdown before container exit?
- Is Kubernetes `terminationGracePeriodSeconds` long enough for shutdown?
- When the receiver is unavailable, how does a full SDK queue drop spans and which metric reports it?

For instance, the Java SDK must call `SdkTracerProvider.close()` or equivalent shutdown; the Node SDK needs `sdk.shutdown()`; the Go SDK needs `TracerProvider.Shutdown(ctx)`. Specific API names vary by SDK. Do not rely solely on `process.exit()` or forceful termination and expect batches to drain.

## 15. TLS and Authentication for OTLP Export

Inside an internal cluster, endpoints may use HTTP if networks are isolated and policies permit. Across network boundaries or in production environments with security requirements, use TLS and proper client authentication.

Verify:

- Clients verify the CA and hostname of the receiver/gateway.
- If using mTLS, client certificates are issued per workload identity and rotated.
- Bearer tokens/API keys are transmitted in secure headers, never in URLs.
- Gateways do not log credentials into access logs.
- OTLP receivers are not exposed more broadly than necessary.
- gRPC clients and ingresses support HTTP/2 when using OTLP/gRPC.

Environment variables supporting certificates/headers can differ across SDKs and exporter versions. Prefer documented SDK settings; do not invent arbitrary variables assuming the exporter reads them. Never disable TLS verification to work around certificate errors.

## 16. Avoiding Long-Term Dual-Export and Duplicate Spans

During comparison phases, an application may temporarily export the same trace to both the old backend and Jaeger v2 OTLP. Only do this with a clear goal, deadline, and controls:

- Ensure both exporters do not write into the same storage/index in a way that creates duplicate records.
- Monitor the additional network and storage costs.
- Use Trace ID/Span ID to compare completeness rather than just counting total spans.
- Clearly designate which export path is the system of record.
- Set a firm end date for dual-write and steps to remove old configs.

Do not leave legacy Jaeger exporters and OTLP exporters running indefinitely. That can double load, introduce duplicates, or leave operators unsure which trace is authoritative. Once the OTLP canary passes criteria, shift traffic gradually and remove the old exporter.

## 17. Migration Roadmap by Service Group

A safe rollout can be divided into phases:

### Phase A — Inventory

- List services, languages, runtimes, Jaeger clients/exporters, and versions.
- Identify current transports: Agent/Thrift, Collector/Thrift, or other exporters.
- Record service names, tags, operations, sampling, and propagation formats.
- Identify services still using OpenTracing or legacy APIs.

### Phase B — Prepare Jaeger v2

- Enable OTLP gRPC/HTTP receivers as required.
- Create internal Service/DNS or Collector gateway endpoints.
- Verify TLS/auth and NetworkPolicy.
- Send a canary trace over OTLP before changing applications.
- Confirm the trace can be searched and opened in Jaeger Query.

### Phase C — Migrate a Canary Service

- Replace the legacy Jaeger exporter with an OTLP exporter.
- Keep `service.name` and context propagation unchanged on initial rollout.
- Keep an equivalent sampling ratio if possible and document any differences.
- Monitor accepted/sent/refused spans, export errors, and trace completeness.
- Verify traces traversing old and new services share the same Trace ID.

### Phase D — Expand

- Migrate service groups based on criticality and rollback readiness.
- Monitor throughput, storage writes, Query latency, and costs.
- Update dashboards/queries relying on old tags or semantic attributes.
- Decommission legacy Jaeger Agents/endpoints once no clients depend on them.

### Phase E — Cleanup

- Remove unused Jaeger exporter/client dependencies.
- Remove old secrets, ports, Services, and configs after confirming zero traffic.
- Remove legacy propagators once the mixed estate ends.
- Update runbooks and operational documentation.

## 18. Rollback and Completion Criteria

Before rolling out, retain old artifacts/configs and define rollback procedures. Rollback is not just switching endpoints; it must restore exporter dependencies, propagation, and sampling configs compatible with the old backend if they were changed.

Canary criteria can include:

- Stable OTLP export success with no abnormal spikes in refused spans.
- Trace IDs and parent-child relationships preserved across service boundaries.
- `service.name`, version, and environment displayed accurately in Jaeger.
- Span/trace volume does not drop outside expected sampling policy.
- Traces can be searched and opened within target latency.
- Zero TLS, auth, gRPC protocol, or HTTP path errors.
- CPU, memory, network, and storage load stay within baseline thresholds.
- Rollback has been tested or can be executed within committed SLA.

If OTLP export fails, first check receiver listeners, DNS/Service, protocol, TLS/auth, and endpoint path. If export succeeds but traces split, check propagators and instrumentation. If fewer traces appear, check samplers/filters. If new traces appear slowly, check Collector queues, Kafka lag, and storage indexing.

## 19. Practical Lab: Replacing Jaeger Exporter with OTLP

Perform in staging with a test service:

1. Record current Jaeger exporter/client dependencies, service name, sampling config, and propagation headers.
2. Confirm the Jaeger v2 OTLP receiver is active on the chosen port/protocol.
3. Send a canary trace from a standalone OpenTelemetry SDK and find it in Jaeger UI.
4. Replace the Jaeger-specific exporter with the OTLP exporter for your language/runtime.
5. Configure `OTEL_SERVICE_NAME`, OTLP endpoint, protocol, and propagators.
6. Start the canary service; issue requests spanning at least two instrumented services.
7. Open the trace and confirm Trace ID, parent/child spans, service names, status, and attributes.
8. Compare accepted/sent spans, sampling rate, and latency against baseline.
9. Simulate brief receiver unavailability in staging; observe exporter retry/queue/drop behavior and shutdown flush.
10. Remove the old Jaeger exporter from the canary after meeting criteria; inspect the dependency tree and ensure no dual-export remains.
11. Execute a rollback drill to confirm the revert path works.

Success criteria are met when the service sends OTLP to Jaeger v2, traces link correctly across services, resource attributes and sampling match plan, no old exporter sends duplicate data, and operators can observe export errors.

## 20. Production Checklist

- [ ] Accurately identified legacy Jaeger client/exporter and its initialization point.
- [ ] Jaeger v2 OTLP receiver enabled and verified with a test trace.
- [ ] SDK/runtime uses an OTLP exporter with proper transport and endpoint.
- [ ] OTLP/gRPC uses HTTP/2 properly; OTLP/HTTP preserves `/v1/traces`.
- [ ] `service.name`, namespace, version, and environment remain unchanged unless planned.
- [ ] Propagation is compatible between old and new workloads.
- [ ] Sampling is explicitly mapped; legacy remote samplers are not forgotten.
- [ ] Batch processor/SDK queues and shutdown flush are configured.
- [ ] TLS/authentication and secret rotation comply with policy.
- [ ] Metrics/logs exist to detect receiver refused spans and exporter failures.
- [ ] Trace completeness and parent-child relationships verified.
- [ ] No indefinite dual-export or duplicate storage writes.
- [ ] Canary rollout plan, stop criteria, and rollback ready.
- [ ] Old Jaeger exporters/clients removed only after zero dependent consumers remain.
- [ ] Runbooks, dashboards, and dependency inventories updated.

When a legacy Jaeger exporter library is no longer suitable, replacing it with the OpenTelemetry SDK and OTLP exporter transitions applications to the standard protocol natively ingested by Jaeger v2. Migration must preserve service identity, context propagation, and sampling while verifying receivers, transports, TLS, batching, and shutdown. Rolling out service by service through canaries, comparing trace completeness, and removing old exporters once the OTLP path stabilizes minimizes the risk of lost spans, broken traces, or duplicate data.

## References

- [Jaeger v2 - Deployment and configuration](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry - OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry - SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
- [OpenTelemetry - Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry - Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Java - OTLP exporter](https://opentelemetry.io/docs/languages/java/exporters/)
- [OpenTelemetry Python - OTLP exporter](https://opentelemetry.io/docs/languages/python/exporters/)
- [OpenTelemetry JavaScript - OTLP exporter](https://opentelemetry.io/docs/languages/js/exporters/)
- [OpenTelemetry Go - OTLP exporter](https://opentelemetry.io/docs/languages/go/exporters/)