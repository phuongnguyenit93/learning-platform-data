# Batch Writing via the Bulk API and Request Size Limits

Within the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson covers batch writing traces to OpenSearch or Elasticsearch and controlling per-request size. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes them in the Collector pipeline, and forwards data to the configured storage integration. When the backend is OpenSearch or Elasticsearch, the writer typically batches multiple documents and sends them via the Bulk API to reduce per-request overhead. Batches that are too small increase call volume and network overhead; batches that are too large increase memory usage, processing time, the risk of exceeding request size limits, and the amount of data needing retry.

The objective is to size batches across document count, byte count, and flush timeout; understand the Bulk API's NDJSON format; handle partial failures; bound concurrent in-flight bulk requests; and troubleshoot oversized payload errors. Suitable sizes depend on actual span size, mappings, cluster settings, proxies, and integration version. There is no single fixed batch number that fits every Jaeger deployment.

## 1. Why Batch Writes?

Sending each span in its own HTTP request at 10,000 spans/second generates an enormous HTTP request rate. Every request incurs connection setup, headers, authentication, thread scheduling, and backend processing overhead. The Bulk API lets you send many index operations in a single HTTP request.

Key benefits:

- Fewer HTTP requests compared to single-document writes.
- Higher connection utilization and backend throughput.
- Lets the writer adapt batch size under load.
- Lower per-request processing overhead in OpenSearch/Elasticsearch.

Bulk writes are not free. Large requests must be parsed, routed to shards, and processed inside the backend. They can exert memory, CPU, network, and write thread pool pressure. Very large batches also lengthen response times and make retries more expensive.

Therefore, optimize throughput within latency and resource limits. Increase batch size only when measurements show the backend still has headroom and current requests are underutilized.

## 2. The Bulk API Uses NDJSON Format

The OpenSearch and Elasticsearch Bulk API accepts payloads in Newline Delimited JSON (NDJSON) format. Each operation typically consists of an action/metadata line and, for index/create/update operations, a corresponding document or payload line. Lines are separated by newlines, and requests typically require a trailing newline.

Illustrative index operation example:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"trace-documents","_id":"doc-001"}}
{"service":"checkout-api","operation":"checkout.submit","duration_ms":120}
{"index":{"_index":"trace-documents","_id":"doc-002"}}
{"service":"payment-api","operation":"payment.authorize","duration_ms":340}
~~~

This illustrates Bulk API framing; the JSON documents here are illustrative data, not Jaeger's span schema. Jaeger's storage adapter determines document structure, index/alias, IDs, mappings, and written metadata.

Points to keep in mind:

- The action line specifies the operation and metadata such as index or document ID.
- The source line contains the document being indexed; exact formatting is produced by the writer.
- Never use multi-line pretty-printed JSON for a document inside a bulk body.
- Every action/source pair must preserve ordering.
- Data must be UTF-8 encoded and properly newline-delimited.
- A missing trailing newline can cause parse errors or the final document not to be accepted properly, depending on client and API.

With Jaeger, let the storage integration build Bulk requests. Do not craft documents against an assumed schema or write directly to internal indices without verifying the schema and API of your exact version.

## 3. Batches Should Be Bounded by Bytes, Document Count, and Time

A reliable writer typically uses multiple flush triggers rather than a single threshold. It flushes a batch when whichever condition is reached first:

1. **Byte limit:** total body size approaches the target limit.
2. **Document/action count:** number of spans or actions in the batch hits the cap.
3. **Flush interval:** maximum wait time since the previous flush has elapsed, even under low traffic.

Illustrative design configuration:

| Threshold | Illustrative value | Purpose |
|---|---:|---|
| Target bulk body | 5 MiB | Keeps requests moderately sized |
| Max actions | 2,000 | Prevents a batch from holding too many tiny documents |
| Flush interval | 1 second | Bounds latency during low traffic |
| Max in-flight bulk requests | 2 | Caps concurrent requests and memory usage |

These numbers merely illustrate combining thresholds. Benchmark to select real values; spans carrying many attributes, events, or stack traces can be far larger than typical spans.

The byte limit should measure actual serialized payload size rather than summing in-memory object sizes. Total body size includes action metadata, document source, newlines, and UTF-8 bytes. Unicode strings can occupy more bytes than characters. If the writer does not expose a direct byte cap, verify how it estimates size and test with real requests.

Do not wait until a batch is full before sending. Under low traffic, flush intervals keep traces queryable promptly. Conversely, overly short intervals produce tiny batches and higher overhead. Balance throughput against end-to-end latency from Collector span ingestion to Jaeger Query visibility.

## 4. Choosing a Safe Target Size

