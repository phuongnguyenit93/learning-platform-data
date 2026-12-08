# Choosing Batch Size by Document Count and Byte Size

## 1. Why Can't We Just Count Documents?

When ingesting data into Elasticsearch, the **Bulk API** lets you send multiple operations in a single HTTP request. Grouping operations reduces connection setup, HTTP headers, authentication, and request coordination overhead. However, a batch of 1,000 small documents might be only a few hundred KB, whereas 1,000 documents with long descriptions, nested objects, or vectors can take tens or hundreds of MB.

Therefore, batch size must be bounded along **two dimensions simultaneously**:

- **Operation/document count:** prevents a single request from containing too many items, which drags out processing, response handling, and retries.
- **Payload size in bytes:** prevents a single request from becoming too large, exhausting client/server RAM, exceeding HTTP limits, or creating memory and indexing pressure.

In this lesson, "batch size" refers to the amount of data in **a single Bulk request**. It is not synonymous with concurrent writer threads, shard count, or refresh interval. Those parameters interact with one another, but each must be tuned independently.

This lesson belongs to the **Bulk Operations** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. It connects the Bulk API with document indexing, mappings/analyzers, Query DSL, shards, refresh/merge, error handling, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Calculate the actual size of an NDJSON request, including metadata, source, and newlines.
2. Choose thresholds using **max operations** and **max bytes**, flushing whichever threshold is reached first.
3. Benchmark multiple configurations to find the balance among throughput, latency, memory, and error rate.
4. Tune concurrent requests and backpressure when Elasticsearch returns 429.
5. Handle partial failures, selective retries, and timeouts with unknown outcomes.
6. Integrate batching strategies into Java or Spring Data Elasticsearch while retaining per-item visibility.

**Guiding principle:** there is no single optimal batch size for every cluster. Start with conservative limits, measure on representative real data, and increase step-by-step until throughput stops improving or a key metric begins to degrade.

## 2. What Does the Bulk API Accept?

The Bulk API accepts an **NDJSON** (*Newline Delimited JSON*) payload. Each line is a JSON object; action and document lines are paired depending on the operation type. The body is not a JSON array and must end with a newline character.

~~~http
POST /products/_bulk
Content-Type: application/x-ndjson

{"index":{"_id":"p-101"}}
{"title":"Tai nghe Bluetooth","price":1290000}
{"index":{"_id":"p-102"}}
{"title":"Loa Bluetooth mini","price":890000}
{"delete":{"_id":"p-103"}}
~~~

Common actions:

| Action | NDJSON lines | Meaning |
|---|---:|---|
| **index** | 2 | Metadata specifying index/ID/routing, followed by the full document |
| **create** | 2 | Creates a new document; fails if the ID already exists |
| **update** | 2 | Metadata, followed by an object containing doc, script, or appropriate upsert |
| **delete** | 1 | Metadata action line only, with no trailing source line |

**One operation does not necessarily equal one line.** When counting operations, count actions; when measuring payload size, count **all bytes across all lines**.

For example, an update may look like:

~~~ndjson
{"update":{"_index":"products","_id":"p-101"}}
{"doc":{"price":1190000}}
~~~

While a delete has only:

~~~ndjson
{"delete":{"_index":"products","_id":"p-103"}}
~~~

If you only measure document lines and ignore metadata, your payload estimate will be lower than reality. Metadata also grows when index, id, routing, pipeline, version, or concurrency conditions are included.

### 2.1. Bulk Request and Bulk Response

The Bulk API typically returns an overall response containing:

- **took:** processing time on the Elasticsearch side.
- **errors:** whether at least one item failed.
- **items:** per-action results, including status and possible error details.

Example:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "p-101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "p-102",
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

This is an **illustrative response**. The key point is that an HTTP 200 on a Bulk request **does not guarantee every item succeeded**. The client must check `errors` and inspect each element in `items`, then retry only items with transient errors.

### 2.2. Bulk Is Not a Transaction

A single request can hold many actions, but that does not mean all of them commit as a single ACID transaction. Some items may succeed while others fail. Therefore:

- Do not mark an entire batch successful based solely on HTTP 200.
- Do not blindly retry the whole batch when a few items fail.
- Record per-document/per-action outcomes so you can retry or reconcile accurately.
- Design appropriate IDs and versions to handle cases where the client loses connection after the server has processed part or all of the request.

## 3. Measuring Batch Size with Two Limits

### 3.1. Limiting Operation Count

Capping the operation count prevents a request from carrying too many items. Even a request with 100,000 tiny documents can produce a massive response, unpredictable processing duration, and expensive retries.

### 3.2. Limiting Payload Bytes

Payload size must be measured in **UTF-8 bytes of the serialized NDJSON**, not visible character count or the `_source` field size alone.

