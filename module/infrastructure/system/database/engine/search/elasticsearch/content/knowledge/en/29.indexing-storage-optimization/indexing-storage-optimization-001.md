# Measuring Ingest Throughput, Response Time, and Rejection Rate

When writing data to Elasticsearch, looking only at the number of documents sent or the overall run duration does not tell you how well the cluster is handling the load. A useful measurement needs to answer three questions simultaneously: how many write operations per second the system accepts, how long each request takes to complete, and how many operations are rejected due to overload.

This lesson uses the term *ingest* in the broad sense of sending data into Elasticsearch, including the Bulk API and the ingest pipeline if a pipeline is enabled. Pipeline metrics are separated so you can pinpoint latency or errors originating in the data transformation step.

## 1. Three Metric Groups to Track

| Group | Metric | Interpretation |
|---|---|---|
| Write throughput | Successful operations/s | Number of write operations acknowledged as successful per second |
| Data throughput | Successful payload bytes/s | Number of payload bytes written successfully per second |
| Response time | p50, p95, p99 bulk latency | Percentiles of the time from when the client sends a Bulk request until it receives the response |
| Write pressure | Queue, active, rejected | Number of running, queued, and rejected tasks in the write thread pool |
| Write errors | Item errors, index failures | Mapping, validation, conflict, or other processing errors |
| Ingest pipeline | Count, time, failed, current | Execution count, processing time, failure count, and currently running count of the pipeline |

### Throughput

Throughput indicates how many write operations the system processes per unit of time:

```text
successful_ops_per_second =
    number of successful write operations / measurement duration (seconds)
```

For document write workloads, you can also report documents/second. If the workload includes index, update, and delete operations, explicitly state which operation types are being counted. Do not combine different operation types into a single number without describing how they are counted.

To measure data throughput:

```text
successful_payload_bytes_per_second =
    total payload bytes of successful operations / measurement duration (seconds)
```

The byte count should come from the client or load generator, which knows the exact request size. Segment size or Elasticsearch's `store.size_in_bytes` is not the input byte count: data is compressed, split into segments, merged, and replicated across replicas.

### Response time

With the Bulk API, one HTTP response represents the entire batch. Measure the round-trip time of each Bulk request on the client side and record a histogram to calculate:

- **p50**: half of the requests complete within this time or faster.
- **p95**: 95% of the requests complete within this time or faster.
- **p99**: 99% of the requests complete within this time or faster.

p95 and p99 reveal tail latency that averages often hide. Record the document count and byte size of each batch alongside these metrics, because larger batches typically have higher latency than smaller batches. If you need to measure processing time from when the application receives an event until it acknowledges the caller, also measure end-to-end latency at the application layer; Bulk request latency does not include all the time spent waiting in the application's queues.

### Rejection rate

A rejection is a write operation refused by Elasticsearch when a component cannot accept more work, usually due to the write thread pool or indexing pressure. Rejections typically appear as HTTP 429 or item-level errors with status 429 and error types such as `es_rejected_execution_exception`.

```text
rejection_rate_percent =
    number of rejected operations / total attempted operations × 100
```

For a Bulk request rejected with HTTP 429 at the request level, count all documents in the batch as rejected operations for that attempt. For a Bulk response with `errors: true`, count each item with status 429 individually.

If the client retries, record both the attempt count and the final outcome. The per-attempt rejection rate reflects the pressure Elasticsearch experienced, even if subsequent retries succeed. The final failure rate after retries is a separate metric, reflecting the number of operations that could not complete. These two rates answer different questions.

## 2. Collecting Metrics from the Client and Elasticsearch

No single server-side API can replace all client-side metrics. The client knows when a request starts and ends, how many documents are in the batch, how many bytes the payload is, and which operations were acknowledged as successful. Elasticsearch provides internal counters to cross-check throughput and locate bottlenecks.

Diagram of measurement points:

```mermaid
flowchart LR
    LG[Load generator or application] -->|Bulk NDJSON| ES[Elasticsearch]
    LG --> CM[Client metrics: throughput, latency, item status]
    ES --> IS[Index stats: index_total, index_failed]
    ES --> TP[Thread pool: active, queue, rejected]
    ES --> IP[Indexing pressure]
    ES --> ING[Ingest pipeline stats]
    CM --> R[Measurement report]
    IS --> R
    TP --> R
    IP --> R
    ING --> R
```

### Measuring on the client side

For each Bulk request, record at least:

- Start time and response receipt time, using a monotonic clock to compute duration.
- Number of documents or operations in the batch.
- NDJSON size in bytes.
- HTTP status, round-trip time, and retry count.
- Counts of successful items, rejected items (429), data error items (e.g., 400), conflicts (e.g., 409), and other errors.
- Number of operations waiting in the application queue, if the application has a queue.

