# Verifying Data Flow from Application to Search Results in Jaeger

A single successful OTLP send does not prove that a trace is searchable in Jaeger. Data must pass through the entire chain: the application creates spans, the SDK exports spans, the receiver ingests OTLP, the Collector pipeline processes the data, the storage exporter writes to the backend, and Jaeger Query reads the exact same backend to return results. This lab walks through verifying each stage in a local environment, from a repeatable business request to a trace displayed in the Jaeger v2 UI.

The goal is to confirm the service, trace ID, expected spans, timings, and attributes. When a trace is not found, you will be able to isolate whether data is being lost in the application, OTLP networking, pipeline, storage, or read path.

## 1. Preparing the Test Environment

A minimal local environment requires:

- An HTTP application instrumented with an OpenTelemetry SDK or appropriate auto-instrumentation.
- Jaeger v2 running with the OTLP receiver enabled and connected to a valid storage backend.
- Jaeger Query and the UI reading from the exact same backend that the storage exporter writes to.
- A repeatable way to call the application endpoint, such as `curl` or an API test suite.
- Access to view logs and status of the application, Collector/Jaeger, and storage.

Jaeger v2 is built on the OpenTelemetry Collector. Exact configuration depends on the image version and bundled components. Therefore, use an explicitly pinned Jaeger v2 version with a compatible configuration; confirm that the OTLP receiver, storage extension, exporter, and query extension are all declared and started successfully. This guide uses `jaeger` as the example local service name and does not mandate one fixed backend configuration.

Data flow diagram to verify:

```mermaid
flowchart LR
    A[HTTP client] --> B[Instrumented application]
    B -->|Create span| C[OTel SDK]
    C -->|OTLP gRPC or HTTP| D[Jaeger v2 receiver]
    D --> E[Traces pipeline]
    E --> F[Storage exporter]
    F --> G[(Trace storage)]
    G --> H[Jaeger Query]
    H --> I[Jaeger UI / Search]
```

This is the telemetry flow. The HTTP request from client to application is the business flow; receiving a `200` response does not prove traces were exported, nor does a trace appearing mean the business request succeeded.

## 2. Confirming Jaeger v2 Is Ready

Before sending traces, check the environment components:

1. The Jaeger container or Pod is running and not crash-looping.
2. Startup logs contain no configuration parsing errors, missing components, storage connection failures, or schema initialization errors.
3. The OTLP receiver is listening on the exact protocol and port the application will use.
4. The storage backend is reachable from Jaeger and the query component uses that same backend.
5. The Jaeger UI or Query API is accessible via the published port or configured Service.

