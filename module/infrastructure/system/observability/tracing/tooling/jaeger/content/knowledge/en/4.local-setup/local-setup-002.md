# Running Jaeger All-in-One with In-Memory Storage

Jaeger v2 can run locally in all-in-one mode so learners can experiment with distributed tracing flows without deploying a separate database or service cluster. In this mode, a single Jaeger process handles both trace ingestion and querying; data is stored in the memory backend. You only need to launch the binary or container, open the Jaeger UI, and send spans over the OpenTelemetry Protocol (OTLP).

This lesson guides you through starting Jaeger v2 on a personal machine, verifying service ports, sending a test trace using OTLP/HTTP, searching for the trace in the UI, tuning the in-memory trace limit, and troubleshooting common errors. Container examples use Jaeger 2.23.0; if choosing another version, update the image tag and cross-check the corresponding documentation.

## Learning Objectives

After this lesson, you will be able to:

- Explain how all-in-one mode combines collector and query in a single process.
- Launch Jaeger v2 via Docker or binary on a personal machine.
- Identify the UI, OTLP/gRPC, OTLP/HTTP, and compatibility receiver ports.
- Configure an application to send traces to local Jaeger.
- Send a sample span via OTLP/HTTP JSON and locate the result in the UI.
- Limit the volume of traces kept in memory using YAML configuration.
- Inspect logs, container status, and troubleshoot port, endpoint, or missing-data issues.
- Understand why the memory backend is suited for development, demos, and testing, but not for long-term trace retention.

## 1. What Are All-in-One and Memory Storage?

Jaeger v2 can be run in multiple roles. Collector receives traces from applications and writes them to storage; Query provides APIs and a UI to search and visualize traces. All-in-one mode combines both roles in the same process:

```mermaid
flowchart LR
    A["Application<br/>OpenTelemetry SDK"] -->|OTLP| B["Jaeger all-in-one"]
    subgraph J["Single Jaeger v2 Process"]
      B --> C["Collector pipeline"]
      C --> D["Memory storage"]
      D --> E["Query API"]
      E --> F["Jaeger UI"]
    end
```

In the default configuration, Jaeger all-in-one uses memory storage. Traces are kept in process memory; Query reads from the same backend where the collector writes. You do not need to install OpenSearch, Elasticsearch, or Cassandra to start practicing.

Memory storage has several important characteristics:

- Data exists only in the RAM of the Jaeger process.
- When the process stops or restarts, traces in memory are lost.
- Memory consumption grows with the number and size of stored traces.
- You can set `max_traces` to limit the number of traces kept in memory when using a custom configuration.
- It is a simple choice for development, demos, and testing; it is not a production storage backend requiring data durability.

All-in-one reduces the number of components to operate while learning how to instrument applications, send OTLP, and read traces. When you need to scale collector and query independently, share persistent storage, or handle high traffic, move to an appropriate deployment architecture.

## 2. Preparing the Environment

There are two common ways to run locally:

1. **Docker or Docker Desktop:** suited when you want a quick start without installing Jaeger directly on the OS.
2. **Jaeger binary:** suited when you want to run the executable directly on Windows, Linux, or macOS.

With Docker Desktop on Windows, verify that Docker Engine is running and the terminal recognizes the commands:

```powershell
docker version
docker info
```

If the commands return both client and server details, the Docker environment is ready. If the Docker CLI cannot connect to the server, open Docker Desktop and wait for the engine to finish starting.

If using the binary, download the Jaeger v2 package matching your OS from the official Download page, extract it, and run the executable. Jaeger documentation provides binaries for Windows, Linux, and macOS. On Windows, if extracted into the current directory, you can start it with:

```powershell
.\jaeger.exe
```

No separate configuration file is needed to run default all-in-one. The binary uses the bundled all-in-one configuration and opens default endpoints. Keep the terminal running to observe logs; press Ctrl+C when you want to stop the process.

## 3. Starting Jaeger v2 with Docker

