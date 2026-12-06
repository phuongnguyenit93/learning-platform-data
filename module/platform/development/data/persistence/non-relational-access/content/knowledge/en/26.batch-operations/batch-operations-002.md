# Choosing Batch Size by Record Count, Byte Size, and Service Limits

## Learning Objectives

After this lesson, you can:

- Distinguish **batch size by operation count**, **serialized payload size in bytes**, **per-service/SDK limits**, and **concurrent in-flight requests**.
- Build a batcher that only emits batches satisfying `maxOperations`, `maxRequestBytes`, `maxItemBytes`, batch wait deadline, and memory budget.
- Distinguish **hard limits**, **configurable warning thresholds**, and **benchmark-derived operational targets**; never confuse API maximums with everyday target sizes.
- Compare batching and specific risks across MongoDB, Redis pipelining, Cassandra CQL `BATCH`, Neo4j `UNWIND`, DynamoDB `BatchWriteItem`/`BatchGetItem`, and Elasticsearch/OpenSearch Bulk API.
- Write Java 17 and AWS SDK for Java 2.x code to build batches, measure UTF-8 bytes, send requests, handle partial success, and retry **the exact subset**.
- Calculate latency, throughput, memory pressure, retry amplification, cost, and partition/shard distribution.
- Design bounded queues, concurrency caps, backpressure, adaptive batch sizing, idempotency, checkpoints, and DLQs for failure-prone workloads.
- Test boundary conditions, Unicode, oversized single items, network timeouts, 429s, missing responses, and unknown write outcomes.

## 1. A 1,000-Record Batch May Be Too Small, or Too Large

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses NoSQL models such as MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), while requiring an understanding of indexes, consistency, transactions, scalability, and error handling. The **Batch Operations** chapter addresses a core question: **how many operations is the right amount to send in a single SDK call?**

Consider three workloads:

~~~text
Workload A: 1,000 small key-values, 120 bytes per value.
Workload B: 1,000 JSON documents, 64 KiB per document.
Workload C: 10 JSON documents, approximately 1.5 MiB per document.
~~~

Similar record counts do not equate to similar byte sizes, memory usage, processing times, shard/partition counts, or read/write capacities.

| Workload | Record count | Estimated data payload (excluding protocol) | Risk |
| --- | ---: | ---: | --- |
| A | 1,000 | About 117 KiB | Too many round trips if too small |
| B | 1,000 | About 62.5 MiB | Large bulk/HTTP payload, RAM, timeouts |
| C | 10 | About 15 MiB | Few records yet still a large request |

Example computed using `1 KiB = 1,024 bytes`, `1 MiB = 1,048,576 bytes`; these are **illustrative data-only sizes**, not actual wire sizes. You must also account for action metadata, JSON/BSON encoding, headers, escaping, base64, compression, object allocations, and responses.

If you only configure `maxRecords=1000`, workload B may send a huge request; if you only configure `maxBytes=5MiB`, DynamoDB `BatchWriteItem` can still reject the call for **exceeding operation count**. Therefore a batch must satisfy **multiple conditions simultaneously**.

### 1.1. Short Answer

A valid and practical batch must satisfy:

1. **Does not exceed the API's operation/key count limit.**
2. **Does not exceed the request byte limit** as measured by the provider, including overhead.
3. **Contains no single item exceeding the per-item/document limit.**
4. **Does not exceed the Java process's memory/concurrency limits.**
5. **Does not push latency, throughput, or throttling past SLOs.**
6. **Does not violate business ordering, transactions, partitions, or idempotency.**

A batch can be **API-valid** yet **too large for performance**. A smaller batch can be **faster overall** by reducing contention, GC, retry cost, and tail latency.

### 1.2. Decision Flowchart

~~~mermaid
flowchart TB
    A[Receive next operation] --> B{Item valid and within maxItemBytes?}
    B -->|No| Q[Quarantine / reject item, do not block indefinitely]
    B -->|Yes| C[Measure serialized bytes]
    C --> D{Adding item exceeds count or bytes?}
    D -->|Yes| E[Flush current batch, then start new batch]
    D -->|No| F[Add item]
    E --> F
    F --> G{Reached count/bytes or maxWait?}
    G -->|Yes| H[Flush through bounded in-flight queue]
    G -->|No| I[Wait for next item]
    H --> J[Check per-operation outcomes and checkpoint]
~~~

Before running the batcher, **backpressure** must exist so it does not emit hundreds of batches concurrently when downstream cannot keep up.

## 2. Measurement Language: Records, Bytes, Requests, Transactions

### 2.1. A "Record" Is Not Necessarily One Server Operation

| Workload | Reasonable counting unit |
| --- | --- |
| MongoDB `insertMany` | One document insert |
| MongoDB `bulkWrite` | One `WriteModel`, possibly `UpdateOneModel`... |
| Redis pipeline | One command + expected reply |
| Cassandra `BatchStatement` | One CQL mutation statement in the batch |
| Neo4j `UNWIND $rows` | One input row; one query may create multiple mutations |
| DynamoDB `BatchWriteItem` | One `PutRequest` or `DeleteRequest` |
| DynamoDB `BatchGetItem` | One primary-key lookup |
| Search Bulk | One `index/create/update/delete` action; not one NDJSON line |

**Count operations according to API semantics**, not by counting `\n` in NDJSON or nested Java objects.

### 2.2. Size Types That Must Be Distinguished

| Size type | Example | Used for |
| --- | --- | --- |
| Logical source | Character count in original JSON | Rough estimate, **insufficient** for limit checks |
| Encoded item | BSON/document/AttributeValue/JSON of one item | Checking `maxItemBytes` |
| Encoded request | Action metadata + item + separator/protocol | Checking `maxRequestBytes` |
| Network wire | Encoded body + protocol framing + compression | Measuring actual bandwidth |
| Server decoded size | After decompression/parsing/index overhead | May face separate server limits |
| Memory footprint | DTO + serializer buffers + request + response | Checking heap/buffers and in-flight usage |

There is no single byte calculation shared across all SDKs. For instance, a stored DynamoDB item and a **DynamoDB JSON** request have different sizes; MongoDB sends BSON; Search Bulk uses NDJSON; Redis uses RESP.

### 2.3. Java `String.length()` Does Not Measure UTF-8 Bytes

~~~java
import java.nio.charset.StandardCharsets;

String value = "Bơm nhiệt độ";
int javaCodeUnits = value.length();
int wireBytes = value.getBytes(StandardCharsets.UTF_8).length;
~~~

The two numbers can differ. For emojis, Vietnamese characters, and multi-byte Unicode, **the count of UTF-16 code units** does not equal the count of UTF-8 bytes; for BSON or protocols with additional metadata, `getBytes(UTF_8)` of a single field is still not enough to deduce the full request size.

### 2.4. Hard Limits, Config Thresholds, and Benchmark Recommendations

Three categories of values:

- **Hard service limit:** the API will reject requests exceeding the threshold; for example, `BatchWriteItem` caps the number of `PutRequest`/`DeleteRequest` items.
- **Configurable warning/failure threshold:** behavior depends on server configuration; for example, Cassandra warns on multi-partition batches exceeding a configured threshold.
- **Operational tuning target:** size chosen by **the application team's benchmarks** to meet throughput/latency/error budgets. Can be dozens of times lower than the hard limit.

A self-chosen `maxBatch=500` config **is not a provider quota**. Conversely, `maxWriteBatchSize=100000` published by MongoDB **is not advice to always send 100,000 writes**.

## 3. Decision Formulas and Concurrent Constraints

### 3.1. Maximum Item Count Is Only a Necessary Condition

Suppose an encoded operation `i` has size `b_i` bytes, and request framing has size `H`.

For a batch of `n` operations:

\[
B_{\text{request}} = H + \sum_{i=1}^{n} b_i
\]

Conditions to send:

\[
n \leq N_{\max}, \quad
B_{\text{request}} \leq B_{\max}, \quad
b_i \leq b_{\max} \ \forall i
\]

Additionally, there is an **in-flight budget**:

\[
K \times M_{\text{perBatch}} + M_{\text{queues}} + M_{\text{runtime}}
\leq M_{\text{safeBudget}}
\]

Here `K` is the number of batches sent concurrently, and `M_perBatch` is usually **larger** than `B_request`, because Java holds buffers/objects and retains responses.

### 3.2. Do Not Use a Standalone "Max Records" Constant

If items have roughly size `\(\bar b\)`, estimate:

\[
N_{\text{safe}} \leq
\min\left(
N_{\max},
\left\lfloor\frac{B_{\max}-H}{\bar b}\right\rfloor
\right)
\]

**However,** this is a rough estimate and does not replace real byte measurement when data is skewed. An outlier can be hundreds of times larger than p50.

Example:

~~~text
maxRecords = 500
maxRequestBytes = 5 MiB
overhead reserve = 64 KiB
estimated average operation = 40 KiB

Estimate:
  floor((5 MiB - 64 KiB) / 40 KiB) = 126 operations

Decision:
  min(500, 126) = 126
~~~

126 is only accurate if `40 KiB` is the expected wire byte size. A production batcher must **measure each operation** before adding it to the batch, or use a verified conservative estimator.

### 3.3. Add a Batch Collection Deadline

If the source emits only 1 event/second and `maxRecords=500`, waiting for 500 events could make the first event **wait around 500 seconds**. That violates a 10-second ingestion SLO.

Therefore, flush when **any** of these conditions occur:

~~~text
count >= maxRecords
OR encodedBytes >= maxRequestBytes (with headroom)
OR elapsedSinceFirstItem >= maxWait
OR source boundary / shutdown / checkpoint barrier
~~~

A `maxWait=500 ms` is only an example and must be measured from **when the first item is added to the batch**; using an improperly reset timer can hold a batch too long.

### 3.4. Basic Throughput and Latency Formula

Let:

- `N`: number of operations in a batch.
- `T(N)`: time to process and receive a response for one batch.
- `K`: number of in-flight batches.

A steady-state pipeline approximation:

\[
\text{throughput} \approx \frac{N \cdot K}{T(N)}
\]

However, `T(N)` grows with batch size, contention, index/partition load, and retries; `K` cannot grow indefinitely. For a slow producer, the time spent **waiting to fill a batch** also increases end-to-end latency.

### 3.5. Head-of-Line Blocking

A batch contains 199 small records and one 3 MiB record. The large record can:

- Make serialization/the request take longer.
- Fail validation and require splitting/retrying.
- Prolong ACK latency for the 199 good records.
- Consume response buffers when sent concurrently with other batches.

Set **`maxItemBytes`** and a separate oversize policy rather than letting one problematic record stall the entire stream.

## 4. Limits Must Match the Exact API Type

### 4.1. Comparison Matrix

