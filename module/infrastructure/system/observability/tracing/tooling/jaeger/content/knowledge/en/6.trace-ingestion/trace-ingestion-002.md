# The /v1/traces Endpoint, Protobuf, and JSON Formats over HTTP

Jaeger v2 ingests traces using the OpenTelemetry Protocol (OTLP). When an application selects OTLP over HTTP, the SDK sends an HTTP POST request to the trace endpoint, typically at the `/v1/traces` path on the OTLP HTTP port. The request body can be encoded as binary Protobuf or as JSON following the Protocol Buffers JSON mapping rules. Both encodings represent the same OpenTelemetry trace data model; they differ in how data is represented on the wire.

Understanding the endpoint, content type, body structure, and response handling helps verify whether an application is sending valid data to Jaeger. A request sent to the right port with the wrong path, using arbitrary JSON instead of OTLP JSON, or specifying an incorrect content type may be rejected by the receiver. Conversely, a successful HTTP status code does not guarantee that every span was accepted: the OTLP response may indicate that a subset of spans was rejected. This article explains how to send traces over HTTP, configure the receiver in Jaeger v2, choose between Protobuf and JSON, and troubleshoot ingestion errors.

## 1. The OTLP HTTP Endpoint for Traces

OTLP HTTP uses the POST method. The default endpoint for the trace signal is:

```text
http://<collector-host>:4318/v1/traces
```

Where:

- `collector-host` is the hostname or address of the Collector receiving telemetry. This can be the Jaeger v2 Service, a gateway Collector, or a Collector deployed close to the application.
- `4318` is the commonly used default OTLP HTTP port. Deployments may change this port.
- `/v1/traces` is the path dedicated to the trace export operation. This path is part of the protocol and must match the configured endpoint.

OTLP HTTP also defines separate paths for metrics and logs, such as `/v1/metrics` and `/v1/logs`. Do not send traces to the metrics or logs endpoints. If using a reverse proxy, ingress, or API gateway, ensure that the proxy forwards the exact path, method, headers, and body to the OTLP receiver.

Some SDKs allow declaring a base endpoint shared across multiple signals. When using the `OTEL_EXPORTER_OTLP_ENDPOINT` variable, the SDK typically appends the corresponding signal path to the base endpoint. For example, the base endpoint `http://jaeger:4318` expands to `http://jaeger:4318/v1/traces` for traces. In contrast, the trace-specific variable `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is treated as the complete endpoint; you must include the `/v1/traces` path. Check the rules of your specific SDK to avoid appending the path twice or omitting it.

## 2. Two Body Encodings: Protobuf and JSON

OTLP HTTP supports two common trace payload representations:

| Characteristic | Binary Protobuf | JSON via Protobuf Mapping |
|---|---|---|
| Content-Type | `application/x-protobuf` | `application/json` |
| Body | Binary data following the OTLP schema | JSON representing OTLP messages |
| Size and efficiency | Typically more compact and efficient | Typically larger, easy to inspect with text tools |
| Manual debugging | Difficult to read directly | Easy to inspect structure and values |
| Compatibility | Requires a client that produces valid OTLP protobuf | Must strictly adhere to Protobuf JSON mapping |

### Binary Protobuf

This is the standard choice for SDKs in production environments. The client serializes an OTLP ExportTraceServiceRequest message into binary protobuf and sends it in the request body. The Content-Type header must be `application/x-protobuf`. You cannot send a JSON document with this header and expect the receiver to convert it automatically.

Protobuf defines a strict schema, reducing field name and data type overhead compared to JSON. OpenTelemetry SDKs typically handle message construction, serialization, batching, and exporting automatically; operators rarely need to construct protobuf payloads manually.

### JSON via Protobuf Mapping

OTLP JSON is not an arbitrary trace JSON format. It must follow the standard Protocol Buffers JSON mapping for OTLP messages. Field names use lowerCamelCase, enums use schema enum names, bytes are Base64-encoded, and 64-bit integer fields are represented as strings in the JSON mapping.

For example, the protobuf field `trace_id` appears as `traceId` in JSON. Because a trace ID is of type bytes, it is represented in Base64; it is not a raw W3C Trace Context hex string copied directly into JSON. Similarly, `start_time_unix_nano` appears as `startTimeUnixNano`, with the int64 value represented as a string.

JSON is useful when testing a receiver with curl or an HTTP client, provided the structure is exact. A JSON payload containing custom top-level fields such as `traceId`, `spanId`, and `serviceName` in an arbitrary layout is not a valid OTLP payload.

## 3. Trace Data Structure in OTLP

A trace export request typically contains a list of `resourceSpans`. Each element represents telemetry for one Resource and can contain multiple `scopeSpans`. Each scope corresponds to an instrumentation library or scope; inside it lies the list of `spans`.

High-level structure:

```text
ExportTraceServiceRequest
└── resourceSpans[]
    ├── resource
    │   └── attributes[]
    └── scopeSpans[]
        ├── scope
        └── spans[]
            ├── traceId
            ├── spanId
            ├── parentSpanId
            ├── name
            ├── kind
            ├── startTimeUnixNano
            ├── endTimeUnixNano
            ├── attributes[]
            ├── events[]
            ├── links[]
            └── status