The command below uses the Jaeger v2.23.0 image and maps ports for the UI, OTLP, remote sampling, and the Zipkin receiver:

```powershell
docker run -d --rm --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 -p 5778:5778 -p 9411:9411 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Parameter explanation:

| Parameter | Meaning |
|---|---|
| `-d` | Run container in the background |
| `--rm` | Automatically remove container when it stops |
| `--name jaeger` | Name the container for easy log viewing and stopping |
| `-p 16686:16686` | Expose Jaeger UI and HTTP Query API on the host |
| `-p 4317:4317` | Expose OTLP/gRPC for applications to send traces |
| `-p 4318:4318` | Expose OTLP/HTTP for applications to send traces |
| `-p 5778:5778` | Expose remote sampling endpoint if needed by applications |
| `-p 9411:9411` | Expose Zipkin-compatible receiver if needed |

If you only experiment with OTLP and the UI, the three ports 16686, 4317, and 4318 are usually sufficient. Ports 5778 and 9411 can be omitted when not using remote sampling or Zipkin.

The quick-start command in Jaeger documentation also uses these ports. The image is pinned to a specific tag so subsequent runs do not silently change versions. No volume mount is needed for the memory backend because traces are not written to disk.

### Verifying the Container

Confirm the container is running:

```powershell
docker ps --filter "name=jaeger"
```

View recent logs:

```powershell
docker logs --tail 50 jaeger
```

Follow logs continuously:

```powershell
docker logs -f jaeger
```

Check port mappings:

```powershell
docker port jaeger
```

Once the container runs normally, open a browser at:

```text
http://localhost:16686
```

You will see the Jaeger UI. If the page does not open, inspect the container, logs, and host ports before sending traces.

## 4. Understanding Local Jaeger Endpoints

Important endpoints in this lab:

| Endpoint | Role |
|---|---|
| `http://localhost:16686` | Jaeger UI and HTTP Query API |
| `localhost:4317` | OTLP/gRPC receiver |
| `http://localhost:4318/v1/traces` | OTLP/HTTP receiver for traces |
| `localhost:16685` | QueryService gRPC, if integrating a query client |
| `localhost:5778` | Remote sampling API when enabled and mapped |
| `localhost:9411` | Zipkin-compatible receiver when enabled and mapped |

Distinguish the address an application uses based on where the application runs:

- Application running directly on the host: use `localhost:4317` or `localhost:4318`.
- Application running in another container: `localhost` points to the application container itself. Place both containers on the same Docker network and use the service/container name as the hostname, for example `jaeger:4317`.
- Application running on another machine: use the IP address or hostname of the machine running Jaeger, and check firewalls and allowed port ranges.

Publishing a port with Docker does not automatically guarantee the receiver is active. The port must be opened in Jaeger's configuration, the container must be listening, and the application must send using the right protocol.

## 5. Configuring an Application to Send Traces to Jaeger

The application must be instrumented with the OpenTelemetry API/SDK or a compatible library. Jaeger is the backend that receives and displays traces; it does not generate spans on behalf of the application.

If the application already uses the OpenTelemetry SDK and supports environment variable configuration, you can set:

```powershell
$env:OTEL_SERVICE_NAME = "local-checkout"
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://localhost:4318/v1/traces"
$env:OTEL_EXPORTER_OTLP_TRACES_PROTOCOL = "http/protobuf"
```

Then start the application from the same PowerShell window so the child process inherits the environment variables. For OTLP/gRPC, configure the endpoint as required by the SDK, typically `localhost:4317`, and set the protocol to `grpc`.

Notes when configuring endpoints:

- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is the signal-specific endpoint for traces. With OTLP/HTTP, the value is used verbatim, so it must include the `/v1/traces` path.
- `OTEL_EXPORTER_OTLP_ENDPOINT` is the shared base endpoint; the SDK usually appends the signal path such as `v1/traces`.
- `http/protobuf` uses a binary Protobuf payload over HTTP. `http/json` uses a JSON payload following OTLP Protobuf JSON mapping rules.
- Do not mix OTLP/HTTP configuration with the gRPC port or vice versa.
- Service names should be stable, such as `local-checkout`; avoid using pod IDs or process IDs as the service identity.