| Platform / API | Limits/properties to remember | Do not infer as |
| --- | --- | --- |
| **DynamoDB `BatchWriteItem`** | Max **25 puts/deletes**, max **16 MB** body, max **400 KB per stored item**; updates not supported | 25 items is optimal for every workload; an atomic batch |
| **DynamoDB `BatchGetItem`** | Max **100 keys**, max **16 MB** response; has `UnprocessedKeys` | Always receiving 100 items in one response |
| **MongoDB bulk writes** | Server/driver has `maxWriteBatchSize`, default **100,000** in referenced docs; driver may auto-split | Should pack 100,000 writes as one operational unit or transaction |
| **MongoDB BSON document** | Max **16 MiB** per document | Entire bulk request is limited to 16 MiB |
| **Redis pipelining** | No fixed universal count quota; server buffers replies; docs use **10,000 commands** as a batching example | 10,000 is a hard limit or pipeline is atomic |
| **Cassandra `BATCH`** | Not for optimizing multi-partition bulk throughput; configurable multi-partition warn/fail thresholds | `BATCH` equals an SQL transaction or bigger batch is always faster |
| **Neo4j `UNWIND`** | Batches rows via parameter and transaction, sized by memory/locks/query cost | Fixed 1,000-row quota for all Cypher |
| **Elasticsearch Bulk** | NDJSON, HTTP request max configurable; Elasticsearch defaults `http.max_content_length=100mb` in docs | Should send 100 MB bulk requests |

Official sources: [DynamoDB BatchWriteItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html), [BatchGetItem](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html), [MongoDB limits](https://www.mongodb.com/docs/manual/reference/limits/), [MongoDB BSON](https://www.mongodb.com/docs/manual/core/document/), [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Cassandra config](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html), [Elasticsearch networking settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings).

**Limits depend on version, deployment, proxy/gateway, and configuration.** The table is a starting point for verification, not a substitute for the active production contract.

### 4.2. SDK Limits May Be Lower Than or Different from Server Limits

An SDK may:

- Automatically split 250,000 MongoDB operations into multiple server batches.
- Limit operation/byte counts in a `BulkIngester` helper.
- Perform automatic retries causing one app call to make multiple network attempts.
- Have its own connection pool and pending request queue.
- Serialize payloads to JSON/RESP/BSON differently from how the app measures them.

A **client-side max count** is a guardrail; a **server hard limit** is a separate layer. Do not collapse all limits into a single `batch.size=1000` setting.

### 4.3. Per-Item Limits Do Not Disappear When Splitting Batches

For example, a MongoDB document exceeds the BSON limit; splitting 1,000 documents into 10 batches **cannot fix** an oversized document. Similarly, a DynamoDB item exceeding the item-size limit will still be rejected when sent alone.

You need this path:

~~~text
one item > provider item limit
  -> reject / quarantine with reason
  -> fix schema, object storage reference, or data model
  -> do not retry indefinitely in smaller batches
~~~

### 4.4. Compression Does Not Escape Every Limit

A 120 MiB HTTP payload can compress down to 10 MiB, yet the server may check `max_content_length` **after decompression**. MongoDB/DynamoDB also have size rules that do not necessarily match compressed `Content-Length`.

Determine whether the limit applies to **uncompressed request body, serialized item, decoded document**, or a separate buffer; never substitute `gzipBytes` for an arbitrary limit.

## 5. Sizing Strategy: Few Items, Many Bytes, and Skewed Data

### 5.1. Choosing `maxCount` from API and Use Case

Example:

~~~text
DynamoDB BatchWriteItem:
  hardMaxOperations = 25
  operationalTarget = 20
~~~

A target of 20 leaves margin and aids monitoring; it is **not** an AWS recommendation. If each item is only a few hundred bytes and throughput is steady, you can benchmark a target near the hard limit; if items are large or WCU/hot-key pressure is high, you can lower it.

### 5.2. Choosing `maxBytes` from the Actual Body

Search Bulk example:

~~~text
maxRequestBytes = 5 MiB
maxOperations = 500
maxSingleOperationBytes = 1 MiB
maxWait = 1 second
~~~

These are **starting settings for benchmarking**, not official Elasticsearch/OpenSearch limits. Elastic's indexing optimization docs recommend benchmarking by gradually increasing document count and avoiding huge requests that cause memory pressure; even when HTTP allows 100 MB, real-world requests should usually be **significantly smaller**, depending on data and cluster.

### 5.3. Overhead Is Not Constant

Bulk NDJSON example:

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"tenantId":"shop-a","name":"Bơm công nghiệp"}
~~~

An `index` action has:

1. An action metadata line.
2. A source JSON line.
3. Two mandatory newlines.
4. Possibly routing/version/conditional metadata.

A `delete` has only the metadata line. Thus **average bytes/operation varies with the action mix**, not just document size.

### 5.4. P50 Cannot Protect P99

Suppose:

~~~text
p50 item = 2 KiB
p95 item = 32 KiB
p99 item = 350 KiB
max item = 1.2 MiB
~~~

If you pick `maxCount = 5MiB / 2KiB`, you get roughly 2,560 items; yet a batch containing several outliers will exceed max request bytes.

The right approach:

- Use percentiles to **estimate/set initial batch parameters**.
- Use actual serialized bytes for **strict checks as each operation is added**.
- Enforce `maxItemBytes` and an oversize error path.
- Monitor `batchPayloadBytes` and `batchOperations` to tune.

### 5.5. Optimal Size Also Depends on Retry Cost

A large batch:

- Reduces round trips.
- Increases bytes/ACK latency.
- Increases in-flight memory.
- Widens the scope needing reconciliation when whole-request outcome is unknown.
- Can create a **large retry subset** when the provider is overloaded.

A small batch:

- Increases per-request overhead.
- Isolates failures easily and caps latency.
- Can reduce throughput if network RTT dominates.

Find the **balance point** via benchmarks and measuring p95/p99, rather than defaulting to the largest possible size.

## 6. Methodical Benchmarking, Not Measuring a Single Value

### 6.1. The Dataset Must Be Representative

Build a workload with:

- Item size distribution (p50/p95/p99/outliers).
- Production-like mix of inserts/updates/deletes/lookups.
- Key distribution across partitions/shards, including **hot keys**.
- Realistic JSON fields, nested arrays, embeddings, and Unicode.
- Realistic rates of mapping errors, duplicates, delete-missing, and concurrency.
- Steady source rate, burst rate, and idle periods.

Testing only 1,000 uniform 1 KB items on one hot key cannot extrapolate to 10 million distributed 20 KB documents or graph traversals.

### 6.2. Run a Matrix by Count and Bytes

Example across two axes:

| `maxOperations` | `maxRequestBytes` | In-flight |
| ---: | ---: | ---: |
| 50 | 1 MiB | 1 |
| 100 | 2 MiB | 1 |
| 200 | 4 MiB | 2 |
| 400 | 8 MiB | 2 |
| 800 | 8 MiB | 4 |

These rows are **test cases**, chosen only when they do not exceed **the specific API's hard limits**. Never use `maxOperations=800` for DynamoDB `BatchWriteItem`, which has a hard limit of 25 operations.

### 6.3. Which Metrics to Measure?

| Metric | Meaning |
| --- | --- |
| `ops_per_second` | True successful throughput, not merely submitted |
| `bytes_per_second` | Payload/broker/store bandwidth |
| p50/p95/p99 end-to-end latency | Includes batch wait time and retries |
| p50/p95/p99 request latency | SDK/network call duration alone |
| `batch_size_count/bytes` | Actual per-batch count/byte distribution |
| `flush_reason` | Count/bytes/maxWait/shutdown/checkpoint |
| `inflight_batches` | Concurrency pressure |
| Memory/heap/GC time | Encoding/response memory amplification |
| 429/5xx/timeout rate | Overload and transient errors |
| `partial_failure_ratio` | Per-item failure ratio |
| retries and DLQ | Amount of replayed work and items needing repair |
| source backlog / freshness lag | Pipeline lag |
| cost per million successful operations | Economic efficiency |

Do not divide **submitted** operations by elapsed time and report it as successful throughput if part of the batch returned errors or required retries.

### 6.4. Finding the Plateau and Operational Limit

For search indexing, one test progression:

~~~text
50 ops -> 100 -> 200 -> 400 -> ...
Keep bytes cap and concurrency bounded.
~~~

When throughput gains flatten out while p99 latency/heap/429s rise, **stop increasing batch size**. When two configurations yield similar throughput, prefer the smaller one if it reduces memory, tail latency, and retry risk.

### 6.5. Do Not Benchmark by Overloading Production

Run in an authorized environment with clear quotas/budgets and representative workloads. If a production canary is required, use rate limits/kill switches and measure impact on primary traffic. Do not scan/reindex all source data or delete collections to reset tests without authorization.

## 7. Choosing Batch Parameters by Memory and Concurrency

### 7.1. Computing a Rough Upper Bound

An operational limit calculation:

~~~text
Safe Java memory for in-flight batch buffers = 256 MiB
Max encoded bytes per batch = 8 MiB
Estimated memory multiplier per batch = 3x

Estimated in-flight memory per batch = 24 MiB
Safe concurrent batches by buffer budget = floor(256/24) = 10
~~~

However, 10 is only a **theoretical upper bound**, before subtracting SDK buffers, threads, responses, retry queues, GC, and the rest of the heap. Choose lower and verify with profiling; **a 3x memory multiplier** is a test assumption, not a Java constant.

### 7.2. Memory Is Consumed Beyond the Request Body

~~~text
Queue<DTO> in application
  -> serialized bytes
  -> SDK model objects
  -> HTTP client outbound buffers
  -> provider response (per-item statuses)
  -> retry envelopes
~~~

Holding five copies of an 8 MiB batch can consume several times more heap and direct memory than 8 MiB.

### 7.3. Bounded Queue + Backpressure

~~~mermaid
flowchart LR
    S[Kafka / Outbox / API source] --> I[Bounded intake queue]
    I --> B[Batcher count + byte + maxWait]
    B --> G[Semaphore in-flight slots]
    G --> D[(NoSQL service)]
    D --> O[Per-item outcomes]
    O --> R[Durable retry queue]
    O --> Q[DLQ / quarantine]
    O --> C[Source checkpoint]
~~~

When slots run out or the queue fills, **slow down source intake** or apply flow control instead of spawning unbounded futures. When data is already durable in Kafka/outbox, rely on source retention/replay rather than keeping every payload in RAM.

### 7.4. Adaptive Batch Size: Controlled Changes

A suggested policy:

~~~text
If p95 latency is low, 429≈0, and backlog is high:
  increase maxOperations by a small step (never past hard limit)

If 429/timeout/memory pressure rises:
  reduce in-flight and/or maxBytes, increase backoff

If low traffic:
  flush early via maxWait to meet freshness SLO
~~~

Avoid changing `maxOps`, `maxBytes`, concurrency, and timeout all at once and losing track of cause and effect. Pick a stable controller with min/max/hysteresis, monitor metrics, and roll back quickly; do not enlarge batches just because p50 looks good while p99 degrades.

## 8. MongoDB: `bulkWrite`, Ordered/Unordered, and Driver Splitting

### 8.1. `bulkWrite` Does Not Equal a Whole-Batch Transaction

The MongoDB Java Sync Driver provides:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.UpdateOneModel;
import com.mongodb.client.model.WriteModel;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import java.util.List;

void writeBatch(MongoCollection<Document> collection) {
    List<WriteModel<Document>> commands = List.of(
        new InsertOneModel<>(new Document("_id", "p-01")
                .append("name", "Bơm")),
        new UpdateOneModel<>(
                Filters.eq("_id", "p-02"),
                Updates.set("status", "ACTIVE")));

    collection.bulkWrite(
            commands,
            new BulkWriteOptions().ordered(false));
}
~~~