Conceptual formula:

~~~text
payload_bytes =
  sum of UTF-8 bytes of each action metadata line
  + sum of UTF-8 bytes of source/update lines
  + newline bytes terminating each line
~~~

For `delete` actions, there is no source line. For `index`/`create`/`update`, both the metadata and the corresponding content line must be counted.

Do not measure using Unicode character counts. Vietnamese characters with diacritics and emojis take more UTF-8 bytes than ASCII characters. The most reliable approach is to measure the **serialized NDJSON buffer**.

### 3.3. Which Condition Should Trigger a Batch Flush First?

A batch accumulator typically enforces at least two thresholds:

~~~text
max_operations = 1,000
max_payload_bytes = 8 MiB

Add a new operation when:
  operations + 1 <= max_operations
  AND
  payload_bytes + operation_bytes <= max_payload_bytes

If either limit is reached:
  flush the current batch
  start a new batch
~~~

You can add a **flush interval** so batches are not held too long during low traffic. For example, if neither the operation count nor byte threshold is reached after 1 second, send the current batch to reduce waiting latency.

| Flush condition | Problem it solves |
|---|---|
| Reached max operations | Bounds item count and response size |
| Reached max payload bytes | Bounds memory usage and HTTP request size |
| Reached flush interval | Prevents small batches from waiting too long during low traffic |
| Shutdown/drain | Flushes remaining buffered items before controlled application shutdown |

**Do not wait for both thresholds simultaneously.** If you flush only when a batch reaches both 1,000 documents **and** 8 MiB, one condition might never be met and data could sit in the buffer too long.

### 3.4. Example: Why Capping Document Count Alone Is Dangerous

Consider two datasets:

| Dataset | Document count | Average size per document | Estimated source bytes |
|---|---:|---:|---:|
| A: compact products | 1,000 | 1 KB | about 1 MB |
| B: long content | 1,000 | 80 KB | about 80 MB |

Both batches contain 1,000 documents, yet dataset B—once action metadata and newlines are added—can approach HTTP limits even before accounting for the response and temporary buffers. If documents hold nested arrays, long text, or vectors, the discrepancy can be even larger.

**Conclusion:** a count cap controls item volume; a byte cap controls request size. You need both.

## 4. Choosing Starting Thresholds

Elasticsearch documentation recommends incrementally increasing Bulk request size and measuring where performance stops improving. There is no fixed number that fits every workload, because cost also depends on mappings, analyzers, ingest pipelines, shard count, document size, replicas, disk speed, and concurrency.

A pragmatic starting point for **benchmarking** might be:

| Parameter | Illustrative starting value | Meaning |
|---|---:|---|
| Max operations | 500–1,000 | Limit on actions per request |
| Max payload | 5 MiB | Limit on serialized NDJSON bytes |
| Flush interval | 1 second | Sends partial batches during low traffic |
| Concurrent bulk requests | 1 | Simple baseline before increasing parallelism |
| Retry | Bounded | Retry transient errors only, with backoff |
| Refresh | Default, do not force per batch | Avoids unnecessary refresh/segment churn |

This is a **test configuration**, not a fixed production recommendation. When documents are very small, 1,000 actions may take only a few hundred KB; when documents are large, 100 actions may already hit the byte limit. Pick smaller thresholds first if you do not yet know the size distribution.

### 4.1. Byte-Level Test Steps

You can benchmark steps such as:

- 512 KiB
- 1 MiB
- 2 MiB
- 5 MiB
- 10 MiB
- 15 MiB

Pair these with an operation cap. Increase one step at a time while keeping the corpus, mapping, and concurrency fixed within each comparison run. If throughput saturates at 5 MiB, moving to 10 MiB may only increase latency and memory usage with no added gain.

### 4.2. Do Not Target the Hard Limit

In self-managed Elasticsearch, a common default HTTP request limit is **100 MB** via `http.max_content_length`. Reverse proxies, load balancers, managed services, or Serverless offerings may enforce lower or different limits. Verify the actual configuration in your environment.

Do not design batches close to the 100 MB boundary. Stay within a substantially safer range, such as a few MiB up to 10–15 MiB during initial benchmarking. Even a request well below the hard limit can create heavy pressure if many requests are sent concurrently.

### 4.3. What If a Single Document Exceeds the Byte Cap?

If a single operation alone exceeds `max_payload_bytes`:

1. Do not arbitrarily split a JSON document across multiple NDJSON fragments, as that breaks syntax and action semantics.
2. Identify which field makes the document oversized: descriptions, nested arrays, stack trace logs, base64 blobs, or vectors.
3. Consider storing large blobs in object storage and indexing only controlled metadata/URLs.
4. If the document must remain intact, send it in its own single-operation request **only if** its size is still under service limits and permitted.
5. If it exceeds HTTP limits, redesign the data model or ingest path; raising batch size will not solve this.

