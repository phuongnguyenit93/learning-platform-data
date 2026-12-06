# Throttling Dispatch Rate When Storage Signals Overload

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — exploring how Java applications access document, key-value, wide-column, and graph NoSQL models, practicing driver selection and read/write design with MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexes, consistency, transactions, scaling, and error handling.  
> **Chapter:** Batch Operations. This lesson explains how to **throttle batch dispatch rate** based on storage overload signals, coordinating **rate limiting, in-flight concurrency caps, backpressure, exponential backoff, jitter, retry budgets**, and **per-operation correctness protection**.

A Java worker must sync 500,000 product records to a NoSQL store. Initially, 10 workers send batches at high speed and the store responds quickly. As traffic climbs, `throttled` responses or `unprocessed` subsets appear. The worker decides to retry immediately while spawning more threads to "push progress faster." Minutes later, **successful** throughput drops, queues swell, timeouts spike, and previously written records risk getting overwritten after another writer updated them.

This is not merely a retry-config mistake. The application created a **positive feedback loop**: store overloaded → client retries more → store receives heavier load → worse overload. The right approach treats overload responses as **load-control signals**: cut new work admission, space out retries, cap in-flight work, and observe whether the system has recovered.

**Central principle:** When a storage engine signals overload, the goal is not "send more until something sticks," but **reducing pressure in a controlled way to maximize useful completed operations**, while never dropping, duplicating, or reversing batch business effects.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish overload signals from validation errors, business conflicts, authorization errors, network timeouts, and inefficient queries.
2. Distinguish **requests/second**, **operations/second**, **read/write capacity units**, **in-flight requests**, **queue depth**, and **p95/p99 latency**.
3. Apply **token buckets**, **semaphores/bulkheads**, **bounded queues**, **backpressure**, and adaptive rate control when stores signal overload.
4. Explain **additive increase / multiplicative decrease (AIMD)** along with its benefits and limits in NoSQL batching.
5. Design **error-classified** retries, exponential backoff + full jitter, attempt caps, overall deadlines, and honor server retry hints when truly provided.
6. Understand the difference between **retrying an explicit unprocessed subset** and **a post-send timeout leaving the outcome unknown**.
7. Preserve idempotency/version guards for MongoDB, Redis, Cassandra, Neo4j, DynamoDB, and read models/search across retries.
8. Write synchronous Java 17 code with a batch admission gate, and understand its Reactor counterpart without blocking the event loop.
9. Scope rate limits by table/partition/tenant/job to prevent hot keys from stalling the entire system or causing starvation.
10. Test with fault injection, metrics, and scenarios covering partial success, timeouts, sustained overload, recovery, and consumer crashes.

## 2. Treating Overload as a Load-Control Problem

An ingestion pipeline typically consists of:

```mermaid
flowchart LR
    P["Producer / HTTP / CDC"] --> Q["Bounded queue"]
    Q --> A["Admission gate\nrate + in-flight"]
    A --> B["Batch builder"]
    B --> D["NoSQL store"]
    D --> R["ACK / partial / throttle / error"]
    R --> C["Feedback controller\nmetrics + policy"]
    C --> A
    R --> O["Confirmed progress"]
    R --> X["Retry pending / reconcile unknown"]
    X --> Q
```

There are four distinct decisions:

- **Admission:** Should new work enter the system right now?
- **Concurrency:** At most how many batches/requests may await results simultaneously?
- **Pacing:** What spacing and average rate govern dispatches?
- **Retry:** For an incomplete result, *may it be retried*, which subset, and after how long?

They relate yet do not substitute for each other. `maxConcurrency=8` does not cap load at 80 requests/second: if each call takes 5 ms, 8 slots can fire over 1,000 calls/second. Conversely, `100 req/s` does not stop 100 calls from piling up concurrently when each call stalls for 2 seconds.

### 2.1. The Wrong Feedback Loop

```text
Incoming rate    = 1,000 writes/s
Serving capacity =   500 writes/s
Deficit          =   500 writes/s

Client retries failures immediately:
  extra demand -> queues, connections, CPU, and p99 climb
  successfully served writes may drop further
```

Under ideal conditions, if arrival rate persistently exceeds service rate, backlog grows over time:

\[
\frac{dQ}{dt} \approx \lambda_{\text{in}}-\mu_{\text{service}}.
\]

Here `Q` is backlog, `λ` is arrival rate, and `μ` is useful processing rate. Retrying old work also consumes service capacity; it does not create extra capacity.

### 2.2. Distinguishing Send Rate from Goodput

- **Offered load:** Total operations/requests sent by the client, including retries.
- **Confirmed throughput:** Operations acknowledged by storage per the API contract.
- **Business goodput:** *Accurate and uniquely applied* business operations completed without overwriting newer versions or emitting duplicate events.
- **Retry amplification:** Total network attempts / logical operations (using consistent denominators and windows).

A system firing 2,000 network attempts/s while committing only 200 valid business changes performs worse than one sending 400 attempts/s and completing 350 changes/s.

## 3. Identifying Overload Signals by Category

Never wrap every `exception` in the same `retry(10)` loop. Distinguish:

| Response group | Indicators | Handling direction |
| --- | --- | --- |
| **Throttling/capacity** | API reports throughput cap, unprocessed subset remains, request rejected for transient resource limits | Reduce rate/concurrency; backoff+jitter; retry exact scope |
| **Too much in-flight work** | Pool checkout waits, full queues, client/server concurrency caps | Admission/bulkhead; drain backlog; check pooling |
| **Other transient errors** | Node failover, dropped connection, leader/primary switch | Classify retry safety; bounded reconnect/backoff |
| **Timeout after sending** | No response received though server may have applied writes | **UNKNOWN outcome**; check idempotency/reconcile |
| **Validation/schema** | Wrong type, key, batch size, payload, or syntax | Fix data or quarantine; never blindly retry |
| **Business conflict** | Duplicate key, failed conditional write, stale version | Conflict or duplicate per policy; never treat as throttling |
| **Auth/configured quota** | Insufficient permissions, hard quota, bad credentials | Fix policy/quota; retry delays solve nothing |
| **Expensive query** | Large scan, hot partition, missing index | Fix query/data model; limiters only mask symptoms |

An exception is a **signal to decode per provider/driver**. HTTP status codes alone are also insufficient across stores: some services signal throttling using **specific error codes with HTTP 400**, whereas search engines commonly use 429. Read documented error codes, statuses, and response payloads together.

### 3.1. Do Not Equate Timeouts with Throttling

A timeout can stem from congestion or overload, yet also from network drops, GC pauses, oversized requests, or lost ACKs after a **committed write**. Automatically slashing rate on every timeout can overreact; retrying every timeout can cause duplicates/overwrites. Treat timeouts as **suspicion signals**, combining error category, latency, pool metrics, and source inspection.

## 4. Concrete Signals Across NoSQL Stores

| Store / access path | Signals to watch | What must not be inferred |
| --- | --- | --- |
| **MongoDB** | Pool checkout timeouts, server selection/connection errors, `maxTimeMS`/query timeouts, `writeErrors`, `writeConcernError`, deployment resource/throughput limits | Not every `MongoTimeoutException` is server throttling; duplicate key is conflict, not overload |
| **Redis** | Latency, `SLOWLOG`, `maxclients`, memory pressure, `OOM` under `maxmemory` policy, `BUSY` on long scripts, network/pipeline saturation | Redis `MOVED`/`ASK` is cluster routing; `OOM` may require workload/config fixes rather than retries |
| **Cassandra** | Server overloaded/busy signals per driver/version, read/write timeouts, unavailable, pending compactions, coordinator/node metrics | Timeout or unavailable does not prove "not written"; CQL `BATCH` is not an arbitrary bulk booster |
| **Neo4j** | Transient/resource exhaustion errors, pool acquisition delays, query timeouts, lock contention, DB/cluster metrics | Deadlocks/constraint violations do not equal capacity shortage; classify by error code and retry safety |
| **DynamoDB** | `ProvisionedThroughputExceededException`, `ThrottlingException`, `RequestLimitExceeded` where applicable, `BatchWriteItem.UnprocessedItems`, `BatchGetItem.UnprocessedKeys` | HTTP 200 partial success does not mean complete; throttling does not always return HTTP 429 |
| **Elasticsearch/OpenSearch** | HTTP 429 / rejected execution, bulk **per-item** rejections, thread-pool/queue pressure, indexing/search latency | Bulk HTTP 200 does not guarantee all items indexed; mapping errors must not retry |
| **Vector/search extensions** | Quotas/429s, timeouts, filtered ANN latency, index build/refresh backlogs | May lack a universal retry hint; raising rate can worsen recall/latency |

