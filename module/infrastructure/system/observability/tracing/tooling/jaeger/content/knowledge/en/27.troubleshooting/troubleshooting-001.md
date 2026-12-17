# Scoping Along the SDK–Network–Receiver–Pipeline–Storage–Query–UI Chain

When a trace does not appear in Jaeger, simply looking at the UI is usually not enough to identify the fault. The trace may not have been created by the SDK, the exporter may have failed to send it, the request may have been blocked on the network, the receiver may have rejected it, the Collector pipeline may have dropped the data, storage may have failed to write it, the Query Service may be reading from the wrong backend, or the UI may not be rendering the response properly. You need to trace the path of telemetry from the application to the screen, verifying each hop using a controllable trace ID.

This guide establishes a scoping workflow for Jaeger v2 along the chain **SDK → network → receiver → pipeline → storage → query → UI**. Each hop has a success signal, evidence to collect, common faults, and next inspection steps. The goal is to find the first hop where data stops moving forward, rather than changing multiple configurations simultaneously and losing track of the root cause.

Jaeger v2 uses a component model based on the OpenTelemetry Collector. Receivers, processors, exporters, extensions, storage, and how the Query Service is exposed may vary by distribution, build version, and deployment. Component names, metrics, ports, API paths, and example configurations in this guide must be cross-checked against the running image and config. Do not assume every Jaeger v2 build has the same receivers, exporters, or metric names.

## 1. Looking at the Full Trace Path

A typical path:

~~~text
Application
  |
  | OpenTelemetry SDK
  | create spans, propagate context
  v
SDK exporter / local batch
  |
  | OTLP gRPC or OTLP HTTP
  v
Network / DNS / TLS / proxy / service
  |
  v
Jaeger v2 OTLP receiver
  |
  v
Collector pipeline
  | receivers
  | processors
  | exporters
  v
Storage backend
  |
  v
Jaeger Query Service
  |
  | API response
  v
Jaeger UI
~~~

Each hop answers a distinct question:

| Hop | Question to verify | Key evidence |
|---|---|---|
| SDK | Were spans created and exported? | SDK diagnostics, exporter result, local span count |
| Network | Did the request reach the right receiver? | DNS, TCP, TLS, proxy/service logs |
| Receiver | Was the OTLP payload received? | Receiver accepted/refused, protocol response |
| Pipeline | Did spans pass through processors and exporters? | Pipeline metrics, drop/error counters, component logs |
| Storage | Was the trace durably written? | Write success/failure, backend health, trace lookup |
| Query | Is Query Service reading the right storage and returning the trace? | API status/body, query logs, backend config |
| UI | Did the browser call the API and render the response properly? | Browser network, console, selected time range/filter |

The first failure on the chain is usually where you need to act. For example, if the receiver sees no requests, changing index mappings will not help; if the API returns the complete trace but the UI does not show it, increasing the SDK exporter queue will not solve the problem.

## 2. Using a Canary Trace ID as an Anchor

A deterministic trace ID makes it easier to compare evidence across systems. Generate an identifiable test request and record the trace ID, UTC timestamp, service name, operation, and environment. If the application does not allow specifying a trace ID, capture the ID from logs or the response context after the request runs.

A useful canary should:

- Be sent over the same SDK/exporter and network path as the traffic under investigation.
- Have a clear `service.name` and environment.
- Have a root span along with at least one child span to verify parent-child relationships.
- Have a safe, easily identifiable attribute, for example `diagnostic.run_id`.
- Use synthetic data containing no customer data or secrets.
- Be sent at a low, bounded frequency with a known sampling policy.
- Be queryable back by trace ID.

Example application log:

~~~text
event=trace_canary
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
service.name=checkout-api
environment=staging
diagnostic.run_id=canary-2026-12-09-001
timestamp=2026-12-09T03:15:00Z
~~~

The trace ID above is an illustrative value only. When practicing, use a real ID generated from a test environment request.

### Record UTC Timestamps

Record the timestamps when:

1. The request starts.
2. The SDK finishes the root span or flushes the batch.
3. The Collector receives the request.
4. The exporter publishes/writes successfully.
5. Storage confirms the write.
6. The Query API first returns the trace.
7. The UI displays the trace.

These timestamps help measure ingestion delay and pinpoint the hop causing latency. Synchronize clocks across the application, collector, broker, and storage; if clocks drift, log correlation can lead to false conclusions.

## 3. Quick Scoping Workflow

When receiving a report of “trace not visible in Jaeger”, proceed in order:

1. Confirm the trace ID, service, environment, and time range.
2. Verify that the SDK creates spans and the exporter attempts to send them.
3. Check DNS, routes, ports, TLS, and proxies from the exact workload.
4. Check whether the receiver receives requests and what protocol errors it returns.
5. Check each processor and exporter in the pipeline.
6. Check storage writes, backend health, and persisted data.
7. Call the Query API directly with the proper endpoint and auth.
8. If the API returns the trace, check browser network and UI filters.
9. Compare a successful canary trace against the failing trace.
10. Only modify configuration at the hop with proven error evidence; re-run the canary after the change.