Use a histogram for latency instead of recording only the average. Label metrics by workload, index, batch size, and concurrency level so runs can be compared. Avoid putting document IDs or personal data values into metric labels, as they create high cardinality and can expose data.

Example of sending a batch with curl:

```bash
curl -sS -X POST "$ES_URL/orders/_bulk" \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary @batch.ndjson \
  -w '\nhttp_code=%{http_code} total_time_s=%{time_total}\n'
```

The `batch.ndjson` file must use NDJSON format: each action and document is on its own line, and the file ends with a newline character. The command above is useful for testing a single batch and observing the request duration. To obtain reliable p50/p95/p99 values, collect durations across many requests from the load generator or application and compute the histogram over the entire measurement window.

### Reading index statistics

The index stats API provides cumulative counters for indexing activity:

```http
GET /orders/_stats/indexing?filter_path=indices.*.primaries.indexing.index_total,indices.*.primaries.indexing.index_time_in_millis,indices.*.primaries.indexing.index_failed,indices.*.primaries.indexing.index_current
```

Commonly used fields:

- `index_total`: total number of recorded index operations.
- `index_time_in_millis`: cumulative total indexing processing time.
- `index_failed`: number of failed index operations.
- `index_current`: number of indexing operations currently being processed at the time of sampling.

Use the `primaries` section when you want to track activity on primary shards. The `total` section includes both primaries and replicas, so it cannot be compared directly against the number of documents sent by the application without aligning the counting method.

These counters are cumulative values. Take snapshots at the start and end of the measurement window and calculate the delta. Do not treat the current value as instantaneous throughput. If a node restarts, an index is deleted, or counters reset during the measurement window, discard that window or split it into valid intervals.

### Monitoring the write thread pool

Retrieve thread pool statistics across nodes:

```http
GET /_nodes/stats/thread_pool?filter_path=nodes.*.name,nodes.*.thread_pool.*.active,nodes.*.thread_pool.*.queue,nodes.*.thread_pool.*.rejected,nodes.*.thread_pool.*.completed
```

Observe these fields:

- `active`: number of workers currently executing tasks.
- `queue`: number of queued tasks.
- `rejected`: total number of tasks rejected since node startup.
- `completed`: total number of tasks completed.

In modern Elasticsearch versions, the write thread pool is usually the place to look when investigating indexing. Pool names can vary by version and task type; query all of `thread_pool.*` first, then identify the pools related to write operations on the running cluster. Do not assume every version has the exact same list of pools.

`queue` and `active` are point-in-time snapshots at the moment of the query. `rejected` and `completed` are cumulative counters; you must calculate the delta between two snapshots. A short queue at sampling time does not prove there was no bottleneck earlier.

Note the unit of counting: `thread_pool.rejected` counts rejected tasks, not necessarily the number of documents. A single task may represent an entire Bulk request containing many items. Use client-side item results to calculate the per-document/per-operation rejection rate; use thread-pool counters to monitor server-side pressure.

### Monitoring indexing pressure

Indexing pressure lets you observe the memory Elasticsearch uses for write operations and the number of rejections caused by memory pressure:

```http
GET /_nodes/stats/indexing_pressure
```

Monitor current memory, memory limits, and rejection counters at coordinating, primary, and replica levels if the version in use provides those fields. When 429 errors increase without a corresponding rise in the write queue, indexing pressure is one place to check.

### Monitoring ingest pipelines

If requests go through an ingest pipeline, retrieve node-level pipeline statistics:

```http
GET /_nodes/stats/ingest
```

Summary metrics include execution count, cumulative processing time, currently processing count, and failure count. Use the counter deltas over the same measurement window. If throughput drops while pipeline time increases, check for CPU-intensive processors or external service calls inside the pipeline.

## 3. Procedure for Running a Repeatable Benchmark

### Preparing the workload

Before running, record the configuration settings that directly affect write speed:

- Elasticsearch version, number of nodes, and node roles.
- Number of primary shards, number of replicas, and shard allocation.
- Mapping, analyzers, ingest pipelines, and document size.
- `refresh_interval`, refresh policy, and data freshness requirements.
- Hardware specs, disk capacity, storage type, heap, and resource limits.
- Concurrent search load or background tasks running at the same time.

Use data representative of production in size, field distribution, mapping, and ratio of new documents to updates. Using small datasets or repeating a handful of IDs may produce results that do not represent the real workload.

