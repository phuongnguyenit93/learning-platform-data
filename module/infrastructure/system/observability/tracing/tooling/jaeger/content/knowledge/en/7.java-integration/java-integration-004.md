# Choosing the Appropriate OTLP Endpoint and Protocol for the Java Agent or SDK in Use

Java applications send distributed traces to Jaeger v2 via the OpenTelemetry Protocol (OTLP). When configuring the exporter, you must choose the proper protocol, receiver address, and endpoint according to how the Java agent or OpenTelemetry SDK interprets configuration. A misconfiguration often causes the application to keep running normally while traces never appear in Jaeger.

Jaeger v2 receives OTLP over two main protocols: gRPC on port 4317 and HTTP on port 4318. Both the Java agent and Java SDK can export traces via OTLP/gRPC or OTLP/HTTP Protobuf. The appropriate protocol depends on network infrastructure, proxies, TLS, application packaging, and Jaeger receiver configuration. Additionally, shared endpoints and trace-specific endpoints follow different path-appending rules when using HTTP.

This lesson helps you choose a protocol for the Java agent or SDK, configure via environment variables and system properties, declare the exporter in Java code, pick the right hostname when running in Docker/Kubernetes, verify TLS, and troubleshoot common issues when traces fail to reach Jaeger.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between OTLP/gRPC and OTLP/HTTP Protobuf.
- Choose port 4317 or 4318 based on the Jaeger v2 receiver protocol.
- Configure the Java agent via environment variables or system properties.
- Distinguish between a shared OTLP endpoint and a trace-specific endpoint.
- Configure the OTLP exporter in the OpenTelemetry Java SDK.
- Select the right address when Java runs on a host, Docker, or Kubernetes.
- Recognize requirements for HTTP/2, TLS, certificates, and NetworkPolicy.
- Diagnose errors involving wrong protocol, wrong path, DNS, port, or sampling configuration.

## 1. Connection Flow from Java to Jaeger

The Java agent or SDK creates spans and exports them to the OTLP receiver. Jaeger receives spans through the collector pipeline, processes them, and writes them to storage. The Query API and Jaeger UI read data from storage so operators can search traces.

```mermaid
flowchart LR
    A["Java application"] --> B["OpenTelemetry Java Agent / SDK"]
    B -->|"OTLP/gRPC :4317"| C["Jaeger v2 OTLP receiver"]
    B -->|"OTLP/HTTP :4318/v1/traces"| C
    C --> D["Collector pipeline"]
    D --> E["Trace storage"]
    E --> F["Jaeger Query / UI :16686"]
```

Distinguish between ingest endpoints and query endpoints:

| Endpoint | Purpose |
|---|---|
| `localhost:4317` | Receives OTLP/gRPC |
| `http://localhost:4318/v1/traces` | Receives OTLP/HTTP for traces |
| `http://localhost:16686` | Jaeger UI and HTTP Query API |
| `localhost:16685` | QueryService gRPC |

The Java exporter must send to the OTLP receiver, typically port 4317 or 4318. Port 16686 is used for opening the UI and querying; it is not a trace ingestion port. Being able to reach the UI from the application does not prove the exporter is properly configured.

In the Jaeger v2 configuration, the OTLP receiver must be declared and enabled in the traces pipeline. If using a custom configuration, verify that the corresponding gRPC or HTTP receiver is listening and published via Service, container ports, or NetworkPolicy.

## 2. Comparing OTLP/gRPC and OTLP/HTTP

Both protocols transport OTLP data, but they differ in transport mechanics and endpoint configuration.

| Criterion | OTLP/gRPC | OTLP/HTTP Protobuf |
|---|---|---|
| Default Jaeger port | 4317 | 4318 |
| Transport protocol | gRPC over HTTP/2 | HTTP, typically binary Protobuf |
| Trace endpoint | Receiver address, e.g., `http://jaeger:4317` | Path `/v1/traces`, e.g., `http://jaeger:4318/v1/traces` |
| Network requirement | Requires HTTP/2 and gRPC support | Passes through HTTP proxies more easily if the proxy supports the endpoint |
| Operational characteristics | A single gRPC connection can serve continuous exports | HTTP POST requests per OTLP/HTTP |
| Suitable use cases | Internal networks supporting gRPC/HTTP2, stable collector connections | HTTP-preferred infrastructure, proxies, or HTTP-only gateways |