Exact classes, error codes, and metrics vary by driver version, managed service, capacity mode, deployment region, and configuration. This table gives a **classification framework**, not a substitute for your live system's error taxonomy.

### 4.1. MongoDB: Bulk Errors and Ordered/Unordered Semantics

`bulkWrite` can mix `insertOne/updateOne/deleteOne`. Depending on `ordered=true/false` and the response, an error may stop remaining items or let others apply. With unordered bulk, you cannot assume the batch stopped at the first failing operation.

- Track acknowledged write counts, write errors, and write concern errors.
- On partial failures, correlate by **operation index/identity**, not total count.
- Never retry duplicate keys as overload.
- `writeConcernError` or lost responses require assessing **outcome certainty**, not simply resending the whole batch.
- For optimistic locking, filter by business version/conditional update; `modifiedCount=0` on a valid call needs interpretation per contract.

### 4.2. Redis: Pipelining Is Not an Automatic Transaction

Pipelining saves network round trips, yet Redis still processes each command under its own semantics. If any command fails, inspect its corresponding reply rather than lumping everything into "succeeded." With Redis Cluster, commands and routing depend on slots, and clients apply their own routing logic.

When Redis congests:

- Throttle commands/second and pipeline size to avoid oversized payloads.
- Track server latency, client queues, connection pools, and memory.
- Avoid blindly retrying `INCR`/`LPUSH`/`XADD` when ACKs drop: those commands duplicate effects.
- Use idempotency tokens/Lua scripts/conditional semantics when business logic needs safe replay.

### 4.3. Cassandra: Never Use Logged Batches as a Bulk Throughput Tool

CQL `BATCH` fits specific scenarios, especially when atomicity guarantees relate to logical groups of mutations. Yet batches spanning multiple partitions add coordinator and batchlog overhead, increasing pressure instead of throughput. Prefer partition-aligned writes, prepared statements, bounded async concurrency, and explicit consistency/timeout policies.

When `WriteTimeout` occurs, some replicas may have already received the write. Retries must rely on **idempotent statements, timestamps/versions, and data semantics**; never treat timeouts as "zero operations executed."

### 4.4. Neo4j: Overload Can Be a Query/Cardinality Problem

A traversal fanning out over a supernode spikes latency regardless of request rate. Limiting concurrency stabilizes the system, yet you also need:

- Controlled `EXPLAIN`/`PROFILE` to inspect expansions, rows, and DB hits.
- Indexes/constraints matching query starting points.
- Proper cardinality/limit bounds and transaction sizing.
- Classification of transient errors, deadlocks, timeouts, and constraint conflicts.
- Never retry callbacks containing external side effects when the driver can re-run them.

## 5. Rate, Concurrency, and Capacity Are Not Equivalent

Example:

```text
Average batch size = 20 writes
Dispatch rate      = 15 batches/s
Logical load       = 300 writes/s

If each write averages 2 WCUs
and updates a GSI:
  actual capacity load may differ from 300 WCU/s,
  depending on item size, indexes, and service billing.
```

Counting batches is insufficient. A 300 KB Put and a 1 KB Put cost vastly different capacity depending on the store. A batch of 25 writes hitting the same **hot partition** can throttle even when total table consumption remains well below quota.

### 5.1. Little's Law Is an Estimation Tool, Not a Quota

In a nearly steady-state system:

\[
L = \lambda W
\]

- `L`: average requests currently in the system.
- `λ`: completion throughput (requests/s).
- `W`: average time from system entry to completion (s).

To sustain 200 requests/s when each request averages 0.05 seconds, we estimate around 10 concurrent in-flight requests. Yet when p99 stretches to multiple seconds, latency distributions, queues, and resource limits change the optimal concurrency. Never apply the formula as a guarantee that 10 in-flight slots will yield 200/s.

### 5.2. Units to Normalize

| Unit | Example | When used |
| --- | --- | --- |
| Requests/s | 100 HTTP/DB calls/s | Network, RPC overhead |
| Operations/s | 2,000 row writes/s | Varying batch sizes |
| Bytes/s | 50 MB/s | Payload/serialization/network |
| Capacity units | WCU/RCU or equivalent | DynamoDB/unit-metered stores |
| In-flight requests | 16 concurrent RPCs | Driver pools, memory, queues |
| Queue depth/age | 8,000 jobs, oldest 45 s | SLOs, backlog, admission |
| Per-partition rate | 20 writes/s on one hot key | Mitigating skew |
| Retries/logical operation | 1.7 calls/operation | Catching retry amplification |

**Choose the unit matching your bottleneck**, never picking a flattering metric while ignoring bytes or partition skew.

## 6. Admission Control: Deciding Whether to Accept or Reject Work

An API or worker cannot buffer infinitely "waiting its turn." Basic design:

```text
Producer -> bounded queue -> rate/concurrency gate -> storage

When queue is full:
  interactive HTTP -> return appropriate overload error / Retry-After
  background job   -> pause polling or withhold ACK
  event stream     -> pause/reduce broker/driver demand
  batch import     -> persist checkpoint, return PARTIAL/ACCEPTED with job status
```

This is **backpressure at the application boundary**, not merely `sleep` after an exception. Never ingest 100,000 jobs into RAM when the system can only serve 1,000 jobs/minute.

### 6.1. Bounded Queues and Full-Queue Policies

- **Reject:** fits synchronous HTTP; tells clients to perform bounded retries.
- **Wait with deadline:** absorbs brief bursts without holding requests indefinitely.
- **Durable queue:** fits async imports/events, surviving JVM crashes.
- **Priority lanes:** prevents backfill jobs from starving user reads.
- **Per-tenant quota:** stops one tenant from hogging all request slots.
- **Drop or coalesce:** only if data semantics allow—for example, needing only **latest state**, never for ledgers/events requiring every record.

Never ACK an upstream queue when work sits only in RAM without processing proof or a durable handoff. A consumer crash will lose those items.

### 6.2. Failing Fast Can Beat Long Queues

A request has a 2-second deadline while queue wait is projected at 10 seconds. Holding the request only to time out helps neither client nor storage; **rejecting early** or accepting an async job with a status ID keeps the system stable.

## 7. Token Bucket: Rate Limiting with Controlled Bursts

A token bucket has:

- `capacity`: maximum credits.
- `refillRate`: credits/second replenished over time.
- `cost` of a request: credits spent before sending.

Example bucket with 100 credits, refilling at 50 credits/s:

```text
When full:
  can send a short burst costing <=100 credits.

Over sustained runs:
  average rate stays approximately <=50 credits/s
  unless other adjustments apply.
```

For NoSQL batches, `cost` can reflect **operation count** or estimated WCUs/bytes rather than one flat token per batch. A heavy 25-write batch should not pay the same cost as a tiny 2-write batch if write capacity is the bottleneck.

### 7.1. Why a Token Bucket Alone Is Not Enough

Suppose a token bucket allows 100 req/s, then storage slows down so latency climbs to 3 seconds. **In-flight** request count can pile up rapidly even while dispatch rate remains 100/s. That is why a **semaphore/bulkhead** is usually paired with a token bucket.

### 7.2. Leaky Bucket vs. Token Bucket

A leaky bucket/pacer smooths emission cadence, whereas a token bucket permits bursts up to `capacity` when credits exist. For burst-sensitive stores or hot partitions, a pacer or per-key rate limiter often outperforms a global bucket that unleashes a whole cluster of requests at once. Choose based on observed latency and capacity behavior.

## 8. Semaphore/Bulkhead: Capping Requests Awaiting Responses

A simple synchronous gate:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore slots = new Semaphore(8, true);

boolean acquired =
    slots.tryAcquire(500, TimeUnit.MILLISECONDS);

if (!acquired) {
    throw new IllegalStateException("Storage saturated locally");
}