Do not start by restarting the entire stack. Restarting can clear temporary logs, alter queues/offsets, and mask the symptoms of the initial fault.

## 4. Classifying Symptoms Before Investigating

| Symptom | First suspect group |
|---|---|
| No spans in application logs | Instrumentation or SDK sampling |
| Spans present in SDK but export errors occur | Exporter, endpoint, auth, or network |
| Collector sees no requests | DNS, route, proxy, listener, or port |
| Receiver reports refused/invalid | Protocol, payload, auth, limits, or receiver config |
| Receiver accepted but pipeline drops | Processor, filter, memory limiter, or routing |
| Exporter fails continuously | Downstream storage/Kafka/network or auth |
| Storage healthy but trace is not queryable | Write path, index/schema, tenant, or time range |
| Query API returns 404/empty | Trace not yet persisted, wrong backend, wrong ID, or query scope |
| Query API returns data but UI is blank | Browser, UI config, filter, API route, or parsing |
| Trace is missing some spans | Sampling, propagation, partial export, or dropped batches |
| Trace appears very late | Queue, retry, Kafka lag, storage indexing, or query delay |

Symptoms only help choose where to start. Always verify with data from the specific trace ID under investigation.

## 5. Hop 1 — Checking the OpenTelemetry SDK

The SDK is where spans are created, attached to context, and handed to the exporter. If the SDK does not create spans, downstream layers cannot recover data that was never sent.

### Verify Instrumentation

Check that:

- The tracer provider is initialized before instrumenting the application.
- Instrumentation libraries are properly registered for the framework/client.
- A root span is created for the request under observation.
- Child spans are created at key downstream operations.
- `service.name` has a stable value.
- Resource attributes accurately reflect the service version and environment.
- Spans end promptly and are not left unclosed due to code paths skipping `End()`.
- Exceptions/statuses are recorded using the appropriate semantics.

If only a root span exists, instrumentation may not cover the database/client or context may not be propagating to downstream libraries. Do not conclude Jaeger dropped spans when the SDK never created them.

### Check Sampling in the SDK

Sampling can decide which spans/traces are recorded or exported. Check:

- Whether the sampler is configured in the SDK or in the Collector.
- Whether a parent-based sampler receives the parent context properly.
- Whether the sampling probability/rule excludes the canary trace.
- Whether both SDK head sampling and downstream tail sampling are active simultaneously.
- Whether sampling decisions are consistent across services.

With head sampling, traces can be dropped before OTLP export. With tail sampling, the Collector needs to receive all relevant data before making a decision; misconfiguration or missing trace affinity can result in incomplete traces. Document the sampling policy clearly in incident notes.

### Check the Exporter and Batch Processor in the SDK

SDKs typically batch spans before exporting. Common issues include:

- Wrong endpoint or a path that does not match the protocol.
- Using OTLP/gRPC while configuring an HTTP URL, or vice versa.
- Export timeout too short.
- Batch queue filling up when downstream is slow.
- Insufficient retry/backoff or process exiting before flushing.
- Shutdown hook failing to call force flush/shutdown per SDK guidance.
- Invalid TLS certificate or token.

Inspect exporter logs and diagnostic hooks according to the language/runtime. Do not enable unbounded debug logging in production as it can generate high log volume or expose sensitive metadata.

### OTLP gRPC vs. OTLP HTTP

OTLP supports gRPC and HTTP/protobuf. Client and receiver must agree:

| Property | OTLP gRPC | OTLP HTTP |
|---|---|---|
| Transport | HTTP/2 | HTTP/1.1 or HTTP/2 depending on implementation |
| Endpoint | Host/port of the gRPC receiver | Base URL and path per OTLP HTTP |
| Response | gRPC status | HTTP status |
| Proxy | Must support gRPC/HTTP2 | Must preserve path and content type |
| Verification | gRPC health/tooling/logs | `curl` or HTTP client |

Do not infer the protocol solely from the port number. Check the actual receiver config and exporter config. A port may be mapped through a Service/Ingress to a different port.

### Expected Outcome at the SDK

After sending the canary:

- The application creates a root span.
- The trace ID appears in logs or context.
- The exporter reports no permanent errors.
- Batches are flushed before process termination.
- The exported span count increases correspondingly.

If the SDK reports export success but the collector does not receive it, move on to checking the network and receiver. Export success may only mean the request was accepted at the transport layer; you still need to check accepted/refused at the receiver.

## 6. Hop 2 — Checking the Network from the Exact Workload

Do not test connectivity from a laptop and conclude the application Pod can also connect. DNS, NetworkPolicies, service mesh sidecars, proxies, routes, and certificates can differ across network namespaces.

### Verify the Endpoint

Record:

- Hostname used by the SDK.
- Destination port.
- OTLP protocol.
- Destination Service/Ingress/Gateway.
- TLS or plaintext.
- Whether a proxy or service mesh sidecar is present.
- Source namespace and Pod.
- NetworkPolicies applied to source/destination.

Compare the endpoint configured in the SDK with the actual receiver listener. In Kubernetes, distinguish between `containerPort`, Service `port`, `targetPort`, `NodePort`, and Ingress routes.