### When to Choose gRPC?

Choose OTLP/gRPC when:

- The Java application and Jaeger collector reside in an internal network that supports HTTP/2.
- Proxy, ingress, or service mesh infrastructure allows gRPC traffic to pass properly.
- You want to use Jaeger's standard gRPC endpoint on port 4317.
- Applications and libraries are already standardized on gRPC.

gRPC requires an end-to-end working HTTP/2 path. A proxy supporting only HTTP/1.1 or an ingress configuration without gRPC enabled can cause connections to fail even when the TCP port is open. For unencrypted local connections, the endpoint usually looks like `http://localhost:4317`; when using TLS, endpoint and certificates must match the receiver.

### When to Choose HTTP Protobuf?

Choose OTLP/HTTP Protobuf when:

- Infrastructure already has HTTP proxies or gateways supporting POST to the OTLP endpoint.
- You want to inspect requests using familiar HTTP tools.
- The network is inconvenient for gRPC/HTTP2.
- Runtimes and SDKs are already standardized on OTLP/HTTP.

OTLP/HTTP Protobuf sends binary Protobuf payloads over HTTP. It is not arbitrary JSON. If crafting payloads manually for testing, follow the OTLP Protobuf JSON mapping; in Java applications, the official exporter serializes data into the proper format automatically.

Neither protocol is universally better in every system. What matters is that the Java exporter, Jaeger receiver, and entire network path agree on the protocol, endpoint, and TLS.

## 3. Choosing the Endpoint: Key OTLP Rules

OpenTelemetry provides shared endpoint configuration and signal-specific endpoint configuration. Java exporters can send traces, metrics, or logs; Jaeger is a tracing backend, so this lesson focuses on traces.

Two commonly used environment variables:

- `OTEL_EXPORTER_OTLP_ENDPOINT`: shared base endpoint for signals.
- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`: dedicated endpoint for traces.

When using OTLP/HTTP, these two variables handle paths differently:

| Configuration | Example Value | How It Is Used for Traces |
|---|---|---|
| Shared endpoint | `http://jaeger:4318` | The SDK automatically appends `/v1/traces` |
| Dedicated traces endpoint | `http://jaeger:4318/v1/traces` | Uses the declared endpoint as-is |

For example, if you set the shared endpoint to `http://localhost:4318`, the Java exporter sends requests to `http://localhost:4318/v1/traces`. If you set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, you must supply the full URL with the signal path, such as `http://localhost:4318/v1/traces`.

With OTLP/gRPC, the endpoint is the receiver address without adding the HTTP path `/v1/traces`. For example, `http://localhost:4317`.

This is a common configuration mistake: using the trace-specific endpoint but omitting `/v1/traces`, or adding that path to a gRPC endpoint. Confirm the protocol clearly before entering the URL.

## 4. Configuring the OpenTelemetry Java Agent

The Java agent automatically instruments many Java frameworks and libraries. Once attached to the JVM, the exporter can be configured without modifying application source code.

### Running the Agent with OTLP/gRPC

Example on Linux/macOS:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar checkout.jar
```

PowerShell example on Windows:

```powershell
$env:OTEL_SERVICE_NAME = "checkout"
$env:OTEL_TRACES_EXPORTER = "otlp"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "grpc"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4317"

java -javaagent:C:\otel\opentelemetry-javaagent.jar -jar .\checkout.jar
```

Environment variables must be set in the same environment where the JVM is launched. `OTEL_SERVICE_NAME` sets the `service.name` resource attribute, allowing Jaeger to group spans by service. The service name should remain stable across deployments, such as `checkout`, `payment`, or `inventory`.

### Running the Agent with OTLP/HTTP Protobuf

Switch protocol and endpoint:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar checkout.jar
```

Because this is a shared endpoint, the SDK automatically appends `/v1/traces` when exporting traces. If you want to declare a trace-specific endpoint, use:

```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces
```

There is no need to set both the shared endpoint and dedicated endpoint without a reason. The trace-specific endpoint takes higher precedence over the shared endpoint for the traces signal.

### Using System Properties Instead of Environment Variables