try {
    callNoSqlStore();
} finally {
    slots.release();
}
```

`Semaphore` caps concurrent calls **passing this gate** at eight. Depending on business rules, failing to acquire a slot yields `RETRY_LATER`, an HTTP overload status, or re-queueing.

**Two limitations:**

1. If each JVM has its own gate, 20 JVMs × 8 = **up to 160 fleet-wide calls**, plus any code paths bypassing the limiter.
2. A semaphore does not bound writes/s; if calls finish quickly, throughput can still exceed storage capacity.

If 50 workers share one Java service, allocate concurrency/rate budgets system-wide rather than instantiating `new Semaphore(8)` per request.

## 9. Adaptive Control: Cut Fast on Overload, Recover Gradually

Static rate/concurrency limits suit relatively steady loads. When workloads fluctuate, use overload feedback to tune limits via **AIMD**:

- **Multiplicative decrease:** on reliable overload signals, cut the limit sharply, e.g., `newLimit=max(minLimit, floor(currentLimit × 0.7))`.
- **Additive increase:** after a stable healthy window without overload, raise gently, e.g., `currentLimit + 1` per evaluation interval.
- **Cooldown:** wait long enough to observe the adjustment's effect, avoiding oscillation from a single response.
- **Bounds:** enforce `min/max` and sufficient sample counts; never raise unboundedly just because three requests happened to be fast.

Pseudocode:

```text
limit = 16
minLimit = 2
maxLimit = 64

every observationWindow:
  if overloadRatio > threshold
     or queueWaitP95 too high
     or storageThrottle observed:
       limit = max(minLimit, floor(limit * 0.7))
       enter cooldown
  else if healthy for multiple windows
       and no cooldown:
       limit = min(maxLimit, limit + 1)
```

This is a **suggested mechanism**, not universal defaults for every store. Feedback lags, and too many independent controllers can synchronize and oscillate together. Add jitter/cooldown and test under load.

### 9.1. Never Tweak All Knobs Together by Default

If one 429 cuts rate, concurrency, and batch size tenfold simultaneously, you cannot tell which change stabilized the system and throughput may collapse needlessly. Pick one primary control variable, observe, then adjust secondary variables as needed:

- Storage rejecting on **requests/second**: lower rate.
- Pools/connections full: lower in-flight concurrency.
- Large batch payloads/timeouts: lower batch size/bytes.
- Single hot partition: throttle **per key/partition** and fix access patterns.
- Query causing spikes: fix the query/index rather than just throttling globally.

### 9.2. Adaptive Rate Does Not Replace Autoscaling or Capacity Planning

If total incoming workload exceeds sustained capacity for hours, limiters merely slow backlog growth or cap serving speed. Meeting SLAs requires adequate capacity/quotas, partition design, query optimization, and sometimes adjusting product expectations.

## 10. Retries: Classification, Budgets, and Exponential Backoff

A "temporarily unable to process" response usually **should not be retried immediately**. Exponential backoff increases wait intervals with failure count:

\[
d_n = \min(d_{\max},d_0\,2^{n-1}),
\qquad n=1,2,\dots
\]

Example with `d0=100 ms`, `dmax=2,000 ms`:

| Failure # | Delay cap |
| --- | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,600 ms |
| 6 or more | 2,000 ms |

If 1,000 workers sleep for the exact cap, they wake up together and trigger a fresh overload wave. **Full jitter** picks uniformly between 0 and the cap:

\[
\operatorname{sleep}_n\sim U(0,d_n).
\]

Better stability usually comes from combining **backoff + jitter + rate gate**, not just one of the three.

### 10.1. Server-Provided Retry Hints

Some HTTP APIs/proxies return `Retry-After` or other retry hints. When **officially documented and provided by the provider**, incorporate the hint into backoff while honoring overall deadlines. Never assume Redis, MongoDB, Cassandra, Neo4j, and DynamoDB all emit the same headers.

- Integer seconds vs. absolute timestamps parse differently.
- Clock skew affects absolute timestamps.
- If a hint exceeds the deadline, return/record pending state instead of waiting forever.
- Many tenants receiving identical hints may still need jitter to avoid synchronized reconnects.

### 10.2. Multi-Layer Retry Budgets

```text
Overall request/job deadline
├── Queue wait budget
├── Rate/slot admission wait
├── SDK-internal API attempts + timeouts
├── Application retry attempts + jitter
└── Response/reconciliation budget
```

Configuring 5 SDK retries inside 6 application retries can send far more wire calls per logical batch than a developer realizes. Measure **actual requests on the wire**, not only loop iterations in app code.

### 10.3. When Retries Are Inappropriate

Never auto-retry:

- Invalid schema/primary key/oversized payload.
- Authorization denied.
- Duplicate key/conditional conflict needing a business decision.
- Unindexed query consistently exceeding `maxTimeMS`.
- Non-idempotent write after a lost ACK with unknown outcome.
- Unraised hard quota or invalid endpoint.

Instead, fix data, move to quarantine/DLQ, or return a clear error.

## 11. Partial Responses Differ from Exceptions and Unknown Outcomes

A batch can return an **unprocessed subset** without throwing an exception. Example DynamoDB `BatchWriteItem`:

```text
Input:  [A, B, C, D, E]
Response:
  UnprocessedItems = [B, E]

Proven within response scope:
  A, C, D were acknowledged processed by the service
  B, E were not processed in this call

Next submission:
  [B, E]  — do not resend A/C/D
```

This is **partial completion with a known subset**.

Conversely:

```text
Client sends [A,B,C,D,E]
Server may process some items
Network drops response after send
Client hits timeout
```

The client **has no valid `UnprocessedItems`** for that attempt, so it must never assume A–E all went unexecuted. The outcome may be **UNKNOWN**, especially for writes. Next steps depend on idempotency or reconciling source/store by business key/version.

### 11.1. Outcome Classification Table

| Case | Usable evidence | Action |
| --- | --- | --- |
| Succeeded response, none pending | Full completion per API contract | Finish batch; check downstream workflow |
| Response has unprocessed subset | Known unprocessed set | Retry **only the subset** with backoff |
| Bulk has per-item errors | Per-item error codes and positions | Split retryable/terminal; never retry whole batch |
| Explicit validation error | Wrong shape/schema | Fail/quarantine; no retry |
| Throttling exception without partial details | Server reports overload, subset may be unknown | Retry policy per API and write semantics; bounded |
| Network timeout after send | Outcome undetermined | Operation ID/version check/reconciliation |
| Retry budget exhausted | Pending items remain | Partial/failed; persist durable pending state |
| Caller cancels request | Server may still process | Never equate cancellation with rollback |

**An HTTP 200 batch response is not enough** to return `COMPLETED` if the body reports errors or unprocessed items. And **HTTP 500/timeout does not prove zero writes committed**.

## 12. Idempotency and Correctness When Throttling Down and Retrying

Rate limiters reduce attempt counts, yet **do not create exactly-once semantics**. When a write retries after a delay, storage state may have been modified by another producer.

### 12.1. Stale Overwrite Example After Delayed Retry

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Storage
    participant B as Worker B
    A->>DB: Put product version=7
    DB->>DB: Commit V7
    DB--xA: ACK lost
    B->>DB: Put product version=8
    DB-->>B: ACK V8
    Note over A: Backoff then retry V7
    A->>DB: Put product version=7
    DB-->>A: ACK (overwrites V8 if unconditional)
```

Retrying after overload can make data quality **worse** if writes lack version preconditions.

Per-store solutions:

- **MongoDB:** Update filters on `_id + expectedVersion` or atomic new-version guards.
- **Redis:** Lua scripts/conditional updates by key/version, or operation IDs preventing replay.
- **Cassandra:** Prepared statements + fitting idempotency, LWT/conditional updates where CAS is truly required; remember timeouts do not guarantee non-commit.
- **Neo4j:** Write transactions with version/invariant checks and concurrency conditions.
- **DynamoDB:** `PutItem/UpdateItem` with `ConditionExpression`; `BatchWriteItem` supports no conditions.
- **Search/vector projections:** Stable document IDs, `sourceVersion`, engine-side version guards, or per-key sequencers.

### 12.2. Operations That Look Idempotent Yet May Not Be Safe