`bulkWrite` combines multiple write operations; by default it **does not** turn the batch into an ACID transaction. `ordered(true)` (default) may stop processing operations after an error; `ordered(false)` allows continuing other operations, which may be executed/reordered depending on driver/server/sharding capabilities.

If a multi-document transaction is required, you must use a **MongoDB session/transaction** with its own resource/lifecycle limits; do not pick ordered bulk and call it a transaction.

### 8.2. Documentation Publishes the `maxWriteBatchSize` Ceiling, Not a Target

MongoDB documents a default `maxWriteBatchSize` of **100,000**, and the driver can split a large list into server batches. However:

- The 16 MiB limit of **a single BSON document** is a separate constraint.
- The driver/server also have message and encoded protocol limits.
- A `bulkWrite` of 50,000 writes can still cause high heap, locks, retry recovery, and tail latency even when auto-split into sub-batches.
- Ordered/unordered affects error behavior; you must inspect write errors and use proper indexes.

**The application should still size operational batches moderately** by encoded bytes, operation count, and deadline, rather than delegating all backlog management to the driver.

### 8.3. Mind `MongoBulkWriteException`

~~~java
import com.mongodb.MongoBulkWriteException;

try {
    collection.bulkWrite(commands,
            new BulkWriteOptions().ordered(false));
} catch (MongoBulkWriteException ex) {
    ex.getWriteErrors().forEach(error -> {
        int operationIndex = error.getIndex();
        // Map operationIndex back to original WriteModel/eventId.
        // Do not treat the whole batch as failed.
    });
    // Also inspect write concern errors and operations
    // not executed/with unknown outcome per contract.
}
~~~

Do not just check `getWriteErrors().size()` and assume all other operations are durable. `writeConcern`/network failures and retries have their own contracts. If an ordered bulk stops at the first error, subsequent operations may **not have executed**; do not treat them as succeeded.

### 8.4. Batching Under Hot Keys, Shards, and Transaction Duration

If many writes target the same `_id` or a hot shard key, large batches can cause contention. If a batch contains ordered operations for multiple aggregates, `ordered(false)` can break business ordering; use per-key version guards/partitioned workers rather than hoping Java list order is preserved.

### 8.5. Oversize Handling Pattern

A document exceeding the BSON document limit must have its schema fixed, blobs moved to GridFS/object storage, or metadata/references stored appropriately. **Do not** try to fix it merely by lowering the batch count to 1 document.

## 9. Redis: Pipelining Reduces Round Trips Yet Reply Buffers Must Be Bounded

### 9.1. Pipelining Is a Transport Optimization, Not Automatically a Transaction

Redis pipelining sends multiple commands without waiting for each command's reply, then reads results:

~~~text
Without pipeline:
  SET key1 -> wait ACK
  SET key2 -> wait ACK
  SET key3 -> wait ACK

Pipeline:
  SET key1
  SET key2
  SET key3
  <- read replies
~~~

This reduces the impact of network round-trip latency. However, **pipelining is not automatically atomic**: other commands can interleave per server/connection semantics, and one command can succeed while another fails. Inspect every reply.

To give a group of Redis operations `MULTI/EXEC` or Lua script semantics, use the corresponding mechanism; **never treat a pipeline as automatically equivalent to `MULTI`**.

### 9.2. Why Does an Overly Long Pipeline Spike RAM?

Redis has to buffer replies waiting for the client to read them. With hundreds of thousands of `GET`s returning large values, not only commands but also responses can consume substantial memory.

Redis documentation uses **batching around 10,000 commands**, reading replies, and sending the next batch as an example to bound response buffers. This number is an **illustrative guideline**, not a hard limit for every workload; `GET` on 1 MiB values and `SET` on tiny keys are not comparable.

### 9.3. Illustrative Lettuce Async Pipeline

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

void sendCommands(
        StatefulRedisConnection<String, String> connection,
        List<String> keys) throws Exception {

    RedisAsyncCommands<String, String> async = connection.async();
    List<RedisFuture<String>> replies = new ArrayList<>();

    // Only do this on a connection dedicated to this batch.
    connection.setAutoFlushCommands(false);
    try {
        for (String key : keys) {
            replies.add(async.set(key, "ACTIVE"));
        }
        connection.flushCommands();

        // Must check every reply and handle timeouts.
        for (RedisFuture<String> reply : replies) {
            String status = reply.get(2, TimeUnit.SECONDS);
            if (!"OK".equals(status)) {
                throw new IllegalStateException(
                    "Redis command did not return OK");
            }
        }
    } finally {
        // Restore flush mode so the connection does not get stuck.
        connection.setAutoFlushCommands(true);
    }
}
~~~

This example uses the synchronous-style Lettuce 6.x Java API and **assumes `keys` has already been bounded by a batcher** in count/bytes, with a dedicated connection not shared concurrently across threads. `setAutoFlushCommands(false)` affects the connection level; do not toggle it on a connection shared with unrelated requests and cause "lost" flushes.

If a timeout occurs after sending, some `SET`s may have already executed. Using a deterministic `SET` for cache differs from `INCR`/`LPUSH` which can create duplicate effects; retries must consider each command's semantics.

### 9.4. Redis Cluster and Distributed Keys

With Redis Cluster, keys can belong to different hash slots/nodes. The client may route/pipeline per node depending on the API, but:

- Do not assume all commands in a pipeline share a single atomic boundary.
- Multi-key operations like `MGET`, `MSET`, `EVAL`, or `MULTI` have slot/cross-slot constraints depending on the setup.
- Do not abuse hash tags to cram every tenant into one hot slot.
- Measure response bytes and memory separately for large `GET`s.

### 9.5. Bound by Reply Bytes, Not Just Command Count

A pipeline of 500 `GET`s can generate a much larger response than a pipeline of 5,000 `SET`s:

~~~text
500 GET x 128 KiB value ~ 62.5 MiB data replies.
5,000 SET x "OK" reply ~ tiny compared to the above.
~~~

Enforce all three thresholds simultaneously: **maxCommands, maxExpectedReplyBytes, maxInFlight/timeout**. For cache reads, consider `MGET` when key distribution and payload limits suit it; do not shove every key in the system into one request.

## 10. Cassandra: `BATCH` Has Mutation Semantics, Not Default Bulk Throughput

### 10.1. Multi-Partition `BATCH` Can Perform Worse Than Individual Writes

An anti-pattern to avoid doing merely for "fewer network calls":

~~~cql
BEGIN BATCH
  INSERT INTO telemetry_by_device_day
    (tenant_id, device_id, day, ts, value)
    VALUES ('a', 'pump-01', '2026-11-29', 100, 43.0);
  INSERT INTO telemetry_by_device_day
    (tenant_id, device_id, day, ts, value)
    VALUES ('a', 'pump-02', '2026-11-29', 100, 44.0);
  INSERT INTO telemetry_by_device_day
    (tenant_id, device_id, day, ts, value)
    VALUES ('b', 'pump-90', '2026-11-29', 100, 45.0);
APPLY BATCH;
~~~

This is an illustrative CQL schema/values example; the types of `day` and `ts` must match the actual table. The three rows span multiple partition keys, so a logged batch can add extra **batchlog/coordinator work**. Cassandra `BATCH` was not designed as a multi-partition throughput booster like JDBC batching.

### 10.2. Single-Partition and Multi-Partition Differ

| Approach | When appropriate | Risk |
| --- | --- | --- |
| Multiple mutations in same partition | When atomicity within a partition/use case is needed | Wide partitions, payload/locks/tombstones |
| Multi-partition logged batch | When the mutation group needs batchlog protection per semantics | Coordinator/batchlog overhead; not full SQL isolation |
| Multi-partition unlogged batch | Very cautiously; does not provide the same atomicity guarantee | Partial application after failure |
| Counter batch | Only for counter use cases per contract | Counter updates are not idempotent; retries can double-count |
| Multiple async prepared statements | Independent multi-partition workloads | Needs in-flight cap, backpressure, and error handling |

Do not read the word **BATCH** in Cassandra and assume "an all-or-nothing SQL transaction for arbitrary read/write queries." Cassandra CQL `BATCH` supports only mutation statements per rules, has limited isolation, and has ordering/timestamp characteristics different from SQL.

### 10.3. Warning Thresholds Are Not Target Batch Sizes

Per documented Cassandra configuration, `batch_size_warn_threshold` defaults to **5 KiB** and `batch_size_fail_threshold` defaults to **50 KiB** for **multi-partition batches** in the corresponding configuration version. These thresholds may vary by version/deployment; there is also a warning for unlogged batches spanning multiple partitions.

Do not infer:

~~~text
50 KiB is a universal hard quota for every Cassandra batch.
~~~

Check the actual cluster configuration and understand that thresholds depend on batch type. A large multi-partition logged batch can still cause issues even if you raise the fail threshold; raising the threshold only moves the warning/rejection point, **it does not reduce coordinator cost**.

### 10.4. Java Driver 4 — Same-Partition Batch

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

record Reading(
        Instant timestamp,
        double temperatureC) {}

void insertSamePartition(
        CqlSession session, String tenantId, String deviceId,
        LocalDate day, List<Reading> readings) {

    PreparedStatement prepared = session.prepare("""
        INSERT INTO telemetry_by_device_day
        (tenant_id, device_id, day, ts, temperature_c)
        VALUES (?, ?, ?, ?, ?)
        """);

    var batch = BatchStatement.builder(DefaultBatchType.UNLOGGED);
    for (Reading reading : readings) {
        BoundStatement bound = prepared.bind(
            tenantId, deviceId, day,
            reading.timestamp(), reading.temperatureC());
        batch.addStatement(bound);
    }
    session.execute(batch.build());
}
~~~

This example illustrates a pre-bounded batch where **every row must belong to the same partition** under the assumed `(tenant_id, device_id, day)` schema; verify the actual data model and corresponding Java Driver/`LocalDate` codec. Do not treat `UNLOGGED` as the default choice across multiple partitions or for every invariant. For high telemetry volumes, consider multiple prepared asynchronous writes with bounded concurrency.

### 10.5. Timestamp and Ordering Characteristics

Cassandra resolves conflicts by timestamp. If two mutations to the same column share the same timestamp, **the order statements appear in a CQL `BATCH` does not dictate final state order** under a "last line wins" intuition. If a workflow needs version/order guarantees, choose appropriate timestamp/idempotency semantics and key modeling rather than stuffing mutations into a `BATCH`.

### 10.6. Even a Same-Partition Batch Can Be Dangerous If Too Large

Even within one partition, a batch of 100,000 telemetry rows can create large payloads, coordinator/replica pressure, and high p99 latency. Batching is no excuse to build an unbounded **wide partition**; time bucketing, clustering keys, compaction, TTLs, and query patterns remain foundational decisions.

## 11. Neo4j: `UNWIND` and Batched Transactions

### 11.1. `UNWIND` Packs Rows into One Query

Example creating/updating a set of devices:

~~~cypher
UNWIND $rows AS row
MERGE (d:Device {key: row.key})
SET d.status = row.status,
    d.sourceVersion = row.sourceVersion
RETURN count(d) AS processed
~~~

