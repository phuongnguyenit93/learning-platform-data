# BulkIngester, Per-Item Failures, and Backpressure Control

When an application must write thousands or millions of documents, sending individual index requests incurs heavy HTTP, serialization, and shard-coordination overhead. The Bulk API batches multiple index, create, update, or delete operations into one request to boost throughput. However, the Bulk API does not guarantee all operations in a request succeed together: a single response can contain successful items mixed with failed items.

The Java API Client provides `BulkIngester` to batch operations by count, byte size, and time interval, automatically dispatch requests, cap concurrent in-flight requests, and apply backpressure when Elasticsearch slows down. The application must still detect per-item errors, decide which operations may be retried, persist items needing manual intervention, and ensure data is not duplicated or overwritten out of order.

This lesson focuses on three operational capabilities: configuring `BulkIngester`, properly handling request-level and item-level errors, and throttling ingestion rate to match the cluster's actual capacity.

## 1. The Bulk API and Why Responses Can Partially Succeed

The Bulk API accepts multiple operations in one request. Each operation consists of a metadata line describing the action and, depending on the action type, a subsequent source or payload line. The wire format is NDJSON: each JSON object sits on its own single line without pretty-printing, and the final line must end with a newline.

Example:

~~~http
POST /orders-write/_bulk
Content-Type: application/x-ndjson

{ "index": { "_id": "order-1001" } }
{ "orderId": "order-1001", "status": "PAID", "amount": 125000 }
{ "index": { "_id": "order-1002" } }
{ "orderId": "order-1002", "status": "PENDING", "amount": 89000 }
{ "delete": { "_id": "order-1003" } }
~~~

The Bulk API supports four primary actions:

| Action | Meaning | Subsequent payload line |
|---|---|---|
| `index` | Creates a document or replaces one with the same ID | Yes |
| `create` | Creates only if the ID does not already exist | Yes |
| `update` | Partially updates or runs a script on a document | Yes |
| `delete` | Deletes a document by ID | No |

A bulk request is not a transaction. If one item fails mapping validation, other items can still succeed. The response contains `errors` and an `items` list in the same order as the submitted operations. Each element has its own status; failed items carry an `error` describing the error type and reason.

Example response with one succeeded item and one failed item:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "orders-000001",
        "_id": "order-1001",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "orders-000001",
        "_id": "order-1002",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [amount]"
        }
      }
    }
  ]
}
~~~

The HTTP request was processed and answered by Elasticsearch, yet the application must still inspect `errors` and individual `items`. Never treat HTTP 200 as proof that every document was written successfully.

## 2. Two Types of Failures to Distinguish

### 2.1. Request-level failure

A request-level failure occurs when the Bulk request cannot be delivered or no valid response is received. For example:

- TCP connection closed, DNS resolution failed, or TLS handshake failed.
- Client or gateway request timeout.
- Cluster returns a whole-request error such as HTTP 429, HTTP 413, or authentication errors.
- Response cannot be deserialized due to protocol errors or malformed data.

With a request-level failure, the application may not know how many operations Elasticsearch received and executed. If the connection drops after the server executed part of the request, retrying the entire request can resend operations that already succeeded.

In the Java API Client, `BulkListener.afterBulk(..., Throwable failure)` is called when a bulk request could not be sent successfully. This callback has no `BulkResponse` to identify which items were written; treat this as an uncertain outcome and apply an idempotency strategy.

### 2.2. Item-level failure

An item-level failure occurs when the request was processed and produced a response, yet one or more individual operations failed. For example:

- `mapper_parsing_exception`: document value does not match the mapping.
- `version_conflict_engine_exception`: optimistic concurrency or version conflict.
- `document_missing_exception`: update targeted a non-existent document.
- `es_rejected_execution_exception`: node rejected work due to overload.
- `security_exception`: user/API key lacks permissions.

In this case, the response shows exactly which items succeeded and which failed. Send only eligible failed items to a retry queue; never blindly resend the entire bulk batch.

### 2.3. Quick classification table

| Symptom | Scope | Resolution |
|---|---|---|
| HTTP 200, `errors=false` | Request and all items succeeded | Mark batch complete |
| HTTP 200, `errors=true` | One or more items failed | Iterate `items`, classify each error |
| Whole-request HTTP 429 | Server rejected request due to overload | Slow down and retry with backoff |
| Item status 429 | Individual operation rejected due to overload | Retry that item individually with backoff |
| Whole-request HTTP 400 | Malformed request syntax or invalid payload | Fix request; do not retry as-is |
| HTTP 413 | Request too large | Shrink batch size, inspect oversized documents |
| HTTP 401/403 | Authentication or authorization failed | Fix credentials/privileges |
| Timeout or connection reset | Outcome may be uncertain | Controlled retry ensuring idempotency |

## 3. What Does BulkIngester Solve?