`SET key=value` with the same value, a `PUT` with the same JSON, or `DELETE` by key may be idempotent **when no concurrent writers exist**. If another writer updates/recreates the item between attempts, an old replay can still clobber newer data. Moreover, event streams and audit side effects may fire repeatedly depending on the system.

Operations such as `INCR`, `LPUSH`, `XADD`, counter additions, sending emails, or publishing events **must not blindly retry** when an ACK is lost.

### 12.3. Keep `operationId` Stable

A job can track:

```text
jobId
operationId
businessKey
sourceVersion
payloadHash
attemptCount
lastKnownOutcome
nextRetryAt
lastErrorCategory
ownerLease
```

When a worker restarts, it resumes **the same logical operation**, never creating a new `operationId` just because the request arrived again. For each key/version, choose verifiable write, dedup, and reconciliation policies.

## 13. Choosing Batch Sizes and Splitting Work Properly

Large batches cut per-request overhead yet inflate payloads, processing times, memory, and partial-failure/timeout risk. Overly small batches increase network calls.

| Size | Strength | Risk |
| --- | --- | --- |
| 1 operation | Per-item outcome, easy conditional APIs | Many RPCs |
| 5–10 operations | Agile under heavy throttling | Higher overhead |
| 25 operations | Fits corresponding batch APIs cleanly | Requires handling partials/byte limits |
| Hundreds of ops if supported | Cuts network round trips | Oversized payloads, p99 spikes, retry cost |
| Same-partition batches | Locality benefits in some workloads | Hot partition / coordinator overload risk |
| Multi-partition batches | Spreads load depending on API | Does not automatically form an atomic transaction |

**There is no universal "25 is optimal for all NoSQL."** DynamoDB `BatchWriteItem` caps at 25 operations, `BatchGetItem` at 100 keys; MongoDB bulk, Redis pipelines, and Cassandra drivers have different limits/capabilities. Beyond item count, bound **bytes, estimated capacity, hot keys, and RPC duration**.

### 13.1. Never Enlarge Batches While the Backend Is Congested

If requests time out due to large payloads or hot partitions, growing batch size keeps requests alive longer, holds slots, and makes retries costlier. Test **controlled reductions** in batch size alongside concurrency/rate, measuring goodput and p99 before concluding.

### 13.2. Chunking Must Preserve Every Operation's Identity

```text
Logical job = 1,000 items
Chunk-000 = items 0..24
Chunk-001 = items 25..49
...

Each item has:
  operationId = jobId + itemId + sourceVersion
  correlationIndex
  payloadHash
```

On partial responses, move only **the unprocessed subset** into the retry queue while keeping `operationId` mapping—never relying on an item's index inside the shrunken retry batch.

## 14. Java 17: Thread-Safe Token Bucket and Synchronous In-Flight Gate

This example is a **reference mechanism for one synchronous Java process**; it uses `System.nanoTime()` for deadlines/backoff and a shared `Semaphore`. It is **not** a distributed rate limiter; multi-JVM fleets must coordinate budgets at the service/fleet level.

### 14.1. Thread-Safe `TokenBucket`

```java
import java.util.concurrent.TimeUnit;

final class TokenBucket {
    private final double capacity;
    private final double tokensPerSecond;
    private double tokens;
    private long lastNanos = System.nanoTime();

    TokenBucket(double capacity, double tokensPerSecond) {
        if (!(capacity >= 1.0)
                || !(tokensPerSecond > 0.0)
                || !Double.isFinite(capacity)
                || !Double.isFinite(tokensPerSecond)) {
            throw new IllegalArgumentException("Invalid rate");
        }
        this.capacity = capacity;
        this.tokensPerSecond = tokensPerSecond;
        this.tokens = capacity;
    }

    synchronized boolean tryTake(int cost) {
        if (cost < 1 || cost > capacity) {
            throw new IllegalArgumentException("Invalid token cost");
        }

        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastNanos);
        lastNanos = now;

        tokens = Math.min(
            capacity,
            tokens + elapsed * (tokensPerSecond / 1e9)
        );

        if (tokens < cost) {
            return false;
        }
        tokens -= cost;
        return true;
    }
}
```

Notes:

- `tryTake` **does not block**; the caller chooses whether to wait or return `RETRY_LATER`.
- Each token represents an **application-chosen unit**; counting only writes misses item size/index write costs.
- `capacity` must accommodate the maximum `cost`, or requests must split beforehand.
- Token buckets are per-process. For fleet-wide limits, partition budgets or use a coordinated gate.
- The example uses `double` for rate; for extreme precision or very long uptimes, verify numeric precision/clock behavior and consider battle-tested libraries.

### 14.2. Gate Combining Rate and Concurrency with Deadline

```java
import java.time.Duration;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class BatchGate {
    private final TokenBucket tokens;
    private final Semaphore inflight;

    BatchGate(TokenBucket tokens, int maxInflight) {
        if (maxInflight < 1) {
            throw new IllegalArgumentException("Invalid in-flight");
        }
        this.tokens = tokens;
        this.inflight = new Semaphore(maxInflight, true);
    }

    boolean enter(int cost, long deadlineNanos)
            throws InterruptedException {
        while (System.nanoTime() < deadlineNanos) {
            // Do not hold the semaphore while waiting for tokens.
            if (inflight.tryAcquire()) {
                boolean admitted = false;
                try {
                    admitted = tokens.tryTake(cost);
                    if (admitted) {
                        return true;
                    }
                } finally {
                    if (!admitted) {
                        inflight.release();
                    }
                }
            }

            long remaining = deadlineNanos - System.nanoTime();
            if (remaining <= 0) {
                return false;
            }
            TimeUnit.NANOSECONDS.sleep(
                Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(10))
            );
        }
        return false;
    }

    void exit() {
        inflight.release();
    }
}
```

`enter` bounds both in-flight calls and token consumption rate. A thread waits **at most until the deadline**, though 10 ms polling does not guarantee fairness or optimal CPU under very heavy contention; production can use async rate limiters, coordinated queues, and notification-based primitives. Never call `exit()` when `enter()` returned `false`.

### 14.3. Retry Budget and Jitter

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static long jitterMillis(int consecutiveFailures) {
    int exponent = Math.min(
        Math.max(0, consecutiveFailures - 1), 6
    );
    long capMs = Math.min(2_000L, 100L << exponent);
    return ThreadLocalRandom.current().nextLong(capMs + 1L);
}

static boolean pauseBeforeRetry(
    int failureNumber,
    long deadlineNanos
) throws InterruptedException {
    long remaining = deadlineNanos - System.nanoTime();
    if (remaining <= 0) {
        return false;
    }

    long nanos = Math.min(
        TimeUnit.MILLISECONDS.toNanos(jitterMillis(failureNumber)),
        remaining
    );

    TimeUnit.NANOSECONDS.sleep(nanos);
    return System.nanoTime() < deadlineNanos;
}
```

Delays are illustrative. When a provider supplies a valid retry hint, follow that policy rather than ignoring it; when a call's own API timeout exceeds remaining deadline, callers can still overrun total deadline unless client timeouts/request cancellations are configured accordingly.

## 15. Java AWS SDK v2: Retrying Only `UnprocessedItems` Through a Shared Gate

This example uses **DynamoDB `BatchWriteItem`** because the API provides a crystal-clear **`UnprocessedItems`** signal. It illustrates general principles applicable to other NoSQL batches, **not** that MongoDB/Redis/Cassandra/Neo4j expose this identical API.

### 15.1. Outcome Separating Completed from Partial

```java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

