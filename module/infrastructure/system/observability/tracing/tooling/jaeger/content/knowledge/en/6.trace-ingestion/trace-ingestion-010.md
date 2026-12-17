# Tracing a Single Trace ID Across Every Ingestion Stage

When a trace fails to appear in Jaeger, checking the search UI alone is rarely enough to pinpoint where data was lost. A trace passes through multiple stages: the application creates spans, the OpenTelemetry SDK processes and exports them, the OTLP receiver ingests them, processors transform or filter them, the storage exporter writes them to storage, and the Query Service reads them for the Jaeger UI. Tracking a single trace ID across each stage narrows down the failure and distinguishes data that was never sent, dropped in the pipeline, failed to persist, or is simply not yet queryable.

In Jaeger v2, the ingestion pipeline follows the OpenTelemetry Collector model. Each stage exposes distinct observability signals. Many metrics only count aggregate spans and cannot confirm whether one specific trace ID passed through. Consequently, you must combine trace-ID-tagged logs, span debugging tools, exporter logs, aggregate metrics, and storage query results.

## 1. Trace ID as the End-to-End Correlation Key

A trace ID uniquely identifies an entire trace. Under W3C Trace Context, a trace ID is 16 bytes, typically displayed as 32 hexadecimal characters. All spans within the same trace share the trace ID, while each span carries its own 8-byte span ID, typically displayed as 16 hexadecimal characters.

Example trace ID used in this article:

```text
4bf92f3577b34da6a3ce929d0e0e4736
```

Do not confuse trace ID with span ID. When one service calls another, the child span keeps the existing trace ID while generating a new span ID. The child span's parent span ID points to the calling span. Thus, to confirm two services belong to the same trace, compare trace IDs; to verify parent-child nesting, compare the child's parent span ID against the parent's span ID.

Illustrative W3C `traceparent` header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The segments are version, trace ID, parent span ID, and trace flags. Flag `01` indicates the sampled flag is set in the propagated context. That flag does not guarantee persistence: the SDK may skip export due to config or errors, a collector may drop data, and storage may reject writes.

During testing, you can inject a known traceparent into a request to make it easy to locate in logs and Jaeger. Use a fresh test trace ID for each run; never hardcode a static trace ID for production requests. If the application fails to extract context or lacks a configured propagator, it may start a new trace ID instead.

## 2. Diagram of Stages to Verify

```text
Request / message
      |
      v
Application + OpenTelemetry instrumentation
  Creates span, trace_id, span_id
      |
      v
OpenTelemetry SDK
  sampler -> span processor -> OTLP exporter
      |
      | OTLP gRPC or HTTP
      v
Jaeger v2 OTLP receiver
      |
      v
Processors in traces pipeline
      |
      v
Storage exporter
      |
      v
Trace storage / index
      |
      v
Jaeger Query Service -> UI / Query API
```

Every arrow is a boundary where failures can occur. Keep a single trace ID as your investigation key, note the test timestamp and services involved, and verify step by step from source to destination. Do not jump straight to storage before confirming the application created and exported the spans.

## 3. Stage 1: Verify the Application Created the Span

First, confirm the request actually reached the target application and instrumentation created a span. Application logs should emit structured `trace_id` and `span_id` fields. Exact log field names depend on the framework and logging integration; what matters is matching the created span's IDs.

For an HTTP test request, pass a known traceparent:

```bash
curl -i \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  http://localhost:8080/orders/42
```

This assumes the application supports W3C Trace Context and `localhost:8080/orders/42` is instrumented. In the resulting trace, the server span is expected to carry trace ID `4bf92f3577b34da6a3ce929d0e0e4736`; its parent span ID should be `00f067aa0ba902b7`. The server span's own span ID will be a newly generated value from the SDK.

Inspect logs or instrumentation debug output to confirm:

- The request hit the intended service and application version.
- A server or root span was created.
- The span's trace ID matches the test ID.
- The span ID is valid and differs from the parent span ID when creating a new span.
- Context was not overwritten by a fresh trace inside middleware or custom code.

If logs omit the trace ID, you cannot yet conclude instrumentation failed to create a span. Check log correlation settings and verify via SDK or exporter debug output. Trace IDs do not appear in logs automatically unless the application integrates trace context into its logging framework.

## 4. Stage 2: Verify Sampling and the SDK Span Processor

Once a span is created, the SDK decides whether to record and export it. With head sampling, the decision typically occurs when the root span starts. If the trace is unsampled, spans are neither recorded nor sent to the OTLP exporter.

Check the following:

1. Values of `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG` inside the actual application process.
2. Whether code-level sampler configuration overrides environment variables.
3. Whether a parent-based sampler properly honors upstream context.
4. Whether the span processor uses a batch queue and hits exporter timeouts, retries, or shuts down before flushing.
5. Whether the application exited abruptly or was killed before the batch exported.