Optimal bulk size is not the maximum size accepted by the cluster. Batches smaller than backend limits usually reduce memory spikes and processing time while leaving headroom for metadata and document size variance.

When picking a target:

- Measure the serialized span size distribution, including p50, p95, and p99.
- Estimate spans per batch using byte limits, not counts alone.
- Leave headroom below request limits of the backend and any intermediate proxies.
- Test worst-case payloads, such as spans with dense events or attributes.
- Measure bulk request duration and write thread pool load.
- Increase incrementally and compare throughput, p95/p99 latency, errors, and RAM.

For example, with a 5 MiB target body and ~2 KiB average documents, a batch might hold a couple thousand documents. Yet if tail documents are many times larger than average, count-only limits can create oversized bodies. Monitor actual byte sizes per batch.

Do not set your target equal to **http.max_content_length**. Beyond the body, overhead arises in clients, proxies, and transport; sizes can expand after encoding or added metadata. Headroom prevents requests from hitting limits during peak hours.

## 5. Request Size Limits at the Backend and Network Layers

OpenSearch and Elasticsearch have an HTTP request body size limit setting, commonly named **http.max_content_length**. Default values, configuration scope, and whether changes are dynamic or require restarts depend on product and version. Check documentation for your exact release and live node settings before tuning.

Requests can be rejected before reaching the Bulk API if the body exceeds limits. Besides the backend limit, lower limits may exist at:

- Ingress controllers or reverse proxies.
- API gateways or load balancers.
- Service mesh proxies.
- HTTP clients or transport libraries.
- Inline security inspection appliances on the path.

Accordingly, raising the limit in OpenSearch/Elasticsearch solves nothing if an ingress rejects smaller payloads. Identify the exact component returning errors and the limit enforced at each hop.

Do not raise **http.max_content_length** immediately upon seeing oversized-request errors. First shrink the bulk body and inspect for abnormal spans/documents. Raising limits forces the backend to accept and buffer huge requests, increasing memory pressure or slowing other requests. Adjust it only after assessing RAM, heap, network, write queues, and cluster capacity.

## 6. Understanding Bulk API Responses and Partial Failures

The Bulk API can return an HTTP success status while individual items inside failed. Therefore, checking only HTTP 200 is insufficient. Bulk responses contain an aggregate **errors** flag and an **items** list, where each item has its own status and error details.

Abbreviated response example:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "trace-documents",
        "_id": "doc-001",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "trace-documents",
        "_id": "doc-002",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution"
        }
      }
    }
  ]
}
~~~

The first item was written; the second was rejected due to backend overload. Bulk requests are not atomic transactions: one item failing does not roll back other successful items.

The writer must inspect per-item outcomes and classify them:

| Outcome type | Examples | Typical action |
|---|---|---|
| Success | 200, 201 | Confirm item written |
| Transient overload | 429, certain 5xx errors | Retry with backoff and bounded attempts |
| Data/mapping error | 400 from mapping or invalid document | Do not retry as-is; fix mapping or data |
| Unauthenticated/unauthorized | 401, 403 | Fix credentials or permissions; avoid rapid retries |
| Resource not found | 404 depending on endpoint/index | Check index, alias, and target configuration |
| Body too large | 413 or content-length limit error | Split batch or handle oversized document |

Exact status codes and error types vary across versions and proxies. Inspect response bodies and backend logs to classify accurately rather than relying solely on HTTP status codes.

## 7. Safe Retries and Avoiding Redundant Re-Sends

When a bulk request suffers partial failure, retrying the entire batch resends items that already succeeded. This can create duplicate documents if the writer uses auto-generated IDs or non-idempotent operations. For index operations using deterministic document IDs, re-indexing the same ID may overwrite the document yet still wastes resources and can affect semantics if the document changed.

Handling principles:

- Preserve per-item ordering matching the original request.
- Retry only items with transient, explicitly retryable errors.
- Never retry mapping errors or malformed documents without fixing root causes.
- Apply exponential backoff with jitter for 429 and transient errors.
- Bound retry attempts and total queue residency time.
- Use stable IDs or idempotency mechanisms supported by the storage integration.
- Record permanently discarded items and reasons instead of dropping silently.

Illustrative backoff strategy:

~~~text
attempt 1: wait 200 ms + jitter
attempt 2: wait 400 ms + jitter
attempt 3: wait 800 ms + jitter
...
stop when retry limit or delivery deadline is reached
~~~

Wait intervals are illustrative; tune them to backend latency and recovery behavior. When a cluster emits 429s continuously, aggressive retries worsen overload. Backoff gives write queues and shards breathing room to recover.

If a writer only supports retrying whole bulk requests, verify how it handles IDs and already-succeeded items. Never assume whole-batch retries are safe across all storage adapters.