A single query with `UNWIND $rows` avoids one HTTP/Bolt round trip per row, yet:

- Large `$rows` consumes client/server memory and query planner/execution state.
- A large transaction holds locks and transaction state longer.
- `MERGE` needs a unique constraint on the business key to prevent duplicates under concurrent writes.
- Simply `SET`ting `sourceVersion` with an arbitrary value does not automatically guard against stale events.
- A managed transaction callback can be **invoked again** on retryable errors; do not put email/HTTP side effects inside the callback.

### 11.2. Java Driver Managed Write

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;
import java.util.List;
import java.util.Map;

record DeviceWrite(
        String key, String status, long sourceVersion) {}

long upsertDeviceChunk(
        Driver driver, List<DeviceWrite> records) {
    List<Map<String, Object>> rows = records.stream()
        .map(d -> Map.<String, Object>of(
            "key", d.key(),
            "status", d.status(),
            "sourceVersion", d.sourceVersion()))
        .toList();

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        return session.executeWrite(tx ->
            tx.run("""
                UNWIND $rows AS row
                MERGE (d:Device {key: row.key})
                SET d.status = row.status,
                    d.sourceVersion = row.sourceVersion
                RETURN count(d) AS processed
                """, Values.parameters("rows", rows))
              .single().get("processed").asLong());
    }
}
~~~

This example **does not** include a version guard; it only demonstrates passing a list of rows. When concurrent updates hit the same device, a conditional/version-safe flow verified against Neo4j concurrency semantics is required, and do not put the same device's v7 and v8 into multiple unordered in-flight batches.

### 11.3. `CALL { ... } IN TRANSACTIONS`: Committing Per Group

Neo4j can split a large number of input rows into **inner transactions**:

~~~cypher
UNWIND $rows AS row
CALL (row) {
    MERGE (d:Device {key: row.key})
    SET d.status = row.status
} IN TRANSACTIONS OF 500 ROWS
~~~

Important notes:

- In modern Neo4j Cypher, `CALL {...} IN TRANSACTIONS` must run in an **implicit/auto-commit transaction**, such as `Session.run(...)`, **not** inside `session.executeWrite(tx -> ...)`.
- Each inner transaction can commit separately. If a later batch fails, **previously committed batches do not automatically roll back**.
- `500 ROWS` is an **application-chosen batch size**, not a hard limit; the current default in referenced documentation can be 1,000 rows if unspecified.
- When running multiple inner transactions concurrently where supported by the version, ordering and deadlocks must be verified separately.
- Never return an unconsumed cursor and close the session; `.consume()`/result lifecycle must be handled properly.

References: [Neo4j CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/) and [Java Driver implicit transactions](https://neo4j.com/docs/java-manual/current/query-advanced/).

### 11.4. Choosing Between Long Transactions and Partial-Commit Batches

| Design | Benefit | Limitation |
| --- | --- | --- |
| One managed transaction `UNWIND` 200 rows | Short single transaction boundary, clear code | Callback retry may rerun the entire block |
| `CALL ... IN TRANSACTIONS OF 500 ROWS` for large imports | Commits per chunk, reduces long-running transactions | Partial commits, requires checkpoints/repair |
| One managed transaction per row | Easy error isolation | High round trips and overhead |

Do not pick size purely by "row count"; a row creating 1 node differs greatly from a row creating 1,000 relationships or traversing many hops.

## 12. DynamoDB: Two Batch APIs with Different Quotas

### 12.1. `BatchWriteItem`: Count and Request Bytes

Per the AWS DynamoDB API Reference:

- **Maximum 25** `PutRequest`/`DeleteRequest` items per call.
- Maximum **16 MB request**; the DynamoDB JSON representation of an item can be larger than its stored item size.
- **400 KB per stored item**.
- Does not support `UpdateItem` or per-put/delete condition expressions.
- Not atomic across **all 25 operations**, even though each put/delete has individual atomicity.
- Can return `UnprocessedItems`, requiring retry of **only the unprocessed subset**.

A request containing multiple operations targeting **the same primary key in the same table** can be invalid; never throw two consecutive updates for the same item into the same `BatchWriteItem` hoping for deterministic order.

### 12.2. AWS SDK for Java 2.x — Creating a Request

~~~java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.PutRequest;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

void putTwoOrders(DynamoDbClient dynamo) {
    WriteRequest first = WriteRequest.builder()
        .putRequest(PutRequest.builder().item(Map.of(
            "PK", AttributeValue.builder().s("TENANT#shop-a").build(),
            "SK", AttributeValue.builder().s("ORDER#o-101").build(),
            "status", AttributeValue.builder().s("NEW").build()
        )).build()).build();

    WriteRequest second = WriteRequest.builder()
        .putRequest(PutRequest.builder().item(Map.of(
            "PK", AttributeValue.builder().s("TENANT#shop-a").build(),
            "SK", AttributeValue.builder().s("ORDER#o-102").build(),
            "status", AttributeValue.builder().s("NEW").build()
        )).build()).build();

    BatchWriteItemRequest request = BatchWriteItemRequest.builder()
        .requestItems(Map.of("Orders", List.of(first, second)))
        .build();

    BatchWriteItemResponse response =
            dynamo.batchWriteItem(request);

    if (!response.unprocessedItems().isEmpty()) {
        // Durable handoff, bounded backoff, and retry only
        // response.unprocessedItems(), not the entire batch.
    }
}
~~~

This snippet omits retry/queue implementation to deliberately highlight the `UnprocessedItems` mechanism. A successful HTTP response **does not prove every item was processed**. Account for throttling, quotas, and AWS SDK retry policies before wrapping an outer retry loop.

### 12.3. `BatchGetItem` Does Not Guarantee Returning All 100 Keys

A call can request up to **100 primary keys** and return up to **16 MB**; it can return `UnprocessedKeys` due to capacity, response size, or per-partition read limits, and returned items are not guaranteed to match input key order.

An application must:

1. Map items by primary key, not position.
2. Distinguish **item does not exist** from **unprocessed key**.
3. Retry only `UnprocessedKeys` with backoff.
4. Bound overall deadline and page/round counts.
5. Select consistency mode per the actual table/index API.

If a write needs a `ConditionExpression` or a multi-item invariant transaction, `BatchWriteItem` cannot replace `TransactWriteItems`/`UpdateItem`. Each API has its own quotas and semantics.

### 12.4. Why Can 25 Items Still Be Too Many?

For example, 25 items at 300 KB stored size each:

~~~text
25 * 300 KB ~ 7.5 MB item data
+ DynamoDB JSON request overhead
+ WCU for those item writes and index updates
~~~

This may be valid by count, yet consume high capacity and trigger `UnprocessedItems`. If all target the same hot partition key, it can also create a bottleneck. Lowering batch count does not change a business hot key, but it throttles load and limits retry amplification.

### 12.5. Plan Using the Right Serializer

With DynamoDB, `Map<String, AttributeValue>` and DynamoDB JSON bodies carry overhead for attribute names/types. **Do not compare `String.length()` of item values against the 16 MB request limit.** Use the appropriate API/protocol marshaller or a tested estimator; maintain headroom and enforce `maxItemBytes` according to **DynamoDB's item size calculation rules**.

## 13. Elasticsearch and OpenSearch: Bulk via NDJSON, Bytes, and Partial Errors

### 13.1. Different Actions Contribute Different Line Counts

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"name":"Bơm","status":"ACTIVE"}
{"delete":{"_index":"products-v3","_id":"shop-a|p-02"}}
~~~

The snippet has **two operations and three NDJSON lines**, with a **trailing newline**. Therefore:

~~~text
maxOperations = number of actions
maxBytes = UTF-8 bytes of all action/source lines
           + newlines (and applicable transport overhead)
~~~

Do not count JSON lines as actions. A batch of 500 deletes is usually much smaller than a batch of 500 large indexed documents.

### 13.2. Request Limits vs. Benchmark Targets

Elasticsearch defaults `http.max_content_length` to `100mb` in its networking documentation (measuring the uncompressed body), yet **100 MB is not a recommended size**.

Elastic's indexing performance guidance recommends gradually increasing doc count/size until throughput plateaus while avoiding oversized bulk requests that cause memory pressure; there is no single fixed `maxOperations` optimal for every cluster.

Example operational limits to test:

~~~text
maxOperations = 500
maxRequestBytes = 5 MiB
maxSingleDocumentBytes = 1 MiB
maxWait = 1 second
maxInFlightBulks = 2
~~~

These numbers are **sample settings, not product quotas**.

### 13.3. `errors=true` and Per-Item Status

~~~json
{
  "errors": true,
  "items": [
    {"index":{"_id":"p-01","status":201}},
    {"index":{"_id":"p-02","status":400,
       "error":{"type":"mapper_parsing_exception"}}},
    {"index":{"_id":"p-03","status":429,
       "error":{"type":"es_rejected_execution_exception"}}}
  ]
}
~~~

Possible interpretation:

- `p-01`: succeeded, do not retry.
- `p-02`: mapping error, fix payload/schema/DLQ.
- `p-03`: retryable subset after backoff, reduce pressure.

An HTTP 200 bulk response can still have `errors=true`. When a response is lost, it may be unclear which documents were applied; use deterministic `_id`, source versions, and idempotency/reconciliation.

### 13.4. Tuning Count and Concurrent Workers Together

Raising batch size from 500 to 2,000 operations while simultaneously raising in-flight from 2 to 16 can multiply load **many times over**, spiking 429s/GC and indexing pressure even though final throughput does not improve.

Benchmark **one axis at a time**, watching response bytes, per-item errors, p99 latency, merge pressure, and source-to-search lag. Do not retry the entire bulk when only part of the items failed.

### 13.5. `refresh` Does Not Replace Batch Sizing

A succeeded bulk request may not be search-visible until refresh. `refresh=true` per batch can create segment pressure and degrade throughput; `refresh=wait_for` increases ACK latency waiting on refresh conditions. Choose refresh behavior per freshness SLO, not as a "fix" for batch sizing.

## 14. A Unified Configuration Table Can Only Hold Common Bounds

### 14.1. Batcher-Level Config

~~~yaml
batching:
  maxOperations: 500
  maxRequestBytes: 5242880
  maxEncodedOperationBytes: 1048576
  maxWaitMillis: 1000
  maxInFlightBatches: 2
  maxQueuedOperations: 10000
  maxAttempts: 6
~~~

This is an **example config for a search Bulk worker**, not directly applicable to DynamoDB `BatchWriteItem` or Cassandra. When targeting DynamoDB, the config must be **validated/clamped to hard API limits**. For Redis, add `maxExpectedReplyBytes`; for time-series, add `maxPoints`, time buckets, and duplicate semantics.

### 14.2. Capability/Limit Adapter Must Declare Limits Explicitly

~~~java
record BatchServiceLimits(
        int maxOperations,
        long maxRequestBytes,
        long maxEncodedOperationBytes,
        boolean partialItemResults,
        boolean atomicAcrossBatch,
        String semanticsVersion) {}
~~~

`maxOperations` in this record should only be populated with a **verified hard cap or internal policy** with clear naming/source. If a provider has no verified hard count cap, do not treat a self-chosen 500 as an "SDK hard limit"; keep `ServiceCapabilities` and `OperationalPolicy` separate.