`BulkIngester` belongs to the `co.elastic.clients.elasticsearch._helpers.bulk` package of the Java API Client. It accepts individual `BulkOperation` items via `add()`, buffers them temporarily, and automatically dispatches Bulk requests when any configured threshold is met.

Primary flush conditions:

1. Number of buffered operations reaches `maxOperations`.
2. Accumulated request size exceeds `maxSize`.
3. The `flushInterval` timer elapses.
4. The application calls `flush()` or closes the ingester with `close()`.

Default values described in current Java API Client documentation:

| Setting | Default | Effect |
|---|---:|---|
| `maxOperations` | 1,000 | Maximum operations before flushing by count |
| `maxSize` | 5 MiB | Request byte-size threshold before flushing |
| `maxConcurrentRequests` | 1 | Maximum concurrent in-flight Bulk requests |
| `flushInterval` | Unset | Does not auto-flush by time unless configured |
| `backoffPolicy` | No configured retry policy | Can enable retries for 429 item errors in supported versions |

`maxSize` is a flush trigger threshold, not a hard limit on an individual document. A very large document can still push a request well past the target threshold. The Bulk API has a server-side HTTP request size limit; do not size batches right up against that ceiling.

`BulkIngester` fits continuous ingestion streams because the application does not have to manage pending request lists manually. It does not replace monitoring item failures, retry policies, or source checkpointing.

The examples in this lesson cover the Java API Client helper under `co.elastic.clients.elasticsearch._helpers.bulk`. Spring Data Elasticsearch also provides its own `BulkIngester` abstraction in `org.springframework.data.elasticsearch.core.bulk`; options, listeners, and lifecycles for that abstraction belong to its Spring Data version. Do not mix imports from the two or assume identical methods.

## 4. Basic BulkIngester Configuration

The example below uses the Java API Client and a write index alias. These thresholds are starting points for benchmarking, not universal optimal settings for every cluster.

~~~java
import co.elastic.clients.elasticsearch._helpers.bulk.BulkIngester;
import java.util.concurrent.TimeUnit;

BulkIngester<Void> ingester = BulkIngester.of(b -> b
    .client(esClient)
    .maxOperations(500)
    .maxSize(5L * 1024 * 1024)
    .maxConcurrentRequests(2)
    .flushInterval(1, TimeUnit.SECONDS)
);

for (OrderEvent event : events) {
    ingester.add(op -> op
        .index(idx -> idx
            .index("orders-write")
            .id(event.id())
            .document(event)
        )
    );
}

ingester.close();
~~~

Explanation:

- `client(esClient)` binds the Elasticsearch client used to send requests.
- `maxOperations(500)` flushes when the buffer reaches the operation count threshold.
- `maxSize(...)` flushes by byte size.
- `maxConcurrentRequests(2)` allows up to two in-flight Bulk requests.
- `flushInterval(1, TimeUnit.SECONDS)` prevents small batches from sitting too long when input rate is low.
- `close()` flushes remaining operations and closes the ingester.

`close()` does not close the passed-in Elasticsearch client or transport. The client typically outlives the ingester and is managed at the application layer.

For applications with a clear lifecycle, use try-with-resources to guarantee the ingester is closed upon completion:

~~~java
try (BulkIngester<Void> ingester = BulkIngester.of(b -> b
        .client(esClient)
        .maxOperations(500)
        .maxSize(5L * 1024 * 1024)
        .maxConcurrentRequests(2)
        .flushInterval(1, TimeUnit.SECONDS))) {

    for (OrderEvent event : events) {
        ingester.add(op -> op
            .index(idx -> idx
                .index("orders-write")
                .id(event.id())
                .document(event)
            )
        );
    }
}
~~~

Do not create and close an ingester per document. Keep a single instance alive for the duration of a batch/job or ingestion service, and close it when that stream's lifecycle ends.

## 5. Choosing Batch Thresholds by Workload

No single `maxOperations` value fits all data. 500 tiny documents may be lighter than 100 documents carrying large payloads or deep nested fields. Benchmark by byte volume and latency, not just document count.

A simple measurement procedure:

1. Start around 100 operations per request.
2. Step up to 200, 400, 800, 1,000 operations.
3. Record throughput, p50/p95 request latency, CPU, heap, disk I/O, and rejections.
4. When throughput stops improving while latency or rejections climb, stop increasing batch size.
5. Repeat across different concurrency levels.

Elastic documentation recommends ramping up bulk size gradually and avoiding oversized requests. Large requests raise memory pressure when multiple requests are in flight simultaneously. For production workloads, favor moderate, steady batches over huge single requests.

### 5.1. Small batches vs. large batches

