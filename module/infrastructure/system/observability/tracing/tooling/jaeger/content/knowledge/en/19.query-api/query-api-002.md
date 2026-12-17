# QueryService v3 over gRPC and the OTLP-Based Data Model

Jaeger v2 ingests traces via OpenTelemetry Protocol (OTLP), stores spans in trace storage, and provides a query API to retrieve data for investigation. QueryService v3 over gRPC is the data-reading interface defined by a protobuf contract; the OpenTelemetry-based span model preserves Resource, Instrumentation Scope, and Span structures in returned data instead of translating them into a proprietary span model.

Two frequently confused interfaces must be distinguished: OTLP TraceService is the ingest API for applications or Collectors to send traces into the system; QueryService is the read API for querying stored traces. Both can use gRPC and protobuf, and both are built on the OpenTelemetry data model, yet they have different purposes, RPC contracts, and lifecycles. A successful export request is not a query; a query returning a trace does not mean that data was just ingested.

## 1. Where Does QueryService v3 Sit in the Jaeger v2 Architecture?

Jaeger v2 is built on the OpenTelemetry Collector architecture. Receivers ingest OTLP, processors transform spans, storage exporters write data to the backend, and the Query service reads data to serve the UI or external clients.

The write and read flows can be visualized as follows:

~~~text
Application / OpenTelemetry SDK
          |
          | OTLP TraceService (ingest)
          v
Jaeger v2 receiver
          |
       processors
          |
     storage exporter
          |
          v
     Trace storage
          ^
          |
      Query layer
          |
          | QueryService v3 (gRPC)
          v
   Client / Jaeger UI / tool
~~~

QueryService does not read directly from the SDK or from the OTLP receiver. It queries data already committed by the storage backend. Consequently, queryability depends on storage writes succeeding, indexes being ready, and the backend query implementation supporting the required filter conditions.

In a deployment, the Query service may be exposed via a dedicated gRPC listener or bundled inside the same Jaeger process depending on packaging. Addresses, ports, TLS, and exposed RPCs must be obtained from the running Jaeger v2 distribution configuration; do not infer endpoints solely from the service name.

## 2. How QueryService v3 Differs from OTLP TraceService

Both interfaces can use gRPC, but they handle opposite directions of data flow:

| Characteristic | OTLP TraceService | QueryService v3 |
|---|---|---|
| Purpose | Send traces into the system | Read and search stored traces |
| Role | Ingest/write path | Query/read path |
| Typical callers | OpenTelemetry SDK, agent, Collector | Jaeger UI, CLI, investigation apps, integration services |
| Primary payload | Export request containing trace data | Query request and response containing query results |
| Common errors | Receiver rejection, full queue, exporter error | Invalid query conditions, timeout, storage error, or no results |
| Performance to monitor | Ingest throughput, queue depth, export latency | Query latency, search cost, storage reads, and result size |

Do not send traces using QueryService or use the OTLP Export API to search traces by service and time range. Using protobuf in both places does not make the two contracts interchangeable.

QueryService v3 uses an OTLP-based data model for trace payloads. This means OpenTelemetry's ResourceSpans, ScopeSpans, and Span concepts form the foundation for representing returned data. It does not mean QueryService is the OTLP Export RPC.

## 3. OTLP Data Model: From TracesData to Span

The OTLP trace model organizes data across multiple layers:

~~~text
TracesData
  └── ResourceSpans
        ├── Resource
        │     └── attributes
        └── ScopeSpans
              ├── InstrumentationScope
              └── Span[]
                    ├── trace_id
                    ├── span_id
                    ├── parent_span_id
                    ├── name / kind
                    ├── start_time / end_time
                    ├── attributes
                    ├── events
                    ├── links
                    └── status
~~~

Each layer carries a specific kind of context:

- TracesData is the top-level container for trace data.
- ResourceSpans groups spans by Resource, typically describing the service, process, container, or environment emitting telemetry.
- Resource holds attributes such as service.name, service.version, deployment.environment.name, or Kubernetes metadata.
- ScopeSpans groups spans by Instrumentation Scope, meaning the library or scope that produced the telemetry.
- InstrumentationScope may contain the name, version, and attributes of the instrumentation library.
- Span describes a concrete operation, its execution timing, relationships to other spans, and metadata.

