# Ingesting the Zipkin Format in Compatibility Environments

Jaeger v2 prioritizes ingesting traces via the OpenTelemetry Protocol (OTLP), yet some legacy systems still emit trace data in the Zipkin format. During incremental migrations, Jaeger can ingest Zipkin traces through the OpenTelemetry Collector's `zipkin` receiver if that receiver is packaged in the running Jaeger build. The receiver accepts Zipkin payloads over HTTP, converts spans to the OpenTelemetry model, and feeds them into the traces pipeline for processing, storage, and querying in Jaeger.

This compatibility allows existing Zipkin-instrumented applications to keep running while you migrate the backend. However, distinguish **Zipkin payload ingestion** from **full Zipkin API compatibility**. The receiver primarily provides a span ingestion endpoint; it does not turn Jaeger into a full Zipkin server with Zipkin's query APIs, UI, storage behavior, or every legacy protocol version. Jaeger Query and the Jaeger UI remain the components used to search and inspect traces once stored.

## 1. Zipkin Ingestion Flow in Jaeger v2

A Zipkin-instrumented application sends spans to the Zipkin receiver's HTTP endpoint. The receiver translates the payload into OpenTelemetry spans and pushes them into the traces pipeline. Downstream processors and exporters operate identically to traces ingested over OTLP.

```text
Zipkin application
  Zipkin v2 JSON
       |
       | HTTP POST /api/v2/spans
       v
Jaeger v2 - Zipkin receiver
       |
       v
OpenTelemetry spans
       |
       v
Traces pipeline
  processors -> Jaeger storage exporter
       |
       v
Trace storage backend
       |
       v
Jaeger Query -> Jaeger UI
```

The Zipkin receiver typically listens on port `9411`. The span ingestion endpoint for Zipkin v2 API is `POST /api/v2/spans`. Port and bind address can be changed in configuration; in Docker or Kubernetes, applications must reach the exposed host/Service and port.

Key processing steps:

1. The application creates spans in Zipkin format and sends the payload to the receiver.
2. The receiver validates, decodes the payload, and converts spans into the OpenTelemetry model.
3. The traces pipeline runs declared processors, such as memory limiter, filter, or batch.
4. The Jaeger storage exporter writes spans to the configured backend.
5. Jaeger Query reads from that backend so the Jaeger UI can search and display traces.

If the receiver accepts payloads while the pipeline omits `zipkin`, data will not enter the intended processing path. If the exporter writes to a different backend than Jaeger Query reads, traces may be ingested yet remain invisible in the UI.

## 2. Enabling the Zipkin Receiver in Jaeger v2 Configuration

Declare the receiver under the `receivers` key, then add its ID to the traces pipeline's receiver list. Example:

```yaml
receivers:
  zipkin:
    endpoint: 0.0.0.0:9411
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch:
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp, zipkin]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
```

This YAML snippet illustrates wiring both Zipkin and OTLP receivers into the same traces pipeline. `jaeger_storage_exporter` must be declared and configured with an appropriate Jaeger backend in the complete configuration file. The `zipkin`, `memory_limiter`, and `batch` components must exist in the Jaeger v2 distribution in use. Not every custom binary or image bundles the same receiver set; if Jaeger fails to recognize the `zipkin` component, verify the included components and documentation for your exact version.

You can run OTLP and Zipkin receivers side by side to support both new and legacy applications. Both receivers feed spans into the traces pipeline, sharing processors, exporters, and storage. This avoids forcing immediate application changes, though you must align service names, attributes, sampling, and trace context conventions so traces can be analyzed together.

### Ports and Network Addresses

| Component | Common Endpoint | Role |
|---|---|---|
| Zipkin receiver | `0.0.0.0:9411` | Receives Zipkin v2 over HTTP |
| OTLP/gRPC receiver | `0.0.0.0:4317` | Receives OTLP traces over gRPC |
| OTLP/HTTP receiver | `0.0.0.0:4318` | Receives OTLP traces over HTTP |
| Jaeger Query/UI | Typically port `16686` | Searches and views stored traces |