Jaeger v2 configures its backend via YAML or override flags like `--set`; it does not read backend configuration environment variables the way Jaeger v1 used to. The `OTEL_*` variables above configure the application SDK exporter, not a replacement for the Jaeger configuration file.

## 6. Sending a Test Trace via OTLP/HTTP JSON

If you do not yet have an instrumented application, you can send a sample span directly to confirm the OTLP ingestion path. The example below is for PowerShell on Windows. The payload uses OTLP JSON: Trace ID and Span ID are represented as hex strings; enums use integers; nanosecond timestamps use decimal strings.

Create the payload with the current timestamp:

```powershell
$nowNs = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() * 1000000L

$payload = @{
    resourceSpans = @(
        @{
            resource = @{
                attributes = @(
                    @{
                        key = "service.name"
                        value = @{ stringValue = "local-jaeger-demo" }
                    }
                )
            }
            scopeSpans = @(
                @{
                    scope = @{ name = "manual-otlp-test" }
                    spans = @(
                        @{
                            traceId = "5B8EFFF798038103D269B633813FC60C"
                            spanId = "EEE19B7EC3C1B174"
                            name = "GET /hello"
                            kind = 2
                            startTimeUnixNano = "$nowNs"
                            endTimeUnixNano = "$($nowNs + 100000000)"
                            attributes = @(
                                @{
                                    key = "http.request.method"
                                    value = @{ stringValue = "GET" }
                                },
                                @{
                                    key = "http.route"
                                    value = @{ stringValue = "/hello" }
                                }
                            )
                            status = @{ code = 1 }
                        }
                    )
                }
            )
        }
    )
}

$json = $payload | ConvertTo-Json -Depth 12
$file = Join-Path (Get-Location).Path "trace.json"
[System.IO.File]::WriteAllText($file, $json, [System.Text.UTF8Encoding]::new($false))
```

Send the file to the OTLP/HTTP receiver:

```powershell
curl.exe -i -X POST "http://localhost:4318/v1/traces" -H "Content-Type: application/json" --data-binary "@trace.json"
```

A successful response typically returns HTTP 200. If you receive a 4xx or 5xx code, read the response body and Jaeger logs to identify payload decoding, endpoint, or pipeline errors. If using binary Protobuf instead of JSON, the request header and body must match the binary Protobuf format.

In this example:

- `service.name=local-jaeger-demo` is the service name that will appear in the Service filter.
- `traceId` has 32 hex characters and `spanId` has 16 hex characters.
- `kind=2` indicates a SERVER span according to the OTLP enum.
- `startTimeUnixNano` and `endTimeUnixNano` describe a 100 ms duration.
- `status.code=1` indicates OK status.
- `http.request.method` and `http.route` attributes illustrate how operations are described.

This is a standalone span without a parent span. To simulate a multi-step trace, send additional spans using the same Trace ID, each with its own Span ID, and set `parentSpanId` on the child span to the parent span's Span ID. In real applications, the SDK manages span lifecycles and parent-child relationships automatically.

## 7. Finding the Trace in the Jaeger UI

After sending the payload successfully:

1. Open `http://localhost:16686`.
2. Select the `local-jaeger-demo` service in the Service filter.
3. Select the `GET /hello` operation if the operation list has updated.
4. Keep a search time range covering when the trace was sent; for example, Last Hour.
5. Click Find Traces.
6. Open the resulting trace to inspect the timeline and span details.

A trace with a single span is still valid. In the UI, you can inspect the Trace ID, Span ID, operation name, duration, resource attributes, span attributes, and status.

When an application sends multiple spans, the timeline displays parent-child relationships and relative durations. Spans with long durations can point to slow operations; attributes and events provide additional context to identify the cause. Cross-reference application logs and metrics if deeper analysis is needed.