A trace can contain multiple ResourceSpans because a request crosses multiple services. A ResourceSpans can contain multiple ScopeSpans if several instrumentation libraries produce spans for the same resource. Do not assume a trace always corresponds to exactly one resource or one scope.

## 4. Key Fields of an OTLP Span

A Span is the central unit when analyzing a trace. An OTLP span has the following key fields:

| Field | Type/Meaning | Usage |
|---|---|---|
| trace_id | 16-byte array | Groups spans belonging to the same trace |
| span_id | 8-byte array | Identifies the span |
| parent_span_id | 8-byte array, may be empty | Identifies the parent span |
| trace_state | W3C Trace Context state string | Propagates vendor-specific trace state |
| name | Operation name | Displays the operation |
| kind | SpanKind enum | Distinguishes SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER |
| start_time_unix_nano | Nanosecond timestamp | Start time |
| end_time_unix_nano | Nanosecond timestamp | End time |
| attributes | List of KeyValue | HTTP, database, messaging, and business metadata |
| events | Timestamped events within the span | Exceptions, retries, or internal milestones |
| links | Links to other spans | Connects asynchronous work or non-parent-child relationships |
| status | Status code and message | OK, ERROR, or UNSET |
| flags | Trace/span flags | Information such as sampling flags per OTLP semantics |

Trace ID and span ID are transmitted as bytes in protobuf. When displayed in URLs or UIs, they are commonly represented as hexadecimal strings. Clients must convert formats properly according to the proto contract; do not pass hex strings into bytes fields without encoding them into a byte array.

OTLP timestamps use nanoseconds since the Unix epoch. Converting them to milliseconds or floating-point numbers too early can lose precision when comparing very short spans or closely spaced events. Keep original timestamp values until the display or calculation layer actually requires conversion.

## 5. How Resource and Instrumentation Scope Affect Queries

Resource describes the entity producing telemetry. For Jaeger, service.name is a key attribute used to group spans by service. Other attributes such as service.version, deployment.environment.name, service.namespace, and Kubernetes metadata help distinguish deployment environments or versions.

Instrumentation Scope describes the library producing spans, such as HTTP instrumentation, database instrumentation, or an application's custom tracing library. Scope name/version is useful when investigating regressions caused by upgrading an agent or instrumentation library.

Conceptual data structure example:

~~~yaml
resource:
  attributes:
    service.name: checkout-api
    service.version: 2.4.1
    deployment.environment.name: production
scope:
  name: io.opentelemetry.http
  version: 1.x
span:
  name: POST /orders
  kind: SERVER
  status: OK
~~~

This is an illustrative representation to explain the data layers, not the YAML schema of QueryService. In protobuf, Resource, InstrumentationScope, and Span are distinct messages with types defined in the OTLP proto.

If service.name is unstable or missing, query results by service may become fragmented or incomplete. Standardize resource attributes at the instrumentation source or Collector before writing to storage.

## 6. Common Query Operation Groups

A QueryService typically needs to support multiple operation groups. Exact RPC names, request/response messages, and specific capabilities must be taken from the proto descriptor of the deployed Jaeger v2 version; do not guess method names based on another version's API.

Common operation groups include:

- **Get trace by ID:** returns a specific trace along with its stored spans.
- **Find traces:** filters by service, operation, time range, duration, or tags/attributes supported by the backend.
- **List services:** returns services present in the data scope observable by the query backend.
- **List operations:** returns operations corresponding to a selected service.
- **Dependency information:** provides service relationship data if the deployment includes the relevant dependency component and data.
- **Additional queries:** depending on the version, specialized statistics or query capabilities may exist.

Not every deployment exposes every feature group. Some APIs may be restricted by the storage backend, query extension, or feature flags. Read the proto/API reference of the exact release and verify which services are registered on the gRPC server.

## 7. Querying a Trace by ID