Binding to `0.0.0.0` lets the receiver listen on all interfaces of the process. In production, restrict source access using internal networks, firewalls, NetworkPolicy, or equivalent safeguards. If the receiver supports TLS in your deployed version, configure TLS per receiver schema; otherwise, place the endpoint behind a secured proxy or gateway and never expose unencrypted HTTP on untrusted networks.

## 3. Zipkin v2 HTTP Payload and Span Fields

Zipkin v2 sends a JSON list of spans to `/api/v2/spans`. A span typically contains the following fields:

| Zipkin Field | Meaning |
|---|---|
| `traceId` | Trace identifier; 64-bit or 128-bit represented as a hex string |
| `id` | Span identifier, typically 64-bit as 16 hex characters |
| `parentId` | Parent span ID if the span has a parent-child relationship |
| `name` | Operation name of the span |
| `timestamp` | Start time in microseconds since Unix epoch |
| `duration` | Span duration in microseconds |
| `kind` | Span role such as `CLIENT`, `SERVER`, `PRODUCER`, or `CONSUMER` |
| `localEndpoint` | Local endpoint, typically containing `serviceName` and address details |
| `remoteEndpoint` | Remote endpoint on the other side of the call, if applicable |
| `tags` | Key/value attributes describing the span |
| `annotations` | Timestamped events attached to the span |
| `debug` / `shared` | Control flags or Zipkin compatibility semantics in certain cases |

Example simple Zipkin v2 payload:

```json
[
  {
    "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
    "id": "00f067aa0ba902b7",
    "name": "GET /orders",
    "timestamp": 1710000000000000,
    "duration": 12000,
    "kind": "SERVER",
    "localEndpoint": {
      "serviceName": "checkout",
      "ipv4": "10.0.0.12",
      "port": 8080
    },
    "tags": {
      "http.method": "GET",
      "http.route": "/orders",
      "http.status_code": "200"
    }
  }
]
```

In this example, `timestamp` is in microseconds since Unix epoch, and `duration` is in microseconds. Do not convert these values to milliseconds when constructing payloads. Trace ID and span ID must be valid hex strings; `parentId` can be omitted for root spans.

Send the payload with curl:

```bash
curl -i -X POST http://localhost:9411/api/v2/spans \
  -H 'Content-Type: application/json' \
  --data-binary @zipkin-spans.json
```

Here, `zipkin-spans.json` holds the JSON array above. A successful response indicates the receiver accepted the request at the protocol level; you still need to check the exporter and Jaeger Query to confirm the trace was stored and is searchable.

## 4. Converting Zipkin Data to the OpenTelemetry Model

The Zipkin receiver acts as a format bridge. It translates Zipkin fields into corresponding span/resource fields in the OpenTelemetry model so downstream processors and exporters can handle them uniformly.

Common conceptual mappings:

| Zipkin | OpenTelemetry Model | Notes |
|---|---|---|
| `traceId` | Trace ID | Preserves trace identity |
| `id` | Span ID | Span identifier |
| `parentId` | Parent span ID | Defines parent-child relationship if present |
| `name` | Span name | Used as the operation name in searches |
| `timestamp`, `duration` | Start time, end time | Receiver converts microseconds to internal time units |
| `kind` | Span kind | Maps client/server/producer/consumer roles |
| `localEndpoint.serviceName` | Service/resource info | Typically the primary source for `service.name`; verify in actual traces |
| `tags` | Span attributes | Data types and attribute names may be normalized depending on the receiver |
| `annotations` | Span events | Timestamped annotations can become span events |
| `remoteEndpoint` | Peer/remote info | Representation depends on receiver conversion rules and conventions |

Do not assume every Zipkin tag automatically translates into modern OpenTelemetry semantic conventions. For example, an application may emit `http.status_code` while newer OTLP instrumentation uses a different key. When mixing data from both sources, inspect span details in Jaeger to verify actual attribute names and types before building filters or dashboards.

### Service Name and Operation

In Zipkin, `localEndpoint.serviceName` normally identifies the service emitting the span. The `name` field provides the operation name. Keep service names stable across deployments and avoid embedding pod IDs, request IDs, or personal data in these fields. If a Zipkin client omits `localEndpoint.serviceName`, the receiver may fail to derive a useful service name; spans might appear under a default name or lack expected grouping.