### DNS and Service Discovery

Test DNS from the application Pod:

~~~bash
kubectl exec -n <APP_NAMESPACE> <APP_POD> -- nslookup <OTLP_HOST>
~~~

If the image lacks `nslookup`, use an ephemeral debug container or an approved built-in DNS tool. Verify A/AAAA records, search domains, and resolution latency. For Kubernetes services, confirm the Service exists in the namespace and its selector targets the right Pods.

Successful DNS only verifies the name resolves; it does not prove routing or the listener is working.

### TCP and Port Reachability

From the exact Pod or a debug container within the same network boundary, try opening a TCP connection to the host/port. Use `nc`, `curl`, or a tool available in the image. On TCP timeout:

- Check egress NetworkPolicies in the source namespace.
- Check ingress NetworkPolicies in the destination namespace.
- Check firewalls/security groups.
- Check the Service selector and EndpointSlice.
- Check whether the receiver is bound to the right interface/port.
- Check service mesh authorization/routing.

If TCP is refused, there may be no listener, the Service may point to the wrong `targetPort`, or the Pod may not be ready. If it times out, usually check routes/filters/firewalls first.

### TLS and mTLS

TLS failures may surface as handshake failures, unknown authority, hostname mismatch, or expired certificates. Check:

- The CA bundle trusted by the client.
- SAN/hostname of the server certificate.
- Complete certificate chain.
- Certificate validity window and system clocks.
- Client certificate if using mTLS.
- SNI and TLS termination at proxy/ingress.
- TLS mode between each hop.

Do not disable certificate verification as a long-term solution. If a temporary lab test is needed, document it explicitly as an isolation check to distinguish trust chain errors; restore verification immediately afterward.

### Proxies and Service Mesh

A proxy can:

- Fail to support upstream HTTP/2/gRPC.
- Incorrectly rewrite the OTLP HTTP path.
- Strip authorization metadata/headers.
- Set a request body limit that is too low.
- Time out before batch export completes.
- Route to a receiver in a different environment.
- Block certificates or SNI.

Correlate proxy access logs with timestamps and the source workload. If the request does not appear at the proxy, the fault lies before the proxy or the SDK has not sent it. If the proxy logs upstream reset/timeout, check connectivity from the proxy to the receiver.

## 7. Hop 3 — Checking the OTLP Receiver

The receiver is the first entry point in the Jaeger v2/Collector pipeline accepting OTLP. Verify that the receiver is running, listening on the right protocol, and accepting requests.

### Inspect Receiver Configuration

Cross-check:

- Whether the receiver type supports the OTLP protocol used by the client.
- Whether gRPC/HTTP listeners are enabled.
- Whether endpoints bind to the proper interfaces.
- Whether ports and Service mappings are accurate.
- Whether TLS/authenticators are attached to the right receiver if required.
- Whether resource limits/request sizes are appropriate.
- Whether the receiver is included in an enabled traces pipeline.

In a Collector configuration, declaring a receiver does not automatically activate it; the receiver must be referenced in `service.pipelines`. Similarly, extensions must be declared and enabled under `service` if required by a component.

### Observe Accepted and Refused Counts

Look for receiver metrics or internal telemetry showing:

- Number of spans accepted.
- Number of spans refused.
- Request count and request errors.
- Payload decode/validation failures.
- Queue/receiver backpressure if exposed by the component.

Metric names vary by Collector version and distribution. Check the actual metrics endpoint and component documentation; do not copy metric names from another build without verifying.

### Interpret OTLP Responses

For OTLP/gRPC, inspect the gRPC status and message. For OTLP/HTTP, inspect the HTTP status alongside the response body per protocol. An HTTP/TCP-level success does not mean all spans have been persisted by the pipeline; the response only confirms receiver/export path behavior at the defined protocol level.

If the receiver returns invalid argument or a decode error:

- Verify client and server use compatible schemas/protocols.
- Check payload encoding and content type.
- Check batch size.
- Check for invalid resource/span fields.
- Check whether a proxy alters the body.

If the receiver returns unauthenticated/permission denied, inspect tokens, certificates, audience, issuer, and policy on that exact receiver.

### Receiver Sees No Requests

If the SDK reports exporting but the receiver logs no requests:

1. Compare the actual endpoint used by the SDK.
2. Check DNS/Service/EndpointSlice.
3. Check proxy access logs.
4. Check receiver listeners and port mappings.
5. Check network policies/firewalls.
6. Check whether requests are hitting a different replica or cluster.

Avoid scaling the receiver when requests are not reaching it; scaling does not fix DNS or wrong routes.

## 8. Hop 4 — Checking the Collector Pipeline

Receiver acceptance only means data made it through the entry door. Processors can transform, filter, sample, batch, limit, or drop data before the exporter writes to the backend.

### Read the Pipeline in Order

A conceptual traces pipeline:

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
    limit_percentage: 75
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
~~~

This is an illustrative pipeline to explain flow, not a complete production configuration or guaranteed to be compatible with every Jaeger v2 distribution. The `debug` exporter is only suitable for controlled inspection; do not replace the active storage exporter.