Querying by trace ID is the most direct investigation path when you already have an ID from logs, metric exemplars, tickets, or request context. The client must:

1. Normalize the trace ID to the proper length and encoding.
2. Send the request to the correct QueryService endpoint.
3. Handle the case where the trace does not exist or has passed retention.
4. Verify the response contains the expected ResourceSpans and Spans.
5. Reconstruct parent-child relationships using span_id and parent_span_id.
6. Inspect status, attributes, events, links, and timestamps.

Do not assume a valid trace ID always returns a trace. Data may not be written yet, may have been dropped by sampling or filters, may have expired retention, or the query may point to a different storage instance. An empty response must be distinguished from a query error and a backend error.

When receiving a response with multiple ResourceSpans, the client should collect spans by trace_id and not assume element order in protobuf matches timeline order. Sort by start_time_unix_nano when displaying and use parent_span_id to build the tree.

## 8. Searching Traces by Criteria

Search queries typically combine several criteria:

- Service name.
- Operation name.
- Start time window or time range when the trace was observed.
- Minimum/maximum duration.
- Indexed tags or attributes.
- Status or error-related conditions if supported by the API/backend.

A query needs a narrow enough time range to reduce storage cost. When hunting for error traces in production, start with service, operation, and time range; then broaden criteria if no data is found.

Not every attribute in OTLP can be used as a search criterion. A backend may index only a subset of fields or require specific data types. There is a difference between an attribute stored inside a span and an attribute supported for search. QueryService should return an error or no results per contract when a condition is unsupported; clients should not assume all tags are searchable.

## 9. Pagination, Result Limits, and Timeouts

Searches can return large numbers of traces. Clients should use pagination or result limits when provided by the API contract. Avoid loading an entire large result set into memory when the goal is only to inspect a few representative traces.

Principles:

- Choose a small time range first and expand gradually.
- Limit the number of returned traces as needed.
- Use pagination tokens/continuation tokens strictly per contract if available.
- Keep filters consistent across pages.
- Set deadlines appropriate for query complexity.
- Cancel requests when users leave the screen or results are no longer needed.
- Handle partial results if the API defines partial response semantics.
- Do not fabricate page tokens or infer offsets if the API does not support them.

A gRPC deadline is the time limit for an RPC. Too short a deadline causes slow storage queries to cancel; too long a deadline can hold connections and resources while the backend is overloaded. Distinguish client deadlines from timeouts at the query service and storage backend.

## 10. gRPC Contract and Protobuf Compatibility

gRPC defines services, RPC methods, and message types using Protocol Buffers. Clients are generated from the matching proto or use dynamic descriptors if the server supports reflection. To avoid compatibility issues:

- Use a proto/API version matching the Jaeger v2 release.
- Never alter field numbers in protos on your own.
- Never reuse deleted field numbers; mark them reserved per protobuf rules.
- Add new fields in a backward-compatible manner.
- Do not assume older clients fully understand new enum values.
- Check optional/presence semantics instead of treating default values as explicitly sent fields.
- Verify package names and service names in the descriptor.
- Pin the generated client version and record the server version.

Protobuf generally allows older clients to ignore unfamiliar new fields, yet that does not guarantee application semantics remain intact. For example, an older client might ignore a new status or a new span kind. Run contract tests between client and server before upgrading.

## 11. Connecting to and Discovering the gRPC Service

If gRPC reflection is enabled, tools such as grpcurl can list services and describe methods:

~~~bash
grpcurl -plaintext query.example:PORT list
grpcurl -plaintext query.example:PORT describe
~~~

These commands only illustrate discovery in a test environment. Replace query.example:PORT with the actual endpoint; do not use plaintext for production connections. Reflection may be disabled for security reasons, in which case use proto descriptors or a generated client for the exact release.

With TLS, clients must configure CA certificates and hostname verification. With mTLS, matching certificates and private keys are required. Do not skip certificate verification just to make a test command work. If QueryService sits behind a load balancer or service mesh, check HTTP/2 support, idle timeouts, connection draining, and gRPC routing.

## 12. Error Handling in gRPC Clients

