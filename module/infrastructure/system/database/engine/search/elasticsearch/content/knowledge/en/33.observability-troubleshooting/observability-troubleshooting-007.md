# Handling circuit_breaking_exception, Rejected Execution, and 429 Errors

When Elasticsearch returns HTTP 429, the system is rejecting a request to protect resources or control load. The 429 code by itself does not explain the cause. A request may be blocked by a circuit breaker due to memory pressure, rejected because a thread pool is full, or blocked at indexing pressure when outstanding write operations exceed limits.

An effective response is to read the error type and error reason, correlate the originating node with breaker, thread pool, and indexing pressure metrics, and then reduce the specific load causing the bottleneck. Controlled retries handle transient errors, whereas aggressive retries or raising queue/breaker limits without evidence can worsen cluster overload.

This lesson belongs to the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, chapter “Observability and Troubleshooting,” focusing on three common manifestations: `circuit_breaking_exception`, `es_rejected_execution_exception`, and HTTP 429.

## 1. Distinguishing the Three Error Symptoms

| Symptom | Meaning | First Source to Check |
|---|---|---|
| `circuit_breaking_exception` | An operation is estimated to consume more JVM heap than tracked breaker limits allow | Node Stats breakers, heap, and breaker type |
| `es_rejected_execution_exception` | A task is rejected when a thread pool or indexing pressure mechanism cannot accept more work | Thread pool queues/rejections, indexing pressure |
| HTTP 429 Too Many Requests | HTTP status indicating a request was rejected | Response body, error type, node/logs, and origin of the response |

A `circuit_breaking_exception` is typically returned with HTTP 429. `es_rejected_execution_exception` is also typically returned with HTTP 429. Therefore, handling logic should not rely solely on status codes; inspect the error type and reason.

Some architectures also place a proxy, load balancer, or managed gateway in front of Elasticsearch. If the response lacks a familiar Elasticsearch error payload, inspect the gateway, request IDs, and logs at that layer before assuming an Elasticsearch node rejected the request.

~~~mermaid
flowchart TD
    A["Client receives HTTP 429"] --> B{"Read error.type and error.reason"}
    B -->|"circuit_breaking_exception"| C["Check breakers and JVM heap"]
    B -->|"es_rejected_execution_exception"| D{"Identify rejection source"}
    D -->|"queue full"| E["Check thread pools"]
    D -->|"indexing pressure"| F["Check coordinating / primary / replica"]
    B -->|"No Elasticsearch error type"| G["Check proxy, gateway, or rate limits"]
    C --> H["Reduce per-request memory and concurrency"]
    E --> I["Reduce bursts, address slow tasks, balance load"]
    F --> J["Reduce bulk/concurrency and apply backpressure"]
    G --> K["Correlate gateway logs and limits"]
~~~

## 2. Reading Responses and Preserving Evidence Before Acting

During an incident, capture an intact sample response alongside its timestamp and triggering request. At a minimum, record:

- HTTP status, `error.type`, `error.reason`, `root_cause`, and `caused_by` if present.
- Endpoint, index/data stream, operation type (search, bulk, index, update, aggregation), and request size.
- Timestamp, node or shard named in the error, and correlation/request ID if available.
- Retry count, plus succeeded and failed operations in the same window.
- Elasticsearch version and any recent workload or configuration changes.

Example circuit breaker error:

~~~json
{
  "error": {
    "root_cause": [
      {
        "type": "circuit_breaking_exception",
        "reason": "[parent] Data too large, data for [<http_request>] would be [123848638/118.1mb], which is larger than the limit of [123273216/117.5mb], real usage: [120182112/114.6mb], new bytes reserved: [3666526/3.4mb]"
      }
    ],
    "type": "circuit_breaking_exception",
    "reason": "[parent] Data too large",
    "bytes_wanted": 123848638,
    "bytes_limit": 123273216
  },
  "status": 429
}
~~~

`bytes_wanted` and `bytes_limit` show the estimated memory required and the limit enforced by the breaker. `reason` typically identifies the breaker name, request category, and estimated memory bytes. Use these details to locate the offending request or workload.

Example rejected execution error:

~~~json
{
  "error": {
    "type": "es_rejected_execution_exception",
    "reason": "rejected execution of org.elasticsearch.common.util.concurrent.TimedRunnable on QueueResizingEsThreadPoolExecutor[name = node-a/search, ...]"
  },
  "status": 429
}
~~~

Pool names such as `search` inside `reason` isolate the workload type. For indexing pressure, `reason` may cite coordinating, primary, or replica operations alongside the bytes counted toward write pressure.

**Do not delete logs, restart nodes, or change breaker limits before capturing metric snapshots.** Counters and incident traces can be lost or become hard to correlate after a node restarts.

## 3. Diagnosing Circuit Breakers

### What Do Circuit Breakers Protect?

Elasticsearch uses circuit breakers to stop operations when projected memory usage exceeds limits. Different breakers monitor different usage categories:

| Breaker | Protection Scope | Example Workload |
|---|---|---|
| Parent / total | Overall tracked memory at the node level | Many heavy concurrent requests |
| Request | Temporary data structures for a single request | Memory-heavy aggregations or queries |
| Fielddata | Fielddata cache memory | Sorting/aggregating on `text` fields with fielddata |
| In-flight requests | HTTP/transport requests currently being handled | Many large simultaneous requests |
| EQL sequence / ML / specialized breakers | Workloads with dedicated memory requirements | Sequence queries or model inference |

The parent breaker considers total usage. Under current default configuration, when `indices.breaker.total.use_real_memory` is `true`, the parent breaker defaults to 95% of JVM heap. When using reservation-based calculation instead of real memory, configuration docs cite a default of 70%. Verify the exact settings and version on your cluster.

Common defaults described in current Elasticsearch documentation include:

| Setting | Reference Default | Meaning |
|---|---:|---|
| `indices.breaker.total.limit` | 95% heap when using real memory | Parent breaker limit |
| `indices.breaker.fielddata.limit` | 40% heap | Fielddata limit |
| `indices.breaker.request.limit` | 60% heap | Request structure limit |
| `network.breaker.inflight_requests.limit` | 100% heap | In-flight request limit, still bounded by parent |

Breakers use different estimation methods and scopes; do not sum the percentages in the table as independent heap budgets. Circuit breakers also do not track every type of memory and do not guarantee complete immunity from `OutOfMemoryError`.

### Checking Breaker Statistics

Retrieve stats across all nodes:

~~~http
GET /_nodes/stats/breaker
~~~

Or filter strictly to breakers to reduce response size:

~~~http
GET /_nodes/stats?filter_path=nodes.*.breakers
~~~

Each breaker includes key fields such as:

- `estimated_size_in_bytes`: estimated memory currently in use.
- `limit_size_in_bytes`: breaker limit.
- `tripped`: number of times the breaker has tripped since node startup.
- `overhead`: multiplier applied in estimates.

`tripped` is a cumulative counter. Capture two snapshots and compute the delta over the incident window; a large historical number does not mean the breaker is actively tripping right now.

From Elasticsearch 9.3 onward, a dedicated CAT API is available for quick inspection:

~~~http
GET /_cat/circuit_breaker?v
~~~

On earlier versions, use the Node Stats API.

### Correlating with Heap and Node Load

~~~http
GET /_cat/nodes?v&h=name,ip,node.role,cpu,heap.percent,ram.percent,load_1m
GET /_nodes/stats/jvm
GET /_nodes/hot_threads
~~~

Look for these signs:

- Heap stays consistently high and climbs rapidly during error windows.
- One node exhibits much higher heap or CPU than peers in the same role.
- Hot threads persistently show aggregations, searches, scripts, or indexing consuming CPU.
- Many large requests run simultaneously on one coordinating node.
- Frequent GC or rising GC duration coincides with breaker trips.

Elastic documentation recommends addressing memory pressure when heap usage stays above roughly 85%, before the default parent breaker triggers at higher thresholds. This is an operational signal to investigate, not a threshold guaranteeing every cluster is safe below it.

### Identifying Which Breaker Tripped

- **Parent breaker:** usually total heap pressure from concurrent activities. Inspect concurrency, heavy requests, caches, and node-wide heap pressure.
- **Request breaker:** inspect aggregations, cardinality, bucket counts, complex queries, result sizes, and concurrent requests.
- **Fielddata breaker:** inspect fielddata on `text` fields, especially with high cardinality.
- **In-flight requests breaker:** inspect HTTP/transport payload sizes and large concurrent requests.