record ChunkOutcome(
    int calls,
    int confirmedOperations,
    Map<String, List<WriteRequest>> pending
) {
    boolean completed() {
        return pending.isEmpty();
    }
}
```

`confirmedOperations` is **the count of operations acknowledged as processed across valid responses**, not newly created items (`Put` may overwrite; `Delete` may target missing keys).

### 15.2. Dispatching a Validated Chunk

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;

static int count(Map<String, List<WriteRequest>> groups) {
    return groups.values().stream()
        .mapToInt(List::size).sum();
}

static ChunkOutcome writeOneChunk(
    DynamoDbClient db,
    Map<String, List<WriteRequest>> initial,
    BatchGate gate,
    Duration budget
) throws InterruptedException {
    int operationCount = count(initial);
    if (operationCount < 1 || operationCount > 25) {
        throw new IllegalArgumentException("Expected 1..25 writes");
    }
    if (budget.isZero() || budget.isNegative()) {
        throw new IllegalArgumentException("Invalid deadline");
    }

    long deadlineNanos = System.nanoTime() + budget.toNanos();
    Map<String, List<WriteRequest>> pending = Map.copyOf(initial);
    int confirmed = 0;
    int calls = 0;

    while (!pending.isEmpty() && calls < 6) {
        int cost = count(pending);

        if (!gate.enter(cost, deadlineNanos)) {
            return new ChunkOutcome(
                calls, confirmed, Map.copyOf(pending)
            );
        }

        BatchWriteItemResponse response;
        try {
            calls++;
            response = db.batchWriteItem(
                BatchWriteItemRequest.builder()
                    .requestItems(pending)
                    .build()
            );
        } finally {
            gate.exit();
        }

        Map<String, List<WriteRequest>> next =
            response.unprocessedItems();

        confirmed += cost - count(next);
        pending = next;

        if (pending.isEmpty()) {
            return new ChunkOutcome(calls, confirmed, Map.of());
        }

        if (calls < 6 &&
                !pauseBeforeRetry(calls, deadlineNanos)) {
            break;
        }
    }

    return new ChunkOutcome(
        calls, confirmed, Map.copyOf(pending)
    );
}
```

**Boundaries to understand before production use:**

- `initial` is **one chunk of at most 25 operations**, omitting byte/item-size checks, duplicate keys, and schema validation—callers must validate/chunk upfront.
- `BatchGate` is **shared across workers** in the same instance; configure `TokenBucket.capacity` at least as large as the max batch cost.
- `pending` after each **valid response** holds only `UnprocessedItems`. Subsequent rounds never resend already-acknowledged items.
- When deadline/attempts run out, `ChunkOutcome.pending` must be **persisted durably** or routed to recovery, never reporting the import complete.
- When `db.batchWriteItem` throws an **exception with no partial response**, the snippet intentionally **lets the exception propagate** rather than automatically retrying the original batch. The caller must classify validation/throttling/network failures, flag potential `UNKNOWN`s, and apply idempotency/reconciliation.
- If earlier rounds produced partial successes before an exception, callers must **persist durable progress** on each round; this demo only returns `ChunkOutcome` on normal completion. Never infer the entire chunk failed solely from exception class.
- SDK v2 has its **own retry strategy**. `calls` here counts application-level calls, **not** total wire requests if the SDK retries internally.
- `budget` can be exceeded during a hanging `db.batchWriteItem` call if SDK/client timeouts exceed remaining time; configure `apiCallTimeout`/`apiCallAttemptTimeout` based on remaining deadline.
- Never call `Thread.sleep` or block on a semaphore on a Reactor event loop. This is a **synchronous worker** example.
- This static gate does not yet perform **dynamic AIMD**. Place a rate/concurrency-tuning controller in a separate layer, or use a limiter/bulkhead supporting runtime config updates and load telemetry.

### 15.3. Think About Retries When the Method Throws

Suppose `writeOneChunk` confirmed 20/25 operations on attempt 1, then attempt 2 hit a network timeout. The caller **does not know** how much of attempt 2's subset committed. Catching the exception and restarting from the original 25 operations resends all 20 already-confirmed operations and risks overwriting newer data.

Production needs a **progress journal keyed by operation ID/batch ID** tracking received/processed/pending/unknown states, or idempotent/version-safe writes for controlled retries. This demo only illustrates throttling a chunk with partial responses, not an exactly-once engine.

### 15.4. Return Partial Status Instead of a Fake Boolean

```text
completed = true:
  pending empty per all valid responses
  still check remaining workflow steps before marking job COMPLETED

completed = false:
  unprocessed subset remains after valid response
  persist durable pending + nextRetryAt

exception without response:
  insufficient evidence
  attempt outcome may be UNKNOWN
  reconcile by business key/version
```

For reads (`BatchGetItem`), also distinguish **unprocessed keys** (`UnprocessedKeys`) from **keys read yet absent**. Never turn an unread key into `NOT_FOUND` merely because it was missing from `Responses`.

## 16. Adaptive Rate Feedback for DynamoDB and Capacity-Unit Stores

DynamoDB bills read/write capacity in RCU/WCU, provisioned/on-demand modes, and experiences hot partition/GSI effects. Capping only "10 batches/s" when batch item sizes vary creates wildly fluctuating load.

A suggested policy:

```text
Estimate cost:
  Put/Delete -> estimate from item size and index costs.
  Get -> eventual/strong consistency, size/RCU.
  Batch overhead -> measure via ConsumedCapacity when API supports it.

Feedback:
  UnprocessedItems > 0
  ProvisionedThroughputExceeded / Throttling reason
  p95/p99 API latency
  pool acquisition delay
  capacity consumption + hot-key distribution

Control:
  reduce sending rate on sustained overload
  cap in-flight batches
  retry unprocessed subset with jitter
  adjust concurrency slowly after healthy windows
```

`ReturnConsumedCapacity` helps measure **consumed capacity**, yet does not identify "which write succeeded." Use **unprocessed responses** for progress; use consumed capacity, CloudWatch, and profiling to tune the limiter.

### 16.1. Per-Table and Per-Partition Throttling

A single store-wide gate may be insufficient:

```text
Table A -> hot tenant / hot partition
Table B -> healthy
Global gate cuts 80% -> Table B gets penalized needlessly
```

You may need **hierarchical limits**: global service budget, per-table budget, and per-hot-key/tenant budget. Since physical partitions rarely expose stable IDs to clients, use **business partition keys or key prefixes** as an approximate throttling unit and measure skew and effectiveness.

Never use raw tenant IDs as high-cardinality metric labels; per-tenant rate policies can still live inside the coordinator using key-state eviction/TTL.

## 17. Reactor/Reactive Streams: Backpressure Is Not a Requests-Per-Second Limiter

In WebFlux, Project Reactor avoids blocking threads during I/O, yet still requires admission control and pacing.

Example bounding concurrent reactive queries:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.util.List;

record ReadResult(String id, boolean found, String name) {}

List<String> ids = List.of("A", "B", "C");
Flux<ReadResult> results = Flux.fromIterable(ids)
    .flatMap(id -> reactiveRepository.findById(id)
        .map(doc -> new ReadResult(id, true, doc.getName()))
        .switchIfEmpty(Mono.just(
            new ReadResult(id, false, null)
        )),
        12
    );
```

`flatMap(...,12)` limits active **subscribed inner publishers** in this pipeline to 12. It **does not** cap at 12 operations/second, protect the whole fleet, or shrink concurrency when the store signals overload.

### 17.1. Backpressure at the Source

Reactive Streams use `request(n)` demand so downstream throttles upstream publishers. However:

- **Hot** sources or brokers with internal buffers can keep emitting events.
- Already-sent DB requests may keep running after cancellation.
- `limitRate(n)` tunes demand/prefetch, **not** an N-requests/second quota.
- `onBackpressureBuffer` must be bounded; unbounded buffers just move the crash to heap.
- `onBackpressureDrop` suits **droppable workloads** by contract, never ledgers/imports requiring completeness.

A durable queue with managed consumer demand fits ingestion well; never treat an in-RAM Reactor `Flux` as the storage of record for pending writes.

### 17.2. Filtered and Budgeted `retryWhen`

```java
import reactor.util.retry.Retry;
import java.time.Duration;

Mono<ReadResult> read = reactiveRepository.findById(id)
    .map(doc -> new ReadResult(id, true, doc.getName()))
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(2))
            .jitter(0.5)
            .filter(error -> isRetryableTransientRead(error))
    );
```

This is a **read-only** illustration: define `isRetryableTransientRead` using your driver/version's error classifier. `Retry.backoff` includes backoff/jitter per API; never add an unbounded outer retry loop. In production, enforce an overall request deadline and rate/concurrency gate **across all attempts**, not just the logical subscription.

### 17.3. Never Sleep on the Event Loop

Wrong:

```java
return flux.flatMap(item -> {
    Thread.sleep(500);
    return reactiveRepository.save(item);
});
```

`Thread.sleep` blocks the Reactor event loop if run on that thread, degrading service throughput and responsiveness. Use async schedulers/timers, non-blocking delays, or verified reactive rate limiters.

Example delay for dedicated retries:

```java
return Mono.delay(Duration.ofMillis(backoffMillis))
    .then(reactiveRepository.findById(id));
