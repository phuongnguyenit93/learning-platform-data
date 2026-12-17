# OTLP Ingestion Ports, UI Ports, and Management Ports

## Goals and Context

When running Jaeger v2 locally, applications need to know which endpoint to send traces to, operators need to know where to open the UI, and monitoring tools need to know which health and metrics endpoints to scrape. These ports serve different purposes. If you configure the wrong protocol, confuse the UI port with the ingest port, or publish a port to the host while the container process is not listening on it, Jaeger may run without receiving traces or serving the UI.

Jaeger v2 uses the OpenTelemetry Collector framework. Endpoints are typically grouped into data ingestion, trace querying, remote sampling, and process management/observability. Default ports can be changed via configuration; therefore, always verify the actual image, YAML file, and port mapping before concluding a port is active.

This lesson focuses on local setup with Docker, choosing the right endpoints for the OpenTelemetry SDK, inspecting ports on Windows, and diagnosing issues when receivers, the UI, or management endpoints are unreachable.

## Distinguishing the Four Port Groups

| Group | Purpose | Components Involved |
|---|---|---|
| Ingest/write | Receive traces from applications | OTLP receiver or compatibility receivers such as Zipkin/legacy Jaeger |
| Query/UI/read | Search and view stored traces | Jaeger query service, Jaeger UI, and Query API clients |
| Sampling | Deliver centralized sampling policies to SDKs | Remote sampling extension when configured |
| Management/observability | Health checks, internal metrics, and process info | Health check extension, Collector telemetry, and expvar |

An open port at the TCP layer only indicates that a process is listening. It does not prove the endpoint uses the expected protocol, the receiver is enabled in the pipeline, spans are being stored, or the UI is reading the right storage. You must verify the appropriate layer of the data flow.

## Trace Ingestion Ports via OTLP

For applications using the OpenTelemetry SDK, OTLP is the preferred default. Jaeger v2 accepts traces over two common protocols:

| Default Port | Protocol | Endpoint | Payload |
|---:|---|---|---|
| `4317` | gRPC | `ExportTraceServiceRequest` | OTLP Protobuf |
| `4318` | HTTP | `/v1/traces` | OTLP Protobuf or OTLP JSON |

Both ports share the goal of receiving traces, but differ in how clients connect. SDKs using OTLP/gRPC connect to host and port `4317`. SDKs using OTLP/HTTP send HTTP POST requests to `/v1/traces` on port `4318`. Do not send plain HTTP requests to the gRPC port and do not omit `/v1/traces` when calling OTLP/HTTP manually.

Example endpoints on the host machine:

```text
OTLP/gRPC: http://127.0.0.1:4317
OTLP/HTTP: http://127.0.0.1:4318/v1/traces
```

In SDK configuration, you can set the trace-specific OTLP endpoint to avoid confusion with the multi-signal base endpoint:

```powershell
$env:OTEL_SERVICE_NAME = "checkout-local"
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://127.0.0.1:4318/v1/traces"
$env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = "http/protobuf"
```

Environment variable names and endpoint interpretation follow the OpenTelemetry SDK for your language. When using the shared `OTEL_EXPORTER_OTLP_ENDPOINT`, the SDK normally constructs the signal-specific path; when using the trace-specific endpoint variable, provide the full trace URL according to SDK rules.

Jaeger v2 stores tracing data only. Running on the Collector framework does not mean Jaeger's OTLP receiver will store metrics or logs like a general-purpose metrics/logs backend. Send each signal to its proper destination system.

### Other Ingest Ports You May Encounter

A Jaeger configuration may enable compatibility receivers to ingest data from legacy systems or Zipkin. For instance, Zipkin HTTP commonly uses `9411`; legacy Jaeger protocols may use `14250` for gRPC or `14268` for HTTP, along with Thrift UDP ports in matching configurations. These are compatibility options; new applications using OpenTelemetry should prefer OTLP `4317`/`4318`.

Do not expose all legacy ports just to test connectivity. Only publish endpoints for receivers that are actually enabled in the configuration and needed by applications.

## Jaeger UI and Query API Ports

| Default Port | Protocol | Purpose |
|---:|---|---|
| `16686` | HTTP | Jaeger UI and HTTP Query API |
| `16685` | gRPC | Query API for clients querying traces via gRPC |

After starting Jaeger all-in-one, open `http://localhost:16686` or `http://127.0.0.1:16686` to access the Jaeger UI. The UI calls the query service to search and load traces. Port `16686` is not for sending spans from applications.