Keep cluster configuration and dataset identical across comparisons. If you change replicas, refresh interval, pipeline, or mapping, document that change in the results because each change can alter throughput and latency.

### Running warm-up and measurement windows

A run should have three phases:

1. **Warm-up:** send load so the JVM, caches, connections, and related components reach a steady state. Exclude this phase from the main results.
2. **Steady state:** maintain a stable send rate and concurrency long enough to observe both indexing and segment merges.
3. **Cooldown:** stop sending data, observe the queue draining, and record the time it takes for the system to finish remaining backlog work.

At the start and end of the steady-state phase, capture the same set of stats APIs. Simultaneously, the client records the latency histogram, successful document count, attempt count, byte count, and each error type. Synchronize timestamps between the measurement system and the servers to make log correlation easier.

### Scaling load in a controlled manner

Start with low concurrency and a moderate batch size, then increase in steps. A batch of a few MB can serve as an experimental starting point, though the right size depends on documents, mappings, pipelines, network, and the cluster. Increase batch size gradually until throughput stops improving or latency/rejections rise noticeably.

After finding a reasonable batch size, increase the number of concurrent requests step by step. Change only one factor at a time so you know what caused the result. Stop increasing load when rejections rise continuously, queues fail to drain, or p95/p99 exceeds service targets.

Do not call refresh after every batch during a normal throughput test. Keep the refresh policy identical to production; if you test changing `refresh_interval`, record it as a separate experimental configuration and only apply it when data freshness requirements permit. Likewise, do not disable replicas in a test if the goal is to predict the performance of a production cluster running with replicas.

## 4. Calculating Deltas and Reading Results

Suppose two snapshots are taken 120 seconds apart:

| Counter | Window Start | Window End | Delta |
|---|---:|---:|---:|
| `primaries.indexing.index_total` | 1,000,000 | 3,400,000 | 2,400,000 |
| `primaries.indexing.index_failed` | 12 | 132 | 120 |
| `write.rejected` across nodes | 40 | 1,240 | 1,200 |

During this window, Elasticsearch recorded 2,400,000 additional primary index operations, 120 failed index operations, and 1,200 rejected write tasks. Throughput according to the index counter is:

```text
2,400,000 / 120 = 20,000 index operations/second
```

This is throughput based on server counters. Report the number of operations confirmed as successful by the client separately from Bulk item responses; the two numbers may differ due to retries, errors, operation types, replicas, and snapshot timing. Do not automatically treat `index_total - index_failed` as the client-side successful document count without confirming the counter semantics for your specific version and workload.

If the client recorded 2,400,000 attempted operations in the same window and 1,200 rejected operations, the per-attempt rejection rate is:

```text
1,200 / 2,400,000 × 100 = 0.05%
```

When retries occur, the denominator must count every operation across every attempt if calculating the per-attempt rejection rate. If you want to calculate the final failure rate, the denominator includes only the initial logical operations and the numerator is the number of operations still failing after retries finish. Document the calculation method clearly on your dashboard.

Latency is computed from the client-side histogram. For example, suppose a measurement window shows p50 = 80 ms, p95 = 240 ms, and p99 = 620 ms. This indicates that most batches complete quickly, while a small fraction of requests experience high latency. Correlate those slow requests with batch size, concurrency, receiving node, and moments when queues grew to find the root cause.

## 5. Interpreting Common Signals

| Observation | Possibilities to Check | Experimental Mitigation |
|---|---|---|
| Throughput rises, p95 stable, rejections near 0 | Cluster still has headroom | Increase load in steps to find saturation point |
| Queue and rejected increase, p95/p99 increase | Write pool overloaded or backpressure active | Reduce concurrency, reduce batch size, add exponential backoff with jitter |
| Throughput plateaus, rejections low, high CPU or disk | Bottleneck in CPU, storage, merge, or pipeline | Check hot nodes, disk latency, merge, and pipeline time |
| p95 increases while queue is low | Large batches, network, coordinating node, or slow pipeline | Group latency by batch size and node |
| HTTP 200 but Bulk response has `errors: true` | One or more items failed in the batch | Count per-item errors and classify by status/error type |
| 429 increases without clear write queue growth | Indexing pressure or another throttling mechanism | Check indexing pressure and returned error payloads |
| Throughput drops after running for a while | Segment merge, GC, disk saturation, or background load | Extend measurement duration, monitor merge/GC/disk, and compare after warm-up |

Do not draw conclusions from a single metric alone. For example, `queue = 0` in one snapshot does not rule out earlier queue spikes; `rejected` is a cumulative counter so you must look at the delta. Similarly, a Bulk response with HTTP 200 does not guarantee every item succeeded.

