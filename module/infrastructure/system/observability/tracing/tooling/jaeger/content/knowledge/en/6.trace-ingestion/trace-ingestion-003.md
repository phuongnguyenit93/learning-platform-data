# Matching Protocol, Port, Path, and Content Type

For Jaeger v2 to receive traces, the sender and receiver must agree on at least four elements: **transport protocol**, **listening port**, **request path**, and **payload content type**. An application can resolve DNS properly and establish a TCP connection to the server, yet still fail to send spans if it sends OTLP/gRPC to an HTTP port, calls the wrong `/v1/traces` path, or sends JSON when the endpoint expects protobuf.

Jaeger v2 uses components based on the OpenTelemetry Collector model. Depending on configuration, the OTLP receiver can enable gRPC, HTTP, or both. Common default ports are `4317` for OTLP/gRPC and `4318` for OTLP/HTTP, though actual endpoints depend on the Jaeger configuration, bind address, Service, and Ingress. Do not guess the protocol solely from the port number; compare the receiver configuration against how the application's exporter constructs requests.

## 1. The Four Elements That Must Match

| Element | Question to Answer | Example |
|---|---|---|
| Protocol | Is the client sending OTLP/gRPC or OTLP/HTTP? | `grpc`, `http/protobuf` |
| Port | Which port is the receiver listening on? | `4317`, `4318` |
| Path | Which RPC method or HTTP path does the request target? | gRPC Export method, `/v1/traces` |
| Content type | Which format encodes the payload? | Protobuf, JSON |

Beyond these four elements, hostname/DNS, TLS, authentication, network policies, and request size limits must also align. For instance, `4318` is merely a common HTTP port; it does not prove the endpoint is serving `/v1/traces` or that the payload uses a compatible encoding.

## 2. OTLP/gRPC: Port 4317 and the Export RPC

OTLP/gRPC transmits data using gRPC over HTTP/2. For traces, the client invokes the `Export` RPC of the OTLP Trace Service. Client SDKs or gRPC exporters generate the required method path and metadata automatically; operators typically configure only the endpoint and protocol rather than assembling the RPC path manually.

Key characteristics:

- Common port: `4317`.
- Transport: gRPC over HTTP/2.
- RPC: `opentelemetry.proto.collector.trace.v1.TraceService/Export`.
- Payload: protobuf message `ExportTraceServiceRequest`.
- Content type on the wire: gRPC uses the `application/grpc` media type along with gRPC metadata; do not send a plain HTTP POST JSON request to this port.
- TLS: can use plaintext within a trusted local network or TLS as configured on both receiver and client.

Example environment variables in an application using an OpenTelemetry SDK that supports OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317
```

The `jaeger` hostname is an example of a service resolvable from the application container, such as within the same Docker Compose network. In Kubernetes, replace it with the appropriate Service DNS, such as `jaeger-collector.observability.svc:4317`. Endpoint and TLS configuration must follow the rules of the language SDK exporter in use.

For gRPC, do not append `/v1/traces` to the endpoint. That path belongs to OTLP/HTTP. Sending an HTTP/1.1 request or a JSON POST directly to the gRPC port may cause the receiver to return a protocol error or close the connection.

## 3. OTLP/HTTP: Port 4318 and the /v1/traces Path

OTLP/HTTP uses HTTP POST. For the traces signal, the standard path is typically `/v1/traces`. The common receiver port is `4318`.

Two common encodings:

| Encoding | Content-Type | Payload |
|---|---|---|
| Protobuf | `application/x-protobuf` | OTLP protobuf binary |
| JSON | `application/json` | OTLP JSON mapping |

Example SDK configuration for sending OTLP/HTTP protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
```

