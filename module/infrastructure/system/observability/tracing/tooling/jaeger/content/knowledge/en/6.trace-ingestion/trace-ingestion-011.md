# Evaluating Invalid Data, Oversized Spans, and Rejected Requests

Jaeger v2 ingests traces through an OpenTelemetry Collector-based pipeline. An OTLP request can be rejected at the network layer, during receiver payload decoding, inside a processor, when the exporter writes to storage, or at an intermediate gateway between the application and Jaeger. Consequently, failing to find a trace in the Jaeger UI does not prove data was lost inside storage.

When investigating, distinguish three cases: **invalid data** that violates trace structure or rules; **oversized data** exceeding request, span, or backend limits; and **rejected requests** blocked by receivers, proxies, processors, exporters, or storage. Each has distinct symptoms and remedies. This article explains how to identify them, measure sizes, interpret OTLP responses, and locate rejection points in a Jaeger v2 pipeline.

## 1. Path of an OTLP Request and Possible Rejection Points

A trace export request typically traverses the following stages:

~~~text
Application / OpenTelemetry SDK
          |
          v
SDK Exporter
          |
          v
Ingress / proxy / load balancer (if any)
          |
          v
Jaeger v2 - OTLP receiver
          |
          v
Collector processors
          |
          v
Storage exporter
          |
          v
Trace storage
          |
          v
Jaeger Query / UI
~~~

Each stage can produce a different failure mode:

| Checkpoint | Common Causes | Evidence to Collect |
|---|---|---|
| SDK/exporter | Span not created, dropped by sampler, full exporter queue, or serialization error | App logs, SDK exporter metrics, sampling config |
| Proxy/Ingress | Wrong endpoint, timeout, body size limit, TLS, or auth failure | HTTP status, proxy access/error logs, request size |
| OTLP receiver | Undecodable payload, protocol mismatch, oversized message/body | OTLP response, receiver logs and metrics |
| Processor | Filter drops span, memory limiter refuses data, or processor error | Pipeline config, processor metrics and logs |
| Storage exporter | Backend unavailable, auth error, timeout, or write limits | Exporter send errors, retries, storage client logs |
| Storage | Oversized document/span, capacity or index limit, write failure | Backend logs, write rejections, disk and index health |
| Query/UI | Data written but not yet indexed, outside time range, or wrong search criteria | Trace ID, query response, index and retention |

An application may receive a success response at one stage while data still never reaches the UI. For instance, the receiver may accept the request while a processor filters spans, or the Collector may enqueue/forward cleanly while the storage exporter fails downstream. Follow the same trace ID or correlation details across every tier.

## 2. Identifying Invalid Trace Data

OTLP uses Protobuf or JSON mapping to represent OpenTelemetry data. First, the receiver must decode the payload per the protocol. Next, the data must conform to the trace model, and downstream components must accept the supplied values.

### Trace ID and Span ID

Trace ID identifies the trace; span ID identifies a span within it. Under the OpenTelemetry data model:

- Trace ID must be 16 bytes and cannot be all-zero bytes.
- Span ID must be 8 bytes and cannot be all-zero bytes.
- Parent span ID, when present, must be valid length; root spans have no parent.
- Spans belonging to the same trace must share the same trace ID.

If custom instrumentation generates wrong-length IDs, emits all-zero IDs, or drops context across service boundaries, traces may be rejected, split into separate traces, or become uncorrelatable. Using standard OpenTelemetry SDKs generally prevents ID formatting mistakes.

### Timestamps and Time Relationships

Spans carry start and end timestamps. Timestamps must match OTLP units and formatting; in Protobuf, time fields use Unix time in nanoseconds. If an application converts milliseconds to nanoseconds using the wrong multiplier, timestamps can fall outside search windows or produce invalid durations.

Verify:

- End time is not earlier than start time.
- Clocks across hosts are synchronized.
- Milliseconds, microseconds, and nanoseconds are never confused.
- Timestamps do not overflow or reset to 0 from conversion bugs.