Operation names should have low cardinality. For example, use `GET /orders/{orderId}` or a route template rather than `GET /orders/928374`. Dynamic IDs belong in controlled attributes if needed for investigation, not in operation names.

## 5. Payload Compatibility Does Not Mean Propagation Compatibility

Connecting Zipkin-instrumented systems to Jaeger involves two independent concerns:

- **Payload ingestion:** applications export span data via the Zipkin v2 HTTP API to the Zipkin receiver.
- **Trace context propagation:** services pass trace ID and span ID via headers across inter-service calls so spans stitch into the same trace.

Enabling the payload receiver does not configure propagators on applications. Legacy systems often use B3 propagation, either single-header `b3` or multi-header such as `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled`, and `X-B3-Flags`. OpenTelemetry SDKs in communicating services must be configured to support B3 when talking to B3-only components; newer services can use W3C Trace Context once the entire call path supports it.

Illustrative B3 multi-header example:

```http
X-B3-TraceId: 4bf92f3577b34da6a3ce929d0e0e4736
X-B3-SpanId: 00f067aa0ba902b7
X-B3-Sampled: 1
```

Headers must be injected into outbound requests and extracted by receiving services. If a gateway receives B3 while the target service reads only W3C Trace Context, trace context breaks. You may need propagators supporting both formats at transition boundaries with a clear precedence order when multiple header types are present. Avoid starting a new independent trace when valid context already exists in the request.

Inspect trace IDs across spans after sending a cross-service request. If each service starts a distinct trace ID, investigate context propagation and instrumentation before modifying the Zipkin receiver.

## 6. Sampling and Missing Data

Zipkin payloads can include sampling hints like `debug` or `shared`, and instrumented apps may make sampling decisions before emitting spans. The Jaeger receiver cannot recover spans dropped by an application prior to export. The Collector may also drop spans via filter or sampling processors.

When only part of a trace appears, check sequentially:

1. Did the application create spans for every expected operation?
2. Did application-side sampling drop the trace or spans?
3. Did the Zipkin payload include the expected child spans and parent IDs?
4. Did the receiver accept the full request and convert the spans?
5. Did any processor in the pipeline filter or sample out spans?
6. Did the exporter write data successfully to the backend?

Do not raise sampling rates arbitrarily without checking storage limits and costs. During migration, maintain consistent sampling rates across services or apply targeted policies to retain critical traces. If using tail sampling in the Collector, ensure spans sharing a trace ID route to the same stateful processor instance.

## 7. Phased Migration from Zipkin to OTLP

A safe migration strategy lets Jaeger accept both Zipkin and OTLP during a transition window. Legacy apps keep sending Zipkin v2; migrated apps send OTLP. Both streams enter a shared traces pipeline and write to the same backend.

```text
Legacy applications -----------> Zipkin receiver --+
                                                   |
                                                   v
                                            Traces pipeline
                                                   |
Migrated applications ---------> OTLP receiver ----+
                                                   |
                                                   v
                                         Jaeger storage exporter
                                                   |
                                                   v
                                            Trace storage
                                                   |
                                                   v
                                              Jaeger UI
```

During migration:

- Standardize `service.name`, operation names, and critical attributes across both instrumentation stacks.
- Standardize on one propagation convention or configure B3/W3C interoperability at integration boundaries.
- Ensure the same span is never dual-written to both Zipkin and OTLP simultaneously, which creates duplicate telemetry.
- Compare span counts, error rates, durations, and trace IDs across a baseline window before and after migrating.
- Migrate one service at a time to OTLP, verify data, and decommission the Zipkin receiver only once no clients remain.

Having two receivers feed one pipeline does not make Jaeger automatically deduplicate data. If an application dual-writes identical spans to both endpoints, the backend may store duplicate records or overlapping traces. Keep exactly one export path per source during each migration phase.

## 8. Compatibility Limits to Understand

The Zipkin receiver in Jaeger v2 is a telemetry ingestion endpoint. When evaluating compatibility, verify specifically what is supported:

