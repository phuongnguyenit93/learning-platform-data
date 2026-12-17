# Sync vs. Async `write_mode` and What a Success Response Means

When Jaeger v2 writes traces to OpenSearch or Elasticsearch, a success response must be interpreted according to the exact stage at which the writing component acknowledges it. In synchronous (`sync`) mode, the write path typically waits for the backend's response before returning a result to the caller. In asynchronous (`async`) mode, the caller may receive a response immediately after data enters a queue or passes to a background worker, while the actual backend write has not yet completed.

This distinction directly affects latency, throughput, and the ability to detect data loss. A success response does not always mean a trace is already queryable in the Jaeger UI. You must identify which layer emitted the response: application, OTLP receiver, processor, exporter, queue, or OpenSearch/Elasticsearch. This article explains how to interpret `write_mode` semantics, verify write outcomes, and handle common operational scenarios in the Jaeger v2 module.

## 1. Path of a Trace to OpenSearch/Elasticsearch

A trace typically comprises multiple spans. Applications create spans using an OpenTelemetry SDK or agent, and an exporter sends them over OTLP. Jaeger v2 ingests traces, runs processors, and forwards data through the storage exporter to the configured backend.

Conceptual flow:

~~~text
Application / OpenTelemetry SDK
          |
          | OTLP
          v
Jaeger v2 receiver
          |
       processors
          |
    storage exporter
          |
    write_mode / queue
          |
          v
OpenSearch / Elasticsearch
          |
       refresh/index
          |
          v
Jaeger Query / UI
~~~

Several distinct acknowledgement boundaries exist along this path:

- The SDK confirms the export request was sent or received an OTLP endpoint response.
- The receiver confirms the request was accepted at the Collector layer.
- Processors may forward, reject, or drop data.
- The exporter may wait for the backend write to finish or enqueue the data.
- OpenSearch/Elasticsearch returns the index or bulk operation result.
- Search APIs see documents only after refresh makes them searchable.

Always read a response alongside the layer that produced it. If an exporter returns success after enqueuing, that carries a different meaning from a response returned after OpenSearch confirms a bulk write.

## 2. How `write_mode` Sync and Async Differ

`write_mode` expresses the waiting policy during writes, though exact semantics depend on the storage adapter and Jaeger v2 distribution version running. Before deploying, consult the configuration reference of your exact binary to verify which components support sync and async, where queues live, and when responses return.

General model:

| Aspect | Sync | Async |
|---|---|---|
| When caller gets response | After backend write completes or errors | Possibly after enqueue/handoff to worker |
| Write request latency | Depends on backend latency | Usually lower for caller |
| Throughput | Bounded by backend response time and concurrency | Can absorb bursts via queue/workers |
| Backend errors | Can propagate directly in the write flow | May surface after the initial response |
| Backpressure | Propagates more clearly to caller when backend slows | Depends on queue capacity and full-queue policy |
| Risk on process stop | In-flight data may fail; caller typically sees error if unacknowledged | Data residing only in an in-memory queue may be lost |
| Error observability | Response path and backend logs | Must monitor workers, queues, retries, and backend |

Do not interpret async as "guaranteed background write success." Async merely decouples work acceptance from write completion. Data durability depends on whether queues are persistent, whether retries function, and whether workers verify final outcomes.

## 3. What a Success Response Means in Sync Mode

In sync mode, the write path waits for the backend's reply. When the caller receives success, the write operation has typically completed under the storage adapter's write semantics. This is stronger than enqueue success, yet you must still understand what the backend confirmed.

With OpenSearch/Elasticsearch, an index or bulk call spans several outcome layers:

1. The HTTP/gRPC request reaches the endpoint.
2. The backend processes the request and returns a status.
3. For bulk requests, each item is indexed/updated/deleted individually.
4. The backend may report partial item success alongside partial item failure.
5. Documents are confirmed written yet may not appear immediately in search because refresh has not run.

For the Bulk API, HTTP 200 does not automatically mean every item succeeded. Check the aggregate errors field and per-item status/errors. If an adapter inspects only HTTP status while ignoring item-level errors, callers can receive success even though some spans failed to write.