## 5. Calculating Bytes Correctly

### 5.1. Measuring an Actual NDJSON File

Bash example creating a small request:

~~~bash
cat > products-batch.ndjson <<'NDJSON'
{"index":{"_index":"products","_id":"p-101"}}
{"title":"Tai nghe Bluetooth chống ồn","price":1290000}
{"index":{"_index":"products","_id":"p-102"}}
{"title":"Loa Bluetooth mini","price":890000}
{"delete":{"_index":"products","_id":"p-103"}}
NDJSON

# Count actual bytes, including the trailing newline
wc -c < products-batch.ndjson

# Send exact NDJSON bytes; do not let curl alter newlines
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_bulk?filter_path=took,errors,items.*.status,items.*.error" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @products-batch.ndjson
~~~

`wc -c` counts bytes, unlike `wc -m` which counts characters according to locale. Use `--data-binary` to preserve NDJSON newlines and exact bytes. A Bulk request must end with a newline.

### 5.2. Size Calculation Example

Suppose a batch consists of:

- 800 `index` actions.
- Average metadata line of 45 bytes.
- Average source line of 2,400 UTF-8 bytes.
- Two newlines per operation.

Estimate:

~~~text
metadata = 800 × 45      = 36,000 bytes
source   = 800 × 2,400   = 1,920,000 bytes
newline  = 800 × 2       = 1,600 bytes

payload  ≈ 1,957,600 bytes
         ≈ 1.87 MiB
~~~

This is an illustrative calculation. In practice, measure bytes directly from the JSON serializer, because escaping, dynamic fields, routing, and optional metadata change exact sizes.

### 5.3. Use p95/p99 Sizes for Planning

Averages can hide very large documents. Measure:

- Mean.
- Median (p50).
- p95 and p99.
- Maximum size.
- Percentage of documents exceeding thresholds such as 64 KiB, 256 KiB, and 1 MiB.

For instance, if the mean is 2 KiB but p99 is 200 KiB, a fixed 1,000-document batch can vary wildly in size. A **byte-based packer** using actual serialized sizes is far safer than multiplying count by mean.

## 6. Batch Accumulation Algorithm by Count and Bytes

### 6.1. Pseudocode

~~~text
buffer = empty
operation_count = 0
payload_bytes = 0

for each operation:
    serialized_lines = serialize_as_ndjson(operation)
    operation_bytes = utf8_byte_length(serialized_lines)

    if operation_bytes > max_payload_bytes:
        handle_oversized_operation(operation)
        continue

    if operation_count == max_operations
       OR payload_bytes + operation_bytes > max_payload_bytes:
        flush(buffer)
        buffer = empty
        operation_count = 0
        payload_bytes = 0

    append serialized_lines to buffer
    operation_count += 1
    payload_bytes += operation_bytes

    if operation_count == max_operations
       OR payload_bytes >= max_payload_bytes:
        flush(buffer)
        buffer = empty
        operation_count = 0
        payload_bytes = 0

on flush timer:
    if buffer is not empty:
        flush(buffer)

on graceful shutdown:
    flush(buffer)
    wait for in-flight requests
~~~

Key points:

- Compute `operation_bytes` after the serializer produces the **exact NDJSON lines**.
- An `update` counts as one operation with two lines; a `delete` is one operation with one line.
- If adding the next operation would exceed the byte cap, flush the current buffer first and start the new batch with that operation.
- If a single operation exceeds the cap, route it to an oversized/quarantine handler or handle it separately per policy.
- The flush timer does not replace count/byte caps; it only bounds wait time.
- Buffers and queues must be bounded; if downstream slows down, do not keep absorbing unbounded data into RAM.

### 6.2. Configuration Model

An illustrative configuration:

~~~yaml
bulk:
  max-operations: 1000
  max-payload-bytes: 5242880   # 5 MiB
  flush-interval: 1s
  max-concurrent-requests: 1
  retry:
    max-attempts: 5
    initial-backoff: 200ms
    max-backoff: 10s
  backpressure:
    queue-capacity: 4
    pause-on-429: true
~~~

The key names above are **illustrative application settings**, not standard Elasticsearch settings. When implementing, use explicit names and units; express bytes as integers rather than relying on ambiguous string parsing.

## 7. Benchmarking to Choose Batch Size

### 7.1. Keep Comparison Conditions Constant

A fair benchmark must hold constant:

- The same dataset and document order.
- The same mapping, analyzer, ingest pipeline, and target index.
- The same primary shard/replica count, routing, and refresh policy.
- The same client, network, TLS settings, and benchmark host.
- The same number of concurrent requests during a comparison sweep.
- The same response-handling and retry logic.