Even for a test request carrying a sampled `01` traceparent flag, verify the active sampler decision and SDK configuration. Some samplers respect parent decisions; others enforce local policies. Never look solely at flag `01` and assume the SDK exported the span.

### Observing Spans Before Export

To prove the SDK handed spans to the exporter, use your SDK's debug hooks or a diagnostic exporter in a test environment. Avoid dumping full spans into production logs indiscriminately, as attributes and events can expose sensitive data and generate excessive log volume.

If the SDK lacks per-trace logging, check aggregate exporter counters and run an isolated test request with a known trace ID. Successful export counters confirm some spans were sent, not that your specific trace ID was among them.

## 5. Stage 3: Verify the OTLP Exporter Targets the Right Endpoint

When the SDK exports, the OTLP exporter sends spans to the receiver. Verify protocol, endpoint, port, TLS, and DNS:

| Protocol | Common Endpoint | Characteristics |
|---|---|---|
| OTLP/gRPC | `http://jaeger:4317` | gRPC over HTTP/2, protobuf, TraceService Export |
| OTLP/HTTP protobuf | `http://jaeger:4318` | HTTP POST `/v1/traces`, `application/x-protobuf` |
| OTLP/HTTP JSON | `http://jaeger:4318` | HTTP POST `/v1/traces`, `application/json` per OTLP JSON mapping |

These ports are common defaults, not proof the receiver is listening. Verify actual endpoints against Jaeger v2 configuration and Kubernetes Services.

Example environment variables for an app using OTLP/gRPC:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4317
```

Example for OTLP/HTTP protobuf:

```bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-collector.observability.svc:4318
```

Check application exporter logs for DNS failures, connection refused, TLS handshake errors, deadline exceeded, HTTP 404/415, or gRPC status errors. If the exporter retries, check retry counts and wait durations. Exhausted retry budgets or full batch queues prevent spans from reaching the receiver.

In Kubernetes, inspect Service selectors and EndpointSlices to verify the Service routes to healthy Jaeger Pods. In Docker Compose, applications must use the service hostname and container port; `localhost` inside an app container will not reach the Jaeger container.

## 6. Stage 4: Verify the Jaeger v2 Receiver Accepted the Data

Jaeger v2 must declare the OTLP receiver in configuration and wire it into the traces pipeline. The receiver can listen on gRPC, HTTP, or both. Check startup logs to confirm the component initialized and bound to the expected address and port.

Illustrative configuration snippet:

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

This is a pipeline excerpt; declare all referenced components plus storage and query extensions suitable for your Jaeger v2 distribution. If the receiver is omitted from the pipeline, declaring the receiver block alone will not process traces.

### What Receiver Metrics Can and Cannot Prove

Collectors typically expose aggregate metrics such as spans accepted or refused by the receiver. Exact metric names and labels vary by version and distribution, such as metrics in the `otelcol_receiver_accepted_spans` and `otelcol_receiver_refused_spans` families.

These counters show whether the receiver is ingesting or rejecting traffic over a time window. They do not record individual trace IDs. Therefore:

- Counter increments after a test request show the receiver accepted some spans during that window.
- Flat counters suggest requests never reached the receiver, metrics are not scraped, the pipeline is inactive, or metric names differ.
- Counter increments do not prove your specific trace ID arrived; unrelated spans could have caused the increase.

To prove a specific trace ID arrived, you need per-span logs or a debug output capturing trace IDs at the receiver/pipeline. Without detailed logging, send an isolated test request, align timestamps and span counts, and check receiver logs within that window.

## 7. Stage 5: Inspect Processors and Transformation Steps

After the receiver, spans pass through processors declared in the traces pipeline. Processors can batch, filter, transform, enrich, or tail-sample spans depending on configuration. A trace can be dropped wholly or partially if processor conditions exclude it.

Read the pipeline in exact execution order:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, filter, batch]
      exporters: [jaeger_storage_exporter]
```

Names and ordering above are illustrative. Production pipelines must use processors compiled into the image in an order matching operational intent. For example, filters can drop spans by service or attribute, while tail sampling keeps only traces matching policies. Read filter and sampling rules carefully instead of assuming every span passes through.

### Observing Before and After Processors

To find out which processor drops a trace, temporarily attach a debug exporter at the relevant pipeline point if compiled into your Jaeger v2 build. Conceptual configuration example:

```yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, debug]
```

The debug exporter here logs spans after the listed processors; it does not inspect data before processors run. To compare before and after a processor, tap two separate pipelines/collectors or run a targeted test config. Exporter names and `verbosity` options depend on the build's components. Enable debug output only in test environments or briefly with log limits, as verbose output can grow rapidly and expose sensitive attributes.