With Docker Compose, start with these inspection commands (substitute your environment's service name from the Compose file):

```bash
# View service status
docker compose ps

# Read Jaeger v2 logs
docker compose logs --tail=100 jaeger

# View published ports for the container
docker compose port jaeger 16686
docker compose port jaeger 4317
docker compose port jaeger 4318
```

Port 4317 is typically used for OTLP/gRPC, 4318 for OTLP/HTTP, and 16686 for the Jaeger UI in common local setups. These ports may differ or be unpublished in actual configurations; `docker compose port` output and the Service definition are the authoritative basis for connection. In Kubernetes, check Pods, Services, EndpointSlices, and ports in the target namespace instead of Docker Compose commands.

Do not proceed with testing the application while Jaeger has not finished starting or cannot connect to storage. If the receiver accepts telemetry before the storage exporter is ready, traces may be retried, buffered, or dropped depending on configuration.

## 3. Configuring the Application to Send OTLP

The application needs instrumentation to create spans and an exporter to send traces to Jaeger v2. For an app running directly on the host, the endpoint typically points to the port published on `localhost`. For an app running in another container, `localhost` resolves to the app container itself; use a service name or hostname resolvable from that container.

Example environment configuration for an application sending OTLP/gRPC to Jaeger published on the host:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
OTEL_PROPAGATORS=tracecontext,baggage
```

If the application shares a Compose network with Jaeger, the endpoint can use service DNS, such as `http://jaeger:4317`. If using OTLP/HTTP, select the HTTP/protobuf protocol and the matching HTTP receiver endpoint, typically on port 4318. Supported endpoint syntax and environment variables vary by language/SDK; consult your SDK exporter documentation, especially rules for appending `/v1/traces` when configuring OTLP/HTTP endpoints.

Set `OTEL_SERVICE_NAME` to a stable name such as `checkout-api`. This value becomes the Resource `service.name` and serves as the primary key for searching services in Jaeger. Avoid random container names or Pod UIDs as the service name because they scatter search results across restarts.

Check additional conditions on the application side:

- The SDK provider is initialized before any requests are handled.
- HTTP server and HTTP client instrumentation are enabled if you expect both server spans and client spans.
- The exporter uses the right protocol, endpoint, TLS, and authentication.
- The batch span processor has an opportunity to flush when the app exits; in test environments, wait for export completion or invoke shutdown/flush via the SDK API.
- No sampling configuration drops all test traces.

## 4. Generating an Identifiable Request

Pick a simple, deterministic, safe endpoint to call repeatedly, for example:

```bash
curl -i http://localhost:8080/api/orders/42
```

Adjust host, port, and path for your application. Record the send timestamp, status code, and response. If the endpoint calls another service, you can observe both client spans and downstream server spans. If the endpoint performs only a single in-process operation, the trace may have just one span; that is not necessarily an error.

`curl` itself does not create OpenTelemetry spans inside the application. Spans are created by server-side or client-side instrumentation. You can pass a W3C `traceparent` header to test context ingestion if the app is instrumented:

```bash
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://localhost:8080/api/orders/42
```

The header above is a valid example of W3C Trace Context formatting. In real tests, let the SDK generate a fresh context or use a distinct trace ID per run. Reusing the same Trace ID merges requests into a single trace and causes confusion during verification. The server must extract context and create spans from it; sending the header alone cannot replace instrumentation.

To make searching easy, issue one request at a time and record test markers such as timestamp, service name, endpoint, status, and Trace ID if the app logs it. Avoid putting personal data or secrets in headers, span attributes, or logs.

## 5. Verifying the Trace in the Jaeger UI

Open the published Jaeger UI URL in your local environment, typically `http://localhost:16686`. If your deployment uses a different port, use the address from your port mapping or Kubernetes Service.

Search in this order:

1. Select the `checkout-api` service (or the `service.name` configured in your application).
2. Pick a time range covering when the request was sent. For newly created traces, pick a short lookback like a few minutes or a custom window.
3. If needed, choose the operation matching the called endpoint. Operation names depend on instrumentation and route naming.
4. Run the search and open the trace matching your test timestamp.
5. Open span details to inspect operation, start time, duration, tags/attributes, events, and status.

Filter names and UI layout may vary across Jaeger versions. Rely on actual service, time range, operation, and span data; do not depend rigidly on button positions in old screenshots.

A valid result normally shows:

- Service name matching the application's Resource `service.name`.
- Trace timestamp matching the request just sent.
- A root/server span representing the incoming request to the application.
- If instrumented downstream calls occurred, client spans and downstream server spans belong to the same trace with proper parent-child linkage.
- Span durations reflect processing time; child spans fall within parent span intervals according to relationships and system clocks.
- Attributes include expected fields such as HTTP method, route template, and status code; events appear only if instrumentation emits them.

If you know the Trace ID, use it to correlate the trace with application logs or test harness output. Trace ID is a stronger identifier than operation name when many requests hit the same endpoint.

## 6. Reading the Span Tree and Checking Context Propagation

For example, a request traversing `frontend`, `orders-api`, and `payment-api` can produce spans like:

```mermaid
flowchart TD
    A[frontend: HTTP server span]
    A --> B[orders-api: HTTP client span]
    B --> C[orders-api: HTTP server span]
    C --> D[database: client span]
    C --> E[payment-api: HTTP client span]
    E --> F[payment-api: HTTP server span]
```

This is an illustrative diagram. Actual span counts and operation names depend on instrumentation libraries, frameworks, and how the app invokes dependencies. Some libraries emit extra spans for DNS, connections, or queries; others only create spans at HTTP boundaries.

When opening the trace, check:

- Spans share the same Trace ID when describing the same cross-service request.
- `parent_span_id` of downstream spans points to the expected parent span; parent-child chains are intact.
- Client spans and server spans have timings and operations consistent with call direction.
- If a trace splits apart, check whether instrumentation injects `traceparent` on the client and extracts it on the server.
- For message queues or asynchronous processing, check whether context propagates in message metadata; span links may be more appropriate than direct parent-child links.

Do not conclude a trace is broken simply because the span tree does not exactly match an illustrative diagram. Evaluate based on enabled instrumentation and the actual request path.

## 7. Tracing from OTLP to Storage When UI Search Finds Nothing

When an HTTP request succeeds yet Search returns no results, trace the pipeline end to end.

| Stage | Evidence to Look For | Diagnostic Question |
| --- | --- | --- |
| Application/SDK | Exporter logs, span creation count, flush/shutdown | Are spans created? Does the SDK export traces? |
| OTLP Connectivity | DNS, port, TLS, connection errors | Does the app reach the right receiver with the right protocol? |
| Receiver | Receiver logs and metrics | Does the receiver accept requests and decode OTLP? |
| Processor | Input/output span counts, filters, sampling, memory pressure | Does any processor drop spans or reject data? |
| Storage Exporter | Export success/failure, retries, queues, and backend errors | Does the exporter write successfully to storage? |
| Storage Backend | Connectivity, write permissions, disk space, indices, and backend errors | Is data written and readable? |
| Jaeger Query | Configured backend, query time range, and API errors | Does Query read the right backend and time range? |

Exact logs and metrics depend on the Jaeger v2 version, Collector components, and storage plugin. Inspect the metrics endpoint exposed by your deployment instead of assuming identical metric names across versions. In Jaeger v2, verify that the storage exporter and query extension reference the exact same logical backend.

### 7.1. Receiver Not Receiving Data

Check the endpoint used by the app, port mappings, Service DNS, network policies, TLS, and protocol. Sending OTLP/gRPC to an HTTP receiver or OTLP/HTTP to a gRPC port will fail. When an app runs inside a container, `localhost` does not reach Jaeger in another container.

### 7.2. Receiver Accepts Data but Exporter Fails to Write

Check that the traces pipeline connects the receiver to processors and the exporter. Inspect filter, sampling, memory limiter, batch processors, and storage errors. If storage requires authentication or TLS, verify credentials and CA certificates are loaded properly. Distinguish transient retryable errors from permanent errors such as schema mismatches or missing permissions.

### 7.3. Exporter Reports Success but UI Shows No Traces

Verify Query reads the same backend the exporter writes to. Then check time range, service name, sampling, retention, and storage indexing delay. Try searching by Trace ID if available. An unexpected service name often stems from Resource `service.name` or overridden SDK settings.

### 7.4. Trace Contains Only Partial Spans

Check head sampling in the SDK, tail sampling in the Collector, filter processors, and per-service export errors. With tail sampling, ensure all spans sharing a Trace ID are routed to the same decision point as required by the processor. Check whether the app flushes spans before exiting, particularly in short-lived jobs or containers stopped quickly.

## 8. Distinguishing Request Failures from Telemetry Failures

HTTP outcomes and tracing outcomes are two distinct signals. The table below helps avoid misdiagnosis:

| Business Request | Trace in Jaeger | Initial Interpretation |
| --- | --- | --- |
| Succeeded | Present and complete | Telemetry path appears healthy; inspect span contents next |
| Succeeded | Missing | Focus on instrumentation, sampling, export, receiver, storage, and query |
| Failed | Present | Trace can help pinpoint failing span, dependency, or timeout |
| Failed | Missing | Both application and telemetry may have errors; investigate each path separately |

A span can end with `Error` status even if the HTTP status is not 5xx, depending on instrumentation semantics and business errors. Conversely, a 5xx response might leave span status unset if custom instrumentation does not update it. Always inspect HTTP attributes, span status, exception events, and application logs together.

## 9. End-to-End Verification Practice

Execute the lab step by step, recording evidence after each step:

1. **Start Jaeger v2 and storage.** Confirm the container/Pod is ready, configuration is valid, the OTLP receiver is listening, and the Query UI is accessible.
2. **Start the instrumented application.** Configure Resource `service.name`, OTLP endpoint, and protocol matching the receiver. Confirm the app has a working network route to Jaeger.
3. **Send a test request.** Record timestamp, endpoint, status code, and Trace ID if available. Send a single request to avoid mixing adjacent traces.
4. **Verify SDK export.** Check exporter error logs and ensure the batch processor flushes on exit if the app is short-lived.
5. **Confirm Collector ingests and forwards.** Inspect receiver, processor, and exporter logs/metrics; ensure no filter or sampling unexpectedly drops the trace.
6. **Search in Jaeger.** Choose the right service and time range; open the trace matching the request timestamp.
7. **Cross-check contents.** Verify Trace ID, span ID, parent span, operation, duration, attributes, events, and status.
8. **Repeat with controlled failure.** Call a lab endpoint that triggers an error or timeout to confirm the trace highlights the slow/failing span.
9. **Test a disconnect scenario in the lab.** Safely make storage temporarily unavailable, observe retries, queuing, backpressure, and recovery; then confirm new traces become searchable again.

Result recording template:

| Field | Value to Record |
| --- | --- |
| Request timestamp | Time and timezone |
| Service name | Resource `service.name` value |
| Endpoint and status | Method, route, HTTP status |
| Trace ID | ID generated by SDK or log correlation |
| Expected spans | Root/server span and downstream spans |
| Export result | Success, retry, or error |
| Search result | Found/not found, appearance latency |
| Conclusion | Last confirmed stage data passed through |

## 10. Notes When Testing Locally

- Keep the Jaeger v2 version and storage configuration fixed throughout a test pass; changing versions/configs mid-run complicates comparison.
- Use a stable service name and a distinct Trace ID per test pass.
- Pick a wide enough time range and check host timezone versus UI display timezone.
- Wait for batch export and indexing to finish before concluding data was lost.
- If running multiple containers, verify DNS and ports from inside the application container itself, not just from the host.
- Never send tokens, cookies, passwords, or personal data in test traces.
- Never simulate storage failures or generate heavy load on production environments.

## 11. Completion Criteria

A verification pass is complete when you can demonstrate the following:

- The instrumented application created spans for the test request.
- The SDK sent OTLP to the right Jaeger v2 receiver without unhandled export errors.
- Traces traversed the traces pipeline; processors did not unexpectedly drop data.
- The storage exporter wrote to the backend that Jaeger Query reads.
- The trace can be found by service and time range, or by Trace ID.
- Spans, parent-child relationships, durations, and attributes match the executed request path.
- On failure, you can identify the last stage that received data and the first stage where an error occurred.

Once these criteria are met, the operator has verified the full path from application instrumentation to Jaeger search results. The same procedure can be used to validate changes to OTLP endpoints, processors, sampling, storage, or Kubernetes deployments in subsequent labs.