### 14.3. Decision Matrix by Requirement

| Scenario | Governing limit | Resolution |
| --- | --- | --- |
| DynamoDB 26 small puts | Hard count 25 | Split 25 + 1 |
| DynamoDB 12 very large items | Request bytes/item size/WCU | Measure actual API representation; may split smaller |
| MongoDB 10,000 5 KB docs | Driver, serialized bytes, latency | Split into moderate operational batches and benchmark |
| Redis 1,000 1 MiB `GET` values | Reply bytes/memory | Split smaller, use appropriate streaming/scan pattern |
| Cassandra 200 multi-partition writes | Coordinator/batchlog/partition semantics | Avoid one large CQL logged batch; bounded async writes |
| Neo4j 1 million nodes | Transaction memory/locks | Checkpointed batches, `CALL ... IN TRANSACTIONS` when appropriate |
| Search 500 docs p99 1 MiB | NDJSON bytes/heap/429 | Byte cap and per-item oversize path |

### 14.4. Per-Tenant/Index Adjustment

One tenant generating 80% of traffic can monopolize batcher capacity. Consider fair queues or token buckets **per tenant/index/partition workload**:

~~~text
Queue tenant A -> quota/concurrency group A
Queue tenant B -> quota/concurrency group B
Shared max in-flight -> provider global budget
~~~

Do not hold a system-wide mutex long enough for one hot tenant to stall everyone else. However, separate queues do not fix a hot shard/partition key; data modeling is still required.

## 15. Cost Auditing and Partition Consequences

### 15.1. Fewer Requests Does Not Automatically Mean Lower Cost

A large batch can reduce network overhead, yet:

- DynamoDB still bills WCU/RCU per item/mode/index.
- MongoDB still writes the journal and updates indexes per document.
- Cassandra still pays coordinator/batchlog/compaction/replica costs.
- Redis still executes every command and buffers replies.
- Neo4j still maintains locks/query execution state.
- Elasticsearch still indexes segments, refreshes/merges, and replicates.

Therefore the optimization target is **cost per successful operation within latency/reliability SLOs**, not just cost per HTTP request.

### 15.2. Chunking Does Not Fix a Hot Partition Key

~~~text
1,000,000 writes -> same DynamoDB partition key / Redis hot key
~~~

Splitting into 2,000 requests × 500 still funnels all load onto the **same hot key**, and the API's hard limit may even be below 500. Evaluate key distribution, bucketing/sharding, throughput allocation, per-partition batching, and data access patterns.

### 15.3. Equal Byte Budgets, Different Operation Complexity

A Neo4j row creating one small node differs widely from a row traversing hundreds of relationships and creating many edges. A Cassandra write to a small partition differs from updating an overly wide partition. An Elasticsearch document with nested fields and an expensive ingest pipeline script costs more than a flat document.

**A byte cap is a resource guardrail, not an accurate CPU predictor.** For complex workloads, add heuristic `costUnits` or classify operations rather than relying solely on byte size.

### 15.4. Observing Retry Cost

Example:

~~~text
Original batch 500 items:
  470 success
  30 throttled

If retrying whole batch:
  500 additional operations issued

If retrying exact subset:
  30 additional operations issued
~~~

Retrying the entire batch issues **470 redundant operations**, potentially causing write amplification, conflicts, and stale overwrites. When an SDK does not provide reliable per-item outcomes, rely on idempotency and reconciliation rather than assuming "retrying the whole batch is always harmless."

## 16. Java 17: A Batcher Bounded by Both Count and UTF-8 Bytes

### 16.1. Requirements for the Batcher

This example is an **NDJSON batcher for search Bulk**, not a generic batcher to copy-paste unchanged to DynamoDB/BSON/RESP.

Contract:

- Input is an `index` operation with event ID, document ID, and source object.
- **Each operation is serialized before adding its bytes.**
- Encoded data includes the metadata line, source line, and newlines.
- Both `maxOperations` and `maxRequestBytes` must be satisfied.
- An operation exceeding `maxEncodedOperationBytes` is **rejected individually**, never sent in an oversized request.
- When adding a new operation would cause the current batch to exceed a limit, **flush the old batch first**, then add the new operation.
- Exposes `flush()` for `maxWait`, shutdown, and caller-driven checkpoint barriers.
- Sink is only considered processed when a clear success/per-item outcome/durable handoff contract is met.
- Does not accumulate a list of all source events in RAM.

### 16.2. Data Types and Thresholds

~~~java
import java.util.List;
import java.util.Map;

record IndexCommand(
        String eventId,
        String trustedIndex,
        String documentId,
        Map<String, Object> source) {}

record BatchLimits(
        int maxOperations,
        long maxRequestBytes,
        long maxEncodedOperationBytes) {

    BatchLimits {
        if (maxOperations < 1
                || maxRequestBytes < 1
                || maxEncodedOperationBytes < 1
                || maxEncodedOperationBytes > maxRequestBytes) {
            throw new IllegalArgumentException(
                    "Invalid limits");
        }
    }
}

record OutboundBatch(
        List<String> eventIds,
        byte[] ndjson) {}

@FunctionalInterface
interface BatchSink {
    void send(OutboundBatch batch) throws Exception;
}
~~~

`trustedIndex` must come from server configuration/allowlists; never accept an arbitrary index from an HTTP client. `OutboundBatch` is only a transport-layer payload and **does not define Elasticsearch/OpenSearch transaction semantics**.

### 16.3. Encoder: Measuring Exact Bytes for the NDJSON Body

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayOutputStream;
import java.util.Map;
import java.util.Objects;

final class NdjsonOperationEncoder {
    private final ObjectMapper mapper = new ObjectMapper();

    byte[] encode(IndexCommand operation) throws Exception {
        Objects.requireNonNull(operation);
        if (operation.eventId() == null
                || operation.eventId().isBlank()
                || operation.documentId() == null
                || operation.documentId().isBlank()
                || operation.trustedIndex() == null
                || operation.trustedIndex().isBlank()
                || operation.source() == null) {
            throw new IllegalArgumentException(
                    "Invalid index operation");
        }

        Map<String, Object> action = Map.of(
                "index", Map.of(
                    "_index", operation.trustedIndex(),
                    "_id", operation.documentId()));

        var out = new ByteArrayOutputStream();
        out.writeBytes(mapper.writeValueAsBytes(action));
        out.write('\n');
        out.writeBytes(mapper.writeValueAsBytes(
                operation.source()));
        out.write('\n');
        return out.toByteArray();
    }
}
~~~

`ObjectMapper.writeValueAsBytes` produces UTF-8 JSON and handles content escaping; `ByteArrayOutputStream.writeBytes` is available in JDK 11+. **Do not** add `source.toString().length()` as a substitute for `encode`.

In real systems, if the sink uses a different serializer, the byte limit must be measured using **the actual serializer used for transmission**. If the SDK injects metadata/routing/version fields, those must also be included in the calculation.

### 16.4. Batcher with Small Bounded State

~~~java
import java.io.ByteArrayOutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class NdjsonBatcher {
    private final BatchLimits limits;
    private final NdjsonOperationEncoder encoder;
    private final BatchSink sink;

    private final ByteArrayOutputStream body =
            new ByteArrayOutputStream();
    private final List<String> eventIds = new ArrayList<>();

    NdjsonBatcher(
            BatchLimits limits,
            NdjsonOperationEncoder encoder,
            BatchSink sink) {
        this.limits = Objects.requireNonNull(limits);
        this.encoder = Objects.requireNonNull(encoder);
        this.sink = Objects.requireNonNull(sink);
    }

    synchronized void add(IndexCommand operation) throws Exception {
        byte[] next = encoder.encode(operation);

        if (next.length > limits.maxEncodedOperationBytes()
                || next.length > limits.maxRequestBytes()) {
            throw new IllegalArgumentException(
                "Single operation exceeds byte limit: "
                + operation.eventId());
        }

        boolean wouldExceedCount =
                eventIds.size() + 1 > limits.maxOperations();
        boolean wouldExceedBytes =
                (long) body.size() + next.length
                    > limits.maxRequestBytes();

        if (!eventIds.isEmpty()
                && (wouldExceedCount || wouldExceedBytes)) {
            flush();
        }

        body.writeBytes(next);
        eventIds.add(operation.eventId());

        if (eventIds.size() == limits.maxOperations()
                || body.size() == limits.maxRequestBytes()) {
            flush();
        }
    }

    synchronized void flush() throws Exception {
        if (eventIds.isEmpty()) {
            return;
        }

        OutboundBatch batch = new OutboundBatch(
                List.copyOf(eventIds),
                body.toByteArray());

        // If sink throws, data remains in the batcher so the
        // caller can handle the unknown outcome.
        sink.send(batch);
        body.reset();
        eventIds.clear();
    }
}
~~~

**Intentional limitations of this example:**

1. `synchronized` prevents concurrent state access, yet `sink.send(...)` **blocks under the lock**. In a high-throughput pipeline, separate a bounded producer queue, a batcher thread, and an async in-flight semaphore; do not apply this pattern directly on request threads.
2. A successful `flush()` only means **the sink returned normally**. A production sink must parse per-item results and ensure durable handoff; simply getting HTTP 200 and returning **does not meet the contract**.
3. If the sink times out after the server received the batch, keeping the payload and resending can **replay operations**. You need stable event IDs, deterministic document IDs, and source versions/ordering.
4. Measuring the NDJSON body excludes HTTP headers/TLS/framing. For Elasticsearch `http.max_content_length`, verify the uncompressed body limit; for other APIs, swap the encoder.
5. `ByteArrayOutputStream` grows its internal capacity on append; peak memory can exceed body bytes. Set byte limits safely within heap and test with a profiler.
6. For `maxWait`, the caller must invoke `flush()` from a controlled scheduler; the snippet does not run its own timer.
7. An oversized event is rejected; the caller must route it to quarantine/DLQ with safe logging, never silently dropping the event.

### 16.5. Boundary Conditions Must Be Exact

Example:

~~~text
maxOperations = 3
maxRequestBytes = 100

operation A = 30 bytes
operation B = 30 bytes
operation C = 45 bytes
operation D = 20 bytes

add A: batch [A] 30
add B: batch [A,B] 60
add C: 60+45 >100 -> flush [A,B], start [C] 45
add D: batch [C,D] 65
shutdown -> flush [C,D]
~~~

Both batches satisfy the count and byte limits; `[A,B,C]` is not sent even though count equals 3, because it exceeds bytes.

### 16.6. Why Must `maxEncodedOperationBytes` Exist?

An oversized event:

~~~text
maxRequestBytes = 5 MiB
maxEncodedOperationBytes = 1 MiB
actual encoded single operation = 9 MiB
~~~

No amount of splitting can fit a 9 MiB single operation into a 5 MiB request. The valid path must be reject/quarantine or changing the schema/splitting the entity at the business level—**not** retrying the exact same operation until the retry budget runs out.

## 17. Java: Measure Bytes by Exact Protocol, Never Reuse One Encoder for Every Store

### 17.1. Schema-Aware Estimator Interface

~~~java
interface SerializedOperationSizer<T> {
    long measure(T operation) throws Exception;
}
~~~

This is a useful interface, yet only valid if its implementation understands **the wire/request format**. Cases needing separate adapters:

| Adapter | What measurement must consider |
| --- | --- |
| Search Bulk | NDJSON action + source lines + newlines, metadata |
| MongoDB | BSON document/write command envelope/driver splitting |
| DynamoDB | DynamoDB JSON representation and separate stored item size |
| Redis | RESP command bytes, expected reply bytes |
| Cassandra | Encoded CQL values/protocol/partition distribution |
| Neo4j | Bolt parameter values, query rows/transaction work |

You cannot use `ObjectMapper.writeValueAsBytes(dto)` as a reliable estimate for a DynamoDB item with nested `AttributeValue`s or a BSON document with binary subtypes.

### 17.2. Track Actual Bytes and Estimated Bytes Separately

A mature pipeline can track:

~~~text
estimatedBytesBeforeEnqueue
actualEncodedBytesAtBatching
actualContentLengthAtHttp
responseBytes
memoryBytesInFlight
~~~

If `estimatedBytes` consistently underestimates actuals by 30%, adjust the estimator/headroom. **Server limits must be checked in the exact byte domain.** Request encodings with compression/protocol framing can yield multiple distinct metrics—do not conflate them.

### 17.3. Do Not Hold Two Full Copies of the Dataset Just to Count Bytes

Wrong:

~~~java
List<LargeDocument> all = loadAllMillions();
long totalBytes = all.stream()
    .mapToLong(d -> serialize(d).length)
    .sum();
sendAllInOneBatch(all);
~~~

This consumes massive RAM and prevents backpressure. Replace it with:

~~~text
Stream/page source records
  -> validate & serialize ONE operation
  -> append to bounded active batch
  -> flush on count/byte/time
  -> backpressure if no in-flight slot
~~~

When using an `Iterable`, JDBC cursor, MongoDB change stream, or Kafka poll, manage lifecycle and checkpoints so unprocessed data is not lost if the batcher crashes.

### 17.4. Size Caps Should Have Headroom

For example, a server max HTTP body of 100 MB does not mean setting `maxRequestBytes=100MB` and sending right up to the edge. Network clients, proxies/gateways, server versions, and extra metadata may impose their own limits; pick a lower benchmarked target. For protocol limits based on **raw request bytes**, headroom must be a meaningful margin relative to the actual calculation, not a random `-1024` when document sizes vary wildly.

## 18. Partial Failures, Retries, and Idempotency Per Batch

### 18.1. Batch-Level Status Differs from Item-Level Status

~~~mermaid
flowchart TB
    A[Batch submitted] --> B{Transport response usable?}
    B -->|No| U[Whole-batch outcome UNKNOWN]
    B -->|Yes| C{Per-item results present?}
    C -->|Yes| D[Map exact event IDs to outcomes]
    C -->|No| E[Inspect API-level success contract]
    D --> S[Success -> mark processed]
    D --> R[Retryable -> durable delayed retry subset]
    D --> P[Permanent -> DLQ/quarantine]
    D --> F[Conflict -> version/fingerprint reconciliation]
    U --> I[Idempotent replay / check source and sink]
~~~

Do not assume `request success=true` equals `n` succeeded business operations if the API has partial response semantics. Nor should you call every item failed when an ACK disappears; part of them may have been applied.

### 18.2. Classification Cases

| Outcome | Example | Action |
| --- | --- | --- |
| Applied | MongoDB write success, DynamoDB item absent from Unprocessed, search item 2xx | Record durable success |
| Unprocessed due to capacity | DynamoDB `UnprocessedItems`/`UnprocessedKeys` | Retry exact subset |
| Data error | Search 400 mapper parsing, MongoDB invalid document | DLQ/fix schema/source |
| Conflict | Duplicate ID, version/CAS conflict | Reconcile, do not retry unconditionally |
| Transient overload | 429/503/throttling | Backoff + jitter, reduce concurrency |
| No reliable response | Transport timeout after send | Unknown outcome and replay-safe reconciliation |
| Uncorrelatable per-item result | Missing item/ID mismatch | Fail closed, do not checkpoint success |

### 18.3. Resending the Entire Batch Can Reorder Outcomes

~~~text
Batch A: entity e-1 version=7
Batch B: entity e-1 version=8

A times out, B succeeds, then A retries.
~~~

If the sink merely upserts `_id=e-1`, version 7 can overwrite version 8. **Batching does not protect event order** when a worker has multiple in-flight requests. Use native version guards/conditional writes where available, per-key ordering, and reconciliation.

### 18.4. SDK Retries + Outer Retries

Example:

~~~text
SDK retries 3 attempts
worker retries 4 attempts
queue redelivery 2 times
~~~

Total network attempts can multiply sharply without a unified budget. Map out **who retries where**, log attempts/elapsed time, apply jitter, max age, deadlines, and pause the source during overload. Do not decouple SDK retries from application retries without observing the combined effect.

### 18.5. `status=404` Does Not Always Mean the Same Thing

In a bulk search:

- A `delete` returning 404 may be treated as desired-state success when the goal is "document does not exist."
- An `update` returning 404 may indicate the event arrived before creation or the document is missing.

In a batch get, a key returning no item may be **not found**; however, `UnprocessedKeys` means **not yet read**, and must not be added to `notFound`.

### 18.6. Do Not Use Retries to Fix an Oversized Item

If a single operation exceeds the hard limit, retrying 100 times will never shrink the document. Reject/DLQ with safe metadata; fix the schema, split the entity, externalize blobs, or trim data appropriately. For a 413 caused by **total batch size**, you can split into smaller batches, but if a single item is already too large, it must be handled separately.

## 19. Checkpointing and Durable Handoff in Batch Flows

### 19.1. Unresolved Offsets Cannot Be "Skipped Over"

Kafka partition example:

~~~text
offset 100: success
offset 101: permanent mapping error -> DLQ durable OK
offset 102: retryable 429 -> not yet durably enqueued for retry
offset 103: success
~~~

Do not commit Kafka offset 104 if 102 has not been processed or handed off via a **durable handoff** guaranteeing retry responsibility after a crash. A Kafka offset commit is a **contiguous** watermark, not a per-offset mark that lets the broker automatically redeliver a hole in the middle.

### 19.2. Ensuring No Event Is Lost When a Process Dies

A clean sequence:

1. Receive event from a replayable source.
2. Identify `eventId` and payload hash/version.
3. Build a batch from a bounded set of events.
4. Send the batch, receive/reconcile per-item results.
5. Persist success/retry/DLQ state per policy.
6. **Only after** durable handling, advance the source checkpoint.

If a crash occurs between steps 4 and 5, the event may be redelivered; idempotency is mandatory. If a crash occurs between steps 5 and 6, it may also replay; deduplicate by event ID/operation ID.

### 19.3. Do Not Split Across a Transactional Invariant

A business operation has three writes that must commit together in a transactional database:

~~~text
Create order header
Reserve inventory
Create audit record
~~~

Splitting the three writes into separate batches and checkpointing partway can break the invariant. Define **transaction boundaries** by business rules first, then optimize batching **within** allowed bounds. Across multiple stores, use sagas/outbox/compensation rather than promising all-or-nothing across MongoDB/Redis/Cassandra/Neo4j.

### 19.4. Backfill vs. Realtime

Backfilling millions of records should have:

- Checkpoints per partition/range/segment.
- `maxBatchBytes`, `maxBatchOperations`, concurrency cap.
- Resume without rewriting stale versions.
- Lanes/priorities so backfill does not starve realtime traffic.
- Sampling/checksum/source-version reconciliation.
- Tracking of source-to-sink lag and remaining work.

Do not hold one transaction or HTTP request open for the entire backfill; split into chunks while reporting **partial progress** and a repair path.

## 20. Scaling: Choosing Batches by Time, Key, and Tenant

### 20.1. Combining Three Flush Triggers

A batcher typically needs:

~~~text
count threshold: max 500 operations
byte threshold: max 5 MiB actual encoded bytes
time threshold: max 1 second since first operation
~~~

These values are examples. Under high traffic, count/bytes usually trigger first; under low traffic, `maxWait` prevents waiting too long. If the business p99 latency requirement is 200 ms, `maxWait=1 second` is already wrong before even considering network time.

### 20.2. Trade-offs of Grouping by Partition/Shard

Grouping by shard/partition:

- Can improve locality and reduce cross-partition coordinator work.
- Can reduce latency when operations belong together in a valid partition.
- Yet can congest a hot shard/key and degrade fairness.
- Shuffling/grouping can break event ordering if not keyed by aggregate.

Do not group strictly by `tenant` if one giant tenant causes small tenants to starve; use fairness/quotas and per-lane caps.

### 20.3. Do Not Hold Open Batches for Low-Traffic Tenants

If the batcher keeps a separate buffer per tenant and there are 10,000 low-traffic tenants, 10,000 buffers/timers can consume excessive memory. Use expiry/eviction, flush after `maxWait`, cap active batches, or batch across tenants when the provider allows and security contracts do not forbid it.

### 20.4. Record Count and Bytes Do Not Replace Transaction Cost

In Neo4j, a batch of 100 rows where each creates 100 relationships is vastly different from 100 simple property sets. In Cassandra, the same 100 statements spanning 100 partitions differ from a single partition. In Redis, 100 `MGET`s returning 200 MiB differ from 100 `SET` replies of a few bytes.

You can add `estimatedCostUnits` and routing keys so the scheduler picks batches smartly, while always keeping **hard byte/count limits** as an independent safety layer.

### 20.5. Early Batching vs. Late Batching by SLO

If an interactive API needs a response within 300 ms, you can:

- Write to the authoritative source via a fast transaction.
- Durably enqueue the event.
- Return `202 Accepted` or the committed source state per contract.
- Have a worker batch events later, with its own `maxWait`/throughput budget.

Do not hold an HTTP request waiting for a batch to reach 500 items just to save network cost; background jobs have different SLOs from user-facing paths.

## 21. Testing the Batcher: Boundary Bytes, Unicode, and Missing Results

### 21.1. Testing Layers

| Layer | Can prove | Cannot prove |
| --- | --- | --- |
| Java unit test | Count/byte bounds, newlines, order, oversize, flush | Server quotas/transport/performance |
| Adapter contract test | Response mapping, subset retry, error categories | Real replica/shard pressure |
| Provider integration | API limits, SDK serialization, partial error semantics | Throughput at large cluster scale |
| Load/fault test | p99 latency, memory, 429s, retries, source lag, restarts | Every failure mode from a single run |

Do not declare `BatchWriteItem` safe just because a mock SDK returned `200`. Test real `UnprocessedItems`, 400/429, item limits, and source replay scenarios.

### 21.2. Count Threshold Unit Test

JUnit 5 example using `IndexCommand`, `NdjsonOperationEncoder`, and `NdjsonBatcher` defined in Section 16:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class NdjsonBatcherTest {
    static IndexCommand cmd(String event, String name) {
        return new IndexCommand(
            event, "products-v3", event,
            Map.of("name", name, "tenantId", "shop-a"));
    }

    @Test
    void flushesAtCountBoundary() throws Exception {
        List<OutboundBatch> sent = new ArrayList<>();
        NdjsonBatcher batcher = new NdjsonBatcher(
            new BatchLimits(2, 100_000, 100_000),
            new NdjsonOperationEncoder(), sent::add);

        batcher.add(cmd("e-1", "Bơm"));
        assertEquals(0, sent.size());

        batcher.add(cmd("e-2", "Van"));
        assertEquals(1, sent.size());
        assertEquals(List.of("e-1", "e-2"),
                sent.get(0).eventIds());

        batcher.add(cmd("e-3", "Motor"));
        batcher.flush();
        assertEquals(2, sent.size());
        assertEquals(List.of("e-3"),
                sent.get(1).eventIds());
    }
}
~~~

