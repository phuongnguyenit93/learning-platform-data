# Transient Errors, Permanent Errors, and Handling Unwritable Documents

When Jaeger writes traces to storage, not every error should be handled the same way. An overloaded Elasticsearch or OpenSearch cluster may temporarily reject a bulk request and then accept it once load subsides. Conversely, a span carrying an attribute that conflicts with the mapping will be rejected on every retry. Retrying the first error preserves data; infinitely retrying the second can stall the entire batch or Kafka partition.

Jaeger v2 must distinguish connection/request-level errors from per-document errors. With Elasticsearch and OpenSearch, synchronous write mode reads per-item outcomes in the `_bulk` response to separate transient errors from permanently rejected documents. Once classified, operators decide whether to keep failing for retries, intentionally drop the bad document, or route rejected spans to a dead-letter pipeline.

## 1. Classify Errors Before Choosing an Action

A storage error can occur at several layers:

- Backend connection: DNS, TLS, timeouts, or unavailable nodes.
- Entire request: backend overload, request rejection, or payload exceeding limits.
- Individual document in a bulk request: mapping conflict, wrong data type, or validation violation.
- Pipeline: full queue, expired retries, processor returning success prematurely, or receiver marking offsets at the wrong time.

Do not inspect only the HTTP status code and decide to drop. Determine whether the error applies to the entire request or a single document, whether retrying can resolve it or data/configuration must be fixed, and whether storage results propagated back to the receiver.

| Error group | Examples | Characteristics | Initial action |
| --- | --- | --- | --- |
| Transient transport/backend | Timeout, connection reset, node unavailable | Likely to succeed once backend recovers | Retry with backoff |
| Transient due to load | HTTP 429, certain 5xx errors such as 502/503/504 | Backend is overloaded or temporarily unavailable | Hold batch, retry, and apply backpressure |
| Auth/permission error | HTTP 401 or 403 | Rarely self-resolves on retry | Fix credentials, roles, or policies |
| Permanent document rejection | Mapping conflict, parse/validation error in bulk item | Same document will keep being rejected | Fix data/schema or use drop/DLQ |
| Whole-request rejection | HTTP 413 due to payload exceeding limit | No per-item results available to handle individually | Adjust batch size/limits or fix oversized document |

HTTP 401/403 should never be treated as poison spans. These are usually configuration or access-control failures affecting the entire backend; dropping spans would hide an operational incident. Likewise, a request-level HTTP 413 does not mean an individual item was classified as a permanent error. Inspect request size, `http.max_content_length` limits, and bulk configuration before deciding.

## 2. Transient Errors: Retain the Batch and Retry

Transient errors are failures likely to disappear when external conditions change. Common examples:

- Elasticsearch/OpenSearch returns HTTP 429 due to indexing pressure or saturated thread pools.
- A node is temporarily unavailable or a load balancer routes requests to a restarting node.
- Network interruption, connection reset, or transient DNS resolution failure.
- Request timeout while the backend is still processing.
- Backend returns 5xx due to a temporary outage or overload.

For transient errors, Jaeger should return the write error to the pipeline so the batch is retried. Do not mark the Kafka offset as succeeded and do not drop spans simply because the backend is busy. Retries should use exponential backoff or increasing wait intervals with a maximum cap to avoid adding load while the backend recovers.

Example scenario:

~~~text
Ingester sends bulk batch
        |
        v
Elasticsearch returns 429
        |
        v
Storage returns error to pipeline
        |
        v
Exporter retries after backoff
        |
        +---- Backend recovered? ---- No ----> Keep retrying
        |
       Yes
        |
        v
Bulk write succeeds
        |
        v
Receiver marks/commits offset
~~~

Retries must preserve the batch's data unchanged. In Jaeger's Elasticsearch implementation, span documents derive `_id` deterministically from span content. If the backend wrote part of a batch but the acknowledgement was lost, rewriting the same spans into the same index overwrites the previous documents rather than creating duplicates. This idempotent behavior makes retries safer, though it does not turn the whole pipeline into an exactly-once transaction.

## 3. Permanent Errors and Poison Documents

A **poison document** is a document repeatedly rejected by the backend because its content or schema is invalid. Retrying the identical payload without fixing the root cause will not change the outcome.

Examples:

- A span sends `http.response.status_code` sometimes as an integer and other times as an object or string incompatible with the existing mapping.
- An attribute with the same name is written with conflicting data types.
- A field value violates backend mapping or validation rules.
- A document contains structure the backend cannot parse.