Clock skew across hosts can make span ordering look nonsensical even when requests succeeded. That is a data quality and trace analysis issue rather than a transport failure.

### Span Kind, Status, and Attribute Structure

Span kind must be a valid OpenTelemetry enum value such as INTERNAL, SERVER, CLIENT, PRODUCER, or CONSUMER. Status describes operation outcome and does not substitute for span kind. Attributes are key/value pairs using OTLP-supported AnyValue types; events and links likewise follow strict schemas.

Common instrumentation mistakes:

- Setting an attribute value to an invalid type, such as passing an arbitrary object instead of a valid AnyValue.
- Serializing JSON into a field expecting a different type or sending malformed binary payloads.
- Creating events or links lacking required identifying fields.
- Using inconsistent attribute names that break queries.
- Emitting spans with blank names or missing resource attributes due to incomplete instrumentation config.

Not every attribute deviating from semantic conventions causes request rejection. Many simply hinder search or analysis. Separate OTLP structural errors from naming conventions, data quality, and filtering policies.

### Resource and Instrumentation Scope

Resource describes the telemetry source, typically carrying attributes like service.name, service.namespace, service.instance.id, and deployment.environment.name. Instrumentation scope identifies the library emitting spans. Misconfigured resources can file traces under the wrong service or misgroup them in Jaeger. This is usually a metadata labeling issue rather than transport-level invalid data.

When investigating, inspect both resource attributes and span attributes. Do not search solely by service name without checking trace ID, as the actual service name may differ from expectations.

## 3. Oversized Spans and Oversized Requests Are Separate Limits

A span can accumulate many attributes, long attribute values, events, or links. Meanwhile, OTLP usually sends multiple spans inside one Export request. Therefore, distinguish:

1. **Single span size:** serialized byte size of an individual span.
2. **OTLP request size:** total bytes across all resources, scopes, spans, and metadata in a batch.
3. **Body size post-proxy or post-decompression:** may differ from wire payload size.
4. **Storage record size:** the backend may impose its own document, field, index, or payload caps.

A request can exceed limits by bundling too many small spans, even if every span looks normal. Conversely, a single span carrying a massive stack trace or payload can break limits on its own. Reducing batch size fixes multi-span request limits, but cannot shrink a single oversized span.

### Fields That Commonly Bloat Spans

- Attributes containing full request/response bodies or serialized objects.
- Deep stack traces, huge exception messages, or repetitive debug dumps.
- Excessive attribute counts with long string values.
- Large numbers of events or links.
- Baggage or metadata duplicated across every child span.
- Recording full SQL statements, GraphQL queries, parameterized URLs, or user details inside spans.

Never embed full business payloads in traces. Tracing captures execution flow and diagnostics; storing bulky payloads inflates network, memory, storage, and query costs while risking exposure of sensitive data.

## 4. Where Size Limits Live

No single global limit governs the entire pipeline. Effective capacity equals the lowest limit along the request path:

| Component | Potential Limit | Where to Inspect |
|---|---|---|
| SDK/exporter | Batch queue, memory limit, timeout, and client request size | SDK config, exporter logs and metrics |
| gRPC receiver | Maximum receive message size | OTLP receiver config and gRPC errors |
| HTTP receiver | Maximum request body size | OTLP receiver config and HTTP responses |
| Ingress/proxy | Body size, header size, timeout, buffering | Ingress annotations/config and proxy logs |
| Service mesh/gateway | Request limit, timeout, retry, protocol translation | Route policies, sidecar logs and telemetry |
| Processor | Memory, batch limits, or filter logic | Memory limiter, batch/filter config and metrics |
| Kafka (if present) | Message/batch size and broker/topic policy | Producer, broker, and consumer configs |
| Storage exporter/backend | Document, field, request, or bulk write size | Exporter config and backend rejection logs |

In the OpenTelemetry Collector's OTLP receiver, gRPC settings provide a maximum receive message size field and HTTP settings can specify a request body limit. Exact field names and schemas must be checked against the component version inside your running Jaeger v2 image. A proxy sitting in front of the receiver may enforce a lower limit, meaning raising Jaeger's limit alone will not resolve the failure.

