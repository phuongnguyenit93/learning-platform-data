# Tuning Bulk Size, Write Concurrency, and Backpressure Mechanisms

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson focuses on a critical part of the write path: tuning bulk size, write concurrency, and rate control when an Elasticsearch cluster cannot keep up with the data source.

The goal is to increase write throughput while keeping latency, memory usage, and error rates within manageable limits. These three factors must be tuned together: bulks that are too small increase per-request overhead; bulks that are too large consume excessive memory and slow down requests; too many concurrent requests can fill queues on the Elasticsearch side. Backpressure enables the application to slow down proactively before overload spreads.

## 1. Three Factors in a Write Pipeline

An ingest pipeline typically follows these steps:

1. The data source produces documents.
2. The application places documents into a bounded queue.
3. A batch collector gathers documents until a document count, byte size, or wait-time threshold is reached.
4. A dispatcher sends only a limited number of concurrent bulk requests at a time.
5. Elasticsearch processes each item in the bulk request and returns an individual result per item.
6. The application acknowledges successful items, retries transient errors, or routes data errors to a separate handling path.

~~~mermaid
flowchart LR
    A["Data source"] --> B["Bounded queue"]
    B --> C["Batch collector<br/>item count / byte size / timeout"]
    C --> D["In-flight request limit"]
    D --> E["Elasticsearch _bulk"]
    E --> F{"Per-item result"}
    F -->|Success| G["Acknowledge / continue"]
    F -->|Transient error| H["Backoff and retry"]
    F -->|Data error| I["Dead-letter queue"]
    H --> D
    I --> G
~~~

**Bulk size** determines the amount of data in a single request. **Concurrency** determines how many requests are processed simultaneously. **Backpressure** regulates the rate between the data source and the target cluster when the production rate exceeds the consumption rate.

Optimizing one factor in isolation can degrade another. For example, increasing bulk size can reduce round-trip overhead but also increases the memory required per request. Increasing concurrency can improve throughput when the cluster has spare resources, but will cause contention on CPU, heap, I/O, and shards once the cluster is saturated.

## 2. Understanding Bulk Requests Properly

The Bulk API lets you send multiple operations in a single HTTP request. The request body uses NDJSON format: each operation has a metadata line followed by its corresponding source or body line. Delete operations require only the metadata line.

Example `bulk.ndjson` file:

~~~json
{"index":{"_index":"orders","_id":"order-1001"}}
{"status":"PAID","amount":125000,"customer_id":"customer-42"}
{"index":{"_index":"orders","_id":"order-1002"}}
{"status":"PENDING","amount":89000,"customer_id":"customer-17"}
{"delete":{"_index":"orders","_id":"order-0999"}}
~~~

Sending the request:

~~~bash
curl -X POST "$ES_URL/_bulk" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @bulk.ndjson
~~~

Key points to remember:

- Use `Content-Type: application/x-ndjson`.
- Each line is a separate JSON object; do not wrap operations in a JSON array.
- The file must end with a newline character. Use `--data-binary` to preserve the exact NDJSON content when sending with curl.
- The size to measure is the serialized payload byte count, including metadata lines and newline characters—not just the source document size.
- The Bulk API returns a status for each item. The HTTP request may succeed even while some items fail.

The response contains a bulk-level `errors` field and an `items` array holding results in operation order. Therefore, the application must inspect each item's result. Never treat HTTP 200 as proof that every document was written successfully.

## 3. Choosing Bulk Size

There is no single optimal bulk size for every cluster. The right size depends on document size, the number of receiving shards, mappings, hardware, replica settings, network speed, and concurrent read load.

Small bulks generally have these characteristics:

- Require more requests to send the same volume of data.
- Increase connection, coordination, and per-request processing overhead.
- May fit when documents arrive sparsely or low write latency is required.

Large bulks generally have these characteristics:

- Reduce the number of requests and fixed overhead per document.
- Increase the amount of data that must be serialized, transmitted, and held in memory.
- Make individual requests take longer; if errors occur, the application must parse more items.
- Can increase pressure on the coordinating node and receiving shards.

### 3.1. Measure by bytes, and also cap item count

Avoid setting limits purely like "1,000 documents per bulk." A thousand documents of a few hundred bytes each are very different from a thousand documents with large payloads. A batch collector should support at least three thresholds:

| Threshold | Role |
|---|---|
| **maxOperations** | Caps the number of operations to prevent batches with too many tiny items |
| **maxBytes** | Caps the serialized payload size |
| **flushInterval** | Sends the current batch once waited long enough, even if neither limit above is reached |