If you change batch size at the same time as thread count, refresh interval, and shard count, you cannot tell which variable drove the change in throughput.

### 7.2. Test Matrix

Example initial matrix:

| Run | Max operations | Max payload | Concurrent requests |
|---|---:|---:|---:|
| A | 250 | 1 MiB | 1 |
| B | 500 | 2 MiB | 1 |
| C | 1,000 | 5 MiB | 1 |
| D | 2,000 | 10 MiB | 1 |
| E | 4,000 | 15 MiB | 1 |

These are **test points**, not forced exact batches. The byte cap may trigger a flush before the operation limit is reached. If documents are large, lower the count or byte cap. If documents are tiny, you may need a higher operation cap to reach the target payload size.

Run a warm-up pass, then measure each configuration multiple times. Record medians and percentiles rather than cherry-picking a single fastest run.

### 7.3. Metrics to Collect

| Metric | Unit | Used to decide |
|---|---|---|
| Indexing throughput | documents/s and MiB/s | Actual processing rate |
| Bulk request latency | p50/p95/p99 ms | Whether larger batches slow requests down |
| Client end-to-end latency | ms | Includes serialization, queueing, network, retries, and response handling |
| `took` | ms | Server-reported bulk request duration |
| Error rate | % | Mapping errors, conflicts, 429s, timeouts |
| Retry count | count | Degree of cluster overload or network instability |
| Client memory | MiB/GB | Buffers and in-flight requests |
| JVM heap/GC | %, pause time | Server memory pressure |
| Indexing pressure | bytes/rejections | Node-level indexing pressure |
| Write thread-pool queue/rejections | count | Request intake capacity |
| Disk I/O and merge time | bytes/s, ms | Segment and merge overhead |
| Search p95/p99 | ms | Whether ingestion degrades read serving quality |

Measure both **documents/s** and **MiB/s**. Relying solely on documents/s makes small-document batches look faster even when less total data is processed.

### 7.4. Finding the Saturation Point

~~~mermaid
flowchart TD
    A["Pick small batch count + byte cap"] --> B["Run benchmark at fixed concurrency"]
    B --> C["Measure throughput, latency, errors, memory"]
    C --> D{"Does throughput still rise noticeably?"}
    D -->|Yes| E{"Are p95, memory, 429 still healthy?"}
    E -->|Yes| F["Increase batch size one step"]
    F --> B
    E -->|No| G["Reduce batch size or concurrency"]
    G --> H["Select stable config before bottleneck"]
    D -->|No| H
~~~

If throughput rises from 1 MiB to 5 MiB but barely changes from 5 MiB to 10 MiB while p95 doubles, 5 MiB is likely the better choice. Favor a stable configuration with headroom for peak load.

### 7.5. Write Benchmarks Must Not Ignore Search Workloads

Elasticsearch often serves search queries alongside indexing. Large batches can raise CPU, I/O, merge activity, and heap usage, slowing down user queries. After finding the best write configuration in an idle environment, re-run the test with a **representative search workload** and verify p95/p99 for both paths.

## 8. Batch Size, Concurrency, and Memory Are Three Distinct Knobs

Batch size controls how much data goes into a single request. Concurrency controls how many requests are in-flight simultaneously. Multiplying them determines the amount of data actively pending processing.

Example:

~~~text
max_payload_per_request = 5 MiB
concurrent_requests     = 4

minimum in-flight payload is approximately:
4 × 5 MiB = 20 MiB
~~~

Actual memory usage is higher because the client may also hold source buffers, serialized objects, responses, retry queues, and runtime overhead. On the Elasticsearch side, memory is needed to parse requests, populate indexing buffers, queue tasks, and process shards.

| Symptom | First adjustment to try |
|---|---|
| Tiny requests, high HTTP overhead, cluster has spare capacity | Increase batch bytes/count incrementally |
| Moderate batches but 429s rise with high concurrency | Reduce concurrency or add backpressure |
| Client heap grows due to holding many buffers | Reduce in-flight batches and bound queues |
| Server indexing pressure/rejections increase | Slow send rate; check shards/nodes and workload |
| Bulk p95 rises without throughput gains | Reduce batch size or concurrency |
| Search p95 rises during ingest | Throttle ingest rate; inspect refresh/merge and resource contention |
| One shard runs noticeably hotter than others | Inspect routing, document distribution, and write skew |

**Do not increase batch size and concurrency at the same time.** Change one variable at a time; otherwise it is difficult to tell what caused higher latency or errors.

## 9. Backpressure and Handling 429