## 8. Handling Oversized Requests and Oversized Documents

Two distinct scenarios exist:

**Batch exceeds limit while every individual document is valid**

Lower document count per batch or split the batch into smaller chunks. Receiving HTTP 413 generally means the request was rejected at the HTTP layer with no items processed, though proxy and backend specifics should be verified before automatic resending.

**A single document already exceeds the limit**

Splitting the batch will not help. Identify why the span/document is huge: excessive attributes, dense events, huge stack traces, or full request payloads accidentally recorded onto spans. Trim data at instrumentation or apply a processor to filter/cap attributes per policy.

Investigation steps:

1. Record the byte size of the bulk body and individual documents if supported by the writer.
2. Identify whether the request was blocked at the client, proxy, or backend.
3. Locate spans with abnormally large payloads and the attribute/event groups driving size.
4. Check whether sensitive data or request/response bodies are being captured onto spans.
5. Lower batch size if total body size is too large.
6. Trim or normalize attributes if a single document is oversized.
7. Raise backend limits only after evaluating resources and network hops.
8. Resend test data and confirm traces are fully queryable.

Never arbitrarily truncate a serialized JSON document mid-byte or mid-field. Doing so invalidates the payload and can drop the whole batch. If spans must be bounded, filter or truncate attributes at instrumentation/processor level following defined rules prior to serialization.

## 9. Backpressure, Queues, and Concurrent Requests

Bulk writers usually maintain a buffer or queue between the span-receiving pipeline and storage writes. When OpenSearch/Elasticsearch lags behind ingestion, queues grow. Continuing to ingest unboundedly can exhaust memory into OOM or drop spans.

Mechanisms to consider:

- **Bounded queue:** cap queued batches or queued bytes.
- **Max in-flight requests:** cap concurrent bulk requests.
- **Backpressure:** slow intake or return transient errors when queues fill if supported by the pipeline.
- **Retry queue:** separate transiently failed items from fresh batches, with bounds.
- **Flush timeout:** prevent holding batches too long under low traffic.
- **Graceful shutdown:** flush remaining buffered data within the shutdown grace window.

Raising concurrent bulk requests does not always raise throughput. Too many concurrent requests can trigger write thread pool rejections, heighten merge pressure, and degrade p99 latency. Increase concurrency incrementally while watching CPU, heap, disk I/O, queues, and 429s.

When running multiple Collectors or Jaeger replicas, total bulk requests equal the sum across all replicas. A modest per-pod concurrency can still generate heavy load as pod counts scale. Budget cluster-wide concurrency and ensure autoscaling cannot burst past storage capacity.

## 10. Placing Batching and Bulk Writers in the Jaeger v2 Pipeline

Jaeger v2 follows the OpenTelemetry Collector pipeline model to receive and process traces. The storage integration translates spans to the backend's format and API. Depending on distribution, the writer may use a dedicated exporter or storage extension; not every component exposes identical batch, queue, and retry settings.

Conceptual flow:

~~~text
Application
   |
   | OTLP
   v
Jaeger v2 receiver
   |
   v
Traces pipeline / processors
   |
   v
Storage writer or exporter
   |
   +--> Serialize span document
   |
   +--> Buffer by bytes / count / time
   |
   +--> Bulk API request
             |
             v
      OpenSearch / Elasticsearch
~~~

When auditing configuration, verify:

- Which storage component is actually compiled into the Jaeger v2 binary.
- Whether the Collector's batch processor only forms OTLP batches or if the writer maintains its own bulk buffer.
- Which component owns batch, queue, timeout, and retry thresholds.
- Endpoint, index/alias, TLS, authentication, and request timeout settings.
- Whether item-level backend errors are handled properly by the writer.

Do not confuse the pipeline's batch processor with bulk batching inside the storage writer. One OTLP batch might split into several bulk requests; conversely, a writer might aggregate multiple OTLP batches into one bulk request. Read documentation for your exact component version and observe actual requests to understand both layers.

Avoid copying an Elasticsearch/OpenSearch exporter snippet from a different Collector version into Jaeger v2 without validating its schema. Field names, component types, retry capabilities, and queues vary across distributions.

## 11. Monitoring Bulk Ingestion Health

To assess whether batch sizes fit, monitor both the writer and the backend.

| Signal | Meaning |
|---|---|
| Bulk request size bytes | Distribution of actual body sizes |
| Documents/actions per bulk | Item count per request |
| Bulk request duration | Backend request processing time |
| Bulk item failures | Failed items broken down by error type |
| HTTP 413 / content length errors | Body exceeded a layer's size limit |
| HTTP 429 / write rejections | Backend under pressure or write queue full |
| Retry count and retry age | Recovery activity and how long data is delayed |
| Queue size / queue bytes | Backlog between ingest and storage |
| Dropped spans | Data lost after retry exhaustion or queue overflow |
| Backend heap, CPU, disk, and merges | Capacity to ingest and store |