Processor dropped-span metrics are also aggregate counters. They highlight data drops overall without naming the dropped trace ID. Use debug logging or controlled test requests to confirm the fate of a specific trace.

## 8. Stage 6: Verify Storage Exporter Writes

Once spans clear processors, the storage exporter writes them to the configured backend. Check:

- Whether the exporter targets the intended storage backend and environment.
- Whether backend credentials, TLS, DNS, and write permissions are valid.
- Whether queues or retries are full or timing out.
- Whether exporter logs show serialization errors, timeouts, connection resets, or backend rejections.
- Whether storage accepted the write while indexing/querying requires additional lag time before visibility.

Metrics like exporter sent or failed spans are aggregate counters. They track overall exporter health, not individual trace IDs. An exporter showing rising `sent_spans` may be writing unrelated traces while the trace under investigation was filtered earlier.

If the backend provides audit or request logs, cross-check write timestamps, indices, or trace IDs where logged. Not all storage engines log trace IDs on access. Without per-ID backend logs, use the Query API after ingestion/indexing completes as final confirmation.

## 9. Stage 7: Verify the Trace Is Queryable by Trace ID

Once storage receives the data, the Query Service fetches traces by trace ID. This provides the most direct proof that the trace reached storage and is retrievable by users.

In the Jaeger UI, open trace search or paste the trace ID directly if supported by your version. Verify the right environment, namespace, storage backend, and time range are selected. When opening traces directly by ID, supply the full 32-character hexadecimal ID.

Jaeger's standard Query API exposes an endpoint to fetch a trace by ID:

```bash
curl -sS \
  http://localhost:16686/api/traces/4bf92f3577b34da6a3ce929d0e0e4736
```

Verify the exact path and response schema against your running Jaeger Query API version and deployment base path. If the query service enforces authentication or TLS, provide the needed headers or certificates. Never leak real tokens into shell history or shared logs.

When the trace is returned, inspect:

- The response trace ID matches the investigated ID.
- Expected spans are present with distinct span IDs.
- Parent span IDs accurately reflect parent-child relationships.
- Resource/service names identify every participating service.
- Timestamps, statuses, attributes, and events align with the test request.
- Any missing branches or spans compared to actual execution flow.

If Query API returns empty immediately after sending, wait for reasonable ingest/index lag and re-query against the right storage and time range. If the trace ID still cannot be found, step backward through prior stages to find the last stage with verified evidence.

## 10. Trace-ID Evidence Table

During investigation, record the status of each stage. Never mark a stage as PASS based solely on aggregate metrics lacking a trace ID.

| Stage | Best Evidence | Conclusion to Draw |
|---|---|---|
| Application | Logs/instrumentation showing trace ID and span ID | Span was created |
| SDK/sampler | SDK debug or exporter showing span selected for export | Span was not dropped by SDK |
| OTLP exporter | Successful export logs or recorded test request | Client transmitted to endpoint |
| OTLP receiver | Per-span/trace-ID debug or logs at receiver; accepted metrics provide aggregate support only | Receiver ingested the exact span |
| Processor | Debug exporter positioned after processors or diagnostic logs | Span survived processing |
| Storage exporter | Per-ID logs/backend evidence if available; sent/failed metrics are aggregate only | Exporter wrote or backend received data |
| Query/storage | Query API/UI returns the trace for the exact ID | Trace is readable from storage |

Use the following worksheet for a test run:

| Field | Value to Record |
|---|---|
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Request timestamp (UTC) | Time the test request was sent |
| Application/service | First service receiving the request |
| SDK sampler | Sampler name and decision |
| OTLP protocol/endpoint | gRPC or HTTP, hostname, port, path if any |
| Receiver | Logs or proof of span ingestion |
| Processor | Processor list and check outcomes |
| Storage exporter | Success/error logs and metrics in the same window |
| Query result | Whether trace was found and observed span count |

## 11. Step-by-Step Investigation When a Trace ID Is Missing

Work sequentially and stop at the first stage lacking evidence:

1. **Verify request and trace ID.** Issue a reproducible request and record UTC time, service, and trace ID from context or logs.
2. **Verify span creation.** Inspect instrumentation and span IDs in the application. If missing, check code paths, middleware, and SDK initialization.
3. **Check sampling.** Inspect sampler decisions, parent context, and the SDK batch processor.
4. **Check export.** Verify exporter endpoint, protocol, port, TLS, retry errors, and queues.
5. **Check receiver.** Verify OTLP receiver health, Service-to-Pod routing, and ingestion logs/metrics.
6. **Check processors.** Inspect filters, tail sampling, transforms, and limits that could drop spans.
7. **Check storage exporter.** Review logs, retries, backend connectivity, write permissions, and storage status.
8. **Query by trace ID.** Call the Query API or UI for the right environment, backend, and indexing window.
9. **Verify full trace completeness.** If found with missing spans, compare trace IDs, span IDs, parent IDs, and timestamps to find broken links.