When Elasticsearch cannot keep up, the Bulk response may include items with status **429 Too Many Requests**. This is a signal for the client to slow down, not a reason to enlarge batches.

### 9.1. Retrying with Exponential Backoff and Jitter

Illustrative wait schedule:

~~~text
Attempt 1: 200 ms + random jitter
Attempt 2: 400 ms + random jitter
Attempt 3: 800 ms + random jitter
Attempt 4: 1.6 s + random jitter
...
Cap max attempts and max backoff
~~~

Jitter prevents multiple workers from retrying at the exact same instant. When 429s persist, reduce concurrency or pause accepting new batches rather than simply retrying faster.

### 9.2. Retry Only Items with Transient Errors

| Error | Usually appropriate action |
|---|---|
| 429 rejection | Retry failed items after backoff; reduce rate/concurrency |
| 502/503/504 or transient connection errors | Bounded retry; verify idempotency if server execution status is unknown |
| 400 mapping/parsing error | Do not retry blindly; fix the data or mapping |
| 401/403 | Stop and fix authentication/permissions |
| 404 missing index/alias | Check target and deployment; do not retry continuously |
| 409 version conflict | Apply business concurrency policy; do not retry like 429 |
| 413 payload too large | Split into smaller batches; check proxy and request limits |

The Bulk API can return HTTP 200 while individual items carry different statuses. Your processor should extract a list of **failed items** from the response, classify them by status and error type, and retry only the eligible group.

### 9.3. A Timeout Does Not Mean the Request Was Not Processed

If the client times out or loses the connection before receiving a response, the server may have already processed part or all of the batch. Resending the entire batch can cause side effects:

- `index` with a deterministic ID writes the same identifier again, though it may increment the version and re-index the document.
- `create` may return a conflict if the initial attempt succeeded.
- `delete` may return not found if the initial attempt deleted the document.
- `update` running an increment script (`counter += 1`) can increment twice if retried without guards.
- Documents using auto-generated IDs can be duplicated if the creation request is resent.

Use **stable IDs**, external versioning, or an appropriate idempotency mechanism; persist per-item outcomes and run reconciliation processes. You cannot deduce server state merely from a missing client response.

## 10. Refresh, Merge, and Bulk Batches

The Bulk API groups multiple operations into one request, but **does not automatically make documents immediately searchable**. Search visibility depends on refresh.

- By default, do not force a refresh on every Bulk request; Elasticsearch refreshes periodically under near real-time semantics.
- `refresh=true` creates extra refresh work and segments; overusing it per batch hurts throughput.
- `refresh=wait_for` waits for a refresh to make data visible; it increases wait latency and should not be confused with a flush.
- Writing many small batches with frequent refreshes can produce many small segments and increase merge overhead.
- During initial bulk loads, you can consider adjusting the refresh interval per operational runbooks and restoring the setting afterward; evaluate against environment constraints and SLOs.

A solid bulk strategy separates **client-side batch flushing** from **Elasticsearch-side refreshes**. A 1-second flush interval in `BulkIngester` only sends requests on a timer; it does not mean the index refreshes every second or that every document is immediately searchable.

## 11. Routing, Shards, and Batch Size

A single Bulk request can contain documents belonging to multiple shards. The coordinating node routes each action to its target shard. Consequently, a large batch can fan out into many internal sub-requests and wait on multiple shards.

- **Custom routing** co-locates documents of the same group on the same shard, but an oversized tenant can create a hot shard.
- **Primary shard count** governs how data and load are distributed; adding shards is not a default fix for oversized batches.
- **Replicas** improve read throughput and availability, though they do not split the primary indexing work of a single primary shard.
- **Index aliases/data streams** may direct actions to different concrete target indices depending on configuration; always benchmark on the actual write path.
- **Ingest pipelines** and heavy analyzers raise per-document CPU cost; even small byte-size batches can run slowly if processing cost is high.

If a batch carries many documents sharing the same routing key, they can pile onto one shard. When seeing 429s or high latency, check **shard-level skew** and routing before increasing concurrent requests.

## 12. Lab: Comparing Count Cap and Byte Cap via REST API

This lab uses a test index, synthetic data, and the Bulk API. You need an HTTPS endpoint and an API key with permissions to create indices, perform bulk writes, search, and read relevant stats.

### 12.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_bulk_batch_003"
~~~

Do not place real credentials in lab files or logs. If an index with the same name already exists, verify ownership and choose a different name; do not delete an index with unfamiliar data.

### 12.2. Create an Index with an Explicit Mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "refresh_interval": "5s"
    },
    "mappings": {
      "properties": {
        "title":       { "type": "text" },
        "category":    { "type": "keyword" },
        "description": { "type": "text" },
        "price":       { "type": "long" },
        "sequence":    { "type": "integer" }
      }
    }
  }'