A sync success response should be read as "the storage adapter received success confirmation under the write operation's contract." To confirm a trace is searchable, verify search visibility and query by trace ID.

## 4. What a Success Response Means in Async Mode

In async mode, the caller can receive success once data enters a queue or is picked up by a worker. At that moment, OpenSearch/Elasticsearch may not have received the write request yet.

Milestones can be broken down as:

- **Accepted:** the async component receives data and accepts it for processing.
- **Queued:** data sits in a queue waiting for a worker.
- **Dispatched:** a worker sends the request to the backend.
- **Indexed:** the backend confirms the document or bulk item was written.
- **Searchable:** the document becomes discoverable in search after refresh.

Not every implementation exposes all these states to callers. Some only report enqueue success/failure; indexed status is tracked via logs, metrics, or worker outcomes. Check the adapter's actual contract.

If a success response confirms only enqueue, it does not prove durable storage. If the queue is in-memory and the process restarts before workers finish writing, queued data can be lost. Persistent queues improve durability yet still depend on the filesystem, checkpoints, flushes, retries, and queue implementation recovery.

## 5. Why Write Success Does Not Immediately Mean Search Visibility

OpenSearch/Elasticsearch decouples writing/indexing from immediate search visibility. A document can be indexed successfully yet remain absent from search results until its shard refreshes.

Concepts to distinguish:

| Concept | Meaning |
|---|---|
| Write accepted | Backend received the write request |
| Item indexed | Specific item processed successfully |
| Refresh | New segments opened so search can see documents |
| Searchable | Document appears in search queries |
| Replicated | Shard replicas updated per replication policy |

Refresh makes new data searchable. It differs from durability and differs from exporter responses. Depending on backend configuration, an acknowledged write may wait up to the refresh interval before appearing in Jaeger Query.

Some APIs accept refresh flags or wait-for-refresh parameters, yet forcing frequent refreshes hurts performance. Do not force a refresh per trace solely for instant UI updates without explicit justification. Balance visibility delay against throughput and indexing cost.

## 6. Bulk API and Per-Item Errors

Jaeger storage adapters can group multiple spans into bulk requests for throughput. Bulk requests lower network overhead and leverage OpenSearch/Elasticsearch batch indexing.

However, a single bulk response can contain both successful and failed items. Common causes include:

- Mapping conflicts from attributes with inconsistent data types.
- Oversized documents exceeding configured limits.
- Rejected executions when thread pools or shards are saturated.
- Read-only index blocks triggered by disk watermarks.
- Authentication/authorization failures on target indices or aliases.
- Missing indices or unapplied templates/mappings.
- Version conflicts depending on operation and document ID strategy.

Illustrative response example:

~~~json
{
  "errors": true,
  "items": [
    { "index": { "status": 201 } },
    { "index": { "status": 400, "error": { "type": "mapper_parsing_exception" } } }
  ]
}
~~~

Here the overall HTTP response may be 200 while one item failed. The adapter must inspect per-item results to decide retryability. Mapping errors normally will not succeed on retry; overload errors may succeed after backoff. Endless retries on permanent errors grow queues and strain the backend.

## 7. Retries, Backoff, and Duplicate Write Risk

When the backend is temporarily unavailable or rejects requests from overload, retries help persist data once the backend recovers. A retry policy should include:

- Distinguishing retryable from non-retryable errors.
- Exponential backoff with jitter to avoid synchronized worker retries.
- Limits on retry attempts or maximum retry duration.
- Queue bounds and defined overflow behavior.
- Metrics for retry counts, exhausted retries, and dropped items.
- Idempotency or deterministic document IDs if supported by the adapter.

Retries can resend a bulk request where some items already succeeded. If the operation is not idempotent or the backend generates fresh document IDs per write, retries can create duplicate records. Prevention depends on how the Jaeger storage adapter identifies spans/documents; never assume every backend uses the same ID strategy.

For item-level errors, retries should target only failed items if supported by the implementation. Resending the whole batch is simpler yet requires understanding duplicate behavior and the cost of rewriting already-succeeded items.

## 8. Queues and Backpressure in Async Mode