Configuration can be passed directly to the JVM:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=checkout \
  -Dotel.traces.exporter=otlp \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.exporter.otlp.endpoint=http://localhost:4317 \
  -jar checkout.jar
```

The system property name corresponds to the environment variable name without the `OTEL_` prefix, lowercased and separated by dots. For example, `OTEL_EXPORTER_OTLP_ENDPOINT` maps to `otel.exporter.otlp.endpoint`.

Avoid setting the same property in multiple places with different values. If configuring via both environment variables and system properties simultaneously, verify the precedence rules of your Java agent version; ideally, standardize on a single configuration source per environment.

### Enabling Only the OTLP Trace Exporter

You can explicitly set `OTEL_TRACES_EXPORTER=otlp` to define the traces exporter. Metrics and logs are separate signals; Jaeger is not a general-purpose storage backend for all three. If the application sends metrics or logs, configure appropriate backends or route via an OpenTelemetry Collector.

## 5. Configuring the OpenTelemetry Java SDK in Code

When an application instruments itself using the OpenTelemetry Java SDK, the exporter is created in Java code or via autoconfiguration. The OTLP exporter dependency must be present in the build; manage OpenTelemetry artifacts using the BOM to keep modules on compatible versions.

### OTLP/gRPC Exporter

Example exporter initialization:

```java
OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://localhost:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();
```

The exporter sends spans via OTLP/gRPC to the Jaeger receiver. In a complete application, configure a resource with `service.name`, create an OpenTelemetry instance using the tracer provider, instrument operations, and close the provider properly on application shutdown to flush batched data.

### OTLP/HTTP Exporter

If choosing HTTP Protobuf, use the HTTP exporter:

```java
OtlpHttpSpanExporter exporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://localhost:4318/v1/traces")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();
```

With the Java SDK exporter API, `setEndpoint` on the HTTP span exporter expects the full trace endpoint. Keep the `/v1/traces` path. If using autoconfiguration, apply the shared vs. signal-specific endpoint rules covered earlier.

### Setting Service Name and Resource Attributes

The Resource describes the process or service emitting telemetry. At minimum, set `service.name`. You can add version and deployment environment:

```bash
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.2,deployment.environment.name=staging
```

Avoid putting pod UIDs, request IDs, or user IDs into `service.name`. Frequently changing values should go into appropriate attributes only if truly needed, considering cardinality and sensitive data.

### Batching and Shutdown

BatchSpanProcessor buffers spans before exporting to reduce request overhead. On application shutdown, close `SdkTracerProvider` or invoke an appropriate shutdown routine to flush pending spans. If the JVM is killed abruptly, unsent batches may be lost even if the Jaeger receiver is healthy.

## 6. Selecting the Address Based on Where Java Runs

The same Jaeger receiver can be reached via different hostnames depending on the network namespace. `localhost` always points to the current machine or container, not automatically to Jaeger.

| Java Application Location | Example gRPC Endpoint | Example HTTP Endpoint |
|---|---|---|
| Directly on host machine, Jaeger also on host | `http://localhost:4317` | `http://localhost:4318` |
| Java in Docker, Jaeger ports published to host | `http://host.docker.internal:4317` (Docker Desktop) | `http://host.docker.internal:4318` |
| Java and Jaeger in the same Docker network | `http://jaeger:4317` | `http://jaeger:4318` |
| Java and Jaeger in the same Kubernetes namespace | `http://jaeger:4317` | `http://jaeger:4318` |
| Different Kubernetes namespaces | `http://jaeger.observability.svc.cluster.local:4317` | `http://jaeger.observability.svc.cluster.local:4318` |

The service names in the table are examples; replace them with the actual Service DNS of your environment. In Kubernetes, the full format is typically `<service>.<namespace>.svc.cluster.local`; the cluster domain may vary depending on cluster configuration.

### Java and Jaeger on the Same Docker Network

Example creating a network and running Jaeger:

```bash
docker network create tracing-local

docker run -d --rm --name jaeger --network tracing-local \
  -p 16686:16686 -p 4317:4317 -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Run the Java container on the same network and set the endpoint to `http://jaeger:4317` or `http://jaeger:4318` depending on protocol. Do not use `localhost` inside the application container because it points to the Java container itself.

### Kubernetes Service