In this example, the fake `BatchSink` `sent::add` merely collects batches in memory for testing; it **does not represent provider ACKs**. Production must check per-item results and durable handoff before writing checkpoints.

### 21.3. Byte Threshold Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void flushesBeforeExceedingByteLimit() throws Exception {
    var encoder = new NdjsonOperationEncoder();
    IndexCommand a = cmd("a-1", "Sản phẩm 🌡️");
    IndexCommand b = cmd("b-1", "Bơm nhiệt độ");

    long aBytes = encoder.encode(a).length;
    long bBytes = encoder.encode(b).length;
    long limit = aBytes + bBytes - 1;

    List<OutboundBatch> sent = new ArrayList<>();
    NdjsonBatcher batcher = new NdjsonBatcher(
        new BatchLimits(100, limit, limit),
        encoder, sent::add);

    batcher.add(a);
    batcher.add(b);
    batcher.flush();

    assertEquals(2, sent.size());
    assertEquals(List.of("a-1"), sent.get(0).eventIds());
    assertEquals(List.of("b-1"), sent.get(1).eventIds());
    assertTrue(sent.stream().allMatch(
        batch -> batch.ndjson().length <= limit));
}
~~~

This test focuses on **the exact byte constraint**: `aBytes + bBytes - 1` fits each single operation yet forbids combining both. If the JSON serializer changes, the test still validates batch splitting using the encoder's real byte output.

### 21.4. Oversize Operation Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import org.junit.jupiter.api.Test;

@Test
void rejectsOversizeSingleOperation() throws Exception {
    var sent = new ArrayList<OutboundBatch>();
    NdjsonBatcher batcher = new NdjsonBatcher(
        new BatchLimits(50, 1_000_000, 100),
        new NdjsonOperationEncoder(), sent::add);

    assertThrows(IllegalArgumentException.class,
        () -> batcher.add(cmd(
            "event-long",
            "x".repeat(10_000))));

    batcher.flush();
    assertEquals(0, sent.size());
}
~~~

The caller must record a durable **rejection outcome** after the exception. Simply catching the error and skipping the item fails to prevent data loss.

### 21.5. Sink Failure and Retry Safety Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

@Test
void keepsPayloadWhenSinkFails() throws Exception {
    AtomicInteger calls = new AtomicInteger();
    NdjsonBatcher batcher = new NdjsonBatcher(
        new BatchLimits(10, 100_000, 100_000),
        new NdjsonOperationEncoder(),
        batch -> {
            if (calls.incrementAndGet() == 1) {
                throw new IllegalStateException("transport timeout");
            }
        });

    batcher.add(cmd("event-117", "Bơm"));
    assertThrows(IllegalStateException.class, batcher::flush);

    // Subsequent flush retries sending the same eventId.
    batcher.flush();
    assertEquals(2, calls.get());
}
~~~

This test proves the payload was not lost in the **batcher's memory** when the sink threw an exception. It **does not** prove process crash safety or that the provider did not apply the first write. Production requires a durable queue/source replay and **stable event ID + version-aware writes**.

### 21.6. Property-Based / Fuzz Tests to Add

Generate randomly:

- 0, 1, N, N+1 operations.
- Multi-byte UTF-8, emojis, newlines, quotes, and nested JSON.
- Items right at `maxEncodedOperationBytes` and just above the threshold.
- Total bytes equal to, 1 byte under, and 1 byte over `maxRequestBytes`.
- Multiple deletes (one line) mixed with inserts (two lines).
- Sink failing on the second batch or after a per-item partial failure.
- Commands sharing `_id` but with different event IDs/versions.
- Threads calling `add`/`flush` concurrently if the production batcher supports concurrency.

Core invariants:

~~~text
For every emitted batch:
    1 <= operations <= maxOperations
    bytes <= maxRequestBytes
    each included operation <= maxEncodedOperationBytes
    eventIds remain in submitted order

For every valid accepted input:
    included exactly once in successful emissions
    OR retained as unresolved if sink failed

For every oversized input:
    rejected with a durable error path
~~~

Do not claim "exactly-once effect in the database" just because each event entered an emitted batch once; transport retries and crash windows must be tested separately.

### 21.7. Integration Testing Real Hard Limits

Example matrix:

| System | Test |
| --- | --- |
| DynamoDB | 25 vs 26 put requests; `UnprocessedItems` response; 400 KB item boundary; request bytes |
| DynamoDB BatchGet | 100 vs 101 keys; partial response and `UnprocessedKeys` |
| MongoDB | Ordered vs unordered duplicate errors; bulk error indexes; driver splitting |
| Redis | Pipelining many `SET`/`GET`, reply memory, timeouts, and `autoFlush` restoration |
| Cassandra | Same-partition vs multi-partition; configured warnings/failures; driver timeouts |
| Neo4j | `UNWIND` 100/1,000 rows, locks, managed retries, inner-transaction partial commits |
| Elasticsearch | Bulk count/bytes, 400 mapping, 429 partial error, timeouts, and refresh |

Do not try to build a 100 MB request to "test the limit" in production; use an isolated, safe environment with a kill switch.

## 22. Batch Sizing Problems with Practice Numbers

### 22.1. Problem A: Choosing Batch by Count and Bytes

Suppose a search indexer has:

~~~text
maxOperations = 400
maxRequestBytes = 4 MiB = 4,194,304 B
estimated encoded operation size = 12 KiB = 12,288 B
assume request framing already included in 12 KiB/op
~~~

If sizes are uniform:

\[
N_{\text{byte bound}} =
\left\lfloor \frac{4194304}{12288} \right\rfloor = 341
\]

The batch should contain **at most 341 operations by estimate** even though the count policy allows 400. If real data has size skew, the batcher must measure each operation's bytes and may flush earlier.

If the source only generates 10 events/second and `maxWait=1 second`, the batch will typically flush around 10 operations (depending on timing/scheduler), without waiting for 341.

### 22.2. Problem B: An Outlier Changes the Batch

~~~text
maxBytes=1 MiB
Operation A=300 KiB
Operation B=300 KiB
Operation C=500 KiB
Operation D=100 KiB
~~~

In order:

~~~text
Batch 1: A+B = 600 KiB
Add C -> 1,100 KiB > 1,024 KiB, flush Batch 1.
Batch 2: C+D = 600 KiB
~~~

If `maxCount=2`, there are still two batches as above; if `maxCount=1`, it becomes four batches. With an **accurate** byte cap on encoded operations, never silently sum unserialized data and ignore metadata.

### 22.3. Problem C: DynamoDB 51 Small Items

If all items are valid, have no duplicate keys, and each group's body stays under 16 MB:

~~~text
51 put requests / max 25 = 3 API calls.
Grouping count: 25 + 25 + 1.
~~~

However, responses may return `UnprocessedItems`; actual network calls can be **more than 3**. The initial batch count problem differs from **the number of attempts to succeed**.

### 22.4. Problem D: Cassandra 1,000 Writes Across 1,000 Partitions

A developer wants:

~~~cql
BEGIN BATCH
   -- 1,000 INSERTs across 1,000 partition keys
APPLY BATCH;
~~~

Question: should they do this to save 999 round trips? **Cannot be concluded beneficial.** A multi-partition Cassandra logged batch incurs coordinator/batchlog overhead and warn/fail thresholds; it is not a default throughput tool. The better choice usually evaluates **async prepared writes with bounded concurrency**, partition distribution, and error semantics instead of one giant batch.

### 22.5. Problem E: Redis 2,000 `GET`s, Each Value 100 KiB

~~~text
Potential reply data ~= 200,000 KiB ~= 195.3 MiB
~~~

A 2,000-command pipeline is not small just because the command count is 2,000. Split by **expected reply bytes** and memory budget; if value sizes are uncertain, track telemetry/hard-cap output rather than just setting `maxCommands=10000`.

### 22.6. Problem F: Choosing Safe Concurrency

Suppose:

~~~text
Max encoded batch = 6 MiB
Measured p99 memory amplification = 3.5x
Available safe budget for in-flight = 168 MiB
~~~

An estimate:

\[
\left\lfloor\frac{168}{6 \times 3.5}\right\rfloor = 8
\]

This is a **memory upper bound**, not a guarantee that the provider will accept 8 concurrent bulks. If the cluster only sustains 2 concurrent requests before 429s rise, choose `maxInFlight=2` and tune via benchmarks.

### 22.7. Problem G: When Data Is Insufficient to Decide

Input:

~~~text
maxRequestBytes unknown
per-operation sizes unknown
write error behavior unknown
SDK retry attempts unknown
~~~

There is no basis to conclude "500 records is best." The right steps:

1. Identify the exact service/version and API.
2. Read limits/capabilities and verify configuration.
3. Measure actual encoded operation sizes and distribution.
4. Benchmark one axis at a time within verified hard caps.
5. Implement per-item/whole-request error handling.
6. Monitor p99/backlog/throttling and adjust.

## 23. Capstone Scenario: Syncing Devices Across Multiple Stores

### 23.1. Data Source and Requirements

A factory system stores:

- **MongoDB:** device profiles and authoritative state.
- **Redis:** latest-status cache.
- **Cassandra:** time-series telemetry.
- **Neo4j:** device–site relationships.
- **Elasticsearch/OpenSearch:** search projection.

The Java worker receives 200,000 events/day, with bursts of 5,000 events/second. Each event has:

~~~json
{
  "eventId": "evt-117",
  "tenantId": "factory-a",
  "deviceId": "pump-07",
  "sourceVersion": 42,
  "eventType": "DEVICE_UPDATED",
  "observedAt": "2026-11-29T08:30:00Z"
}
~~~

### 23.2. Why Doesn't One Batch Size Fit Every Store?

| Destination | Technical recommendation | Must preserve |
| --- | --- | --- |
| MongoDB | `bulkWrite` sized by count/encoded bytes, shard key, and partial errors | Source version, ordered/unordered semantics |
| Redis | Pipeline command chunks, bound reply bytes | Do not blindly retry `INCR`, TTL/cache freshness |
| Cassandra | Prepared async writes by partition; CQL batch only when semantics truly require | Partition locality, idempotent event IDs |
| Neo4j | `UNWIND` chunks/inner transactions with checkpoints | Locks/versions, transaction boundaries |
| Search | NDJSON Bulk by actions+bytes, inspect every status | 409 stale, 429 retry subset, refresh visibility |

A single Java DTO can transform into very different shapes; **serialized size and serving capacity differ** in every adapter.

### 23.3. Recommended Processing Flow