```

Key components:

- **Resource:** describes the service or instance emitting telemetry, such as `service.name`, `service.version`, and `deployment.environment.name`.
- **Instrumentation scope:** identifies the instrumentation library, typically with a name and version.
- **traceId:** trace identifier used to correlate spans belonging to the same journey.
- **spanId:** span identifier within the trace; `parentSpanId` indicates the parent span if present.
- **name and kind:** describes the operation and the span's role, such as server or client.
- **startTimeUnixNano and endTimeUnixNano:** start and end timestamps in Unix time nanoseconds.
- **attributes:** typed key-value pairs describing the operation.
- **events and links:** record timestamped events or causal relationships with other spans.
- **status:** represents the operation's outcome according to the OpenTelemetry status model.

The receiver does not merely accept a flat list of tags. It expects a structured trace containing relationships, Resource metadata, scope, timestamps, events, links, and status. If a client builds JSON manually, these structural layers must be preserved so Jaeger can interpret the trace.

## 4. Example OTLP JSON Sent to /v1/traces

The following example is a condensed JSON payload adhering to Protobuf JSON mapping. It describes a server span from the checkout service handling a GET request to the health route:

```json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "checkout" }
          },
          {
            "key": "deployment.environment.name",
            "value": { "stringValue": "production" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": {
            "name": "checkout-instrumentation",
            "version": "1.0.0"
          },
          "spans": [
            {
              "traceId": "AAAAAAAAAAAAAAAAAAAAAQ==",
              "spanId": "AAAAAAAAAAI=",
              "name": "GET /health",
              "kind": "SPAN_KIND_SERVER",
              "startTimeUnixNano": "1730000000000000000",
              "endTimeUnixNano": "1730000000012000000",
              "attributes": [
                {
                  "key": "http.request.method",
                  "value": { "stringValue": "GET" }
                },
                {
                  "key": "http.route",
                  "value": { "stringValue": "/health" }
                },
                {
                  "key": "http.response.status_code",
                  "value": { "intValue": "200" }
                }
              ],
              "status": {
                "code": "STATUS_CODE_OK"
              }
            }
          ]
        }
      ]
    }
  ]
}
```

The Base64 IDs in this example are illustrative placeholders showing how bytes are encoded. When creating real traces, the SDK must generate valid trace IDs and span IDs, ensuring 16 bytes for trace ID and 8 bytes for span ID. Start time must be less than or equal to end time. Int64 fields such as timestamps and `intValue` are encoded as strings per Protobuf JSON mapping.

You can save the body above to a file named `trace.json` and send it with curl:

```bash
curl -i \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/json" \
  --data-binary @trace.json
```

This command only works when the OTLP HTTP receiver is listening on localhost:4318 and accepts JSON. If the Collector requires TLS or authentication, add the corresponding client options. In production, use an SDK to generate traces instead of crafting IDs and timestamps manually.

## 5. Sending Binary Protobuf over HTTP

Once you have a serialized OTLP Protobuf payload in `trace.pb`, you can send it via HTTP POST with the matching content type:

```bash
curl -i \
  -X POST "http://localhost:4318/v1/traces" \
  -H "Content-Type: application/x-protobuf" \
  --data-binary @trace.pb