Java applications in a cluster typically send to an internal Service:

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
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
    - name: otlp-http
      port: 4318
      targetPort: 4318
  type: ClusterIP
```

The selector must match the labels of pods receiving OTLP. The Service must have ready endpoints, and NetworkPolicy must allow traffic from the Java namespace or pods to the receiver ports. If Java and Jaeger are in different namespaces, use the full DNS or service name with namespace.

## 7. TLS, Certificates, and Securing Connections

In local development, plain HTTP connections are often used to simplify testing. In shared environments or across untrusted networks, secure OTLP with TLS or mTLS according to infrastructure design.

Items to align:

- The Jaeger receiver must be configured for TLS with an appropriate certificate and private key if the endpoint requires TLS.
- The Java exporter must trust the CA that issued the receiver's certificate.
- The DNS name used by Java must match a Subject Alternative Name (SAN) on the certificate.
- With mTLS, both receiver and client require certificates/keys per mutual authentication policy.
- Intermediate proxies or service meshes must support the protocol in use and forward TLS using the proper termination or passthrough model.

For the Java exporter, configure certificates and client certificate/key using the OTLP exporter properties supported by your Java agent/SDK version. Do not disable certificate verification as a shortcut for TLS errors in production. If using self-signed certificates locally, configure a dedicated trust store or CA for the test application.

Use `https://` when the receiver is configured with TLS. An `http://` endpoint sends data unencrypted; do not send traces containing internal details across public networks this way. Traces can contain routes, database names, error codes, and request attributes; apply corresponding data protection policies.

## 8. Sampling and Context Propagation on the Java Side

Configuring the right endpoint only solves transferring data from Java to Jaeger. If the SDK does not create spans or sampling drops traces before export, Jaeger cannot display them.

Two areas to verify:

**Sampling:** The Java SDK or agent may apply a sampler before sending spans. During testing, ensure the sampler allows test requests to be recorded. In production, select head sampling or remote sampling per system policy; do not raise sampling indefinitely just to inspect one trace.

**Context propagation:** When a request travels from one Java service to another, instrumentation needs to inject and extract trace context, typically W3C Trace Context via the `traceparent` header. If the downstream service does not receive or forward the header, Jaeger may show separate traces instead of one cross-service journey.

For Java applications using HTTP clients, frameworks, or messaging libraries, verify whether those libraries have compatible instrumentation. If using the agent, confirm the library falls within the agent version's auto-instrumentation scope; if using the SDK, manual instrumentation or additional instrumentation modules may be needed.

## 9. Diagnosing Connection and Export Errors

When traces do not appear, trace from the Java exporter to the receiver and then to storage/query. Do not start by changing sampling or storage before confirming the application sends requests to the correct endpoint.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Connection refused | Jaeger is not running, receiver is not bound, or port is not published | Check container/pod, logs, Service, and ports 4317/4318 |
| UnknownHostException | Wrong DNS hostname or Java is in a different network namespace | Check DNS resolution from inside the Java container/pod |
| gRPC UNAVAILABLE | Connection, TLS, proxy, or HTTP/2 issue | Check gRPC receiver, TLS, ingress, and HTTP/2 support |
| HTTP 404 | Wrong path or sending to an endpoint that is not the OTLP receiver | Use `/v1/traces` for OTLP/HTTP traces |
| HTTP 400 | Malformed OTLP payload or endpoint does not accept the sent data type | Use the official OpenTelemetry exporter and inspect the receiver |
| TLS handshake failure | Untrusted CA, SAN mismatch, or incompatible TLS mode | Check certificate chain, hostname, trust store, and receiver config |
| Connection succeeds but UI shows no traces | Issue with sampling, processor, exporter, storage, or query | Check SDK sampling, collector logs/metrics, and storage/query config |
| Trace split into multiple parts | Context propagation not working across services | Check header inject/extract and downstream instrumentation |
| Only some spans lost on shutdown | Batch not flushed or JVM stopped abruptly | Close tracer provider cleanly in lifecycle and check shutdown timeout |

### Recommended Verification Workflow