Read the mounted/parsed runtime configuration, not only the file in the repository. The Pod may be running an older revision because a ConfigMap has not rolled out or a Helm release has not been applied.

### Inspect Processors in Order

For each processor, ask:

1. Are there filter/drop conditions?
2. Does it modify resource attributes or span attributes?
3. Does it make sampling decisions?
4. Does a memory limiter reject data?
5. Is a batch queue filling up or timing out?
6. Is tail sampling waiting for full traces or dropping traces?
7. Does the processor expose metrics/logs showing accepted/refused/dropped counts?

A processor may successfully process part of the data while dropping another part. Compare accepted, refused, dropped, and output counts across components if metrics are available.

### Filters and Transforms

Check whether filter expressions accidentally exclude:

- A new service name.
- An environment or namespace.
- A specific span kind.
- An operation name.
- Missing attributes or changed types.
- Status codes.
- Traces with invalid parent context.

If using a transform processor, verify resource/attribute names after transformation. UI searches may filter by a different `service.name` than the original if a processor rewrites resource attributes.

### Memory Limiter and Backpressure

When memory exceeds limits, the processor can refuse data to protect the process. Monitor:

- Memory usage and limits.
- Refused spans.
- GC pressure or restarts/OOMKilled events.
- Exporter queue size/capacity.
- Batch size and flush latency.

Increasing the memory limit is not always right if container limits, node capacity, or exporter throughput are the bottleneck. Identify the component causing pressure before making changes.

### Batch Processor

Batching groups spans into larger requests to improve efficiency. Overly large batches can exceed request size limits, increase memory usage, or be rejected by proxies/backends. Long batch timeouts delay trace visibility without necessarily losing data.

Compare batch size, timeout, exporter queue, and receiver max request size. Do not arbitrarily reduce batch size if downstream is congested; doing so can increase request count and overhead.

### Tail Sampling

Tail sampling decides after collecting trace data, typically needing sufficient spans of a trace before deciding to keep or drop. Check:

- Whether the sampling processor receives enough spans from all services.
- Whether trace ID affinity/partitioning routes spans of the same trace to the same collector instance.
- Whether `decision_wait` and `expected_new_traces` fit workload latency.
- Whether memory/storage buffers suffice for traces awaiting decisions.
- Whether policies drop the canary trace or error traces.
- How the decision cache and late-arriving spans are handled.

If spans of the same trace hit different collectors, the tail sampler may decide on incomplete data. Check routing/load balancing and trace-aware design before tuning policies.

### Routing and Exporter

A pipeline may route by resource attribute, tenant, or service. Verify the canary reaches the right exporter. The receiver might accept data while the exporter routes to a different storage backend or the pipeline lacks a matching exporter.

Check the exporter for:

- Correct endpoint/backend.
- Authentication and TLS.
- Queues and retries.
- Timeouts.
- Throttling or rate limits.
- Partial success and rejected spans.
- Storage response errors.

Do not treat an “export request sent” log as proof that writes completed. Look for responses or metrics confirming exporter success.

## 9. Hop 5 — Checking the Storage Backend

Storage is where traces must be persisted for the Query Service to read back. Faults can stem from connectivity, authentication, capacity, schema, indexing, or write semantics.

### Check Connectivity and Identity

Verify from the exact Jaeger/ingester Pod:

- Storage DNS and endpoint.
- TCP/TLS connectivity.
- CA, certificate, and hostname.
- Username/password, token, or workload identity.
- Whether the role has write permissions to the required index/table/bucket.
- NetworkPolicies/firewalls between ingester and backend.

Do not test credentials by putting secrets on command lines or in tickets. Use secret references and redacted logs.

### Check Capacity and Health

Monitor per backend:

- CPU, memory, and disk.
- Disk watermarks or volume capacity.
- Rejected writes, bulk failures, or write queues.
- Shard/table/partition health.
- Replication lag.
- Connection pool saturation.
- Write latency and timeouts.
- Compaction/merge/indexing backlog.

Storage can return errors due to exhaustion or overload even while the network is clear. Increasing exporter retries when the backend is already overloaded can cause queues and memory to grow further.

### Check Schema and Indexes

For indexed/schema-based backends:

- Do the index/template/mapping exist?
- Are there field type conflicts after attribute changes?
- Does the index or data stream name match the date/environment?
- Does the backend version support the mappings/queries in use?
- Have migrations or rollovers completed?
- Are documents being rejected because fields are too long or have the wrong type?

Do not delete indexes or alter mappings mid-investigation just to test. Before schema changes, understand data scope and take backups per backend procedures.

### Write Succeeded but Not Yet Queryable

Some backends require refresh/indexing time or have a visibility delay. Check write acknowledgement, indexing/refresh delay, and query semantics. Distinguish between:

- Record accepted into buffer.
- Write acknowledged.
- Data searchable.
- Query Service reading the right index/tenant.

Only confirm a trace exists when querying by trace ID returns the expected payload along the actual backend/query path.