~~~

One primary shard and zero replicas keep the lab simple; do not use this configuration as a production recommendation. `refresh_interval` is an illustrative setting; managed environments may enforce different limits.

### 12.3. Send a Small Batch of Three Documents

~~~bash
cat > batch-small.ndjson <<'NDJSON'
{"index":{"_index":"lab_bulk_batch_003","_id":"p-101"}}
{"title":"Tai nghe Bluetooth chống ồn","category":"audio","description":"Tai nghe khong day","price":1290000}
{"index":{"_index":"lab_bulk_batch_003","_id":"p-102"}}
{"title":"Loa Bluetooth mini","category":"audio","description":"Loa di dong nho gon","price":890000}
{"index":{"_index":"lab_bulk_batch_003","_id":"p-103"}}
{"title":"Den ban thong minh","category":"home","description":"Den doc sach","price":450000}
NDJSON

wc -c < batch-small.ndjson

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_bulk?filter_path=took,errors,items.*.status,items.*.error" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @batch-small.ndjson
~~~

Record the exact byte count and response. If all three `index` actions succeed, the `errors` field must be `false`. This is a small batch to verify connectivity and mapping.

### 12.4. Generate a Larger Batch by Repeating Operations

The following snippet generates an NDJSON file with 500 small documents and stable IDs:

~~~bash
: > batch-500.ndjson

for i in $(seq 1 500); do
  printf '{"index":{"_index":"%s","_id":"bulk-%s"}}\n' "$INDEX" "$i" >> batch-500.ndjson
  printf '{"title":"Product %s Bluetooth","category":"audio","description":"Synthetic document for batch sizing","price":100000,"sequence":%s}\n' "$i" "$i" >> batch-500.ndjson
done

# Measure NDJSON bytes after serialization
wc -c < batch-500.ndjson

# Count index actions
grep -c '"index"' batch-500.ndjson

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/_bulk?filter_path=took,errors,items.*.status,items.*.error" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @batch-500.ndjson
~~~

Because each document spans two lines, `grep -c '"index"'` gives the action count rather than the total line count. This is a quick measurement trick for lab files; in applications, count operations when constructing actions rather than scanning serialized JSON strings.

### 12.5. Verify Document Count and Indexing Statistics

Once bulk ingestion finishes, call refresh once on the lab index so count/search queries see the new data:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_stats/indexing,refresh,merge,docs?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

The count depends on whether the small batch and the 500-document batch had distinct IDs and succeeded. In this lab, the IDs differ, so if the initial three documents and all 500 `index` actions succeeded with no other operations, the expected document count is **503**.

### 12.6. Measure Client-Side Latency

`took` in the Bulk response is the server-reported time for the request. For benchmarking, also measure client-side wall-clock time:

~~~bash
time curl --fail-with-body --silent --show-error \
  -o bulk-response.json \
  -w 'http_status=%{http_code} total_seconds=%{time_total} size_upload=%{size_upload}\n' \
  -X POST "$ES_URL/_bulk" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @batch-500.ndjson
~~~

Inspect the response file to verify `errors` and item statuses. Do not treat HTTP 200 as sufficient. Across repeated benchmark runs, keep IDs and write strategies consistent; if you need to measure fresh creates, use a fresh set of IDs or reset the lab index cleanly.

### 12.7. Test Increasing Byte Size While Keeping Count Cap Constant

Create another batch with longer synthetic `description` fields for the same document count. Measure `wc -c`, client latency, throughput, and the response. The results illustrate how **the same 500 documents** with a larger payload can drive higher latency and memory usage.

There is no need to generate huge payloads that breach server limits. Just compare small increments and observe the trend; stop if 429s, timeouts, or search latency rise noticeably.

### 12.8. Clean Up the Lab Index

Run this only when you are certain you created the index and no longer need it:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This deletes the entire index. Never run this against business or shared indices.

## 13. Integrating with Java and Spring Data Elasticsearch

### 13.1. Client Parameters to Configure

A Java-layer bulk ingester typically needs the following configuration groups:

| Parameter | Meaning |
|---|---|
| Max operations | Maximum number of actions before flushing |
| Max size | Maximum NDJSON size per request |
| Flush interval | Maximum time to hold an incomplete batch |
| Max concurrent requests | Maximum number of in-flight Bulk requests |
| Max retries/backoff | Retry policy for transient errors |
| Listener/callback | Receives responses and classifies each item |
| Queue capacity | Input buffer limit when Elasticsearch slows down |

The Elasticsearch Java API Client provides the **`BulkIngester`** helper in supported versions. It can batch actions by operation count, byte size, flush interval, and concurrent requests; verify exact APIs against your client version. In Spring Data Elasticsearch, you can use bulk operations via its abstractions, though you still need to manage batch bytes, item-level results, and retries according to application policy.