For automated integrations, the stable gRPC query API is served on `16685` via `jaeger.api_v3.QueryService`; the HTTP Query API v3 is served on port `16686` under `/api/v3/*`. The UI also uses internal HTTP endpoints `/api/*`; those internal endpoints can change and should not be treated as a stable integration contract.

Example checking the UI and HTTP listener with PowerShell:

```powershell
$ui = Invoke-WebRequest -Uri "http://127.0.0.1:16686/" -UseBasicParsing
$ui.StatusCode
```

A successful HTTP status indicates the UI listener responds. To verify query data, send at least one test trace and search for that service in the UI.

## Management and Process Observability Ports in Jaeger v2

In Jaeger v2, you should not assume a single port serves as an "admin port" for every function. Management and observability endpoints are separated by purpose. Common default ports in Jaeger v2 deployment docs include:

| Default Port | Protocol and Path | Purpose | Notes |
|---:|---|---|---|
| `8888` | HTTP `/metrics` | Internal Collector/Jaeger metrics for Prometheus scraping | Tracks accepted, refused, successfully exported, and failed spans. |
| `8889` | HTTP `/metrics` | Ingester metrics | Needed only when running the ingester role with this endpoint. |
| `13133` | HTTP `/status` | Health check via `healthcheckv2` extension | Requires the health check extension to be configured and enabled. |
| `27777` | HTTP `/` | Expvar, standard Go process diagnostics | Used for diagnostics; not the Jaeger UI. |

Port `8888` is useful when distinguishing whether the receiver is accepting spans and whether the exporter is writing them successfully. Commonly monitored Collector metrics include:

- `otelcol_receiver_accepted_spans`: number of spans accepted by the receiver.
- `otelcol_receiver_refused_spans`: number of spans refused by the receiver.
- `otelcol_exporter_sent_spans`: number of spans successfully sent by the exporter.
- `otelcol_exporter_send_failed_spans`: number of spans that failed to export.

If the receiver accepts many spans while the exporter sends significantly fewer, check processors, queues, exporters, and storage. These counters are cumulative; track increases over time and inspect component labels rather than comparing a single point-in-time number.

`13133/status` lets probes check process health via the health check extension. A healthy response does not guarantee all storage writes succeed; also monitor exporters and the storage backend. Likewise, a responding metrics endpoint only confirms the metrics endpoint works, not that applications are sending traces.

These management/observability ports usually only need access from internal networks or monitoring systems. When running locally, publish them only to loopback if host access is required. Never expose metrics, expvar, or health endpoints to the public Internet.

## Sampling Ports and Additional Endpoints

Remote sampling allows SDKs to fetch centralized sampling policies from Jaeger. Common default endpoints are:

| Port | Protocol | Purpose |
|---:|---|---|
| `5778` | HTTP `/sampling` | Remote sampling via HTTP |
| `5779` | gRPC | Remote sampling via `SamplingManager` |

Publish these ports only when the Jaeger config includes the remote sampling extension and SDKs rely on remote policies. If applications use static SDK samplers, you do not need to open remote sampling ports.

Some deployments may enable additional Zipkin or legacy Jaeger receivers. Full port tables and API details are documented in the APIs reference of your Jaeger version. Default ports can be overridden by configuration, so check your exact version instead of copying port lists from Jaeger v1 guides.

## Running Jaeger v2 Locally with Docker

The example below runs Jaeger all-in-one version `2.23.0`, publishing OTLP, UI, remote sampling, Zipkin, and several management/observability endpoints to host loopback. All-in-one combines collector and query roles in one process and uses temporary in-memory storage. Trace data is lost when the container stops or restarts.

```powershell
docker run --rm --name jaeger `
  -p 127.0.0.1:16686:16686 `
  -p 127.0.0.1:16685:16685 `
  -p 127.0.0.1:4317:4317 `
  -p 127.0.0.1:4318:4318 `
  -p 127.0.0.1:5778:5778 `
  -p 127.0.0.1:5779:5779 `
  -p 127.0.0.1:9411:9411 `
  -p 127.0.0.1:8888:8888 `
  -p 127.0.0.1:13133:13133 `
  -p 127.0.0.1:27777:27777 `
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Not every application needs all of those ports. You can trim the command when only OTLP and the UI are needed:

```powershell
docker run --rm --name jaeger `
  -p 127.0.0.1:16686:16686 `
  -p 127.0.0.1:4317:4317 `
  -p 127.0.0.1:4318:4318 `
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Once the container is running:

- Open `http://127.0.0.1:16686` to access the UI.
- Configure applications to send OTLP/gRPC to `127.0.0.1:4317` or OTLP/HTTP to `http://127.0.0.1:4318/v1/traces`.
- If metrics are published, check `http://127.0.0.1:8888/metrics`.
- If health check is enabled and published, check `http://127.0.0.1:13133/status`.

### Host Port vs. Container Port

In Docker syntax `-p host_port:container_port`, the left side is the host port; the right side is the port inside the container. For example:

```powershell
-p 127.0.0.1:14317:4317
```

The container still listens for gRPC on `4317`, but an application running directly on the host must connect to `127.0.0.1:14317`. Port mapping does not alter the endpoint inside Jaeger itself.

If a receiver inside the container binds only to `127.0.0.1` inside the container, Docker port forwarding from the host may not reach that listener. When configuring receivers manually for a container, you usually need to bind `0.0.0.0` inside the container's network namespace, then use Docker port publishing to restrict the host address. Example receiver config:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

Do not confuse `0.0.0.0` inside the container with exposing ports publicly to the Internet. The internal bind address and the host publish address are two separate configuration layers.

## Checking Ports on Windows

Open a different PowerShell window from the one running Docker. You can check TCP listeners with `Test-NetConnection`:

```powershell
$ports = 4317, 4318, 16685, 16686, 8888, 13133
foreach ($port in $ports) {
  $result = Test-NetConnection -ComputerName 127.0.0.1 -Port $port -WarningAction SilentlyContinue
  [pscustomobject]@{
    Port = $port
    TcpSucceeded = $result.TcpTestSucceeded
  }
}
```

`TcpSucceeded = True` confirms a successful TCP connection to the host port. If `False`, check the container, port mapping, listener, and port conflicts. A TCP check does not validate OTLP payloads or confirm API behavior.

Test HTTP endpoints:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:16686/" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:8888/metrics" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:13133/status" -UseBasicParsing
```

The metrics and health check endpoints only respond if their corresponding components are enabled and ports are published to the host. When using a custom configuration, check `service.extensions`, extension endpoints, and port mappings.

Inspect port mappings and container logs:

```powershell
docker port jaeger
docker logs --tail 100 jaeger
docker ps --filter "name=jaeger"
```

`docker port` shows host/container port mappings. Logs reveal port bind errors, component configuration errors, receiver issues, or storage problems. If the container exits immediately on startup, read logs before testing endpoints.

## Sending a Test Trace over OTLP/HTTP

Once port `4318` is open, send a minimal span in OTLP JSON to verify both the receiver and storage path. PowerShell example:

```powershell
$start = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() * 1000000
$end = $start + 15000000

$payload = @{
  resourceSpans = @(
    @{
      resource = @{
        attributes = @(
          @{ key = "service.name"; value = @{ stringValue = "local-port-smoke-test" } }
        )
      }
      scopeSpans = @(
        @{
          scope = @{ name = "local-smoke-test" }
          spans = @(
            @{
              traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
              spanId = "00f067aa0ba902b7"
              name = "verify-otlp-http-port"
              kind = 1
              startTimeUnixNano = "$start"
              endTimeUnixNano = "$end"
            }
          )
        }
      )
    }
  )
}