## 4. Fixing circuit_breaking_exception by Root Cause

### Memory-Intensive Aggregations or Queries

Aggregations on high-cardinality fields, many buckets, or wide time ranges can allocate huge temporary structures. Remedies:

- Narrow time ranges using a filter before aggregating.
- Query only the fields actually needed.
- Reduce bucket counts, `terms.size`, and nested bucket depths.
- Use `composite` aggregations to paginate through large bucket sets rather than requesting all at once.
- Split large workloads into smaller requests with bounded concurrency.
- Consider materializing or precomputing frequently queried metrics.

For example, instead of aggregating across many months simultaneously, restrict the time window and bucket count:

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-11-01T00:00:00Z",
        "lt": "2026-11-08T00:00:00Z"
      }
    }
  },
  "aggs": {
    "by_status": {
      "terms": {
        "field": "status.keyword",
        "size": 20
      }
    }
  }
}
~~~

This example bounds both the data window and bucket count. Appropriate limits depend on actual cardinality and business requirements.

### Fielddata Breaker

Fielddata on `text` fields can consume large amounts of heap, especially with many tokens or high cardinality. For fields needing sorting or aggregations, typically use a `keyword` multi-field backed by doc values.

Example mapping:

~~~http
PUT /products
{
  "mappings": {
    "properties": {
      "description": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      }
    }
  }
}
~~~

Aggregating on `description.keyword`:

~~~http
POST /products/_search
{
  "size": 0,
  "aggs": {
    "by_description": {
      "terms": {
        "field": "description.keyword",
        "size": 20
      }
    }
  }
}
~~~

If an existing index lacks the multi-field, updating the mapping does not retroactively populate doc values for existing documents. Plan a reindex or data update accordingly.

Clear the fielddata cache only as an emergency tactical step when you understand the impact:

~~~http
POST /_cache/clear?fielddata=true
~~~

This action impacts active searches relying on fielddata and forces caches to reload. Never use it as a recurring band-aid instead of fixing mappings or queries.

### In-Flight Request Breaker

When payloads are huge or many large requests arrive simultaneously:

- Reduce batch sizes in the Bulk API.
- Lower concurrent requests on clients.
- Avoid sending unnecessary `_source` or response fields.
- Split oversized requests into bounded chunks.
- Use bounded queues in applications and apply backpressure when queues fill.

### Parent Breaker and Node-Wide Heap Pressure

If the parent breaker trips due to combined workloads, identify the pressured node and concurrent requests. Reduce concurrency, optimize heavy requests, review fielddata/caches, and examine shard distribution. If heap remains insufficient for a reasonable workload after optimization, re-evaluate heap sizing and node RAM per Elasticsearch operational guidance.

Never raise `indices.breaker.total.limit` or child breaker limits just to suppress errors. Raising limits allows requests to consume more heap and pushes nodes closer to `OutOfMemoryError`. Breaker tuning should only happen after understanding the memory budget, testing in an appropriate environment, and preparing a rollback plan.

## 5. Diagnosing Rejected Execution

### How Thread Pools and Queues Work

Each node maintains thread pools for categories of work. When worker threads are busy, tasks wait in a queue. If both workers and the queue are full, Elasticsearch rejects the task.

~~~text
Request arrives
    |
    v
Worker free in thread pool?
    | Yes
    +------> Execute task
    |
    No
    v
Space left in queue?
    | Yes
    +------> Enqueue task
    |
    No
    v
Reject task -> es_rejected_execution_exception
~~~

Common pools to monitor include `search`, `write`, and `write_coordination`. Pool names and task splits vary across versions. In current Elasticsearch 9.x, `write_coordination` handles Bulk request coordination while `write` handles write operations and ingest processors. Elasticsearch 9.0 and earlier still use `write` for bulk requests. Read pool names directly from responses and CAT APIs on your cluster instead of assuming fixed names across versions.

### Checking Thread Pools

~~~http
GET /_cat/thread_pool?v&s=node_name,name&h=node_name,name,active,queue,queue_size,rejected,completed
~~~

Or via Node Stats:

~~~http
GET /_nodes/stats/thread_pool
~~~

Meaning:

| Field | Metric Type | How to Read |
|---|---|---|
| `active` | Point-in-time snapshot | Number of workers currently executing |
| `queue` | Point-in-time snapshot | Number of waiting tasks |
| `queue_size` | Config/limit at query time | Maximum tasks the queue can hold |
| `rejected` | Cumulative counter | Total tasks rejected since node startup |
| `completed` | Cumulative counter | Total tasks completed since node startup |

Take two snapshots spaced apart and compute:

~~~text
rejected_delta = rejected_end - rejected_start
completed_delta = completed_end - completed_start
rejection_ratio = rejected_delta / (rejected_delta + completed_delta)
~~~

Apply this ratio only when both counters come from the same node and thread pool without resets or restarts between snapshots. This reflects the ratio of completed vs. rejected pool tasks in the window, not the application-level document error rate.

A persistently rising queue indicates tasks arrive faster than they are processed over a sustained period. A snapshot showing `queue` at 0 does not prove there was no recent backlog; monitor time series continuously.

### Finding Why Queues Fill Up

~~~http
GET /_nodes/hot_threads
GET /_cat/nodes?v&s=cpu:desc
GET /_tasks?detailed=true&human=true
GET /_cat/pending_tasks?v
GET /_cat/shards?v
~~~

Check these possibilities:

- High CPU or persistent hot threads: queries, aggregations, scripts, or ingest processors consuming CPU.
- One node showing much higher `queue`/`rejected` than others: hotspots, skewed routing, or uneven shard distribution.
- `search` pool rejecting: expensive queries, wide shard fan-out, huge fetch responses, or excessive search concurrency.
- `write` pool rejecting: ingest rate exceeds capacity, heavy ingest pipelines, or too many concurrent bulk requests.
- `write_coordination` rejecting: too many simultaneous Bulk requests or excessive batch/coordinating overhead.
- Rising pending cluster tasks: cluster state updates or admin tasks running slowly.
- Concurrent recovery, relocation, or CCR: background work competing for CPU, disk, and network.

Use `write` or `search` filters in the Task Management API to locate long-running tasks. If a task is `cancellable` and no longer needed, consider cancelling it after confirming business impact.

## 6. Indexing Pressure and Write-Stage Rejections

Indexing pressure tracks memory tied to in-flight indexing requests. A write request flows through three stages:

1. **Coordinating:** the receiving node prepares to forward operations to primary shards.
2. **Primary:** the primary shard performs the write and prepares replication.
3. **Replica:** replica shards receive and apply the operation.

Stages can span multiple nodes. A node may reject work at coordinating/primary when outstanding indexing bytes exceed limits. At the replica stage, rejections have a separate threshold so nodes prioritize finishing in-flight replica operations.

The `indexing_pressure.memory.limit` setting defaults to 10% of heap per current configuration docs. Do not raise this limit simply because rejections appear; indexing also requires memory for buffers, listeners, and other Elasticsearch components.

### Reading Indexing Pressure Stats

~~~http
GET /_nodes/stats/indexing_pressure
~~~

Or filter to the relevant section:

~~~http
GET /_nodes/stats?filter_path=nodes.*.indexing_pressure
~~~

Monitor outstanding bytes and rejection counters across coordinating, primary, replica, and total. Counters are cumulative since node startup, so compute deltas between snapshots.

Example indexing pressure error:

~~~json
{
  "error": {
    "type": "es_rejected_execution_exception",
    "reason": "rejected execution of coordinating operation [coordinating_and_primary_bytes=..., replica_bytes=..., all_bytes=..., max_coordinating_and_primary_bytes=...]"
  },
  "status": 429
}
~~~

`reason` specifies the operation stage and tracked byte counts. If failures cluster at coordinating/primary, inspect batch sizes, concurrent bulk requests, and receiving nodes. If replica pressure rises, inspect replication speed, slow replica nodes, disk/network, and recovery.

### Ways to Reduce Indexing Pressure

- Reduce document counts and byte sizes per Bulk request.
- Lower concurrency and enforce bounded queues in the application.
- Pace producers dynamically using response times and 429 rates.
- Optimize ingest pipelines, especially processors calling external services or inference models.
- Inspect hot nodes, shard routing, and slow-writing replicas.
- Avoid running recovery, reindex, CCR, and ingest bursts simultaneously when resources are tight.
- Evaluate adding node capacity after isolating whether the bottleneck is compute, heap, disk, or network.