Monitor p50/p95/p99 of bulk request duration and size, not just averages. A handful of abnormally large batches can trigger spikes even while averages stay low. Track spans received by the Collector, spans sent by the writer, items acknowledged by the backend, and dropped items to catch discrepancies.

Error logs should capture useful context such as backend endpoint, index/alias, error type, batch item count, and request size. Avoid logging full documents or sensitive attributes. Trace IDs/Span IDs can be logged for investigation when data policies allow.

## 12. Tuning Example for 413 and 429 Errors

Suppose Jaeger v2 sends ~18 MiB bulk bodies through a proxy enforcing a 10 MiB limit. The OpenSearch backend accepts up to 100 MiB, yet the proxy rejects requests with HTTP 413. Raising backend limits fixes nothing because requests fail before reaching the cluster. The fix is lowering the writer's byte target below the proxy limit with headroom for payload variance, then re-testing the path.

In another case, request bodies are only 4 MiB yet OpenSearch frequently returns 429. This is not a payload-too-large error. The backend may lack write capacity, have a saturated write queue, busy shards, or excessive concurrency. Lower concurrency or send rate, apply backoff, inspect shards/heap/disk, and check whether batch size inflates request processing time.

| Error | First remediation step |
|---|---|
| 413 / request body too large | Identify limiting hop; reduce batch bytes; find abnormal documents |
| 429 / rejected execution | Backoff; lower concurrency; check write queue and cluster capacity |
| 400 / mapping exception | Inspect mapping/document; fix data or mapping deliberately |
| 401/403 | Verify credentials, roles, and index permissions |
| 5xx or timeout | Check backend health, network, and retry budget |
| Queue growing steadily | Compare ingest rate vs. storage throughput; tune backpressure and capacity |

Do not apply the same fix to 413 and 429. One concerns request size; the other usually signals current intake or processing saturation. Proper diagnosis avoids raising body limits when the backend is actually overloaded.

## 13. Deployment and Tuning Workflow

1. Identify the storage integration and running OpenSearch/Elasticsearch version.
2. Verify Bulk API endpoints, authentication, TLS, and request limits at the backend and proxies.
3. Measure serialized span/document sizes, including distribution and outlier cases.
4. Set the byte target below the smallest limit along the path.
5. Add action count and flush interval bounds to handle both large batches and low traffic.
6. Bound queues, concurrent bulk requests, and total retry budgets.
7. Verify whether the writer inspects partial item failures and retries appropriately.
8. Generate test workloads with small, medium, and large documents, mapping errors, and traffic bursts.
9. Measure throughput, request latency, 413s, 429s, queue depth, dropped spans, and backend resources.
10. Increase batch size/concurrency incrementally, keeping only changes that boost throughput without hurting latency or reliability.
11. Verify written traces via Jaeger Query/UI, checking Trace ID, span count, attributes, and parent-child relationships.
12. Document configuration, observed limits, and runbooks for 413, 429, partial failures, and queue backlogs.

## 14. Batch Trace Writing Checklist

- [ ] Storage writer and OpenSearch/Elasticsearch versions identified.
- [ ] Bulk bodies use valid NDJSON with a trailing newline.
- [ ] Byte size measured post-serialization, including metadata and newlines.
- [ ] Batches bounded by bytes, action count, and flush interval.
- [ ] Target body size is below the lowest limit across backend, proxies, and client.
- [ ] Abnormally large document sizes checked.
- [ ] Bulk responses checked at both HTTP status and per-item levels.
- [ ] Partial failures classified; only transient errors retried.
- [ ] Retries use exponential backoff, jitter, and time/attempt caps.
- [ ] IDs and write semantics support safe retries per integration behavior.
- [ ] Queues and concurrent bulk requests bounded.
- [ ] 413 distinguished from 429 and mapping errors.
- [ ] Metrics track request size, latency, item failures, retries, queues, and dropped spans.
- [ ] Written traces verified via Jaeger UI/API queries.
- [ ] Batch and component configs validated against the exact Jaeger v2 distribution.

Batching reduces overhead and boosts ingestion efficiency, yet remains sustainable only when batches are bounded by bytes, document count, and time. Check item-level partial failures, retry with backoff, bound concurrency, and pinpoint which hop enforces request size limits. Once these limits are measured and verified for your running integration, Jaeger v2 can deliver traces to OpenSearch/Elasticsearch more reliably without masking overload or data loss.