```

`Mono.delay` does not decide **when a request is allowed** under global budgets; coordinate with gate/admission logic. When `findById` wraps a cold publisher, `then` subscribes after the timer; for already-started futures/hot work, ensure the delay actually delays *dispatch*.

## 18. Retry Storms and Multiple Worker Instances

With 100 workers each sending 20 batches/s:

```text
Initial offered load = 2,000 batches/s

Server effectively processes 1,000 batches/s.
If 50% fail and retry immediately, 1,000 excess batches/s
pile onto the next interval's offered load.

Without rate control:
  backlog/retry amplification can spiral.
```

Fleet-level defenses:

- **Global budget** split across instances by instance count/tenant priority.
- **Per-resource rate + concurrency** so hot keys never monopolize slots.
- **Backoff with jitter/cooldown** so instances do not restart in lockstep.
- **Durable queues/checkpoints** avoiding lost work on scale-downs.
- **Centralized telemetry** and smoothed control loops/circuit states.
- **Autoscaling** driven by goodput/queue age rather than worker CPU alone.
- **DB capacity planning** before scaling out consumers.

### 18.1. Consequences of Misguided Autoscaling

If queue backlog grows because the DB is throttling and an autoscaler immediately doubles worker count, incoming DB traffic rises even though storage gained zero capacity. Distinguish **consumer compute bottlenecks** from **storage capacity bottlenecks**. Adding consumers helps only when the DB has real headroom.

### 18.2. Fairness and Priority

A long backfill batch can consume 90% of the storage budget, timing out user APIs. Separate lanes:

```text
Priority high:  interactive queries
Priority normal: product writes
Priority low:   reindex/backfill

Shared global cap + reserved/min budgets
per lane and per tenant
```

Avoid "strict priority" that starves low-priority jobs forever. Apply weighted fair queueing, reserved capacity, or product-defined quotas.

## 19. Circuit Breakers and Bulkheads Differ from Retries

**Circuit breakers** trip open when failure/slow-call rates hit a threshold, fast-failing new calls for a cooldown before testing a few calls in half-open state. They fit sustained backend failures to stop pouring load onto a broken dependency.

**Bulkheads** cap concurrent requests/resources on an access path so failures do not cascade across the service.

**Rate limiters** regulate dispatch speed.

**Retries** reattempt a failed operation per policy.

Each answers a different question; never deploy only a circuit breaker and omit rate limiting. An open breaker builds up queues; upon entering half-open, if all workers surge in without jitter/rate pacing, they cause a **thundering herd**.

### 19.1. Pick the Right Breaker Boundary

If only the `ProductCatalog` table or shard/index A is overloaded, a system-wide NoSQL breaker needlessly takes down healthy B/C paths. Conversely, creating a breaker per individual key explodes state management. Scope breakers to **shared failure-domain resources** with manageable cardinality.

### 19.2. Never Drop Pending Work When a Breaker Opens

While a circuit breaker is open, background workers must hold operations in a queue/checkpoint or return `RETRY_LATER`—never ACK/delete events just because the backend could not be called.

## 20. Hot Partitions: Slowing Down Alone May Not Suffice

A chronic source of overload is skewed partition-key distribution:

```text
1,000,000 writes/day

90% of writes hit key:
  tenant-a|global-feed

Remaining keys:
  spread across thousands of partitions
```

Even with ample global table capacity, a hotspot throttles that key. Mitigations:

- **Key sharding/bucketing** if the data model can change and read fan-out/merging is acceptable.
- **Per-key queues** enforcing ordering and isolated throttling.
- **Time-window bucketing** when query contracts allow.
- **Pre-aggregation** or coalescing when business needs only the latest state.
- **Index/query redesign** to avoid traversing huge supernodes/partitions.
- **Batch distribution** across keys rather than hammering one hot key continuously.

**Warning:** sharding can break single-key queries/transactions and increase complexity. Never alter a partition key just to "reduce throttling" without evaluating access patterns, consistency, and reconciliation costs.

## 21. Retries, Versioning, and Operation Ordering in Queues

A system processing versioned events:

```text
Product#42:
  V10 -> committed
  V11 -> throttled, moved to retry queue
  V12 -> succeeded after V11 via another path
  Retry V11 after 5 seconds
```

If V11 is an unconditional update, its retry **overwrites V12 backward**. Policies needed:

1. **Serialize per aggregate key:** withhold V12 while V11 is pending if business requires strict per-event order.
2. **Conditional version writes:** apply V11 only if `storedVersion` fits; if already V12, skip stale per domain rules.
3. **Operation-specific semantics:** some events are full snapshots, others are deltas; skipping a stale delta loses mandatory effects, requiring source replay/rebuild.
4. **Source-of-truth reconciliation:** rebuild projections from authoritative state instead of blindly replaying old commands.
5. **Beware the exactly-once illusion:** an at-least-once queue + idempotent consumers still does not create transactions across MongoDB/Redis/Cassandra/Neo4j.

### 21.1. Separate Coalesceable Work from Event Ledgers

A cache refresh saying "update cache to Product V12" can skip V11 if V12 is already present. A financial ledger recording every transaction **must not** drop V11 just because V12 finished; enforce proper business transactions/sequences.

Throttling must respect **business semantics**, not just "drop older messages to lighten load."

## 22. Monitoring: Know Whether the System Truly Recovered or Merely Slowed Down

A sound system tracks **successful progress and queue health**, not just retry counts.

| Metric | Meaning |
| --- | --- |
| `nosql_batch_requests_sent_total` | Outbound API calls |
| `nosql_batch_operations_attempted_total` | Total operations across attempts, including retries |
| `nosql_batch_operations_confirmed_total` | Operations confirmed per API contract |
| `nosql_batch_unprocessed_total` | Operations returned unprocessed |
| `nosql_throttled_total` | Classified throttle/capacity signals |
| `nosql_overload_ratio` | Ratio of requests/operations seeing overload |
| `nosql_retry_amplification` | Attempts per logical operation |
| `nosql_inflight_requests` | Active calls in flight |
| `nosql_admission_wait_p95_ms` | Wait time for tokens/slots |
| `nosql_queue_depth` | Pending backlog |
| `nosql_oldest_pending_age_s` | Age of oldest waiting item |
| `nosql_rate_limit_credits_per_sec` | Active rate cap |
| `nosql_circuit_state` | `CLOSED`/`OPEN`/`HALF_OPEN` |
| `nosql_unknown_outcomes_total` | Lost responses/outcomes needing reconciliation |
| `nosql_goodput_ops_per_sec` | Business-meaningful operations completed |
| `nosql_storage_latency_p95_p99` | Call latency to the store |
| `nosql_job_completion_latency_p99` | End-to-end from enqueue to completion |
| `nosql_dlq_total` | Terminal/quarantined operations |

These are **suggested application metrics**, not assertions that SDKs/CloudWatch/Prometheus expose these exact names. Keep labels low-cardinality: `store`, `table/index` if bounded, `operationType`, `errorCategory`, `outcome`. Never attach raw user/tenant IDs, keys/PII, or full exception stacks as metric labels.

### 22.1. Charts to Inspect Together

```text
Time ->
  incoming ops/s
  confirmed goodput/s
  throttle ratio
  in-flight
  queue depth + oldest age
  p95/p99 service latency
  app/SDK retry rate
  adaptive rate/concurrency limit
```

A controller can drive in-flight and throttle ratios down, yet if oldest pending age keeps climbing, **job SLOs remain broken**. Scale capacity or throttle upstream producers.

### 22.2. Useful Logs

```text
jobId=job-42
batchId=batch-018
attempt=3
logicalOperations=25
sentOperations=4
confirmedOperations=3
unprocessedOperations=1
errorCategory=THROTTLED_PARTIAL
limitOpsPerSecond=200
inflight=5
nextRetryAt=...
outcome=PARTIAL
```

Never log raw payloads/credentials; job/batch IDs require access and retention policies. When `errorCategory` is `UNKNOWN`, logs must distinguish it from `THROTTLED_PARTIAL` so reconciliation needs are never hidden.

## 23. Test Scenario: Storage Begins Throttling

Suppose a NoSQL table sustains ~400 writes/s on the active workload. Four workers each ingest 150 writes/s:

```text
Offered load = 4 × 150 = 600 writes/s
Goodput capacity ~400 writes/s (assumed measured)