Queues decouple intake rate from backend write speed. If apps send 20,000 spans/second while OpenSearch processes 12,000 spans/second, a queue absorbs brief bursts. However, if intake stays above output, the queue fills until capacity is reached.

Simple model:

~~~text
OTLP receiver
     |
     v
Async queue -----> worker(s) -----> OpenSearch
     |                  |
     |                  +---- retry/backoff
     |
     +---- queue full -> reject/drop per policy
~~~

Metrics to track:

- Queue size and queue utilization.
- Enqueued and dequeued item counts.
- Queue wait time.
- Worker throughput and active worker count.
- Backend request latency.
- Retry counts, retry exhaustion, and failed item counts.
- Rejected or dropped spans.
- Memory/disk consumed by the queue.

If a queue grows steadily, enlarging queue size only delays saturation; it never fixes a throughput deficit. Find the bottleneck: backend indexing, shard distribution, bulk size, network, CPU, disk, or worker count. Over-scaling workers can also overwhelm OpenSearch further.

## 9. Choosing Sync or Async by Requirements

Neither mode is universally best across all workloads. Choice depends on immediate write-confirmation needs, ingest load, tolerance for data loss, and latency budgets.

| Scenario | Consideration | Reason |
|---|---|---|
| Moderate load needing immediate write error feedback | Sync | Callers receive backend errors more directly |
| Short bursts with steady post-burst backend capacity | Async with queue | Queue absorbs temporary intake spikes |
| Minimizing ingest-path latency | Async | Decouples callers from backend write time |
| Zero tolerance for losing queued data | Async only with verified persistent queue recovery; otherwise sync | In-memory queues lack sufficient durability |
| Backend chronically overloaded | Do not merely switch modes | Fix capacity, shards, batching, or ingest rate |
| Debugging mapping/item-level errors | Sync can improve visibility | Errors surface closer to the write call, adapter-dependent |

When comparing modes, test identical workloads under identical backend conditions. Record ingest p50/p95/p99, span throughput, queue delay, backend latency, error rate, and the share of traces queryable after a normal refresh interval.

## 10. Configuring and Verifying `write_mode`

Field names, configuration paths, and semantics of `write_mode` depend on the packaged Jaeger v2 storage component. Never copy YAML from another version or plugin if the active schema does not support that field.

Conceptually illustrative configuration:

~~~yaml
storage:
  backend: opensearch
  write_mode: sync  # or async, if supported by the current adapter
  queue:
    enabled: true
    capacity: 10000
~~~

This is pseudo-configuration illustrating options, not runnable Jaeger v2 YAML. Inspect the documentation and schema of the storage extension/exporter in your exact binary. Some adapters use separate queues or do not expose `write_mode` directly; never add unsupported fields.

Configuration verification workflow:

1. Identify your running Jaeger v2 version and distribution.
2. Check the packaged OpenSearch/Elasticsearch storage component.
3. Confirm `write_mode` is supported on that component and verify valid values.
4. Check whether queuing is enabled, whether it is in-memory or persistent, and its capacity.
5. Identify the exact condition that triggers a success return in each mode.
6. Verify retries, timeouts, and partial bulk failure handling.
7. Test with a known trace ID and confirm data lands in the backend.

## 11. Testing Response Semantics

You can validate `write_mode` in staging through controlled experiments:

**Test A – Healthy backend**

- Send a batch of traces with known trace IDs and span IDs.
- Record send time, response time, and response status.
- Inspect exporter logs and backend bulk outcomes.
- Query by trace ID after refresh.
- Compare span counts and attributes.

**Test B – Slow backend**

- Inject controlled latency in the test environment.
- Measure caller latency in sync vs. async.
- Track queue size and queue wait time in async.
- Confirm whether success returns before or after backend indexing.
- Check whether backpressure propagates to the receiver or the queue keeps growing.

**Test C – Backend rejecting writes**

- Use a test index with incompatible mappings or controlled resource limits.
- Inspect HTTP statuses and item-level bulk errors.
- Confirm sync returns errors per contract.
- Confirm async records worker errors, retries, or transitions to failure states.
- Check how many spans are actually queryable.