```

The `--data-binary` option instructs curl to send the exact raw bytes of the file, which is required for binary payloads. Do not use options or tools that transform the body as form-URL-encoded data. The file must contain a serialized OTLP ExportTraceServiceRequest message; an arbitrary protobuf file will not be understood as a trace by the receiver.

For applications, the OpenTelemetry SDK normally handles these details. Example configuration for the HTTP/Protobuf exporter via environment variables:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4318
```

The SDK constructs the trace endpoint from the base endpoint following OTLP exporter rules. To specify a dedicated trace endpoint, use:

```bash
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger-v2.observability.svc.cluster.local:4318/v1/traces
```

The signal-specific endpoint variable contains the full trace endpoint URL. Do not append `/v1/traces` a second time if the SDK uses this value directly. Environment variables must be supported by the specific SDK and exporter version; check exporter initialization logs if the endpoint or protocol is not recognized.

## 6. Configuring the OTLP HTTP Receiver in Jaeger v2

Jaeger v2 is built on an OpenTelemetry Collector-based architecture. To receive traces over OTLP HTTP, configure the OTLP receiver with the HTTP protocol and wire it into the traces pipeline. Example relevant configuration snippet:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      # Processors and exporters are configured according to the backend in use.
```

This snippet illustrates the receiver and pipeline; a complete Jaeger v2 configuration also requires processors, exporters, and storage components appropriate for the deployment. If using a default Jaeger v2 configuration, verify that the OTLP HTTP receiver is enabled and check which port it listens on. A receiver bound only to `127.0.0.1` will not accept requests from other pods via a Kubernetes Service; in environments accepting network connections, the endpoint generally needs to bind to an appropriate interface, such as `0.0.0.0`.

On Kubernetes, the Service must expose the matching port and targetPort for the receiver. For example, if the container listens on 4318 but the Service forwards to 4317, HTTP clients will fail to reach the intended receiver. Additionally, NetworkPolicy, service mesh, and ingress rules must allow POST requests to the `/v1/traces` path. If a proxy rewrites paths, verify the actual path reaching the Collector.

OTLP HTTP and OTLP gRPC are distinct transports. HTTP typically uses port 4318 and path `/v1/traces`; gRPC typically uses port 4317 with the OTLP RPC service. Do not send HTTP POST requests to the gRPC port or configure a gRPC endpoint for an HTTP exporter. Receiver configurations can enable both protocols if supported by the image and deployment.

## 7. Headers, Compression, and Responses in OTLP HTTP

An OTLP HTTP request requires the following core elements:

| Component | Value or Rule |
|---|---|
| Method | `POST` |
| Path | `/v1/traces` |
| Protobuf Content-Type | `application/x-protobuf` |
| JSON Content-Type | `application/json` |
| Body | ExportTraceServiceRequest in Protobuf or Protobuf JSON mapping |
| Content-Encoding | `gzip` may be used if supported by client and receiver |
| TLS/authentication | As configured on the endpoint or protecting proxy |

If gzip compression is used, the client sends the `Content-Encoding: gzip` header along with the compressed body. The receiver must support decompression. Do not attach the gzip header if the body is uncompressed; doing so prevents the receiver from parsing the payload.

Upon successful ingestion, OTLP HTTP returns an HTTP success status code and a response matching the ExportTraceServiceResponse schema. For JSON, the response uses Protobuf JSON mapping; for Protobuf, the response is a protobuf message. The response may be semantically empty if there is no additional information.

A response may contain `partialSuccess`. This field indicates that a subset of spans was rejected even though the request was processed. For example, the receiver might accept most of the batch while rejecting certain spans due to limits or invalid data. Clients should inspect the rejected span count and accompanying error message; never assume every HTTP 200 means all spans were stored.

On partial success, the server reports the number of rejected spans in the response and may include an explanatory message. Under OTLP rules, clients must not retry the entire request solely because of partial success, as resending can duplicate spans that were already accepted. Investigate the rejection cause and fix the data or configuration at the source.

Transient HTTP errors may warrant retries per OTLP exporter specifications; some responses may include a `Retry-After` header. Clients should use an SDK exporter that implements proper retry/backoff logic. Do not retry infinitely or retry all 4xx errors, since wrong paths, content types, authentication failures, or malformed payloads require configuration fixes before resending.

## 8. Choosing Between Protobuf and JSON

For production applications, HTTP/Protobuf is typically the right choice because payloads are smaller and SDKs handle automatic exporting. JSON is helpful during manual testing, when integrating systems capable only of sending HTTP JSON, or when payload readability is needed for debugging.

| Scenario | Recommended Option |
|---|---|
| Applications using standard OpenTelemetry SDKs | HTTP/Protobuf |
| Sending test payloads via curl or inspecting request structure | HTTP/JSON |
| High throughput where body size reduction matters | HTTP/Protobuf, and consider gzip if supported |
| Integrating custom-built systems | Choose the format the client can serialize accurately per OTLP schema |
| Debugging with text-based tools | HTTP/JSON, strictly following Protobuf JSON mapping |

Do not choose JSON merely for readability and then invent a custom schema. Compatibility depends on OTLP structure, data types, and mapping rules. Similarly, do not manually convert protobuf to JSON by renaming fields by hand; use protobuf libraries or OpenTelemetry exporters to avoid errors in enums, bytes, and int64 fields.

## 9. Troubleshooting Endpoint and Payload Errors

When traces fail to reach Jaeger, inspect layer by layer from connectivity to content:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Connection refused or timeout | Wrong host/port, receiver not running, Service or NetworkPolicy blocking | Check endpoint, pod/Service, port, bind address, and network |
| HTTP 404 | Wrong path or incorrect proxy rewrite | Confirm request uses POST `/v1/traces` |
| HTTP 405 | Wrong HTTP method | OTLP HTTP trace export requires POST |
| HTTP 400 or parse error | JSON violates Protobuf mapping, invalid protobuf schema, or altered body | Check Content-Type, body structure, Base64 bytes, and int64 types |
| HTTP 415 | Content-Type unsupported by receiver or incorrect header | Use `application/x-protobuf` or `application/json` matching the body |
| HTTP 401/403 | Missing or invalid credentials, or proxy rejection | Check tokens, mTLS, policies, and gateway logs |
| HTTP 200 but missing spans | Partial success, processor filter, sampling, or data limits | Inspect response body and Collector metrics/logs |
| Trace reaches Collector but not visible in UI | Exporter/storage error, wrong pipeline, or wrong query | Check exporter, backend, time range, and service filter |

A practical verification workflow:

1. Confirm whether the application is using `http/protobuf` or `http/json`.
2. Confirm the final target URL, including host, port, and `/v1/traces` path.
3. Verify the POST method and that Content-Type matches the body encoding.
4. If using JSON, check `resourceSpans`, `scopeSpans`, `spans`, enums, Base64 IDs, and int64 fields.
5. Inspect the HTTP status along with the response body, specifically checking `partialSuccess`.
6. Cross-check receiver, processor, and exporter metrics to see whether spans were refused, filtered, or failed on write.
7. If the Collector reports successful export, inspect storage and query the Jaeger UI by service, time range, and trace ID.

When debugging, send a small batch containing a single trace with a known trace ID. This makes it easy to identify which exact request was received without confusion from sampling or large batches. Once the test request succeeds, switch back to the SDK exporter and verify the live application flow.

## 10. Securing and Operating Trace Ingestion Endpoints

OTLP HTTP carries operational data that can expose service names, routes, errors, identifiers, and business details. Do not expose port 4318 publicly without access controls. In Kubernetes, restrict sources using NetworkPolicy or equivalent network controls; at network boundaries, enforce TLS or mTLS and client authentication as required.

Do not treat client-supplied Resource attributes as verified identity. If a gateway uses `service.name`, environment, or tenant for routing or authorization, authenticate the sender first before trusting the metadata. Use a proxy or Collector processors to strip tokens, cookies, personal data, and sensitive information before storing traces.

Monitor receiver and pipeline metrics such as received requests, received spans, failed requests, rejected spans, queue depth, retries, export latency, and dropped spans. Alert when error rates rise, queues remain backed up, or rejected span counts become non-zero. When running multiple Collectors, identify which tier each metric belongs to so you can distinguish issues at edge receivers, gateways, or the Jaeger v2 backend.

When an application sends OTLP HTTP to the right `/v1/traces` path, sets a Content-Type matching Protobuf or Protobuf JSON mapping, and receives a response without rejected spans, the data has passed the ingestion step. To confirm the trace is genuinely usable, continue checking processors, exporters, storage, and Jaeger Query. Inspecting both requests and responses allows you to separate protocol errors, data errors, and downstream tier failures.