Clients should handle status codes semantically rather than lumping all errors into one bucket:

| gRPC Status | Common Meaning | Client Action |
|---|---|---|
| INVALID_ARGUMENT | Malformed request or invalid parameters | Check trace ID, time range, filters, and proto fields |
| NOT_FOUND | Requested resource/trace does not exist | Check ID, retention, and storage scope |
| UNAUTHENTICATED | Missing or invalid credentials | Check token, certificate, and credentials |
| PERMISSION_DENIED | Authenticated but insufficient permissions | Check authorization policy |
| DEADLINE_EXCEEDED | RPC exceeded deadline | Narrow query, check storage latency, or adjust deadline |
| UNAVAILABLE | Service or dependency temporarily unavailable | Retry with backoff if the read operation is safe |
| RESOURCE_EXHAUSTED | Quota or resource limit exhausted | Reduce concurrency/page size or check rate limits |
| INTERNAL | Internal service error | Record correlation context and inspect server logs |

Retrying read queries is generally safer than retrying writes, but still requires retry caps and jitter. Do not continuously retry a heavy query while storage is overloaded; doing so can worsen the outage.

## 13. The OTLP Model Preserves Span Semantics

Relying on the OTLP data model lets QueryService represent parts of a trace beyond a simple operation-name and duration pair:

- Resource attributes preserve service identity and environment.
- Instrumentation Scope preserves information about the library that created the span.
- Span kind distinguishes incoming requests, outgoing calls, and internal work.
- Events record significant milestones within a span's lifecycle.
- Links represent relationships between spans that are not parent-child.
- Status distinguishes unset, successful, and failed outcomes.
- Trace state and flags retain context propagation details per OpenTelemetry semantics.

When passing data through QueryService, clients should preserve these fields if deep analysis is needed. Displaying only name and duration can strip context about services, instrumentation, exceptions, messaging, or asynchronous relationships.

## 14. Handling Incomplete Data and Sampling

QueryService can only return data that Jaeger received and storage retained. A trace may be missing spans because:

- Head sampling dropped the trace before export.
- Tail sampling or filters dropped traces/spans in the Collector.
- Exporter queues filled up or retries expired.
- A service was uninstrumented or context propagation broke.
- A consumer/receiver failed to receive full batches.
- Retention deleted older traces.
- The query backend only returned data matching search criteria or result limits.

Do not treat a response with few spans as conclusive proof that the application only produced that many spans. Check sampling decisions, Collector metrics, exporter failures, and expected span counts. If a trace was intentionally sampled out, QueryService returns what is stored and cannot reconstruct discarded parts.

## 15. Securing QueryService

The Query API can return sensitive information embedded in attributes, events, or resource metadata. Both the transport and the returned data must be protected:

- Use TLS for the gRPC endpoint.
- Enable authentication and authorization supported by the deployment.
- Restrict query permissions by environment, tenant, or service group if required.
- Do not expose QueryService directly to the Internet without appropriate protective layers.
- Limit request size, concurrency, query range, and result size.
- Audit queries or access to sensitive data where needed.
- Redact sensitive data at instrumentation/Collector stages before storage.
- Never log access tokens or sensitive payloads in client logs.

TLS protects data in transit but does not replace authorization. A client allowed to connect must still be restricted in which traces it is permitted to read.

## 16. Observing QueryService Itself

QueryService should also be monitored as a production component. Signals to track include:

| Group | Metrics or Logs | Meaning |
|---|---|---|
| Traffic | RPC requests/s by method | Shows API usage levels |
| Latency | p50, p95, p99 by method | Detects slow queries |
| Errors | Status codes, error rate | Distinguishes client, backend, and service errors |
| Concurrency | In-flight RPCs, active connections | Detects overload |
| Storage | Query latency, timeouts, rejected requests | Identifies backend bottlenecks |
| Results | Returned trace/span counts, response bytes | Detects overly broad queries |
| Runtime | CPU, memory, goroutines, restarts | Tracks process health |

Metric names depend on the Jaeger v2 distribution and telemetry configuration. Inspect actual metric endpoints/logs in your environment to confirm names and units. If the query service is overloaded, examine request counts, time range widths, page sizes, and the storage backend rather than just adding CPU.