### 13.2. Example Configuration

~~~yaml
elasticsearch:
  bulk:
    max-operations: 1000
    max-payload-bytes: 5242880
    flush-interval: 1s
    max-concurrent-requests: 1
    max-retries: 5
    initial-backoff: 200ms
    max-backoff: 10s
    queue-capacity: 4
~~~

These are **application-side settings**, not cluster settings. After benchmarking, tune them to match actual payloads, client heap, cluster load, and SLAs. If a client helper only enforces operation/size bounds, do not assume it also handles backpressure or business-specific retries; inspect callbacks and implement the missing logic.

### 13.3. Response-Handling Pseudocode

~~~java
void handleBulkResponse(BulkResponse response) {
    for (BulkItem item : response.items()) {
        if (item.isSuccess()) {
            recordSuccess(item.id());
            continue;
        }

        int status = item.status();

        if (status == 429 || status == 503) {
            retryQueue.offer(
                item.originalOperation(),
                exponentialBackoffWithJitter()
            );
        } else if (status == 400) {
            deadLetterQueue.offer(
                item.originalOperation(),
                item.error()
            );
        } else if (status == 409) {
            resolveVersionConflict(item);
        } else {
            recordPermanentOrUnknownFailure(item);
        }
    }
}
~~~

This is **pseudocode**, not Java code guaranteed to compile verbatim. Exact response and callback structures vary across client versions; retain the original operation or enough information to retry failed items without resending the whole batch.

### 13.4. Idempotency and Versioning

When writing data from events or CDC:

- Use a stable document ID derived from the business key.
- If the source provides a monotonically increasing version, consider external versioning or check versions in the projector.
- Avoid non-idempotent update scripts if timeout retries can occur.
- Do not use auto-generated IDs for replayable data without a deduplication key.
- Record item-level outcomes, checkpoint after processing per delivery semantics, and run periodic reconciliation.

## 14. Diagnosing Issues When Batches Are Too Large or Too Small

| Symptom | Possible cause | Resolution |
|---|---|---|
| Many tiny requests, low throughput | High HTTP/serialization overhead | Increase count/byte caps step-by-step |
| An unusually slow batch | Large payload, many shards, or heavy ingest pipeline | Measure bytes, shard distribution, pipeline, and item latency |
| HTTP 413 or request-too-large error | Exceeded server/proxy limit | Use smaller batches and verify actual limits |
| HTTP 429 or 429 item errors | Cluster cannot keep up | Lower concurrency, apply backoff and backpressure |
| Client heap grows rapidly | Too many large batches buffered or in-flight | Reduce byte cap, concurrency, and queue capacity |
| JVM GC pauses increase | Client or server memory pressure | Inspect heap, object serialization, and indexing pressure |
| `errors=true` despite HTTP 200 | Partial item failures | Inspect each item and retry selectively |
| Timeout, unknown whether server committed | Response lost after partial or full execution | Use stable IDs, idempotency, and reconciliation |
| Search slows down during bulk | CPU/I/O/merge contention or overly frequent refreshes | Throttle ingest rate; inspect refresh and merge metrics |
| High rejections on a single shard | Routing skew or hot shard | Inspect routing keys, distribution, and write load |
| Larger batches stop increasing docs/s | Hit another bottleneck | Keep batches smaller; optimize pipeline, disk, shards, or concurrency |
| Oversized Bulk response | Many error items/metadata held in RAM | Shrink batches, filter responses if appropriate, or stream processing |

### 14.1. Useful Observability APIs

Depending on permissions and deployment, inspect:

~~~http
GET /_nodes/stats/indexing_pressure,thread_pool,fs,indices
GET /_cat/thread_pool/write?v=true
GET /{index}/_stats/indexing,refresh,merge,docs
GET /_cat/shards/{index}?v=true
~~~

- **Indexing pressure** helps identify memory pressure tied to indexing.
- **Write thread-pool queue/rejections** reveal when nodes cannot keep up.
- **Merge stats** expose the cost of segment merging.
- **Shard stats** help detect uneven storage or load distribution.