gRPC/HTTP message limits normally apply to the **entire request**, not individual spans. Storage limits may apply per document or per write batch. Do not confuse these request caps with the Collector's memory limiter.

## 5. Distinguishing Memory Limiter, Batching, and Size Limits

Three mechanisms frequently get conflated:

| Mechanism | Purpose | What It Does Not Fix |
|---|---|---|
| Memory limiter | Keeps Collector RAM within bounds to prevent OOM | Does not truncate oversized attributes or make invalid spans valid |
| Batch processor | Groups telemetry items to cut overhead and tune batch sizes | Does not split a single huge span or guarantee requests stay under transport caps |
| Receiver message/body limit | Blocks requests exceeding allowed byte sizes before or during decode | Does not bound individual attributes or storage document limits |

For example, if one request holds 5,000 tiny spans and trips the gRPC receive limit, shrinking the SDK batch splits it into smaller requests. Yet if one span carries a 20 MB JSON attribute, reducing batch size to one span still leaves that span oversized. You must drop or truncate the attribute where the data is produced.

The memory limiter is a resource safeguard, not a data sanitizer. When it refuses telemetry due to memory pressure, inspect receiver/exporter metrics and logs to locate the bottleneck. Raising memory limits without shrinking payloads or controlling ingestion rate merely postpones OOM.

## 6. OTLP Responses: Full Errors and Partial Success

Look beyond HTTP or gRPC status codes. OTLP can signal partial success inside a trace export response. When a subset of spans is rejected, the response may contain:

- The rejected span count in `rejected_spans`.
- An explanation in `error_message`.

During partial success, transport status still indicates the request was processed. Exporters must therefore never treat every success status as proof that all spans were accepted. Clients must also avoid automatically retrying the entire request upon partial success, since retrying duplicates already accepted spans.

If the entire request cannot be processed, the receiver or proxy returns a transport error instead of partial success. Specific codes depend on protocol and component:

| Indicator | Likely Meaning | Next Step |
|---|---|---|
| HTTP 400 | Invalid payload or request, wrong content type, or parse failure | Read response body and receiver logs |
| HTTP 413 | Request body exceeds receiver or proxy limit | Compare body size against every tier's limit |
| HTTP 429 | Rate-limited or quota exceeded | Check rate limits, retry policies, and backpressure |
| HTTP 5xx | Server, upstream, or exporter/storage error depending on responder | Determine whether proxy or Jaeger generated the response |
| gRPC INVALID_ARGUMENT | Invalid request or schema violation | Inspect payload and receiver logs |
| gRPC RESOURCE_EXHAUSTED | Resource/quota exhausted or message size exceeded | Check message size, memory, and quotas |
| gRPC UNAVAILABLE | Receiver or upstream temporarily unavailable | Check health, network, and retries |
| Response with partial_success | Subset of spans rejected | Read rejected_spans and error_message; identify dropped spans |

These codes are common diagnostic indicators, not a rigid mapping for every Jaeger v2 deployment. A reverse proxy can originate HTTP 413 or 502; receivers can emit different codes depending on the fault. Always capture the target endpoint, protocol, status, response body, and logs from the component that actually generated the response.

## 7. Configuring Limits on the OTLP Receiver

The following example shows request limits on the receiver and memory protection on a trace pipeline. Verify exact field names against the OTLP receiver and memory limiter versions in your Jaeger v2 image.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
      http:
        endpoint: 0.0.0.0:4318
        max_request_body_size: 16777216

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 512
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Here, gRPC and HTTP limits guard the receiver; memory limiter caps process RAM; batch controls span grouping before export. The primary backend must be defined in a matching storage extension. This illustrates layered configuration rather than a complete production file.

When adjusting limits:

1. Record current values and configuration hashes.
2. Pinpoint which limit rejects requests using status codes, logs, or metrics.
3. Raise the limit deliberately at the exact bottleneck layer, provided payloads are valid and resources permit.
4. Check proxy/Ingress, receiver, exporter, and storage for compatible thresholds.
5. Test with representative traffic while monitoring memory and latency.
6. Record before/after results and decide whether to keep the change.

Never raise every limit simultaneously. Doing so hides which tier caused failures and elevates the risk of OOM or storage overload.

## 8. Shrinking Span Sizes at the Source

Sustainable fixes usually start in instrumentation:

- Record only attributes useful for querying and diagnostics.
- Replace request/response bodies with byte size, content type, status, or a correlation ID.
- Truncate exception message and stack trace lengths where framework settings allow.
- Avoid duplicating large metadata blocks across every child span.
- Never attach tokens, cookies, authorization headers, personal data, or secrets to spans.
- Use events for key milestones instead of stuffing repeated snapshots into attributes.
- For large payloads, store data in a dedicated system and place only a safe reference ID on the trace.

For example, instead of attaching an entire request body:

~~~text
Avoid:
http.request.body = full order JSON payload

Consider instead:
http.request.body.size = 18432
order.type = "standard"
order.id_hash = "approved hash"
~~~

Only use hashes or identifiers after evaluating reversibility and data governance policies. Hashing a low-entropy input domain can still be brute-forced. Never put sensitive data into traces merely because it was encrypted or hashed without proper review.

If attributes must be truncated, do so before export or via transform/attributes processors verified in your Collector build. Do not assume every processor can truncate strings, cap event counts, or mutate every AnyValue type. Test on sample payloads and inspect converted traces.

## 9. Distinguishing Rejections from Filtering and Sampling

A span missing from Jaeger may have been dropped intentionally, never sent, or rejected:

| Scenario | Indicator | How to Verify |
|---|---|---|
| Head sampling drops trace | SDK never exports the trace | Check sampler and sampled flag |
| Filter processor drops span | Receiver ingests data but pipeline drops per rules | Check filter config and processor metrics |
| Receiver rejects request | HTTP/gRPC error or receiver refusal metric | Check response and receiver logs |
| Partial success | Response shows rejected_spans greater than 0 | Record error_message and rejected span count |
| Exporter/storage failure | Receiver ingests yet exporter send failures rise | Check exporter retries and backend logs |
| Query misses trace | Data may exist outside query criteria | Query by trace ID, service, and wider time range |

Sampling is an intentional trace selection policy; rejection is a failed processing outcome or limit breach. Do not increase sampling rates to fix payload errors, nor raise request size limits to bypass a filter intentionally dropping spans.

## 10. Workflow to Reproduce Oversized Span Errors

To isolate the threshold and failing tier, run a controlled test:

1. Start with a small, known-valid trace and confirm it appears in Jaeger.
2. Keep image, receiver, storage, endpoint, and generator constant.
3. Grow one factor incrementally, such as a single attribute length or event count.
4. Record OTLP request bytes, span count, status, and response body.
5. Repeat until rejections begin.
6. If a single-span batch fails, investigate span size and receiver/storage limits.
7. If one span succeeds while multi-span batches fail, investigate request size, proxies, and batch limits.
8. If the receiver accepts while storage export fails, hold the payload constant and inspect backend rejections.

Do not estimate OTLP payload sizes solely from JSON character counts. Protobuf encoding has its own overhead; compression alters wire size; shared resource/scope metadata behaves differently depending on encoding. Measure actual serialized bytes under the exact transport protocol in use to determine accurate thresholds.

A test log table should capture:

| Run | Span Count | Request Size | Largest Span Size | Status / Partial Success | Rejected Spans | Jaeger Outcome |
|---|---:|---:|---:|---|---:|---|
| A | 1 | Record measurement | Record measurement | Record response | Record measurement | PASS/FAIL |
| B | 10 | Record measurement | Record measurement | Record response | Record measurement | PASS/FAIL |
| C | 100 | Record measurement | Record measurement | Record response | Record measurement | PASS/FAIL |

Replace placeholder cells with actual measurements. Never treat hypothetical numbers as universal defaults across different environments.