| Small batches | Large batches |
|---|---|
| Lower per-flush latency | Fewer HTTP requests |
| Less memory held in client buffers | Higher serialization/network efficiency for some workloads |
| Can increase per-request overhead | Can increase heap usage, network bursts, and indexing pressure |
| Useful for low-latency events | Useful for backfills or batch imports |

### 5.2. Choosing flush interval

`flushInterval` caps how long operations wait when the buffer has not reached count or byte thresholds. For low-traffic streams, a short interval keeps data flowing steadily. For high-speed batch imports, size/operation flushes usually fire before the interval.

Too short an interval creates many tiny requests. Too long an interval keeps data buffered in client memory and increases write delay. Pick it based on latency requirements and event arrival rates.

### 5.3. Large documents and complex mappings

Factors that inflate actual bulk size:

- JSON with many fields, nested objects, or long arrays.
- Embedded log messages, stack traces, or large payloads.
- Ingest pipelines adding fields or duplicating data.
- Update requests carrying scripts and partial documents.
- NDJSON action metadata lines themselves consuming bytes.

Measure serialized payload sizes close to production data. If documents are unusually large, consider storing raw binaries or large text in object storage and indexing only metadata and URIs in Elasticsearch.

## 6. Context: Correlating Items with Source Data

`BulkIngester` supports a generic context. When calling `add(operation, context)`, the context is passed to the listener alongside the Bulk request. This lets you correlate response items with event IDs, source files, Kafka partitions/offsets, or batch IDs.

Example using event ID as context:

~~~java
BulkIngester<String> ingester = BulkIngester.of(b -> b
    .client(esClient)
    .maxOperations(300)
    .flushInterval(1, TimeUnit.SECONDS)
    .listener(listener)
);

for (OrderEvent event : events) {
    ingester.add(op -> op
        .index(idx -> idx
            .index("orders-write")
            .id(event.id())
            .document(event)
        ),
        event.id()
    );
}
~~~

When the listener receives `contexts` and `response.items()`, elements align in the exact order of operations in the Bulk request. Thus, `contexts.get(i)` corresponds to `response.items().get(i)`.

Contexts should be small, immutable, and free of sensitive payloads. Store IDs or source offsets to look up the full data from durable storage when a retry is required.

## 7. BulkListener: Tracking Requests and Individual Items

`BulkListener` has three callbacks:

- `beforeBulk`: runs before sending the request, receiving execution ID, request, and contexts.
- `afterBulk(..., BulkResponse)`: runs when Elasticsearch returns a response; the response may contain both succeeded and failed items.
- `afterBulk(..., Throwable)`: runs when the request could not be sent successfully.

Example listener classifying failed items:

~~~java
import co.elastic.clients.elasticsearch._helpers.bulk.BulkListener;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.util.List;

BulkListener<String> listener = new BulkListener<>() {
    @Override
    public void beforeBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts) {
        System.out.printf(
            "bulk-start id=%d items=%d%n",
            executionId,
            contexts.size()
        );
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            BulkResponse response) {

        for (int i = 0; i < response.items().size(); i++) {
            BulkResponseItem item = response.items().get(i);
            if (item.error() != null) {
                String eventId = contexts.get(i);
                System.err.printf(
                    "bulk-item-failed id=%s status=%d reason=%s%n",
                    eventId,
                    item.status(),
                    item.error().reason()
                );
            }
        }
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            Throwable failure) {
        System.err.printf(
            "bulk-request-failed id=%d items=%d cause=%s%n",
            executionId,
            contexts.size(),
            failure.getMessage()
        );
    }
};
~~~

This snippet focuses on observing and recording errors. In real applications, replace `System.out` with structured logging/metrics and offload retries or dead-letter handling to a dedicated component with its own bounded queue.

When multiple concurrent requests are allowed, callbacks may run concurrently. Listeners must be thread-safe: do not use unsynchronized `ArrayList` instances or mutable counters across callbacks. Avoid long blocking work inside callbacks because it stalls listener processing. If you must write to a database, publish messages, or perform heavy business work, offload it to a bounded executor.

## 8. Inspecting BulkResponse Properly

In the Java API Client:

- `BulkResponse.errors()` indicates whether at least one item failed.
- `BulkResponse.items()` holds the result for each operation.
- `BulkResponseItem.status()` is the HTTP status of that item.
- `BulkResponseItem.error()` is non-null when the item failed.
- `BulkResponseItem.error().type()` and `reason()` help classify the cause.
- `BulkResponseItem.id()` and `index()` identify the target document.

Example with the synchronous Bulk API:

~~~java
BulkResponse response = esClient.bulk(bulkRequest);

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            System.err.printf(
                "failed index=%s id=%s status=%d type=%s reason=%s%n",
                item.index(),
                item.id(),
                item.status(),
                item.error().type(),
                item.error().reason()
            );
        }
    }
}
~~~

