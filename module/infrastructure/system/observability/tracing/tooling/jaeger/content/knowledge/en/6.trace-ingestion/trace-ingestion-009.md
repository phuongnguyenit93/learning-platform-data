# Legacy Jaeger gRPC, Thrift, and UDP Formats: Compatibility Scope

Many applications instrumented during the era of Jaeger client libraries still export traces using legacy Jaeger protocols: gRPC with Jaeger protobuf, Thrift over HTTP, or compact/binary Thrift over UDP. When migrating the backend to Jaeger v2, key questions arise: can these clients keep sending data, which receivers must be enabled, and which parts of the system still need to change?

Jaeger v2 is built on the OpenTelemetry Collector architecture. The recommended modern integration path is OpenTelemetry SDKs exporting OTLP/gRPC or OTLP/HTTP. Even so, certain Jaeger v2 builds and configurations can ingest legacy Jaeger protocols through a compatible Jaeger receiver. Distinguish ingesting a legacy data format from preserving the entire previous-generation Jaeger Agent/Collector topology and client SDKs. A legacy protocol may be supported at the receiver without guaranteeing that all older components are packaged or behave identically.

## 1. Legacy Jaeger Protocols

Jaeger previously offered multiple ways to transmit spans across different environments and clients. Common legacy protocols include:

| Protocol | Transport | Common Port | Ingestion Target | Characteristics |
|---|---|---:|---|---|
| Jaeger gRPC | gRPC over HTTP/2, Jaeger API protobuf payload | `14250` | Jaeger Collector or Jaeger receiver | Provides RPC responses; supports gRPC connection semantics |
| Jaeger Thrift HTTP | HTTP POST with Thrift payload | `14268` | Jaeger Collector or Jaeger receiver | Typically uses the `/api/traces` endpoint |
| Jaeger Thrift compact over UDP | UDP datagrams, Thrift compact encoding | `6831` | Jaeger Agent or compatible UDP receiver | Lightweight; no delivery acknowledgment at UDP layer |
| Jaeger Thrift binary over UDP | UDP datagrams, Thrift binary encoding | `6832` | Jaeger Agent or compatible UDP receiver | Compatible with older clients using binary encoding |

These ports are common legacy Jaeger defaults. They do not prove the corresponding receiver is enabled in a running Jaeger v2 instance. Endpoints, transports, and components must be verified against the actual configuration and build.

## 2. Distinguishing Jaeger gRPC from OTLP/gRPC

Both protocols use gRPC and typically run over HTTP/2, but they are incompatible at the API and payload layers:

| Characteristic | Jaeger gRPC | OTLP/gRPC |
|---|---|---|
| API | Jaeger Collector service | OpenTelemetry TraceService |
| Wire data model | Jaeger protobuf | OTLP protobuf |
| Common default port | `14250` | `4317` |
| Typical client | Legacy Jaeger client/instrumentation | OpenTelemetry SDK or Collector |
| Receiver | Jaeger receiver/protocol | OTLP receiver |

Sharing gRPC transport does not mean clients can merely switch ports and keep working. Jaeger gRPC clients invoke the Jaeger API; OTLP exporters invoke the OTLP API. Sending Jaeger protobuf to an OTLP receiver—or OTLP protobuf to a Jaeger gRPC receiver—prevents the server from decoding the request properly.

When troubleshooting, verify both protocol and port. `14250` is not an alias for `4317`; they represent separate APIs. If an application uses an older Jaeger gRPC exporter, you need a compatible Jaeger receiver or must migrate instrumentation to OpenTelemetry SDK/OTLP.

## 3. Jaeger Thrift HTTP and OTLP/HTTP Are Also Different

Jaeger Thrift HTTP typically accepts `POST` requests at:

```http
POST /api/traces HTTP/1.1
Host: jaeger-collector:14268
Content-Type: application/x-thrift
```

The payload is Thrift-encoded data accepted by the Jaeger receiver. The `/api/traces` path belongs to the legacy Jaeger API.

OTLP/HTTP sends traces to the OTLP endpoint, typically:

