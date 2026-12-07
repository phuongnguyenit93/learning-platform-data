# OTLP/gRPC and OTLP/HTTP with Protobuf

OpenTelemetry Protocol (OTLP) is the standard protocol for sending traces, metrics, and logs from an SDK or agent to an OpenTelemetry Collector or an OTLP-capable backend. OTLP has two common transport methods: **OTLP/gRPC** and **OTLP/HTTP with protobuf**. Both use the OpenTelemetry data model and protobuf schema, but they differ in transport, request routing, endpoints, and network infrastructure requirements.

For Java/Spring Boot applications, choosing the right protocol ensures the exporter connects to the right receiver, proxy, and network port. You must distinguish a gRPC endpoint from an HTTP endpoint: gRPC invokes an RPC method on an OTLP service, whereas HTTP sends a POST request to a separate path for each signal such as traces, metrics, or logs.

## 1. What is OTLP?

OTLP defines how telemetry data is encoded and transmitted from the source to the receiving system. It supports three signals:

- **Traces:** spans and parent-child relationships.
- **Metrics:** metric descriptors, data points, temporality, and attributes.
- **Logs:** LogRecords, severity, body, attributes, and trace context.

OTLP defines both the data schema and the transport protocols. When using protobuf, data fields are serialized according to Protocol Buffers before being transmitted over gRPC or HTTP.

Common flow:

~~~mermaid
flowchart LR
    A[Java application / Java Agent] --> B[OTLP exporter]
    B --> C{OTLP transport}
    C -->|gRPC| D[Collector gRPC receiver]
    C -->|HTTP protobuf| E[Collector HTTP receiver]
    D --> F[Collector pipelines]
    E --> F
    F --> G[Telemetry backend]
~~~

The exporter is the sending component. The Collector's receiver is the ingesting component. Protocol, endpoint, and TLS configuration on both sides must be compatible.

## 2. Two ways to transmit the same data model

OTLP/gRPC and OTLP/HTTP with protobuf are not two different telemetry formats. Both transmit the same OTLP structures for traces, metrics, and logs.

| Criterion | OTLP/gRPC | OTLP/HTTP with protobuf |
| --- | --- | --- |
| Transport | gRPC over HTTP/2 | HTTP POST |
| Payload | Protobuf in gRPC message framing | Protobuf binary |
| Content type | Typically `application/grpc` | `application/x-protobuf` |
| Routing | gRPC service and method | HTTP path per signal |
| Common default endpoint | Port 4317 | Port 4318 |
| Intermediate infrastructure | Requires HTTP/2 and gRPC support | Typically more compatible with HTTP proxies |
| Status codes | gRPC status and response message | HTTP status and OTLP response body |
| Network integration | Fits environments with established gRPC support | Useful when infrastructure favors HTTP |

Ports 4317 and 4318 are default OTLP ports by common deployment convention. The Collector can be configured on different ports; the exporter must point to the exact address the receiver is listening on.

## 3. How does OTLP/gRPC work?

OTLP/gRPC invokes the RPC services defined in the OTLP protobuf schema. For example, trace export uses the `Export` RPC of `TraceService`; metrics and logs have corresponding services.

gRPC uses HTTP/2 with its own framing and status mechanisms. The payload is a protobuf message, not a plain HTTP POST to `/v1/traces`.

Each signal is sent through the `Export` RPC of its corresponding service:

| Signal | gRPC service/method |
| --- | --- |
| Traces | `opentelemetry.proto.collector.trace.v1.TraceService/Export` |
| Metrics | `opentelemetry.proto.collector.metrics.v1.MetricsService/Export` |
| Logs | `opentelemetry.proto.collector.logs.v1.LogsService/Export` |

This is the method path used by the gRPC client over an HTTP/2 connection. The application only configures the receiver address; the exporter automatically calls the appropriate method for each signal.

Key characteristics:

- Connects to the gRPC receiver address, typically host and port 4317.
- Protocol requires HTTP/2.
- TLS can be used for encryption and server/client authentication.
- Intermediate proxies or load balancers must support gRPC/HTTP2 properly.
- Errors are represented via gRPC statuses and OTLP responses.
- Responses may contain `partial_success` indicating a portion of data was rejected.

Do not append `/v1/traces` to a gRPC endpoint the way HTTP endpoints are configured. The gRPC client calls the corresponding RPC method; the method path is determined by the service definition.

## 4. How does OTLP/HTTP with protobuf work?

OTLP/HTTP uses HTTP POST with protobuf binary in the request body. Each signal has its own endpoint path:

| Signal | HTTP path |
| --- | --- |
| Traces | `/v1/traces` |
| Metrics | `/v1/metrics` |
| Logs | `/v1/logs` |

Example trace request:

~~~http
POST /v1/traces HTTP/1.1
Host: otel-collector:4318
Content-Type: application/x-protobuf
Content-Length: ...

<protobuf binary payload>
~~~

The exporter sends protobuf binary; the Collector decodes the payload into an OTLP request. The HTTP response returns a status code and may contain a protobuf OTLP response, including partial success details.

OTLP/HTTP with protobuf does not mean sending JSON over a REST API. When the configured protocol is `http/protobuf`, the payload is protobuf binary. Verify the exact protocol instead of seeing an HTTP URL and assuming the body is JSON.

## 5. Endpoints and paths per signal

With HTTP, the endpoint must point to the right path for the signal. When using a shared endpoint, an autoconfigured exporter can automatically append the corresponding path; when using a per-signal endpoint, the value must contain the full URL according to configuration rules.

Example per-signal endpoint for traces:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
~~~

Metrics and logs have corresponding endpoints:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://otel-collector:4318/v1/metrics
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://otel-collector:4318/v1/logs
~~~

With a shared endpoint:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

In Java autoconfigure/Java Agent OTLP/HTTP configuration, the shared endpoint is a base URL; the exporter appends the per-signal path. By contrast, a signal-specific endpoint like `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is used as a complete URL, so it needs `/v1/traces`. Exact behavior should be verified against the deployed SDK/exporter version.

With gRPC, the endpoint is normally just the receiver address:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Do not append `/v1/traces` to a gRPC address. That is an HTTP path, not a gRPC endpoint.

## 6. Configuring the Collector to accept both gRPC and HTTP

The OpenTelemetry Collector can enable both protocols on the same OTLP receiver. Example configuration:

~~~yaml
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
    limit_mib: 1024
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

This illustrative configuration enables both receiver protocols and all three signal pipelines. The `debug` exporter is useful during testing; production normally replaces it with an exporter targeting a backend or downstream gateway.

When the Collector runs in a container, binding `0.0.0.0` allows receiving connections over the container's network interfaces. Exposure should be restricted using network policies, firewalls, or appropriate service bindings; do not expose an OTLP receiver to the public Internet without authentication and network protection.

## 7. Using the OTLP/gRPC exporter in the Java SDK

OpenTelemetry Java provides an OTLP gRPC exporter. The standard dependency is the OTLP exporter artifact, with versions managed via the OpenTelemetry BOM.

Example trace exporter configuration:

~~~java
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(exporter).build()
        )
        .build();
~~~

The exporter sends spans over gRPC. `BatchSpanProcessor` groups ended spans into batches before exporting, avoiding a separate export request for every single span.

This snippet shows part of the trace provider setup; a complete application needs to attach the provider to `OpenTelemetrySdk`, configure `Resource`, sampler, propagators, and manage shutdown. If the Java Agent or a Spring Boot starter already owns the SDK, do not create an independent second provider just to change the exporter.

## 8. Using the OTLP/HTTP exporter in the Java SDK

The OTLP HTTP exporter sends protobuf binary via HTTP POST. Example:

~~~java
import io.opentelemetry.exporter.otlp.trace.OtlpHttpSpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

OtlpHttpSpanExporter exporter =
    OtlpHttpSpanExporter.builder()
        .setEndpoint("http://otel-collector:4318/v1/traces")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(exporter).build()
        )
        .build();
~~~

In this programmatic example, the HTTP endpoint is the full URL of the trace export path. Do not pass only a base URL if the builder requires a signal-specific endpoint. Read the Javadoc of your exporter version to confirm endpoint behavior before putting it into shared configuration.

With HTTP exporters, the paths for metrics and logs also differ. Use the corresponding exporter for each signal when configuring the SDK manually.

## 9. Configuring the Java Agent via environment variables

When using the OpenTelemetry Java Agent, you can select the protocol and endpoint without modifying source code.

gRPC configuration:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

HTTP/protobuf configuration:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

Per-signal endpoint configuration for traces:

~~~bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://otel-collector:4318/v1/traces
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
~~~

Separate exporters can be configured for metrics and logs if the application enables those pipelines. Do not assume that configuring only the traces exporter automatically enables all three signals.

Example running Spring Boot:

~~~bash
java   -javaagent:/opt/otel/opentelemetry-javaagent.jar   -Dotel.service.name=order-service   -Dotel.exporter.otlp.protocol=http/protobuf   -Dotel.exporter.otlp.endpoint=http://otel-collector:4318   -Dotel.traces.exporter=otlp   -jar application.jar
~~~

Environment variables can be used instead of system properties. In Docker/Kubernetes, configuration must be passed into the right container and JVM process. Pin the agent version to avoid unexpected exporter behavior changes during rollouts.

## 10. Maven dependencies and version management

When configuring the SDK manually, the application needs the appropriate SDK and exporter dependencies. Example OTLP exporter dependency:

~~~xml
<dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
~~~

Manage versions with the OpenTelemetry BOM so the API, SDK, and exporters remain compatible:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.opentelemetry</groupId>
            <artifactId>opentelemetry-bom</artifactId>
            <version>1.x.y</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The value `1.x.y` is only a placeholder; choose a released version tested with your application's JDK, agent, or starter. Do not copy placeholders into build files. If the Java Agent already supplies the SDK/exporter runtime, programmatic dependencies may be unnecessary unless the application explicitly configures the SDK itself.

## 11. Headers, authentication, and metadata

OTLP may require headers for authentication or routing through a gateway. The Java exporter allows header configuration; autoconfigure can read headers environment variables following exporter conventions.

Illustrative example:

~~~bash
OTEL_EXPORTER_OTLP_HEADERS=api-key=REPLACE_WITH_SECRET
~~~

Never commit API keys or tokens to a repository. Use a secret manager or Kubernetes Secret and restrict read permissions. With HTTP, headers are sent as HTTP request headers; with gRPC, the corresponding information is transmitted as metadata.

If a gateway requires multiple headers, confirm how the key-value list must be encoded for your exporter version. Avoid values containing commas or special characters without encoding them according to configuration rules.

## 12. Compression and timeouts

Telemetry payloads can become large when an application emits many spans, metric data points, or log records. OTLP exporters can support gzip compression to reduce bandwidth, trading CPU for compression/decompression.

Example configuration:

~~~bash
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Timeout is specified in milliseconds in standard environment configuration. Check the units and limits of your SDK/exporter version.

Do not set the timeout too short, causing export batches to fail frequently whenever the Collector is busy. Nor should it be set too long if the application must shut down quickly. Balance timeout, batch size, export interval, retries, and process shutdown time.

## 13. TLS and transport security

In production environments, OTLP should be sent over a trusted network or a TLS connection. With HTTPS/gRPC TLS, the exporter needs to trust the Collector/gateway CA. If using mutual TLS, configure the client certificate and private key according to exporter capabilities.

Principles:

- Use HTTPS or gRPC TLS when telemetry traverses untrusted networks.
- Verify hostnames and certificate chains.
- Manage CA/client certificates via protected secrets or volumes.
- Never disable certificate verification in production.
- Never pass credentials in URL query strings.
- Restrict the receiver via firewalls, network policies, or private networks.
- Use an authentication extension or gateway if the Collector must authenticate clients.

HTTP/protobuf is not inherently more secure than gRPC, and gRPC is not inherently more secure than HTTP. Security depends on TLS, authentication, network exposure, and secret management.

## 14. Proxies and load balancers

OTLP/HTTP usually traverses HTTP reverse proxies more easily because it uses POST and standard paths. Proxies can route `/v1/traces`, `/v1/metrics`, and `/v1/logs` to the corresponding backend or Collector.

OTLP/gRPC requires proxies that support HTTP/2 and gRPC end-to-end or can properly terminate/forward gRPC. If a proxy only supports HTTP/1.1, gRPC can fail even when the TCP port is open.

When using a load balancer, verify:

- Protocol negotiation and HTTP/2 support.
- Idle connection and request timeouts.
- Request/body size limits.
- TLS termination and certificate chains.
- Receiver health checks.
- Retry behavior and duplicate delivery handling.
- Correct path routing for HTTP or RPC method routing for gRPC.

An open port does not prove the protocol works. Test actual export requests and Collector responses.

## 15. Partial success and export errors

An OTLP receiver may accept part of the data and reject the remainder. The response may report `partial_success` along with the count of rejected spans/data points/log records and an explanatory message.

Therefore, HTTP 200 or gRPC OK does not necessarily mean every record was persisted. Check exporter and Collector logs when responses contain partial success.

Common errors:

- Wrong port or wrong path on endpoint.
- Using an HTTP exporter when the Collector only exposes a gRPC receiver.
- Using gRPC when a proxy does not support HTTP/2.
- TLS trust or hostname mismatch.
- Missing or invalid authentication headers.
- Payload exceeding proxy/receiver limits.
- Overloaded Collector or memory limiter rejecting data.
- Exporter timeout or full queue.
- Partial success causing a subset of records to be dropped.

Do not treat every export error as an instrumentation bug. Spans may be created properly yet fail to reach the backend due to transport, endpoint, TLS, or receiver issues.

## 16. Choosing gRPC or HTTP/protobuf?

| Context | Commonly suitable choice |
| --- | --- |
| Infrastructure already has stable HTTP/2 and gRPC support | OTLP/gRPC |
| Environment uses standard HTTP reverse proxies | OTLP/HTTP protobuf |
| Gateway routes by URL path | OTLP/HTTP protobuf |
| Service mesh fully supports gRPC | OTLP/gRPC can be a good fit |
| Restricted networks or proxies supporting HTTP/1.1 only | OTLP/HTTP protobuf |
| Systems with specific transport compatibility requirements | Choose based on receiver and gateway support |

No protocol is universally best for every environment. Choose based on the capabilities of your Collector, gateway, proxy, service mesh, TLS policies, and operational model. Keep the protocol consistent within each deployment to reduce confusion during debugging.

## 17. End-to-end testing

You can verify an exporter with a test trace:

1. Start the Collector with the receiver matching the protocol.
2. Confirm the receiver is listening on the expected port.
3. Configure the Java Agent or SDK to point to the endpoint.
4. Send a request generating a span with an easily recognizable name.
5. Check Collector logs confirming telemetry was received.
6. Confirm the trace reaches the backend.
7. Check partial success, exporter timeouts, and TLS/authentication.
8. Test restarting the Collector to verify how the application handles transient errors as configured.
9. Verify application shutdown flushes telemetry within the allotted time.

With HTTP/protobuf, verify per-signal paths. With gRPC, confirm the client reaches the gRPC receiver and proxies support HTTP/2. Never rely on a simple TCP check to conclude OTLP export is working.

## 18. Troubleshooting table

| Symptom | Possible cause | Check |
| --- | --- | --- |
| HTTP 404 | Missing or wrong `/v1/traces`, `/v1/metrics`, `/v1/logs` | Check full endpoint and path routing |
| HTTP 415 | Content type or payload does not match protocol | Confirm exporter uses `http/protobuf` and receiver is OTLP HTTP |
| Connection refused | Wrong host/port or receiver not bound | Check receiver configuration and network |
| gRPC unavailable | Receiver/proxy does not support gRPC or HTTP/2 | Check gRPC service, TLS/ALPN, and proxy |
| TLS handshake failed | Invalid CA, hostname, or client certificate | Check trust chain and mTLS |
| Unauthorized/Forbidden | Invalid header or credential | Check authentication config and secrets |
| Metrics/logs missing | Only traces exporter enabled or pipeline unconfigured | Check exporter/receiver/pipeline per signal |
| Some spans missing | Partial success or receiver limits | Check responses and Collector logs |
| Slow export | Timeouts, queues, or overloaded Collector | Monitor batch processor, queues, and memory |
| HTTP works but gRPC fails | Proxy only supports HTTP/1.1 | Enable HTTP/2/gRPC or switch to `http/protobuf` |

## 19. Deployment checklist

- [ ] Determine whether the exporter uses OTLP/gRPC or OTLP/HTTP protobuf.
- [ ] Confirm the Collector enables the matching receiver and port.
- [ ] For gRPC, use `host:port` endpoint and ensure HTTP/2 support.
- [ ] For HTTP, use POST paths matching each signal.
- [ ] Distinguish shared endpoints from per-signal endpoints.
- [ ] Align protocol configuration between exporter and receiver.
- [ ] Use protobuf binary for `http/protobuf`.
- [ ] Manage TLS, authentication, and headers securely.
- [ ] Configure timeout and compression according to load.
- [ ] Check proxy/body limits/idle timeouts.
- [ ] Monitor partial success, exporter queues, and Collector errors.
- [ ] Confirm traces, metrics, and logs are individually enabled as needed.
- [ ] Verify data arrives at the backend after an actual request.
- [ ] Pin tested versions of the Java Agent, SDK, and exporters.

OTLP/gRPC and OTLP/HTTP protobuf transmit the same telemetry model but have different transport and endpoint rules. gRPC uses HTTP/2 and RPC service methods; HTTP/protobuf uses POST to dedicated paths for traces, metrics, and logs. When protocol, endpoints, TLS, and receivers are configured properly, Java/Spring Boot applications can export telemetry reliably through the Collector and clearly separate data generation bugs from transport issues.