A large bulk batch holds memory across multiple stages until downstream steps complete. Fewer requests with oversized batches do not always reduce pressure; benchmark both payload size and concurrency.

## 7. Handling HTTP 429 in the Bulk API

The Bulk API can return HTTP 200 while individual items inside fail. Applications must inspect `errors` and each item inside `items`.

Example response for a batch with one succeeded item, one rejected item, and one mapping error item:

~~~json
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
~~~

Handling rules:

- `2xx` item: record success.
- `429` item: eligible for retry with backoff, as this is typically transient overload.
- `400` item: fix mapping or payload; retrying identical data will not succeed.
- `409` item: handle per application conflict/versioning semantics.
- `5xx` or network timeout: determine how far the request progressed before retrying to prevent duplicate writes.

Never retry an entire batch when only a few items failed. Retain only failed items' actions/sources and retry them selectively. If a request timed out, the client may not know whether the server applied part or all of it; use stable document IDs and appropriate write semantics to control idempotency.

### Exponential Backoff and Jitter

Immediate retries amplify load right when the cluster is overloaded. Use exponential backoff with jitter and a capped retry count:

~~~text
base_delay = 200 milliseconds
max_delay = 30 seconds

for attempt in 0..max_attempts:
    send request or failed bulk items

    if success:
        stop

    if error is permanent:
        send to failure handling
        stop

    if error is 429 or transient 503:
        delay_cap = min(max_delay, base_delay * 2^attempt)
        wait random(0, delay_cap)
        retry only failed operations
~~~

Values in this example are design starting points, not mandatory parameters. Choose retry counts, delay caps, and queue retention according to your latency budget, throughput, and buffering capacity.

Ensure retries do not create duplicate side effects:

- Use stable document IDs for index operations where appropriate.
- For `create` operations, handle conflicts if a prior attempt already succeeded.
- For scripted updates incrementing counters or balances, verify idempotency before retrying.
- With optimistic concurrency control, handle conflicts by re-reading the version and reapplying business logic.
- Route unretryable items to failure handling or a dead-letter queue.

## 8. Step-by-Step Incident Workflow

### Step 1: Identify Scope

Determine whether 429s occur on `search`, `bulk`, `index`, `update`, `inference`, or administrative requests. Check whether errors hit one node or many, one index or many, and whether they are continuous or bursty.

### Step 2: Classify the Error

- `circuit_breaking_exception`: follow the breaker and memory pressure path.
- `es_rejected_execution_exception`: check thread pools, indexing pressure, and exact reason.
- HTTP 429 without an Elasticsearch error type: check external gateways or rate limiters.

### Step 3: Capture Simultaneous Metrics

~~~http
GET /_cat/nodes?v&h=name,node.role,cpu,heap.percent,ram.percent,load_1m
GET /_cat/thread_pool?v&h=node_name,name,active,queue,queue_size,rejected,completed
GET /_nodes/stats/breaker
GET /_nodes/stats/indexing_pressure
GET /_nodes/hot_threads
GET /_tasks?detailed=true&human=true
~~~

Record timestamps and sample again shortly after to compare counter deltas. Never rely on a single snapshot.

### Step 4: Controlled Load Reduction

- Lower concurrency on clients or producers.
- Reduce bulk byte sizes and search response sizes.
- Pause non-urgent reindex, backfill, aggregation, or batch jobs consuming resources.
- Enable retry backoff with jitter and bounded queues.
- Retain failing requests for analysis rather than dropping input data.

### Step 5: Address the Bottleneck

Based on metrics, optimize queries, mappings, pipelines, shard routing, or workload balance. If nodes genuinely lack capacity, evaluate scaling resources or adding nodes to the right data tier. After changes, re-run representative workloads to confirm queues, breakers, and latency stabilize.

### Step 6: Confirm Recovery

Observe across multiple consecutive windows:

- No new rejections or rejection rate drops to target levels.
- Queues stop growing and return toward baseline.
- Heap, GC, CPU, disk, and network stabilize.
- Search/write latencies return within SLO.
- Client retry queues drain without creating duplicates or data loss.