## 11. Troubleshooting in Kubernetes

In Kubernetes, requests can traverse multiple layers: application, sidecar, service mesh, Ingress/Gateway, Service, and collector pod. Each layer can enforce timeouts, body size limits, connection limits, or retries.

Inspect in order:

1. Confirm the application uses the exact OTLP endpoint, protocol, and TLS settings.
2. Check application exporter logs and exported span counts.
3. Check Ingress/Gateway policies, body size limits, and access logs.
4. Verify the Service routes to healthy Jaeger v2 collector pods.
5. Inspect receiver logs/metrics on the collector and compare against app request counts.
6. Check processor refusals/drops, memory usage, and restarts/OOMKilled events.
7. Check exporter errors, backend logs, and storage capacity.

If a collector pod is OOMKilled, review container memory limits, the memory limiter, and payload size/ingestion rate. Raising Kubernetes memory limits is no substitute for controlling payloads; evaluate concurrent requests and exporter queues as well.

With multiple replicas, inspect every pod. Some pods may pick up a new ConfigMap while others lag behind rollout; load balancers can route requests to stale replicas. Record image digests, config hashes, and pod identities when comparing logs.

## 12. Symptom and Remediation Table

| Symptom | Possible Cause | Priority Action |
|---|---|---|
| HTTP 413 before reaching collector | Ingress or proxy body limit | Inspect access logs and adjust the right limit if payloads are valid |
| gRPC RESOURCE_EXHAUSTED | Oversized message or resource/quota exhaustion | Measure request size; check receiver limits and memory |
| INVALID_ARGUMENT or parse error | OTLP payload violates schema/encoding | Check content type, serializer, trace/span IDs, and payload |
| HTTP/gRPC succeeds yet rejected_spans > 0 | Partial success | Read error_message and identify rejected spans |
| Single span fails to send | Span carries oversized attribute/event/link or hits storage limit | Shrink payload and check storage rejections |
| Multi-span batch rejected while single span passes | Total request exceeds limit | Shrink batch size and inspect proxy/receiver limits |
| Receiver accepts yet storage lacks data | Processor drop or exporter/storage error | Inspect pipeline metrics and exporter/backend logs |
| Data vanishes after restart | Memory storage or non-durable queue | Verify persistence and durability of every queue |
| Only some replicas reject requests | Config/image drift or uneven resources | Compare pod config hashes, image digests, and resource usage |
| Trace exists in storage yet unsearchable | Query time range, service name, index, or retention | Query by trace ID and inspect backend/query logs |

## 13. Operational Checklist

When investigating a rejected request, record:

- Trace ID, service name, operation, and UTC timestamp.
- OTLP protocol, endpoint, content type, and transport status.
- Response body or gRPC status; note any partial_success, rejected_spans, and error_message.
- Serialized request size and span count in the batch.
- Largest span size, attribute count, events, and links.
- Image digest, receiver config, proxy/Ingress limits, and processor pipeline.
- Memory usage, queue size, exporter failures, and pod restart/OOM events.
- Storage backend, write rejections, and query outcome.

Change only one limit or payload factor per test iteration. Afterward, replay the exact scenario and compare status, rejected span count, memory, latency, and trace visibility in Jaeger. Save before/after configurations so you can roll back if raising limits drives excessive resource consumption.

## 14. Conclusion

Invalid data, oversized spans, and rejected requests are distinct failure modes, even though all three can hide traces from Jaeger. Pinpoint the first layer rejecting data via OTLP responses, logs, and metrics across receivers, processors, exporters, proxies, and storage. Always inspect partial success instead of relying solely on HTTP/gRPC success codes.

For oversized requests, measure single span size separately from full batch size; inspect limits at the SDK, receiver, proxy, Kafka if used, and storage. Memory limiters protect processes, batching adjusts telemetry grouping, and oversized attributes/events must be trimmed at instrumentation or in appropriate processors. Raise limits only after confirming valid payloads, sufficient resources, and aligned configurations across every layer on the path.