### Checking by Trace ID

The Trace ID in the test payload is:

```text
5B8EFFF798038103D269B633813FC60C
```

You can use the Trace ID to cross-check query results and application-side logs. If the UI returns no results, verify the service name, operation, time range, and curl command response before concluding data was lost.

## 8. Customizing Memory Storage Limits

The default all-in-one configuration helps you start quickly without YAML. When you want to cap the number of traces kept in memory or customize part of the configuration, create a custom config file.

Minimal configuration example:

```yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_query:
    storage:
      traces: local_memory
    http:
      endpoint: 0.0.0.0:16686

  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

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
    trace_storage: local_memory
```

Save the content to `jaeger-local.yaml`. The `max_traces` field limits the number of traces in the memory backend. The `local_memory` name must be referenced consistently across the storage extension, storage exporter, and Query extension.

Run the container with the configuration file mounted inside the container. In PowerShell, from the directory containing the YAML file:

```powershell
$configPath = (Resolve-Path .\jaeger-local.yaml).Path
docker run --rm --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$configPath,target=/jaeger/config.yaml,readonly" cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --config /jaeger/config.yaml
```

When `--config` is passed, Jaeger uses the configuration in the mounted file. The path after `--config` is the path inside the container, not the path on the host machine. If using the binary directly, you can run:

```powershell
.\jaeger.exe --config .\jaeger-local.yaml
```

You do not need to write YAML if the goal is just starting default all-in-one. Only add configuration when explicit changes are needed, such as memory limits, endpoints, sampling, or pipeline components.

## 9. Stopping and Restarting

For the Docker command run in the background with `--rm`, stop the container with:

```powershell
docker stop jaeger
```

Docker removes the container after stopping. When you run `docker run` again, Jaeger starts a new process with an empty memory storage.

If running the container in the foreground, press Ctrl+C in that terminal. If running the binary directly, press Ctrl+C to stop the process.

This is expected behavior for the memory backend. No volume can recover traces that resided in process RAM. Mounting a host directory into the container does not turn memory storage into persistent storage either. If you need traces to survive restarts, configure a suitable persistent storage backend.

## 10. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Docker fails to run container | Docker Engine not ready or image not pulled | Check `docker version`, `docker info`, and the error returned by `docker run` |
| Cannot open UI | Container stopped, port 16686 occupied, or port not published | Check `docker ps`, `docker logs jaeger`, `docker port jaeger`, and port mappings |
| Docker reports port already allocated | Another process is using the host port | Stop the conflicting process or change the host port, e.g. `-p 16687:16686`, then access the new port |
| Application cannot connect to OTLP | Wrong host, port, protocol, or containers not on same network | Verify SDK endpoint; use `localhost` only when the app runs on the host |
| HTTP returns 404 | Wrong OTLP/HTTP path | Use `/v1/traces` for traces |
| HTTP returns 400 | JSON does not match OTLP schema or required fields are invalid | Check traceId/spanId, timestamps, enum types, resourceSpans/scopeSpans/spans structure, and Content-Type |
| Trace missing in UI | Wrong service, time range, request not sent, or receiver not receiving | Check curl response, select the right service, widen time range, and check container logs |
| Traces vanish after restart | Memory storage was reinitialized | Expected behavior; use persistent storage if data retention is required |
| Container starts and immediately exits | Invalid config, port bind failure, or initialization error | Check `docker logs jaeger`; if using YAML, verify component names and pipeline structure |
| High host RAM usage | Generating too many traces or spans with large payloads | Reduce test load, set `max_traces` in config, or stop the process when idle |

### Host Port Already in Use

If port 16686 is used by another process, you can change the host port to 16687 while keeping the container port unchanged:

```powershell
docker run -d --rm --name jaeger -p 16687:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Then open the UI at `http://localhost:16687`. If you change the OTLP host port, update the SDK endpoint to match the new port. For example, `-p 14318:4318` requires a host app to send to `localhost:14318`.