When using the shared `OTEL_EXPORTER_OTLP_ENDPOINT`, the SDK usually appends the signal-specific path, such as `/v1/traces`. If using a trace-specific endpoint, configure the full URL:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://jaeger:4318/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
```

Shared and signal-specific endpoint rules must be verified per SDK and language. Never append the path twice. For example, if the trace endpoint variable already includes `/v1/traces` and the client appends it again, requests may go to `/v1/traces/v1/traces` and fail with 404.

### Sending HTTP Protobuf with curl

To test the receiver independently of the SDK, generate a valid binary protobuf payload and POST it to the endpoint. The following example assumes `trace-request.pb` is an `ExportTraceServiceRequest` serialized according to the OTLP schema:

```bash
curl -i \
  -X POST http://localhost:4318/v1/traces \
  -H 'Content-Type: application/x-protobuf' \
  --data-binary @trace-request.pb
```

You cannot send YAML, arbitrary JSON, or a bare trace ID string to this endpoint and expect the receiver to treat it as protobuf. The file must be binary protobuf matching the expected message and schema version.

### Sending HTTP JSON

OTLP/HTTP also defines a JSON mapping for protobuf. Requests sent to `/v1/traces` with `Content-Type: application/json` must follow OTLP JSON mapping, including the prescribed encodings for bytes, enums, and 64-bit integer fields.

The example below illustrates the shape of an OTLP JSON request containing resource, scope, and span; the IDs and timestamps are sample values:

```json
{
  "resourceSpans": [
    {
      "resource": {
        "attributes": [
          {
            "key": "service.name",
            "value": { "stringValue": "order-service" }
          }
        ]
      },
      "scopeSpans": [
        {
          "scope": { "name": "example.instrumentation" },
          "spans": [
            {
              "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
              "spanId": "00f067aa0ba902b7",
              "name": "GET /orders/42",
              "kind": 2,
              "startTimeUnixNano": "1796724000100000000",
              "endTimeUnixNano": "1796724000450000000"
            }
          ]
        }
      ]
    }
  ]
}
```

Send schema-compliant JSON content:

```bash
curl -i \
  -X POST http://localhost:4318/v1/traces \
  -H 'Content-Type: application/json' \
  --data-binary @trace-request.json
```

If the JSON does not conform to OTLP JSON mapping, the receiver may return `400 Bad Request` or a decode error. Syntactically valid JSON is not necessarily a schema-valid OTLP request.

## 4. Configuring the Receiver in Jaeger v2

The receiver must be declared in the Jaeger v2 configuration and wired into the traces pipeline. Condensed example:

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

This snippet illustrates the receiver and pipeline configuration; it is not a complete Jaeger v2 config. You must declare the `batch`, `jaeger_storage_exporter`, storage, and extension components within the same configuration. Components and schemas must exist in the Jaeger v2 image being used.

The `0.0.0.0` bind address lets the receiver listen across container interfaces. If bound only to `127.0.0.1`, traffic from other Pods/containers generally cannot reach it via a Service. However, binding to all interfaces does not automatically secure the endpoint; use NetworkPolicy, firewalls, TLS, and authentication per deployment requirements.

## 5. Kubernetes Services Must Map Ports Correctly

In Kubernetes, the receiver may listen on `4317` and `4318` inside the Pod, while a Service provides DNS and maps `port` to the container's `targetPort`. Example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
```

Clients in the same namespace can target `jaeger-collector:4317` or `jaeger-collector:4318`. Clients in other namespaces should use the full DNS name or namespace-qualified short name, such as `jaeger-collector.observability.svc:4317`.

A Service only routes TCP to the selected Pods. It does not convert OTLP/gRPC into OTLP/HTTP, translate protobuf into JSON, or append `/v1/traces`. If using an Ingress or gateway, verify that it supports HTTP/2/gRPC when choosing OTLP/gRPC. An Ingress configured only for standard HTTP/1.1 can serve OTLP/HTTP but will fail to proxy gRPC properly.

## 6. Cross-Checking Client and Receiver Configurations

The following table provides a quick check of common combinations:

| Sender | Receiver | Endpoint | Path | Content |
|---|---|---|---|---|
| OTLP/gRPC exporter | OTLP receiver `grpc` | `jaeger:4317` | TraceService/Export RPC generated by gRPC client | Protobuf over gRPC |
| OTLP/HTTP protobuf exporter | OTLP receiver `http` | `http://jaeger:4318` with shared endpoint | `/v1/traces` appended by SDK per endpoint rules | `application/x-protobuf` |
| OTLP/HTTP protobuf exporter | OTLP receiver `http` | `http://jaeger:4318/v1/traces` with trace-specific endpoint | `/v1/traces` | `application/x-protobuf` |
| OTLP/HTTP JSON client | OTLP receiver `http` | `http://jaeger:4318/v1/traces` | `/v1/traces` | `application/json` per OTLP JSON mapping |

When configuring the SDK via environment variables, for example OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Or OTLP/HTTP protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
```

Supported standard variables may vary by language and SDK version. If the exporter is configured directly in code, check whether code settings or environment variables take precedence.

## 7. Distinguishing OTLP from Legacy Jaeger Protocols

Jaeger v1 popularized proprietary protocols such as Jaeger Thrift over Agent UDP or Collector HTTP. Some common legacy ports:

| Legacy Port | Previous Usage | Note |
|---|---|---|
| `6831/UDP` | Jaeger Thrift compact via Agent | Not OTLP/gRPC |
| `6832/UDP` | Jaeger Thrift binary via Agent | Legacy protocol |
| `14250/TCP` | Jaeger gRPC model API in v1 deployments | Not OTLP/gRPC TraceService |
| `14268/TCP` | Jaeger Collector HTTP Thrift endpoint, usually `/api/traces` | Not OTLP/HTTP `/v1/traces` |

Do not treat these ports as OTLP ports. Sharing gRPC or HTTP transport does not make payloads and paths compatible: the Jaeger model API and OTLP TraceService are distinct API contracts.

Jaeger v2 is built on the OpenTelemetry Collector and is normally configured to receive OTLP. If a distribution includes legacy receivers, those receivers must be present in the build and explicitly declared in configuration. Never assume Jaeger v1 ports are open by default in Jaeger v2.

## 8. Status Codes and Responses When Sending OTLP/HTTP

When calling OTLP/HTTP, distinguish transport errors, HTTP errors, and partial success:

- `200 OK`: the request was accepted at the HTTP layer and the server returned an OTLP response. This does not guarantee all spans in the request were stored if the response contains `partialSuccess`.
- `400 Bad Request`: invalid payload, encoding, or request; inspect Content-Type and OTLP schema.
- `404 Not Found`: typically suggests a wrong path or route; inspect `/v1/traces` and proxy rewrites.
- `415 Unsupported Media Type`: Content-Type or encoding is not supported by the endpoint.
- `429 Too Many Requests`: the receiver or an upstream component is rate-limiting traffic; the client should honor retry/backoff contracts.
- `5xx`: server, pipeline, or downstream dependency failure; check receiver/exporter/storage logs.

In OTLP, the response can report the number of rejected spans in the `partialSuccess` field. Clients should inspect the response per SDK/protocol semantics rather than checking only the HTTP status. For gRPC, inspect the gRPC status and corresponding response body. Infinite retries or retries without backoff can worsen overload incidents.

## 9. Troubleshooting When Jaeger Does Not Receive Traces

### Step 1: Identify which protocol the client is actually using

Inspect the SDK exporter, `OTEL_EXPORTER_OTLP_PROTOCOL`, endpoint, and application logs. Do not infer the protocol solely from the port number. If the application uses an older Jaeger client, verify whether it sends OTLP or a legacy Jaeger protocol.

### Step 2: Check receiver listeners

Read the Jaeger v2 configuration and verify that the `otlp` receiver is declared and included in the traces pipeline. Check the actual bind address and port. A receiver may fail to start if the component is absent from the image or the configuration was not loaded.

### Step 3: Check Services and network paths

In Kubernetes, inspect Service selectors, EndpointSlices, `port`, `targetPort`, NetworkPolicy, and DNS. In Docker Compose, use the service hostname and container port rather than `localhost` from another container. If routing through an Ingress/gateway, verify that it supports the chosen protocol and does not mis-rewrite paths.

### Step 4: Check path and Content-Type

For HTTP, confirm the request uses `POST /v1/traces` with a Content-Type matching the encoding. For gRPC, confirm the client invokes OTLP TraceService/Export over HTTP/2. Do not send HTTP JSON to the gRPC port or OTLP protobuf to a Jaeger Thrift endpoint.

### Step 5: Check the pipeline downstream of the receiver

Receiver acceptance does not mean traces will appear in the UI. Check processors, sampling, exporters, storage, and the query service. If the pipeline filters spans or the storage exporter fails, data may not be persisted even though receiver connections succeed.

### Step 6: Use symptoms to isolate the issue

| Symptom | Areas to Inspect |
|---|---|
| Connection refused | Receiver not listening, wrong port, Pod not ready, or Service has no endpoints |
| Timeout | NetworkPolicy, firewall, routing, gateway, or overloaded backend |
| HTTP 404 | Wrong path, proxy rewrite, or wrong endpoint called |
| HTTP 415 | Content-Type does not match encoding |
| HTTP 400 | Payload violates OTLP schema or JSON mapping |
| gRPC protocol error | Wrong port, missing HTTP/2, or TLS/plaintext mismatch |
| Request succeeds but no traces visible | Sampling, processor, exporter, storage, retention, or time range |
| Only partial spans received | Partial success, load limits, processor, or exporter error |

## 10. Practice: Testing Both Protocols

Assume Jaeger v2 runs in Docker or Kubernetes with both OTLP listeners enabled. Proceed step by step:

1. Verify that the receiver configures gRPC on `4317` and HTTP on `4318`, and that the Service/container exposes both ports properly.
2. Send a test trace using the OpenTelemetry SDK with `OTEL_EXPORTER_OTLP_PROTOCOL=grpc` and endpoint port `4317`.
3. Verify the trace appears in the Jaeger UI or Query API.
4. Switch the SDK to `http/protobuf` on endpoint port `4318`, send another request, and verify the trace appears.
5. If testing JSON, use a valid OTLP JSON payload and send POST to `/v1/traces` with `Content-Type: application/json`.
6. Observe application, receiver, and storage exporter logs to confirm the request was received, processed, and written successfully.

Do not change protocol, port, path, and payload simultaneously in a single test while troubleshooting. Keeping three elements constant and changing one helps pinpoint the exact mismatched setting.

## 11. Principles to Remember

- OTLP/gRPC typically uses TCP `4317`, HTTP/2, and protobuf; the client calls the Export RPC and does not append `/v1/traces`.
- OTLP/HTTP typically uses TCP `4318`, POST `/v1/traces`, and a Content-Type matching the encoding.
- `application/x-protobuf` carries binary protobuf payloads; `application/json` must follow OTLP JSON mapping.
- Shared endpoints and trace-specific endpoints follow different path construction rules; avoid missing or duplicating `/v1/traces`.
- The Jaeger v2 receiver must be enabled in configuration and wired into the traces pipeline; Kubernetes Services must map `port` and `targetPort` accurately.
- Ingress/gateways must support HTTP/2/gRPC if proxying OTLP/gRPC.
- Legacy Jaeger v1 ports and paths are not equivalent to OTLP merely because they share TCP, HTTP, or gRPC.
- Receiver acceptance does not prove spans were persisted; continue inspecting processors, exporters, storage, and queries.

When choosing a protocol, start from the application exporter, verify the listener and port on Jaeger v2, and align the path and Content-Type. Only once these four elements match and the network path is clear should you investigate the pipeline and storage if traces still do not appear. Ordered checks prevent mistaking protocol mismatches for sampling, processing, or storage failures.