## 17. Example Investigation Workflow with QueryService

Suppose metrics dashboards show p95 latency and error rate rising for checkout-api during a time window. A query workflow might be:

1. Identify the service, operation, and time range from the dashboard.
2. Use QueryService search to find a representative group of traces matching API-supported criteria.
3. Extract the trace ID of a failed or slow trace.
4. Call the get-trace-by-ID operation.
5. Read ResourceSpans to identify service/version/environment.
6. Traverse ScopeSpans and Spans to build the tree, timeline, statuses, and links.
7. Locate spans with high duration or ERROR status.
8. Correlate the trace ID with logs and metrics.
9. If spans are missing from the response, inspect sampling and the Collector pipeline.
10. Record query filters, timestamps, trace IDs, and investigation findings.

This workflow separates high-level detection via metrics from detailed inspection via traces. QueryService is the trace-reading interface; it does not replace a metrics backend or logging system.

## 18. Common Mistakes When Integrating QueryService v3

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Client reaches gRPC but QueryService is not found | Wrong package/service name or endpoint does not expose service | Inspect proto descriptor and gRPC listener for the exact release |
| QueryService returns empty traces | Trace not yet ingested, dropped by sampling/filter, or expired retention | Check trace ID, Collector, and storage |
| Old client parses incomplete data | Proto version mismatch or ignored new fields/enums | Sync generated client with server release |
| Service filter returns incomplete results | Unstandardized Resource service.name or different backend index | Check resource attributes and query capabilities |
| Tag filter does not work | Attribute not indexed or unsupported data type | Verify storage mapping and search criteria |
| Query timeout | Broad time range, slow storage, or high concurrency | Narrow filters, paginate, and check backend latency |
| Trace displays out of order | Client relies on protobuf order instead of timestamps | Sort by start_time_unix_nano |
| Broken parent-child tree | Missing spans or buggy client tree builder | Check trace_id, span_id, parent_span_id, and links |
| gRPC reflection does not work | Reflection disabled | Use proto descriptor or generated client |
| TLS handshake fails | Wrong CA, hostname, or mTLS credentials | Check trust chain and endpoint identity |

## 19. Best Practices

- Distinguish OTLP TraceService ingest from QueryService v3 read/query.
- Use the proto/API contract matching your Jaeger v2 release; do not infer RPC names from another version.
- Preserve OTLP ResourceSpans, ScopeSpans, and Spans when clients require deep analysis.
- Standardize service.name and resource attributes at the instrumentation source.
- Handle trace_id/span_id byte encoding properly and preserve nanosecond timestamps.
- Reconstruct relationships using parent_span_id and links; do not rely on response element order.
- Narrow time ranges, enforce result limits, and use pagination when supported by the contract.
- Set sensible gRPC deadlines and retry reads with backoff.
- Verify an attribute is indexed before using it as a search filter.
- Enforce TLS, authentication, authorization, and query resource limits.
- Monitor latency and error rates by RPC method and storage backend.
- When traces are missing spans, check sampling, exporters, retention, and context propagation.
- Verify gRPC endpoints, packages, services, and features against your deployed Jaeger v2 distribution.

## 20. Summary

QueryService v3 over gRPC is Jaeger's trace-reading interface; OTLP TraceService is the ingest interface. Both interfaces can use gRPC/protobuf and share the OpenTelemetry data model, yet they serve different contracts and goals. The OTLP model organizes data into TracesData, ResourceSpans, ScopeSpans, and Spans; each span holds trace ID, span ID, parent relationship, timestamps, kind, attributes, events, links, and status.

When integrating a client, use the matching proto version, handle byte IDs and nanosecond timestamps accurately, bound queries and paginate per contract, and protect gRPC with TLS and authorization. QueryService only returns data that has been ingested and stored; sampling, filters, exporter failures, and retention can leave traces incomplete or absent. Understanding the OTLP model and read/write boundaries helps build correct query clients, reliable investigations, and avoids confusing ingested data with queryable data.