Metric names and availability can differ across versions and managed services. Do not rely on the CAT API as a stable programmatic parsing interface; prefer JSON stats APIs for automated monitoring.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A 1,000-document batch is always good | Depends on bytes/document, mapping, shards, and pipelines |
| Limiting bytes alone is enough | Excessive item counts still inflate responses, retries, and processing time |
| Limiting count alone is enough | Large documents can push payloads past limits |
| 100 MB is the recommended batch size | That is a common default HTTP limit, not a performance target |
| Bulk HTTP 200 means every item succeeded | Always inspect `errors` and each element in `items` |
| Retrying the entire batch is safe | Can cause duplicates or repeated side effects |
| Increasing concurrency always raises throughput | Can trigger 429s, memory pressure, and queue growth |
| Flush interval equals refresh interval | One sends client requests; the other makes data searchable |
| Larger batches reduce merges | Refresh policy, segments, and workload drive merges; batch size is only one factor |
| Both count and byte caps must be met before flushing | Reaching **either** threshold triggers a flush |
| Counting characters suffices for payload size | Must measure UTF-8 bytes of serialized NDJSON |
| A batch is a transaction | Items can succeed or fail independently |

## 16. Pre-Production Batch Sizing Checklist

- [ ] Measured document size distribution in UTF-8 bytes, including mean, p95, p99, and max.
- [ ] Enforced both **max operations** and **max payload bytes**.
- [ ] Measured bytes after serialization, including metadata, source/update lines, and newlines.
- [ ] Configured a flush interval and graceful buffer drain on shutdown.
- [ ] Checked HTTP size limits across Elasticsearch, proxies, and managed services.
- [ ] Left headroom below hard limits to accommodate size variance.
- [ ] Benchmarked multiple byte/count configurations on the same corpus and mapping.
- [ ] Measured docs/s, MiB/s, p95/p99 latency, errors, memory, indexing pressure, queues, and merges.
- [ ] Tuned concurrency independently from batch size.
- [ ] Implemented bounded queues and backpressure when Elasticsearch slows down.
- [ ] Checked `errors` and every item in the Bulk response.
- [ ] Implemented selective retries on transient errors with exponential backoff + jitter.
- [ ] Used stable IDs/versioning to handle timeouts and retries safely.
- [ ] Avoided forcing refreshes after every batch unless required by SLA.
- [ ] Measured search latency while ingesting concurrently with user traffic.
- [ ] Added logging/metrics by batch ID and item ID without logging secrets or sensitive data.
- [ ] Tested 429, 413, mapping errors, timeouts, and shutdown scenarios.

## 17. Self-Check Exercises

1. Why can two batches of 1,000 documents each differ drastically in byte size?
2. A Bulk request contains 700 `index`, 200 `update`, and 100 `delete` actions. How many operations are there, and what is the minimum number of NDJSON lines if each valid action uses its standard line count?
3. Why must action metadata and newlines be included when enforcing a byte cap?
4. If `max_operations` is 1,000 but the byte cap is reached after 240 documents, what should the client do?
5. A single document exceeds `max_payload_bytes`. Why can't you split its JSON arbitrarily across two Bulk requests?
6. When should you increase batch size, and when should you lower concurrency?
7. The Bulk response returns HTTP 200 with `errors=true`. Describe how to retry only 429 items while routing 400 items to a dead-letter queue.
8. What does a client timeout after sending a request tell you about document state on the server? Why do stable IDs matter?
9. Distinguish between `flushInterval` in client `BulkIngester` and `index.refresh_interval` in Elasticsearch.
10. Design a benchmark with at least five batch configurations, recording throughput, p95/p99 latency, memory, 429s, and search latency.
11. Why should you measure both documents/s and MiB/s when document sizes vary?
12. One tenant's routing key accounts for 60% of write volume. Which problem can increasing client-wide concurrency make worse?
13. If throughput does not improve from 5 MiB to 10 MiB while latency rises sharply, which configuration would you choose and why?
14. State the distinct retry policies for 429, 400, 409, and 413.
15. Propose a count cap, byte cap, flush interval, and concurrency for a small-document workload, and explain how you would validate the choices via benchmarking.

## 18. Official References

- [Elasticsearch — Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): NDJSON format, action metadata, responses, and partial failures.
- [Elasticsearch — Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): incrementally increasing bulk size, indexing throughput, and influencing factors.
- [Elasticsearch — Indexing pressure](https://www.elastic.co/docs/reference/elasticsearch/index-settings/pressure): resource pressure mechanisms during indexing.
- [Elasticsearch — Nodes stats API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-nodes-stats): node metrics, indexing, thread pools, filesystem, and indices.
- [Elasticsearch — CAT thread pool API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cat-thread-pool): observing queues and rejections in the terminal.
- [Elasticsearch Java API Client — Bulk helpers](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/bulk): `BulkIngester`, buffering, flushing, and callbacks in Java.
- [Elasticsearch — Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): distinguishing refresh behaviors on writes.

**Key takeaway:** a good batch is simultaneously bounded by **operation count** and **actual NDJSON bytes**. Flush when either threshold is hit or the wait timer expires; then benchmark alongside concurrency and real read workloads. High throughput is only valuable when latency, memory usage, error rates, and recovery capability remain within operational targets.