Without throttling:
  backlog grows by at least ~200 writes/s
  and retries push offered load even higher.
```

An experimental policy:

```text
Initial fleet budget = 300 writes/s
Observe window = 5 seconds
Healthy window count before increase = 3
Overload response -> cut rate by 30%
Healthy window -> increase cautiously (e.g., +20 ops/s)
Max in-flight batch calls = 16 fleet budget
Per-job queue = bounded, durable
Retry cap = 6 app attempts
Retry backoff cap = 2s, full jitter
Overall batch deadline = 10s
```

Numbers illustrate test setup only, not default settings for any product. If SDK retries consume substantial deadline budget, lower application attempts. If 25-write batches consume variable WCUs, use a capacity-weighted budget.

### 23.1. Observing Test Outcomes

| Phase | Expected | Warning sign needing fixes |
| --- | --- | --- |
| Below capacity | Low throttling, flat queue | High latency under light load: query/pool/GC |
| Overload begins | Controller trims rate/concurrency within bounds | Retries rise while offered load never drops |
| Load eased | Goodput stabilizes, pending drains | Only throttling drops while pending age keeps rising |
| Recovery | Limit climbs slowly, no spikes | Controller ramps up too fast, immediately triggering 429s |
| Node/partition fault | Properly classifies `UNKNOWN`/transient | Blindly retries writes causing duplicates/overwrites |
| Backfill alongside user traffic | Capacity reserved for users | Background job pushes user p99 past SLO |

### 23.2. Never Autoscale Solely on CPU

DB throttling often occurs while app CPU is near zero (blocked waiting on I/O), hiding the bottleneck from CPU autoscalers. Conversely, high app CPU from JSON serialization does not mean the DB needs more capacity. Monitor **queue/goodput/error/DB metrics** matching each resource.

## 24. Unit Testing and Fault Injection

The goal is not merely "retries eventually succeed," but **avoiding uncontrolled load amplification and data corruption**.

| Scenario | Setup | Expected |
| --- | --- | --- |
| Token bucket has credits | Send within quota | Admitted |
| Token bucket exhausted | Low rate, high burst | Waits up to deadline or returns `RETRY_LATER` |
| Semaphore full | Max in-flight=2, 3 calls | Third call does not exceed slots |
| Queue full | Producer outpaces service long-term | Reject/pause/durable handoff, no OOM |
| `BatchWrite` partial | 25 ops, 5 `UnprocessedItems` | Retries only the 5, never resends 20 |
| `BatchGet` partial | 20 keys, 3 `UnprocessedKeys` | Never treats the 3 keys as `NOT_FOUND` |
| Validation error | Invalid key/schema | Terminal/quarantine, no retry |
| SDK throttle | Transient overload, retry policy | Bounded retries/backoff, demand drops |
| HTTP timeout post-send | Server committed, response lost | `UNKNOWN` outcome; no blind destructive write retry |
| Retry exhaustion | Pending non-empty after 6 attempts | `PARTIAL` with durable pending state |
| Jitter across workers | 100 workers throttled together | Retry times spread out rather than synchronizing |
| Adaptive AIMD | 429/throttle ratio rises | Cuts quickly, grows slowly after recovery |
| Hot partition | 90% requests hit same key | Per-key limiter isolates rather than throttling everything |
| Global fleet | 10 JVMs with local limiters | Aggregate load stays within fleet budget |
| Redis `INCR` | ACK lost after increment | Counter never increments twice |
| Cassandra timeout | Some replicas may have written | Never concludes write never executed |
| MongoDB version conflict | Writer V12 precedes retry V11 | No backward overwrite |
| Neo4j write callback retry | External side effect | No duplicate publication |
| Search bulk HTTP 200 + item 429 | Subset rejected | Retries only retryable failed items |
| Per-tenant fairness | Tenant A bursts, B interactive | B does not starve |
| Client cancellation | Cancel while request in-flight | Remote writes not assumed rolled back |
| Crash while pending | Worker restarts | Recovers without losing/duplicating business effects |
| Sustained overload | 10 minutes without recovery | Queue-age alerts/DLQ fire; never waits forever |
| Rate controller oscillation | Repeated recovery–throttle cycles | Cooldown/hysteresis dampens oscillation |

### 24.1. Scripted Test for Partial Responses

```text
Given:
  request [A,B,C,D,E]
  attempt 1: unprocessed [B,E]
  attempt 2: unprocessed [E]
  attempt 3: unprocessed []
When:
  controlled retry runs
Then:
  sent attempts = [A,B,C,D,E] -> [B,E] -> [E]
  logical operations = 5
  confirmed operations = 5
  completed = true
  backoff invoked between attempts 1/2 and 2/3
  A,C,D never resent after attempt 1
```

### 24.2. Testing Controllers with a Fake Clock

To avoid flaky tests, abstract `Clock/Ticker` or `System.nanoTime` behind a testable interface in production code. Unit-test token refill and AIMD using a fake clock instead of `Thread.sleep(1000)`; save real timing/backpressure for integration tests.

### 24.3. Fault Injection for Post-Commit Timeouts

```text
Given:
  Product V7 write committed
  response dropped on network
  Writer B commits V8
When:
  Worker A wants to retry V7
Then:
  Never overwrite V8 if domain requires monotonic versions
  A's outcome reconciled/marked UNKNOWN
  Never emit a false completed event
```

Run fault injection only in authorized test/staging environments—never corrupt production data.

## 25. Common Mistakes

1. **Retrying immediately on throttle.** Multiplies pressure on an already overloaded store.
2. **Adding threads to cure pool/storage saturation.** Worsens p99 and timeouts.
3. **Limiting concurrency without limiting rate.** Very fast calls still blow past quotas.
4. **Limiting rate without limiting in-flight.** Slow calls pile up into hundreds of pending requests.
5. **Lumping all errors into "retryable."** Validation and conflicts never heal on retry.
6. **Using HTTP 429 as the only overload signal.** DynamoDB and native drivers use different taxonomies.
7. **Retrying the entire batch after a partial response.** Re-executes already-completed operations.
8. **Treating post-send timeouts as "uncommitted."** Causes duplicates or stale overwrites.
9. **Ignoring per-item bulk results.** HTTP success can hide partial item errors.
10. **Omitting backoff or jitter.** Triggers thundering herds.
11. **Having `maxAttempts` without an overall deadline.** SDK timeouts × app retries overrun SLAs.
12. **Stacking SDK retries and app retries across layers.** Uncontrolled retry amplification.
13. **Lacking durable pending/reconciliation state.** JVM crashes lose unprocessed batches.
14. **Assuming a token bucket fixes hot partitions.** Table-wide quotas differ from key-level skew.
15. **Substituting batch count for capacity units/bytes.** Work per request is non-uniform.
16. **Using Cassandra `BATCH` blindly to raise bulk throughput.** Overloads coordinators.
17. **Assuming Redis pipelines are atomic.** Requires checking command replies/transactions.
18. **Treating Redis `MOVED`/`ASK` as overload.** They are cluster routing signals.
19. **Re-queueing deleted/revoked items and writing them back.** Needs version/tombstone guards.
20. **Scaling workers up on backlog when storage is the bottleneck.** Autoscaling amplifies load.
21. **Creating a rate limiter per HTTP request.** Every request gets its own quota with zero global effect.
22. **Using unbounded queues.** Buffers failures in RAM until OOM.
23. **Using Reactor `limitRate` as an ops/s limiter.** It only controls demand/prefetch.
24. **Calling `Thread.sleep` on an event loop.** Stalls I/O across unrelated requests.
25. **Confusing ACKed throughput with business goodput.** Inflates apparent success.
26. **Ramping AIMD too fast or adjusting every knob together.** Oscillations or collapsed throughput.
27. **Lacking per-tenant fairness.** One background job starves interactive users.
28. **Letting average error rates mask p99 tails.** Small key groups still starve silently.
29. **Lacking version guards on Put/Delete replays.** Late retries clobber newer state.
30. **Ignoring queue age when throttles drop.** SLOs may still be failing.

## 26. Practice Exercises

**Context:** A Java service syncs 200,000 `Product` records: MongoDB is the source, Redis caches, Cassandra stores keyed activity, and Neo4j stores relationships; an indexer branch also writes to DynamoDB/Search. Workers run in parallel and receive overload signals. The goal is not just faster imports, but preserving source versions, preventing duplicates, and meeting completion SLOs.

### Exercise A — Classifying Responses

Given these responses:

```text
A. DynamoDB BatchWriteItem:
   HTTP 200, UnprocessedItems=5/25.