## 6. Classifying Errors to Avoid Confusing Rejections with Data Errors

The Bulk API returns per-item results. A response can have HTTP status 200 while the `errors` field is `true`, meaning you must inspect each item:

```json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "order-101",
        "status": 201
      }
    },
    {
      "index": {
        "_id": "order-102",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution"
        }
      }
    },
    {
      "index": {
        "_id": "order-103",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field"
        }
      }
    }
  ]
}
```

Minimum classification:

- **2xx:** item accepted successfully.
- **429:** item or request rejected due to backpressure; can be retried in a controlled manner.
- **400:** usually a data or mapping error; fix the data/mapping before resending.
- **409:** conflict; handle according to operation semantics and business requirements.
- **5xx or network errors:** investigate cluster state and retry safety.

Do not retry all errors indefinitely. For 429, use exponential backoff with jitter and cap the retry count to ease pressure. For 400, retrying the exact same payload usually will not resolve the error. When timeouts or connection drops occur, the client may not know whether the server processed the request; use stable IDs and appropriate write semantics to limit duplicate writes during retries.

Do not sum `thread_pool.rejected`, indexing pressure rejections, and HTTP 429 counts into a single total if they reflect the same rejected operation. Choose one source as the primary rejection metric—typically client-side item/request results—and use server-side counters to verify and locate where rejections occurred.

## 7. Using Metrics to Optimize

Once you have a baseline, optimize in a controlled loop:

1. **Define targets:** set minimum throughput, maximum p95/p99 latency, and acceptable rejection rate based on service requirements.
2. **Tune batch size:** gradually increase batch size while holding concurrency steady, tracking throughput and latency.
3. **Tune concurrency:** hold the chosen batch size and increase concurrent requests until throughput plateaus or overload signals appear.
4. **Tune backpressure:** if 429 responses rise, slow the send rate, reduce concurrency, and apply exponential backoff with jitter.
5. **Find bottlenecks:** correlate CPU, heap/GC, disk latency, shard distribution, merges, ingest pipelines, and concurrent search load.
6. **Repeat:** run multiple trials with the same dataset and configuration; report the median across runs along with the range of variation, rather than cherry-picking the single best run.

If a pipeline has an expensive processor, measure pipeline stats separately before changing shard configurations. If a single node or shard receives most of the write traffic, check routing keys and data distribution. If storage or merging is the bottleneck, increasing concurrency usually just worsens queues and latency.

Changes like increasing `refresh_interval`, adjusting replicas, or changing the primary shard count can improve throughput for some workloads, but they also affect data freshness, fault tolerance, load distribution, and operational cost. Make one change at a time, record the before/after configuration, and re-verify application requirements.

## 8. Report Template for Each Benchmark Run

| Attribute | Values to Record |
|---|---|
| Time and duration | Start/end timestamps, steady-state duration in seconds |
| Cluster configuration | Version, nodes, primary/replica counts, resources |
| Workload | Document count, average size, mapping, pipeline, index/update ratio |
| Load generator | Batch size, concurrency, number of clients, retry policy |
| Throughput | Successful operations/s and payload bytes/s |
| Latency | p50, p95, p99 of Bulk requests; end-to-end latency if applicable |
| Rejections | Attempt count, rejected operations count, rejection rate |
| Final errors | Failed item counts by HTTP status and error type |
| Server counters | Deltas for index_total, index_failed, thread-pool rejected/completed |
| Resource pressure | Queue, indexing pressure, CPU, heap/GC, disk, and merges |
| Conclusion | Saturation point, observed bottlenecks, and tested changes |

Before comparing two runs, confirm they used the same dataset, counting method, steady-state duration, and cluster configuration. If one run had different search traffic, refresh policy, or replica count than the other, explicitly note that difference in the report.

## 9. Pitfalls to Avoid

- Using the duration of a single Bulk request to represent the p95/p99 of the entire workload.
- Checking only the HTTP status of the Bulk request while ignoring per-item statuses.
- Treating cumulative counters as throughput without computing deltas.
- Summing rejection sources that may be counting the same event.
- Using added store size as the ingested payload byte count.
- Dividing `index_time_in_millis` by benchmark duration to infer request latency. This is cumulative processing time inside Elasticsearch, not client round-trip latency.
- Running measurements that are too short to capture the impact of refreshes, segment merges, GC, or background load.
- Changing multiple parameters at once, making it impossible to determine which change produced the result.
- Failing to record retries, leaving throughput and rejection rates unexplainable.

A good benchmark allows someone else to reproduce it with the same workload, reconcile client metrics against Elasticsearch counters, and explain why throughput, latency, or rejections changed.