## 10. Hop 6 — Checking the Query Service and API

If storage already holds the trace but the UI does not show it, calling the Query API directly isolates backend/query faults from browser issues.

### Verify the Query Service

Check:

- Query Service is running and ready.
- Endpoint connects to the right storage cluster/database.
- Storage credentials have read permissions.
- Index/table prefix, tenant, and environment are correct.
- Query Service version is compatible with the storage schema.
- API route is exposed via the right gateway/ingress.
- Authentication and authorization are valid.

A common misconfiguration is ingest writing to one storage cluster while Query Service reads from another. Compare endpoints, namespaces, secret references, and deployment revisions on both sides.

### Query the Trace ID Directly

API paths and schemas depend on the Jaeger release. Consult the OpenAPI contract or API documentation for the exact running version to determine the trace-by-ID lookup operation. Do not guess endpoints from another version.

Illustrative example:

~~~bash
curl --fail-with-body \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <TOKEN>' \
  'https://tracing.example.internal/<TRACE_LOOKUP_PATH>/<TRACE_ID>'
~~~

`TRACE_LOOKUP_PATH` is a placeholder and must be replaced with the path from your deployment's API contract. If the API does not use bearer tokens, adjust or omit the header per the actual auth scheme. Never place tokens in URLs and never save secrets in shell history.

Record:

- HTTP status or gRPC status.
- Request ID/correlation ID.
- Redacted response body.
- Queried trace ID.
- Query Service instance and backend target.
- Request timestamp.

### Interpret Results

| Result | Investigation direction |
|---|---|
| 200 and trace has spans | Query path works; investigate UI |
| 200 but trace is empty | Wrong ID, trace not yet searchable, tenant/filter, or API semantics |
| 404 | Path/route or trace lookup semantics; check API version |
| 401 | Missing/expired/wrong-audience credentials |
| 403 | Valid principal but insufficient permissions |
| 429 | Rate limit or query capacity |
| 5xx | Query Service or storage backend error |
| Timeout | Slow backend query, network, or timeout config |

Do not assume 404 always means the trace does not exist. Gateways can rewrite paths, APIs can use different semantics, or authorization layers can mask resources.

## 11. Hop 7 — Checking the Jaeger UI

When the Query API returns the right trace but the UI does not display it, focus on the browser, UI config, and query parameters.

### Check Filters and Time Range

- Select the right service.
- Select the right operation.
- Set a time range covering the trace timestamp.
- Clear unnecessary tags/filters.
- Check timezone and clocks.
- Search directly by trace ID if supported by the UI.
- Confirm the selected environment/tenant.

A trace can be queried successfully yet hidden by time range or service filters. A newly ingested trace may not show up immediately in search lists even when lookup by ID already works.

### Browser Network

Open Developer Tools → Network and check:

- Which API requests are sent when searching/opening traces.
- Request URLs and query parameters.
- HTTP status codes.
- Response body and content type.
- CORS/preflight requests.
- Redirects or auth challenges.
- Blocked, cancelled, or timed-out requests.

If the API response contains the trace yet the UI is blank, look for parsing/schema mismatches or JavaScript errors. If requests do not reach the Query Service, check the UI base path, reverse proxy rewrites, and auth session.

### Browser Console

Look for:

- JavaScript exceptions.
- JSON parse errors.
- CORS errors.
- CSP violations.
- Mixed content warnings/errors.
- Failed resource loads.
- UI/API version mismatches.

Do not include cookies, bearer tokens, or sensitive trace contents in shared screenshots or logs. Redact them before sending to other teams.

## 12. Checking Propagation When a Trace Is Missing Spans

A trace may exist yet miss spans in one service. In that case, inspect context propagation across HTTP, gRPC, queues, or async boundaries.

### W3C Trace Context

Services typically pass context via the `traceparent` header and optionally `tracestate`. Check:

- Client injects headers before sending the request.
- Server extracts headers upon receiving the request.
- Proxies do not strip or mis-rewrite headers.
- Middleware instrumentation is installed on both client and server.
- Context is not overwritten by a new root context mid-chain.
- Async consumers extract context from message metadata if supported by the framework.

A child span lacking a linked parent may be a new trace caused by broken propagation. Compare trace IDs in client and server logs to find where context broke.

### HTTP and gRPC

For HTTP, check header propagation through gateways/load balancers. For gRPC, check metadata interceptors on client/server. For message queues, check how context is injected/extracted into message headers/attributes.

Do not blindly propagate baggage containing sensitive data. Propagate only necessary context and enforce size limits.

### Async and Batch Jobs

Producer and consumer traces may use span links rather than direct parent-child relationships. Do not conclude propagation is broken solely because the UI does not show a single span tree. Check instrumentation semantics and links in the trace data.

## 13. Checking Sampling and Trace Completeness

Sampling is a common reason some traces or spans do not appear:

- SDK head sampler drops the entire trace before export.
- Parent-based sampler keeps/drops based on parent decision.
- Collector filter processor drops spans.
- Tail sampling policy drops traces by status/latency/attribute.
- Tail sampling receives incomplete spans due to routing or timeout.
- Sampling decisions differ across services.