1. **Confirm Java creates spans.** Verify the agent is loaded or SDK is initialized, `service.name` is correct, and the sampler allows traces.
2. **Verify exporter configuration.** Check `OTEL_EXPORTER_OTLP_PROTOCOL`, shared endpoint, and trace-specific endpoint. Verify the path if using HTTP.
3. **Check network location.** Test DNS resolution and connectivity from the exact host/container/pod running Java.
4. **Check Jaeger receiver.** Confirm OTLP/gRPC or OTLP/HTTP is enabled, ports are listening, and Service publishes the right targetPort.
5. **Read export errors.** Check JVM/agent logs, gRPC errors, or HTTP responses; distinguish connection errors from payload rejection.
6. **Check the pipeline.** Observe receiver accepted/refused spans, processor dropped spans, and exporter send failures if metrics are enabled.
7. **Check storage and query.** Confirm the exporter writes to the same backend Query reads from, and search by the appropriate service and time range.
8. **Send a new test request.** Record the timestamp and Trace ID to correlate after each change.

Do not use successfully opening `http://localhost:16686` as proof that the OTLP receiver works. The UI and ingestion are two independent endpoints. Likewise, an open TCP port does not prove gRPC or HTTP payloads conform to the protocol.

## 10. Configuration Examples for Three Environments

### Local Development

Java running directly on the host, Jaeger also running locally:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
```

This configuration is easy to test over HTTP and uses the shared endpoint; the exporter automatically appends `/v1/traces`.

### Docker Compose

If the Java service and Jaeger are in the same Compose network, use the service name:

```yaml
services:
  checkout:
    image: example/checkout:dev
    environment:
      OTEL_SERVICE_NAME: checkout
      OTEL_TRACES_EXPORTER: otlp
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
      OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4317
    depends_on:
      - jaeger

  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    ports:
      - "16686:16686"
      - "4317:4317"
      - "4318:4318"
```

In Compose, the `jaeger` service name resolves via internal DNS. `depends_on` controls basic container startup ordering, but does not replace health checks or retry mechanisms if Jaeger is not yet ready for requests.

### Kubernetes

If the Jaeger Service is in the `observability` namespace, Java can use:

```yaml
env:
  - name: OTEL_SERVICE_NAME
    value: checkout
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: http://jaeger.observability.svc.cluster.local:4318
```

The shared endpoint will have `/v1/traces` appended by the exporter. If configuring `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` instead, declare the full URL with the `/v1/traces` path.

In production, do not hard-code per-environment endpoints, certificates, or credentials into the image. Use deployment configurations, Secrets, and service DNS; ensure NetworkPolicy allows Java pods to send to the Jaeger collector.

## 11. Pre-Release Checklist

- [ ] Jaeger v2 OTLP receiver is enabled for the chosen protocol.
- [ ] Java agent or SDK uses the OTLP exporter.
- [ ] `service.name` is stable and recognizable.
- [ ] Protocol matches receiver port: gRPC 4317 or HTTP 4318.
- [ ] OTLP/HTTP uses the proper `/v1/traces` path.
- [ ] Shared endpoint and trace-specific endpoint are not confused.
- [ ] Hostname matches the network namespace of the Java process.
- [ ] Docker/Kubernetes Service publishes the right port and selector.
- [ ] Proxy/Ingress supports gRPC and HTTP/2 if OTLP/gRPC is chosen.
- [ ] TLS, CA, SAN, and mTLS are properly configured if the connection is secured.
- [ ] Sampling allows test traces to be exported.
- [ ] Context propagation works across service boundaries.
- [ ] SDK flushes spans on application shutdown.
- [ ] A test request has been sent and the trace confirmed in Jaeger UI.
- [ ] Exporter/receiver logs and metrics are monitored after deployment.

## Conclusion

Both the Java agent and OpenTelemetry Java SDK can send traces to Jaeger v2 via OTLP/gRPC or OTLP/HTTP Protobuf. Choosing the right protocol, port, endpoint, and hostname for your runtime environment is essential for data to reach the receiver. For HTTP, distinguish between the shared endpoint that automatically appends `/v1/traces` and the trace-specific endpoint that must contain the full path. After configuring, verify the receiver, sampling, context propagation, TLS, and trace searchability in Query/UI.

## References

- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Java — Getting Started](https://opentelemetry.io/docs/languages/java/getting-started/)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Java — OTLP Exporter](https://opentelemetry.io/docs/languages/java/exporters/)
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Environment Variable Specification](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/)