~~~mermaid
flowchart LR
    A[(MongoDB / source outbox)] --> E[Durable event stream]
    E --> C[Java coordinator]
    C --> R[Redis adapter / bounded pipeline]
    C --> T[Cassandra adapter / bounded writes]
    C --> G[Neo4j adapter / transactional chunks]
    C --> S[Search adapter / NDJSON Bulk]
    R --> O[Per-operation outcomes]
    T --> O
    G --> O
    S --> O
    O --> D[Retry queue / DLQ / reconciliation]
    D --> K[Checkpoint per destination]
~~~

The diagram depicts **multiple projections with independent progress**, promising no cross-store atomic commit. If the business requires all systems to "succeed together," use a workflow/saga with orchestration state, not a giant batch.

### 23.4. An Operational Problem

The search worker is currently configured with:

~~~text
maxOperations=2,000
maxBytes=20MiB
maxInFlight=16
observed p99 request latency=5.2s
429 item rate=8%
heap busy after GC=84%
~~~

An improvement to test:

1. Reduce `maxInFlight` (e.g., to 2–4 in canary), instead of adding workers during 429s.
2. Reduce max bytes and operations, e.g., `5MiB / 500`, **if benchmarks support it**.
3. Enable bounded subset retries with jitter.
4. Measure throughput **of succeeded items**, p95/p99, GC, lag, and 429s.
5. Check hot shards, ingest pipeline/mapping, and index refresh cost.
6. Preserve event ID/source version so stale retries do not overwrite newer state.

This is an **experimental direction**, not a claim that one config is always faster. Canary data is required before rolling out to production.

### 23.5. Completion Criteria

A solid pipeline ensures:

~~~text
No batch exceeds documented hard limits.
No input event silently dropped on oversize/error.
No source checkpoint advances past unresolved work
  without durable retry/DLQ handoff.
No stale event overwrites a newer authoritative version
  without detection/reconciliation.
SLO for p99 latency, memory, throughput and projection lag met.
~~~

Merely reducing HTTP calls **is not enough** to prove the system is better.

## 24. Review Questions and Answers

### 24.1. Questions

1. Why might `maxBatchRecords=1000` work for Redis `SET` yet be too large for DynamoDB `BatchWriteItem`?
2. If a JSON source has `String.length()==300`, does that imply 300 bytes on the wire?
3. Why does MongoDB's `16 MiB BSON document` limit not mean the entire `bulkWrite` is capped at 16 MiB?
4. An SDK can auto-split a list into server batches; why should the application still bound count/bytes?
5. `maxOperations=400`, `maxBytes=5MiB`; if a new operation exceeds bytes before count reaches 400, what should happen?
6. If a single operation exceeds `maxRequestBytes`, will splitting batches help?
7. Why can a Redis pipeline of 1,000 large `GET`s be more dangerous than 10,000 small `SET`s?
8. Is Redis pipelining equivalent to `MULTI/EXEC`?
9. Why does a multi-partition Cassandra `BATCH` not automatically boost throughput?
10. Does `UNWIND` 500 rows in Neo4j mean one row only creates one node?
11. Why not run `CALL {...} IN TRANSACTIONS` inside a managed transaction callback?
12. Does `BatchWriteItem` support conditional updates?
13. Why can `BatchGetItem` return `UnprocessedKeys` on a successful response?
14. Can an HTTP 200 response from Elasticsearch Bulk contain item errors?
15. Is `refresh=true` a way to increase indexing throughput?
16. Why does raising in-flight from 2 to 16 simultaneously with size often trigger 429s?
17. Does an increasing count of item failures mean the hard limit is wrong, or could it be overload/schema?
18. If a batch times out, is it guaranteed that none of the items were written?
19. Why must `eventId/sourceVersion` be attached to every operation?
20. Can a Kafka offset be committed past an unhandled retryable event?
21. When tuning a batch for a p99 SLO, why does `maxWait` matter even when count/bytes are small?
22. How does measuring succeeded throughput differ from submitted throughput?
23. Should you set `maxBatchSize=100000` just because MongoDB supports up to that many writes?
24. If two configs yield the same throughput but one uses twice the heap, which do you choose?
25. Why does shrinking batch size not automatically fix a hot partition key?

### 24.2. Suggested Answers

1. DynamoDB `BatchWriteItem` has a hard limit of **25** puts/deletes; Redis pipelining does not share that hard count limit.
2. No; `String.length()` counts UTF-16 code units, so UTF-8/protocol encoding must be measured.
3. `16 MiB` is the per-BSON-document limit; bulk commands/driver splitting have separate limits.
4. To control memory, latency, retries, backpressure, partial errors, and checkpoints.
5. Flush the current batch first, then add the new operation if it is independently valid.
6. No; reject/quarantine or change the data model.
7. `GET` returns large reply values that Redis must buffer while waiting for the client to read.
8. No. Pipelining optimizes round trips; transaction semantics differ.
9. Multi-partition logged batches add batchlog/coordinator cost and are not SQL transactions.
10. No. A single row can cause the query to traverse/create many nodes/edges, so cost varies.
11. Because `CALL {...} IN TRANSACTIONS` in Neo4j requires an implicit/auto-commit transaction and has its own inner commits.
12. No. It only supports put/delete; use other APIs when conditions/updates are needed.
13. The API can return partial results due to throughput/size/partition handling, returning `UnprocessedKeys` for the caller to retry.
14. Yes. Inspect `errors` and each `items[i].status/error`.
15. No. Refreshing on every batch usually adds indexing/segment cost; use only when the freshness contract requires it.
16. It multiplies total in-flight bytes/workload too abruptly, causing queue pressure, GC, and throttling.
17. It can stem from mapping validation, data conflicts, load pressure, or transport errors; classify them.
18. No. Writes may have applied before the ACK was lost.
19. To correlate outcomes, deduplicate, guard versions, and support replay/reconciliation.
20. Only after that event reaches an accepted outcome or has a durable handoff to another processor.
21. Low traffic may not hit count/byte thresholds within the SLO window.
22. Count only validly processed operations, rather than summing all submissions when partial failures occur.
23. No; a hard cap is not an operational optimum.
24. Generally pick the config using less memory provided latency/SLO and other metrics are met.
25. Key distribution still hits the same logical partition/shard; data modeling/load distribution and capacity planning are needed.

## 25. Batch Design Review Checklist

1. **Identify the exact API** and allowed operation/key types.
2. **Distinguish hard limit, config threshold, and operational target.**
3. **Count operations accurately**, not NDJSON lines or assumed Java commands.
4. **Measure encoded item bytes** per protocol/provider.
5. **Measure encoded request body bytes** including framing/metadata.
6. **Enforce `maxItemBytes`** to reject un-splittable outliers.
7. **Enforce `maxOperations`** within the service API limit.
8. **Enforce `maxRequestBytes` with verified headroom.**
9. **Enforce `maxWait`** aligned with end-to-end freshness/latency SLOs.
10. **Cap in-flight batch count**, never growing unbounded.
11. **Implement bounded queues/backpressure** when the provider slows down.
12. **Never hold the whole dataset in RAM** just to measure sizes.
13. **Never assume compression eliminates uncompressed hard limits.**
14. **Never treat pipelining, bulk, or batching as a transaction by default.**
15. **Understand MongoDB `ordered`/`unordered`** and handle write errors.
16. **Never use Cassandra multi-partition `BATCH` as a performance hack.**
17. **Never use Neo4j inner transactions expecting all-or-nothing.**
18. **Handle DynamoDB `UnprocessedItems`/`UnprocessedKeys`** for the exact subset.
19. **Inspect search Bulk per-item statuses** even on HTTP success.
20. **Never blindly retry succeeded items** on partial failure.
21. **Preserve stable event ID, source version, and idempotency** across timeouts/replays.
22. **Never advance source checkpoints past unresolved events** without a durable handoff.
23. **Never mask an oversized item with infinite retries.**
24. **Measure p95/p99 request and end-to-end latency separately.**
25. **Measure memory/GC, queue depth, 429s, retry backlog, and DLQ.**
26. **Benchmark on representative size distributions and partition skew.**
27. **Never tweak multiple tuning knobs simultaneously without verification.**
28. **Check tenant quotas/fairness and hot partitions/shards.**
29. **State data consistency/durability guarantees per API**, not by the word batch.
30. **Maintain integration/fault tests** for the exact provider/version.

## Conclusion

**A good batch size is not chosen by a single record-count number.** A solid batch design simultaneously controls **operation count**, **serialized byte count**, **service hard limits**, **per-item size**, **batch wait time**, and **in-flight memory/concurrency budgets**. When constraints cease to hold, the system must flush the batch, properly reject oversized operations, or throttle the source—not wait for the backend to reject and blindly retry.

Different NoSQL systems have distinct semantics: the MongoDB driver may split `bulkWrite`, Redis pipelines buffer replies without automatic atomicity, Cassandra `BATCH` is not a multi-partition write accelerator, Neo4j row-chunked transactions can partially commit, DynamoDB enforces operation/byte quotas with partial unprocessed items, and Elasticsearch/OpenSearch Bulk uses NDJSON with **per-document errors**. Therefore, the batcher must use the **exact adapter's capability/serializer/error mapper**, while the application retains **event IDs, source versions, checkpoints, retries, and DLQs** to protect data when requests time out or partially succeed.

Finally, measure **succeeded operation throughput, p95/p99 latency, heap/GC, throttling, cost, and freshness lag** on realistic data, increase batch size until gains begin to saturate, and choose a configuration with safe SLO headroom. **Maximizing request size is not maximizing system efficiency.**

## Official Docs for Checking Version-Specific Limits

- [DynamoDB BatchWriteItem API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchWriteItem.html) — 25 put/delete, 16 MB request, item size, `UnprocessedItems`, and atomicity.
- [DynamoDB BatchGetItem API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BatchGetItem.html) — 100 keys, 16 MB response, `UnprocessedKeys`.
- [MongoDB Limits and Thresholds](https://www.mongodb.com/docs/manual/reference/limits/) — `maxWriteBatchSize`, server limits.
- [MongoDB BSON document size](https://www.mongodb.com/docs/manual/core/document/) — BSON document limit.
- [MongoDB bulkWrite](https://www.mongodb.com/docs/manual/reference/method/db.collection.bulkwrite/) — ordered/unordered and batching.
- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/) — reducing round trips, reply buffering, and batching example.
- [Apache Cassandra configuration: batch thresholds](https://cassandra.apache.org/doc/latest/cassandra/managing/configuration/cass_yaml_file.html) — warning/failure thresholds for multi-partition batches.
- [Apache Cassandra CQL DML: BATCH](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html) — logged/unlogged, atomicity/ordering.
- [Neo4j CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/) — row chunks and inner commits.
- [Neo4j Java Driver implicit transactions](https://neo4j.com/docs/java-manual/current/query-advanced/) — running `CALL ... IN TRANSACTIONS` in the proper transaction mode.
- [Elasticsearch indexing speed guidance](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed) — benchmarking batch sizes, concurrency, and 429s.
- [Elasticsearch HTTP request size](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings) — `http.max_content_length`.
- [Elasticsearch Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk) — NDJSON and per-item errors.

**Limits disclaimer:** All service-specific numbers in this lesson are provided for **orientation and verification**. Before deploying, verify against your **service version, SDK, node/cluster configuration, deployment region, proxy/gateway, and organizational policies**. Values described as operational targets or benchmark examples **must not be treated as default provider quotas**.