A practical starting point can be around 5 MB per bulk, paired with an item limit and a flush interval of roughly 0.5–1 second for continuous data streams. This is only a baseline for benchmarking, not a universal default configuration for every system. For large documents, the item count per batch must be lower; for small documents, it can be higher.

Do not increase bulk size indefinitely. Requests reaching tens of MB can cause substantial memory pressure and latency; find the point where increasing size no longer improves throughput. Also check request size limits on proxies, load balancers, and HTTP configurations in your deployment environment.

### 3.2. Process for finding the sweet spot

1. Create a test dataset whose size and distribution resemble real data. Keep mappings, shard counts, replicas, and load conditions similar to the target environment.
2. Start with a small bulk size, such as 1 MB or a moderate document count.
3. Record documents/second, MB/second, request latency, item error rate, and node resources.
4. Gradually increase the byte limit—for example, 1 MB, 2 MB, 5 MB, 10 MB—and compare results.
5. Stop increasing when throughput barely improves while latency, memory usage, or rejection rate climbs.
6. Choose a level below the saturation onset to leave headroom for load fluctuations.

Change only one parameter per trial. If you increase bulk size and concurrency at the same time, it becomes difficult to tell which factor produced the improvement or caused errors.

### 3.3. Budgeting client-side memory

A 5 MB payload does not mean the application only needs 5 MB of extra memory. The client may hold original documents, serialization buffers, HTTP buffers, and response objects. When multiple requests are in flight, concurrent memory usage scales with the request count.

An initial budgeting estimate is:

\[
M_{\text{payload}} \approx B_{\text{bulk}} \times C_{\text{in-flight}}
\]

Where \(B_{\text{bulk}}\) is the byte limit per request and \(C_{\text{in-flight}}\) is the number of concurrent requests. Actual memory usage is usually higher than this estimate due to serialization, object, and buffer overhead. The input queue must also be bounded to avoid retaining an unlimited number of documents when Elasticsearch slows down.

## 4. Tuning Write Concurrency

Concurrency is the number of bulk requests that have been sent and have not yet completed at the same time. Sending a request only after the previous one completes may underutilize cluster capacity, especially when network latency is present or bulks are small. Sending too many requests can overload nodes and shards.

As concurrency increases, throughput usually rises initially. Beyond a certain point, resources become the bottleneck: CPU rises, heap and indexing pressure grow, thread pool queues lengthen, wait times increase, or Elasticsearch begins rejecting requests. Past that point, sending more requests typically only destabilizes the system.

### 4.1. Increasing concurrency in a controlled way

- Start with one or two in-flight bulk requests across the entire client.
- Increase in small steps—such as 1 → 2 → 4 → 8—during a controlled benchmark.
- At each level, measure throughput, p95/p99 latency, rejected request count, and per-node resources.
- If throughput stops rising while latency or rejections increase, step back down to the lower concurrency level.
- Enforce a global limit on the client; avoid letting each producer spawn an unbounded pool of requests.

This is an empirical process, not a formula deriving concurrency from CPU core count. Shard count, routing distribution, data node count, document size, and concurrent search load all affect the outcome.

### 4.2. Watch shard distribution

A bulk request can contain operations targeting multiple shards. A coordinating node receives the request and forwards each operation to the relevant shard. If data concentrates on one shard or routing key, that shard can saturate while other nodes still have spare resources.

When increasing concurrency leads to high queues or rejections on only a few nodes, check shard distribution, routing, and shard sizes. Increasing client write concurrency will not fix a hot shard. Review document distribution and index design if the bottleneck lies on a specific shard.

### 4.3. Monitoring thread pools and indexing pressure

You can inspect the queue and rejected counts of the write thread pool:

~~~http
GET /_cat/thread_pool/write?v&h=node_name,name,active,queue,rejected,completed
~~~

Inspect additional node statistics:

~~~http
GET /_nodes/stats/thread_pool,indices
GET /_nodes/stats/indexing_pressure
~~~

Metric names and detailed structures can vary across Elasticsearch versions. Read metrics per node and over time; a single snapshot is not enough to draw conclusions. A persistently growing `queue` or rising `rejected` count signals the need to slow down or locate a bottleneck. High `active` count alone does not prove the cluster is overloaded.

## 5. Designing Backpressure

Backpressure is the mechanism that causes the data producer to adapt to the ingestion capacity of the write side. If a producer emits 20,000 documents/second while the cluster can sustain only 12,000 documents/second, the difference accumulates as backlog. If the queue is unbounded, the application can run out of heap or suffer ever-increasing latency.

A sound backpressure design needs:

1. **A bounded queue:** capped by item count or total bytes. The queue must never grow without bound.
2. **An in-flight request limit:** use a semaphore or equivalent mechanism to cap concurrent bulk requests.
3. **A queue-full policy:** pause reading from the source, throttle the producer, block with a timeout, or spill temporarily to durable storage.
4. **Load-responsive feedback:** reduce concurrency or extend wait intervals when saturation signals appear.
5. **Bounded retries:** retry only transient errors, with backoff and a maximum retry count.
6. **A data-error path:** route items that cannot be automatically fixed to a dead-letter queue for investigation.

With Kafka or a durable message broker, the application can pause polling or reduce the number of messages fetched per poll. With non-replayable data sources, define a temporary persistence and acknowledgment policy before proceeding.

### 5.1. Handling errors by type

| Scenario | Handling Approach |
|---|---|
| HTTP 429 or overload rejection error | Reduce concurrency, wait using exponential backoff with jitter, and retry rejected items |
| HTTP 413 (payload too large) | Reduce maxBytes, split into smaller batches, and resend |
| Mapping error or invalid document | Do not retry indefinitely; log the cause and route the item to a dead-letter queue |
| Authentication or authorization error | Stop the write pipeline and fix access permissions |
| Timeout or connection loss | Outcome may be unknown; retry only under a policy ensuring safe repeatability |
| Partial item failures within a bulk | Reprocess only failed items; preserve successful results |

The Bulk API can return partial success. Therefore, retrying the entire batch when only a few items were rejected resends already-succeeded items, increasing load and risking side effects for non-idempotent operations.

When retrying is needed, classify errors by each item's status and error body. 429 is usually a transient error that can be retried after throttling down. Mapping errors such as `mapper_parsing_exception` generally require fixing the data or mapping; resending the same payload will continue to fail.

### 5.2. Exponential backoff and jitter

Do not retry immediately in a tight loop. Multiple clients retrying at the same instant can create a new spike of load right as the cluster is recovering. Exponential backoff increases the wait time with the retry attempt; jitter adds randomness so clients do not synchronize.

Example policy:

\[
t_n = \min(t_{\max}, t_0 \times 2^n) + \operatorname{jitter}
\]

Where \(t_0\) is the initial wait time, \(n\) is the retry attempt number, and \(t_{\max}\) is the maximum wait cap before jitter. Specific values should be chosen based on your SLA and the system's backlog capacity.

After a wave of 429s, you can halve concurrency, wait through the backoff, and slowly ramp back up once throughput stabilizes. This is a simple form of adaptive control. Cap both the retry count and total retry duration; beyond that limit, route items to the error path or surface the error to the caller.

### 5.3. Ensuring safety on retries

A timeout does not always mean Elasticsearch failed to write the document. The server may have finished processing while the response was lost in transit. If the client resends, the operation may execute a second time.

For retryable write operations, use a stable `_id` from the data source and choose appropriate semantics:

- `index` with a specified `_id` replaces the document with the same ID, suitable when writing the latest state of an entity.
- `create` only creates the document if the ID does not yet exist; retrying after a previous request already succeeded can return a 409 conflict error.
- `update` with scripts or increments may not be idempotent; design it specifically to be retry-safe.

Commit source offsets or acknowledge source messages only after the application has handled item results according to the chosen policy. If zero data loss is required, combine retries, durable storage, and source acknowledgment mechanisms.

## 6. Combining Batching, Concurrency, and Backpressure

A bulk coordinator can be described with the following logic:

~~~text
while service is running:
    batch = collect(
        max_operations = configured_limit,
        max_bytes = configured_limit,
        flush_interval = configured_interval
    )

    acquire one in_flight permit
    submit batch to Elasticsearch

    for each item result:
        if successful:
            acknowledge source item
        else if retryable:
            schedule item for bounded retry with backoff
        else:
            send item to dead-letter queue

    release in_flight permit

    if queue is near capacity or rejections increase:
        pause or slow the producer
        reduce write concurrency
    else if latency and resource usage remain stable:
        cautiously increase concurrency
~~~

This is an algorithmic description; in a real implementation, ensure callback handling never leaks permits, never acknowledges items before results arrive, and never allows multiple threads to retry the same item concurrently.

You can use bulk helper libraries in the Elasticsearch Java API Client to group operations, flush by item count or size, and limit concurrent requests. Whether using a helper or building your own, the application still needs to enforce queue bounds, inspect per-item results, manage retries, and determine when to acknowledge source data. Do not assume a library handles the entire pipeline's backpressure policy on its own.

## 7. Reading Metrics to Guide Tuning Decisions

Monitor both the client side and the Elasticsearch side. A useful dashboard should include:

| Group | Metrics to Watch | Meaning |
|---|---|---|
| Throughput | documents/second, MB/second | Actual volume of data written |
| Latency | p50, p95, p99 of bulk requests | Wait time and variability |
| Outcomes | successful items, failed items by status | Distinguishes data errors from overload errors |
| Client | queue depth, queue bytes, in-flight requests | Detects backlog and limit utilization |
| Elasticsearch | write queue, rejected, indexing pressure | Detects nodes falling behind |
| Infrastructure | CPU, heap, GC, disk I/O, network | Identifies saturated resources |
| Index | refresh, merge, shard distribution | Detects write cost and hot shards |

Several ways to interpret common situations:

- **Throughput rises as bulk size increases while latency stays stable:** keep stepping up bulk size until throughput plateaus.
- **Throughput stalls while latency rises:** bulk size may already be too large, or another resource is the bottleneck.
- **`rejected` or HTTP 429 rises:** reduce concurrency, activate backpressure, and retry with backoff.
- **One node has a much higher queue than others:** inspect shard allocation, routing, and hot shards.
- **Client-side queue grows continuously:** the source is producing faster than sustainable processing capacity; throttle the producer or scale capacity after identifying the true bottleneck.
- **HTTP 413:** reduce batch size; increasing concurrency will not fix payload-too-large errors.
- **Mapping errors on items:** fix the schema or data; do not use retries to handle deterministic errors.

Do not look solely at cluster-wide average CPU. A single shard or node can saturate while averages still look low. Likewise, avoid optimizing write speed alone if the system concurrently serves search queries; read load competes for the same resources.

## 8. Example Benchmark Cycle

Suppose an application continuously ingests order data. The test dataset has variable-sized documents distributed across multiple shards. A benchmark can be run following this table:

| Run | maxBytes | Concurrent Requests | Purpose |
|---|---:|---:|---|
| A | 1 MB | 1 | Establish baseline |
| B | 5 MB | 1 | Measure effect of bulk size |
| C | 10 MB | 1 | Check gains from larger batches |
| D | 5 MB | 2 | Measure effect of concurrency |
| E | 5 MB | 4 | Locate saturation onset |

The values in the table are examples for an experiment, not fixed recommendations or outcomes. Run each trial long enough for the system to stabilize, using the same data and load conditions, while recording throughput, p95/p99, rejections, queues, heap, and disk I/O.

Suppose Run D achieves higher throughput than B with zero rejections, while Run E adds very little throughput yet spikes p95 and triggers rejections. In that case, choose concurrency near Run D and fine-tune bulk size around 5 MB. If the client queue still grows, throttle the producer or investigate bottlenecks in shards, mappings, merges, or I/O before pushing concurrency further.

## 9. Common Design Mistakes

**Capping only document count without capping bytes.** A batch can grow unexpectedly large when encountering documents with large text fields or arrays. Measure the serialized payload and enforce a byte limit.

**Sending one request per document.** Easy to implement, but creates excessive round-trips and overhead. Proper batching generally improves write efficiency.

**Spawning unbounded asynchronous requests.** Producers can push requests faster than they complete, inflating heap and backlog. Enforce an in-flight cap and a bounded queue.

**Retrying the entire bulk when one item fails.** This resends already-succeeded items, increases load, and poses risks for non-idempotent operations. Retry only the failed items.

**Retrying 429s immediately.** Multiple clients can trigger a retry storm. Use exponential backoff with jitter and reduce concurrency while the cluster recovers.

**Ignoring per-item results.** The request HTTP status does not fully reflect each operation's outcome. Always check `errors` and the `items` array.

**Using an unbounded queue.** When Elasticsearch slows down, the backlog grows until the application runs out of resources. Choose explicit bounds and a clear queue-full policy.

**Optimizing with unrepresentative test data.** Tiny documents, few shards, or missing search load can yield results far from production reality. Benchmarks must reflect real sizes, distributions, and load.

## 10. Implementation Workflow

1. Measure actual document sizes and data emission rates.
2. Configure batching by byte size, item count, and flush interval.
3. Set low initial concurrency alongside a bounded input queue.
4. Run benchmarks and record throughput, latency, rejections, and resources.
5. Increase bulk size in steps to locate the plateau.
6. Keep bulk size steady and increase concurrency in steps.
7. Add backpressure, per-item retries, backoff with jitter, and a dead-letter queue.
8. Test with concurrent search load and verify the system still meets its SLA.
9. Promote thresholds, metrics, and alerts into operational configuration; keep tuning as document sizes or traffic change.

A stable write pipeline maintains three clear boundaries: the size of each bulk, the number of in-flight bulks, and the volume of data waiting on the client. When any boundary is reached, the system must slow down in a controlled way, record the reason, and resume from a recoverable state. That is the foundation for scaling throughput without turning a heavy ingest burst into an overload incident.