**Test D – Process restart with queued data**

- Run only in test environments.
- Build a queue backlog and restart the Collector/Jaeger process.
- Check surviving data after restart.
- Compare in-memory vs. persistent queue results if both modes are supported.
- Record lost, retried, or recovered spans.

Never run fault tests in production. Use isolated indices, dedicated trace IDs, and bounded load to protect live data.

## 12. Observability and Alerting

A write-path dashboard should include at least these signal groups:

| Group | Metrics/logs to watch | Abnormal signs |
|---|---|---|
| Ingest | Accepted/refused spans, OTLP request errors | Receiver falling behind or upstream errors |
| Queue | Queue size, utilization, enqueue/dequeue, wait time | Queue growing continuously or hitting capacity |
| Worker | Active workers, throughput, processing errors | Workers stalled or stopped |
| Backend | Bulk latency, rejected requests, item failures | OpenSearch overloaded or mapping errors |
| Retry | Retry count, backoff, exhausted retries | Sustained backend failures or retry storms |
| Search | Query latency, refresh lag, trace lookup results | Writes acked yet traces not searchable |
| Runtime | Memory, CPU, disk, restarts | Queuing or indexing exhausting resources |

Exact metric names depend on component and version. Use telemetry exposed by your actual Jaeger/Collector and OpenSearch exporter rather than assuming uniform metric names across distributions.

Alerts should distinguish:

- Brief high queue utilization.
- Queue growing continuously under steady traffic.
- Rising bulk item failures or rejected requests.
- Exhausted retries or non-zero dropped spans.
- Backend write latency exceeding thresholds.
- Traces reported sent yet unqueryable beyond expected refresh intervals.

## 13. Common Misinterpretations of Responses

| Observation | Misinterpretation | Accurate understanding |
|---|---|---|
| Async returns success | Trace was durably written | May only be enqueued; verify backend write |
| Sync returns success | Trace is immediately searchable | May require a refresh before queries see it |
| Bulk HTTP 200 | All spans were written | Check `errors` flag and per-item statuses |
| Queue accepted data | Queue guarantees zero data loss | In-memory queues lose data on process restart |
| Retries enabled | Every error will self-heal | Mapping/auth errors generally never succeed via retry |
| Trace not immediately found | Write failed | Check refresh visibility and target index/alias |
| Larger queue is safer | Big queues solve overload | Only buys buffer time; backlogs still grow under throughput deficits |
| Async is faster | End-to-end processing is faster | Caller latency drops while queue delay rises |

## 14. Best Practices

- Clearly identify which layer returns success and what condition triggers it.
- Validate `write_mode` schemas against your exact Jaeger v2 storage adapter; do not deploy pseudo-configs.
- With sync, verify both backend status and partial bulk item failures.
- With async, measure queues, workers, retries, and backend completion; never equate enqueue success with durable writes.
- Rely on persistent queues only after verifying restart recovery and disk limits.
- Separate retryable from permanent errors; use backoff, jitter, and retry caps.
- Monitor full queues, dropped spans, bulk errors, rejected requests, and storage latency.
- Distinguish write acknowledgement from refresh/search visibility.
- Validate written data using known trace IDs and span counts.
- Benchmark p95/p99, throughput, and error rates under identical loads before choosing a mode.
- Check duplicate/retry semantics and the adapter's document ID strategy.
- Test backend outages, partial bulk failures, and process restarts in staging before broad rollout.

## 15. Summary

Sync mode generally waits for the backend write outcome before replying to the caller; async mode can reply as soon as a queue or worker accepts the work, leaving OpenSearch/Elasticsearch writes to happen later. Consequently, success in sync and success in async carry different guarantees. Identify which layer issues responses, whether queues are persistent, and how background write errors are surfaced.

Even after a backend confirms a write, documents may still wait for refresh before appearing in search. The Bulk API can also return HTTP 200 while individual items fail. When operating Jaeger v2, verify item-level outcomes, queue/retry metrics, backend metrics, and trace lookup by ID. Pick sync or async based on latency, throughput, backpressure, and durability requirements verified on your exact storage adapter and version.