$body = $payload | ConvertTo-Json -Depth 20
Invoke-RestMethod `
  -Uri "http://127.0.0.1:4318/v1/traces" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

After the request is accepted, open the Jaeger UI, select the `local-port-smoke-test` service, and search within the current time range. If the receiver returns success yet no trace appears, check the pipeline/exporter, storage, and search time window. A successful HTTP response from the receiver alone is not proof that the span was durably saved.

## What Hostname Should Containerized Applications Use?

`localhost` always refers to the current machine or network namespace. If an application runs directly on the Windows host, `127.0.0.1` is appropriate when Docker publishes ports to loopback. If an application runs in another container on the same Docker network, `localhost` points to the application container itself, not Jaeger.

In Docker Compose, two services on the same network typically reach each other by service name. For example, if the Jaeger service is named `jaeger`, applications can use:

```text
OTLP/HTTP: http://jaeger:4318/v1/traces
OTLP/gRPC: jaeger:4317
```

Container-to-container communication uses container ports; host port mappings are only needed when accessing from outside the Docker network. If applications run in Kubernetes, use the cluster Service DNS and confirm the Service `targetPort` points to the right receiver port.

## Securing UI and Management Ports

Ingest ports receive data from applications; query ports read traces; metrics, expvar, and health ports expose operational telemetry. Each group has a different access sensitivity. Traces can contain URLs, operations, business metadata, and sensitive attributes, so the Query API/UI should be protected like internal operational data.

When running locally:

- Publish required ports on `127.0.0.1` instead of `0.0.0.0` if only accessed from the development machine.
- Do not publish metrics, expvar, or health ports to public networks.
- Do not expose the Jaeger UI publicly without authentication and network controls.
- Do not put credentials or sensitive payloads into span attributes.
- Only open remote sampling when SDKs need centralized sampling policies.

When deploying to shared or production environments, configure TLS/mTLS, authentication/authorization, and appropriate network policies for ingest, query, and management. Changing port numbers does not replace authentication or access control.

## Diagnosing Common Port Errors

| Symptom | Possible Cause | Check and Resolution |
|---|---|---|
| `Connection refused` to `4317`/`4318` | Container stopped, receiver disabled, wrong bind address, or port not published | Check `docker ps`, logs, receiver config, and `docker port`. |
| TCP connects but export fails | Wrong protocol, endpoint, TLS, or payload | Verify gRPC uses `4317`, HTTP uses `4318/v1/traces`, and check SDK exporter logs. |
| HTTP `404` on port `4318` | Wrong path or receiver does not serve expected path | Use `/v1/traces` for OTLP/HTTP traces. |
| HTTP `415` or decode error | Content-Type or payload format mismatch | Use `application/x-protobuf` for Protobuf or `application/json` for OTLP JSON; check SDK protocol. |
| UI unreachable at `16686` | Query extension/service not running or host port unpublished | Check port mapping, query config, and logs. |
| UI loads but shows no traces | SDK not sending, sampling dropped, processor filtered, exporter failed, or storage/query mismatch | Send a test trace, inspect `accepted_spans`, `sent_spans` metrics, and component logs. |
| `8888/metrics` unreachable | Metrics port not published or telemetry endpoint port changed | Check internal telemetry config and Docker port mapping. |
| `13133/status` unreachable | Health check extension disabled or port/path differs | Check extensions, `service.extensions`, and `/status` endpoint. |
| Port already in use | Another process is listening on the host port | Use `Get-NetTCPConnection -LocalPort <port>` or choose another host port in `-p host:container`. |
| Containerized app cannot reach `localhost` | `localhost` resolves to the app container | Use Jaeger's hostname/service name on the Docker network. |

When a port is occupied, you can change the host port without changing the container port. For example, publishing `14318:4318` means host apps send to `http://127.0.0.1:14318/v1/traces`, while containers on the same network still use `jaeger:4318`.

## Local Environment Verification Checklist

- [ ] Jaeger container is running and logs show no startup errors.
- [ ] OTLP receiver is enabled and listening on the right protocol.
- [ ] Host port mappings match container ports.
- [ ] Applications use the right endpoint, protocol, and `/v1/traces` path for HTTP.
- [ ] Jaeger UI opens on the configured HTTP query port, default `16686`.
- [ ] Query API gRPC `16685` is published only if clients need it.
- [ ] Health and metrics endpoints are enabled, published, and verified if needed.
- [ ] Test trace appears in the UI under the expected `service.name`.
- [ ] Management ports are reachable only from trusted networks.
- [ ] Understand that all-in-one in-memory storage is temporary and not for production retention.

## Key Takeaways

In Jaeger v2, `4317` is the OTLP/gRPC port and `4318` is the OTLP/HTTP port; `16686` serves the UI and HTTP query, while `16685` serves the gRPC Query API. Management and observability endpoints are separated, typically `8888` for metrics, `13133/status` for health checks, and `27777` for expvar; `8889` is for ingester metrics. Remote sampling uses `5778` or `5779` when configured.

Always check protocols, paths, port mappings, and enabled components. An open TCP port only confirms a listener; send a test trace and find it in the UI to verify the entire ingest, storage, and query path.

## References

- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): list of write APIs, read APIs, remote sampling, and default ports.
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): running all-in-one via Docker and accessing the UI.
- [Jaeger v2 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): management ports, metrics, health checks, and deployment configuration.
- [Jaeger v2 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): receiver/exporter metrics and monitoring ingested data.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): receiver, endpoint, and environment variable configuration.
- [OpenTelemetry – OTLP Exporter Configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): protocol and exporter endpoint configuration.