B. MongoDB:
   duplicate key on insert.

C. Cassandra:
   WriteTimeout after request sent.

D. Elasticsearch bulk:
   HTTP 200, 1 item 429, 1 item mapping error.

E. Redis:
   MOVED to another cluster node.

F. Neo4j:
   write transaction transient error.
```

For each case, determine whether it indicates **capacity overload**, whether a clean subset exists or the outcome is `UNKNOWN`, and when retries are valid. Propose telemetry and a classification policy matching the exact driver/version.

### Exercise B — Designing a Java Gate and Retrier

Build a Java 17 `BatchDispatcher` with:

- Shared `TokenBucket` per resource and request cost.
- Semaphore/Bulkhead with queue wait deadline.
- Max request/byte/batch validation.
- Full-jitter exponential backoff.
- Selective retry of confirmed unprocessed subsets.
- Transient/terminal/unknown outcome classification.
- Metrics for attempts, pending, confirmed, queue age, and p95/p99.
- Durable job state after partial responses.

Write unit tests using a fake clock, an injected fake storage client, and assertions on the exact sequence of batch sizes/IDs sent over the wire.

### Exercise C — Capacity and Concurrency Math

A table sustains 800 write units/s on average. Each operation averages 2 units; a secondary index also incurs significant write cost. The API projects sending 1,000 operations/s.

1. Why can sending 1,000 ops/s breach capacity even if batch rate is only 40/s?
2. Given 100 req/s and 80 ms average latency, use Little's Law to estimate minimum steady-state concurrency.
3. If p99 latency climbs to 2 seconds, should concurrent requests immediately increase?
4. Propose per-job/per-tenant quotas and rate adaptation, noting what extra capacity metrics are needed.

### Exercise D — Designing AIMD

Build a controller with `minLimit=4`, `maxLimit=64`:

- When overload ratio exceeds 5% in an evaluation window, perform multiplicative decrease.
- After three consecutive healthy windows, perform additive increase.
- Include cooldown/hysteresis.
- Never increase while queue latency/p99 exceeds budget.
- Compare tuning **rate** vs. tuning **in-flight concurrency**.

Simulate 10 minutes of rising and falling load. Plot limit, throttle ratio, goodput, and queue age, explaining oscillations.

### Exercise E — Distinguishing Partial from Unknown

Batch of 25 writes:

```text
Attempt1: 20 processed, 5 unprocessed
Attempt2: server may have processed 3/5 yet response lost
Attempt3: worker restarted
```

State exactly what is **known**, **unknown**, and the recovery policy. Design operation IDs/version guards so the 20 confirmed operations never replay and reconciling the 5 undetermined operations never overwrites newer state.

### Exercise F — Per-Key Ordering and Hot Partitions

A `Product` has V8/V9/V10 in queue; V9 throttles, while V10 applies first. V9 retries 15 seconds later.

- When can V9 be safely skipped, and when must a delta replay?
- How do you implement conditional updates/versions in MongoDB and a second store?
- If 90% of writes hit one hot tenant key, how does per-tenant/key throttling differ from a global limiter?
- How do you prevent other tenants from starving?

### Exercise G — Reactor Backpressure and Worker Scaling

Implement a reactive event consumer with Reactor:

1. Use `flatMap` with bounded concurrency.
2. Enforce a real rate gate, not merely `limitRate`.
3. Use a bounded queue or broker demand control.
4. Add read vs. write retry policies with cancellation/deadlines.
5. Simulate sustained storage throttling and consumer scale-out.
6. Measure offered load, goodput, pending age, and retry amplification.

Explain why autoscaling workers solely on queue depth can trigger a retry storm.

### Exercise H — Operational Testing

In staging, run three load tiers: below quota, near quota, and above quota. Test at least one scenario each for 429/throttling, partial success, and post-commit timeouts. Verify:

- Zero dropped events, duplicate business effects, or stale overwrites.
- Bounded queues/deadlines.
- Jittered, desynchronized backoff.
- Goodput recovers once load subsides.
- Alerts fire when pending age/p99 breach SLO.
- Transitions from `PARTIAL`/`UNKNOWN` to `COMPLETED` have **evidence**.

**Grading criteria:** submissions must demonstrate that **throttle feedback reduces offered load**, preserves **per-operation progress**, separates **known partials** from **unknowns**, avoids retrying terminal errors, enforces **version/idempotency guards**, and measures **business goodput + queue age** rather than attempt counts alone.

## 27. Checklist Before Enabling Batch Ingestion in Production

- [ ] Storage capacity/resource bottlenecks identified from real metrics, not just exceptions.
- [ ] Overload, terminal validation, conflicts, transient failovers, and unknown timeout outcomes clearly separated.
- [ ] Batch sizes/counts/bytes/estimated capacity comply with API limits.
- [ ] Request grouping preserves operation identity, `sourceVersion`, and correlation.
- [ ] Shared rate limiter and in-flight bulkhead exist; no per-HTTP-request limiters.
- [ ] Bounded/durable queues with explicit reject/pause/priority policies when full.
- [ ] Rate budgets fairly allocated across instances, stores/tables/indexes, and tenants.
- [ ] Hot partition/hot key handling and fairness policies in place.
- [ ] Retries target only items **explicitly** marked unprocessed in valid responses.
- [ ] Per-item bulk/API results verified appropriately.
- [ ] Exponential backoff + jitter, attempt cap, and overall deadline enforced.
- [ ] Valid provider retry hints honored within overall deadlines.
- [ ] SDK retries and app retries accounted for together to avoid amplification.
- [ ] Validation, authorization, and business conflicts never retried as overload.
- [ ] Post-send timeouts treated as potentially `UNKNOWN` with idempotency/reconciliation.
- [ ] Conditional versions/CAS/operation ledgers prevent backward writes on late retries.
- [ ] Cassandra logged batches not used as a default throughput optimization.
- [ ] Redis pipelines and non-idempotent commands handle replies/replay semantics properly.
- [ ] Reactive Streams backpressure not mistaken for a requests-per-second limiter.
- [ ] No sleeping/blocking on event loops; driver pools, heap, and buffers bounded.
- [ ] AIMD/adaptive control has bounds/cooldown/hysteresis and quick config rollback.
- [ ] Rate limits cannot be bypassed across other code paths (HTTP, workers, scheduled jobs).
- [ ] Goodput, offered load, retry amplification, throttle ratio, p95/p99, and queue age observed.
- [ ] Starvation, DLQ, and oldest-pending-age alerts active—not only average error rate.
- [ ] Queues never ACKed prior to durable handoff or contract-confirmed completion.
- [ ] Client cancellations never interpreted as DB write rollbacks.
- [ ] Partial responses, lost ACKs, duplicates, stale versions, and concurrent writers tested.
- [ ] Fault/load tests cover sustained overload, recovery, and node/partition failures.
- [ ] "Job completed" never emitted while pending/unknown operations remain.
- [ ] Operational runbook exists to scale capacity, fix partition keys/indexes/queries, or shed upstream load during prolonged throttling.

**Completion criteria:** When a NoSQL store signals overload during Java batch processing, you must be able to answer **(1)** which signals indicate true throttling and what already processed, **(2)** why rate limiters, concurrency gates, queues, and backoff must work together, **(3)** how subset retries and `UNKNOWN` outcomes are handled without corrupting data, **(4)** how load control adapts by capacity/partition/tenant, and **(5)** which metrics and fault tests prove goodput, pending age, and correctness actually improved. If you merely raise retries or thread counts without proving these five points, the system lacks a safe throttling strategy.