If the trace ID appears in the app but misses the exporter, focus on the sampler/SDK. If the exporter sends yet the receiver shows no record, check networking and endpoints. If the receiver accepts yet spans vanish post-processor, check filters and sampling. If the exporter writes cleanly yet queries return empty, verify target backend, indexing, retention, and which storage the Query Service reads.

## 12. Distinguishing Lost Traces from Split Trace IDs

Another scenario occurs when traces appear in Jaeger but split across multiple trace IDs. This usually happens when context propagation breaks across HTTP, message brokers, or async tasks. Downstream services start fresh trace IDs instead of continuing the original trace.

To verify:

- Compare trace IDs in caller and callee logs.
- Inspect the `traceparent` header before and after proxies or gateways.
- For message queues, ensure producers inject trace context into message metadata and consumers extract it.
- Verify span-creation code uses the active context rather than starting an isolated root span.
- Check span links when async tasks are intentionally modeled as linked work rather than direct parent-child spans.

If the trace ID changes, search for the new trace by timestamp, service, and business attributes to correlate them. Never manually stitch two traces by editing trace IDs; altering IDs corrupts relationships and data provenance.

## 13. Limitations of Verifying via Metrics

Collector and exporter metrics are great for monitoring overall pipeline health, yet most are aggregate counters or gauges scoped by component, pipeline, or exporter. They do not serve as a lookup index by trace ID.

For example:

- Rising `receiver_accepted_spans` shows the receiver ingested more spans in the window, not which spans.
- Rising `receiver_refused_spans` shows spans were rejected, requiring logs/labels to tie back to a specific request.
- Rising `processor_dropped_spans` shows a processor dropped spans, without identifying the trace ID.
- Rising `exporter_sent_spans` shows the exporter shipped spans, not that your specific trace shipped.
- Rising `exporter_send_failed_spans` signals export errors; correlate logs and timestamps to determine impact on your request.

Metric names and labels vary by Collector version, Jaeger v2 distribution, and telemetry setup. Inspect the actual metrics exposed. Never calculate exact lost trace counts by subtracting two counters that differ in scope, timing, pipeline, or unit.

## 14. Practice: End-to-End Verification

A repeatable test workflow:

1. Pick a service with OpenTelemetry enabled and structured log correlation.
2. Verify the app exports OTLP to the Jaeger v2 receiver and sampling retains the test trace.
3. Send a request with a dedicated traceparent:

   ```bash
   curl -i \
     -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
     http://localhost:8080/orders/42
   ```

4. Search application logs for trace ID `4bf92f3577b34da6a3ce929d0e0e4736` and record the span ID.
5. Check exporter and OTLP receiver logs at the exact request timestamp.
6. If needed, temporarily enable the debug exporter after processors to verify the trace ID survives the pipeline.
7. Check storage exporter logs/metrics and backend health.
8. Query `GET /api/traces/{traceID}` or open the trace in the Jaeger UI.
9. Verify span count, services, parent-child relationships, and timestamps against real execution flow.
10. Disable debug output once finished and retain needed evidence without storing sensitive data.

When repeating tests, use a fresh trace ID so previous runs do not pollute current results. In environments using tail sampling, wait through the decision wait window and ingestion lag before concluding a trace is missing.

## 15. Principles to Remember

- Use trace ID as the end-to-end correlation key; span ID uniquely identifies each individual operation.
- Confirm spans are created and sampled in before inspecting the receiver.
- Verify OTLP exporter and receiver endpoints and protocols match.
- Accepted, dropped, and sent metrics are largely aggregate counts; never treat them alone as proof for one trace ID.
- Use span-level logs, debug exporters, or storage queries for per-ID evidence.
- Check every processor because filters and sampling can drop whole or partial traces.
- Exporter success and receiver acceptance are not enough; Query API returning the trace by ID confirms readability.
- When services report different trace IDs, inspect context propagation before assuming spans were lost.
- Restrict debug logging and safeguard trace data since span attributes can carry sensitive details.

Tracing a single trace ID stage by stage turns an empty search result into an evidence-based investigation. Start at application span generation, verify sampling and OTLP export, inspect receiver and processors, verify storage export, and query by exact trace ID. Verifying each boundary independently lets operations pinpoint exactly where data stops and fix the root cause in the Jaeger v2 pipeline.