To isolate:

1. Generate a canary expected to be kept by the sampling policy.
2. Record sampler types and probabilities/rules.
3. Compare SDK exported count against receiver accepted count.
4. Check processor drop/refused metrics.
5. Check tail sampler decision metrics/logs.
6. Compare the trace's span count against instrumentation expectations.

Do not increase production-wide sampling rates just to debug a single trace. You can create a narrowly scoped, time-bounded, controlled canary service or temporary rule instead.

## 14. Checking Data Loss in Queues and Batches

Queues exist in the SDK exporter, Collector exporter, or message broker. Each queue has its own capacity and retry semantics.

Indicators:

- Queue size steadily increasing.
- Queue capacity hitting its limit.
- Increasing send failures/retries.
- Export timeouts.
- Process restarts/OOMs.
- Broker consumer lag.
- Shutdown before flushing.

Check queues at every layer, not only the final queue. A full SDK queue can drop spans before the Collector ever sees a request; Kafka lag can cause traces to appear late even when receiver and pipeline are healthy.

If Kafka is present:

- Check producer publish errors.
- Check broker health, leaders, and ISRs.
- Check consumer group lag per partition.
- Check retention headroom.
- Check offset commit semantics.
- Check ingester storage write success.

Zero lag does not prove traces were persisted; consumers can commit offsets under their own semantics while downstream writes fail. Verify the trace ID via storage/query.

## 15. Metrics and Logs to Collect at Each Hop

Exact metric names depend on the SDK, Collector version, Jaeger distribution, and exporter. The table below lists signal groups to look for, not a guaranteed list of available metric names:

| Hop | Metrics | Logs/events |
|---|---|---|
| SDK | Spans started/ended, exported, queue size, export failures | Export timeout, serialization, shutdown flush |
| Network | Connection count, TLS failures, proxy 4xx/5xx, latency | DNS, connect timeout, handshake, upstream reset |
| Receiver | Accepted/refused spans, request count/errors | Decode, auth, invalid payload, request size |
| Pipeline | Processor accepted/dropped/refused, memory, queue | Filter decision, memory limiter, batch/export errors |
| Storage | Write rate/latency/errors, disk, shard/replica health | Rejected write, mapping, auth, timeout |
| Query | Request rate, latency, error rate, backend errors | Query timeout, index not found, auth denial |
| UI | Browser API request latency/status | Console exception, parse error, CORS/CSP |

### Correlating Logs

When component logs contain a trace ID or request ID, use them to link events. Not every log at the receiver/exporter includes a trace ID because batches can hold multiple traces. In those cases, use timestamps, source Pod, request ID, batch metrics, and canary markers.

### Do Not Use Trace ID as a Metric Label

Trace IDs have very high cardinality. Use them in logs or trace context for investigation; do not add them as Prometheus time-series labels. Metric labels should be `service`, `component`, `protocol`, `result`, `namespace`, or other low-cardinality dimensions.

## 16. End-to-End Scenario Diagnostics

### Scenario A: SDK Has Spans, Receiver Does Not Receive

Indicators:

- Application logs contain the trace ID.
- SDK exporter reports retries/timeouts or no response.
- Receiver accepted count does not increase.

Check:

1. Endpoint and protocol in the SDK.
2. DNS from the application Pod.
3. TCP/HTTP2/TLS.
4. Proxy, Service, and EndpointSlice.
5. NetworkPolicy/firewall.
6. Receiver listener and access logs.

If the proxy logs requests but the receiver has none, check proxy upstream routing and TLS between the proxy and receiver.

### Scenario B: Receiver Accepts, Exporter Does Not Write

Indicators:

- Receiver accepted increases.
- Pipeline metrics show processors running.
- Exporter errors/retries increase or storage writes do not increase.

Check:

1. Whether the traces pipeline has the right exporter.
2. Whether filter/transform/sampling drops the canary.
3. Exporter endpoint and authentication.
4. Queue fullness, timeouts, and retries.
5. Storage health, capacity, and write rejections.

Do not look solely at receiver accepted counts. Look for output evidence after each processor and exporter.

### Scenario C: Storage Has Trace, Query API Does Not Return It

Indicators:

- Backend confirms the document/record exists.
- Query API returns empty, 404, or 5xx.

Check:

1. Whether Query Service points to the right cluster/database.
2. Index/table name and tenant scope.
3. Mapping/schema and timestamp range.
4. Search refresh/indexing delay.
5. Query Service version compatibility.
6. Read credentials and backend errors.

If direct backend queries find the trace while Query Service does not, focus on query configuration, index selection, and API semantics.

### Scenario D: Query API Returns Data, UI Does Not Display

Indicators:

- API lookup by trace ID returns the full trace.
- Browser UI shows empty or a render error.

Check:

1. UI calling the right API base path.
2. Browser network status and response.
3. Authentication/session/cookies.
4. CORS, CSP, and reverse proxy rewrites.
5. UI/API version mismatch.
6. Time range, filters, and timezone.
7. JavaScript console errors.