### Application Running in Another Container

In a private Docker network, `localhost` of the application refers to that container itself. Create a shared network and assign Jaeger a resolvable name on that network:

```powershell
docker network create observability-local
docker run -d --rm --name jaeger --network observability-local -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Launch the application container on the same network and set the OTLP endpoint to `http://jaeger:4318/v1/traces` or `jaeger:4317` depending on the protocol. When using a custom network, publishing host ports is only needed for endpoints you want to access from the host machine, such as the UI.

## 11. Extended Practice with HotROD

After confirming a single span can be sent, you can run the HotROD sample application to observe traces spanning multiple microservices. HotROD is Jaeger's demo showcasing OpenTelemetry instrumentation, service relationships, and how to spot bottlenecks in requests.

Jaeger's Getting Started documentation shows how to run the demo with Docker Compose from the repository:

```powershell
git clone https://github.com/jaegertracing/jaeger.git
Set-Location .\jaeger\examples\hotrod
docker compose up
```

Open the demo app at `http://localhost:8080`, trigger a few requests, and then inspect the traces in the Jaeger UI at `http://localhost:16686`. This demo normally launches the required services defined in its compose file; check host ports before running if another local Jaeger instance is already using overlapping ports.

In a multi-service trace, try to:

1. Find a trace with multiple spans.
2. Inspect the root span and child spans on the timeline.
3. Compare operation durations.
4. Check resource attributes to identify which service produced each span.
5. Inspect errors and events on spans with failed status.
6. Use the service graph to understand observed call relationships.

If you ran a separate Jaeger container earlier, stop it or adjust the compose config to avoid port conflicts.

## 12. When Should You Move Away from All-in-One Memory?

All-in-one with memory storage is intentionally scoped for learning and testing. As operational requirements evolve, re-evaluate your deployment model:

| Requirement | Next Step |
|---|---|
| Persist traces across restarts | Switch to a persistent storage backend supported by Jaeger |
| Scale ingest and query independently | Separate collector and query into distinct workloads |
| Buffer when storage slows down | Place Kafka between collector and ingester when operationally warranted |
| Bound storage size and retention | Configure a backend with proper retention/index lifecycle management |
| Increase availability | Use distributed storage, replicas, and a backup/restore strategy |
| Centralize sampling management | Configure remote sampling and policies aligned with SDKs |

Switching from memory to persistent storage changes both backend configuration and operations. Traces already in memory before switching will not automatically migrate to the new backend; treat the switch as starting a new storage stream unless you have a dedicated export/import workflow.

## 13. Lab Completion Checklist

- [ ] Docker Engine or the Jaeger v2 binary starts successfully.
- [ ] Jaeger all-in-one container/process is running.
- [ ] Jaeger UI opens at the mapped host address.
- [ ] OTLP/gRPC or OTLP/HTTP receiver is reachable.
- [ ] Application is instrumented or test OTLP payload has been sent.
- [ ] Trace submission response reports no errors.
- [ ] Service and trace appear in the Jaeger UI.
- [ ] Trace can be opened and span details inspected.
- [ ] Logs checked and you know how to stop the process.
- [ ] Verified that traces in memory are lost when the process stops.
- [ ] If using custom config, exporter and query reference the same memory backend.
- [ ] Do not use the memory backend for production data requiring durability.

## Conclusion

Jaeger all-in-one is a fast way to spin up a tracing backend on a personal machine. One process combines collector and query, receives spans over OTLP, and stores traces in memory so the UI can search them immediately. After startup, send a sample span via OTLP/HTTP or instrument a real app, then inspect the service, trace, and spans in the UI. Keep data lifecycle in mind: memory storage lives only as long as the process and is cleared when Jaeger stops, making this setup suitable for learning, demos, and local testing.

## References

- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger v2.23 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Memory Storage](https://www.jaegertracing.io/docs/2.23/storage/memory/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Download](https://www.jaegertracing.io/download/)
- [OpenTelemetry — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