## 9. Symptom and Remediation Matrix

| Symptom | Possible Cause | Actions to Take |
|---|---|---|
| Parent breaker trips on a node | Heap pressure or multiple heavy concurrent requests | Identify requests, concurrency, heap/GC, and shard placement |
| Request breaker trips during aggregation | Too many buckets, high cardinality, wide data windows | Limit buckets, filter early, use `composite` aggregation, reduce parallelism |
| Fielddata breaker trips | Sorting/aggregating on `text` fields via fielddata | Use `keyword`/doc values, review mappings, and reindex |
| In-flight breaker trips | Huge payloads or too many large concurrent requests | Reduce batch bytes and concurrent requests |
| Search queue/rejected rising | Expensive queries, wide fan-out, saturated CPU | Optimize queries, lower concurrency, inspect hot threads |
| Write queue/rejected rising | Ingest rate exceeds processing capacity | Lower producer rate, adjust bulk size, reduce pipeline cost |
| Write coordination rejected | Bulk coordination overloaded | Reduce concurrent bulk requests, tune batch sizes |
| Indexing pressure rejection | High outstanding write bytes, slow replicas | Reduce write load, inspect primary/replica, disk/network |
| Only one node returns 429 | Hot shard, skewed routing, or weaker node | Compare node stats, shard allocation, and workload |
| 429 at gateway without ES error type | Rate limit or proxy overload | Check gateway logs, quotas, and upstream health |

## 10. Actions That Commonly Worsen Incidents

- **Unlimited or immediate retries:** amplify request rates while the cluster is already overloaded.
- **Immediately raising thread pool `queue_size`:** keeps more tasks waiting, raises latency, and increases memory pressure.
- **Arbitrarily increasing thread counts:** adds CPU contention and context switching without adding CPU or disk capacity.
- **Raising breaker limits to stop 429s:** can turn protected rejections into `OutOfMemoryError`.
- **Raising indexing pressure limits without understanding workload:** steals memory from other subsystems and destabilizes nodes.
- **Restarting nodes immediately on breaker trips:** destroys evidence, triggers recovery/rebalancing, and adds load to remaining nodes.
- **Reflexively clearing all caches:** slows searches while caches reload.
- **Retrying entire Bulk requests when only a few items failed:** can overwrite succeeded items or trigger conflicts.
- **Looking only at HTTP status codes:** misses detailed causes inside error bodies and item responses.

Thread pools and breakers exist to protect nodes. When rejections occur, treat them as a signal to regulate workload rate or cost before changing resource limits.

## 11. Operational Checklist

- [ ] Capture response body, error type, reason, timestamp, and request ID.
- [ ] Distinguish circuit breakers, thread pool rejections, indexing pressure, and gateway 429s.
- [ ] Collect breaker stats and heap/GC per node.
- [ ] Collect thread pool `queue`, `active`, `rejected`, and `completed` per node/pool.
- [ ] Compute counter deltas rather than drawing conclusions from cumulative totals.
- [ ] Inspect indexing pressure when errors cite coordinating/primary/replica operations.
- [ ] Inspect hot threads, long-running tasks, and shard hotspots.
- [ ] Reduce bulk bytes, query memory, and concurrency based on root cause.
- [ ] Implement exponential backoff with jitter and bounded retries.
- [ ] Retry only failed bulk items; preserve data and route permanent errors separately.
- [ ] Do not raise breaker/thread pool/pressure limits without evidence and a test plan.
- [ ] Verify queues, latency, heap, error rates, and retry backlogs return to targets.
- [ ] Document root cause, remediations, and alert thresholds to prevent recurrence.

## References

- [Elastic: Circuit breaker errors in Elasticsearch](https://www.elastic.co/docs/troubleshoot/elasticsearch/circuit-breaker-errors)
- [Elastic: Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [Elastic: Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Elastic: Task queue backlog](https://www.elastic.co/docs/troubleshoot/elasticsearch/task-queue-backlog)
- [Elastic: Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings)
- [Elastic: Indexing pressure settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-pressure-settings)
- [Elastic API: Get node statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats)
- [Elastic API: Get thread pool statistics](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-thread-pool)