In Elasticsearch/OpenSearch, the synchronous writer inspects per-item statuses in the `_bulk` response. It can separate transiently failing items, such as 429 or node unavailable, from permanently rejected items, such as mapping or validation errors. Transient errors fail the batch so the pipeline retries; poison documents follow the `poison_pill_handling` policy.

Do not label every HTTP 4xx as a poison document. For instance, HTTP 413 can be a whole-request error because the payload exceeded `http.max_content_length`; in that case, the backend returns no per-document status. Distinguish item-level errors inside a bulk response from request-level errors before configuring drops.

## 4. Why Is `write_mode: sync` Required for Classification?

Elasticsearch and OpenSearch offer two span write modes:

| Mode | Behavior | Consequence when backend rejects |
| --- | --- | --- |
| async (default) | Spans go into a client-side buffer and are written by background workers | Pipeline may already have received success before bulk fails; errors are only logged/counted |
| sync | Each batch is written via a synchronous `_bulk` request | Storage waits for response, inspects each item, and returns an error if any span fails to save |

The `poison_pill_handling` setting takes effect only in `sync` mode. In `async` mode, documents rejected by the backend are logged by the bulk buffer, but are neither retried nor turned into errors propagated back to the receiver.

Example backend configuration:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: fail
          bulk_processing:
            max_bytes: 5000000
~~~

For OpenSearch, use the `opensearch` component and the corresponding configuration for your Jaeger version. Sync mode ensures storage returns genuine results only if indices keep `index.translog.durability: request`. If an index sets durability to `async`, the backend can acknowledge before the translog syncs to disk.

Nor does a successful `_bulk` response mean traces appear immediately in search. Elasticsearch/OpenSearch use a refresh interval, typically defaulting to around one second. Durability and search visibility are separate concepts.

## 5. Three Ways to Handle Poison Documents

With Elasticsearch/OpenSearch in `sync` mode, three operational choices exist:

| Handling approach | Config/choice | Outcome |
| --- | --- | --- |
| Fail (`fail`) | `poison_pill_handling: fail` | Batch returns error and is retried; partition may stall until document or mapping is fixed |
| Intentional drop (`drop`) | `poison_pill_handling: drop` | Rejected document is logged/counted and removed from batch; batch can complete |
| Dead-letter | Declare `jaeger_storage_exporter` under `connectors` and wire output to a separate pipeline | Backend-rejected spans are routed to a sink for investigation or reprocessing |

`fail` is the default and suits environments where zero span drops are permitted and operators monitor stalled partitions and resolve poison documents promptly. `drop` fits when a small number of malformed spans can be discarded under an approved policy and ingestion must keep flowing. Dead-letter fits when rejected spans must be retained while letting the main stream proceed.

No single option fits every system. Base the decision on retention requirements, trace data sensitivity, remediation capability, and acceptable partition stall duration.

## 6. Retaining with `fail` and Fixing the Root Cause

When `poison_pill_handling: fail` is set, storage returns a batch error whenever a document is permanently rejected. With a Kafka ingester, the record containing that document is not marked/committed, so the partition holds its position and may pause. Subsequent records on the same partition cannot bypass the poison record.

This policy avoids automatically discarding data, but requires an operational workflow:

1. Record the topic, partition, offset, and trace/span ID of the failing document.
2. Read the reason from logs or bulk item error details.
3. Determine whether the fault lies in span data or in mappings/templates.
4. Fix instrumentation or schemas/mappings via a controlled plan.
5. Verify the document can be written after the fix.
6. Let the consumer retry the record and watch lag drop.

If the error stems from a mapping issue, do not delete production indices to "try again". Identify the conflicting field and data type, inspect templates, and plan a reindex or migration if needed. If the fault lies inside a span, locate the instrumentation emitting the invalid type and decide how to handle the stuck record.

`fail` can stall a partition indefinitely if no human or automation resolves poison documents. Never run this policy unattended without alerts and a runbook.

## 7. Dropping Bad Documents with `drop`

With `poison_pill_handling: drop`, the synchronous writer removes documents permanently rejected by the backend, logs/increments metrics, and lets the batch succeed if no transient errors remain. If the same batch contains both a poison document and a transient error, the transient error still fails the batch for retry; the poison document can be identified again on the subsequent retry.