| Requirement | What to Verify |
|---|---|
| Sending Zipkin v2 JSON | The receiver is compiled into the binary and `/api/v2/spans` is enabled |
| Sending Zipkin v1 or older formats | Do not assume support; check receiver documentation for your specific version |
| Sending Zipkin via Thrift or other codecs | Verify codec/transport support in the receiver; JSON v2 working does not prove other codecs work |
| Using Zipkin API to search traces | Ingesting Zipkin spans does not mean Jaeger Query exposes full Zipkin query APIs |
| Using Zipkin UI | Jaeger UI is its own query interface; it does not serve as a drop-in Zipkin UI replacement |
| Using B3 propagation | Configure propagators in SDKs/gateways; this is independent of the receiver |
| Preserving all tags/annotations | Inspect converted spans, as certain data types or conventions may map differently |

Support varies by Jaeger v2 version and bundled components. For applications relying on legacy Zipkin APIs or specialized features, test with real payloads before migrating production backends. Never conclude "full Zipkin compatibility" solely because a v2 JSON POST succeeds.

## 9. Troubleshooting When Zipkin Traces Do Not Appear

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client cannot connect | Receiver not enabled, wrong port, or Service not exposed | Check `receivers.zipkin.endpoint`, `service.pipelines.traces.receivers`, port 9411, and networking |
| HTTP returns 404 | Wrong path or request hitting Query/UI instead of receiver | Send `POST /api/v2/spans` to the Zipkin receiver port |
| HTTP returns payload error | Invalid JSON, wrong field types, or wrong Content-Type | Check span array, hex IDs, timestamp/duration units, and `Content-Type: application/json` |
| Receiver unrecognized | Jaeger binary lacks the Zipkin receiver | Check distribution and running Jaeger v2 version |
| Request accepted but Search finds no trace | Pipeline/exporter/storage/query error or wrong Lookback window | Check exporter logs, backend read/write health, time window, and retention |
| Service appears under unexpected name | `localEndpoint.serviceName` missing or unstable | Inspect raw payload and converted span resource/service fields |
| Trace has disconnected spans | Mismatched B3/W3C propagation or missing parent ID | Compare trace ID, parent ID, and headers at each call hop |
| Missing tags or annotations | Mapping behavior or processor modification | Open the span and compare original payload against converted attributes/events |

Investigate in order:

1. Verify the client sends the correct HTTP method, host, port, and `/api/v2/spans`.
2. Inspect the HTTP response and receiver logs to verify payload acceptance.
3. Verify the Zipkin receiver is wired into the traces pipeline.
4. Check processors, sampling, and accepted/refused metrics if exposed.
5. Check exporter sent/failed metrics and storage health.
6. Search the Jaeger UI using the actual service name, widen Lookback, and clear extra filters.
7. If traces are partial, inspect trace IDs, parent IDs, and B3/W3C propagation across services.

## 10. Practice: Ingesting a Zipkin Span

Run in a local or staging environment with Jaeger v2 and the Zipkin receiver configured:

1. Verify the Zipkin receiver listens on port `9411` and is wired into the traces pipeline.
2. Create `zipkin-spans.json` containing the valid Zipkin v2 payload from Section 3.
3. Send the payload via curl to `http://localhost:9411/api/v2/spans`.
4. Inspect the HTTP response and Jaeger receiver/exporter logs.
5. Open the Jaeger UI, search for service `checkout`, and set Lookback to cover the send timestamp.
6. Open the trace and verify trace ID, span ID, operation `GET /orders`, timestamps, and HTTP tags.
7. Send a payload including `parentId` along with a corresponding parent span to observe parent-child nesting.
8. If you have a multi-service Zipkin app, send a cross-service request and check B3 propagation to verify spans join the same trace.

Success means the Zipkin v2 payload is accepted by the receiver, spans pass through the pipeline into storage, the Jaeger UI finds the trace, and key fields map accurately for analysis. When testing propagation, trace IDs and parent-child relationships across services must also align.

## References

- [Jaeger - Getting Started](https://www.jaegertracing.io/docs/latest/getting-started/)
- [OpenTelemetry Collector Contrib - Zipkin Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/zipkinreceiver)
- [Zipkin - API v2](https://zipkin.io/zipkin-api/)
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