Do not check only `errors()`. Record enough context—index, ID, action, status, error type, reason, and source event key—to investigate or retry. Avoid logging full documents if payloads contain personal data, tokens, or secrets.

## 9. Classifying Errors and Deciding on Retries

Retries help only when an error is potentially transient. Resending data with bad mappings or missing permissions will continue failing while wasting resources.

| Status / error type | Cause | Retry? | Action |
|---|---|---|---|
| 429, `es_rejected_execution_exception` | Node overloaded, queue or indexing pressure | Yes, bounded | Backoff, reduce concurrency/batch size, monitor rejections |
| 400, `mapper_parsing_exception` | Value does not match mapping | Do not retry as-is | Fix data or mapping; route to DLQ |
| 400, `illegal_argument_exception` | Invalid request or field | Do not retry as-is | Fix payload or configuration |
| 401, `security_exception` | Invalid credentials | No | Fix authentication |
| 403, `security_exception` | Missing privileges | No | Grant least-privilege permissions |
| 404, `document_missing_exception` | Update targeted missing document or wrong index | Usually no | Verify create/update logic and target |
| 409, version conflict | Concurrent modification or create ID already exists | Do not retry blindly | Re-read, merge, or apply business rules |
| 413, request too large | Bulk body or document exceeds limit | Do not retry same payload | Split batch, split oversized documents |
| 502/503/504 or connection reset | Unstable proxy, node, or network | Maybe | Retry with backoff and idempotency |
| Timeout without response | Unclear how far the server progressed | Conditionally | Reconcile and retry idempotent operations |

429 is a backpressure signal from the server. Retrying immediately and continuously keeps the cluster overloaded longer. Wait using backoff, throttle the input rate, and ramp load back up only after rejections subside.

## 10. Retrying 429 with Built-in BackoffPolicy

In Java API Client versions supporting `BulkIngester.Builder.backoffPolicy`, you can configure retries for items rejected with HTTP 429. Java API Client 8.19 and 9.0 release highlights describe this retry policy, and Javadoc 9.2 also documents the `backoffPolicy` method. Verify the Javadoc for your exact dependency version.

Example using exponential backoff:

~~~java
import co.elastic.clients.transport.BackoffPolicy;

BulkIngester<Void> ingester = BulkIngester.of(b -> b
    .client(esClient)
    .maxOperations(500)
    .maxSize(5L * 1024 * 1024)
    .maxConcurrentRequests(2)
    .flushInterval(1, TimeUnit.SECONDS)
    .backoffPolicy(BackoffPolicy.exponentialBackoff(50L, 8))
);
~~~

`BackoffPolicy.exponentialBackoff(50L, 8)` starts with a 50 ms delay and permits up to 8 retries under the policy. Exponential backoff stretches intervals between attempts to relieve server pressure.

Key points:

- This built-in policy handles items returned with 429 errors; it does not fix mapping, authentication, or version conflict errors.
- Retries are finite. Once the retry budget is exhausted, the application must still record uncompleted items.
- Never configure infinite retries. An overloaded cluster needs load reduction at the source.
- The retry policy does not replace handling request-level failures in the `Throwable` callback.
- On older client versions lacking `backoffPolicy`, build your own retry queue or upgrade the client per project compatibility policy.

If you need jitter, time-bounded retry budgets, or coordination across multiple ingestion sources, use an application-level retry coordinator rather than stacking multiple nested retry loops.

## 11. Item-Level Retries via a Dedicated Queue

A dedicated retry queue lets you resend only recoverable items. Pseudocode example:

~~~java
for (BulkResponseItem item : response.items()) {
    if (item.error() == null) {
        markSourceRecordSucceeded(item.id());
        continue;
    }

    FailureRecord failure = toFailureRecord(item, sourceContext);

    if (item.status() == 429 && failure.attempt() < MAX_RETRIES) {
        retryQueue.publish(
            failure.withNextAttemptAt(backoffTime(failure.attempt()))
        );
    } else {
        deadLetterQueue.publish(failure);
    }
}
~~~

This pseudocode illustrates the decision logic; `markSourceRecordSucceeded`, `FailureRecord`, and queues are application components. Do not call `ingester.add()` unboundedly right inside the callback: if the retry queue has no bounds, the application can accumulate an even larger backlog.

### 11.1. What should the retry queue store?

- Document ID and target index/alias.
- Operation type: `index`, `create`, `update`, or `delete`.
- Payload or a key to reload the payload from durable storage.
- Error type, status, reason, and failure timestamp.
- Attempt count, next retry timestamp, and processing deadline.
- Correlation ID, source partition/offset, or batch ID.

Do not store only the error message. Store enough data to reconstruct the operation and verify correctness before retrying.

### 11.2. Dead-letter queue (DLQ)

Route items to the DLQ when:

- Data errors require human or pipeline remediation.
- The retry budget is exhausted.
- The error is non-recoverable.
- The event exceeds its business expiration deadline.
- A request-level failure left an indeterminate outcome requiring reconciliation.

The DLQ must have alerting, retention, and a replay workflow. Without DLQ monitoring, item-level errors become silent data loss.

## 12. Idempotency and Preventing Duplicate Writes

Retries can resend an operation that already succeeded if the response was lost or the client timed out. Therefore, determine whether operations can run multiple times without corrupting state.

### 12.1. Using deterministic document IDs

For event data with a stable key, derive the ID from the business key:

~~~java
ingester.add(op -> op
    .index(idx -> idx
        .index("orders-write")
        .id(event.id())
        .document(event)
    ),
    event.id()
);
~~~

Resending the same `index` operation with the same ID normally overwrites that document, avoiding duplicate documents. However, if an older event is retried after a newer event, it can overwrite newer data. Deterministic IDs prevent duplicate documents, but do not automatically enforce event ordering.

### 12.2. Be careful with create

`create` succeeds only if the ID does not yet exist. Retrying a `create` operation that succeeded before a lost response may return `409` because the document already exists. This can be the expected result of `create` semantics, not a reason to retry endlessly.

### 12.3. Scripted updates are not always idempotent

Scripts that increment counters or add amounts can produce different results if run twice:

~~~json
{
  "script": {
    "source": "ctx._source.retry_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
~~~

If a request times out after the server applied the update, retrying could increment the counter a second time. Track processed event IDs, versions, sequences, or business-level deduplication.

### 12.4. Protecting event ordering

For ordered events, store the source sequence/version and allow only newer versions to update the document. Use external versioning or optimistic concurrency control with `_seq_no` and `_primary_term` depending on your model. Never let retries overwrite newer events with stale data.

## 13. What is Backpressure?

Backpressure is the mechanism of slowing down a producer when the consumer or destination cannot keep pace. In an ingestion pipeline:

- The producer emits events.
- The Java API Client buffers events into `BulkIngester`.
- Elasticsearch processes bulk requests across coordinating, primary, and replica stages.
- If producer speed exceeds cluster processing speed, buffers and in-flight requests grow.
- Once concurrency and buffer limits are reached, `add()` can block to push pressure back to the producer.

`BulkIngester` caps concurrent requests. When `maxConcurrentRequests` is reached and the buffer is full, new `add()` calls block until an in-flight request completes and frees space. This provides client-side backpressure, preventing an unbounded request backlog.

~~~mermaid
flowchart LR
    P[Producer] --> Q[Bounded input queue]
    Q --> B[BulkIngester buffer]
    B --> C{In-flight limit}
    C -->|Slot available| E[Elasticsearch]
    C -->|Full| W[add() blocks]
    E --> R[Bulk response]
    R --> B
    W --> B
~~~

If the producer reads from Kafka, database CDC, or file streams, propagate backpressure to the source: reduce poll rates, pause partitions, limit in-flight records, or commit offsets only after items are confirmed according to application semantics.

## 14. Avoiding Thread Starvation When `add()` Blocks

`BulkIngester.add()` can block when backpressure engages. Therefore:

- Do not call `add()` on a reactive framework event loop.
- Do not call it from a Netty event loop, UI callback, or heartbeat thread.
- Use a bounded worker pool or producer threads that are allowed to block.
- Do not spawn a new thread per document.
- Do not dump the entire backlog into an unbounded executor queue.
- Track `add()` wait time as a backpressure signal.

With Spring WebFlux, never call `add()` directly on the event loop. Offload to a bounded scheduler or use a dedicated ingestion worker. In Spring MVC with a request thread pool, avoid blocking user request threads on bulk ingestion; enqueue data into a durable queue and process it in the background.

### 14.1. Input queues must also be bounded

Backpressure in `BulkIngester` will not protect the application if an upstream producer keeps pushing into an unbounded queue ahead of it. Design for:

- Maximum capacity by item count or byte size.
- Full-queue policy: pause source, return transient busy error, or persist to a durable broker.
- Timeout when waiting for a slot.
- Metrics for queue depth and oldest item age.
- Alerts when backlog grows continuously.

## 15. Choosing Concurrency and Controlling Cluster Load

`maxConcurrentRequests` allows multiple bulk requests to execute simultaneously. Raising concurrency can boost throughput while the cluster has spare capacity, but also increases in-flight requests and bytes.

A safe tuning approach:

1. Start with `maxConcurrentRequests(1)`.
2. Measure throughput and latency on a stable cluster.
3. Increase to 2, 4, 6... in small steps.
4. Watch CPU, heap, disk, indexing pressure, write thread pool, and 429 rate.
5. If 429s or p95 latency rise sharply, lower concurrency or batch size.
6. Preserve headroom for searches, recoveries, merges, and background tasks.

Do not increase concurrency merely because `add()` is blocking. Blocking can be backpressure doing its job protecting the cluster. Before raising concurrency, verify the server actually has capacity to handle more load.

### 15.1. Factors that saturate a cluster

- High CPU from ingest pipelines, analyzers, scripts, or complex mappings.
- Rising heap and indexing pressure.
- Disk I/O or merge backlogs.
- Too many shards or uneven shard distribution.
- Hot shards caused by routing skew.
- Replicas or nodes falling behind.
- Large bulk bodies combined with high request concurrency.

### 15.2. Do not tweak server settings to mask producer overload

When encountering 429s, first lower batch size/concurrency and identify overloaded nodes. Do not rush to increase queue sizes, heap, or `indexing_pressure.memory.limit` just to keep pushing load. Server-side limits protect the cluster from exhausting resources; changing them requires separate measurement and evaluation.

## 16. Refresh and Its Impact on Indexing Speed

Bulk indexing does not make documents immediately searchable. Refresh makes new segments searchable. Sending frequent bulk requests with `refresh=true` adds overhead and can degrade throughput.

Guidelines:

- Keep the default refresh behavior for continuous ingestion when immediate searchability is not required.
- Do not set `refresh=true` on every bulk request.
- If searchability is needed right after a batch finishes, consider `refresh=wait_for` at appropriate batch boundaries.
- For large backfills, you can temporarily adjust `index.refresh_interval` under an operational plan and restore it afterward.
- Do not disable refresh for long periods on search-serving indices without evaluating the impact.

## 17. Monitoring BulkIngester and Measuring Backpressure

`BulkIngester` exposes statistics to observe buffers and contention:

| Metric/API | Meaning | Interpretation |
|---|---|---|
| `operationsCount()` | Total operations added | Total ingester input |
| `requestCount()` | Total Bulk requests created | Used to compute average items/request |
| `pendingOperations()` | Operations waiting in buffer | Steady growth signals backlog |
| `pendingOperationsSize()` | Buffered bytes | Tracks client memory pressure |
| `pendingRequests()` | In-flight requests | Compare against `maxConcurrentRequests` |
| `operationContentionsCount()` | Times `add` waited because buffer was full and concurrency maxed out | Producer backpressure signal |
| `requestContentionsCount()` | Requests delayed because concurrency limit was full | In-flight request limit signal |

You can export these metrics to Micrometer or a telemetry system:

~~~java
gaugeRegistry.gauge(
    "es.bulk.pending.operations",
    ingester,
    BulkIngester::pendingOperations
);

gaugeRegistry.gauge(
    "es.bulk.pending.bytes",
    ingester,
    BulkIngester::pendingOperationsSize
);

gaugeRegistry.gauge(
    "es.bulk.pending.requests",
    ingester,
    BulkIngester::pendingRequests
);
~~~

The snippet illustrates gauge registration; `gaugeRegistry` is an application-configured `MeterRegistry`. Cumulative counters such as `operationsCount`, `requestCount`, `operationContentionsCount`, and `requestContentionsCount` should be sampled periodically and converted to deltas/rates in your metrics system.

### 17.1. Elasticsearch-side metrics

When throughput drops or 429s climb, check these APIs:

~~~http
GET /_cat/thread_pool?v=true&h=node_name,name,active,queue,rejected,completed
GET /_nodes/stats/indexing_pressure,thread_pool,fs,jvm,process
GET /_cat/nodes?v=true&h=name,cpu,heap.percent,ram.percent,disk.used_percent
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
~~~

In newer versions, bulk coordination and write work may appear across different thread pools. Read the thread pool documentation for your running version; do not assume all releases use the exact same pool names or splits.

For indexing pressure, inspect `nodes.*.indexing_pressure` in Node Stats. These are cumulative stats since node startup; when analyzing growth rate, take two samples and compute the delta rather than reading a single total.

## 18. Playbook When 429s Spike

When the application receives elevated 429 errors:

1. Record the timestamp, index/alias, execution ID, and failed item count.
2. Determine whether the error is a whole-request HTTP 429 or item status 429.
3. Inspect `BulkIngester` queues, in-flight requests, and contention counters.
4. Check write thread pool, indexing pressure, CPU, heap, disk, and shard allocation.
5. Lower concurrency or batch size; pause the producer temporarily if the backlog keeps growing.
6. Enable bounded retries with exponential backoff for 429s.
7. Monitor success rates and latency before ramping load back up.
8. If 429s persist, investigate cluster bottlenecks: hot nodes, shard skew, merges, pipelines, or capacity.
9. Ensure uncompleted items are retained in a retry queue/DLQ and are not lost on application restart.

Do not retry across multiple layers simultaneously without a shared retry budget. For instance, 10 retries each at HTTP transport, `BulkIngester`, and the application layer can multiply request volume dramatically.

## 19. Controlling Data and Mapping Errors

Mapping failures rarely clear up by themselves a few seconds later. If `amount` is mapped as `long` while an event sends `"unknown"`, retrying the raw payload only wastes resources.

Handling steps:

- Record the error type and offending field.
- Retrieve the document from the source by event ID.
- Normalize the data or update the mapping per schema governance.
- Route to the DLQ and replay after verifying compatibility.
- Monitor mapping error rates to catch producers violating data contracts.

Do not automatically turn every 400 error into a retry. Some errors require fixing data, index templates, ingest pipelines, or producer versions.

## 20. Ordering Problems and Multiple Producers

`BulkIngester` can send multiple requests concurrently. When two producers write the same document ID, request completion order may differ from event emission order.

For example:

1. Event version 10 is added first.
2. Event version 11 is added second.
3. The request containing version 11 completes first.
4. The request containing version 10 completes later and overwrites newer data if using a normal `index` operation.

To control this:

- Use external versioning if the source provides monotonic versions and matching semantics.
- Use optimistic concurrency control when `_seq_no`/`_primary_term` checks are needed.
- Partition by business key to preserve ordering within producers.
- Do not raise concurrency beyond what ordering guarantees can tolerate if strict ordering is required.
- Build reconciliation jobs to detect missing or out-of-order overwritten events.

## 21. Designing Durable Ingestion with Kafka or CDC

For sources with offsets or transaction logs, never commit progress just because `BulkIngester.add()` returned. `add()` confirms the operation entered the ingester buffer, not that Elasticsearch wrote it successfully.

A safe processing flow:

1. Read events and preserve source identity (topic, partition, offset, or CDC LSN).
2. Add operations to `BulkIngester` along with context.
3. The listener receives per-item outcomes.
4. Mark an offset eligible for commit only when the item succeeds or is handled per business policy.
5. For transient item failures, send to a durably stored retry queue.
6. For data errors, route to the DLQ and track the offset in a way that preserves replayability.
7. Commit offsets safely in order per partition.

If one bulk request spans multiple partitions, completions may arrive out of offset order. Use a per-partition completion tracker; never commit a higher offset while lower offsets remain unconfirmed.

## 22. End-to-End Example: Listener, Retries, and Backpressure

The example below combines context, a listener, a retry policy, and concurrency limits. The code targets a Java API Client version supporting `backoffPolicy`:

~~~java
import co.elastic.clients.elasticsearch._helpers.bulk.BulkIngester;
import co.elastic.clients.elasticsearch._helpers.bulk.BulkListener;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import co.elastic.clients.transport.BackoffPolicy;
import java.util.List;
import java.util.concurrent.TimeUnit;

BulkListener<String> listener = new BulkListener<>() {
    @Override
    public void beforeBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts) {
        metrics.recordBulkStarted(executionId, contexts.size());
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            BulkResponse response) {

        for (int i = 0; i < response.items().size(); i++) {
            BulkResponseItem item = response.items().get(i);
            String eventId = contexts.get(i);

            if (item.error() == null) {
                metrics.recordItemSucceeded();
            } else {
                metrics.recordItemFailed(item.status(), item.error().type());
                retryCoordinator.handleItemFailure(
                    eventId,
                    item.status(),
                    item.error().type(),
                    item.error().reason()
                );
            }
        }
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            Throwable failure) {
        metrics.recordRequestFailure();
        retryCoordinator.handleUnknownRequestOutcome(
            executionId,
            contexts,
            failure
        );
    }
};

try (BulkIngester<String> ingester = BulkIngester.of(b -> b
        .client(esClient)
        .maxOperations(500)
        .maxSize(5L * 1024 * 1024)
        .maxConcurrentRequests(2)
        .flushInterval(1, TimeUnit.SECONDS)
        .listener(listener)
        .backoffPolicy(BackoffPolicy.exponentialBackoff(50L, 8)))) {

    for (OrderEvent event : source.readBatch()) {
        ingester.add(op -> op
            .index(idx -> idx
                .index("orders-write")
                .id(event.id())
                .document(event)
            ),
            event.id()
        );
    }
}
~~~

`metrics` and `retryCoordinator` are illustrative application-supplied services. `retryCoordinator` needs bounded queues, durable storage, idempotency, and a retry budget. The listener must not commit source offsets immediately when `add()` is called.

## 23. Anti-Patterns to Avoid

- Checking only HTTP status: ignoring `BulkResponse.errors()` and `items`.
- Retrying the entire request when one item fails: resends already succeeded items, causing duplicate writes or ordering bugs.
- Retrying 429s immediately: amplifies pressure on the cluster.
- Retrying mapping errors: resends malformed payloads without fixing the root cause.
- Raising concurrency unboundedly: inflates queues, heap usage, and indexing pressure.
- Using unbounded queues: shifts the backlog from `BulkIngester` onto application heap.
- Calling `add` on an event loop: can block reactive execution threads.
- Closing the ingester after every document: loses batching benefits and churns schedulers/requests.
- Committing offsets right after `add()`: risks data loss if items fail later.
- Lacking a DLQ: permanent failures get dropped or loop forever.
- Lacking deterministic IDs: retries can create duplicate documents.
- Refreshing on every bulk request: unnecessarily degrades throughput.
- Logging full payloads: risks leaking PII, tokens, or confidential business data.

## 24. Production Checklist

**Batching and concurrency**

- [ ] Benchmarked `maxOperations` and `maxSize` on realistic payloads.
- [ ] Configured `flushInterval` per latency requirements.
- [ ] Bounded `maxConcurrentRequests`.
- [ ] Checked oversized documents and requests exceeding limits.
- [ ] Kept producer-side input queues bounded.

**Outcomes and retries**

- [ ] Listener inspects every item in the response.
- [ ] Request-level failures are distinguished from item-level failures.
- [ ] Retries apply only to transient failures.
- [ ] 429 uses exponential backoff and a finite retry budget.
- [ ] Mapping, auth, privilege, and version conflict errors have dedicated handling.
- [ ] DLQ, durable retry queue, and replay procedures exist.
- [ ] Operations use idempotency keys or deterministic document IDs.

**Backpressure and observability**

- [ ] Never call `add` on event loops or non-blocking threads.
- [ ] Track pending operations/bytes/requests and contention counters.
- [ ] Track 429s, item failure rate, and request failure rate.
- [ ] Track CPU, heap, disk, indexing pressure, and write thread pools.
- [ ] Alerts exist for rising backlogs and oldest item age.
- [ ] Checked refresh policy and event ordering guarantees.

**Operations**

- [ ] Ingester is closed per lifecycle; the Elasticsearch client is managed separately.
- [ ] Shutdown handling flushes remaining buffered operations.
- [ ] Source offsets/CDC checkpoints are controlled.
- [ ] Runbook exists for throttling load when the cluster is overloaded.
- [ ] Tested network failures, 429s, mapping failures, and process restarts.

## 25. Hands-On Exercises

**Exercise 1 — Bulk send with context**

Generate 1,000 `OrderEvent` instances and use `BulkIngester<String>` with the order ID as context. Log execution ID and item count per request.

**Exercise 2 — Induce an item-level failure**

Send a document with a field value violating the mapping mixed among valid documents. Verify that a single bulk response can contain both succeeded and failed items.

**Exercise 3 — Test backpressure**

Set `maxConcurrentRequests(1)`, drive the producer faster than the cluster can process, and observe `add()` wait time alongside `operationContentionsCount()`.

**Exercise 4 — Test 429s**

In a controlled test environment, ramp ingestion until rejections occur. Enable a backoff policy and compare retry counts, throughput, and latency before and after lowering concurrency.

**Exercise 5 — Verify idempotency**

Send the same event ID twice with the `index` operation. Compare the result with the `create` operation, and explain why retrying `create` can return 409.

**Exercise 6 — Recover from DLQ**

Route a mapping failure item into the DLQ, fix the data, and replay it. Verify already-succeeded items are not resent.

**Exercise 7 — Track a Kafka source**

Simulate multiple partitions. Commit offsets only once corresponding items are confirmed; test the case where offsets complete out of order.

## 26. Conclusion

`BulkIngester` helps applications batch operations and throttle requests sent to Elasticsearch. The three main thresholds are operation count, byte size, and flush interval; `maxConcurrentRequests` caps in-flight requests and applies backpressure by making `add()` block when full.

Bulk responses can partially succeed. Applications must inspect every item, distinguish transient failures from data or permission errors, and retry only eligible operations. Retrying 429s needs bounded backoff; request-level failures require idempotency because outcomes may be uncertain. Contexts, retry queues, DLQs, source checkpoints, and metrics prevent data loss during incidents.

Benchmark batch sizes and concurrency on real workloads, monitor pressure on both client and cluster, and keep queues bounded. When backpressure appears, throttling the producer is an intentional feature of ingestion design, not a bug to eliminate by pushing unbounded load.

## Official References

- [Bulk: indexing multiple documents with the Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing-bulk)
- [BulkIngester API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/_helpers/bulk/BulkIngester.html)
- [BulkIngester.Builder API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/_helpers/bulk/BulkIngester.Builder.html)
- [BulkListener API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/_helpers/bulk/BulkListener.html)
- [BulkResponseItem API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/core/bulk/BulkResponseItem.html)
- [BackoffPolicy API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/transport/BackoffPolicy.html)
- [Java API Client release notes](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/9-0-0)
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed)
- [Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Indexing pressure settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-pressure-settings)
- [Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings)