Example:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://elasticsearch:9200
          write_mode: sync
          poison_pill_handling: drop
~~~

In this configuration, an item-level mapping error is dropped per policy; HTTP 429 or node unavailable still fails the batch for retries. `drop` is not a way to handle a down backend and should never mask 401/403, 5xx, or connection failures.

In exchange, dropped spans cannot be queried in Jaeger. Log counts and reasons, alert on abnormal rate spikes, and retain enough context to trace down the source of bad data. A sudden spike can indicate a deployment just altered schemas or an instrumentation library began emitting a different attribute type.

## 8. Dead-Letter Pipeline to Retain Rejected Spans

A dead-letter pipeline (DLQ) routes spans permanently rejected by storage to a separate stream. The sink can be a dedicated Kafka topic, a file, or another OTLP endpoint. Operators can inspect payloads, analyze reasons, fix data, or replay after adjusting mappings.

In Jaeger v2.23, `jaeger_storage_exporter` can operate as a traces-to-traces connector when declared under `connectors` instead of `exporters`. The connector writes batches to storage like a normal exporter while forwarding spans terminally rejected by the backend to an output pipeline.

Condensed example using Kafka as the dead-letter sink:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [kafka]
      processors: []
      exporters: [jaeger_storage_exporter]

    traces/dead_letter:
      receivers: [jaeger_storage_exporter]
      exporters: [kafka/dead_letter]

connectors:
  jaeger_storage_exporter:
    trace_storage: primary
    retry_on_failure:
      enabled: true
      max_elapsed_time: 0
    queue:
      wait_for_result: true
      block_on_overflow: true
      sizer: bytes
      num_consumers: 1
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

exporters:
  kafka/dead_letter:
    brokers: [kafka:9092]
    traces:
      topic: jaeger-spans-dead-letter
    sending_queue:
      enabled: false
    producer:
      max_message_bytes: 8388608

extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls: [https://elasticsearch:9200]
          write_mode: sync
          poison_pill_handling: fail
~~~

These are key configuration excerpts illustrating the topology, not a complete production file. Wire in the Kafka receiver, broker auth/TLS, storage credentials, and real endpoints for your environment. `jaeger_storage_exporter` is declared under `connectors` to provide an output pipeline for rejected spans; storage keeps `poison_pill_handling: fail` so the connector receives rejection reasons.

Several critical conditions apply:

- The DLQ exporter must write synchronously. The sink's `sending_queue` must be disabled; if it merely enqueues and returns success, the connector can acknowledge the batch before the DLQ actually holds the spans.
- If using Kafka, `producer.max_message_bytes` and broker `message.max.bytes` must be large enough to carry all failed spans of a batch sent as one record.
- The sink must reject the entire request if unable to store it. An OTLP HTTP endpoint returning partial success while still signaling request success can silently lose spans.
- Sink retries must cover brief outages. When the sink cannot accept spans, the connector must return an error so the batch is retried.

The per-item rejection dead-letter connector currently applies to Elasticsearch and OpenSearch in sync mode. For other backends, the connector still writes to storage like an exporter, yet has no rejected-span payload to emit to a DLQ through this mechanism.

## 9. Span Reason in the Dead-Letter

Spans routed into the DLQ are copies of the original spans with an added attribute:

`jaeger.storage.rejection_reason`

This attribute holds the backend's rejection reason, such as a mapping or validation error. It can be used to group errors by category, identify fields needing fixes, and prioritize remediation.

Do not treat a DLQ as unbounded permanent storage. Enforce retention, size caps, access control, and alerts on routed span counts. Traces can contain sensitive details; the DLQ requires protection equivalent to trace storage.

A safe replay workflow:

1. Sample spans from the DLQ and read `jaeger.storage.rejection_reason`.
2. Identify the offending field and instrumentation source.
3. Fix the data or mapping in a test environment.
4. Verify the corrected span writes cleanly to storage.
5. Select a small batch from the DLQ to replay.
6. Check trace ID/span ID; avoid bulk replays before verifying.
7. Record processed spans and follow your policy for deleting or retaining original DLQ records.

Replaying the untouched original payload without fixing the root cause will trigger backend rejection again. If mappings are modified, consider effects on historical data and query compatibility.

## 10. Whole-Request Errors: Oversized Bulk Payloads and Size Limits

Not every permanent error surfaces as a single bulk item. For example, if one document or an entire batch exceeds `http.max_content_length`, Elasticsearch may return HTTP 413 for the entire request. When rejected at this level, the writer receives no per-item results to apply `poison_pill_handling`.

In that situation:

- Inspect batch sizes and the largest document size.
- Lower `bulk_processing.max_bytes` to split batches into smaller requests.
- If a single document exceeds limits, fix or filter that document per data policy.
- Raise `http.max_content_length` only with justification after evaluating memory, network, proxies, and cluster-wide limits.

`bulk_processing.max_bytes` limits Jaeger's bulk request size. In sync mode, batches larger than this limit are split across multiple `_bulk` requests. Raising the limit will not fix a malformed document or a mapping-conflicting field.

## 11. Data That Cannot Be Serialized Before Sending to Storage

Distinct from backend rejections are documents that fail JSON encoding. For example, a span attribute containing non-finite numbers such as `NaN` or `Infinity`. The Elasticsearch writer may log and skip such spans before issuing a request; the backend never sees them to return a bulk item error, so `poison_pill_handling` and the DLQ do not receive them via the normal rejection flow.

This is a telemetry quality bug at the source. You should:

- Inspect instrumentation and attribute data types.
- Emit only values conforming to data types representable in OTLP and JSON.
- Normalize or strip invalid values prior to export.
- Monitor writer logs/metrics to detect skipped spans.

Do not rely on `drop` to handle serialization errors; the document never reached the backend for writer classification. If you need raw payloads preserved for investigation, implement pre-exporter validation checks or a dedicated quarantine pipeline.

## 12. Direct OTLP Ingest vs. Kafka Ingester Retry Handling

Storage errors can be retried only if propagated back to a layer capable of retaining the data.

| Ingest path | Who holds data on storage error? | How retries work |
| --- | --- | --- |
| Application → OTLP → Jaeger | Client-side SDK/agent holds batch in buffer | Jaeger returns gRPC `Unavailable` or HTTP `503`; client retries within its retry budget |
| Collector → Kafka → Ingester → Storage | Kafka holds records until offsets advance | Ingester holds offsets, retries exporter, or re-reads records after rebalance |

For direct OTLP ingest, Jaeger v2.23 recommends the exporter not perform long-running retries on the client's behalf. Storage returns errors synchronously, the pipeline awaits the result, and the receiver replies with a retryable error so the SDK/agent backs off and resends. If Elasticsearch/OpenSearch encounters a poison document, use drop or dead-letter so clients are not forced to retry an unstorable span forever.

For a Kafka ingester, you need:

- Kafka receiver with `message_marking.after: true` to mark offsets only after pipeline completion.
- `on_error: false` so failing records are not skipped.
- Exporter retrying transient errors with `max_elapsed_time: 0` if non-expiring retries are desired.
- Exporter queue using `wait_for_result: true` and `block_on_overflow: true`.
- No fire-and-forget batch processor in the traces pipeline.
- Storage using `sync` mode if bulk errors must propagate back to the pipeline.

Missing any one of these conditions allows storage to fail while the receiver already acknowledged the record, or the pipeline to return success before storage finishes writing.

## 13. Configuring Retries by Error Type

A sound retry policy balances durability with recoverability:

| Scenario | Retry? | Notes |
| --- | --- | --- |
| HTTP 429 | Yes | Slow down, back off, and let backend recover |
| HTTP 502/503/504 | Yes | Transient gateway/backend error |
| Connection reset/timeout | Yes | Backend may have written while ack was lost; requires idempotent writes |
| HTTP 401/403 | Do not infinitely retry like a data error | Fix credentials/roles; alert operators |
| Bulk item mapping conflict | Do not endlessly repeat identical payload | Fix schema, monitored fail, drop, or DLQ |
| Whole-request HTTP 413 | Do not repeat identical request size | Split batches or adjust limits |
| JSON serialization error | Do not retry identical value | Fix instrumentation/attributes before export |

The Jaeger storage exporter does not enable retries automatically for every topology. For a Kafka ingester, non-expiring retries keep partitions from dropping records during transient backend outages. For direct OTLP, retries belong primarily in the SDK/agent; long retries in the Collector hold requests open while clients already run their own retry loops.

## 14. Observability and Alerting

To distinguish backend overload from poison documents, monitor both logs and metrics:

- Rates of HTTP 429, 5xx, timeouts, and connection errors from storage.
- Retry counts and how long batches stay in retry.
- Bulk item rejections by status/reason.
- Queue occupancy, queue overflows, and wait durations.
- Kafka consumer lag per partition.
- Spans dropped due to poison handling.
- Spans routed into the dead-letter pipeline.

Jaeger's dead-letter connector emits the metric `jaeger_storage_exporter_dead_letter_spans`. Steady increases can indicate a small trickle of malformed spans; sudden spikes can reveal a recent mapping/template change rejecting an entire class of data.

For Kafka, monitor consumer group lag directly from brokers. A partition paused due to a failing record may stop emitting receiver lag metrics; a disappearing series does not mean lag dropped to zero.

Set alerts for:

1. Sustained rise in storage 429/5xx.
2. Exporter retries exceeding normal duration thresholds.
3. Continuously rising Kafka lag or stalled partition offsets.
4. Sudden spike in dead-letter spans.
5. Poison drops exceeding acceptable thresholds.
6. Exporter queue nearing full or frequently blocking.

Logs should include backend, index, HTTP status, trace ID/span ID when possible, and rejection reason. Avoid logging sensitive span attributes in full; retain only what is needed for investigation.

## 15. Diagnostic Procedure When a Span Is Missing from Jaeger

Trace from source to storage instead of starting by resetting Kafka offsets:

1. Verify the application created the span and the exporter sent OTLP successfully.
2. Verify the Collector/Jaeger receiver accepted the span.
3. Check whether sampling or processors dropped the span.
4. Confirm the storage exporter uses `write_mode: sync` if backend errors must be surfaced.
5. Check whether the pipeline includes a batch processor or an exporter queue that does not wait for results.
6. Read bulk logs to separate request-level failures from per-item rejections.
7. If transient, check retries/backoff, queues, and backend health.
8. If terminal rejection, check `poison_pill_handling`, DLQ, and mappings.
9. If HTTP 413, check batch sizes and payload limits.
10. If a document failed serialization, fix the attribute source and re-verify.
11. For Kafka, check topic, partition, offset, consumer group lag, and mark/commit timing.
12. After fixing, replay a small sample and verify the trace is found by trace ID.

Avoid deleting indices, advancing offsets, or enabling global drops before locating where the failure occurred. Those actions can convert a transient outage into irreversible data loss.

## 16. Lab Exercise

Deploy Jaeger v2 with a Kafka ingester and Elasticsearch in a lab environment. Prepare reproducible scenarios:

1. Temporarily stop Elasticsearch or block connections from the ingester to induce timeouts.
2. Generate high enough write load to trigger HTTP 429 from the backend.
3. Send spans carrying attributes that cause mapping conflicts.
4. Send a document/batch exceeding request limits to observe HTTP 413.
5. Emit an attribute with a `NaN` value to observe pre-storage serialization errors.

For each scenario:

- Record status codes and determine whether errors are request-level or item-level.
- Verify whether the pipeline received the storage error or returned early success.
- Observe Kafka offsets, consumer lag, and retry counts.
- Test `poison_pill_handling: fail` to watch the partition hold the bad record.
- Test `drop` in the lab environment and verify batches proceed after the offending span is logged.
- Configure the dead-letter connector and verify rejected spans appear in the separate topic with `jaeger.storage.rejection_reason`.
- Restore the backend and verify transient errors retry cleanly and valid traces appear in Jaeger.

The exercise is complete when you can distinguish transient errors, auth errors, poison documents, whole-request errors, and serialization errors; explain the limits of `fail`/`drop`; configure a DLQ; and demonstrate that retries advance offsets only after valid data is stored or bad spans are routed to quarantine.

## 17. References

- [Jaeger v2.23 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): storage acknowledgements, pipeline blocking, direct OTLP, Kafka ingester, and dead-letter pipelines.
- [Jaeger v2.23 – Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): sync/async writes, classifying transient failures, poison pills, idempotent writes, and HTTP 413.
- [Jaeger v2.23 – OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/): OpenSearch backend configuration and synchronous write mode.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): Kafka receiver, consumer groups, offsets, retries, and sizing.
- [Jaeger v2.23 – Sync Kafka Ingester Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester-sync.yaml): reference configuration for sync storage and at-least-once delivery.
- [Jaeger v2.23 – Dead-letter Kafka Ingester Example](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-kafka-ingester-dead-letter.yaml): connector and dead-letter pipeline configuration.