```http
POST /v1/traces HTTP/1.1
Host: jaeger:4318
Content-Type: application/x-protobuf
```

OTLP/HTTP uses protobuf or JSON mapping per configuration; it does not use Thrift. Consequently, having a proxy rewrite `/api/traces` to `/v1/traces` will not convert the payload. Protocol translation requires a receiver that parses the source format and a pipeline that maps data into the OpenTelemetry model.

## 4. Thrift Compact and Binary over UDP

In the legacy architecture, applications commonly sent spans over UDP to a Jaeger Agent running near the workload. The Agent received datagrams, processed them per config, and forwarded them to the Collector. Two standard UDP ports were:

- `6831/UDP`: Thrift compact.
- `6832/UDP`: Thrift binary.

Compact encoding produces smaller payloads than binary, suiting lightweight datagram transmission. Both are subject to practical limits on UDP packet size, MTU, IP fragmentation, and socket receive buffers. Dropped datagrams silently lose spans; UDP offers no delivery acknowledgments, congestion control, or transport-level retries.

```mermaid
flowchart LR
    A[App using legacy Jaeger client] -->|Thrift compact/binary UDP| B[Legacy Jaeger Agent]
    B -->|Jaeger gRPC or Thrift HTTP| C[Collector]
    C --> D[(Trace storage)]
    D --> E[Jaeger Query/UI]
```

In Jaeger v2 deployments with a UDP-capable Jaeger receiver, datagrams can go directly to the receiver instead of maintaining a separate legacy Agent. This compatibility option must be verified per distribution, component set, and configuration. Never assume Jaeger v2 ships a standalone Agent process or opens these two UDP ports automatically.

UDP fits certain legacy setups prioritizing fast sends while tolerating occasional data loss. For new applications or workloads needing observable delivery and retries, prefer OTLP over gRPC/HTTP to a Collector or Jaeger v2.

## 5. The Jaeger Receiver in Jaeger v2

In the OpenTelemetry Collector, the Jaeger receiver can expose protocols such as `grpc`, `thrift_http`, `thrift_compact`, and `thrift_binary` depending on version and build. Illustrative configuration example:

```yaml
receivers:
  jaeger:
    protocols:
      grpc:
        endpoint: 0.0.0.0:14250
      thrift_http:
        endpoint: 0.0.0.0:14268
      thrift_compact:
        endpoint: 0.0.0.0:6831
      thrift_binary:
        endpoint: 0.0.0.0:6832

  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 1s
    send_batch_size: 512

service:
  pipelines:
    traces:
      receivers: [jaeger, otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This snippet illustrates ingesting both legacy Jaeger protocols and OTLP into the same traces pipeline. `jaeger_storage_exporter` must be declared alongside a matching storage extension/backend. Component names, supported protocols, configuration fields, and packaging vary across releases; a specific Jaeger v2 build may omit some receivers or transports shown above.

If the Jaeger receiver component is absent from the deployed binary, configuration will fail to start simply because `jaeger` appears in YAML. Verify the distribution and component registry of your exact build. When a compatible receiver is missing, place an OpenTelemetry Collector distribution containing the Jaeger receiver in front of Jaeger v2 to ingest legacy formats and export OTLP to Jaeger v2, or upgrade clients to emit OTLP directly.

## 6. How Legacy Data Maps to the OpenTelemetry Model

A compatibility receiver does not keep Thrift or Jaeger protobuf formats intact inside the pipeline. It decodes the payload and converts spans into the OpenTelemetry trace model so downstream processors and exporters work uniformly.

Common conceptual mappings:

| Legacy Jaeger Data | OpenTelemetry Model | Notes |
|---|---|---|
| Trace ID | `trace_id` | Preserves trace identity |
| Span ID | `span_id` | Span identifier within the trace |
| Parent/Child reference | Parent span context | Parent-child relationship mapped per reference type |
| Follows-from reference | Span link or equivalent | Verify how the receiver maps non-child references |
| Operation name | Span name | Used for querying and display |
| Jaeger tags | Span attributes | Data types and naming conventions may require normalization |
| Jaeger logs | Span events | Content and timestamps map to events |
| Process/service metadata | Resource attributes | `service.name` and resource attributes must remain consistent |
| Span flags and sampling metadata | Trace flags / related context | Not every legacy metadata field has a one-to-one mapping |

Conversion may not preserve every nuance of an older client version or legacy schema. Test spans containing numeric/boolean tags, logs, baggage, references, and business-critical process metadata. After conversion, inspect traces in the Jaeger UI and cross-check application logs to spot missing or type-shifted fields.

## 7. Compatibility Limits to Understand

Supporting legacy protocols addresses only one layer of compatibility. Distinguish at least four layers:

1. **Transport and protocol:** is the receiver listening on the right Jaeger gRPC, Thrift HTTP, or UDP endpoint?
2. **Client and instrumentation:** are legacy Jaeger libraries still maintained, buildable, and compatible with current runtimes?
3. **Data and semantics:** are tags, logs, references, sampling flags, and process metadata converted accurately?
4. **Operational topology:** do legacy Agents, Collectors, storage, authentication, TLS, and retries fit the v2 architecture?

Jaeger v2 does not preserve the entire previous-generation Jaeger deployment topology. A receiver might accept Thrift even though the deployment lacks a separate Jaeger Agent. An application might succeed with gRPC while the pipeline lacks a valid exporter or storage config. Likewise, an active UDP receiver does not turn UDP into a reliable delivery protocol.

Legacy Jaeger client SDKs should no longer be the default choice for new projects. Modern practice is to instrument with OpenTelemetry SDKs, follow OpenTelemetry APIs and semantic conventions, and export OTLP. This reduces lock-in to Jaeger-specific protocols and simplifies backend changes.

## 8. Security and Reliability Across Protocols

| Protocol | Transport Security | Reliability and Limits |
|---|---|---|
| Jaeger gRPC | Can use TLS/mTLS if supported by receiver and client | Provides RPC responses; still needs timeouts, retries, and error handling |
| Jaeger Thrift HTTP | Can use HTTPS and authentication at receiver/proxy | Provides HTTP responses; inspect status codes and receiver semantics |
| Thrift UDP | Plain UDP provides no built-in TLS or authentication | No UDP-layer ACK; susceptible to datagram drops and size limits |
| OTLP/gRPC | TLS/mTLS per configuration | Supports RPC error semantics, still requires retries and export monitoring |
| OTLP/HTTP | HTTPS and header authentication per configuration | Provides HTTP responses; success status does not prove durable storage persistence |

For legacy UDP, restrict network scope using network policies/firewalls and allow only trusted senders. Over untrusted networks, migrate to a TLS-capable protocol or deploy an ingestion gateway inside a private network. Never expose UDP receivers publicly solely to preserve compatibility.

## 9. Troubleshooting When Legacy Clients Fail to Send Traces

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Jaeger gRPC client reports `UNAVAILABLE` | Missing Jaeger gRPC receiver, wrong port, or proxy lacks HTTP/2 | Check `grpc` receiver, `14250` endpoint, DNS, and TLS |
| Jaeger gRPC client opens TCP but RPC fails | Calling wrong API or client/server protocol mismatch | Distinguish Jaeger gRPC `14250` from OTLP gRPC `4317` |
| Thrift HTTP returns `404` | Wrong path or proxy rewrite | Check `/api/traces` and routing to `thrift_http` receiver |
| Thrift HTTP returns decode error | Payload or encoding mismatches receiver | Check client version, content type, and Thrift protocol |
| UDP sends yet no spans appear | Wrong port/protocol, packet drops, receiver disabled, or firewall block | Check UDP `6831`/`6832`, packet counters, and receiver logs |
| Only partial spans reach storage | UDP loss, sampling, queue drops, or exporter failure | Compare sent/received span counts, dropped spans, and storage exporter metrics |
| Receiver ingests yet Jaeger UI shows no traces | Processor, sampling, storage, or query issue | Trace pipeline downstream to storage and queries |
| Spans exist but lack tags/logs/references | Legacy data mapping or incompatible field types | Compare source payload against converted spans |

Investigate in order from client to storage:

1. Identify whether the client uses Jaeger gRPC, Thrift HTTP, Thrift compact UDP, or Thrift binary UDP.
2. Verify the matching receiver exists in the Jaeger v2 build and is enabled in configuration.
3. Verify exact address, port, transport, and HTTP path; never infer protocol solely from port numbers.
4. For gRPC/HTTP, check status codes, TLS, proxies, and receiver logs. For UDP, check packet delivery, firewalls, and socket receive/drop counters.
5. Check processors, sampling, and memory limiter to see if data is filtered or dropped post-ingestion.
6. Check exporter, storage backend, and Jaeger Query to confirm traces were persisted and are searchable.
7. Track a test trace with a known trace ID and span count across every hop.

## 10. Migration Roadmap from Legacy Jaeger Protocols to OTLP

A practical migration roadmap can roll out by application group:

1. **Inventory clients:** document libraries, versions, runtimes, protocols, endpoints, ports, and sampling logic.
2. **Assess receiver capabilities:** verify whether your Jaeger v2 distribution supports the needed legacy protocols; if not, plan a compatible Collector gateway.
3. **Run parallel ingestion:** enable legacy Jaeger and OTLP receivers during transition, feeding pipelines with shared processors and storage where appropriate.
4. **Upgrade instrumentation:** replace legacy Jaeger clients with OpenTelemetry SDKs or compatible instrumentation agents; standardize `service.name`, resource attributes, and propagation.
5. **Switch exporters:** configure OTLP/gRPC or OTLP/HTTP to tested endpoints; update TLS, authentication, and network policies.
6. **Compare telemetry:** compare trace counts, span counts, operation names, tags/attributes, events, links, and service graphs between old and new paths.
7. **Monitor errors and sampling:** watch dropped spans, exporter retries, any remaining UDP loss, and cross-service sampling decisions.
8. **Decommission legacy protocols:** disable legacy receivers or Agents only after client traffic drops to zero and OTLP metrics confirm stability.

Avoid migrating every client simultaneously across diverse languages and runtimes. Pilot on a low-risk service, verify complete traces in Jaeger, then expand in waves.

## 11. Best Practices

- Prefer OTLP for new integrations; treat Jaeger gRPC, Thrift, and UDP strictly as compatibility layers for legacy clients.
- Never confuse Jaeger gRPC `14250` with OTLP gRPC `4317`, nor Thrift HTTP `/api/traces` with OTLP HTTP `/v1/traces`.
- Enable only the legacy protocols genuinely required and confirm the components exist in your Jaeger v2 distribution.
- Use separate receivers/pipelines when legacy and modern traffic need isolated security, sampling, or processing rules.
- Confine UDP to trusted networks; monitor packet drops, datagram sizes, and socket buffer limits.
- Validate how tags, logs, references, and resource metadata map from Thrift/Jaeger protobuf to OpenTelemetry.
- Enforce TLS, authentication, firewalls, and NetworkPolicy for gRPC/HTTP; avoid exposing UDP beyond necessary scope.
- Track data downstream from receiver to storage; receiving a request does not guarantee successful persistence.
- Plan legacy client/Agent retirement and verify zero remaining traffic before disabling compatibility receivers.

## 12. Summary

Jaeger gRPC, Thrift HTTP, and Thrift UDP are proprietary protocols from previous-generation Jaeger. Standard ports are `14250` for Jaeger gRPC, `14268` with `/api/traces` for Thrift HTTP, `6831/UDP` for Thrift compact, and `6832/UDP` for Thrift binary. Jaeger gRPC is not OTLP/gRPC, and Thrift HTTP is not OTLP/HTTP. Sharing gRPC or HTTP transport does not make APIs and payloads compatible.

Jaeger v2 can ingest several legacy protocols through the Jaeger receiver when that component is compiled into the build and configured. Ingested data converts into the OpenTelemetry pipeline for processing and storage export. UDP still carries datagram loss risk, and compatibility receivers do not guarantee continued support for legacy Agents or client SDKs. For new integrations, use OpenTelemetry SDKs and OTLP; keep legacy receivers under controlled migration until all dependent clients are retired.