Do not alter the ingest pipeline once the API proves the trace exists and the UI is the first failing hop.

### Scenario E: Trace Has Root Span but Missing Child Spans

Indicators:

- Root span is present.
- One or more downstream services have no spans.
- Other services still appear.

Check:

1. Instrumentation in the service missing spans.
2. Context propagation across client/proxy/message boundaries.
3. SDK sampler in that service.
4. Exporter endpoint and credentials.
5. Collector routing/filtering by resource.
6. Tail sampling and trace affinity.
7. Whether the service uses a different tracer provider or endpoint.

### Scenario F: Trace Appears Late

Indicators:

- Export reports no critical errors.
- Trace ID eventually appears, but slowly.
- Queues, retries, or storage indexing experience latency.

Check:

1. SDK batch timeout/flush.
2. Collector exporter queue and retries.
3. Kafka lag if present.
4. Ingester processing and storage write latency.
5. Backend refresh/index delay.
6. Query cache or search refresh interval.

Measure end-to-end visibility delay rather than attributing all latency to a single metric.

## 17. Inspection Tools on Kubernetes

The following commands are templates. Replace placeholders with your environment's namespace, Pod, Service, and container. Run read-only state commands first; do not delete Pods, reset offsets, or modify resources during initial diagnosis.

### Pod and Container State

~~~bash
kubectl get pods -n <NAMESPACE> -o wide
kubectl describe pod -n <NAMESPACE> <POD_NAME>
kubectl logs -n <NAMESPACE> <POD_NAME> -c <CONTAINER> --since=30m
~~~

Look for restart counts, OOMKilled, readiness/liveness failures, image versions, node placement, and events. If a Pod has multiple containers, inspect the exact receiver/query/sidecar container.

### Service and EndpointSlice

~~~bash
kubectl get svc -n <NAMESPACE>
kubectl describe svc -n <NAMESPACE> <SERVICE_NAME>
kubectl get endpointslice -n <NAMESPACE> \
  -l kubernetes.io/service-name=<SERVICE_NAME>
~~~

Confirm the Service selector has ready endpoints and ports/`targetPort` match the listener. An existing Service with an empty EndpointSlice will not forward requests to Pods.

### NetworkPolicy

~~~bash
kubectl get networkpolicy -A
kubectl describe networkpolicy -n <NAMESPACE> <POLICY_NAME>
~~~

Check both ingress and egress policies. A policy in the destination namespace can block the receiver; a policy in the source namespace can block the SDK exporter. If using a CNI with policy logs, correlate timestamps and source/destination.

### Check Mounted Config

~~~bash
kubectl get pod -n <NAMESPACE> <POD_NAME> -o yaml
kubectl describe configmap -n <NAMESPACE> <CONFIGMAP_NAME>
~~~

Read only the necessary resources. Avoid printing secrets or environment variables containing credentials. Compare ConfigMap revisions, mount paths, and rollout times to confirm whether the Pod is running the updated config.

## 18. Directly Testing HTTP Receiver or Query API

For OTLP HTTP, use an OTLP-compatible test client to send a synthetic payload. Do not send arbitrary JSON to the receiver if it does not conform to the OTLP schema. Match path and content type against the receiver contract.

Example checking HTTP endpoint reachability:

~~~bash
curl -vk https://<OTLP_HOST>:<OTLP_HTTP_PORT>/
~~~

A GET request at the root can reveal some TLS/routing information; it does not prove the OTLP traces endpoint accepts payloads. Use a valid OTLP request to verify ingest.

For Query API, use the operation defined in the Jaeger release's OpenAPI contract. Save status and redacted responses. Do not guess default paths or reuse endpoints from documentation of another version.

## 19. Distinguishing Configuration Errors from Capacity Errors

Configuration errors are typically consistent and reproducible:

- Wrong hostname/port/protocol.
- Wrong TLS CA or token.
- Receiver missing from the pipeline.
- Exporter pointing to the wrong storage.
- Filter expression dropping the canary.
- Query Service pointing to the wrong backend.
- Wrong UI base path or API route.

Capacity errors typically vary with load:

- Queues growing over time.
- Timeouts occurring only under high traffic.
- Increasing memory limiter refusals.
- Increasing broker lag.
- Increasing storage write latency and rejections.
- Increasing query latency when shards/clusters are overloaded.
- Pod restarts/OOMs during bursts.

Compare error timestamps against traffic, resource utilization, and queue depth. Do not scale all components at once; scaling one hop can overload downstream even further.

## 20. Handling Partial Service Trace Loss

If some services still have traces while another does not:

- Compare `service.name`, environment, and resource attributes.
- Compare OTLP endpoints, protocols, and credentials.
- Compare SDK versions and instrumentation setups.
- Check for deployment config drift.
- Check egress NetworkPolicies per namespace.
- Check per-service samplers.
- Check Collector routing/filtering by resource.
- Check whether the service uses a different sidecar/agent.

Do not assume all services share the same exporter endpoint just because some work. One group of workloads may be sending to an older collector or a different cluster.

### Per-Namespace Canary

Place a small canary in each important namespace or network boundary group. Compare:

- SDK export success.
- Receiver accepted.
- Pipeline output.
- Storage write.
- Query API lookup.

If namespace A's canary succeeds and B's fails, focus on network/config/identity differences between the two namespaces.

## 21. Acting Once the Failing Hop Is Found

Once the first non-working hop is identified:

1. Save logs, metrics, and config revisions as evidence.
2. Identify the smallest change that fixes the root cause.
3. Assess impact on traffic and downstream components.
4. Test in staging or with a narrowly scoped canary.
5. Change one configuration group at a time.
6. Re-run the trace ID canary.
7. Verify the complete trace via both Query API and UI.
8. Monitor metrics after the change for a sufficient window.
9. Document the root cause and preventive measures.

If a component restart is needed, record queue state, offsets, Pod events, and logs beforehand. With Kafka or batch queues, understand replay/duplicate behavior before acting.

## 22. Sample Incident Record

Record minimal details so someone else can continue the investigation:

~~~yaml
incident:
  started_at: "2026-12-09T03:15:00Z"
  environment: staging
  service: checkout-api
  trace_id: "4bf92f3577b34da6a3ce929d0e0e4736"
  symptom: "trace not visible in Jaeger UI"
  first_failing_hop: "network-to-receiver"
  evidence:
    sdk_export: "attempted"
    receiver_accepted: "no matching request"
    query_api: "not yet tested"
  config_revision: "deployment-or-git-revision"
  jaeger_image: "deployed-image-digest"
  next_action: "verify service endpoint and NetworkPolicy"
~~~

This is an incident recording template, not a Jaeger schema. Do not put tokens, cookies, customer data, or sensitive raw payloads into incident records.

## 23. End-to-End Scoping Checklist

### SDK

- [ ] Tracer provider and instrumentation initialized.
- [ ] Root/child spans created and ended properly.
- [ ] `service.name` and resource attributes accurate.
- [ ] Sampling policy retains the canary.
- [ ] Exporter uses the right OTLP protocol/endpoint.
- [ ] Batch queue is not full and shutdown flush works.

### Network

- [ ] DNS resolves properly from the source workload.
- [ ] Service/EndpointSlice has ready endpoints.
- [ ] TCP routing and port mapping are correct.
- [ ] NetworkPolicy/firewall permits traffic.
- [ ] Proxy/service mesh supports the protocol.
- [ ] TLS/mTLS chain, SAN, SNI, and validity dates are valid.

### Receiver

- [ ] Receiver uses the right protocol and listener is active.
- [ ] Receiver is referenced in the traces pipeline.
- [ ] Requests reach the right replica/environment.
- [ ] Accepted/refused metrics and responses inspected.
- [ ] Auth, payload size, and schema are valid.

### Pipeline

- [ ] Runtime config matches expected revision.
- [ ] Processors do not drop the canary unexpectedly.
- [ ] Memory limiter and batching do not cause backpressure.
- [ ] Tail sampling receives full traces and has proper routing.
- [ ] Exporter has right endpoint, auth, TLS, and queue.
- [ ] Export success/failure has evidence.

### Storage

- [ ] Ingest/exporter connects to the right backend.
- [ ] Backend health, disk, shards/tables, and replication are stable.
- [ ] Write errors/rejections are not increasing.
- [ ] Schema/index/table are compatible.
- [ ] Trace is persisted and searchable.

### Query

- [ ] Query Service is ready and reads from the right backend.
- [ ] Endpoint/API version is correct.
- [ ] Authentication/authorization is valid.
- [ ] Tenant, index, time range, and query semantics are correct.
- [ ] Lookup by trace ID returns expected payload.

### UI

- [ ] Browser calls the right API route.
- [ ] Network response contains the trace.
- [ ] Time range, service, and tag filters are correct.
- [ ] No CORS/CSP/auth/JavaScript errors.
- [ ] UI/API versions and response schemas are compatible.

## 24. Key Principles to Remember

- Scope in order: SDK → network → receiver → pipeline → storage → query → UI.
- Use a canary trace ID, UTC timestamps, and resource attributes to link evidence across hops.
- If the SDK does not create or export spans, Jaeger cannot display them.
- TCP success does not prove the OTLP receiver accepted the payload.
- Receiver acceptance does not prove processors and exporters wrote to storage.
- Storage write acknowledgement does not necessarily mean data is immediately searchable.
- Query API returning the complete trace is evidence to shift investigation to the UI/browser.
- Sampling, context propagation, queues, retries, and tail sampling can cause missing or delayed spans.
- Metric names and endpoints depend on the Jaeger/Collector distribution and version; verify runtime config.
- Do not restart the entire stack or change multiple configurations before collecting evidence.
- After fixing, re-run the canary and verify the trace via both Query API and UI.

A good diagnostic process always finds the first point where the trace stops moving forward. Start from the SDK and keep a canary trace ID end-to-end, verify the network and receiver, follow processors/exporters to storage, and then call the Query API before concluding the UI is broken. Evidence at each hop helps fix the real cause, reduces unnecessary changes, and confirms the trace traveled all the way from the application to the operator.
